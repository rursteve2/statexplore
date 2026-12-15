"""v1.6.0 workstream E - L01 structured model builder / formula editor and the pre-fit typed refusals of L02-L05
(no R). Oracles: the expected token structures are written by hand; the design matrix is checked against an
independent numpy construction (and, in test_v160_mixed_lmm.py, against R's model.matrix)."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from statexplore.analysis import mixed as MX
from statexplore.analysis import model_builder as MB
from statexplore.core.importers import import_file
from statexplore.core.refusals import Refused

FIX = Path(__file__).parent / "fixtures" / "v160" / "PF113_struct_lmm"
G = dict(method="REML", inference="satterthwaite")
GL = dict(method="ML", inference="z", approximation="laplace")


def load(tmp_path, df_or_name, name="d.csv", nominal=(), ordinal=()):
    if isinstance(df_or_name, str):
        df = pd.read_csv(FIX / f"{df_or_name}.csv")
    else:
        df = df_or_name
    p = tmp_path / name
    p.write_bytes(df.to_csv(index=False, lineterminator="\n").encode())
    ds = import_file(p)
    for c in df.columns:
        if c in nominal:
            ds.set_variable_field(c, "measure", "nominal")
        elif c in ordinal:
            ds.set_variable_field(c, "measure", "ordinal")
        elif c not in ("site", "person", "rater", "item", "group", "clinic", "g", "id"):
            ds.set_variable_field(c, "measure", "continuous")
    return ds


def refused(rid, fn, *a, **k):
    with pytest.raises(Refused) as e:
        fn(*a, **k)
    assert e.value.rid == rid, e.value.text()
    assert e.value.reason and e.value.alternative
    return e.value


NAMES = {"y", "x", "w", "site", "person", "z", "my var", "log"}


# ---------------------------------------------------------------------------------------------- formula editor

def test_L01_editor_tokens_from_registered_variables_and_explicit_nesting():
    m = MB.parse_formula("y ~ x + w + (1 | site/person)", NAMES, **G)
    assert [MB.term_id(t) for t in m.fixed] == ["fx:x", "fx:w"]
    assert [b.group for b in m.random] == [("site",), ("site", "person")]
    assert [b.bid() for b in m.random] == ["re:site:1", "re:site/person:1"]
    # nesting is written out exactly as fitted: never '/', the interaction grouping instead
    assert MB.formula_text(m) == "y ~ 1 + x + w + (1 | site) + (1 | site:person)"
    r_fixed, r_rand = MB.r_formula(m, lambda v: {"y": "v001", "x": "v002", "w": "v003"}[v],
                                   {("site",): "sx_g1", ("site", "person"): "sx_g2"})
    assert r_fixed == "v001 ~ v002 + v003" and r_rand == "(1 | sx_g1) + (1 | sx_g2)"


def test_L01_editor_star_colon_transforms_offset_and_independent_slopes():
    m = MB.parse_formula("y ~ x*w + I(x^2) + log(z) + (1 + x || site) + offset(log(z))", NAMES, **G)
    assert [MB.term_id(t) for t in m.fixed] == ["fx:x", "fx:w", "fx:w*x", "fx:sq(x)", "fx:log(z)"]
    assert m.offset == "z" and m.formula_offset
    b = m.random[0]
    assert not b.correlated and b.slopes == (MB.Tok("x"),) and b.bid() == "re:site:1+x||"
    # a backtick-quoted name and a variable called like a function
    m2 = MB.parse_formula("y ~ `my var` + log + (1 | site)", NAMES, **G)
    assert [MB.term_id(t) for t in m2.fixed] == ["fx:my var", "fx:log"]


@pytest.mark.parametrize("text, part", [
    ("y ~ x + system(\"rm\") + (1 | site)", "'\"'"),
    ("y ~ x + system(w) + (1 | site)", "system()"),
    ("y ~ x + exp(w) + (1 | site)", "exp"),
    ("y ~ x; w + (1 | site)", ";"),
    ("y ~ x + unknown + (1 | site)", "unknown"),
    ("y ~ x - w + (1 | site)", "removal"),
    ("y ~ 0 + x + (1 | site)", "intercept"),
    ("y ~ x + (x:w | site)", "interaction"),
    ("y ~ x + (1 | site/person:z)", "mixing"),
    ("y ~ x + I(x^3) + (1 | site)", "'2'"),
    ("y ~ x + (1 | site) + eval(parse(text = 'q()'))", "eval"),
])
def test_L01_refuse_free_form_injection(text, part):
    e = refused("l01.editor.free_form", MB.parse_formula, text, NAMES, **G)
    assert part in e.text()


def test_L01_guided_builder_adds_lower_order_terms_and_nested_blocks():
    m = MB.guided("y", predictors=["x", "w"], interactions=[("x", "w")], squared=["x"],
                  groups=[{"group": ["site", "person"], "nested": True, "slopes": ["x"]}], **G)
    assert sorted(MB.term_id(t) for t in m.fixed) == ["fx:sq(x)", "fx:w", "fx:w*x", "fx:x"]
    assert [b.bid() for b in m.random] == ["re:site:1+x", "re:site/person:1+x"]
    assert MB.StructuredModel.from_dict(m.to_dict()) == m


def test_L01_mixedspec_carries_structure_and_inherited_layout_unchanged():
    m = MB.parse_formula("y ~ x + (1 | site/person)", NAMES, **G)
    s = MX.MixedSpec.from_model(m)
    assert s.model == m and s.engine == "lmer" and s.structured["schema"] == "sx-structured-model/1"
    assert "structured" in MX.FIT_FIELDS
    old = MX.MixedSpec(outcome="y", id="person")
    assert "structured" not in old.to_dict()          # inherited stored specification layout unchanged
    assert MX.spec_diff(old.to_dict(), old) == []


# ------------------------------------------------------------------------------------------- structural checks

def test_L01_refuse_ml_reml_unstated(tmp_path):
    ds = load(tmp_path, "nested")
    m = MB.parse_formula("y ~ x + (1 | site)", set(ds.variables))
    refused("l01.method.unstated", MB.check, ds, m)
    refused("l01.method.unstated", MB.check, ds, MB.with_options(m, method="REML"))
    refused("l01.method.unstated", MB.check, ds, MB.with_options(m, family="poisson", method="ML", inference="z"))
    MB.check(ds, MB.with_options(m, **G))      # REML + Satterthwaite (the pre-filled defaults) fits


def test_L01_refuse_ambiguous_nesting_with_reused_local_ids(tmp_path):
    ds = load(tmp_path, "nested")     # person IDs 1..15 are reused in every site
    names = set(ds.variables)
    e = refused("l01.nesting.ambiguous", MB.check, ds, MB.parse_formula("y ~ x + (1 | site) + (1 | person)", names, **G))
    assert "person" in e.detail
    MB.check(ds, MB.parse_formula("y ~ x + (1 | site/person)", names, **G))                  # explicit nesting
    MB.check(ds, MB.parse_formula("y ~ x + (1 | site) + (1 | person)", names, crossed=[("site", "person")], **G))
    # globally unique IDs: crossed and nested specifications are the same model, no ambiguity
    d = pd.read_csv(FIX / "nested.csv")
    d["person"] = d["site"] * 100 + d["person"]
    ds2 = load(tmp_path, d, "u.csv")
    MB.check(ds2, MB.parse_formula("y ~ x + (1 | site) + (1 | person)", set(ds2.variables), **G))


def test_L01_refuse_re_levels_ge_obs_and_L02_one_level(tmp_path):
    d = pd.read_csv(FIX / "singular.csv")
    d["row"] = np.arange(len(d))
    d["one"] = 1
    ds = load(tmp_path, d)
    refused("l01.re.levels_ge_obs", MB.check, ds, MB.parse_formula("y ~ x + (1 | row)", set(ds.variables), **G))
    refused("l02.grouping.one_level", MB.check, ds, MB.parse_formula("y ~ x + (1 | one)", set(ds.variables), **G))


def test_L03_refuse_non_varying_slope_and_factor_double_bar(tmp_path):
    d = pd.read_csv(FIX / "nested.csv")
    d["grp"] = np.where(d["x"] > 0, "a", "b")
    ds = load(tmp_path, d, nominal=("grp",))
    names = set(ds.variables)
    e = refused("l03.slope.non_varying", MB.check, ds, MB.parse_formula("y ~ w + (1 + w | site)", names, **G))
    assert "w" in e.detail
    refused("l03.slope.factor_double_bar", MB.check, ds,
            MB.parse_formula("y ~ grp + (1 + grp || site)", names, **G))
    MB.check(ds, MB.parse_formula("y ~ grp + (1 + grp | site)", names, **G))


def test_L01_refuse_hierarchy_and_transform_domain(tmp_path):
    ds = load(tmp_path, "nested")
    names = set(ds.variables)
    refused("l01.terms.hierarchy", MB.check, ds, MB.parse_formula("y ~ x + x:w + (1 | site)", names, **G))
    refused("l01.terms.hierarchy", MB.check, ds, MB.parse_formula("y ~ I(x^2) + (1 | site)", names, **G))
    refused("l01.transform.domain", MB.check, ds, MB.parse_formula("y ~ log(x) + (1 | site)", names, **G))


def test_L02_disconnected_crossed_flag(tmp_path):
    ds = load(tmp_path, "disconnected")
    flags = MB.check(ds, MB.parse_formula("y ~ 1 + (1 | rater) + (1 | item)", set(ds.variables),
                                          crossed=[("rater", "item")], **G))
    assert [f.rid for f in flags] == ["l02.crossed.disconnected"] and "2 disconnected" in flags[0].detail


def test_L01_design_matrix_rank_and_stable_ids(tmp_path):
    ds = load(tmp_path, "rankdef")
    m = MB.parse_formula("y ~ x1 + x2 + x3 + (1 | g)", set(ds.variables), **G)
    des = MB.design_matrix(ds, m)
    d = pd.read_csv(FIX / "rankdef.csv")
    X = np.column_stack([np.ones(len(d)), d.x1, d.x2, d.x3])
    assert np.array_equal(des.X, X)
    assert des.rank == np.linalg.matrix_rank(X) == 3
    assert des.columns == ["col:(Intercept)", "col:x1", "col:x2", "col:x3"]
    assert des.nonestimable == ["col:x3"]                       # R's sequential rule: the later aliased column
    assert des.term_ids == ["(Intercept)", "fx:x1", "fx:x2", "fx:x3"]


def test_L01_design_matrix_factor_coding_and_interactions(tmp_path):
    d = pd.read_csv(FIX / "nested.csv")
    d["arm"] = np.where(d["person"] % 3 == 0, "c", np.where(d["person"] % 3 == 1, "a", "b"))
    ds = load(tmp_path, d, nominal=("arm",))
    m = MB.parse_formula("y ~ x * arm + (1 | site)", set(ds.variables), **G)
    des = MB.design_matrix(ds, m)
    lev = ds.levels("arm")                     # first category = reference
    oracle = [np.ones(len(d)), d.x.to_numpy()] + [(d.arm == lv).to_numpy(float) for lv in lev[1:]] \
        + [d.x.to_numpy() * (d.arm == lv).to_numpy(float) for lv in lev[1:]]
    assert np.array_equal(des.X, np.column_stack(oracle))
    assert des.columns[-2:] == [f"col:arm[{lev[1]}]*x", f"col:arm[{lev[2]}]*x"]     # canonical (sorted) ids
    assert des.r_names[-2:][0].startswith(ds.var("x").alias + ":")                  # R's own order: x:arm
    assert des.rank == des.X.shape[1] and not des.nonestimable


def test_L01_equation_from_structure():
    m = MB.parse_formula("y ~ x + (1 + x | site)", NAMES, family="poisson", link="log", offset=None, **GL)
    eq = MB.equation(m, {"fixed": {"col:(Intercept)": 0.5, "fx:x": 1.25}})
    assert eq.splitlines()[0] == "log E[y | u] = 0.5 + 1.25·x + u10[site] + u11[site]·x"
    assert "N(0, G (unstructured), 2x2)" in eq and "Poisson" in eq


# ------------------------------------------------------------------------------------------ L04 / L05 refusals

def counts(seed=4):
    rng = np.random.default_rng(seed)
    g = np.repeat(np.arange(20), 8)
    x = rng.normal(size=g.size)
    e = rng.uniform(0.5, 2, g.size)
    y = rng.poisson(e * np.exp(0.3 + 0.4 * x + rng.normal(0, 0.5, 20)[g]))
    return pd.DataFrame({"g": g + 1, "x": x, "e": e, "y": y.astype(float), "pos": rng.gamma(2, 1, g.size)})


def test_L04_refuse_invalid_counts_and_exposure(tmp_path):
    d = counts()
    ds = load(tmp_path, d)
    names = set(ds.variables)
    base = dict(family="poisson", **GL)
    MB.check(ds, MB.parse_formula("y ~ x + (1 | g) + offset(log(e))", names, **base))
    d2 = d.copy(); d2.loc[3, "y"] = 2.5
    refused("l04.count.noninteger", MB.check, load(tmp_path, d2, "a.csv"),
            MB.parse_formula("y ~ x + (1 | g)", names, **base))
    d3 = d.copy(); d3.loc[3, "y"] = -1
    refused("l04.count.negative", MB.check, load(tmp_path, d3, "b.csv"), MB.parse_formula("y ~ x + (1 | g)", names, **base))
    d4 = d.copy(); d4.loc[5, "e"] = 0
    refused("l04.exposure.nonpositive", MB.check, load(tmp_path, d4, "c.csv"),
            MB.parse_formula("y ~ x + (1 | g) + offset(log(e))", names, **base))
    refused("l04.exposure.twice", MB.parse_formula, "y ~ x + (1 | g) + offset(log(e))", names, offset="e", **base)
    refused("l04.exposure.twice", MB.check, ds, MB.parse_formula("y ~ x + e + (1 | g) + offset(log(e))", names, **base))
    refused("l04.link.unsupported", MB.check, ds, MB.parse_formula("y ~ x + (1 | g)", names, link="identity", **base))
    refused("l04.link.unsupported", MB.check, ds,
            MB.parse_formula("y ~ x + (1 | g)", names, family="nb2", link="sqrt", **GL))


def test_L04_refuse_approximation_engine_rules(tmp_path):
    d = counts()
    d["h"] = (d.index % 5) + 1
    ds = load(tmp_path, d)
    names = set(ds.variables)
    aghq = dict(family="poisson", method="ML", inference="z", approximation="aghq")
    refused("l04.aghq.crossed", MB.check, ds, MB.parse_formula("y ~ x + (1 | g) + (1 | h)", names,
                                                              crossed=[("g", "h")], **aghq))
    refused("l04.aghq.vector_re_glmer", MB.check, ds,
            MB.parse_formula("y ~ x + (1 + x | g)", names, engine="glmer", **aghq))
    m = MB.parse_formula("y ~ x + (1 + x | g)", names, **aghq)
    assert m.selected_engine() == "GLMMadaptive"
    assert MB.parse_formula("y ~ x + (1 | g)", names, **aghq).selected_engine() == "glmer"
    # never a substitute engine / family
    refused("l04.family_substitution", MB.check, ds,
            MB.parse_formula("y ~ x + (1 | g)", names, engine="glmer.nb", family="poisson", **GL))
    refused("l01.method.unstated", MB.check, ds,
            MB.parse_formula("y ~ x + (1 | g)", names, family="poisson", method="REML", inference="z",
                             approximation="laplace"))
    refused("l11.df.glmm", MB.check, ds,
            MB.parse_formula("y ~ x + (1 | g)", names, family="poisson", method="ML", inference="satterthwaite",
                             approximation="laplace"))
    refused("l11.kr.ml", MB.check, ds, MB.parse_formula("y ~ x + (1 | g)", names, method="ML",
                                                       inference="kenward_roger"))


def test_L05_refuse_gamma_nonpositive_and_link(tmp_path):
    d = counts()
    ds = load(tmp_path, d)
    names = set(ds.variables)
    AQ = dict(GL, approximation="aghq")
    MB.check(ds, MB.parse_formula("pos ~ x + (1 | g)", names, family="gamma", **AQ))
    refused("l05.gamma.laplace_unverified", MB.check, ds, MB.parse_formula("pos ~ x + (1 | g)", names,
                                                                         family="gamma", **GL))
    refused("l05.gamma.link", MB.check, ds, MB.parse_formula("pos ~ x + (1 | g)", names, family="gamma",
                                                            link="inverse", **AQ))
    d2 = d.copy(); d2.loc[0, "pos"] = 0.0
    refused("l05.gamma.nonpositive", MB.check, load(tmp_path, d2, "z.csv"),
            MB.parse_formula("pos ~ x + (1 | g)", names, family="gamma", **AQ))
    refused("l05.covariance.unsupported", MB.check, ds,
            MB.parse_formula("y ~ x + (1 + x + e | g)", names, family="nb2", **GL))


def test_L01_refusal_ids_are_declared_with_reason_and_alternative():
    from statexplore.core import refusals as R
    from statexplore.extensions import ws_mixed

    import csv
    roster = Path(__file__).parents[1] / "docs" / "v1.6.0" / "binding" / "ROUTE_ROSTER.csv"
    ids = {r["refusal_or_flag_id"] for r in csv.DictReader(roster.open(encoding="utf-8"))
           if r["workstream"].strip() == "E" and r["refusal_or_flag_id"]}
    missing = ids - set(ws_mixed.REFUSALS)
    assert not missing, missing
    for rid in ws_mixed.REFUSALS:
        d = R.lookup(rid)
        assert d.reason.strip() and d.alternative.strip()
