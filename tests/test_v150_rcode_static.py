"""R01 / R03 / R05: route coverage, statuses, templates, safe text, static scan, tested package versions."""
from __future__ import annotations

import csv
import json
import os
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
HANDOFF_06 = Path(os.environ.get("SX_HANDOFF_06", "06_Statistical_Method_Coverage_Matrix.csv"))  # optional cross-check


def test_R01_every_production_builder_key_has_a_route_with_a_status():
    from statexplore.analysis.builders import SPECS
    from statexplore.analysis.mixed import ENGINE_TITLES
    from statexplore.analysis.survey import KINDS
    from statexplore.design.power import DESIGNS
    from statexplore.export.edu_code import STATUSES
    from statexplore.export.edu_code_routes import routes

    R = routes()
    missing = [s.key for s in SPECS if s.key not in R]
    missing += [f"mixed.{e}" for e in ENGINE_TITLES if f"mixed.{e}" not in R]
    missing += [f"survey.{k}" for k in KINDS if f"survey.{k}" not in R]
    missing += [f"design.{d}" for d in DESIGNS if f"design.{d}" not in R]
    assert missing == []
    for r in R.values():
        assert r.status in STATUSES and r.method_ids
        assert (r.status == "NOT_AVAILABLE") == (r.build is None and r.key.split(".")[0] != "design"), r.key
        if r.status == "NOT_AVAILABLE":
            assert r.reason, r.key


def test_R01_every_matrix_method_has_a_template_or_documented_route():
    from statexplore.export.edu_code import ILLUSTRATIVE_TEMPLATE, template_for_method

    ids = [f"C{i:02d}" for i in range(1, 57)] + [f"P{i:02d}" for i in range(1, 13)] + [f"MI{i:02d}" for i in range(1, 16)]
    if HANDOFF_06.is_file():
        with HANDOFF_06.open(encoding="utf-8-sig") as f:
            assert set(ids) <= {r["method_id"] for r in csv.DictReader(f)}
    bad = [m for m in ids if template_for_method(m).status != ILLUSTRATIVE_TEMPLATE]
    assert bad == []
    assert template_for_method("lm").route_id == "template.C11"           # production keys resolve too
    assert template_for_method("nonsense").status == "NOT_AVAILABLE"


def test_R03_templates_and_routes_explain_major_lines_briefly():
    from statexplore.export.edu_code import template_for_method
    from statexplore.export.edu_code_routes.templates import T

    for mid in T:
        e = template_for_method(mid)
        assert e.explanation and all(len(t) < 400 for _f, t in e.explanation), mid
        assert "ILLUSTRATIVE TEMPLATE" in e.code and "EXAMPLE" in e.code, mid


def test_R05_tested_package_versions_match_the_pinned_library():
    from statexplore.export.edu_code_routes.writer import TESTED
    from tests import v150_rcode_harness as H

    lock = json.loads((REPO / "r" / "packages.lock.json").read_text(encoding="utf-8"))["packages"]
    # v1.6.0 (integration ifix): the approved additions library (OWN-160-05, GLMMadaptive) is pinned by its own lock;
    # every package of the v1.5 lock is still checked exactly as before
    lock = {**json.loads((REPO / "r" / "packages_v160_additions.lock.json").read_text(encoding="utf-8"))["packages"],
            **lock}
    # v1.7.0 (successor edit, workstream res): the approved v1.7.0 additions library (OWN-170-05, lavaan for the SEM
    # educational route) is pinned by its own lock; every earlier package is still checked exactly as before
    lock = {**json.loads((REPO / "r" / "packages_v170_additions.lock.json").read_text(encoding="utf-8"))["packages"],
            **lock}
    # v1.8.0 (successor edit, workstream infra): the approved v1.8.0 additions library (OWN-180-05, metafor) is pinned
    # by its own lock; every earlier package is still checked exactly as before
    lock = {**json.loads((REPO / "r" / "packages_v180_additions.lock.json").read_text(encoding="utf-8"))["packages"],
            **lock}
    # v1.9.0 (successor edit): pscl, pinned by its own lock (OWN-190-03)
    lock = {**json.loads((REPO / "r" / "packages_v190_additions.lock.json").read_text(encoding="utf-8"))["packages"], **lock}
    for p, v in TESTED.items():
        if p in ("stats", "graphics", "utils"):
            continue
        desc = Path(H.LIB) / p / "DESCRIPTION"   # the pinned library (STATEXPLORE_R_LIB, else the repo's r/library)
        ver = lock.get(p) or (re.search(r"^Version:\s*(\S+)", desc.read_text(encoding="utf-8"), re.M).group(1)
                              if desc.is_file() else None)
        assert ver == v, (p, ver, v)


@pytest.mark.parametrize("name,expect", [
    ("age", "age"), ("score (pre)", "`score (pre)`"), ("log(x)", "`log(x)`"), ("a:b", "`a:b`"), ("if", "`if`"),
    ("2nd", "`2nd`"), ("back`tick", None), ("Größe", None), ("new\nline", None), ("x\\y", None)])
def test_R05_safe_symbols(name, expect):
    from statexplore.export.edu_code_routes.rsafe import Names, symbol

    assert symbol(name) == expect
    nm = Names([name, "age"])
    assert re.fullmatch(r"[A-Za-z][A-Za-z0-9._]*|`[^`\\]+`", nm.s(name))


def test_R05_comment_text_cannot_end_a_comment():
    from statexplore.export.edu_code_routes.rsafe import comment_text

    t = comment_text('a\nsystem("x")\r\u2028b')
    assert "\n" not in t and "\r" not in t and "\u2028" not in t


@pytest.mark.parametrize("code,problem", [
    ("eval(parse(text = x))", "forbidden call eval()"), ("install.packages('x')", "forbidden call install.packages()"),
    ("source('a.R')", "forbidden call source()"), ("system('calc')", "forbidden call system()"),
    ("x <- sx_table(1)", "StatExplore internal identifier sx_table"), ("dat$v001", "worker data frame dat"),
    ("read.csv('C:/Users/me/a.csv')", "absolute or user-specific path in a string"),
    ("download.file('https://x')", "forbidden call download.file()"), ("stats:::f()", "private package internals stats:::")])
def test_R05_static_scanner_rejects(code, problem):
    from statexplore.export.edu_code_routes.static import check

    assert problem in check(code)


def test_R05_static_scanner_ignores_comments_strings_and_backticked_names():
    from statexplore.export.edu_code_routes.static import check

    code = ('# install.packages("x") is text\nmsg <- "eval(parse(text = 1))"\nfit <- lm(`system(1)` ~ `log(x)`, d)\n'
            'stop("Install it with install.packages(\\"x\\")")\n')
    assert check(code) == []


def test_R05_every_template_passes_the_static_scan_and_uses_no_absolute_path():
    from statexplore.export.edu_code import template_for_method
    from statexplore.export.edu_code_routes.static import check
    from statexplore.export.edu_code_routes.templates import T

    for mid in T:
        assert check(template_for_method(mid).code) == [], mid


def test_R01_status_invariants_of_EduCode():
    from statexplore.export.edu_code import EduCode

    with pytest.raises(ValueError):
        EduCode("x", "NOT_AVAILABLE", "code")
    with pytest.raises(ValueError):
        EduCode("x", "EQUIVALENT_ESTIMAND_DIFFERENT_METHOD", "code")      # differences must be disclosed
    with pytest.raises(ValueError):
        EduCode("x", "EXACT_EQUIVALENT", "")
    with pytest.raises(ValueError):
        EduCode("x", "MAYBE", "code")


@pytest.mark.r
@pytest.mark.parametrize("mid", sorted(__import__("statexplore.export.edu_code_routes.templates",
                                                   fromlist=["T"]).T))
def test_R05_V15_PF15_template_runs_in_fresh_R(mid, tmp_path):
    from statexplore.export.edu_code import template_for_method
    from tests import v150_rcode_harness as H

    (tmp_path / "analysis.R").write_bytes(template_for_method(mid).code.encode("utf-8"))
    run = H.run_fresh(tmp_path, {})
    assert run.returncode == 0, run.stderr[-1500:]
