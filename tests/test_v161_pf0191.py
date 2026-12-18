"""PF v0.19.1 (PF130 bound from the frozen v1.6.1 candidate e23cff2): the append build over the pinned private v0.19.0
reproduces the pinned private hash byte for byte, carries every v0.19.0 member unchanged and marks PF130 BOUND. Needs the
private v0.19.0 archive (SX_PF019_PRIVATE); without it: declared skip."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import sys
import zipfile
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools" / "pf019"))
import build_pf0191 as B  # noqa: E402

PARENT = Path(os.environ.get("SX_PF019_PRIVATE", r"E:\sx_v161_work\pf019\StatExplore_Permanent_Fixtures_v0.19.0.zip"))


def _pin(name: str) -> str:
    return (REPO / "tools" / "pf019" / name).read_text(encoding="utf-8").split()[0]


def test_PF0191_bound_folder_verifies():
    bound = B.bound_folders(REPO)
    assert list(bound) == ["bound_v1.6.1-e23cff2"]
    b = json.loads(bound["bound_v1.6.1-e23cff2"]["BINDING.json"])
    assert b["portable"]["sha256"] == "6a86f9a05f3ab59912f741eb78b85fbd4aedbc52682c73d50dd4d17f5c9b0b42"
    assert {g: v["status"] for g, v in b["gates"].items()} == {"ata": "EVIDENCE_PRESENT", "kit": "EVIDENCE_PRESENT",
                                                               "offline": "ABSENT", "runner": "EVIDENCE_PRESENT",
                                                               "sor": "EVIDENCE_PRESENT", "timing": "ABSENT"}


@pytest.mark.skipif(not PARENT.is_file(), reason="declared skip: private PF v0.19.0 archive not available (SX_PF019_PRIVATE)")
def test_PF0191_private_rebuild_pinned_and_append_only(tmp_path):
    assert B.main(["--parent", str(PARENT), "--out", str(tmp_path / "o")]) == 0
    data = (tmp_path / "o" / B.PRIVATE_NAME).read_bytes()
    assert hashlib.sha256(data).hexdigest() == _pin("expected_zip_v0191.sha256")
    parent = B.read_parent(PARENT)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        mem = {n[len(B.ROOT) + 1:]: z.read(n) for n in z.namelist() if not n.endswith("/")}
    assert all(mem[k] == v for k, v in parent.items())                                  # every v0.19.0 member unchanged
    rows = list(csv.DictReader(io.StringIO(mem[B.INV].decode("utf-8"))))
    assert [r["status"] for r in rows if r["pf"] == "PF130"] == ["BOUND"]
    assert sum(1 for r in rows if r["pf"] != "PF130") == 37
