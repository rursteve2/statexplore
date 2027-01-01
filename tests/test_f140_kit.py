"""v1.4.0 final, integrator KIT: acceptance kit SX-ACC-1.4.0-1 = SX-ACC-1.4.0b3-1 unchanged + case F1 (the final-release
corrections B3-MAN-01..04 and the §3 observations, executed inside the application that runs the kit), the manual-step
fixture (the genuine beta.2 project of the owner's D03(2) step) and the stable 1.4.0 identity.

These tests pin the contract identity (every b3-1 case, check id, measurement and pin unchanged: the digest of the b3-1
tables at 570d0fe, and through it b2-1 / b1-1 / a7-1 / a5-1; F1 purely additive), the F1 inventory against the case
source, the generated fixtures, the manual-step fixture (pin = the source-suite file = the application's embedding;
shipped by the kit builder; recorded and verified by the run's preflight), the kit texts, the final manual guide shipped
for the stable build, and run case F1 from source: every check must pass on this tree. The red evidence of the whole case
against the exact beta.3 tree is recorded by the workstream (docs/v1.4.0/WS_KIT_NOTES.md: 12 of 15 checks FAIL).
"""
from __future__ import annotations

import hashlib
import importlib.util
import inspect
import json
import random
import re
import shutil
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
B3_1_DIGEST = "4d91af8cc3ebb2f8217c7141c111c20bbdeb43ca9adbbe2c7cd001de4fef064a"   # SX-ACC-1.4.0b3-1 tables at 570d0fe
B2_1_DIGEST = "cf00e484139d798fa332c95991e9b239c3232dc0cf5f06dd0a9b78a5c99e92c7"   # SX-ACC-1.4.0b2-1 tables at 2d83bdc
B1_1_DIGEST = "71e100365d8576a397a3f1da5d30555fb8a5be2f55dcf075d0a46956bace8889"   # SX-ACC-1.4.0b1-1 tables at 120cf45
SXP = "beta2_multinomial_ill_scaled.sxp"
SXP_SHA = "32987487fc74f6ba3fd6d04954f51a9842101242c2c3f26aab39da63ca028a35"
GUIDE = ROOT / "docs" / "v1.4.0" / "manual_acceptance_v1.4.0.md"
V15 = ("C15", "P15", "R15", "T15", "M15", "G15", "N1", "X151", "V16", "G16", "I16", "A16", "W16", "X161", "X162", "X163", "S170", "X171", "X180", "P180", "X181", "X190")   # SX-ACC-1.5.0-1 / SX-ACC-1.5.1-1 (X151) / SX-ACC-1.6.0-1 (V16) / SX-ACC-1.6.1-1 (X161) / SX-ACC-1.6.2-1 (X162) / SX-ACC-1.6.3-1 (X163) / SX-ACC-1.7.0-1 (S170) successor cases (tests/test_v150_kit.py)


def _digest(contract, drop: tuple[str, ...]) -> str:
    """The digest of the contract tables without the cases in `drop` (the formula of test_b3_kit.py)."""
    f = lambda d: {k: v for k, v in d.items() if k not in drop}                       # noqa: E731
    gen = {k: v for k, v in contract.GENERATED_FIXTURES.items() if not k.startswith(tuple(c.lower() + "_" for c in drop))}
    return hashlib.sha256(json.dumps([f(contract.INVENTORY), f(contract.MEASUREMENTS),
                                      [c for c in contract.CASE_ORDER if c not in drop], f(contract.inherited_case_fixtures()),
                                      contract.inherited_pins(), gen], sort_keys=True).encode()).hexdigest()


# ---- version and contract identity ----------------------------------------------------------------------------------------
def test_stable_version_metadata_1_4_0_without_candidate_label():
    """Successor of test_b3_kit.py::test_candidate_version_is_1_4_0_candidate_beta_3: the stable build reports 1.4.0 and
    records no candidate label (`_build.json` "candidate": null)."""
    import statexplore

    assert statexplore.__version__ in ("1.4.0", "1.5.0", "1.5.1", "1.6.0", "1.6.1", "1.6.2", "1.6.3", "1.7.0", "1.7.1", "1.8.0", "1.8.1", "1.9.0") and statexplore.__candidate__ is None   # v1.5.0 / v1.5.1 successors
    assert '"candidate": __candidate__' in (ROOT / "packaging/build.py").read_text(encoding="utf-8")


def test_acceptance_kit_f1_identity_with_unchanged_b3_inventory():
    from statexplore.acceptance import contract

    # SX-ACC-1.4.0-1, or its successor SX-ACC-1.5.0-1 (= 1.4.0-1 unchanged + the v1.5.0 cases, tests/test_v150_kit.py)
    assert contract.CONTRACT_VERSION in ("SX-ACC-1.4.0-1", "SX-ACC-1.5.0-1", "SX-ACC-1.5.1-1", "SX-ACC-1.6.0-1", "SX-ACC-1.6.1-1", "SX-ACC-1.6.2-1", "SX-ACC-1.6.3-1", "SX-ACC-1.7.0-1", "SX-ACC-1.7.1-1", "SX-ACC-1.8.0-1", "SX-ACC-1.8.1-1", "SX-ACC-1.9.0-1")
    assert sum(len(v) for k, v in contract.INVENTORY.items() if k not in V15) == 345 and len(contract.INVENTORY["F1"]) == 15
    assert sum(len(v) for k, v in contract.MEASUREMENTS.items() if k not in V15) == 12 and "F1" not in contract.MEASUREMENTS
    # every case, check id, measurement and pin of SX-ACC-1.4.0b3-1 unchanged (digest of the b3-1 tables) ...
    assert _digest(contract, ("F1",) + V15) == B3_1_DIGEST
    # ... and therefore of b2-1, b1-1 (and through them a7-1 / a6-1 / a5-1, pinned by the older kit tests)
    assert _digest(contract, ("B3", "F1") + V15) == B2_1_DIGEST
    assert _digest(contract, ("B2", "B3", "F1") + V15) == B1_1_DIGEST
    assert [c for c in contract.CASE_ORDER if c not in V15][-4:] == ["B1", "B2", "B3", "F1"]
    assert contract.CASE_FIXTURES["F1"] == []
    assert len(contract.PINNED_FIXTURES) == 10                         # the official fixture set is unchanged
    assert [k for k in contract.GENERATED_FIXTURES if k.startswith("f1_")] == ["f1_labels.csv"]
    inherited = {k for c, v in contract.INVENTORY.items() if c not in ("F1",) + V15 for k in v}
    assert not inherited & set(contract.INVENTORY["F1"])              # F1 ids are new
    assert all(k.startswith("F1.") for k in contract.INVENTORY["F1"])
    assert contract.MANUAL_FIXTURES == {SXP: SXP_SHA}
    assert not set(contract.MANUAL_FIXTURES) & set(contract.PINNED_FIXTURES)    # never consumed by a case
    assert contract.verify(["F1"], [], [], ["F1"], ["F1"])            # an empty F1 run never satisfies the contract
    assert contract.resolve({"F1"}) == (["F1"], [], "targeted")


def test_acceptance_case_f1_inventory_and_generated_fixtures(tmp_path):
    from statexplore.acceptance import cases, cases_f1, contract

    inv = contract.INVENTORY["F1"]
    assert inv == cases_f1.CHECK_IDS and len(set(inv)) == 15
    assert contract.MEASUREMENTS.get("F1", []) == cases_f1.MEASURE_IDS == []
    src = inspect.getsource(cases_f1)
    literal = set(re.findall(r'check\(\s*"(F1\.[^"]+)"', src))
    groups = {c for g in (cases_f1.MAN01, cases_f1.MAN02, cases_f1.MAN03, cases_f1.MAN04_GUI, cases_f1.MAN04_R)
              for c, _ in g}
    assert literal == set(inv)                                  # every declared id is recorded by the case, nothing else
    assert groups == set(inv) - {"F1.fixtures"}                  # every guarded step declares exactly its own ids
    assert [c for c, _ in cases.CASES] == contract.CASE_ORDER
    files = cases_f1.write_fixtures(tmp_path)
    got = {n: hashlib.sha256(p.read_bytes()).hexdigest() for n, p in files.items()}
    assert got == {n: contract.GENERATED_FIXTURES[n] for n in got}
    assert set(got) == {n for ns in cases_f1.REUSED.values() for n in ns} | {"f1_labels.csv"}
    assert {p.name for p in tmp_path.iterdir()} == set(got)             # only verified files are left in the folder
    lines = files["f1_labels.csv"].read_text(encoding="ascii").splitlines()
    rows = [dict(zip(lines[0].split(","), ln.split(","))) for ln in lines[1:]]
    assert len(rows) == 300 and {r["g"] for r in rows} == {"1", "2", "3"}
    assert {r["h"] for r in rows} == {"09:00", "10:00", "11:00"}              # digit-leading levels containing ':'
    assert sum(1 for _ in open(files["b1_big.csv"], "rb")) == 20_002          # header + 20,001 rows (the boundary + 1)


def test_manual_fixture_is_the_source_suite_project_and_the_embedding():
    from statexplore.acceptance import b3_data, contract

    src = ROOT / "tests/fixtures/b3_d03" / SXP
    assert hashlib.sha256(src.read_bytes()).hexdigest() == SXP_SHA == contract.MANUAL_FIXTURES[SXP]
    assert b3_data.D03_SXP_SHA256 == SXP_SHA and b3_data.load("D03_SXP") == src.read_bytes()


def test_preflight_records_the_manual_fixture_and_refuses_a_changed_copy(tmp_path):
    """The run's preflight: the manual-step fixture is recorded (PASS), not an unexpected extra; absent = recorded as
    absent (a run from a folder that is not the kit's); a changed copy fails the preflight before anything is fitted."""
    from statexplore.acceptance import contract
    from statexplore.acceptance.integrity import preflight

    fx = tmp_path / "fixtures"
    fx.mkdir()
    shutil.copy(ROOT / "packaging/acceptance_kit/fixtures_SHA256SUMS.txt", fx)
    shutil.copy(ROOT / "tests/fixtures/b3_d03" / SXP, fx / SXP)
    (fx / "other.csv").write_text("a\n1\n", encoding="utf-8")
    rep = preflight(fx, contract.PINNED_FIXTURES, tmp_path / "s1", required={}, manual=contract.MANUAL_FIXTURES)
    assert rep["ok"], rep["errors"]
    assert rep["manual"] == [{"name": SXP, "expected": SXP_SHA, "observed": SXP_SHA, "status": "PASS"}]
    assert rep["extra"] == ["other.csv"]                    # an unknown file is still listed as extra
    (fx / SXP).write_bytes((fx / SXP).read_bytes() + b"\0")
    rep = preflight(fx, contract.PINNED_FIXTURES, tmp_path / "s2", required={}, manual=contract.MANUAL_FIXTURES)
    assert not rep["ok"] and rep["manual"][0]["status"] == "FAIL"
    assert any("manual-step fixture" in e for e in rep["errors"])
    (fx / SXP).unlink()
    rep = preflight(fx, contract.PINNED_FIXTURES, tmp_path / "s3", required={}, manual=contract.MANUAL_FIXTURES)
    assert rep["ok"] and rep["manual"][0]["status"] == "absent"
    # the runner passes the contract's manual table
    src = (ROOT / "src/statexplore/acceptance/__init__.py").read_text(encoding="utf-8")
    assert "manual=contract.MANUAL_FIXTURES" in src


def test_kit_builder_ships_the_manual_fixture_and_the_final_guide(tmp_path, monkeypatch):
    """The real kit builder on a stand-in app folder (fixture pin emptied: the ten fixtures are release data): the kit's
    fixtures folder holds the pinned beta.2 project, and the stable build ships docs/v1.4.0/manual_acceptance_v1.4.0.md
    (the beta.3 guide stays history)."""
    import statexplore
    from statexplore.acceptance import contract

    monkeypatch.setattr(contract, "PINNED_FIXTURES", {})
    monkeypatch.setattr(statexplore, "__candidate__", None)
    monkeypatch.setattr(statexplore, "__version__", "1.4.0")   # v1.5.0: the v1.4.0 kit history stays buildable
    spec = importlib.util.spec_from_file_location("make_acceptance_kit_f140", ROOT / "tools" / "make_acceptance_kit.py")
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    app = tmp_path / "app"
    (app / "_internal" / "statexplore").mkdir(parents=True)
    (app / "StatExplore.exe").write_bytes(b"stand-in")
    (app / "_internal" / "statexplore" / "_build.txt").write_text("commit 000000000000", encoding="utf-8")
    (tmp_path / "fx").mkdir()
    z = tool.main(app, tmp_path / "fx", tmp_path / "out")
    with zipfile.ZipFile(z) as zf:
        names = zf.namelist()
        top = "StatExplore-1.4.0-Acceptance-Kit/"
        assert hashlib.sha256(zf.read(top + "fixtures/" + SXP)).hexdigest() == SXP_SHA
        assert zf.read(top + "manual_acceptance_v1.4.0.md") == GUIDE.read_bytes()
        exp = json.loads(zf.read(top + "expected_build.json"))
        assert exp["contract"] == contract.CONTRACT_VERSION and exp["version"] == "1.4.0"   # v1.5.0 kit: SX-ACC-1.5.0-1
        assert len([n for n in names if n.endswith("manual_acceptance_v1.4.0.md")]) == 1
    # a changed embedding is never shipped
    from statexplore.acceptance import b3_data

    monkeypatch.setattr(b3_data, "D03_SXP_SHA256", "0" * 64)
    with pytest.raises(ValueError, match="changed"):
        tool.main(app, tmp_path / "fx", tmp_path / "out2")


def test_acceptance_kit_texts_name_the_final_contract():
    kit = ROOT / "packaging/acceptance_kit"
    for f in ("README.md", "Run_Acceptance.cmd", "Run_Acceptance.ps1"):
        t = (kit / f).read_text(encoding="utf-8")
        assert "SX-ACC-1.4.0-1" in t and "candidate beta.3)" not in t and "1.4.0-beta.3-portable" not in t, f
    readme = (kit / "README.md").read_text(encoding="utf-8")
    assert "345 mandatory checks" in readme and "| F1 |" in readme and SXP_SHA in readme
    assert "SX-ACC-1.4.0b3-1" in readme and "330 mandatory checks" in readme     # lineage kept


def test_final_guide_names_contract_counts_every_f1_check_and_no_commit_hash():
    from statexplore.acceptance import contract

    t = GUIDE.read_text(encoding="utf-8")
    assert '"version": "1.4.0"' in t and '"candidate": null' in t
    assert "SX-ACC-1.4.0-1" in t and "345 mandatory checks and 12 measurements" in t and "15 checks of case F1" in t
    assert not re.search(r"\b[0-9a-f]{40}\b", t), "the guide must not embed a commit hash"
    for cid in contract.INVENTORY["F1"]:
        assert cid in t, cid
    for sec in ("§4.1", "§4.2", "§4.6", "§4.7", "§4.9", "§4.10", "§4.11"):
        assert sec in t, sec
    for rows in ("b3_c23_3x4.csv` | 95", "b3_c23_3x4_named.csv` | 95", "b3_c23_2x2.csv` | 200",
                 "b3_c23_2x2_zero.csv` | 40", "b3_c23_margin.csv` | 15"):
        assert rows in t, rows
    assert SXP_SHA in t and '"fit_rules_of_rows": 4' in t and '"historical_old_rules": true' in t
    assert "source('validation_reproduce.R')" in t and "Rscript.exe\" validation_reproduce.R" in t
    assert "never counted as a physical PASS" in t
    for item in ("display scaling", "accessibility", "installer", "clean machine"):
        assert item in t.lower(), item
    assert "portable-only" in t
    # the beta.3 guide stays unchanged history
    old = (ROOT / "docs/v1.4.0-beta.3/manual_acceptance_v1.4.0.md").read_text(encoding="utf-8")
    assert "(candidate beta.3)" in old and "SX-ACC-1.4.0b3-1" in old


def test_acceptance_f1_red_pin_fails_only_the_fixture_check(tmp_path, monkeypatch):
    from statexplore.acceptance import Ctx, cases_f1, contract

    ctx = Ctx(tmp_path / "fx", tmp_path / "work", quick=True, staged={})
    ctx.case = "F1"
    cases_f1.fixtures(ctx)
    monkeypatch.setitem(contract.MANUAL_FIXTURES, SXP, "0" * 64)
    cases_f1.fixtures(ctx)
    monkeypatch.setitem(contract.MANUAL_FIXTURES, SXP, SXP_SHA)
    monkeypatch.setitem(contract.GENERATED_FIXTURES, "f1_labels.csv", "0" * 64)
    cases_f1.fixtures(ctx)
    assert [r["status"] for r in ctx.rows] == ["PASS", "FAIL", "FAIL"]


def test_c23_fixture_rows_stated_in_the_guide_are_the_generators():
    from statexplore.acceptance import cases_b3 as K

    rows = {n: len(K.GENERATORS[n](random.Random(f"{K.SEED}:{n}"))) - 1 for n in K.GENERATORS if n.startswith("b3_c23")}
    assert rows == {"b3_c23_3x4.csv": 95, "b3_c23_3x4_named.csv": 95, "b3_c23_2x2.csv": 200,
                    "b3_c23_2x2_zero.csv": 40, "b3_c23_margin.csv": 15}


# ---- the case on this tree ------------------------------------------------------------------------------------------------
@pytest.mark.r
@pytest.mark.qt_no_exception_capture
def test_acceptance_case_f1_passes_on_this_tree(tmp_path):
    from statexplore.acceptance import Ctx, cases_f1, contract

    ctx = Ctx(tmp_path / "fx", tmp_path / "work", quick=True, staged={})
    ctx.case = "F1"
    cases_f1.case_f1(ctx)
    assert sorted(r["check_id"] for r in ctx.rows) == sorted(contract.INVENTORY["F1"])        # every check, once
    assert {r["check_id"]: r["status"] for r in ctx.rows} == {k: "PASS" for k in contract.INVENTORY["F1"]}, \
        [r for r in ctx.rows if r["status"] != "PASS"]
    assert contract.verify(["F1"], ctx.rows, ctx.measures, ["F1"], ["F1"]) == []
