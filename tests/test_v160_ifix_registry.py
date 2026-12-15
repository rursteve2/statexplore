"""v1.6.0 integration (ifix) task 5: registry / teaching integration.

- every refusal / flag id declared by a registry module (extensions/ws_*.py REFUSALS) is a ROUTE_ROSTER row; the 22
  integration rows (workstream INT) are exactly the ids that were declared outside the roster; the CSV is what the
  generator (gen/roster_a.py + gen/roster_b.py) builds, binding rows first and unchanged in order;
- "Learn about this": every new typed kind / analysis key reaches an analysis-specific lesson; structured mixed models
  route by FAMILY (Gaussian -> method.L02 first, GLMM -> method.L04 first), also for workspace results and comparisons;
- stale inherited lessons are versioned (version bumped) and no longer claim that a now-implemented method is missing;
- writer.TESTED carries GLMMadaptive 0.9-9 from the approved additions lock / library;
- the SIM id allocation table in docs/v1.6.0/EXTENDING.md is unique and covers every registered SIM id.
"""
from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

ROOT = Path(__file__).resolve().parents[1]
ROSTER = ROOT / "docs" / "v1.6.0" / "binding" / "ROUTE_ROSTER.csv"
INT_IDS = {
    "a01.kappa.unstable_bootstrap", "a02.fleiss.degenerate_chance", "a02.unstable_bootstrap", "a03.kripp.ratio_negative",
    "a03.unstable_bootstrap", "a05.icc.negative", "a06.icc.vc.unstable_bootstrap", "a08.ba.negative_component",
    "a08.unstable_bootstrap", "a08.ci.bootstrap_uncalibrated", "a08.mover.unverified_method", "a08.mover.undefined",
    "f03.matrix.ordinal_unconfirmed", "f08.bootstrap.unstable", "f09.compare.different_samples",
    "d01.derive.factor_solution_mismatch", "d01.derive.factor_scores_unavailable", "l01.family.unsupported",
    "l01.transform.domain", "l01.terms.hierarchy", "l01.design.rank_deficient", "l05.gamma.laplace_unverified"}


def _rows():
    with ROSTER.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _ids(rows):
    return {i for r in rows for i in r["refusal_or_flag_id"].replace(";", " ").split()}


def test_INT_every_declared_refusal_id_is_a_roster_row():
    from statexplore import extensions as ext
    from statexplore.core import refusals

    rows = _rows()
    have = _ids(rows)
    declared = {k for _m, d in ext._values("REFUSALS") for k in d}
    assert not declared - have, sorted(declared - have)
    integ = [r for r in rows if r["workstream"] == "INT"]
    assert {r["refusal_or_flag_id"] for r in integ} == INT_IDS and len(integ) == 22
    for r in integ:
        assert refusals.lookup(r["refusal_or_flag_id"]).alternative
        flag = r["planned_disposition"] == "IMPLEMENT"
        assert flag or r["planned_disposition"].startswith("REFUSE_WITH_REASON")
    assert rows[-22:] == integ                                            # appended last


def test_INT_roster_csv_is_the_generator_output_in_order():
    gen = str(ROOT / "docs" / "v1.6.0" / "binding" / "gen")
    sys.path.insert(0, gen)
    try:
        for m in ("roster_a", "roster_b"):
            sys.modules.pop(m, None)
        import roster_a
        import roster_b  # noqa: F401  (appends its rows to roster_a.ROWS)
        built = [(r[0], r[7]) for r in roster_a.ROWS]
    finally:
        sys.path.remove(gen)
        for m in ("roster_a", "roster_b"):
            sys.modules.pop(m, None)
    assert built == [(r["route_id"], r["refusal_or_flag_id"]) for r in _rows()]
    assert len(built) == 654


KIND_LESSON = {"agree_kappa": "method.A01", "agree_multi": "method.A02", "agree_kripp": "method.A03",
               "agree_kendall": "method.A04", "agree_icc": "method.A05", "agree_icc_vc": "method.A06",
               "agree_ba": "method.A07", "agree_ba_repeated": "method.A08", "agree_ccc": "method.A09",
               "agree_sem": "method.A09", "fa_matrix": "method.F03", "fa_pca": "method.F01", "fa_retention": "method.F05",
               "fa_efa": "method.F02", "rel_alpha": "method.R01", "rel_omega": "method.R02", "rel_omega_h": "method.R03",
               "rel_split_half": "method.R05", "rel_ordinal": "method.R06", "rel_kr": "method.R07",
               "rel_compare": "method.R08", "mixed_structured": "method.L02"}


def test_INT_every_new_kind_reaches_its_lesson():
    from statexplore import extensions as ext
    from statexplore.analysis.builders import BY_KEY
    from statexplore.teaching_library import load, render

    lib = load()
    kinds = {k for _m, d in ext._values("TYPED_KINDS") for k in d}
    kinds |= {s.key for _m, specs in ext._values("ANALYSIS_SPECS") for s in specs}
    assert kinds == set(KIND_LESSON), sorted(kinds ^ set(KIND_LESSON))
    for k in sorted(kinds):
        opts = {o.key: o.default for o in BY_KEY[k].options}
        link = render.lessons_for_result(NS(kind=k, inputs={"options": opts}, id="r", title=k), lib)
        assert link.specific and KIND_LESSON[k] in link.lessons, (k, link.lessons)


@pytest.mark.parametrize("fam,first", [("gaussian", "method.L02"), ("poisson", "method.L04"), ("binomial", "method.L04"),
                                       ("nb2", "method.L04")])
def test_INT_mixed_structured_routes_by_family(fam, first):
    """RED on dev/v160 884d4d4: a Gaussian workspace result listed method.L04 first (approximation route)."""
    from statexplore.teaching_library import load, render

    lib = load()
    model = {"schema": "sx-structured-model/1", "outcome": "y", "family": fam, "method": "REML" if fam == "gaussian" else None,
             "inference": "satterthwaite" if fam == "gaussian" else "z", "approximation": None if fam == "gaussian" else "laplace",
             "engine": "lmer" if fam == "gaussian" else "glmer", "random": [{"group": ["ward"], "intercept": True, "slopes": [],
                                                                           "correlated": True}], "crossed": []}
    ws = NS(kind="mixed_structured", inputs={"analysis": "mixed_structured", "model": model, "options": {"conf": 0.95}},
            id="w", title="ws")
    link = render.lessons_for_result(ws, lib)
    assert link.specific and link.lessons[0] == first, link.lessons
    assert link.routes[0] == f"mixedstruct:family={fam}"
    if fam == "gaussian":
        assert not any("approximation" in r for r in link.routes)
    cmp_ = NS(kind="mixed_struct_compare", inputs={"small": model, "large": model, "test": "lrt"}, id="c", title="cmp")
    link = render.lessons_for_result(cmp_, lib)
    assert link.routes[0] == "mixedstruct:compare=lrt" and link.specific and "method.L02" in link.lessons


STALE = re.compile(r"(kappa|ICC|omega|factor analysis|count mixed models|ordinal alpha)[^.]{0,80}\(not in this release\)"
                   r"|count mixed models are not in this release|and is not offered\.", re.I)


@pytest.mark.parametrize("lid", ["method.C52", "method.C43", "method.C44", "method.C48", "unsupported.reliability_efa",
                                 "unsupported.advanced_multilevel"])
def test_INT_stale_lessons_are_versioned_and_current(lid):
    from statexplore.teaching_library import load, render

    les = load().lesson(lid)
    assert les["version"] == 2 and les["reviewed"] == "2026-12-15"
    txt = json.dumps(les, ensure_ascii=False)
    assert not STALE.search(txt), STALE.search(txt).group(0)
    assert "1.6" in txt
    if lid == "unsupported.reliability_efa":
        assert les["status"] == "generic" and les["routes"] == []
        assert "Update (StatExplore 1.6.0): now available" in render.render_lesson(lid, "beginner").sections[0].text
    if lid == "unsupported.advanced_multilevel":
        r = render.render_lesson(lid, "beginner")
        assert les["status"] == "unsupported" and "this StatExplore release" in " ".join(r.notices)
        assert "method.L02" in r.sections[0].text and "not available in this build" in r.sections[0].text


def test_INT_glossary_and_exercise_no_longer_claim_agreement_missing():
    d = ROOT / "src" / "statexplore" / "teaching_library" / "data"
    g = (d / "glossary.json").read_text(encoding="utf-8")
    assert "Not available in StatExplore 1.5; available from 1.6 in the Agreement workspace (method.A01" in g
    assert "(method.R02, method.R03)" in g and "(method.A05, method.A06)" in g
    assert "kappa / ICC, not in this release" not in (d / "exercises" / "groupD.json").read_text(encoding="utf-8")


def test_INT_writer_tested_has_glmmadaptive_from_the_additions_lock():
    from statexplore.export.edu_code_routes.writer import TESTED

    lock = json.loads((ROOT / "r" / "packages_v160_additions.lock.json").read_text(encoding="utf-8"))["packages"]
    assert TESTED["GLMMadaptive"] == lock["GLMMadaptive"] == "0.9-9"
    desc = ROOT / "r" / "library_v160" / "GLMMadaptive" / "DESCRIPTION"
    if desc.is_file():
        assert re.search(r"^Version:\s*0\.9-9\s*$", desc.read_text(encoding="utf-8"), re.M)
    main = json.loads((ROOT / "r" / "packages.lock.json").read_text(encoding="utf-8"))["packages"]
    assert TESTED["GPArotation"] == main["GPArotation"] and TESTED["mvtnorm"] == main["mvtnorm"]


def test_INT_sim_id_allocation_table_is_unique_and_matches_the_hooks():
    from statexplore import extensions as ext
    from statexplore.teaching_library import schema
    from statexplore.teaching_library.simulate import CATALOG

    text = (ROOT / "docs" / "v1.6.0" / "EXTENDING.md").read_text(encoding="utf-8")
    table = re.findall(r"^\| (SIM\d\d) \| ([a-z]+) \(([A-Z])\) \|", text, re.M)
    ids = [t[0] for t in table]
    assert ids == ["SIM12", "SIM13", "SIM14", "SIM15", "SIM16", "SIM17"] and len(set(ids)) == len(ids)
    owner = {t[0]: t[1] for t in table}
    assert len(schema.SIM_IDS) == len(set(schema.SIM_IDS))
    module_of = {"rel": "ws_reliability", "agree": "ws_agreement", "mixed": "ws_mixed", "efa": "ws_efa", "long": "ws_long",
                 "power": "ws_power"}
    for mod, sims in ext._values("SIM_IDS"):
        for s in sims:
            assert s in owner, (mod, s)
            assert module_of[owner[s]] == mod, (s, mod, owner[s])
            assert s in CATALOG and s in schema.SIM_IDS
