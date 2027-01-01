"""v1.5.0 KIT: acceptance kit SX-ACC-1.5.0-1 = SX-ACC-1.4.0-1 unchanged (345 checks, 12 measurements) + cases C15, P15,
R15, T15, M15, G15 (WS carry / prec / rcode / teach / mi + pool / migui) and N1 (native file dialogs, real display only).

Pure tests here (no R): contract identity (the digest of the published SX-ACC-1.4.0-1 tables), the new inventories
against the case source, the embedded reference inputs re-derived from the committed fixtures, the shipped-content pins,
fail-closed rules (N1 BLOCKED offscreen; a full run with an in-process widget dialog fails), packaging of every runtime
data file, kit texts. The cases themselves run from source in tests/test_v150_kit_cases.py.
"""
from __future__ import annotations

import hashlib
import importlib.util
import inspect
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
V15 = ("C15", "P15", "R15", "T15", "M15", "G15", "N1")
ACC_140_1_DIGEST = "4262763eb6cf8ca1574d47b1fff1f69dc624c71a957d8a6bef115a483e9327f4"   # SX-ACC-1.4.0-1 at fa919a9
V151 = ("X151", "V16", "G16", "I16", "A16", "W16", "X161", "X162", "X163", "S170", "X171", "X180", "P180", "X181", "X190")   # v1.7.0: + S170 (tests/test_v170_kit.py); v1.6.3: + X163 (tests/test_v163_kit.py); v1.6.2: + X162 (tests/test_v162_kit.py); v1.6.1: + X161 (tests/test_v161_kit.py); v1.6.0: + V16 (tests/test_v160_kit.py); v1.5.1: SX-ACC-1.5.1-1 = SX-ACC-1.5.0-1 unchanged + X151 (tests/test_v151_kit.py); left out here


def _digest(contract, drop: tuple[str, ...]) -> str:
    """The digest of the contract tables without the cases in `drop` (the formula of test_b3_kit / test_f140_kit)."""
    f = lambda d: {k: v for k, v in d.items() if k not in drop}                       # noqa: E731
    gen = {k: v for k, v in contract.GENERATED_FIXTURES.items() if not k.startswith(tuple(c.lower() + "_" for c in drop))}
    return hashlib.sha256(json.dumps([f(contract.INVENTORY), f(contract.MEASUREMENTS),
                                      [c for c in contract.CASE_ORDER if c not in drop], f(contract.inherited_case_fixtures()),
                                      contract.inherited_pins(), gen], sort_keys=True).encode()).hexdigest()


# ---- contract identity ----------------------------------------------------------------------------------------------------
def test_KIT150_contract_identity_inherited_345_unchanged():
    from statexplore.acceptance import contract

    assert contract.CONTRACT_VERSION in ("SX-ACC-1.5.0-1", "SX-ACC-1.5.1-1", "SX-ACC-1.6.0-1", "SX-ACC-1.6.1-1", "SX-ACC-1.6.2-1", "SX-ACC-1.6.3-1", "SX-ACC-1.7.0-1", "SX-ACC-1.7.1-1", "SX-ACC-1.8.0-1", "SX-ACC-1.8.1-1", "SX-ACC-1.9.0-1")   # v1.5.0, or its successor (+ X151)
    assert _digest(contract, V15 + V151) == ACC_140_1_DIGEST                   # every inherited case / id / pin / order
    assert sum(len(v) for k, v in contract.INVENTORY.items() if k not in V15 + V151) == 345
    assert sum(len(v) for v in contract.MEASUREMENTS.values()) == 12 and not set(V15) & set(contract.MEASUREMENTS)
    assert {c: len(contract.INVENTORY[c]) for c in V15} == {"C15": 7, "P15": 5, "R15": 4, "T15": 4, "M15": 11, "G15": 11, "N1": 9}
    assert sum(len(v) for k, v in contract.INVENTORY.items() if k not in V151) == 396
    assert [c for c in contract.CASE_ORDER if c not in V151][-7:] == list(V15) and contract.REAL_DISPLAY_CASES == ["N1"]
    assert all(contract.CASE_FIXTURES[c] == [] for c in V15)
    assert len(contract.PINNED_FIXTURES) == 10 and contract.MANUAL_FIXTURES == {
        "beta2_multinomial_ill_scaled.sxp": "32987487fc74f6ba3fd6d04954f51a9842101242c2c3f26aab39da63ca028a35"}
    inherited = {k for c, v in contract.INVENTORY.items() if c not in V15 + V151 for k in v}
    for c in V15:
        assert not inherited & set(contract.INVENTORY[c]) and all(k.startswith(c + ".") for k in contract.INVENTORY[c])
        assert contract.verify([c], [], [], [c], [c])                  # an empty run never satisfies the contract
        assert contract.resolve({c}) == ([c], [], "targeted")
    # the docstring states the counts of the inventory
    assert "(396 checks, 12 measurements)" in contract.__doc__ and "SX-ACC-1.5.0-1" in contract.__doc__


def test_KIT150_inventories_are_the_case_source():
    from statexplore.acceptance import cases, cases_v150, contract, native_suite

    assert [c for c, _ in cases.CASES] == contract.CASE_ORDER
    for c in ("C15", "P15", "R15", "T15", "M15"):
        assert contract.INVENTORY[c] == cases_v150.CHECK_IDS[c], c
    assert contract.INVENTORY["N1"] == [c for c, _ in native_suite.NATIVE_CHECKS]
    from statexplore.acceptance import cases_g15

    assert contract.INVENTORY["G15"] == cases_g15.CHECK_IDS
    assert set(re.findall(r'check\(\s*"(G15\.[^"]+)"', inspect.getsource(cases_g15))) == set(cases_g15.CHECK_IDS)
    src = inspect.getsource(cases_v150)
    literal = set(re.findall(r'check\(\s*"((?:C15|P15|R15|T15|M15)\.[^"]+)"', src))
    assert literal == {k for c in ("C15", "P15", "R15", "T15", "M15") for k in contract.INVENTORY[c]}
    groups = [cases_v150.C15_A07, cases_v150.C15_ROUTE, cases_v150.C15_VAL, cases_v150.C15_STUDIO, cases_v150.C15_IDS,
              cases_v150.P15_PURE, cases_v150.P15_R, cases_v150.R15_STATIC, cases_v150.R15_GUI, cases_v150.R15_FRESH,
              cases_v150.T15_PURE, cases_v150.T15_GUI, cases_v150.M15_PURE, cases_v150.M15_R]
    ids = [c for g in groups for c, _ in g]
    assert len(ids) == len(set(ids))                                   # every guarded step declares its own ids
    assert set(ids) | {"C15.fixtures"} == literal


# ---- embedded inputs and shipped-content pins -------------------------------------------------------------------------------
def test_KIT150_embedded_inputs_are_the_committed_fixtures():
    from statexplore.acceptance import v150_data

    spec = importlib.util.spec_from_file_location("make_v150_kit_data", ROOT / "tools" / "make_v150_kit_data.py")
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    assert set(tool.SOURCES) == set(v150_data.SOURCES) == set(v150_data.SHA256)
    for name in tool.SOURCES:
        want = tool.payload(name)
        assert v150_data.load(name) == want, name
        assert hashlib.sha256(want).hexdigest() == v150_data.SHA256[name]
    assert (ROOT / "src/statexplore/acceptance/v150_data.py").read_text(encoding="utf-8") == tool.render()
    # the genuine v1.4.0 record is the carry fixture of PROVENANCE.txt
    assert v150_data.SHA256["A07_D10_SXP"] == "14ba3ed66f3fef6ed175cfb0b4b503845a47203030202c6251ca3bb0e674c0e0"


def test_KIT150_embedded_input_changed_is_refused(monkeypatch):
    from statexplore.acceptance import v150_data

    monkeypatch.setitem(v150_data.SHA256, "PF06_CASES_JSON", "0" * 64)
    with pytest.raises(ValueError, match="changed"):
        v150_data.load("PF06_CASES_JSON")


def test_KIT150_G15_generated_data_is_the_migui_source_generator(tmp_path):
    import sys

    sys.path.insert(0, str(ROOT))
    from statexplore.acceptance import cases_g15, contract
    from tests import v150_migui_data as M

    files = cases_g15.write_fixtures(tmp_path / "k")
    assert files["g15_mi.csv"].read_bytes() == M.write_csv(tmp_path / "s.csv", 1555, 80).read_bytes()
    assert {n: hashlib.sha256(p.read_bytes()).hexdigest() for n, p in files.items()} == \
        {n: contract.GENERATED_FIXTURES[n] for n in files}


def test_KIT150_teaching_manifest_and_simulation_pins():
    from statexplore import teaching_library as TL
    from statexplore.acceptance import cases_v150, contract

    man = ROOT / "src/statexplore/teaching_library/data/manifest.json"
    assert TL.file_digest(man) == contract.TEACHING_LIBRARY_MANIFEST
    assert cases_v150.sim_digest() == contract.SIM_REPLAY_SHA256


# ---- fail-closed rules ---------------------------------------------------------------------------------------------------
def test_KIT150_N1_offscreen_is_blocked_never_a_pass(tmp_path, monkeypatch):
    from statexplore.acceptance import Ctx, cases_v150, contract
    from statexplore.acceptance import native_dialogs as ND

    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    ND.ROUTES[:] = [{"route": ND.ROUTE_WIDGET, "case": "earlier"}]
    ctx = Ctx(tmp_path / "fx", tmp_path / "work", quick=True, staged={})
    ctx.case = "N1"
    try:
        cases_v150.case_n1(ctx)
    finally:
        routes = list(ND.ROUTES)
        ND.ROUTES.clear()
    assert [r["check_id"] for r in ctx.rows] == contract.INVENTORY["N1"]
    assert {r["status"] for r in ctx.rows} == {"BLOCKED"}
    assert routes[0] == {"route": ND.ROUTE_WIDGET, "case": "earlier"}      # the run's earlier routes are kept
    errs = contract.verify(["N1"], ctx.rows, ctx.measures, ["N1"], ["N1"])
    assert errs and "9 check(s) not PASS" in " ".join(errs)


def _stub_cases(contract, widget: bool):
    from statexplore.acceptance import native_dialogs as ND

    def make(cid):
        def fn(ctx):
            for k in contract.INVENTORY[cid]:
                ctx.check(k, k, True, True)
            for m in contract.MEASUREMENTS.get(cid, []):
                ctx.measure(m, m, 1.0, "s")
            if widget and cid == "B2":
                ND.ROUTES.append({"route": ND.ROUTE_WIDGET, "kind": "folder", "step": "stub"})
        fn.__doc__ = f"stub {cid}"
        return fn
    return [(c, make(c)) for c in contract.CASE_ORDER]


@pytest.mark.r
@pytest.mark.parametrize("widget", [False, True])
def test_KIT150_full_run_with_an_in_process_widget_dialog_fails(tmp_path, widget):
    """A controlled full run (stub cases recording every declared id PASS): PASS without in-process dialogs; FAIL with
    one Qt widget dialog interaction (F140-QUAL-04 rule of SX-ACC-1.5.0-1), named in the coverage errors."""
    from statexplore.acceptance import contract, run

    (tmp_path / "fx").mkdir()
    (tmp_path / "fx" / "stub.csv").write_bytes(b"a\n1\n")
    pins = {"stub.csv": hashlib.sha256(b"a\n1\n").hexdigest()}
    (tmp_path / "fx" / "fixtures_SHA256SUMS.txt").write_text(f"{pins['stub.csv']}  stub.csv\n", encoding="utf-8")
    z, verdict = run(tmp_path / "fx", tmp_path / "out", None, quick=False, pins=pins,
                     cases_list=_stub_cases(contract, widget))
    # v1.5.1: the full run of the successor contract = the 396 checks of SX-ACC-1.5.0-1 + the cases in V151
    assert verdict["mode"] == "full" and verdict["checks"] == 396 + sum(len(contract.INVENTORY.get(c, [])) for c in V151)
    if widget:
        assert verdict["overall"] == "FAIL"
        assert any("answered in-process as Qt widget dialogs" in e for e in verdict["coverage_errors"])
    else:
        assert verdict["overall"] == "PASS", verdict["coverage_errors"]


# ---- packaging -------------------------------------------------------------------------------------------------------------
def test_KIT150_runtime_data_files_ship_in_wheel_and_frozen_build():
    """Every non-Python file the application reads at run time (src/statexplore) is covered by the setuptools
    package-data patterns AND by the PyInstaller spec's datas; tests/fixtures are never shipped."""
    import fnmatch

    tomltxt = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    m = re.search(r'\[tool\.setuptools\.package-data\]\s*statexplore = \[([^\]]*)\]', tomltxt)
    pats = re.findall(r'"([^"]+)"', m.group(1))
    assert pats == ["r/*.R", "teaching_library/data/*.json", "teaching_library/data/*/*.json"]
    spec = (ROOT / "packaging/statexplore.spec").read_text(encoding="utf-8")
    assert '(str(root / "src" / "statexplore" / "teaching_library" / "data"), "statexplore/teaching_library/data")' in spec
    pkg = ROOT / "src" / "statexplore"
    data = [p.relative_to(pkg).as_posix() for p in pkg.rglob("*") if p.is_file() and p.suffix not in (".py", ".pyc")
            and "__pycache__" not in p.parts]
    assert data
    for rel in data:
        assert any(fnmatch.fnmatchcase(rel, pat) and rel.count("/") == pat.count("/") for pat in pats), rel
        frozen = (rel.startswith("teaching_library/data/") or
                  rel in ("r/worker.R", "r/console_worker.R"))
        assert frozen, f"{rel} is not in the PyInstaller datas"
    assert "fixtures" not in spec


# ---- kit texts -------------------------------------------------------------------------------------------------------------
def test_KIT150_kit_texts_name_the_v150_contract_and_the_real_display_rule():
    kit = ROOT / "packaging/acceptance_kit"
    readme = (kit / "README.md").read_text(encoding="utf-8")
    assert "SX-ACC-1.5.0-1" in readme and "396 mandatory checks" in readme
    for c in V15:
        assert f"| {c} |" in readme, c
    assert "SX-ACC-1.4.0-1" in readme and "345 mandatory checks" in readme          # lineage kept
    assert "-RealDisplay" in readme and "BLOCKED" in readme
    for f in ("Run_Acceptance.cmd", "Run_Acceptance.ps1"):
        assert "SX-ACC-1.5.0-1" in (kit / f).read_text(encoding="utf-8"), f
