"""
PC2 UDP telemetry receiver.

Reads Project CARS 2 UDP packets and keeps the latest valid:
- eCarPhysics packet (packet type 0, version 2, 559 bytes)
- eGameState packet (packet type 4, version 2, 24 bytes)

The logger can call get_latest() once per sampling cycle and merge the
latest UDP channels with the Shared Memory sample.
"""

import socket
import struct
import threading
import time
from datetime import datetime, timezone


UDP_PORT = 5606
UDP_MAX_PACKET_SIZE = 1500

PACKET_TYPE_CAR_PHYSICS = 0
PACKET_TYPE_GAME_STATE = 4

CAR_PHYSICS_VERSION = 2
CAR_PHYSICS_SIZE = 559

GAME_STATE_VERSION = 2
GAME_STATE_SIZE = 24

TYRE_COMPOUND_NAME_LENGTH = 40


class PC2UdpReceiver:
    """
    Background UDP receiver for Project CARS 2.

    Usage:
        receiver = PC2UdpReceiver()
        receiver.start()

        data = receiver.get_latest(max_age_s=0.030)

        receiver.stop()
    """

    def __init__(self, host="0.0.0.0", port=UDP_PORT):
        self.host = host
        self.port = port

        self._stop_event = threading.Event()
        self._thread = None
        self._lock = threading.Lock()

        self._car_physics = {}
        self._game_state = {}

        self._car_physics_received_monotonic = None
        self._car_physics_received_utc = None

        self._game_state_received_monotonic = None
        self._game_state_received_utc = None

        self._car_physics_packet_number = None
        self._game_state_packet_number = None

        self._car_physics_tick_count = None

        self._packets_received = 0
        self._car_physics_packets_received = 0
        self._game_state_packets_received = 0
        self._invalid_packets = 0
        self._last_error = None

    def start(self):
        """Start the background receiver thread."""
        if self._thread is not None and self._thread.is_alive():
            return

        self._stop_event.clear()

        self._thread = threading.Thread(
            target=self._run,
            name="PC2UdpReceiver",
            daemon=True,
        )
        self._thread.start()

    def stop(self):
        """Stop the background receiver thread."""
        self._stop_event.set()

        if self._thread is not None:
            self._thread.join(timeout=1.0)

        self._thread = None

    def get_latest(self, max_age_s=0.050):
        """
        Return the latest UDP data.

        The returned dictionary contains:
        - car physics channels
        - game state channels, when available
        - synchronization/diagnostic metadata

        max_age_s:
            Maximum accepted age of the latest eCarPhysics packet.
        """
        now = time.perf_counter()

        with self._lock:
            car_physics = dict(self._car_physics)
            game_state = dict(self._game_state)

            car_physics_age_s = (
                None
                if self._car_physics_received_monotonic is None
                else now - self._car_physics_received_monotonic
            )

            game_state_age_s = (
                None
                if self._game_state_received_monotonic is None
                else now - self._game_state_received_monotonic
            )

            car_physics_received_utc = self._car_physics_received_utc
            game_state_received_utc = self._game_state_received_utc

            car_physics_packet_number = self._car_physics_packet_number
            game_state_packet_number = self._game_state_packet_number
            car_physics_tick_count = self._car_physics_tick_count

            packets_received = self._packets_received
            car_physics_packets_received = self._car_physics_packets_received
            game_state_packets_received = self._game_state_packets_received
            invalid_packets = self._invalid_packets
            last_error = self._last_error

        car_physics_available = (
            car_physics_age_s is not None
            and car_physics_age_s <= max_age_s
        )

        game_state_available = game_state_age_s is not None

        output = {
            "udp_available": 1 if car_physics_available else 0,
            "udp_age_ms": (
                None
                if car_physics_age_s is None
                else round(car_physics_age_s * 1000.0, 3)
            ),
            "udp_is_stale": (
                1
                if car_physics_age_s is None or car_physics_age_s > max_age_s
                else 0
            ),
            "udp_receive_utc": car_physics_received_utc,
            "udp_packet_number": car_physics_packet_number,
            "udp_tick_count": car_physics_tick_count,
            "udp_packets_received": packets_received,
            "udp_car_physics_packets_received": car_physics_packets_received,
            "udp_game_state_packets_received": game_state_packets_received,
            "udp_invalid_packets": invalid_packets,
            "udp_last_error": last_error,
        }

        if car_physics_available:
            output.update(self._flatten(car_physics, prefix="udp_"))

        if game_state_available:
            output.update(self._flatten(game_state, prefix="udp_"))
            output["udp_game_state_age_ms"] = (
                None
                if game_state_age_s is None
                else round(game_state_age_s * 1000.0, 3)
            )
            output["udp_game_state_receive_utc"] = game_state_received_utc
            output["udp_game_state_packet_number"] = game_state_packet_number

        return output

    def _run(self):
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind((self.host, self.port))
        sock.settimeout(0.25)

        while not self._stop_event.is_set():
            try:
                payload, _address = sock.recvfrom(UDP_MAX_PACKET_SIZE)
            except socket.timeout:
                continue
            except OSError as exc:
                with self._lock:
                    self._last_error = repr(exc)
                continue

            if len(payload) < 12:
                with self._lock:
                    self._invalid_packets += 1
                continue

            try:
                packet_number, _category_number, _partial_index, _partial_number, packet_type, packet_version = (
                    struct.unpack_from("<IIBBBB", payload, 0)
                )
            except struct.error as exc:
                with self._lock:
                    self._invalid_packets += 1
                    self._last_error = repr(exc)
                continue

            now_monotonic = time.perf_counter()
            now_utc = datetime.now(timezone.utc).isoformat(
                timespec="milliseconds"
            ).replace("+00:00", "Z")

            with self._lock:
                self._packets_received += 1

            if packet_type == PACKET_TYPE_CAR_PHYSICS:
                if packet_version != CAR_PHYSICS_VERSION:
                    with self._lock:
                        self._invalid_packets += 1
                        self._last_error = (
                            f"Unsupported eCarPhysics version: {packet_version}"
                        )
                    continue

                if len(payload) != CAR_PHYSICS_SIZE:
                    with self._lock:
                        self._invalid_packets += 1
                        self._last_error = (
                            f"Unexpected eCarPhysics size: {len(payload)}"
                        )
                    continue

                try:
                    parsed = self._parse_car_physics(payload)
                except Exception as exc:
                    with self._lock:
                        self._invalid_packets += 1
                        self._last_error = repr(exc)
                    continue

                with self._lock:
                    self._car_physics = parsed
                    self._car_physics_received_monotonic = now_monotonic
                    self._car_physics_received_utc = now_utc
                    self._car_physics_packet_number = packet_number
                    self._car_physics_tick_count = parsed.get("sTickCount")
                    self._car_physics_packets_received += 1
                    self._last_error = None

            elif packet_type == PACKET_TYPE_GAME_STATE:
                if packet_version != GAME_STATE_VERSION:
                    with self._lock:
                        self._invalid_packets += 1
                        self._last_error = (
                            f"Unsupported eGameState version: {packet_version}"
                        )
                    continue

                if len(payload) != GAME_STATE_SIZE:
                    with self._lock:
                        self._invalid_packets += 1
                        self._last_error = (
                            f"Unexpected eGameState size: {len(payload)}"
                        )
                    continue

                try:
                    parsed = self._parse_game_state(payload)
                except Exception as exc:
                    with self._lock:
                        self._invalid_packets += 1
                        self._last_error = repr(exc)
                    continue

                with self._lock:
                    self._game_state = parsed
                    self._game_state_received_monotonic = now_monotonic
                    self._game_state_received_utc = now_utc
                    self._game_state_packet_number = packet_number
                    self._game_state_packets_received += 1
                    self._last_error = None

        sock.close()

    @staticmethod
    def _parse_car_physics(payload):
        """Decode the 559-byte eCarPhysics packet."""
        data = {}

        def u8(offset):
            return payload[offset]

        def i8(offset):
            return struct.unpack_from("<b", payload, offset)[0]

        def u16(offset):
            return struct.unpack_from("<H", payload, offset)[0]

        def i16(offset):
            return struct.unpack_from("<h", payload, offset)[0]

        def u32(offset):
            return struct.unpack_from("<I", payload, offset)[0]

        def f32(offset):
            return struct.unpack_from("<f", payload, offset)[0]

        def f32_array(offset, count):
            return list(
                struct.unpack_from("<" + "f" * count, payload, offset)
            )

        def u16_array(offset, count):
            return list(
                struct.unpack_from("<" + "H" * count, payload, offset)
            )

        def i16_array(offset, count):
            return list(
                struct.unpack_from("<" + "h" * count, payload, offset)
            )

        data["sViewedParticipantIndex"] = i8(12)

        data["sUnfilteredThrottle"] = u8(13) / 255.0
        data["sUnfilteredBrake"] = u8(14) / 255.0
        data["sUnfilteredSteering"] = i8(15) / 127.0
        data["sUnfilteredClutch"] = u8(16) / 255.0

        data["sCarFlags"] = u8(17)

        data["sOilTempCelsius"] = i16(18)
        data["sOilPressureKPa"] = u16(20)
        data["sWaterTempCelsius"] = i16(22)
        data["sWaterPressureKPa"] = u16(24)
        data["sFuelPressureKPa"] = u16(26)

        data["sFuelCapacity"] = u8(28)
        data["sBrake"] = u8(29) / 255.0
        data["sThrottle"] = u8(30) / 255.0
        data["sClutch"] = u8(31) / 255.0

        data["sFuelLevel"] = f32(32)
        data["sSpeed"] = f32(36)
        data["sRpm"] = u16(40)
        data["sMaxRPM"] = u16(42)
        data["sSteering"] = i8(44) / 127.0

        gear_num_gears = u8(45)
        data["sGear"] = gear_num_gears & 0x0F
        data["sNumGears"] = (gear_num_gears >> 4) & 0x0F

        data["sBoostAmount"] = u8(46)
        data["sCrashState"] = u8(47)
        data["sOdometerKM"] = f32(48)

        data["sOrientation"] = f32_array(52, 3)
        data["sLocalVelocity"] = f32_array(64, 3)
        data["sWorldVelocity"] = f32_array(76, 3)
        data["sAngularVelocity"] = f32_array(88, 3)
        data["sLocalAcceleration"] = f32_array(100, 3)
        data["sWorldAcceleration"] = f32_array(112, 3)
        data["sExtentsCentre"] = f32_array(124, 3)

        data["sTyreFlags"] = [u8(136 + i) for i in range(4)]
        data["sTerrain"] = [u8(140 + i) for i in range(4)]

        data["sTyreY"] = f32_array(144, 4)
        data["sTyreRPS"] = f32_array(160, 4)
        data["sTyreTemp"] = [u8(176 + i) for i in range(4)]
        data["sTyreHeightAboveGround"] = f32_array(180, 4)

        data["sTyreWear"] = [u8(196 + i) / 255.0 for i in range(4)]
        data["sBrakeDamage"] = [u8(200 + i) / 255.0 for i in range(4)]
        data["sSuspensionDamage"] = [u8(204 + i) / 255.0 for i in range(4)]

        data["sBrakeTempCelsius"] = i16_array(208, 4)

        data["sTyreTreadTemp"] = u16_array(216, 4)
        data["sTyreLayerTemp"] = u16_array(224, 4)
        data["sTyreCarcassTemp"] = u16_array(232, 4)
        data["sTyreRimTemp"] = u16_array(240, 4)
        data["sTyreInternalAirTemp"] = u16_array(248, 4)

        # Canali aggiuntivi rispetto alla Shared Memory v5
        data["sTyreTempLeft"] = u16_array(256, 4)
        data["sTyreTempCenter"] = u16_array(264, 4)
        data["sTyreTempRight"] = u16_array(272, 4)

        data["sWheelLocalPositionY"] = f32_array(280, 4)
        data["sRideHeight"] = f32_array(296, 4)
        data["sSuspensionTravel"] = f32_array(312, 4)
        data["sSuspensionVelocity"] = f32_array(328, 4)
        data["sSuspensionRideHeight"] = u16_array(344, 4)
        data["sAirPressure"] = u16_array(352, 4)

        data["sEngineSpeed"] = f32(360)
        data["sEngineTorque"] = f32(364)

        data["sWings"] = [u8(368 + i) / 255.0 for i in range(2)]
        data["sHandBrake"] = u8(370) / 255.0

        data["sAeroDamage"] = u8(371) / 255.0
        data["sEngineDamage"] = u8(372) / 255.0

        data["sJoyPad0"] = u32(376)
        data["sDPad"] = u8(377)

        compounds_raw = struct.unpack_from("<160s", payload, 378)[0]

        data["sTyreCompound"] = [
            compounds_raw[
                i * TYRE_COMPOUND_NAME_LENGTH:(i + 1) * TYRE_COMPOUND_NAME_LENGTH
            ]
            .decode("ascii", errors="replace")
            .rstrip("\x00")
            for i in range(4)
        ]

        data["sTurboBoostPressure"] = f32(538)
        data["sFullPosition"] = f32_array(542, 3)
        data["sBrakeBias"] = u8(554) / 255.0
        data["sTickCount"] = u32(555)

        return data

    @staticmethod
    def _parse_game_state(payload):
        """Decode the 24-byte eGameState packet."""
        data = {}

        data["sBuildVersionNumber"] = struct.unpack_from("<H", payload, 12)[0]

        game_state = payload[15] & 0x07
        session_state = (payload[15] >> 3) & 0x07

        data["sGameState"] = game_state
        data["sSessionState"] = session_state

        data["sAmbientTemperature"] = struct.unpack_from("<b", payload, 16)[0]
        data["sTrackTemperature"] = struct.unpack_from("<b", payload, 17)[0]

        data["sRainDensity"] = payload[18] / 255.0
        data["sSnowDensity"] = payload[19] / 255.0

        data["sWindSpeed"] = struct.unpack_from("<b", payload, 20)[0]
        data["sWindDirectionX"] = struct.unpack_from("<b", payload, 21)[0] / 127.0
        data["sWindDirectionY"] = struct.unpack_from("<b", payload, 22)[0] / 127.0

        return data

    @staticmethod
    def _flatten(data, prefix=""):
        """Convert nested lists into scalar CSV-compatible fields."""
        output = {}

        for key, value in data.items():
            output_key = f"{prefix}{key}"

            if isinstance(value, list):
                for index, item in enumerate(value):
                    output[f"{output_key}_{index}"] = item
            else:
                output[output_key] = value

        return output


def main():
    """Simple diagnostic test."""
    receiver = PC2UdpReceiver()
    receiver.start()

    print("PC2 UDP receiver started.")
    print(f"Listening on UDP port {UDP_PORT}.")
    print("Start Project CARS 2 and enable UDP streaming.")
    print("Press Ctrl+C to stop.")

    try:
        while True:
            time.sleep(1.0)
            data = receiver.get_latest(max_age_s=0.200)

            print(
                "car physics:",
                data.get("udp_available"),
                "| age ms:",
                data.get("udp_age_ms"),
                "| packets:",
                data.get("udp_packets_received"),
                "| brake bias:",
                data.get("udp_sBrakeBias"),
                "| ride height FL:",
                data.get("udp_sRideHeight_0"),
            )

    except KeyboardInterrupt:
        pass
    finally:
        receiver.stop()
        print("Receiver stopped.")


if __name__ == "__main__":
    main()