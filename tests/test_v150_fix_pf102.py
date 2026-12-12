"""v1.5.0 fix workstream item 1 (docs/v1.5.0/WS_FIX_NOTES.md): the PF102 design texts of Permanent Fixtures v0.17.0
agree with the authoritative predeclared design (design.json: R = 500, m = 10, three DGPs). The re-derived archive is
pinned in tools/pf017/expected_zip.sha256 and rebuilt by tests/test_v150_kit_pf017.py."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SPEC = json.loads((REPO / "tools" / "pf017" / "cases.json").read_text(encoding="utf-8"))


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


# ---- item 1: PF102 texts ---------------------------------------------------------------------------------------------
def _pf102():
    case = next(c for c in SPEC["cases"] if c["pf"] == "PF102")
    folder = REPO / "tests" / "fixtures" / "v150" / case["provisional"]
    return case, json.loads((folder / "design.json").read_text(encoding="utf-8")), \
        (folder / "README.md").read_text(encoding="utf-8"), folder


def test_PF102_readme_states_the_predeclared_design_json():
    case, design, readme, _ = _pf102()
    current, _sep, history = readme.partition("Design history:")
    assert history, "the superseded draft is named as history, not as the design"
    imp = design["imputation"]
    assert f"R = {design['replicates']} per DGP" in current
    assert f"m = {imp['m']}, maxit = {imp['maxit']}" in current
    assert f"method {imp['method']}, donors {imp['donors']}" in current
    assert "170000 + 1000 d + r" in current and "270000 + 1000 d + r" in current
    for d in design["dgps"]:
        assert f"D{d['id']} (n = {d['n']})" in current
        for name, truth in d["estimands"].items():
            assert f"{name} = {truth}" in current
    assert len(design["dgps"]) == 3 and "D4" not in current and "D5" not in current
    assert not re.search(r"R = 2000|m = 20\b", current)                  # the old draft numbers only as history
    assert "design.json` governs" in current or "design.json governs" in current


def test_PF102_case_metadata_matches_the_design_and_names_the_scope_question():
    case, design, _readme, folder = _pf102()
    assert f"R = {design['replicates']}" in case["inputs"] and f"m = {design['imputation']['m']}" in case["inputs"]
    assert case["routes_08"] == ["MI-R01", "MI-R03"]                    # means and OLS coefficients only
    assert "2000" not in case["inputs"] and "leakage" in case["notes"] and "owner" in case["notes"]
    sums = (folder / "SHA256SUMS").read_text(encoding="utf-8").split()
    assert sums == [_sha((folder / "README.md").read_bytes()), "README.md"]
