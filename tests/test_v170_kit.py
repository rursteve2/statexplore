"""v1.7.0 KIT: acceptance kit SX-ACC-1.7.0-1 = SX-ACC-1.6.3-1 unchanged (509 checks, 12 measurements; every case, id,
measurement, threshold, order, fixture pin, inherited case fixture list and shipped-content pin) + case S170 (CFA / SEM,
module cases_v170, one or more checks per tracker row A01-A03, B01-B08, C05-C08, D01-D04, E01-E03 of the owner's
verification tracker, no measurement).

Pure tests: contract identity (the digest of the SX-ACC-1.6.3-1 tables of the published v1.6.3 build 45b4b87 reproduced
without S170; the byte copy of that build's contract.py is tests/fixtures/v170/contract_SX-ACC-1.6.3-1.py), the S170
inventory against the case source and the registry, the embedded references (s170_data.REF) against the frozen
independent oracle files (tests/fixtures/v170/oracle*, extracted here by `extract_reference`), the regenerated inputs
against the delivered SHA-256, kit texts and version metadata. The case runs from source in test_v170_kit_cases.py.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
V170_FIX = ROOT / "tests" / "fixtures" / "v170"
# SX-ACC-1.6.3-1 at 45b4b87 (the published v1.6.3 build): _digest(contract, (), PINNED_FIXTURES, CASE_FIXTURES)
ACC_163_1_DIGEST = "436270e84e7984a924df9a1ab9ba51714e8e93f7bd5777a653f764c9b4fa926d"
ACC_162_1_DIGEST = "441eed6be9c7bfb5efc09210d3ce66d73b3ea3a112fa1c55c831f3413c20e4e9"   # its lineage (tests/test_v163_kit.py)
OLD = V170_FIX / "contract_SX-ACC-1.6.3-1.py"   # = git show 45b4b87:src/statexplore/acceptance/contract.py
OLD_SHA256 = "154f3747bdfc71da9939b2548b83fd0c8abbb6ddb1c57fb04696be0f0afdcdf3"
V170 = ("S170",)
V171 = ("X171", "X180", "P180", "X181", "X190")   # v1.8.0: + X180 (tests/test_v180_kit.py); v1.7.1 successor rule: SX-ACC-1.7.1-1 = SX-ACC-1.7.0-1 unchanged + X171 (tests/test_v171_kit.py); left out here
ITEMS = ("a1", "a2", "a3", "b1", "b2", "b3")
ROWS = ["A01", "A02", "A03", "B01", "B02", "B03", "B04", "B05", "B06", "B07", "B08", "C05", "C06", "C07", "C08",
        "D01", "D02", "D03", "D04", "E01", "E02", "E03"]


# ---- reference extraction (frozen oracle JSON -> the compact table embedded in s170_data.REF) -----------------------

def _j(rel: str) -> dict:
    return json.loads((V170_FIX / rel).read_text(encoding="utf-8"))


def _cells(params, se_key, ci_key=None):
    out = []
    for q in params:
        for cell in q["cells"]:
            row = [cell["lavaan"], cell["group"], q["est"], q[se_key]]
            if ci_key:
                row += list(q[ci_key])
            out.append(row)
    return out


def extract_reference() -> dict:
    """The S170 reference values, read from the frozen oracle files (pure NumPy / SciPy / fractions; no lavaan)."""
    b1, b2, b3, b4 = (_j(f"oracle/{n}") for n in ("b01_d01_population.json", "b02_continuous.json",
                                                    "b03_missing.json", "b04_ordinal.json"))
    b6, b7, c5, c6 = (_j(f"oracle/{n}") for n in ("b06_b08_models.json", "b07_nested.json", "c05_paths.json",
                                                    "c06_latent_mediation.json"))
    d3, d4, part = _j("oracle/d03_ordinal_shift.json"), _j("oracle/d04_group_structural.json"), \
        _j("oracle_meas/d02_partial.json")
    sm = b2["single_marker"]
    yb = sm["mlr"]["scaling_variants"]["lavaan_yb_mplus"]
    out = b4["wlsmv_variants"]["outer"]
    ref = {
        "B01": {"a1_a2": b1["a1_a2"], "a1_b1": b1["a1_b1"],
                "entries": [[e["row"], e["col"], e["hand_exact"]] for e in b1["entries_lower_triangle"]]},
        "B02_ML": {"cells": _cells(sm["parameters"], "se_observed", "ci95_observed"),
                   "fit": {k: sm[k] for k in ("chisq", "df", "cfi", "tli", "rmsea_N", "loglik", "npar")}},
        "B02_MLR": {"cells": _cells(sm["parameters"], "se_robust_huber_white_observed_bread"),
                    "scaled": {k: yb[k] for k in ("scaling_factor", "chisq_scaled", "cfi_scaled", "rmsea_scaled_N")}},
        "B03": {"counts": {k: b3["counts"][k] for k in ("listwise_N", "fiml_usable_N", "listwise_per_group",
                                                         "fiml_usable_per_group")},
                "fiml": {"cells": _cells(b3["single_fiml_ML"]["parameters"], "se_observed"),
                         "chisq": b3["single_fiml_ML"]["chisq"], "df": b3["single_fiml_ML"]["df"]},
                "listwise": {"chisq": b3["single_listwise_ML"]["chisq"], "df": b3["single_listwise_ML"]["df"]}},
        "B04": {"levels": {k: [str(x) for x in v] for k, v in b4["levels_present"].items()},
                "thresholds": {t["variable"]: t["thresholds"] for t in out["thresholds"]},
                "stdlv": {q["label"]: [q["est"], q.get("residual_variance_implied")] for q in out["parameters_stdlv"]},
                "df": out["df"]},
        "B06": {"theta_x1": b6["b06_heywood"]["theta_x1_ml"], "und_df": b6["b06_underidentified"]["df"],
                "nonpd_dependency": b6["b06_nonpd"]["exact_linear_dependency_v4_eq_v1_plus_v2"]},
        "B07": {k: [v["lr_chisq"], v["df"], v["lr_pvalue"]] for k, v in b7["comparisons"].items()},
        "B08": {c: {"cells": _cells(b6[c][k]["parameters"], "se_observed"), "chisq": b6[c][k]["chisq"],
                    "df": b6[c][k]["df"]}
                for c, k in (("b08_second_order", "second_order"), ("b08_cross_loading", "with_cross_loading"),
                             ("b08_residual_cov", "with_residual_cov"))},
        "C05": {"exact_rational": {k: c5["exact_rational"][k] for k in ("a", "b", "direct", "indirect",
                                                                         "total_c_plus_ab")},
                "ml_se_squared_exact": dict(c5["exact_more"]["ml_se_squared_exact"]),
                "defined_se": {k: c5["ml"]["defined"][k]["se_observed"] for k in ("indirect", "total")},
                "df": c5["ml_df"]},
        "C06": {v: {"cells": _cells([p for p in c6[v]["parameters"] if "~1" not in p["cells"][0]["lavaan"]],
                                    "se_observed"),
                    "defined": {k: [d["est"], d["se_observed"]] for k, d in c6[v]["defined"].items()},
                    "chisq": c6[v]["chisq"], "df": c6[v]["df"]}
                for v in ("parallel_lavaan_default", "serial_lavaan_default")},
        "D01": {"ave_A": b1["factor_A"]["ave_exact"], "ave_B": b1["factor_B"]["ave_exact"],
                "omega_A": b1["factor_A"]["omega_composite_reliability_exact"],
                "omega_B": b1["factor_B"]["omega_composite_reliability_exact"],
                "htmt_parts": [b1["htmt"][k] for k in ("mean_heterotrait_exact", "mean_monotrait_A_exact",
                                                       "mean_monotrait_B_exact")],
                "htmt_squared": b1["htmt"]["htmt_squared_exact"], "htmt": b1["htmt"]["htmt"],
                "htmt2": b1["htmt"]["htmt2_geometric"]},
        "D02": {"steps": {s: [b2["mg_" + s][k] for k in ("chisq", "df", "npar", "loglik")]
                          for s in ("configural", "metric", "scalar", "strict")},
                "partial": {k: [part[k]["chisq"], part[k]["df"]] for k in ("metric_partial", "scalar_partial")},
                "lr_partial": {k: [part[k]["chisq_diff"], part[k]["df"]] for k in ("lr_metric_partial",
                                                                                    "lr_scalar_partial")}},
        "D03": {"tau": {f: {g: {i: d3["per_group"][f][g][i]["tau"] for i in ITEMS}
                            for g in d3["per_group"][f]} for f in d3["per_group"]},
                "shift": d3["a2_group_B_threshold_shift"]},
        "D04": {k: {"cells": _cells(d4[k]["parameters"], "se_observed"), "chisq": d4[k]["chisq"], "df": d4[k]["df"]}
                for k in ("beta_free", "beta_equal")},
    }
    ref["D04"]["lr"] = [d4["lr_beta_equal"]["chisq_diff"], d4["lr_beta_equal"]["df"]]
    w = d4["wald_beta_equal_observed"]
    ref["D04"]["wald"] = [w["wald_chisq"], w["beta_A"], w["beta_B"]]
    return ref


def _digest(contract, drop, pins, case_fixtures) -> str:
    f = lambda d: {k: v for k, v in d.items() if k not in drop}                       # noqa: E731
    gen = {k: v for k, v in contract.GENERATED_FIXTURES.items() if not k.startswith(tuple(c.lower() + "_" for c in drop))}
    return hashlib.sha256(json.dumps([f(contract.INVENTORY), f(contract.MEASUREMENTS),
                                      [c for c in contract.CASE_ORDER if c not in drop], f(case_fixtures), pins, gen],
                                     sort_keys=True).encode()).hexdigest()


def _old_contract():
    assert hashlib.sha256(OLD.read_bytes()).hexdigest() == OLD_SHA256
    spec = importlib.util.spec_from_file_location("contract_sx_acc_163_1", OLD)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# ---- contract identity ----------------------------------------------------------------------------------------------

def test_KIT170_pinned_digest_is_the_v163_build_contract():
    old = _old_contract()
    assert old.CONTRACT_VERSION == "SX-ACC-1.6.3-1" and sum(len(v) for v in old.INVENTORY.values()) == 509
    assert _digest(old, (), old.PINNED_FIXTURES, old.CASE_FIXTURES) == ACC_163_1_DIGEST
    # its own lineage: the SX-ACC-1.6.2-1 digest pinned by tests/test_v163_kit.py
    assert _digest(old, ("X163",), old.PINNED_FIXTURES, old.CASE_FIXTURES) == ACC_162_1_DIGEST


def test_KIT170_contract_identity_inherited_509_unchanged():
    from statexplore.acceptance import contract

    old = _old_contract()
    n = len(contract.INVENTORY["S170"])
    assert contract.CONTRACT_VERSION in ("SX-ACC-1.7.0-1", "SX-ACC-1.7.1-1", "SX-ACC-1.8.0-1", "SX-ACC-1.8.1-1", "SX-ACC-1.9.0-1")   # v1.7.0, or its successor (+ X171)
    assert _digest(contract, V170 + V171, contract.PINNED_FIXTURES, contract.CASE_FIXTURES) == ACC_163_1_DIGEST
    assert sum(len(v) for k, v in contract.INVENTORY.items() if k not in V170 + V171) == 509
    assert n == 23 and sum(len(v) for k, v in contract.INVENTORY.items() if k not in V171) == 509 + 23 == 532
    assert sum(len(v) for v in contract.MEASUREMENTS.values()) == 12 and "S170" not in contract.MEASUREMENTS
    assert contract.MEASUREMENTS == old.MEASUREMENTS
    order = [c for c in contract.CASE_ORDER if c not in V171]
    assert order[-1] == "S170" and order[:-1] == old.CASE_ORDER
    # S170 consumes exactly one fixture, the already pinned v1.6.0 persistence project (E02 older project)
    assert contract.CASE_FIXTURES["S170"] == ["StatExplore_Test52S_Persistence.sxp"]
    assert "StatExplore_Test52S_Persistence.sxp" in old.PINNED_FIXTURES
    assert contract.REAL_DISPLAY_CASES == old.REAL_DISPLAY_CASES == ["N1"] and contract.PENDING_CASES == {}
    assert (contract.FIXTURE_SET, contract.MANUAL_FIXTURES) == (old.FIXTURE_SET, old.MANUAL_FIXTURES)
    # shipped-content pin re-derived for the v1.7.0 teaching library (SEM lessons; as SX-ACC-1.6.0-1 did); old value kept
    import inspect

    from statexplore import teaching_library as TL

    assert old.TEACHING_LIBRARY_MANIFEST == "84c3c78cc8ed874ce70c9a7d8e0aeb3593ac1395522e4a75f217386eb0e2ae5d" != contract.TEACHING_LIBRARY_MANIFEST
    assert contract.TEACHING_LIBRARY_MANIFEST == TL.file_digest(ROOT / "src/statexplore/teaching_library/data/manifest.json")
    assert old.TEACHING_LIBRARY_MANIFEST in inspect.getsource(contract)
    assert contract.SIM_REPLAY_SHA256 == old.SIM_REPLAY_SHA256
    assert contract.PINNED_FIXTURES == old.PINNED_FIXTURES and contract.GENERATED_FIXTURES == old.GENERATED_FIXTURES
    assert contract.inherited_pins() == old.inherited_pins()
    assert {c: v for c, v in contract.inherited_case_fixtures().items() if c not in V170 + V171} == old.inherited_case_fixtures()
    inherited = {k for c, v in contract.INVENTORY.items() if c not in V170 + V171 for k in v}
    assert not inherited & set(contract.INVENTORY["S170"]) and all(k.startswith("S170.") for k in contract.INVENTORY["S170"])
    assert {c: v for c, v in contract.INVENTORY.items() if c not in V170 + V171} == old.INVENTORY
    assert contract.verify(["S170"], [], [], ["S170"], ["S170"])            # an empty run never satisfies the contract
    assert "(532 checks, 12 measurements)" in contract.__doc__ and "(509 checks, 12 measurements)" in contract.__doc__
    assert old.__doc__.split("(509 checks, 12 measurements).")[0] in contract.__doc__        # lineage text kept


def test_KIT170_S170_inventory_is_the_case_source_and_covers_every_tracker_row():
    import csv

    from statexplore.acceptance import cases, cases_v170, contract

    ids = contract.INVENTORY["S170"]
    assert [c for c, _n in cases_v170.S170_CHECKS] == ids and cases_v170.CHECK_IDS == {"S170": ids}
    assert ("S170", cases_v170.case_s170) in cases.CASES and [c for c, _ in cases.CASES] == contract.CASE_ORDER
    assert ids[0] == "S170.inputs.regenerated" and [k.split(".")[1] for k in ids[1:]] == ROWS
    tracker = ROOT / "docs" / "v1.7.0" / "verification_tracker_v1.7.0.csv"
    if tracker.is_file():                                     # the owner's tracker rows A01-E03 (all covered)
        with tracker.open(encoding="utf-8", newline="") as f:
            rows = {r.get("ID") or r.get("id") or next(iter(r.values())) for r in csv.DictReader(f)}
        assert set(ROWS) <= rows, sorted(set(ROWS) - rows)
    src = (ROOT / "src/statexplore/acceptance/cases_v170.py").read_text(encoding="utf-8")
    assert "_guarded(" in src and "tests/fixtures" not in src.split('"""', 2)[2]        # no tests tree at run time
    assert "ctx.measure(" not in src                          # no measurement (contract: none declared for S170)
    for tol in ("ALG, EST, FIT_REL, WLS = 1e-10, 1e-6, 1e-6, 1e-5",):                     # PLAN.md, never widened
        assert tol in src


# ---- embedded references and regenerated inputs ---------------------------------------------------------------------

def test_KIT170_embedded_references_equal_the_frozen_oracle_files():
    from statexplore.acceptance import s170_data

    assert s170_data.REF == extract_reference()


def test_KIT170_input_pins_are_the_delivered_and_oracle_inputs():
    from statexplore.acceptance import s170_data

    files = {p.name: p for sub in ("inputs", "inputs_oracle") for p in (V170_FIX / sub).glob("*.csv")}
    assert set(s170_data.INPUT_SHA256) == set(files) and len(files) == 15
    for n, p in files.items():
        assert hashlib.sha256(p.read_bytes()).hexdigest() == s170_data.INPUT_SHA256[n], n
    sums = dict(reversed(line.split()) for line in (V170_FIX / "inputs" / "SHA256SUMS").read_text().splitlines()
                if line.strip())
    assert {n: h for n, h in s170_data.INPUT_SHA256.items() if n in sums} == sums       # = the handoff SHA256SUMS
    reg = json.loads((V170_FIX / "oracle" / "fixture_regeneration.json").read_text(encoding="utf-8"))
    assert all(f["bytes_identical"] and f["delivered_sha256"] == s170_data.INPUT_SHA256[f["file"]]
               for f in reg["files"] if f["file"].endswith(".csv"))


def test_KIT170_regenerated_inputs_are_byte_identical():
    from statexplore.acceptance import s170_data, s170_inputs

    got = {n: hashlib.sha256(b).hexdigest() for n, b in s170_inputs.all_inputs().items()}
    assert got == s170_data.INPUT_SHA256
    for n, b in s170_inputs.delivered().items():
        assert b == (V170_FIX / "inputs" / n).read_bytes(), n


def test_KIT170_regeneration_red_control_detects_a_changed_generator(monkeypatch):
    """A different seed (or any generator drift) changes the bytes: the case's pin check cannot pass."""
    import random

    from statexplore.acceptance import s170_data, s170_inputs

    real = random.Random
    monkeypatch.setattr(s170_inputs.random, "Random", lambda seed=None: real(170019 if seed == 170018 else seed))
    got = {n: hashlib.sha256(b).hexdigest() for n, b in s170_inputs.delivered().items()}
    assert {n for n in got if got[n] != s170_data.INPUT_SHA256[n]} == {"continuous.csv", "ordinal.csv",
                                                                      "ordinal_shift.csv", "missing.csv"}


# ---- kit texts and version --------------------------------------------------------------------------------------------

def test_KIT170_kit_texts_name_the_v170_contract():
    kit = ROOT / "packaging/acceptance_kit"
    readme = (kit / "README.md").read_text(encoding="utf-8")
    assert "SX-ACC-1.7.0-1" in readme and "532 mandatory checks" in readme and "| S170 |" in readme
    assert "SX-ACC-1.6.3-1" in readme and "509 mandatory checks" in readme and "| X163 |" in readme   # lineage kept
    assert "StatExplore-1.7.0-portable.zip" in readme and any(f"StatExplore_v{v}_Acceptance_Results" in readme
                                                              for v in ("1.7.0", "1.7.1", "1.8.0", "1.8.1", "1.9.0"))   # v1.7.1 successor kit
    assert "StatExplore-1.6.3-portable.zip" in readme                                                  # v1.6.3 kits named
    assert readme.splitlines()[0].startswith(("# StatExplore 1.7.0 ", "# StatExplore 1.7.1 ", "# StatExplore 1.8.0 ", "# StatExplore 1.8.1 ", "# StatExplore 1.9.0 "))
    for f in ("Run_Acceptance.cmd", "Run_Acceptance.ps1"):
        t = (kit / f).read_text(encoding="utf-8")
        assert "SX-ACC-1.7.0-1 = SX-ACC-1.6.3-1 + " in t and "S170" in t and "SX-ACC-1.6.3-1 = SX-ACC-1.6.2-1 + " in t, f
    assert not re.search(r"C:\\\\Users\\\\[A-Za-z]", readme)


def test_KIT170_version_metadata_1_7_0_without_candidate_label():
    import statexplore

    v = statexplore.__version__        # v1.7.1 successor rule: 1.7.1 (pinned exactly by tests/test_v171_kit.py)
    assert v in ("1.7.0", "1.7.1", "1.8.0", "1.8.1", "1.9.0") and statexplore.__candidate__ is None
    assert f'version = "{v}"' in (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    iss = (ROOT / "packaging" / "statexplore.iss").read_text(encoding="utf-8")
    assert f"AppVersion={v}\n" in iss and f"OutputBaseFilename=StatExplore-{v}-Setup" in iss
    mk = (ROOT / "docs/v1.4.0-beta.3/make_registers.py").read_text(encoding="utf-8")
    assert '"**Current version: 1.7.0**"' in mk


def test_KIT170_manual_acceptance_guide_exists():
    """The kit builder (tools/make_acceptance_kit.py) needs docs/*/manual_acceptance_v<version>.md (records workstream)."""
    assert (ROOT / "docs/v1.7.0/manual_acceptance_v1.7.0.md").exists()
