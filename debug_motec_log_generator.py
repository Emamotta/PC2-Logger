# debug_motec_generator.py
import runpy
import sys
from pathlib import Path
import csv
import json
import math
import re
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
import tkinter as tk
from tkinter import filedialog, messagebox, ttk


PROJECT_ROOT = Path(__file__).resolve().parent
MOTEC_FOLDER = PROJECT_ROOT / "MotecLogGenerator"

# Permette a motec_log_generator.py di trovare data_log.py e moteclog.py
sys.path.insert(0, str(MOTEC_FOLDER))

CSV_PATH = "C:\\Users\\Lemon\\Desktop\\hockenheimring__national__mclaren-650s-gt3__practice__20261115_222945_motec.csv"
OUTPUT_LD = "C:\\Users\\Lemon\\Desktop\\debug.ld"

sys.argv = [
    "motec_log_generator.py",
    CSV_PATH,
    "CSV",
    "--output", OUTPUT_LD,
    "--frequency", "20",
]

from MotecLogGenerator import motec_log_generator
print("Avvio generatore MoTeC...")

runpy.run_path(
    str(MOTEC_FOLDER / "motec_log_generator.py"),
    run_name="__main__"
)

print("Generatore terminato.")