import csv
import json
import math
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

try:
    import carseour
except ImportError:
    carseour = None

FIELDS = [
    "timestamp_iso", "time_s", "speed_ms", "speed_kmh",
    "mVersion", "mBuildVersionNumber",
    "mGameState", "mSessionState", "mRaceState",
    "mViewedParticipantIndex", "mNumParticipants",
    "mUnfilteredThrottle", "mUnfilteredBrake", "mUnfilteredSteering", "mUnfilteredClutch",
    "mCarName", "mCarClassName",
    "mLapsInEvent", "mTrackLocation", "mTrackVariation", "mTrackLength",
    "mNumSectors", "mLapInvalidated", "mBestLapTime", "mLastLapTime", "mCurrentTime",
    "mSplitTimeAhead", "mSplitTimeBehind", "mSplitTime", "mEventTimeRemaining",
    "mPersonalFastestLapTime", "mWorldFastestLapTime",
    "mCurrentSector1Time", "mCurrentSector2Time", "mCurrentSector3Time",
    "mFastestSector1Time", "mFastestSector2Time", "mFastestSector3Time",
    "mPersonalFastestSector1Time", "mPersonalFastestSector2Time", "mPersonalFastestSector3Time",
    "mWorldFastestSector1Time", "mWorldFastestSector2Time", "mWorldFastestSector3Time",
    "mHighestFlagColour", "mHighestFlagReason",
    "mPitMode", "mPitSchedule",
    "mCarFlags", "mOilTempCelsius", "mOilPressureKPa", "mWaterTempCelsius", "mWaterPressureKPa",
    "mFuelPressureKPa", "mFuelLevel", "mFuelCapacity", "mSpeed", "mRpm", "mMaxRPM",
    "mBrake", "mThrottle", "mClutch", "mSteering", "mGear", "mNumGears", "mOdometerKM",
    "mAntiLockActive", "mLastOpponentCollisionIndex", "mLastOpponentCollisionMagnitude",
    "mBoostActive", "mBoostAmount",
    "mCrashState", "mAeroDamage", "mEngineDamage",
    "mAmbientTemperature", "mTrackTemperature", "mRainDensity", "mWindSpeed",
    "mWindDirectionX", "mWindDirectionY", "mCloudBrightness",
    "mSequenceNumber",
    "mEngineSpeed", "mEngineTorque", "mHandBrake",
    "mEnforcedPitStopLap", "mTranslatedTrackLocation", "mTranslatedTrackVariation",
    "mBrakeBias", "mTurboBoostPressure", "mSnowDensity",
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
    "mWheelLocalPositionY": 4,
    "mSuspensionTravel": 4,
    "mSuspensionVelocity": 4,
    "mAirPressure": 4,
    "mWings": 2,
    "mTyreCompound": 4,
}

SCALAR_FIELDS = list(FIELDS[4:])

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

PLAYER_INDEXED_FIELDS = [
    "mCurrentSector1Times",
    "mCurrentSector2Times",
    "mCurrentSector3Times",
    "mFastestSector1Times",
    "mFastestSector2Times",
    "mFastestSector3Times",
    "mFastestLapTimes",
    "mLastLapTimes",
    "mLapsInvalidated",
    "mRaceStates",
    "mPitModes",
    "mSpeeds",
    "mCarNames",
    "mCarClassNames",
    "mPitSchedules",
    "mHighestFlagColours",
    "mHighestFlagReasons",
    "mNationalities",
]

PLAYER_INDEXED_OUTPUT_FIELDS = [f"player_{name}" for name in PLAYER_INDEXED_FIELDS]
FIELDS = FIELDS + [f"{base}_{i}" for base, count in ARRAY_FIELDS.items() for i in range(count)] + PLAYER_PARTICIPANT_FIELDS + PLAYER_INDEXED_OUTPUT_FIELDS

GAMES = {
    "Project CARS 2": "Nel gioco imposta Shared Memory = Project CARS 2 in Options > System.",
    "Automobilista 2": "AMS2 usa la stessa famiglia di shared memory; verifica che la telemetria/shared memory sia attiva.",
}

GAME_STATE_LABELS = {
    0: "Exited",
    1: "Front End",
    2: "Playing",
    3: "Paused",
    4: "In Menu (time ticking)",
    5: "Restarting",
    6: "Replay",
    7: "Front End Replay",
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


def safe_get(obj, name, default=None):
    try:
        return getattr(obj, name)
    except Exception:
        return default


def to_json_safe(value):
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace").rstrip("\x00")
    return value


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


def extract_player_indexed_fields(game):
    out = {f"player_{name}": None for name in PLAYER_INDEXED_FIELDS}
    idx = safe_get(game, "mViewedParticipantIndex", -1)
    try:
        idx = int(idx)
    except (TypeError, ValueError):
        return out
    if idx < 0:
        return out
    for name in PLAYER_INDEXED_FIELDS:
        arr = safe_get(game, name, None)
        try:
            value = arr[idx] if arr is not None else None
        except Exception:
            value = None
        out[f"player_{name}"] = to_json_safe(value)
    return out


def extract_row(game, t0):
    row = {
        "timestamp_iso": datetime.utcnow().isoformat(timespec="milliseconds") + "Z",
        "time_s": round(time.time() - t0, 3),
    }
    speed_ms = safe_get(game, "mSpeed", None)
    row["speed_ms"] = speed_ms
    row["speed_kmh"] = None if speed_ms is None else round(speed_ms * 3.6, 3)

    for name in SCALAR_FIELDS:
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
    row.update(extract_player_indexed_fields(game))
    return row


def build_motec_csv(source_csv: Path, target_csv: Path):
    with source_csv.open("r", encoding="utf-8", newline="") as fin:
        reader = csv.DictReader(fin)
        fieldnames = reader.fieldnames or []
        if "time_s" not in fieldnames:
            raise ValueError("Nel CSV sorgente manca la colonna time_s")
        numeric_fields = [f for f in fieldnames if f not in TEXT_FIELDS and f != "time_s"]
        motec_fields = ["time"] + numeric_fields
        with target_csv.open("w", encoding="utf-8", newline="") as fout:
            writer = csv.DictWriter(fout, fieldnames=motec_fields, extrasaction="ignore")
            writer.writeheader()
            for row in reader:
                out = {"time": to_numeric_string(row.get("time_s"), default="0")}
                for f in numeric_fields:
                    out[f] = to_numeric_string(row.get(f), default="0")
                writer.writerow(out)


class TelemetryGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Sim Telemetry Logger + MoTeC + Live")
        self.root.geometry("1000x880")
        self.root.minsize(900, 780)

        self.output_dir = tk.StringVar(value=str(Path.home()))
        self.file_prefix = tk.StringVar(value="sessione_test")
        self.game_var = tk.StringVar(value="Project CARS 2")
        self.rate_var = tk.StringVar(value="20")
        self.format_var = tk.StringVar(value="both")
        self.status_var = tk.StringVar(value="Pronto")
        self.samples_var = tk.StringVar(value="0")
        self.file_var = tk.StringVar(value="Nessun file attivo")
        self.convert_to_motec = tk.BooleanVar(value=True)
        self.motec_repo_dir = tk.StringVar(value="")
        self.recording = False
        self.stop_event = threading.Event()
        self.worker = None

        self.live_vars = {
            "state": tk.StringVar(value="-"),
            "track": tk.StringVar(value="-"),
            "car": tk.StringVar(value="-"),
            "driver": tk.StringVar(value="-"),
            "speed": tk.StringVar(value="-"),
            "gear": tk.StringVar(value="-"),
            "rpm": tk.StringVar(value="-"),
            "throttle": tk.StringVar(value="-"),
            "brake": tk.StringVar(value="-"),
            "clutch": tk.StringVar(value="-"),
            "steering": tk.StringVar(value="-"),
            "lap_distance": tk.StringVar(value="-"),
            "lap_current": tk.StringVar(value="-"),
            "lap_best": tk.StringVar(value="-"),
            "lap_last": tk.StringVar(value="-"),
            "sector": tk.StringVar(value="-"),
            "position": tk.StringVar(value="-"),
            "fuel": tk.StringVar(value="-"),
            "tyre_fl": tk.StringVar(value="-"),
            "tyre_fr": tk.StringVar(value="-"),
            "tyre_rl": tk.StringVar(value="-"),
            "tyre_rr": tk.StringVar(value="-"),
        }

        self._build_ui()
        self._refresh_hint()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.root.after(250, self._poll_live_telemetry)

    def _build_ui(self):
        pad = {"padx": 10, "pady": 7}
        main = ttk.Frame(self.root, padding=16)
        main.pack(fill="both", expand=True)

        ttk.Label(main, text="Sim Telemetry Logger + MoTeC Export + Live Telemetry", font=("Segoe UI", 16, "bold")).pack(anchor="w", pady=(0, 12))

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

        ttk.Label(form, text="Nome file").grid(row=2, column=0, sticky="w", **pad)
        ttk.Entry(form, textvariable=self.file_prefix).grid(row=2, column=1, sticky="ew", **pad)

        ttk.Label(form, text="Frequenza [Hz]").grid(row=3, column=0, sticky="w", **pad)
        ttk.Entry(form, textvariable=self.rate_var).grid(row=3, column=1, sticky="ew", **pad)

        ttk.Label(form, text="Formato log").grid(row=4, column=0, sticky="w", **pad)
        ttk.Combobox(form, textvariable=self.format_var, values=["csv", "jsonl", "both"], state="readonly").grid(row=4, column=1, sticky="ew", **pad)

        motec_frame = ttk.LabelFrame(main, text="Integrazione MoTeC", padding=10)
        motec_frame.pack(fill="x", pady=(12, 10))
        motec_frame.columnconfigure(1, weight=1)

        ttk.Checkbutton(motec_frame, text="Converti automaticamente in .ld a fine acquisizione", variable=self.convert_to_motec).grid(row=0, column=0, columnspan=3, sticky="w", **pad)
        ttk.Label(motec_frame, text="Cartella MotecLogGenerator").grid(row=1, column=0, sticky="w", **pad)
        ttk.Entry(motec_frame, textvariable=self.motec_repo_dir).grid(row=1, column=1, sticky="ew", **pad)
        ttk.Button(motec_frame, text="Sfoglia...", command=self.choose_motec_folder).grid(row=1, column=2, sticky="ew", **pad)
        ttk.Label(motec_frame, text="La GUI genera automaticamente un CSV compatibile con prima colonna = time.", foreground="#44546a", wraplength=880).grid(row=2, column=0, columnspan=3, sticky="w", **pad)

        self.hint_label = ttk.Label(main, text="", foreground="#44546a", wraplength=940, justify="left")
        self.hint_label.pack(fill="x", pady=(0, 8))

        live_frame = ttk.LabelFrame(main, text="Live Telemetry", padding=12)
        live_frame.pack(fill="x", pady=(4, 10))
        for col in range(4):
            live_frame.columnconfigure(col * 2 + 1, weight=1)

        live_items = [
            ("Game state", "state"),
            ("Track", "track"),
            ("Car", "car"),
            ("Driver", "driver"),
            ("Speed", "speed"),
            ("Gear", "gear"),
            ("RPM", "rpm"),
            ("Throttle", "throttle"),
            ("Brake", "brake"),
            ("Clutch", "clutch"),
            ("Steering", "steering"),
            ("Lap distance", "lap_distance"),
            ("Current lap", "lap_current"),
            ("Best lap", "lap_best"),
            ("Last lap", "lap_last"),
            ("Sector", "sector"),
            ("Position", "position"),
            ("Fuel", "fuel"),
            ("Tyre FL", "tyre_fl"),
            ("Tyre FR", "tyre_fr"),
            ("Tyre RL", "tyre_rl"),
            ("Tyre RR", "tyre_rr"),
        ]

        for i, (label, key) in enumerate(live_items):
            row = i // 4
            col = (i % 4) * 2
            ttk.Label(live_frame, text=label).grid(row=row, column=col, sticky="w", padx=8, pady=4)
            ttk.Label(live_frame, textvariable=self.live_vars[key]).grid(row=row, column=col + 1, sticky="w", padx=8, pady=4)

        bars_frame = ttk.LabelFrame(main, text="Live Controls / RPM", padding=12)
        bars_frame.pack(fill="x", pady=(0, 10))
        bars_frame.columnconfigure(1, weight=1)
        bars_frame.columnconfigure(3, weight=1)

        ttk.Label(bars_frame, text="Throttle").grid(row=0, column=0, sticky="w", padx=8, pady=6)
        self.throttle_bar = ttk.Progressbar(bars_frame, orient="horizontal", mode="determinate", maximum=100)
        self.throttle_bar.grid(row=0, column=1, sticky="ew", padx=8, pady=6)
        ttk.Label(bars_frame, textvariable=self.live_vars["throttle"]).grid(row=0, column=2, sticky="w", padx=8, pady=6)

        ttk.Label(bars_frame, text="Brake").grid(row=1, column=0, sticky="w", padx=8, pady=6)
        self.brake_bar = ttk.Progressbar(bars_frame, orient="horizontal", mode="determinate", maximum=100)
        self.brake_bar.grid(row=1, column=1, sticky="ew", padx=8, pady=6)
        ttk.Label(bars_frame, textvariable=self.live_vars["brake"]).grid(row=1, column=2, sticky="w", padx=8, pady=6)

        ttk.Label(bars_frame, text="Clutch").grid(row=2, column=0, sticky="w", padx=8, pady=6)
        self.clutch_bar = ttk.Progressbar(bars_frame, orient="horizontal", mode="determinate", maximum=100)
        self.clutch_bar.grid(row=2, column=1, sticky="ew", padx=8, pady=6)
        ttk.Label(bars_frame, textvariable=self.live_vars["clutch"]).grid(row=2, column=2, sticky="w", padx=8, pady=6)

        ttk.Label(bars_frame, text="RPM load").grid(row=3, column=0, sticky="w", padx=8, pady=6)
        self.rpm_bar = ttk.Progressbar(bars_frame, orient="horizontal", mode="determinate", maximum=100)
        self.rpm_bar.grid(row=3, column=1, sticky="ew", padx=8, pady=6)
        self.rpm_pct_var = tk.StringVar(value="-")
        ttk.Label(bars_frame, textvariable=self.rpm_pct_var).grid(row=3, column=2, sticky="w", padx=8, pady=6)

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
        self.log_box = tk.Text(main, height=11, wrap="word", state="disabled")
        self.log_box.pack(fill="both", expand=True, pady=(6, 0))

    def _refresh_hint(self):
        self.hint_label.config(text=GAMES.get(self.game_var.get(), ""))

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

    def _fmt_num(self, value, digits=1, suffix=""):
        try:
            value = float(value)
            if math.isnan(value) or math.isinf(value):
                return "-"
            return f"{value:.{digits}f}{suffix}"
        except Exception:
            return "-"

    def _fmt_time(self, value):
        try:
            value = float(value)
            if value < 0 or math.isnan(value) or math.isinf(value):
                return "-"
            mins = int(value // 60)
            secs = value - mins * 60
            return f"{mins}:{secs:06.3f}" if mins > 0 else f"{secs:.3f}s"
        except Exception:
            return "-"

    def _fmt_gear(self, value):
        try:
            g = int(value)
            if g == 0:
                return "N"
            if g == -1:
                return "R"
            return str(g)
        except Exception:
            return "-"

    def _clamp_pct(self, value):
        try:
            value = float(value)
            if math.isnan(value) or math.isinf(value):
                return 0.0
            return max(0.0, min(100.0, value))
        except Exception:
            return 0.0

    def _update_live_vars(self, game):
        if game is None:
            return

        state = safe_get(game, "mGameState", None)
        state_label = GAME_STATE_LABELS.get(state, str(state) if state is not None else "-")
        self.live_vars["state"].set(state_label)

        track_loc = to_json_safe(safe_get(game, "mTrackLocation", "")) or ""
        track_var = to_json_safe(safe_get(game, "mTrackVariation", "")) or ""
        track_text = f"{track_loc} / {track_var}".strip(" /") or "-"
        self.live_vars["track"].set(track_text)

        car_name = to_json_safe(safe_get(game, "mCarName", None))
        self.live_vars["car"].set(car_name or "-")

        player = extract_player_participant(game)
        self.live_vars["driver"].set(player.get("player_mName") or "-")

        speed_ms = safe_get(game, "mSpeed", None)
        try:
            speed_kmh = float(speed_ms) * 3.6
            self.live_vars["speed"].set(f"{speed_kmh:.1f} km/h")
        except Exception:
            self.live_vars["speed"].set("-")

        self.live_vars["gear"].set(self._fmt_gear(safe_get(game, "mGear", None)))
        rpm = safe_get(game, "mRpm", None)
        max_rpm = safe_get(game, "mMaxRPM", None)
        self.live_vars["rpm"].set(self._fmt_num(rpm, 0, " rpm"))

        throttle_pct = self._clamp_pct((safe_get(game, "mThrottle", 0) or 0) * 100)
        brake_pct = self._clamp_pct((safe_get(game, "mBrake", 0) or 0) * 100)
        clutch_pct = self._clamp_pct((safe_get(game, "mClutch", 0) or 0) * 100)
        self.live_vars["throttle"].set(f"{throttle_pct:.0f}%")
        self.live_vars["brake"].set(f"{brake_pct:.0f}%")
        self.live_vars["clutch"].set(f"{clutch_pct:.0f}%")
        self.throttle_bar["value"] = throttle_pct
        self.brake_bar["value"] = brake_pct
        self.clutch_bar["value"] = clutch_pct

        rpm_pct = 0.0
        try:
            if float(max_rpm) > 0:
                rpm_pct = self._clamp_pct((float(rpm) / float(max_rpm)) * 100.0)
        except Exception:
            rpm_pct = 0.0
        self.rpm_bar["value"] = rpm_pct
        self.rpm_pct_var.set(f"{rpm_pct:.0f}%")

        self.live_vars["steering"].set(self._fmt_num(safe_get(game, "mSteering", None), 3, ""))
        self.live_vars["lap_distance"].set(self._fmt_num(player.get("player_mCurrentLapDistance"), 1, " m"))
        self.live_vars["lap_current"].set(self._fmt_time(safe_get(game, "mCurrentTime", None)))
        self.live_vars["lap_best"].set(self._fmt_time(safe_get(game, "mBestLapTime", None)))
        self.live_vars["lap_last"].set(self._fmt_time(safe_get(game, "mLastLapTime", None)))
        self.live_vars["sector"].set(str(player.get("player_mCurrentSector")) if player.get("player_mCurrentSector") is not None else "-")
        self.live_vars["position"].set(str(player.get("player_mRacePosition")) if player.get("player_mRacePosition") is not None else "-")

        fuel_level = safe_get(game, "mFuelLevel", None)
        fuel_capacity = safe_get(game, "mFuelCapacity", None)
        try:
            fuel_pct = float(fuel_level) * 100.0
            fuel_l = float(fuel_level) * float(fuel_capacity) if fuel_capacity is not None else None
            if fuel_l is not None:
                self.live_vars["fuel"].set(f"{fuel_l:.1f} L ({fuel_pct:.0f}%)")
            else:
                self.live_vars["fuel"].set(f"{fuel_pct:.0f}%")
        except Exception:
            self.live_vars["fuel"].set("-")

        tyre = safe_get(game, "mTyreTemp", None)
        for key, idx in [("tyre_fl", 0), ("tyre_fr", 1), ("tyre_rl", 2), ("tyre_rr", 3)]:
            try:
                self.live_vars[key].set(f"{float(tyre[idx]):.1f} C")
            except Exception:
                self.live_vars[key].set("-")

    def _poll_live_telemetry(self):
        try:
            if carseour is not None:
                game = carseour.snapshot()
                self._update_live_vars(game)
        except Exception:
            pass
        finally:
            self.root.after(250, self._poll_live_telemetry)

    def start_logging(self):
        if carseour is None:
            messagebox.showerror("Modulo mancante", "Manca il modulo carseour. Installa con:\npy -m pip install https://github.com/matslindh/carseour/zipball/master")
            return

        prefix = self.file_prefix.get().strip()
        if not prefix:
            messagebox.showwarning("Nome file", "Inserisci il nome file.")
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
        self.worker = threading.Thread(target=self._run_logger, args=(out_dir, prefix, rate, self.format_var.get()), daemon=True)
        self.worker.start()

    def stop_logging(self):
        if self.recording:
            self.stop_event.set()
            self.status_var.set("Arresto in corso...")
            self._log("Richiesta stop inviata")

    def _run_logger(self, out_dir, prefix, rate, fmt):
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        csv_path = out_dir / f"{prefix}_{stamp}.csv"
        jsonl_path = out_dir / f"{prefix}_{stamp}.jsonl"
        motec_csv_path = out_dir / f"{prefix}_{stamp}_motec.csv"
        ld_path = out_dir / f"{prefix}_{stamp}.ld"
        interval = 1.0 / max(rate, 0.1)
        t0 = time.time()
        csv_file = None
        jsonl_file = None
        writer = None
        samples = 0

        try:
            if fmt in ("csv", "both"):
                csv_file = csv_path.open("w", newline="", encoding="utf-8")
                writer = csv.DictWriter(csv_file, fieldnames=FIELDS, extrasaction="ignore")
                writer.writeheader()
            if fmt in ("jsonl", "both"):
                jsonl_file = jsonl_path.open("w", encoding="utf-8")

            active_path = csv_path if fmt != "jsonl" else jsonl_path
            self.root.after(0, lambda: self.file_var.set(str(active_path)))
            self.root.after(0, lambda: self._log(f"File sessione creati con prefisso {prefix}_{stamp}"))

            while not self.stop_event.is_set():
                loop_start = time.time()
                game_data = carseour.snapshot()

                if not self.is_actively_driving(game_data):
                    self.root.after(0, lambda: self.status_var.set("In attesa di sessione attiva"))
                    time.sleep(interval)
                    continue

                row = extract_row(game_data, t0)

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

            if self.convert_to_motec.get():
                if not csv_path.exists():
                    raise RuntimeError("Per creare il file .ld è necessario salvare anche il CSV.")
                self.root.after(0, lambda: self.status_var.set("Conversione MoTeC in corso..."))
                self.root.after(0, lambda: self._log("Genero CSV compatibile per MotecLogGenerator"))
                build_motec_csv(csv_path, motec_csv_path)
                repo = Path(self.motec_repo_dir.get().strip())
                script = repo / "motec_log_generator.py"
                cmd = [
                    "py" if sys.platform.startswith("win") else "python3",
                    str(script),
                    str(motec_csv_path),
                    "CSV",
                    "--output",
                    str(ld_path),
                    "--frequency",
                    str(int(max(rate, 1)))
                ]
                self.root.after(0, lambda: self._log("Lancio MotecLogGenerator per creare il file .ld"))
                result = subprocess.run(cmd, cwd=str(repo), capture_output=True, text=True)
                if result.returncode != 0:
                    raise RuntimeError((result.stderr or result.stdout or "Errore sconosciuto in MotecLogGenerator").strip())
                self.root.after(0, lambda: self.status_var.set("File .ld creato"))
                self.root.after(0, lambda: self.file_var.set(str(ld_path)))
                self.root.after(0, lambda: self._log(f"Creato file MoTeC: {ld_path}"))

        except Exception as exc:
            self.root.after(0, lambda e=exc: self._handle_error(e))
        finally:
            if csv_file:
                csv_file.close()
            if jsonl_file:
                jsonl_file.close()
            self.root.after(0, lambda: self._set_recording(False))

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
