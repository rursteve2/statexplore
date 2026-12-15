"""v1.6.0 D02: questionnaire scale definitions and scoring (core.scoring; scores as D01 derived variables).

Oracle: PF105 `oracle_pf105.py` (pure-Python hand scoring, committed with its expected files before this code ran):
expected_scores.csv (scores CF, counts / reasons / item lists EXACT), expected_flags.json, expected_digests.json."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from statexplore.core import scoring
from statexplore.core.dataset import Dataset, DerivedRefused, SourceInfo
from statexplore.core.derive import DeriveRefused
from statexplore.core.importers import _infer_meta
from statexplore.core.lineage import columns_digest, row_ids

PF = Path(__file__).resolve().parent / "fixtures" / "v160" / "PF105_scale_scoring"
DEFS = json.loads((PF / "definitions.json").read_text(encoding="utf-8"))
EXP = pd.read_csv(PF / "expected_scores.csv", dtype=str, keep_default_na=False)


def _ds(name: str) -> Dataset:
    if name == "ordinal.csv":     # text category ids kept exactly ("1", "10", NFC / NFD); empty = missing
        df = pd.read_csv(PF / name, dtype=str, keep_default_na=False)
        df = df.astype(object).where(df != "", None)
    else:
        df = pd.read_csv(PF / name, dtype={"pid": str})
    return Dataset(df, [_infer_meta(i, c, df[c]) for i, c in enumerate(df.columns)], SourceInfo(name, "csv"))


@pytest.fixture(scope="module")
def numeric_ds():
    return _ds("data.csv")


@pytest.fixture(scope="module")
def ordinal_ds():
    return _ds("ordinal.csv")


@pytest.mark.parametrize("name", list(DEFS))
def test_D02_scores_and_audit_match_hand_scoring(name, numeric_ds, ordinal_ds):
    ds = ordinal_ds if name.startswith("O") else numeric_ds
    d = scoring.ScaleDefinition.from_simple(name, DEFS[name])
    res = scoring.score(d, ds.analysis_column)
    exp = EXP[EXP.definition == name].reset_index(drop=True)
    a = res.audit
    assert len(a) == len(exp)
    for col in ("k", "k_i", "a_i", "n_missing", "n_structural", "n_out_of_range"):
        assert a[col].tolist() == exp[col].astype(int).tolist(), col
    for col in ("out_of_range_items", "structural_items", "missing_items", "reason"):
        assert a[col].tolist() == exp[col].tolist(), col
    want = np.array([np.nan if v == "" else float(v) for v in exp["score"]])
    got = res.scores.to_numpy(float)
    assert np.array_equal(np.isnan(got), np.isnan(want))
    m = ~np.isnan(want)
    assert np.all(np.abs(got[m] - want[m]) <= 1e-10 * np.maximum(1, np.abs(want[m])))


def test_D02_flags_match_oracle(numeric_ds):
    flags = json.loads((PF / "expected_flags.json").read_text(encoding="utf-8"))
    d = scoring.ScaleDefinition.from_simple("withq13", {**DEFS["D2_total_mean_min9"],
                                                       "items": DEFS["D2_total_mean_min9"]["items"] + ["q13"]})
    res = scoring.score(d, numeric_ds.analysis_column)
    zv = sorted(f["item"] for f in res.flags if f["id"] == "d02.score.zero_variance_item")
    assert zv == flags["zero_variance_items"]
    assert sorted(f["item"] for f in res.flags if f["id"] == "d02.score.all_missing_item") == flags["all_missing_items"]
    r1 = scoring.score(scoring.ScaleDefinition.from_simple("D1", DEFS["D1_total_sum_complete"]), numeric_ds.analysis_column)
    zero = r1.audit.index[r1.audit.reason == "zero_answered"].tolist()
    assert zero == flags["zero_answered_rows_D1"]
    ids = {f["id"] for f in r1.flags}
    assert {"d02.score.out_of_range", "d02.score.zero_answered"} <= ids
    for name, n in flags["scored_counts"].items():
        if not name.startswith("O"):
            res = scoring.score(scoring.ScaleDefinition.from_simple(name, DEFS[name]), numeric_ds.analysis_column)
            assert int(res.scores.notna().sum()) == n, name
    d4 = scoring.score(scoring.ScaleDefinition.from_simple("D4", DEFS["D4_B_prorated_min4"]), numeric_ds.analysis_column)
    assert "d02.score.structural_item" in {f["id"] for f in d4.flags}


def test_D02_refusals():
    base = DEFS["D5_A_weighted_sum"]
    cases = [
        ({**base, "items": base["items"] + ["q01"]}, "d02.score.duplicate_item"),
        ({**base, "reverse": "auto"}, "d02.score.inferred_direction"),
        ({**base, "infer_direction": True}, "d02.score.inferred_direction"),
        ({**base, "weights": {"q01": 1, "q02": 2}}, "d02.score.weights_implicit"),
        ({**base, "impute": "pmm"}, "d02.score.auto_impute"),
        ({**base, "drop_items": True}, "d02.score.auto_impute"),
        ({**base, "rule": "min_answered", "min_answered": {"count": 3}, "aggregate": "sum"}, "d02.score.invalid_definition"),
        ({**base, "weights": {**base["weights"], "q01": 0}}, "d02.score.invalid_definition"),
        ({**base, "range": [5, 1]}, "d02.score.invalid_definition"),
    ]
    for d, rid in cases:
        with pytest.raises(DeriveRefused) as e:
            scoring.ScaleDefinition.from_simple("x", d)
        assert e.value.rid == rid, d
    with pytest.raises(DeriveRefused) as e:
        scoring.ScaleDefinition.from_simple("x", DEFS["D3_A_mean_prop50"], subscales={"s": ["q01", "q01"]})
    assert e.value.rid == "d02.score.duplicate_item"


def test_D02_versions_and_lineage_binding(numeric_ds):
    ds = _ds("data.csv")
    d1 = scoring.register_definition(ds, scoring.ScaleDefinition.from_simple("A", DEFS["D5_A_weighted_sum"],
                                                                             confirmed=True))
    same = scoring.register_definition(ds, scoring.ScaleDefinition.from_simple("A", DEFS["D5_A_weighted_sum"]))
    d2 = scoring.register_definition(ds, scoring.ScaleDefinition.from_simple("A", DEFS["D3_A_mean_prop50"]))
    assert (d1.version, same.version, d2.version) == (1, 1, 2) and len(ds.scales["A"]) == 2
    scoring.score_to_variable(ds, d1, "D5", confirmed=True)   # oracle digest column name
    scoring.score_to_variable(ds, d2, "A_v2", confirmed=True)
    exp = json.loads((PF / "expected_digests.json").read_text(encoding="utf-8"))
    n1 = ds.lineage.node("D5")
    assert n1.output_digest == exp["output_D5"] and n1.source_digest == exp["sources_q01_q06"]
    assert n1.extra["scale_version"] == 1 and n1.extra["definition_digest"] == d1.digest()
    assert ds.lineage.node("A_v2").extra["scale_version"] == 2
    unstored = scoring.ScaleDefinition.from_simple("A", DEFS["D1_total_sum_complete"])
    with pytest.raises(DeriveRefused):
        scoring.score_to_variable(ds, unstored, "nope")


def test_D02_ordinal_category_ids_are_exact(ordinal_ds):
    ds = _ds("ordinal.csv")
    both = {"items": ["o1", "o2"], "ordinal_map": {**DEFS["O1_ordinal_map"]["ordinal_map"],
                                                  **DEFS["O2_ordinal_nfc"]["ordinal_map"]},
            "rule": "complete", "aggregate": "sum", "structural_codes": {}, "structural_rule": "count_as_missing"}
    d = scoring.register_definition(ds, scoring.ScaleDefinition.from_simple("ord", both))
    scoring.score_to_variable(ds, d, "ordsum")
    exp = json.loads((PF / "expected_digests.json").read_text(encoding="utf-8"))
    assert ds.lineage.node("ordsum").source_digest == exp["ordinal_o1_o2"]
    a = scoring.score(d, ds.analysis_column).audit
    assert a.loc[21, "out_of_range_items"] == "o2"        # NFD spelling is a different category id
    assert a.loc[20, "out_of_range_items"] == "o1"        # undeclared category


def test_D02_structural_code_declared_user_missing_is_refused():
    ds = _ds("data.csv")
    ds.var("q11").missing_values = [9.0]
    with pytest.raises(DeriveRefused, match="user-missing"):
        scoring.register_definition(ds, scoring.ScaleDefinition.from_simple("B", DEFS["D4_B_prorated_min4"]))


@pytest.mark.r
def test_D02_R_twin_matches_python(r_session):
    for fname, names in (("data.csv", [n for n in DEFS if not n.startswith("O")]),
                         ("ordinal.csv", ["O1_ordinal_map", "O2_ordinal_nfc"])):
        ds = _ds(fname)
        outs = []
        for i, n in enumerate(names):
            d = scoring.register_definition(ds, scoring.ScaleDefinition.from_simple(n, DEFS[n]))
            outs.append(scoring.score_to_variable(ds, d, f"s{i}").name)
        r_session.ensure_data(ds)
        aliases = [ds.var(o).alias for o in outs]
        out = r_session.worker.run("sx_result <- list(cols = lapply(dat[, c(" + ", ".join(f'"{a}"' for a in aliases)
                                   + "), drop = FALSE], I))").result
        for o, a in zip(outs, aliases):
            r = np.array([np.nan if v is None else v for v in out["cols"][a]], dtype=float)
            p = ds.column(o).to_numpy(float)
            assert np.array_equal(np.isnan(r), np.isnan(p)), o
            m = ~np.isnan(p)
            assert np.all(np.abs(r[m] - p[m]) <= 1e-10 * np.maximum(1, np.abs(p[m]))), o


def test_D02_reverse_with_undeclared_setting_is_refused():
    from statexplore.core.derive import DerivedSpec

    ds = _ds("data.csv")
    with pytest.raises(DerivedRefused) as e:
        ds.add_derived(DerivedSpec("bad", "reverse", ["q03"], {"min": 1, "max": 5, "direction": "auto"}))
    assert e.value.rid == "d02.score.inferred_direction" and "bad" not in ds.variables
