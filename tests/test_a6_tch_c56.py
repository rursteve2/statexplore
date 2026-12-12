"""Alpha.6 workstream D: owner decision 3 (C56 survey rank teaching, versioned library revision).

The rev1 Teaching Library stays byte-identical and hash-pinned; supplement S1 (analysis.teaching_supplement) has its own
identifier and content hash and teaches only the eligible survey::svyranktest routes, with explicit refusals.
"""
from __future__ import annotations

import hashlib
import math
import os
import re
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402

from statexplore.analysis import reporting as rep  # noqa: E402
from statexplore.analysis import teaching_cards as TC  # noqa: E402
from statexplore.analysis import teaching_supplement as TS  # noqa: E402
from statexplore.core.schema import AnalysisResult, EngineInfo, Status, Table  # noqa: E402

SEC = f"Survey rank test (teaching supplement {TS.SUPPLEMENT_ID})"
DESIGN = {"weight": "w", "psu": "psu", "strata": "stratum", "fpc": None, "nest": True, "lonely_psu": "fail",
          "replicate_weights": [], "replicate_type": "JK1", "pooled_waves_ack": False}
# claims S1 must never make (directive 4.3): median difference, ordinary weighted-row test, pairwise result, an interval
FORBIDDEN = (r"median difference (?:is|was|of)", r"\d+(?:\.\d+)?% (?:CI|confidence interval)", r"pairwise [^.]*\b(?:shows|showed)\b",
             r"ordinary (?:weighted )?rank test (?:shows|gave)")


def _all(res, ds=None):
    return {(lv, st): rep.render(res, lv, st, dataset=ds) for lv in rep.LEVELS for st in rep.STYLES}


def _survey_result(rank_row: dict, design_df=15, rows=120, scores="wilcoxon", design=None, extra_inputs=None):
    cols = list(rank_row)
    r = AnalysisResult(kind="survey", title="Survey analysis: rank", engine=EngineInfo(engine="R", version="R 4.x"),
                       script="", status=Status.OK,
                       inputs={"design": dict(design or DESIGN), "analysis": "rank", "variables": ["g"], "outcome": "y",
                               "rank_scores": scores, "filters": [], **(extra_inputs or {})})
    r.tables.append(Table("Survey design", ["rows_analysed", "PSUs", "strata", "design_df"],
                          [[rows, design_df + 4, 4, design_df]]))
    r.tables.append(Table("Design-based rank test", cols, [[rank_row[c] for c in cols]], notes="design-based"))
    r.n_used = rows
    return r


TWO = {"test": "Design-based KruskalWallis test", "scores": "wilcoxon", "reference": "ctl", "comparison": "trt",
       "estimate": 0.0812, "t": 2.41, "df": 14, "p": 0.0303, "log10_p": math.log10(0.0303)}
THREE = {"test": "Design-based KruskalWallis test", "scores": "median", "groups": 3, "chisq": 6.2, "F": 3.1, "df1": 2,
         "df2": 13, "p": 0.077, "log10_p": math.log10(0.077)}


# ============================================================== the rev1 library is preserved, S1 is versioned

def test_owner_decision_3_rev1_teaching_library_hash_preserved():
    assert TC.LIBRARY == "Statistical Teaching and Reporting Library rev1"
    assert TC.LIBRARY_SHA256 == "c649c3ab4937f10d0f68cd5a71a58853d65d24f207a5a4900f5351c458383c69"
    assert TS.canonical_sha256(TC.CARDS) == TS.REV1_CARDS_SHA256 == \
        "3af510a64150741ebb352ea16a37a56d66ec403771baeab2dde34c29777d145a"
    # the rev1 module itself is byte-identical to the alpha.5 file (LF checkout)
    src = Path(TC.__file__).read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(src).hexdigest() == "792536158e83e1e44932c5c956f48b67bcc2d297769bb04ab9d20898889f14d4"
    assert TC.CARDS["C56"]["r_pattern"] == "# Deferred pending verified method and package contract"   # rev1 as approved


def test_owner_decision_3_c56_supplement_has_its_own_version_and_pinned_hash():
    assert TS.SUPPLEMENT_ID == "TRL-rev1-S1" and TS.SUPPLEMENT_ID in TS.SUPPLEMENT and TC.LIBRARY in TS.SUPPLEMENT
    assert TS.canonical_sha256(TS.SUPPLEMENT_CARDS) == TS.SUPPLEMENT_SHA256 == \
        "8de87456c46e9964dda1d652516a44592b9876ca0ad9fd5041005611ae48e498"
    assert TS.SUPPLEMENT_SHA256 != TS.REV1_CARDS_SHA256 and set(TS.SUPPLEMENT_CARDS) == {"C56"}
    c = TS.SUPPLEMENT_CARDS["C56"]
    for want in ("comparison minus reference", "degf(design) - 1", "Chisq / (k - 1)", "degf(design) - k + 1",
                 "two-sided", "van der Waerden", "median", "subset of the full design"):
        assert want in c["math"] + c["design"], want
    assert "no confidence interval" in c["results"]
    for want in ("paired", "unordered", "JKn and Fay", "unqualified designs"):
        assert want in c["refusals"], want
    assert "svyranktest" in c["r_pattern"]


# ============================================================== eligible routes: every level and style

def test_c56_two_group_supplement_every_level_and_style():
    res = _survey_result(TWO)
    for (lv, st), r in _all(res).items():
        txt = r.sections[SEC]
        assert "comparison (trt) minus reference (ctl)" in txt and "higher outcome ranks" in txt, (lv, st)
        assert "Wilcoxon (Kruskal-Wallis) rank scores" in txt and "degf = 15" in txt and "120 rows analysed" in txt
        if lv != "beginner":
            assert "df = degf(design) - 1 = 14, two-sided" in txt and "No confidence interval" in txt
        assert list(r.sections).index(SEC) < list(r.sections).index("Methods")
        for k in rep.REPORT_SECTIONS:
            assert r.sections[k].strip()
        assert TS.SUPPLEMENT_ID in r.sections["Source"] and TS.SUPPLEMENT_SHA256 in r.sections["Source"]
        assert "(card C56)" in r.sections["Source"] and TC.LIBRARY in r.sections["Source"]
        assert "not a median difference" in r.sections["Limitations"]
        body = r.text()
        for pat in FORBIDDEN:
            assert not re.search(pat, body, re.I), (pat, lv, st)
        if lv == "advanced":
            assert r.sections["Mathematical foundation"] == TS.SUPPLEMENT_CARDS["C56"]["math"]
            assert r.sections["Interpretation safeguard"] == TS.SUPPLEMENT_CARDS["C56"]["safeguard"]
        if lv != "beginner":
            assert "svyranktest" in r.sections["Educational R pattern (illustrative only)"]


def test_c56_negative_estimate_gives_lower_direction():
    txt = rep.render(_survey_result({**TWO, "estimate": -0.05, "t": -1.2}), "beginner", "plain").sections[SEC]
    assert "tends to have lower outcome ranks" in txt and "-0.05" in txt


def test_c56_k_group_omnibus_supplement_every_level_and_style():
    res = _survey_result(THREE, scores="median")
    for (lv, st), r in _all(res).items():
        txt = r.sections[SEC]
        assert "omnibus comparison of 3 groups" in txt and "not which groups differ" in txt and "median scores" in txt
        if lv != "beginner":
            assert "F = Chisq / (k - 1) = 3.100 (Chisq = 6.200) on 2 and degf(design) - k + 1 = 13" in txt   # A11 display
        assert "comparison (" not in txt                                      # no direction claimed for an omnibus F


def test_c56_replicate_design_named():
    d = {**DESIGN, "psu": None, "strata": None, "replicate_weights": ["r1", "r2"], "replicate_type": "BRR"}
    txt = rep.render(_survey_result(TWO, design=d), "advanced", "technical").sections[SEC]
    assert "replicate weights (BRR)" in txt


# ============================================================== refusals

@pytest.mark.parametrize("why, kwargs, needle", [
    ("JKn", dict(design={**DESIGN, "replicate_weights": ["r1"], "replicate_type": "JKn"}), "JKn replicate weights"),
    ("Fay", dict(design={**DESIGN, "replicate_weights": ["r1"], "replicate_type": "Fay"}), "Fay replicate weights"),
    ("paired", dict(extra_inputs={"paired": True}), "paired or repeated"),
    ("scores", dict(scores="ansari"), "not one of the eligible scores"),
    ("df", dict(design_df=20), "not degf(design) - 1 = 19"),
])
def test_c56_unsupported_configurations_refuse_the_supplement(why, kwargs, needle):
    res = _survey_result(TWO, **kwargs)
    for (lv, st), r in _all(res).items():
        txt = r.sections[SEC]
        assert txt.startswith(f"The survey rank teaching supplement ({TS.SUPPLEMENT_ID}) does not apply") and needle in txt
        assert "comparison (trt) minus reference" not in r.text() and "refused" in r.sections["Source"]
        assert "Mathematical foundation" not in r.sections or "Chisq" not in r.sections["Mathematical foundation"]


def test_c56_k_group_inconsistent_df_or_f_refused():
    assert "not degf(design) - k + 1" in TS.survey_rank(_survey_result({**THREE, "df2": 14})).refusal
    assert "not Chisq / (k - 1)" in TS.survey_rank(_survey_result({**THREE, "F": 6.2})).refusal
    assert "columns of an eligible route" in TS.survey_rank(_survey_result({"test": "x", "estimate": 1.0})).refusal


def test_c56_unordered_outcome_refused(tmp_path):
    from statexplore.core.importers import import_file

    p = tmp_path / "u.csv"
    pd.DataFrame({"y": ["a", "b", "c", "a"], "g": ["x", "x", "y", "y"], "w": [1, 2, 1, 2]}).to_csv(p, index=False)
    ds = import_file(p)
    ds.set_variable_field("y", "measure", "nominal")
    txt = rep.render(_survey_result(TWO), "intermediate", "apa", dataset=ds).sections[SEC]
    assert "unordered outcome" in txt
    ds.set_variable_field("y", "measure", "ordinal")              # text ordinal without an explicit order
    assert "unordered outcome" in TS.survey_rank(_survey_result(TWO), ds).refusal
    ds.set_variable_field("y", "category_order", ["a", "b", "c"])
    assert TS.survey_rank(_survey_result(TWO), ds).card is not None


def test_c56_other_survey_and_non_survey_reports_unchanged():
    mean = _survey_result(TWO)
    mean.inputs["analysis"] = "mean"
    assert TS.survey_rank(mean) is None
    for lv in rep.LEVELS:
        r = rep.render(mean, lv, "apa")
        assert SEC not in r.sections and TS.SUPPLEMENT_ID not in r.text() and "(card none)" in r.sections["Source"]


# ============================================================== native survey::svyranktest results

@pytest.fixture
def svy(tmp_path):
    from statexplore.core.importers import import_file

    rng = np.random.default_rng(56)
    rows = []
    for h in range(1, 5):
        for c in range(1, 6):
            u = rng.normal(0, 0.5)
            for _ in range(rng.integers(6, 12)):
                g = rng.choice(["ctl", "trt"])
                k = rng.choice(["a", "b", "c"])
                y = 1 + 0.6 * (g == "trt") + 0.3 * (k == "c") + u + rng.normal()
                rows.append((h, h * 10 + c, rng.uniform(0.5, 3.0), y, g, k, int(rng.integers(1, 6))))
    df = pd.DataFrame(rows, columns=["stratum", "psu", "w", "y", "g", "k", "ord"])
    df.loc[[2, 17], "y"] = np.nan
    for j in range(1, 6):        # JK1-style replicate weights: drop one PSU group at a time
        drop = df["psu"] % 5 == j - 1
        df[f"r{j}"] = np.where(drop, 0.0, df["w"] * 5 / 4)
    p = tmp_path / "svy.csv"
    df.to_csv(p, index=False)
    ds = import_file(p)
    for v in ("g", "k", "stratum", "psu"):
        ds.set_variable_field(v, "measure", "nominal")
    ds.set_variable_field("ord", "measure", "ordinal")
    return ds, df


@pytest.mark.r
def test_c56_native_svyranktest_results_teach_at_every_level_and_style(svy, r_session):
    from statexplore.analysis import survey as SV

    ds, df = svy
    taylor = SV.SurveyDesign(weight="w", psu="psu", strata="stratum", nest=True)
    degf = df["psu"].nunique() - df["stratum"].nunique()
    seen = 0
    for scores in ("wilcoxon", "vanderWaerden", "median"):
        for group, outcome in (("g", "y"), ("k", "y"), ("g", "ord")):
            res, _ = SV.run(r_session, ds, taylor, "rank", [group], outcome=outcome, rank_scores=scores)
            assert res.status in (Status.OK, Status.WARNING), res.messages
            row = dict(zip(*(lambda t: (t.columns, t.rows[0]))(next(t for t in res.tables
                                                                     if t.name == "Design-based rank test"))))
            use = TS.survey_rank(res, ds)
            assert use.card is not None, use.refusal
            assert use.facts["design_df"] == degf
            for (lv, st), r in _all(res, ds).items():
                txt = r.sections[SEC]
                if group == "g":
                    assert row["df"] == degf - 1
                    assert f"comparison ({row['comparison']}) minus reference ({row['reference']})" in txt
                    if lv != "beginner":
                        assert f"df = degf(design) - 1 = {degf - 1}, two-sided" in txt
                else:
                    assert row["df1"] == 2 and row["df2"] == degf - 3 + 1
                    if lv != "beginner":
                        assert f"degf(design) - k + 1 = {degf - 2}" in txt
                for k in rep.REPORT_SECTIONS:
                    assert r.sections[k].strip()
                body = r.text()
                assert "None" not in body.replace("None (", "") and not re.search(r"\bnan\b", body)
                for pat in FORBIDDEN:
                    assert not re.search(pat, body, re.I), (pat, lv, st)
                seen += 1
    assert seen == 3 * 3 * 12
    # a replicate design (JK1) is eligible and named
    jk = SV.SurveyDesign(weight="w", replicate_weights=[f"r{j}" for j in range(1, 6)], replicate_type="JK1")
    res, _ = SV.run(r_session, ds, jk, "rank", ["g"], outcome="y")
    assert res.status in (Status.OK, Status.WARNING), res.messages
    use = TS.survey_rank(res, ds)
    assert use.card is not None, use.refusal
    assert "replicate weights (JK1)" in rep.render(res, "advanced", "technical", dataset=ds).sections[SEC]
