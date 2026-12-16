"""Build everything the runtime reads, from the evidence registers. No AI is called: the skills' saved output in
runtime_inputs/*/ai-skill-output/ is read like any other file.

Run from the evidence repo root: python3 runtime_inputs/build.py

Each step is a plain script and can also be run on its own, in this order.
"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEPS = [
    "t4/tables.py",  # the claims weighed and combined into one row per family and variable (t4/trace/)
    "t4/curves.py",  # the rows as the curves the runtime reads (t4/curves/)
    "t3/threats.py",  # how much each hazard threatens each practice, for project risk (t3/threats.csv)
    "t6/weights.py",  # the effect of each practice on each priority and hazard, as starting weights (t6/weights.csv)
]

for step in STEPS:
    print(f"--- {step}", flush=True)
    if subprocess.run([sys.executable, HERE / step], check=False).returncode:
        sys.exit(f"stopped at {step}; nothing after it was built")
