import csv
import json
import math
import re
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from pc2_udp_receiver import PC2UdpReceiver

try:
    import carseour
except ImportError:
    carseour = None


FIELDS = [
    "timestamp_iso", "logger_time_s", "game_current_lap_time_s", "game_session_time_s",
    "lap_trigger", "lap_index", "lap_completed_count", "lap_distance",
    "speed_ms", "speed_kmh",

    "mVersion", "mBuildVersionNumber",
    "mGameState", "mSessionState", "mRaceState",
    "mViewedParticipantIndex", "mNumParticipants",

    "mUnfilteredThrottle", "mUnfilteredBrake", "mUnfilteredSteering", "mUnfilteredClutch",

    "mCarName", "mCarClassName",
    "mLapsInEvent", "mTrackLocation", "mTrackVariation", "mTrackLength",

    "mNumSectors", "mLapInvalidated",
    "mBestLapTime", "mLastLapTime", "mCurrentTime",
    "mSplitTimeAhead", "mSplitTimeBehind", "mSplitTime",
    "mEventTimeRemaining",

    "mPersonalFastestLapTime", "mWorldFastestLapTime",
    "mCurrentSector1Time", "mCurrentSector2Time", "mCurrentSector3Time",
    "mFastestSector1Time", "mFastestSector2Time", "mFastestSector3Time",
    "mPersonalFastestSector1Time", "mPersonalFastestSector2Time", "mPersonalFastestSector3Time",
    "mWorldFastestSector1Time", "mWorldFastestSector2Time", "mWorldFastestSector3Time",

    "mHighestFlagColour", "mHighestFlagReason",
    "mPitMode", "mPitSchedule",

    "mCarFlags",
    "mOilTempCelsius", "mOilPressureKPa",
    "mWaterTempCelsius", "mWaterPressureKPa",
    "mFuelPressureKPa", "mFuelLevel", "mFuelCapacity",

    "mSpeed", "mRpm", "mMaxRPM",
    "mBrake", "mThrottle", "mClutch", "mSteering",
    "mGear", "mNumGears", "mOdometerKM",
    "mAntiLockActive",

    "mLastOpponentCollisionIndex", "mLastOpponentCollisionMagnitude",
    "mBoostActive", "mBoostAmount",

    "mCrashState", "mAeroDamage", "mEngineDamage",

    "mAmbientTemperature", "mTrackTemperature",
    "mRainDensity", "mWindSpeed",
    "mWindDirectionX", "mWindDirectionY", "mCloudBrightness",
]

ARRAY_FIELDS = {
    "mOrientation": 3,
    "mLocalVelocity": 3,
    "mWorldVelocity": 3,
    "mAngularVelocity": 3,
    "mLocalAcceleration": 3,
    "mWorldAcceleration": 3,
    "mExtentsCentre": 3,

    "mTyreFlags": 4,
    "mTerrain": 4,
    "mTyreY": 4,
    "mTyreRPS": 4,
    "mTyreSlipSpeed": 4,
    "mTyreTemp": 4,
    "mTyreGrip": 4,
    "mTyreHeightAboveGround": 4,
    "mTyreLateralStiffness": 4,
    "mTyreWear": 4,
    "mBrakeDamage": 4,
    "mSuspensionDamage": 4,
    "mBrakeTempCelsius": 4,
    "mTyreTreadTemp": 4,
    "mTyreLayerTemp": 4,
    "mTyreCarcassTemp": 4,
    "mTyreRimTemp": 4,
    "mTyreInternalAirTemp": 4,
}
SCALAR_FIELDS = list(FIELDS[10:])

PLAYER_PARTICIPANT_FIELDS = [
    "player_mIsActive",
    "player_mName",
    "player_mWorldPosition_0",
    "player_mWorldPosition_1",
    "player_mWorldPosition_2",
    "player_mCurrentLapDistance",
    "player_mRacePosition",
    "player_mLapsCompleted",
    "player_mCurrentLap",
    "player_mCurrentSector",
]

FIELDS = FIELDS + [f"{base}_{i}" for base, count in ARRAY_FIELDS.items() for i in range(count)] + PLAYER_PARTICIPANT_FIELDS

UDP_FIELDS = [
    "udp_available",
    "udp_age_ms",
    "udp_receive_utc",
    "udp_packet_number",
    "udp_tick_count",
    "udp_packets_received",
    "udp_packets_dropped",
    "udp_is_stale",

    "sRideHeight_0", "sRideHeight_1", "sRideHeight_2", "sRideHeight_3",
    "sSuspensionRideHeight_0", "sSuspensionRideHeight_1",
    "sSuspensionRideHeight_2", "sSuspensionRideHeight_3",

    "sTyreTempLeft_0", "sTyreTempLeft_1", "sTyreTempLeft_2", "sTyreTempLeft_3",
    "sTyreTempCenter_0", "sTyreTempCenter_1", "sTyreTempCenter_2", "sTyreTempCenter_3",
    "sTyreTempRight_0", "sTyreTempRight_1", "sTyreTempRight_2", "sTyreTempRight_3",

    "sWheelLocalPositionY_0", "sWheelLocalPositionY_1",
    "sWheelLocalPositionY_2", "sWheelLocalPositionY_3",

    "sSuspensionTravel_0", "sSuspensionTravel_1",
    "sSuspensionTravel_2", "sSuspensionTravel_3",

    "sSuspensionVelocity_0", "sSuspensionVelocity_1",
    "sSuspensionVelocity_2", "sSuspensionVelocity_3",

    "sAirPressure_0", "sAirPressure_1", "sAirPressure_2", "sAirPressure_3",

    "sEngineSpeed",
    "sEngineTorque",
    "sWings_0", "sWings_1",
    "sHandBrake",

    "sFullPosition_0", "sFullPosition_1", "sFullPosition_2",

    "sBrakeBias",
    "sTurboBoostPressure",

    "sTyreCompound_0", "sTyreCompound_1",
    "sTyreCompound_2", "sTyreCompound_3",
]

FIELDS = FIELDS + UDP_FIELDS

GAMES = {
    "Project CARS 2": "Nel gioco imposta Shared Memory = Project CARS 2 in Options > System.",
    "Automobilista 2": "AMS2 usa la stessa famiglia di shared memory; verifica che la telemetria/shared memory sia attiva.",
}

SESSION_STATE_LABELS = {
    0: "unknown",
    1: "practice",
    2: "test",
    3: "qualifying",
    4: "formation",
    5: "race",
    6: "timeattack",
}

TEXT_FIELDS = {
    "timestamp_iso",
    "mTrackLocation", "mTrackVariation",
    "mCarName", "mCarClassName",
    "mTranslatedTrackLocation", "mTranslatedTrackVariation",
    "player_mName",
    "player_mCarNames", "player_mCarClassNames",
    "mTyreCompound_0", "mTyreCompound_1", "mTyreCompound_2", "mTyreCompound_3",
}

TEXT_FIELDS.update({
    "sTyreCompound_0",
    "sTyreCompound_1",
    "sTyreCompound_2",
    "sTyreCompound_3",
})

def utc_now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def safe_get(obj, name, default=None):
    try:
        return getattr(obj, name)
    except Exception:
        return default


def to_json_safe(value):
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace").rstrip("\x00")
    return value


def sanitize_filename_part(value, fallback="na"):
    value = to_json_safe(value)
    if value is None:
        return fallback
    value = str(value).strip().lower()
    if not value:
        return fallback
    value = value.replace("/", "-").replace("\\", "-")
    value = re.sub(r"\s+", "-", value)
    value = re.sub(r"[^a-z0-9._-]", "", value)
    value = re.sub(r"-+", "-", value).strip("-._")
    return value or fallback


def session_label(session_state):
    try:
        return SESSION_STATE_LABELS.get(int(session_state), f"session-{int(session_state)}")
    except Exception:
        return "session-unknown"


def build_session_basename(user_prefix, game):
    prefix = sanitize_filename_part(user_prefix, fallback="")
    track_loc = sanitize_filename_part(safe_get(game, "mTrackLocation", None), fallback="track")
    track_var = sanitize_filename_part(safe_get(game, "mTrackVariation", None), fallback="layout")
    car_name = sanitize_filename_part(safe_get(game, "mCarName", None), fallback="car")
    sess = session_label(safe_get(game, "mSessionState", None))
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    parts = []
    if prefix:
        parts.append(prefix)
    parts.extend([track_loc, track_var, car_name, sess, stamp])
    return "__".join(parts)


def to_numeric_string(value, default="0"):
    value = to_json_safe(value)
    if value is None:
        return default
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, (int, float)):
        if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
            return default
        return f"{value:.6f}"
    if isinstance(value, str):
        s = value.strip()
        if not s:
            return default
        if s.lower() in {"true", "false"}:
            return "1" if s.lower() == "true" else "0"
        try:
            x = float(s)
            if math.isnan(x) or math.isinf(x):
                return default
            return f"{x:.6f}"
        except ValueError:
            return default
    return default


def make_json_safe_row(row):
    return {k: to_json_safe(v) for k, v in row.items()}


def extract_player_participant(game):
    out = {name: None for name in PLAYER_PARTICIPANT_FIELDS}
    idx = safe_get(game, "mViewedParticipantIndex", -1)
    participants = safe_get(game, "mParticipantInfo", None)
    try:
        idx = int(idx)
    except (TypeError, ValueError):
        return out
    if participants is None or idx < 0:
        return out
    try:
        p = participants[idx]
    except Exception:
        return out
    out["player_mIsActive"] = safe_get(p, "mIsActive", None)
    out["player_mName"] = to_json_safe(safe_get(p, "mName", None))
    out["player_mCurrentLapDistance"] = safe_get(p, "mCurrentLapDistance", None)
    out["player_mRacePosition"] = safe_get(p, "mRacePosition", None)
    out["player_mLapsCompleted"] = safe_get(p, "mLapsCompleted", None)
    out["player_mCurrentLap"] = safe_get(p, "mCurrentLap", None)
    out["player_mCurrentSector"] = safe_get(p, "mCurrentSector", None)
    wp = safe_get(p, "mWorldPosition", None)
    for i in range(3):
        try:
            out[f"player_mWorldPosition_{i}"] = wp[i] if wp is not None else None
        except Exception:
            out[f"player_mWorldPosition_{i}"] = None
    return out

class GameTimeTracker:
    def __init__(self):
        self.session_time = 0.0
        self.last_lap_time = None
        self.last_current_lap = None
        self.initialized = False

    def update(self, game):
        current_lap_time = safe_get(game, "mCurrentTime", None)

        participant_index = safe_get(game, "mViewedParticipantIndex", -1)
        participants = safe_get(game, "mParticipantInfo", None)

        current_lap_idx = None
        lap_distance = None

        try: 
            participant_index = int(participant_index)
            if participants is not None and participant_index >= 0:
                participant = participants[participant_index]
                current_lap_idx = safe_get(participant, "mCurrentLap", None)
                lap_distance = safe_get(participant, "mCurrentLapDistance", None)
        except (TypeError, ValueError, IndexError):
            current_lap_idx = None
            lap_distance = None

        try:
            current_lap_time = float(current_lap_time)
            if math.isnan(current_lap_time) or math.isinf(current_lap_time) or current_lap_time < 0:
                current_lap_time = 0.0
        except (TypeError, ValueError):
            current_lap_time = 0.0

        try:
            current_lap_idx = int(current_lap_idx)
        except (TypeError, ValueError):
            current_lap_idx = None

        try:
            lap_distance = float(lap_distance)
            if math.isnan(lap_distance) or math.isinf(lap_distance):
                lap_distance = None
        except (TypeError, ValueError):
            lap_distance = None

        lap_trigger = 0

        if not self.initialized:
            self.initialized = True
            self.last_lap_time = current_lap_time
            self.last_current_lap = current_lap_idx
            self.session_time = current_lap_time

            lap_completed_count = max((current_lap_idx or 1) - 1, 0) if current_lap_idx is not None else 0
            return current_lap_time, self.session_time, lap_trigger, current_lap_idx, lap_completed_count, lap_distance

        delta = current_lap_time - (self.last_lap_time if self.last_lap_time is not None else current_lap_time)

        if (
            current_lap_idx is not None
            and self.last_current_lap is not None
            and current_lap_idx != self.last_current_lap
        ):
            lap_trigger = 1

            if current_lap_idx > self.last_current_lap:
                delta = current_lap_time
            elif delta < 0.0:
                delta = 0.0

        elif delta < -1.0:
            delta = current_lap_time
        elif delta < 0.0:
            delta = 0.0

        self.session_time += delta
        self.last_lap_time = current_lap_time
        self.last_current_lap = current_lap_idx

        lap_completed_count = max((current_lap_idx or 1) - 1, 0) if current_lap_idx is not None else 0
        return current_lap_time, self.session_time, lap_trigger, current_lap_idx, lap_completed_count, lap_distance

def extract_row(game, t0, game_time_tracker):
    game_current_lap_time_s, game_session_time_s, lap_trigger, lap_index, lap_completed_count, lap_distance = game_time_tracker.update(game)
    row = {
        "timestamp_iso": utc_now_iso(),
        "logger_time_s": round(time.time() - t0, 3),
        "game_current_lap_time_s": round(game_current_lap_time_s, 3),
        "game_session_time_s": round(game_session_time_s, 3),
        "lap_trigger": lap_trigger,
        "lap_index": lap_index,
        "lap_completed_count": lap_completed_count,
        "lap_distance": None if lap_distance is None else round(lap_distance, 3),
    }
    speed_ms = safe_get(game, "mSpeed", None)
    row["speed_ms"] = speed_ms
    row["speed_kmh"] = None if speed_ms is None else round(speed_ms * 3.6, 3)

    for name in SCALAR_FIELDS:
        if name == "mCurrentTime":
            row[name] = game_current_lap_time_s
        else:
            row[name] = to_json_safe(safe_get(game, name, None))

    for base_name, count in ARRAY_FIELDS.items():
        arr = safe_get(game, base_name, None)
        for i in range(count):
            value = None
            try:
                if arr is not None:
                    value = arr[i]
            except Exception:
                value = None
            row[f"{base_name}_{i}"] = to_json_safe(value)

    row.update(extract_player_participant(game))
    return row


def build_motec_csv(source_csv: Path, target_csv: Path):
    with source_csv.open("r", encoding="utf-8", newline="") as fin:
        reader = csv.DictReader(fin)
        fieldnames = reader.fieldnames or []
        if "game_session_time_s" not in fieldnames:
            raise ValueError("Nel CSV sorgente manca la colonna game_session_time_s")
        numeric_fields = [f for f in fieldnames if f not in TEXT_FIELDS and f != "game_session_time_s"]
        motec_fields = ["time"] + numeric_fields
        with target_csv.open("w", encoding="utf-8", newline="") as fout:
            writer = csv.DictWriter(fout, fieldnames=motec_fields, extrasaction="ignore")
            writer.writeheader()
            for row in reader:
                out = {"time": to_numeric_string(row.get("game_session_time_s"), default="0")}
                for f in numeric_fields:
                    out[f] = to_numeric_string(row.get(f), default="0")
                writer.writerow(out)


def build_manifest(base_name, user_prefix, game_name, sample_rate_hz, sample_count, started_at_utc, ended_at_utc, output_dir, files_dict, first_row, last_row):
    duration_s = 0.0
    try:
        duration_s = max(0.0, float(last_row.get("game_session_time_s", 0.0)))
    except Exception:
        duration_s = 0.0

    manifest = {
        "schema_version": "1.2",
        "document_type": "sim_session_manifest",
        "generator": {
            "app_name": "sim_telemetry_logger",
            "app_version": "0.4.0",
            "created_at_utc": ended_at_utc,
        },
        "session": {
            "session_id": base_name,
            "user_prefix": to_json_safe(user_prefix) or "",
            "started_at_utc": started_at_utc,
            "ended_at_utc": ended_at_utc,
            "duration_game_session_s": round(duration_s, 3),
            "sample_rate_hz": sample_rate_hz,
            "sample_count": sample_count,
            "game": game_name,
            "shared_memory_mode": game_name,
            "session_type": session_label(first_row.get("mSessionState")),
            "game_state_on_start": first_row.get("mGameState"),
            "time_fields": {
                "logger_time_field": "logger_time_s",
                "game_current_lap_time_field": "game_current_lap_time_s",
                "game_session_time_field": "game_session_time_s"
            },
            "lap_fields": {
                "lap_trigger_field": "lap_trigger",
                "lap_index_field": "lap_index",
                "lap_completed_count_field": "lap_completed_count",
                "lap_distance_field": "lap_distance"
            }
        },
        "vehicle": {
            "car_name": first_row.get("mCarName"),
            "car_class": first_row.get("mCarClassName"),
            "num_gears": first_row.get("mNumGears"),
            "max_rpm": first_row.get("mMaxRPM"),
        },
        "track": {
            "location": first_row.get("mTrackLocation"),
            "variation": first_row.get("mTrackVariation"),
            "length_m": first_row.get("mTrackLength"),
            "translated_location": first_row.get("mTranslatedTrackLocation"),
            "translated_variation": first_row.get("mTranslatedTrackVariation"),
        },
        "environment": {
            "ambient_temp_c": first_row.get("mAmbientTemperature"),
            "track_temp_c": first_row.get("mTrackTemperature"),
            "rain_density": first_row.get("mRainDensity"),
            "wind_speed": first_row.get("mWindSpeed"),
            "snow_density": first_row.get("sSnowDensity"),
        },
        "driver": {
            "name": first_row.get("player_mName"),
            "viewed_participant_index": first_row.get("mViewedParticipantIndex"),
        },
        "source": {
            "telemetry_transport": "shared_memory",
            "requires_game_setting": f"Shared Memory = {game_name}",
            "telemetry_transport": "shared_memory_v5_plus_udp_car_physics",
            "udp_port": 5606,
            "udp_packet": "eCarPhysics_v2",
        },
        "files": files_dict,
        "paths": {
            "output_dir": str(output_dir),
        },
        
        "notes": "",
    }
    return manifest

def add_udp_data(row, udp_receiver, rate_hz):
    max_age_s = max(0.050, 1.5 / max(rate_hz, 1.0))
    udp = udp_receiver.get_latest(max_age_s=max_age_s)

    row["udp_available"] = 1 if udp is not None else 0

    if udp is None:
        return row

    for key, value in udp.items():
        if isinstance(value, list):
            for i, item in enumerate(value):
                row[f"{key}_{i}"] = item
        else:
            row[key] = value
    return row


class TelemetryGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Sim Telemetry Logger + Game Time + Lap Channels")
        self.root.geometry("1000x860")
        self.root.minsize(900, 780)

        self.output_dir = tk.StringVar(value=str(Path.home()))
        self.file_prefix = tk.StringVar(value="")
        self.game_var = tk.StringVar(value="Project CARS 2")
        self.rate_var = tk.StringVar(value="20")
        self.format_var = tk.StringVar(value="both")
        self.driver_name = tk.StringVar(value="")
        self.session_name = tk.StringVar(value="")
        self.vehicle_comment = tk.StringVar(value="")
        self.status_var = tk.StringVar(value="Pronto")
        self.samples_var = tk.StringVar(value="0")
        self.file_var = tk.StringVar(value="Nessun file attivo")
        self.preview_name_var = tk.StringVar(value="prefisso-opzionale__track__layout__car__session__YYYYMMDD_HHMMSS")
        self.convert_to_motec = tk.BooleanVar(value=True)
        self.motec_repo_dir = tk.StringVar(value="C:\\Users\\lemon\\Documents\\Engineering\\VSCode projects\\PC2 Logger\\MotecLogGenerator")
        self.recording = False
        self.stop_event = threading.Event()
        self.worker = None

        self._build_ui()
        self._refresh_hint()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def _build_ui(self):
        pad = {"padx": 10, "pady": 7}
        main = ttk.Frame(self.root, padding=16)
        main.pack(fill="both", expand=True)

        ttk.Label(main, text="Sim Telemetry Logger con tempi gioco e canali lap", font=("Segoe UI", 16, "bold")).pack(anchor="w", pady=(0, 12))

        form = ttk.Frame(main)
        form.pack(fill="x")
        form.columnconfigure(1, weight=1)

        ttk.Label(form, text="Gioco").grid(row=0, column=0, sticky="w", **pad)
        combo = ttk.Combobox(form, textvariable=self.game_var, values=list(GAMES.keys()), state="readonly")
        combo.grid(row=0, column=1, sticky="ew", **pad)
        combo.bind("<<ComboboxSelected>>", lambda e: self._refresh_hint())

        ttk.Label(form, text="Cartella log").grid(row=1, column=0, sticky="w", **pad)
        ttk.Entry(form, textvariable=self.output_dir).grid(row=1, column=1, sticky="ew", **pad)
        ttk.Button(form, text="Sfoglia...", command=self.choose_folder).grid(row=1, column=2, sticky="ew", **pad)

        ttk.Label(form, text="Prefisso utente opzionale").grid(row=2, column=0, sticky="w", **pad)
        prefix_entry = ttk.Entry(form, textvariable=self.file_prefix)
        prefix_entry.grid(row=2, column=1, sticky="ew", **pad)
        prefix_entry.bind("<KeyRelease>", lambda e: self.update_preview_name())

        ttk.Label(form, text="Frequenza [Hz]").grid(row=3, column=0, sticky="w", **pad)
        ttk.Entry(form, textvariable=self.rate_var).grid(row=3, column=1, sticky="ew", **pad)

        ttk.Label(form, text="Formato log").grid(row=4, column=0, sticky="w", **pad)
        ttk.Combobox(form, textvariable=self.format_var, values=["csv", "jsonl", "both"], state="readonly").grid(row=4, column=1, sticky="ew", **pad)

        ttk.Label(form, text="Nome pilota").grid(row=5, column=0, sticky="w", **pad)
        ttk.Entry(form, textvariable=self.driver_name).grid(row=5, column=1, sticky="ew", **pad)

        ttk.Label(form, text="Nome sessione").grid(row=6, column=0, sticky="w", **pad)
        ttk.Entry(form, textvariable=self.session_name).grid(row=6, column=1, sticky="ew", **pad)

        ttk.Label(form, text="Note veicolo").grid(row=7, column=0, sticky="w", **pad)
        ttk.Entry(form, textvariable=self.vehicle_comment).grid(row=7, column=1, sticky="ew", **pad)

        preview_frame = ttk.LabelFrame(main, text="Tempi, lap e naming", padding=10)
        preview_frame.pack(fill="x", pady=(8, 10))
        ttk.Label(preview_frame, textvariable=self.preview_name_var, foreground="#1f4e79", wraplength=930).pack(anchor="w")
        ttk.Label(preview_frame, text="CSV con: logger_time_s, game_current_lap_time_s, game_session_time_s, lap_trigger, lap_index, lap_completed_count, lap_distance. Export MoTeC usa game_session_time_s come asse tempo.", foreground="#666666", wraplength=930).pack(anchor="w", pady=(6, 0))

        motec_frame = ttk.LabelFrame(main, text="Integrazione MoTeC", padding=10)
        motec_frame.pack(fill="x", pady=(0, 10))
        motec_frame.columnconfigure(1, weight=1)

        ttk.Checkbutton(motec_frame, text="Converti automaticamente in .ld a fine acquisizione", variable=self.convert_to_motec).grid(row=0, column=0, columnspan=3, sticky="w", **pad)
        ttk.Label(motec_frame, text="Cartella MotecLogGenerator").grid(row=1, column=0, sticky="w", **pad)
        ttk.Entry(motec_frame, textvariable=self.motec_repo_dir).grid(row=1, column=1, sticky="ew", **pad)
        ttk.Button(motec_frame, text="Sfoglia...", command=self.choose_motec_folder).grid(row=1, column=2, sticky="ew", **pad)

        self.hint_label = ttk.Label(main, text="", foreground="#44546a", wraplength=940, justify="left")
        self.hint_label.pack(fill="x", pady=(0, 8))

        status_frame = ttk.LabelFrame(main, text="Stato", padding=12)
        status_frame.pack(fill="x", pady=(4, 10))
        status_frame.columnconfigure(1, weight=1)
        ttk.Label(status_frame, text="Stato acquisizione").grid(row=0, column=0, sticky="w", **pad)
        ttk.Label(status_frame, textvariable=self.status_var).grid(row=0, column=1, sticky="w", **pad)
        ttk.Label(status_frame, text="Campioni scritti").grid(row=1, column=0, sticky="w", **pad)
        ttk.Label(status_frame, textvariable=self.samples_var).grid(row=1, column=1, sticky="w", **pad)
        ttk.Label(status_frame, text="File attivo").grid(row=2, column=0, sticky="w", **pad)
        ttk.Label(status_frame, textvariable=self.file_var, wraplength=780).grid(row=2, column=1, sticky="w", **pad)

        buttons = ttk.Frame(main)
        buttons.pack(fill="x", pady=(0, 10))
        self.start_button = ttk.Button(buttons, text="Start", command=self.start_logging)
        self.start_button.pack(side="left", padx=(0, 8))
        self.stop_button = ttk.Button(buttons, text="Stop", command=self.stop_logging, state="disabled")
        self.stop_button.pack(side="left")

        ttk.Label(main, text="Log eventi").pack(anchor="w")
        self.log_box = tk.Text(main, height=15, wrap="word", state="disabled")
        self.log_box.pack(fill="both", expand=True, pady=(6, 0))

    def _refresh_hint(self):
        self.hint_label.config(text=GAMES.get(self.game_var.get(), ""))
        self.update_preview_name()

    def update_preview_name(self):
        prefix = sanitize_filename_part(self.file_prefix.get(), fallback="")
        parts = []
        if prefix:
            parts.append(prefix)
        parts.extend(["track", "layout", "car", "session", datetime.now().strftime("%Y%m%d_%H%M%S")])
        self.preview_name_var.set("__".join(parts))

    def _log(self, text):
        ts = datetime.now().strftime("%H:%M:%S")
        self.log_box.configure(state="normal")
        self.log_box.insert("end", f"[{ts}] {text}\n")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def choose_folder(self):
        folder = filedialog.askdirectory(title="Scegli cartella log", initialdir=self.output_dir.get())
        if folder:
            self.output_dir.set(folder)
            self._log(f"Cartella log: {folder}")

    def choose_motec_folder(self):
        folder = filedialog.askdirectory(title="Seleziona cartella di MotecLogGenerator")
        if folder:
            self.motec_repo_dir.set(folder)
            self._log(f"Cartella MotecLogGenerator: {folder}")

    def _set_recording(self, active):
        self.recording = active
        self.start_button.config(state="disabled" if active else "normal")
        self.stop_button.config(state="normal" if active else "disabled")

    def is_actively_driving(self, game):
        state = safe_get(game, "mGameState", None)
        try:
            return int(state) == 2
        except (TypeError, ValueError):
            return False

    def start_logging(self):
        if carseour is None:
            messagebox.showerror("Modulo mancante", "Manca il modulo carseour. Installa con:\npy -m pip install https://github.com/matslindh/carseour/zipball/master")
            return

        try:
            rate = float(self.rate_var.get())
            if rate <= 0:
                raise ValueError
        except ValueError:
            messagebox.showwarning("Frequenza", "Inserisci una frequenza valida, ad esempio 20.")
            return

        if self.convert_to_motec.get():
            repo = Path(self.motec_repo_dir.get().strip())
            if not repo.exists() or not (repo / "motec_log_generator.py").exists():
                messagebox.showwarning("MotecLogGenerator", "Se hai attivato la conversione .ld, devi indicare la cartella che contiene motec_log_generator.py")
                return

        out_dir = Path(self.output_dir.get().strip())
        out_dir.mkdir(parents=True, exist_ok=True)
        self.stop_event.clear()
        self.samples_var.set("0")
        self.status_var.set(f"Registrazione in corso ({self.game_var.get()})")
        self._set_recording(True)
        self._log(f"Avvio acquisizione per {self.game_var.get()}")
        self.worker = threading.Thread(target=self._run_logger, args=(out_dir, self.file_prefix.get(), rate, self.format_var.get()), daemon=True)
        self.worker.start()

    def stop_logging(self):
        if self.recording:
            self.stop_event.set()
            self.status_var.set("Arresto in corso...")
            self._log("Richiesta stop inviata")

    def _run_logger(self, out_dir, user_prefix, rate, fmt):
        csv_path = None
        jsonl_path = None
        motec_csv_path = None
        ld_path = None
        manifest_path = None
        interval = 1.0 / max(rate, 0.1)
        t0 = time.time()
        csv_file = None
        jsonl_file = None
        writer = None
        samples = 0
        base_name = None
        started_at_utc = None
        first_row = None
        last_row = None
        game_time_tracker = GameTimeTracker()
        udp_receiver = PC2UdpReceiver()
        udp_receiver.start()

        try:
            active_path = out_dir / "waiting_for_session.txt"
            self.root.after(0, lambda: self.file_var.set(str(active_path)))
            self.root.after(0, lambda: self._log("In attesa di una sessione attiva per generare il nome file automatico"))

            while not self.stop_event.is_set():
                loop_start = time.time()
                game_data = carseour.snapshot()

                if not self.is_actively_driving(game_data):
                    self.root.after(0, lambda: self.status_var.set("In attesa di sessione attiva"))
                    time.sleep(interval)
                    continue

                if base_name is None:
                    base_name = build_session_basename(user_prefix, game_data)
                    csv_path = out_dir / f"{base_name}.csv"
                    jsonl_path = out_dir / f"{base_name}.jsonl"
                    motec_csv_path = out_dir / f"{base_name}_motec.csv"
                    ld_path = out_dir / f"{base_name}.ld"
                    manifest_path = out_dir / f"{base_name}_manifest.json"
                    started_at_utc = utc_now_iso()

                    if fmt in ("csv", "both"):
                        csv_file = csv_path.open("w", newline="", encoding="utf-8")
                        writer = csv.DictWriter(csv_file, fieldnames=FIELDS, extrasaction="ignore")
                        writer.writeheader()
                    if fmt in ("jsonl", "both"):
                        jsonl_file = jsonl_path.open("w", encoding="utf-8")

                    shown_path = csv_path if fmt != "jsonl" else jsonl_path
                    self.root.after(0, lambda p=shown_path: self.file_var.set(str(p)))
                    self.root.after(0, lambda n=base_name: self._log(f"Nome file automatico: {n}"))

                udp_data = udp_receiver.get_latest(
                    max_age_s=max(0.050, 1.5 / max(rate, 1.0))
                    )
                row = extract_row(game_data, t0, game_time_tracker)
                row.update(udp_data)
                if first_row is None:
                    first_row = dict(row)
                last_row = dict(row)

                if writer:
                    writer.writerow(row)
                if jsonl_file:
                    jsonl_file.write(json.dumps(make_json_safe_row(row), ensure_ascii=False) + "\n")

                samples += 1
                if samples % 5 == 0:
                    self.root.after(0, lambda s=samples: self.samples_var.set(str(s)))
                self.root.after(0, lambda: self.status_var.set(f"Registrazione in corso ({self.game_var.get()})"))

                elapsed = time.time() - loop_start
                time.sleep(max(0.0, interval - elapsed))

            if csv_file:
                csv_file.flush()
            if jsonl_file:
                jsonl_file.flush()

            self.root.after(0, lambda: self.samples_var.set(str(samples)))
            self.root.after(0, lambda: self.status_var.set("Registrazione terminata"))
            self.root.after(0, lambda: self._log(f"Campioni salvati: {samples}"))

            files_dict = {
                "base_name": base_name,
                "csv": csv_path.name if csv_path and csv_path.exists() else None,
                "jsonl": jsonl_path.name if jsonl_path and jsonl_path.exists() else None,
                "motec_csv": None,
                "ld": None,
                "ldx": None,
                "manifest": manifest_path.name if manifest_path else None,
            }

            if self.convert_to_motec.get() and base_name is not None:
                if not csv_path or not csv_path.exists():
                    raise RuntimeError("Per creare il file .ld è necessario salvare anche il CSV.")

                self.root.after(0, lambda: self.status_var.set("Conversione MoTeC in corso..."))
                self.root.after(0, lambda: self._log("Genero CSV compatibile per MotecLogGenerator"))

                build_motec_csv(csv_path, motec_csv_path)
                files_dict["motec_csv"] = motec_csv_path.name if motec_csv_path.exists() else None

                repo = Path(self.motec_repo_dir.get().strip())
                script = repo / "motec_log_generator.py"

                car_name = str(first_row.get("mCarName") or "")
                track_name = str(first_row.get("mTrackLocation") or "")
                track_variation = str(first_row.get("mTrackVariation") or "")
                track_length = first_row.get("mTrackLength")

                try:
                    track_length_m = float(track_length)
                except (TypeError, ValueError):
                    track_length_m = 0.0

                long_comment = (
                    f"Track: {track_name} ({track_variation}) | "
                    f"Track length: {track_length_m:.0f} m | "
                    f"Car: {car_name} | "
                    f"Session: {self.session_name.get()} | "
                    f"Recorded with Sim Telemetry Logger"
                )

                cmd = [
                    sys.executable,
                    str(script),
                    str(motec_csv_path),
                    "CSV",
                    "--output", str(ld_path),
                    "--frequency", str(int(max(rate, 1))),
                    "--driver", self.driver_name.get(),
                    "--vehicle_id", car_name,
                    "--vehicle_type", str(first_row.get("mCarClassName") or ""),
                    "--vehicle_comment", self.vehicle_comment.get(),
                    "--venue_name", track_name,
                    "--event_name", self.session_name.get(),
                    "--long_comment", long_comment,
                ]

                self.root.after(0, lambda: self._log("Lancio MotecLogGenerator per creare .ld e .ldx"))

                result = subprocess.run(cmd, cwd=str(repo), capture_output=True, text=True)

                if result.returncode != 0:
                    raise RuntimeError(
                        (result.stderr or result.stdout or "Errore sconosciuto in MotecLogGenerator").strip()
                    )

                ldx_path = ld_path.with_suffix(".ldx")

                files_dict["ld"] = ld_path.name if ld_path.exists() else None
                files_dict["ldx"] = ldx_path.name if ldx_path.exists() else None

                self.root.after(0, lambda: self.status_var.set("File .ld e .ldx creati"))
                self.root.after(0, lambda: self.file_var.set(str(ld_path)))
                self.root.after(0, lambda: self._log(f"Creato file MoTeC: {ld_path}"))
                self.root.after(0, lambda: self._log(f"Creato file lap beacon: {ldx_path}"))

            if base_name is not None and first_row is not None and last_row is not None and manifest_path is not None:
                ended_at_utc = utc_now_iso()
                manifest = build_manifest(
                    base_name=base_name,
                    user_prefix=user_prefix,
                    game_name=self.game_var.get(),
                    sample_rate_hz=rate,
                    sample_count=samples,
                    started_at_utc=started_at_utc,
                    ended_at_utc=ended_at_utc,
                    output_dir=out_dir,
                    files_dict=files_dict,
                    first_row=first_row,
                    last_row=last_row,
                )
                manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
                self.root.after(0, lambda: self._log(f"Creato manifest JSON: {manifest_path}"))

        except Exception as exc:
            self.root.after(0, lambda e=exc: self._handle_error(e))
        finally:
            if csv_file:
                csv_file.close()
            if jsonl_file:
                jsonl_file.close()
            self.root.after(0, lambda: self._set_recording(False))
            udp_receiver.stop()
        

    def _handle_error(self, exc):
        self.status_var.set("Errore")
        self._log(f"Errore: {exc}")
        messagebox.showerror("Errore", str(exc))

    def on_close(self):
        if self.recording:
            if not messagebox.askyesno("Chiudere?", "La registrazione è attiva. Vuoi fermarla e chiudere?"):
                return
            self.stop_event.set()
            time.sleep(0.3)
        self.root.destroy()


def main():
    root = tk.Tk()
    try:
        style = ttk.Style()
        if "vista" in style.theme_names():
            style.theme_use("vista")
    except Exception:
        pass
    TelemetryGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
