"""v1.9.0 records: the capability register equals the live code, and the older registers stay as published."""
from __future__ import annotations

import csv
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "docs" / "v1.9.0"


def _rows(p):
    with p.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def test_REC190_capability_register_is_generated_from_the_live_code():
    r = subprocess.run([sys.executable, str(D / "make_code_registers.py"), "--check"], capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0, r.stdout + r.stderr


def test_REC190_reviewed_ids_are_the_new_analyses_and_the_refusal_roster():
    from statexplore.core import registry as R

    keys = {k for k in R.registry() if k.startswith(("surv_", "cnt_", "dx_"))}
    roster = {r["refusal_or_flag_id"] for r in _rows(D / "refusal_roster_v1.9.0.csv")}
    want = {p + k for p in ("cap:", "mi_pool:", "edu.") for k in keys} | roster
    new = json.loads((D / "outcomes_v190.json").read_text(encoding="utf-8"))["new_ids"]
    assert len(keys) == 11 and len(roster) == 30 and len(new) == 63 and set(new) == want
    rows = _rows(D / "capability_register_v1.9.0.csv")
    assert {r["id"] for r in rows} == want
    assert all(r["live_status"].startswith("REFUSAL") for r in rows if r["id"].startswith("mi_pool:"))     # imputed data are not available here
