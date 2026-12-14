"""Build everything the runtime reads, from the evidence registers. No AI is called: the skills' saved output in
runtime_inputs/t4/ai-skill-output/ is read like any other file.

Run from the evidence repo root: python3 runtime_inputs/build.py

Each step is a plain script and can also be run on its own, in this order.
"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEPS = [
    "t4/weights.py",  # how credible each claim is
    "t4/tables.py",   # the claims combined into one row per family and variable (trace/t4.csv)
    "t4/curves.py",   # the rows as the curves the runtime reads (t4/curves/)
]

for step in STEPS:
    print(f"--- {step}")
    subprocess.run([sys.executable, HERE / step], check=True)
