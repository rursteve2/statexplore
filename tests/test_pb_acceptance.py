"""Pre-beta workstream KIT: acceptance kit SX-ACC-1.4.0b1-1 (case B1) and its red controls; candidate version 1.4.0-beta.1.

The kit's case B1 records checks for every pre-beta correction (EXT-A7-03 Teaching Studio and the isolation audit,
EXT-A7-01, EXT-A7-02, 42A-02, 42A-03, A7-P01), positive and negative. These tests pin the contract identity (every a7-1
case, check id, measurement and pin unchanged - the a7-1, a6-1 and a5-1 digests - and B1 added), the inventory, the
generated fixtures, the kit texts and the version, and run the case: it must pass on this tree, and red controls (the
alpha.7 behaviour of each corrected item put back by monkeypatching, one item at a time) must fail exactly that item's
checks while the other checks of the same step still pass.
"""
from __future__ import annotations

V15 = ("C15", "P15", "R15", "T15", "M15", "G15", "N1", "X151", "V16", "G16", "I16", "A16", "W16", "X161", "X162", "X163", "S170", "X171", "X180", "P180", "X181", "X190")   # SX-ACC-1.5.0-1 / SX-ACC-1.5.1-1 (X151) / SX-ACC-1.6.0-1 (V16) / SX-ACC-1.6.1-1 (X161) / SX-ACC-1.6.2-1 (X162) / SX-ACC-1.6.3-1 (X163) / SX-ACC-1.7.0-1 (S170) successor cases (v1.5.0 kit): not part of this contract

import hashlib
import inspect
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _digest(contract, drop: tuple[str, ...]) -> str:
    """The digest of the contract tables without the cases in `drop` (the formula of test_a7_acceptance / test_a6_ata)."""
    f = lambda d: {k: v for k, v in d.items() if k not in drop}                       # noqa: E731
    gen = {k: v for k, v in contract.GENERATED_FIXTURES.items() if not k.startswith(tuple(c.lower() + "_" for c in drop))}
    return hashlib.sha256(json.dumps([f(contract.INVENTORY), f(contract.MEASUREMENTS),
                                      [c for c in contract.CASE_ORDER if c not in drop], f(contract.inherited_case_fixtures()),
                                      contract.inherited_pins(), gen], sort_keys=True).encode()).hexdigest()


# ---- version and contract identity ----------------------------------------------------------------------------------------
def test_candidate_version_is_beta_1():
    """Historical meaning kept: the candidate this kit contract (SX-ACC-1.4.0b1-1) was qualified on is v1.4.0-beta.1, and
    its identity stays recorded in its own guide. beta.2 (WS-KIT, intended): the tree now reports version 1.4.0 with the
    candidate label beta.2 (owner decision, Beta.2 directive section 11), pinned by the versioned successor
    tests/test_b2_kit.py::test_candidate_version_is_1_4_0_candidate_beta_2. beta.3 (WS-KIT, intended): candidate label
    beta.3, pinned by tests/test_b3_kit.py::test_candidate_version_is_1_4_0_candidate_beta_3. v1.4.0 final: stable
    metadata 1.4.0 with no candidate label, pinned by tests/test_f140_kit.py::test_stable_version_metadata_1_4_0_without_
    candidate_label."""
    import statexplore

    assert (statexplore.__version__, getattr(statexplore, "__candidate__", None)) in (("1.4.0-beta.1", None),
                                                                                       ("1.4.0", "beta.2"),
                                                                                       ("1.4.0", "beta.3"),
                                                                                       ("1.4.0", None),
                                                                                       ("1.5.0", None),
                                                                                       ("1.5.1", None), ("1.6.0", None), ("1.6.1", None), ("1.6.2", None), ("1.6.3", None), ("1.7.0", None), ("1.7.1", None), ("1.8.0", None), ("1.8.1", None), ("1.9.0", None))
    guide = (ROOT / "docs/v1.4.0-beta.1/manual_acceptance_v1.4.0-beta.1.md").read_text(encoding="utf-8")
    assert "SX-ACC-1.4.0b1-1" in guide and "276" in guide


def test_acceptance_kit_b1_identity_with_unchanged_a7_inventory():
    from statexplore.acceptance import contract

    # beta.2 (WS-KIT, intended): SX-ACC-1.4.0b2-1 = this b1-1 contract unchanged + case B2 (tests/test_b2_kit.py pins
    # the b1-1 digest); B2 is left out here
    # beta.3 (WS-KIT, intended): SX-ACC-1.4.0b3-1 = b2-1 unchanged + case B3 (tests/test_b3_kit.py); B3 is left out too;
    # v1.4.0 final: SX-ACC-1.4.0-1 = b3-1 unchanged + case F1 (tests/test_f140_kit.py); F1 is left out as well
    assert contract.CONTRACT_VERSION in ("SX-ACC-1.4.0b1-1", "SX-ACC-1.4.0b2-1", "SX-ACC-1.4.0b3-1", "SX-ACC-1.4.0-1", "SX-ACC-1.5.0-1", "SX-ACC-1.5.1-1", "SX-ACC-1.6.0-1", "SX-ACC-1.6.1-1", "SX-ACC-1.6.2-1", "SX-ACC-1.6.3-1", "SX-ACC-1.7.0-1", "SX-ACC-1.7.1-1", "SX-ACC-1.8.0-1", "SX-ACC-1.8.1-1", "SX-ACC-1.9.0-1")
    assert sum(len(v) for k, v in contract.INVENTORY.items() if k not in ("B2", "B3", "F1") + V15) == 276 \
        and len(contract.INVENTORY["B1"]) == 21
    assert sum(len(v) for k, v in contract.MEASUREMENTS.items() if k not in ("B2", "B3", "F1") + V15) == 12
    # every case, check id, measurement and pin of SX-ACC-1.4.0a7-1 unchanged (digest of the v1.4.0-alpha.7 tables) ...
    assert _digest(contract, ("B1", "B2", "B3", "F1") + V15) == "ffe76d8b06d159bc49b568ba1ce3eb64e1cfaf963b853fa9090ba4edd78275ec"
    # ... and therefore of a6-1 and a5-1 (the digests pinned by test_a6_ata.py / test_a7_acceptance.py)
    assert _digest(contract, ("A7", "B1", "B2", "B3", "F1") + V15) == "4068c8739a1b4e6147b64b2fd11f27fec534544ef8171ab233db64b00a7bfbb6"
    assert _digest(contract, ("A6", "A7", "B1", "B2", "B3", "F1") + V15) == \
        "941adfeb9958983b21d22838b7e15b429de0d00a2c18b6108d72c38095366d52"
    assert [c for c in contract.CASE_ORDER if c not in ("B2", "B3", "F1") + V15][-4:] == ["A5", "A6", "A7", "B1"]
    assert contract.CASE_FIXTURES["B1"] == []
    assert contract.MEASUREMENTS["B1"] == ["B1.replay_direct_s", "B1.replay_source_s"]
    assert len(contract.PINNED_FIXTURES) == 10                         # the official fixture set is unchanged


def test_acceptance_case_b1_inventory_and_generated_fixtures(tmp_path):
    from statexplore.acceptance import cases, cases_b1, contract

    inv = contract.INVENTORY["B1"]
    assert inv == cases_b1.CHECK_IDS and len(set(inv)) == 21
    assert contract.MEASUREMENTS["B1"] == cases_b1.MEASURE_IDS
    src = inspect.getsource(cases_b1)
    literal = set(re.findall(r'check\(\s*"(B1\.[^"]+)"', src))
    groups = {c for g in (cases_b1.TEACH_CHECKS, cases_b1.ISO_CHECKS, cases_b1.INPUT_CHECKS, cases_b1.FINDER_CHECKS)
              for c, _ in g}
    assert literal == set(inv) and groups <= set(inv)            # every declared id is recorded by the case, nothing else
    assert [c for c, _ in cases.CASES] == contract.CASE_ORDER
    files = cases_b1.write_fixtures(tmp_path)
    assert {n: hashlib.sha256(p.read_bytes()).hexdigest() for n, p in files.items()} == \
        {n: v for n, v in contract.GENERATED_FIXTURES.items() if n.startswith("b1_")}
    # project B = project A with the outcome + 100 EXACTLY in the written decimals; everything else identical
    a = files["b1_teach_a.csv"].read_text(encoding="ascii").splitlines()
    b = files["b1_teach_b.csv"].read_text(encoding="ascii").splitlines()
    assert a[0] == b[0] == "x1,x2,c,h,y" and len(a) == len(b) == 91
    for ra, rb in zip(a[1:], b[1:]):
        *xa, ya = ra.split(",")
        *xb, yb = rb.split(",")
        assert xa == xb and int(yb.replace(".", "")) - int(ya.replace(".", "")) == 1_000_000
    assert len(files["b1_big.csv"].read_text(encoding="ascii").splitlines()) == 20_002          # 20,001 rows
    assert len(files["b1_replay.csv"].read_text(encoding="ascii").splitlines()) == 16_001


def test_acceptance_kit_texts_name_beta1():
    """beta.2 (WS-KIT, intended): the launchers name the 1.4.0 / beta.2 candidate and the README the b2-1 contract that
    extends b1-1 (tests/test_b2_kit.py); the b1-1 description (276 mandatory checks, case B1) and the beta.1 guide stay."""
    kit = ROOT / "packaging/acceptance_kit"
    for f in ("README.md", "Run_Acceptance.cmd", "Run_Acceptance.ps1"):
        t = (kit / f).read_text(encoding="utf-8")
        assert ("beta.1" in t or "beta.2" in t or "beta.3" in t) and "alpha.7-portable" not in t and "v1.4.0-alpha.7 contract" not in t, f
    readme = (kit / "README.md").read_text(encoding="utf-8")
    assert "SX-ACC-1.4.0b1-1" in readme and "276 mandatory checks" in readme and "| B1 |" in readme
    # the beta.1 guide stays where the beta.1 kit found it (exactly once under docs/)
    found = sorted((ROOT / "docs").glob("*/manual_acceptance_v1.4.0-beta.1.md"))
    assert found == [ROOT / "docs/v1.4.0-beta.1/manual_acceptance_v1.4.0-beta.1.md"]
    guide = found[0].read_text(encoding="utf-8")
    assert "SX-ACC-1.4.0b1-1" in guide and "276" in guide and "Teaching Studio" in guide
    assert 'glob(f"*/manual_acceptance_v{__version__}.md")' in (ROOT / "tools/make_acceptance_kit.py").read_text(
        encoding="utf-8")


def test_acceptance_b1_red_pin_fails_only_the_fixture_check(tmp_path, monkeypatch):
    from statexplore.acceptance import Ctx, cases_b1, contract

    ctx = Ctx(tmp_path / "fx", tmp_path / "work", quick=True, staged={})
    ctx.case = "B1"
    cases_b1.fixtures(ctx)
    monkeypatch.setitem(contract.GENERATED_FIXTURES, "b1_long.csv", "0" * 64)
    cases_b1.fixtures(ctx)
    assert [r["status"] for r in ctx.rows] == ["PASS", "FAIL"]


# ---- the case on this tree ------------------------------------------------------------------------------------------------
@pytest.mark.r
def test_acceptance_case_b1_passes_on_this_tree(tmp_path):
    from statexplore.acceptance import Ctx, cases_b1, contract

    ctx = Ctx(tmp_path / "fx", tmp_path / "work", quick=True, staged={})
    ctx.case = "B1"
    cases_b1.case_b1(ctx)
    assert sorted(r["check_id"] for r in ctx.rows) == sorted(contract.INVENTORY["B1"])        # every check, once
    assert {r["check_id"]: r["status"] for r in ctx.rows} == {k: "PASS" for k in contract.INVENTORY["B1"]}, \
        [r for r in ctx.rows if r["status"] != "PASS"]
    assert sorted(m["id"] for m in ctx.measures) == sorted(contract.MEASUREMENTS["B1"])
    assert all(isinstance(m["value"], float) and m["value"] > 0 for m in ctx.measures)
    assert contract.verify(["B1"], ctx.rows, ctx.measures, ["B1"], ["B1"]) == []


# ---- red controls: the alpha.7 behaviour of ONE corrected item at a time ---------------------------------------------------
def _a7_teaching_page(monkeypatch):
    """EXT-A7-03 (Teaching Studio) as in alpha.7: a project switch only reloaded the editor (keeping the whole model,
    origin included); every completion was accepted and shown; actions used whatever was shown."""
    from statexplore.gui.pages import teaching as TP

    def reload(self, same_project=True):
        keep = None
        try:
            keep = self.editor.model()
        except ValueError:
            pass
        self.editor.set_dataset(self.state.dataset)
        if keep is not None and self.state.dataset is not None and all(
                v in self.state.dataset.variables for v in [keep.outcome] + keep.variables):
            self.editor.set_model(keep)
        self._refresh_saved()
        self._model_changed()

    def done(self, out, ctx=None, gen=None, ds=None):
        result, artifacts = out
        self.state.add_result(result, artifacts)
        self.current, self._current_ctx = (result, artifacts), ctx
        self.code_btn.setEnabled(True)
        self.save_btn.setEnabled(bool(result.plots))
        TP.render(self.output, result, artifacts)

    monkeypatch.setattr(TP.TeachingPage, "_reload", reload)
    monkeypatch.setattr(TP.TeachingPage, "_project_changed", lambda self: self._reload())
    monkeypatch.setattr(TP.TeachingPage, "_metadata_changed", lambda self: self._reload())
    monkeypatch.setattr(TP.TeachingPage, "_done", done)
    monkeypatch.setattr(TP.TeachingPage, "_failed",
                        lambda self, msg, ctx, gen: self.output.setHtml(f"<p style='color:#c62828'>{msg}</p>"))
    monkeypatch.setattr(TP.TeachingPage, "_valid_current", lambda self: self.current)


def _a7_isolation(monkeypatch):
    """EXT-A7-03 audit pages as in alpha.7: completions accepted whatever project is open, output kept on a switch."""
    from statexplore.gui.pages import comparison as CP
    from statexplore.gui.pages import eda as EP

    for mod, cls in ((EP, EP.EdaPage), (CP, CP.ComparisonPage)):
        monkeypatch.setattr(mod, "bound", lambda state, ctx, fn, on_stale=None: fn)
        monkeypatch.setattr(mod, "live", lambda state, ctx: True)
        monkeypatch.setattr(cls, "_clear_output", lambda self: None)


def _a7_inputs(monkeypatch):
    """EXT-A7-01 as in alpha.7: validate() of v1.4.0-alpha.7 (held numbers only had to pass float(); no confidence /
    mode checks) and typed held numbers converted with float() (which accepts nan, inf, 1e999)."""
    from statexplore.analysis import teaching as T
    from statexplore.analysis.models import ModelCheckError, check_model

    def validate(ds, m, p):
        ds = T.model_view(ds, m)
        try:
            check_model(ds, m)
        except ModelCheckError as e:
            raise T.TeachingInputError(str(e)) from None
        vs = m.variables
        for v in (p.x, p.group, p.panel):
            if v is not None and v not in vs:
                raise T.TeachingInputError(f"{ds.var(v).display_name} is not in the model.")
        chosen = [v for v in (p.x, p.group, p.panel) if v]
        if len(set(chosen)) != len(chosen):
            raise T.TeachingInputError("x, group and panel must be different variables.")
        if p.backend not in T.BACKENDS or p.fmt not in T.FORMATS:
            raise T.TeachingInputError("Unknown backend or format.")
        for name, value in (p.held or {}).items():
            if name not in vs or name in chosen:
                raise T.TeachingInputError(f"{ds.var(name).display_name} is not a held predictor of this model.")
            if ds.var(name).is_categorical:
                labels = [ds.level_label(name, c) for c in ds.levels(name)]
                if str(value) not in labels:
                    raise T.TeachingInputError(f"{value!r} is not a category of {ds.var(name).display_name}.")
            else:
                try:
                    float(value)
                except (TypeError, ValueError):
                    raise T.TeachingInputError(f"{ds.var(name).display_name}: enter a number.") from None

    monkeypatch.setattr(T, "validate", validate)
    monkeypatch.setattr(T, "parse_number", lambda text, what="the value": float(text))


def _a7_finder(monkeypatch):
    """EXT-A7-02 as in alpha.7: substring matching of the messages (v1.4.0-alpha.7 teaching_finder._from_results)."""
    from statexplore.analysis import teaching_finder as TF

    unstable = ("singular", "separation", "did not converge", "convergence", "condition number", "large standard errors")
    assumption = ("shapiro", "levene", "breusch", "proportional-odds", "proportional odds", "sphericity",
                  "heteroscedastic", "non-normal", "nominal_test")

    def from_results(project):
        out = []
        for r in project.results:
            text = " ".join(r.messages).lower()
            for cat, keys in (("Unstable estimates", unstable), ("Assumption violation", assumption)):
                if any(k in text for k in keys):
                    out.append(TF.Example(cat, r.title, next(m for m in r.messages if any(k in m.lower() for k in keys)),
                                          f"result {r.id}"))
        return out

    monkeypatch.setattr(TF, "_from_results", from_results)
    monkeypatch.setattr(TF, "classify", lambda text, topic: "positive" if any(
        k in text.lower() for k in (unstable if topic == "unstable" else assumption)) else "unknown")


def _a7_deferral(monkeypatch):
    """42A-02 as in alpha.7: no deferral (workflow B pools with mmrm and survey-declared searches were accepted; the
    other refusals had no deferral id / text)."""
    from statexplore.discovery import validate as V

    monkeypatch.setattr(V, "deferred", lambda run, cfg=None: [])


def _a7_d10(monkeypatch):
    """42A-03 as in alpha.7: the stored-basis route refused standardized targets and class contrasts
    (PRED-BASIS-AVERAGE) and gave no slopes (note PRED-SLOPE-BASIS)."""
    from statexplore.viz import predict as PR

    real = PR.build

    def build(worker, result, spec, timeout=120.0):
        e = PR.assess(result)
        if e.ok and e.route == "basis":
            if spec.target != "conditional" or (spec.contrast is not None and result.kind in ("ordinal_reg",
                                                                                               "multinom_reg")):
                raise PR.PredictionError("PRED-BASIS-AVERAGE", "standardized targets / class contrasts are not "
                                         "available on the stored-basis route (alpha.7)")
            out = real(worker, result, spec, timeout)
            out["marginal"] = None
            return out
        return real(worker, result, spec, timeout)

    monkeypatch.setattr(PR, "build", build)


def _a7_replay(monkeypatch):
    """A7-P01 as in alpha.7: exported portable scripts without the direct-run launcher."""
    from statexplore.export import exporters as EX

    monkeypatch.setattr(EX, "DIRECT_RUN_LAUNCHER", "")


RED = {   # item: (patch, step, checks that must fail, checks that may also fail as a consequence)
    "EXT-A7-03 teaching": (_a7_teaching_page, "gui", {"B1.teach.switch_clears", "B1.teach.comparison_add",
                                                     "B1.teach.delayed_dropped"}, {"B1.teach.b_draw_exact"}),
    "EXT-A7-03 isolation": (_a7_isolation, "gui", {"B1.iso.eda_late", "B1.iso.comparison_late"}, set()),
    "EXT-A7-01": (_a7_inputs, "gui", {"B1.teach.input_refused"}, set()),
    "EXT-A7-02": (_a7_finder, "gui", {"B1.finder.neutral", "B1.finder.positive"}, set()),
    "42A-02": (_a7_deferral, "validation", {"B1.val.deferred_refused"}, set()),
    "42A-03": (_a7_d10, "d10", {"B1.d10.standardized", "B1.d10.slope", "B1.d10.class_contrast"}, set()),
    "A7-P01": (_a7_replay, "replay", {"B1.replay.time_bound", "B1.replay.launcher_inert"}, set()),
}


@pytest.mark.r
@pytest.mark.qt_no_exception_capture
@pytest.mark.parametrize("item", sorted(RED))
def test_acceptance_case_b1_red_controls_fail_exactly_their_checks(tmp_path, monkeypatch, item):
    from statexplore.acceptance import Ctx, cases_b1
    from statexplore.analysis.session import RSession

    patch, step, must, may = RED[item]
    patch(monkeypatch)
    ctx = Ctx(tmp_path / "fx", tmp_path / "work", quick=True, staged={})
    ctx.case = "B1"
    files = cases_b1.write_fixtures(ctx.dir("data"))
    w = ctx.worker()
    try:
        ses = RSession(w, ctx.dir("session"))
        fit = cases_b1.fitter(ses)
        {"gui": lambda: cases_b1._gui(ctx, files, fit), "validation": lambda: cases_b1._validation(ctx, ses, files),
         "d10": lambda: cases_b1._d10(ctx, w, fit, files), "replay": lambda: cases_b1._replay(ctx, w, files)}[step]()
    finally:
        w.stop()
    rows = {r["check_id"]: r["status"] for r in ctx.rows}
    bad = {k for k, v in rows.items() if v != "PASS"}
    assert must <= bad <= must | may, (item, rows)
    assert len(rows) == len(ctx.rows) and len(rows) > len(must)    # the step's other checks ran (and passed)


# ---- ATA adapter 0.8.0 / ATA-CONTRACT-1.8.0 (the adapter's own unittest suite: qa/ata_adapter/tests/test_x18.py) --------
def test_ata_080_pure_suite():
    import importlib.util
    import sys
    import unittest

    ata = ROOT / "qa/ata_adapter"
    if str(ata) not in sys.path:
        sys.path.insert(0, str(ata))
    spec = importlib.util.spec_from_file_location("ata_test_x18", ata / "tests/test_x18.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    m.setUpModule()
    suite = unittest.TestSuite()
    for cls in (m.Pure18, m.Runtime18, m.Scorers18):
        suite.addTests(unittest.TestLoader().loadTestsFromTestCase(cls))
    res = unittest.TextTestRunner(verbosity=0).run(suite)
    assert res.wasSuccessful() and res.testsRun == 14, (res.failures, res.errors)
