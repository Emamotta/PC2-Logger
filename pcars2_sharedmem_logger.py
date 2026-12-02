import argparse
import csv
import json
import signal
import sys
import time
from datetime import datetime
from pathlib import Path

try:
    import carseour
except ImportError:
    print(
        "Manca il modulo 'carseour'. Installa con: pip install git+https://github.com/matslindh/carseour.git",
        file=sys.stderr,
    )
    sys.exit(1)

RUNNING = True


def stop_handler(signum, frame):
    global RUNNING
    RUNNING = False


signal.signal(signal.SIGINT, stop_handler)
signal.signal(signal.SIGTERM, stop_handler)


def safe_get(obj, name, default=None):
    try:
        return getattr(obj, name)
    except Exception:
        return default


FIELDS = [
    "timestamp_iso",
    "time_s",
    "mGameState",
    "mSessionState",
    "mRaceState",
    "mViewedParticipantIndex",
    "mNumParticipants",
    "speed_ms",
    "speed_kmh",
    "mEngineSpeed",
    "mMaxEngineRpm",
    "mGear",
    "mThrottle",
    "mBrake",
    "mClutch",
    "mSteering",
    "mFuelLevel",
    "mFuelCapacity",
    "mOilTempCelsius",
    "mWaterTempCelsius",
    "mOrientation_0",
    "mOrientation_1",
    "mOrientation_2",
    "mLocalVelocity_0",
    "mLocalVelocity_1",
    "mLocalVelocity_2",
    "mWorldVelocity_0",
    "mWorldVelocity_1",
    "mWorldVelocity_2",
    "mAngularVelocity_0",
    "mAngularVelocity_1",
    "mAngularVelocity_2",
    "mTyreTemp_0",
    "mTyreTemp_1",
    "mTyreTemp_2",
    "mTyreTemp_3",
    "mTyreWear_0",
    "mTyreWear_1",
    "mTyreWear_2",
    "mTyreWear_3",
    "mBrakeTempCelsius_0",
    "mBrakeTempCelsius_1",
    "mBrakeTempCelsius_2",
    "mBrakeTempCelsius_3",
    "mSuspensionTravel_0",
    "mSuspensionTravel_1",
    "mSuspensionTravel_2",
    "mSuspensionTravel_3",
    "mWheelSpeed_0",
    "mWheelSpeed_1",
    "mWheelSpeed_2",
    "mWheelSpeed_3",
    "mTrackLength",
    "mTrackLocation",
    "mTrackVariation",
    "mLapInvalidated",
    "mBestLapTime",
    "mLastLapTime",
    "mCurrentTime",
    "mSplitTimeAhead",
    "mSplitTimeBehind",
    "mPitMode",
    "mPitSchedule",
]

ARRAY_FIELDS = {
    "mOrientation": 3,
    "mLocalVelocity": 3,
    "mWorldVelocity": 3,
    "mAngularVelocity": 3,
    "mTyreTemp": 4,
    "mTyreWear": 4,
    "mBrakeTempCelsius": 4,
    "mSuspensionTravel": 4,
    "mWheelSpeed": 4,
}

SCALAR_FIELDS = [
    "mGameState",
    "mSessionState",
    "mRaceState",
    "mViewedParticipantIndex",
    "mNumParticipants",
    "mEngineSpeed",
    "mMaxEngineRpm",
    "mGear",
    "mThrottle",
    "mBrake",
    "mClutch",
    "mSteering",
    "mFuelLevel",
    "mFuelCapacity",
    "mOilTempCelsius",
    "mWaterTempCelsius",
    "mTrackLength",
    "mTrackLocation",
    "mTrackVariation",
    "mLapInvalidated",
    "mBestLapTime",
    "mLastLapTime",
    "mCurrentTime",
    "mSplitTimeAhead",
    "mSplitTimeBehind",
    "mPitMode",
    "mPitSchedule",
]


def extract_row(game, t0):
    row = {
        "timestamp_iso": datetime.utcnow().isoformat(timespec="milliseconds") + "Z",
        "time_s": round(time.time() - t0, 3),
    }
    speed_ms = safe_get(game, "mSpeed", None)
    row["speed_ms"] = speed_ms
    row["speed_kmh"] = None if speed_ms is None else round(speed_ms * 3.6, 3)

    for name in SCALAR_FIELDS:
        row[name] = safe_get(game, name, None)

    for base_name, count in ARRAY_FIELDS.items():
        arr = safe_get(game, base_name, None)
        for i in range(count):
            value = None
            try:
                if arr is not None:
                    value = arr[i]
            except Exception:
                value = None
            row[f"{base_name}_{i}"] = value
    return row


def main():
    parser = argparse.ArgumentParser(description="Project CARS 2 shared memory logger -> CSV/JSONL")
    parser.add_argument("--out", default="pcars2_log", help="Prefisso file di output")
    parser.add_argument("--dir", default=".", help="Cartella di output")
    parser.add_argument("--rate", type=float, default=20.0, help="Frequenza di campionamento in Hz")
    parser.add_argument("--format", choices=["csv", "jsonl", "both"], default="both")
    args = parser.parse_args()

    out_dir = Path(args.dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    csv_path = out_dir / f"{args.out}_{stamp}.csv"
    jsonl_path = out_dir / f"{args.out}_{stamp}.jsonl"

    interval = 1.0 / max(args.rate, 0.1)
    t0 = time.time()

    csv_file = None
    jsonl_file = None
    writer = None

    if args.format in ("csv", "both"):
        csv_file = csv_path.open("w", newline="", encoding="utf-8")
        writer = csv.DictWriter(csv_file, fieldnames=FIELDS)
        writer.writeheader()

    if args.format in ("jsonl", "both"):
        jsonl_file = jsonl_path.open("w", encoding="utf-8")

    print("Logger avviato. Premi Ctrl+C per fermare.")
    print(f"Output directory: {out_dir.resolve()}")
    if csv_file:
        print(f"CSV: {csv_path.name}")
    if jsonl_file:
        print(f"JSONL: {jsonl_path.name}")

    samples = 0
    try:
        while RUNNING:
            loop_start = time.time()
            game = carseour.snapshot()
            row = extract_row(game, t0)
            if writer:
                writer.writerow(row)
            if jsonl_file:
                jsonl_file.write(json.dumps(row, ensure_ascii=False) + "\n")
            samples += 1
            elapsed = time.time() - loop_start
            time.sleep(max(0.0, interval - elapsed))
    finally:
        if csv_file:
            csv_file.close()
        if jsonl_file:
            jsonl_file.close()
        print(f"Campioni salvati: {samples}")


if __name__ == "__main__":
    main()