"""v1.6.0 KIT: case W16 (every new v1.6.0 workspace driven through its real widgets in a real main window,
acceptance/cases_v160_gui.py) runs FROM SOURCE in-process through the `--acceptance` seam (acceptance.Ctx and the case
function the frozen application runs; offscreen Qt here - the kit run of record is the frozen candidate on the real
display). Every declared check is recorded exactly once; red controls show that a wrong embedded reference, a page that
stops showing its refusal and an application planning defect each fail their own check only.
"""
from __future__ import annotations

import hashlib
import importlib.util
import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parents[1]

W16_IDS = [
    "W16.fixtures",
    "W16.scale.score_confirm", "W16.scale.refusal",
    "W16.rel.alpha", "W16.rel.refusal", "W16.rel.edu_fresh", "W16.rel.switch_discards",
    "W16.agree.kappa", "W16.agree.icc_plot", "W16.agree.refusal",
    "W16.fa.pca", "W16.fa.efa_heatmap", "W16.fa.compare_select",
    "W16.mixed.guided_preview", "W16.mixed.fit", "W16.mixed.typed", "W16.mixed.free_form",
    "W16.long.fit", "W16.long.typed", "W16.long.refusal",
    "W16.power.planning", "W16.power.sim", "W16.power.cancel", "W16.power.refusal", "W16.power.code",
    "W16.med.within_between", "W16.med.refusal",
    "W16.amd.search", "W16.amd.refusal", "W16.amd.transfer",
    "W16.mi.contrast", "W16.mi.contrast_refusal", "W16.mi.contrast_switch",
]

# OPEN DEFECT (reported to the integrator, 2026-12-15): a result fitted on the Structured Mixed Models / Longitudinal
# pages carries the page's StructOptions keys (diagnostics, influence, vpc, plots, ...) in its options; the registry
# refuses them as undeclared options of mixed_structured / mixed_longitudinal, so the project stores NO typed 0.12
# record for a GUI fit (the API path of case V16 passes only declared options and is typed). These two checks state the
# contract and FAIL on this tree for exactly that reason; remove them from OPEN when the correction lands.
OPEN: dict = {}     # W16.mixed.typed / W16.long.typed corrected in integration round 3 (presentation options)


def _ctx(tmp_path):
    from statexplore.acceptance import Ctx

    ctx = Ctx(tmp_path / "fx", tmp_path / "work", quick=True, staged={})
    ctx.case = "W16"
    return ctx


def test_KITGUI_check_ids_stable_unique_and_prefixed():
    from statexplore.acceptance import cases_v160_gui as W

    ids = [c for c, _n in W.W16_CHECKS]
    assert ids == W16_IDS and len(set(ids)) == len(ids) and all(i.startswith("W16.") for i in ids)
    assert all(n.strip() for _c, n in W.W16_CHECKS) and dict(W.CASES)["W16"] is W.case_w16
    assert [c for g in W.GROUP_CHECKS.values() for c, _n in g] == ids[1:] and set(W.GROUPS) == set(W.GROUP_CHECKS)


def test_KITGUI_embedded_references_rederived_from_the_fixtures():
    """v160_gui_data.py is exactly what tools/make_v160_gui_kit_data.py writes from tests/fixtures/v160, every recorded
    source SHA-256 is the fixture file's, and every entry verifies its pin."""
    from statexplore.acceptance import v160_gui_data as D

    spec = importlib.util.spec_from_file_location("mk_gui", ROOT / "tools" / "make_v160_gui_kit_data.py")
    mk = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mk)
    assert (ROOT / "src" / "statexplore" / "acceptance" / "v160_gui_data.py").read_bytes() == mk.render().encode("utf-8")
    for name, (path, src_sha, _keys, _what) in D.SOURCES.items():
        assert hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == src_sha, name
        assert hashlib.sha256(D.load(name)).hexdigest() == D.SHA256[name]


def test_KITGUI_changed_embedding_refused(monkeypatch):
    import base64
    import zlib

    from statexplore.acceptance import v160_gui_data as D

    bad = base64.b64encode(zlib.compress(D.load("PF120_EXPECTED_P04").replace(b"68", b"69", 1))).decode("ascii")
    monkeypatch.setitem(D._DATA, "PF120_EXPECTED_P04", bad)
    with pytest.raises(ValueError, match="differs from its pinned SHA-256"):
        D.load("PF120_EXPECTED_P04")


def test_KITGUI_display_reader_rounding_rule():
    from statexplore.acceptance.cases_v160_gui import disp_ok

    assert disp_ok("0.5191", 0.51914) and not disp_ok("0.5191", 0.51916)
    assert disp_ok("−0.3693", -0.36934) and disp_ok("1.000e-07", 1.0004e-7) and not disp_ok("1.000e-07", 1.0006e-7)
    assert disp_ok("< 100", 99.99999999999997) and not disp_ok("< 100", 100.0) and not disp_ok("< 100", 99.0)
    assert not disp_ok("", 1.0) and not disp_ok("unmatched", 0.9) and not disp_ok("0.5", float("nan"))


@pytest.mark.r
def test_KITGUI_W16_case_from_source(tmp_path):
    """Every W16 check recorded exactly once; PASS except the OPEN defect checks, which fail for the stated reason."""
    import time

    from statexplore.acceptance import cases_v160_gui as W

    ctx = _ctx(tmp_path)
    t0 = time.monotonic()
    W.case_w16(ctx)
    print(f"W16 from source: {time.monotonic() - t0:.1f} s")
    assert sorted(r["check_id"] for r in ctx.rows) == sorted(W16_IDS)
    st = {r["check_id"]: r for r in ctx.rows}
    bad = [(c, r["expected"], r["actual"]) for c, r in st.items() if c not in OPEN and r["status"] != "PASS"]
    assert bad == [], bad
    for cid, why in OPEN.items():
        assert st[cid]["status"] == "FAIL" and why in st[cid]["actual"], (cid, st[cid]["actual"])
    assert ctx.measures == []


@pytest.mark.r
def test_KITGUI_W16_red_controls_fail_their_own_check_only(tmp_path, monkeypatch):
    """Three red controls in one run of the mediation and power workspaces:
    (1) the embedded PF117 within-cluster indirect effect perturbed by 1e-3 -> W16.med.within_between FAILS;
    (2) the mediation page no longer shows its refusal line (refusal display disabled) -> W16.med.refusal FAILS;
    (3) the application's recruitment rule off by one for the second arm -> W16.power.planning FAILS.
    Every other check of the two windows still PASSES (the references are independent of the application)."""
    from statexplore.acceptance import cases_v160_gui as W
    from statexplore.design import planning as PL
    from statexplore.gui.pages import mlmed

    ref = dict(W.gjson("PF117_EXPECTED_MED111_OPP"))
    ref["ind_within"] = ref["ind_within"] + 1e-3
    monkeypatch.setitem(W._GJ, "PF117_EXPECTED_MED111_OPP", ref)
    monkeypatch.setattr(mlmed.MlmedPage, "_show_refusal", lambda self, rec: self.refusal.setVisible(False))
    real = PL.recruitment_plan

    def off_by_one(*a, **k):
        r = real(*a, **k)
        r["arms"][1] = dict(r["arms"][1], recruited=r["arms"][1]["recruited"] + 1)
        return r
    monkeypatch.setattr(PL, "recruitment_plan", off_by_one)
    ctx = _ctx(tmp_path)
    W.case_w16(ctx, only=("med", "power"))
    st = {r["check_id"]: r["status"] for r in ctx.rows}
    want = ["W16.fixtures"] + [c for c, _n in W.GROUP_CHECKS["power"] + W.GROUP_CHECKS["med"]]
    assert sorted(st) == sorted(want)
    failed = {c for c, s in st.items() if s != "PASS"}
    assert failed == {"W16.med.within_between", "W16.med.refusal", "W16.power.planning"}, st
