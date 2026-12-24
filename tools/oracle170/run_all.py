"""Regenerate every v1.7.0 oracle reference (except the fixture regeneration check, which needs an empty dir).
Usage (app venv): python tools/oracle170/run_all.py"""
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
for name in ("case_b01_d01", "case_b02", "case_b03", "case_b04_d03", "case_c05", "case_c06_d04", "case_b06_b08"):
    print("==", name)
    runpy.run_path(str(HERE / f"{name}.py"), run_name="__main__")
