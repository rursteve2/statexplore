"""v1.9.0 teaching of the count models and of diagnostic accuracy: datasets, examples and lesson numbers equal the independent
references (tests/fixtures/v190/counts and accuracy), and no lesson still says that the methods are missing."""
from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from statexplore.teaching_library import datasets as D
from statexplore.teaching_library import examples_counts as XC
from statexplore.teaching_library import load, search

FIX = Path(__file__).parent / "fixtures" / "v190"
CNT = json.loads((FIX / "counts" / "expected.json").read_text(encoding="utf-8"))["models"]
ACC = json.loads((FIX / "accuracy" / "expected.json").read_text(encoding="utf-8"))


def test_datasets_are_pinned_and_equal_the_reference_tables():
    for n in ("ds.restraint_initiations", "ds.initiation_register", "ds.agitation_screening"):
        assert D.DATASETS[n].csv_text().encode() == (FIX / "teach" / f"{n}.csv").read_bytes()
    a, b = D.DATASETS["ds.restraint_initiations"].frame(), pd.read_csv(FIX / "counts" / "counts2.csv")
    for x, y in (("initiations", "count"), ("hours", "hours"), ("strain", "x"), ("unit", "unit")):
        assert a[x].tolist() == b[y].tolist()
    assert (a["training"] == "Training").astype(int).tolist() == b["group"].tolist()
    t = pd.read_csv(FIX / "counts" / "truncated.csv")
    assert D.DATASETS["ds.initiation_register"].frame()["initiations"].tolist() == t["count"].tolist()
    a, b = D.DATASETS["ds.agitation_screening"].frame(), pd.read_csv(FIX / "accuracy" / "roc200.csv")
    np.testing.assert_array_equal(a[["short_score", "long_score"]].to_numpy(float), b[["scoreA", "scoreB"]].to_numpy(float))
    assert a["rating"].map({"Agitated": 1.0, "Not agitated": 0.0}).fillna(-1).tolist() == b["reference"].fillna(-1).tolist()


def coef(m, comp, term):
    return next(x for x in m["coefficients"] if x["component"] == comp and x["term"] == term)


def test_example_values_equal_the_reference():
    z, h, t = CNT["counts2"]["zinb"], CNT["counts2"]["hurdle_nb2"], CNT["truncated"]["zt_nb2"]
    k, p = ACC["roc200"]["cutoffs_own_rows"]["scoreA >= 12"], ACC["roc200"]["paired"]
    g = {n: coef(m, "count", "group") for n, m in (("z", z), ("h", h), ("t", t))}
    assert XC.EXPECTED == {
        "ex.N01": {"b": g["z"]["estimate"], "se": g["z"]["se"], "p": g["z"]["p"], "b_zero": coef(z, "extra_zero", "unit[B]")["estimate"],
                   "theta": z["theta"], "loglik": z["loglik"]},
        "ex.N02": {"b": g["h"]["estimate"], "se": g["h"]["se"], "b_any": coef(h, "positive", "unit[B]")["estimate"], "theta": h["theta"], "loglik": h["loglik"]},
        "ex.N03": {"b": g["t"]["estimate"], "se": g["t"]["se"], "p": g["t"]["p"], "loglik": t["loglik"]},
        "ex.D01": {"se": k["sensitivity"]["estimate"], "se_low": k["sensitivity"]["lower"], "sp": k["specificity"]["estimate"],
                   "sp_high": k["specificity"]["upper"], "lr": k["lr_positive"]["estimate"], "ppv10": k["at_prevalence"]["0.1"]["ppv"]["estimate"]},
        "ex.D02R": {"auc_short": p["auc_A"], "auc_long": p["auc_B"], "diff": p["difference"], "low": p["lower"], "high": p["upper"], "p": p["p"]}}


@pytest.mark.parametrize("query,lid", [("zero-inflated", "method.N01"), ("hurdle", "method.N02"), ("zero-truncated", "method.N03"), ("sensitivity specificity", "method.D01"),
                                       ("auc", "method.D02R"), ("delong", "method.D02R"), ("youden", "method.D02R")])
def test_search_finds_the_lesson(query, lid):
    assert ("lesson", lid) in search(query)[:4]


def test_nothing_still_says_that_the_methods_are_missing():
    lib = load()
    stale = re.compile(r"(zero-inflated|hurdle|diagnostic.accuracy|\bROC\b)[^.]{0,80}not (available )?in (this release|StatExplore 1\.5)", re.I)
    for name, x in [*lib.lessons.items(), *((g["term"], g) for g in lib.glossary)]:
        m = stale.search(json.dumps(x, ensure_ascii=False))
        assert not m, (name, m.group(0))
    for n in ("unsupported.zero_inflated", "unsupported.diagnostic_accuracy"):
        assert lib.lesson(n)["status"] == "generic" and lib.lesson(n)["version"] == 2
