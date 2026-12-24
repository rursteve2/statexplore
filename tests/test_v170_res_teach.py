"""v1.7.0 workstream res (E01): teaching levels of SEM results and the synthetic psychiatric-nursing worked example.

Oracles: the teaching library's own validator (problems: 0, manifest digests), the lesson route map, the stored
contract (numbers of "Your result"), the byte-pinned synthetic CSV (tests/fixtures/v170/res), and the generator's
built-in truth for orientation (signs / ordering, not a tolerance check: the numerical references for lavaan are
workstream oracle's). Negative controls: unknown level refused; no text claims a validated measure.
"""
from __future__ import annotations

import hashlib
import re

import pytest

from tests import v170_res_common as C


def test_RES_teach_library_validates_with_sem_lessons_and_routes():
    from statexplore import teaching_library as TL
    from statexplore.teaching_library.routes import all_routes

    lib = TL.load()                                         # raises on any problem or digest mismatch
    assert TL.validate_all(lib) == []
    for lid in ("method.SEM01", "method.SEM02", "unsupported.sem"):
        assert lid in lib.lessons
    r = set(all_routes())
    for route in ("sem:cfa", "sem:latent", "sem:path", "sem:multigroup", "sem:ordered", "sem:defined"):
        assert route in r and lib.lessons_for_route(route), route
    assert lib.lessons["unsupported.sem"]["routes"] == []                  # deferred parts only
    assert "latent moderation" in lib.lessons["unsupported.sem"]["title"].lower()


def test_RES_teach_example_dataset_is_pinned_synthetic_and_never_a_validated_measure():
    from statexplore.teaching_library import datasets as D
    from statexplore.teaching_library.datasets_sem import ITEMS, NOT_VALIDATED, SEM_DATASETS, SPEC

    assert SPEC.csv_text().encode("utf-8") == (C.RES_FIX / f"{SPEC.id}.csv").read_bytes()
    assert hashlib.sha256(SPEC.csv_text().encode("utf-8")).hexdigest() == SPEC.sha256()
    df = SPEC.frame()
    assert len(df) == 450 and 20 <= len(df) <= 500 and SPEC.domain == "nursing" and SPEC.seed
    assert set(df[list(ITEMS)].stack().unique()) == {1, 2, 3, 4, 5}
    assert df.isna().sum().sum() == 0
    # v170/integ successor edit: integration registers the example dataset in datasets.DATASETS (the v1.6.0 set's
    # tests take the v1.7.0 registry as the allowed addition)
    assert D.DATASETS[SPEC.id] is SPEC and SEM_DATASETS[SPEC.id] is SPEC
    assert "not form a validated clinical measure" in NOT_VALIDATED and NOT_VALIDATED in SPEC.design
    texts = [SPEC.title, SPEC.design, SPEC.truth] + [v.label for v in SPEC.variables.values()]
    from statexplore.teaching_library import examples_sem as X

    texts += [X.TITLE, X.INTERPRETATION, *X.STEPS]
    bad = re.compile(r"(?<!not )(?<!no )validated (clinical )?(measure|scale|instrument)", re.I)
    for t in texts:
        for m in bad.finditer(t):
            pre = t[max(0, m.start() - 30):m.start()].lower()
            assert "not form a" in pre or "not " in pre, t


@pytest.fixture(scope="module")
def example_fits(tmp_path_factory):
    C.need_r()
    from statexplore.analysis.sem import engine as E
    from statexplore.teaching_library import examples_sem as X

    base = tmp_path_factory.mktemp("res_teach")
    d = X.to_dataset(base / "nurse")
    w = C.Worker(base / "sess")
    try:
        cfa, _ = E.fit(w.session, d, X.cfa_model())
        sem, _ = E.fit(w.session, d, X.sem_model())
        yield d, cfa, sem
    finally:
        w.close()


@pytest.mark.r
def test_RES_teach_worked_example_recovers_the_built_in_structure(example_fits):
    from statexplore.teaching_library import datasets_sem as T

    _d, cfa, sem = example_fits
    for r in (cfa, sem):
        c = r.values["sem"]
        assert r.status.value == "ok" and c["convergence"]["converged"] and c["convergence"]["post_check"]
        assert c["sample"]["analysis_n"] == 450
    ps = {(p["lhs"], p["op"], p["rhs"]): p for p in sem.values["sem"]["parameters"]}
    b_opt, b_cmf = ps[("Collaboration", "~", "Optimism")], ps[("Collaboration", "~", "Comfort")]
    # orientation only: both paths positive, Optimism's larger, as generated (0.40 vs 0.25 on the latent scale)
    assert b_opt["std_all"] > b_cmf["std_all"] > 0 and b_opt["pvalue"] < 0.05
    r = {(p["lhs"], p["rhs"]): p["std_all"] for p in cfa.values["sem"]["parameters"] if p["op"] == "~~"}
    assert 0 < r[("Optimism", "Comfort")] < 0.6 and T.PHI_OPT_CMF == 0.35
    for f, items in T.FACTORS.items():                            # every standardized loading is clearly positive
        assert all(ps[(f, "=~", i)]["std_all"] > 0.3 for i in items)


@pytest.mark.r
def test_RES_teach_three_levels_for_sem_results(example_fits):
    from statexplore.analysis.sem import report as RP
    from statexplore.teaching_library.render import lessons_for_result

    _d, cfa, sem = example_fits
    assert lessons_for_result(cfa).lessons[0] == "method.SEM01" and lessons_for_result(cfa).specific
    assert lessons_for_result(sem).lessons[0] == "method.SEM02"
    texts = {lv: RP.explanation(sem, lv) for lv in RP.LEVELS}
    assert len(set(texts.values())) == 3 and RP.DEFAULT_LEVEL == "intermediate"
    assert RP.explanation(sem) == texts["intermediate"] and "default" in texts["intermediate"].splitlines()[0]
    assert "Arrows are not causes" in texts["beginner"] and "Direct, indirect and total effects" in texts[
        "intermediate"] and "Uncertainty of defined effects" in texts["advanced"]
    c = sem.values["sem"]
    lo = [p["std_all"] for p in c["parameters"] if p["op"] == "=~"]
    assert f"{min(lo):.2f} to {max(lo):.2f}" in texts["beginner"]
    assert RP.fit_sentence(c) in texts["intermediate"] and RP.fit_sentence(c) in texts["advanced"]
    assert "lavaan options:" in texts["advanced"]
    for t in texts.values():
        assert "do not form a validated clinical measure" in t
    ct = RP.explanation(cfa, "beginner")
    assert "Confirmatory factor analysis" in ct and "Reading the diagram" in ct
    with pytest.raises(ValueError):
        RP.explanation(sem, "mathematical-only")
