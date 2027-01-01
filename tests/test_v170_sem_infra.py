"""v1.7.0 CFA/SEM foundation (workstream infra): model definition, allowlist syntax, dataset binding, preflight, lavaan
engine, result contract, stale-result invalidation, project persistence and the pinned R library r/library_v170.

Oracles: hand-written expected parses and refusal ids; counts stated by the owner's fixture README (missing.csv:
listwise 1,080 and 540 per group, 1,200 usable rows for FIML); the pinned lock / SHA-256 values; lavaan itself only
for the end-to-end route (its numbers are checked against independent references by workstream oracle / B, not here),
plus an exact fresh-session replay of the recorded script.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
from pathlib import Path

import pytest

from statexplore.analysis.sem import Param, SemModel, SemOptions, SemRefused, emit, parse
from statexplore.analysis.sem import binding as B
from statexplore.analysis.sem import engine as E
from statexplore.analysis.sem import preflight as PF
from statexplore.analysis.sem import state as S
from statexplore.core.importers import import_file
from tests.v170_rlib import have_sem_r, need_sem_r, sem_library  # noqa: E402,F401  (freeze fix: shared R guard)

ROOT = Path(__file__).resolve().parents[1]
INPUTS = ROOT / "tests" / "fixtures" / "v170" / "inputs"
CFA = "A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3\n"


def _ds(name: str = "continuous.csv"):
    return import_file(INPUTS / name)


def _copy_ds(tmp_path, name: str, edit=None):
    """Copy-only mutation of a fixture (the reference input is never changed)."""
    import pandas as pd

    df = pd.read_csv(INPUTS / name)
    if edit:
        df = edit(df)
    p = tmp_path / f"mut_{name}"
    df.to_csv(p, index=False)
    return import_file(p)


# ---- fixtures and library ---------------------------------------------------------------------------------------------

def test_INFRA_fixture_inputs_are_byte_identical_copies():
    sums = {}
    for line in (INPUTS / "SHA256SUMS").read_bytes().decode("ascii").splitlines():
        h, name = line.split("  ")
        sums[name] = h
    assert sorted(sums) == ["continuous.csv", "missing.csv", "ordinal.csv", "ordinal_shift.csv", "paths.csv",
                            "population_cov.csv"]
    for name, h in sums.items():
        assert hashlib.sha256((INPUTS / name).read_bytes()).hexdigest() == h, name
    src = Path(os.environ.get("SX170_FIXTURES") or INPUTS / "_no_handoff")   # review H-2: no host path in the source
    if src.is_dir():                                     # owner handoff present on the development machine
        for name in sums:
            assert (src / name).read_bytes() == (INPUTS / name).read_bytes(), name


LOCK = {"lavaan": ("0.7-4", "42e45e60316b8b5ade1254e461e18cb7c605f0a254d7255ba573be8d7b68ce26"),
        "pbivnorm": ("0.6.0", "380f12a4b28c0d2e86e68a6848c2c50e737189215be7276769e219485268baa8"),
        "quadprog": ("1.5-8", "1e0c2ec709e36b0e74e936185726d811956202f1f61a2bc1c6d2f1dc997540ea"),
        "semTools": ("0.5-10", "01e3b329854bd94b1253efcbecd4eb8321d959aacc386c752bda85f49c0cfdf2")}


def test_INFRA_v170_lock_pins_versions_hashes_licenses():
    lock = json.loads((ROOT / "r/packages_v170_additions.lock.json").read_text(encoding="utf-8"))
    assert lock["packages"] == {k: v for k, (v, _h) in LOCK.items()}
    assert lock["sha256"] == {k: h for k, (_v, h) in LOCK.items()}
    assert set(lock["license"]) == set(LOCK) and all(v == "GPL (>= 2)" for v in lock["license"].values())
    assert set(lock["source"]) == set(LOCK)
    base = json.loads((ROOT / "r/packages.lock.json").read_text(encoding="utf-8"))
    v160 = json.loads((ROOT / "r/packages_v160_additions.lock.json").read_text(encoding="utf-8"))
    assert lock["R"] == base["R"] == v160["R"]
    assert not set(LOCK) & (set(base["packages"]) | set(v160["packages"]))   # never replaces an earlier package
    notices = (ROOT / "THIRD-PARTY-NOTICES.md").read_text(encoding="utf-8")
    for p, (v, _h) in LOCK.items():
        assert f"{p} {v}" in notices and f"cran.r-project.org/package={p}" in notices


def test_INFRA_v170_library_on_disk_matches_lock():
    lib = sem_library()                            # freeze fix: the library the app uses (source junction or merged rlib)
    if lib is None:
        pytest.skip("the v1.7.0 SEM packages are not in the application's R libraries")
    for p, (v, _h) in LOCK.items():
        desc = (lib / p / "DESCRIPTION").read_text(encoding="utf-8")
        assert f"\nVersion: {v}\n" in f"\n{desc}", p
    # the archived package ZIPs (development machine only): folders given by SX170_RPKG_ARCHIVES (review H-2)
    archives = [Path(x) for x in os.environ.get("SX170_RPKG_ARCHIVES", "").split(os.pathsep) if x]
    for p, (v, h) in LOCK.items():
        z = next((a / f"{p}_{v}.zip" for a in archives if (a / f"{p}_{v}.zip").is_file()), None)
        if z is not None:
            assert hashlib.sha256(z.read_bytes()).hexdigest() == h, p


def test_INFRA_extras_order_and_override(monkeypatch, tmp_path):
    from statexplore.rbridge import locate

    monkeypatch.delenv("STATEXPLORE_R_LIB_EXTRA", raising=False)
    # v1.8.0 successor edit (OWN-180-05): the meta-analysis additions library follows the two earlier ones
    assert locate.r_library_extras() == [ROOT / "r" / "library_v160", ROOT / "r" / "library_v170",
                                         ROOT / "r" / "library_v180", ROOT / "r" / "library_v190"]   # v1.9.0 successor edit
    assert locate.r_library_extra() == ROOT / "r" / "library_v160"           # v1.6.0 meaning unchanged
    assert locate.r_libs_env(None) == os.pathsep.join(str(p) for p in locate.r_library_extras())
    a, b = tmp_path / "a", tmp_path / "b"
    monkeypatch.setenv("STATEXPLORE_R_LIB_EXTRA", f"{a}{os.pathsep}{b}")
    assert locate.r_library_extras() == [a, b] and locate.r_library_extra() == a
    assert locate.r_libs_env("X") == os.pathsep.join([str(a), str(b), "X"])
    src = (ROOT / "src/statexplore/rbridge/locate.py").read_text(encoding="utf-8")
    assert 'DEFAULT_R_LIB_V170 = APP_DIR / ("rlib" if FROZEN else "r/library_v170")' in src


def test_INFRA_build_merges_both_addition_libraries_and_refuses_clash(tmp_path):
    import importlib.util

    spec = importlib.util.spec_from_file_location("sx_build_v170", ROOT / "packaging" / "build.py")
    b = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(b)

    def mk(lib, name, ver):
        (lib / name).mkdir(parents=True)
        (lib / name / "DESCRIPTION").write_bytes(f"Package: {name}\nVersion: {ver}\n".encode())

    dest, l160, l170 = tmp_path / "rlib", tmp_path / "l160", tmp_path / "l170"
    mk(dest, "lme4", "1")
    mk(l160, "GLMMadaptive", "0.9-9")
    mk(l170, "lavaan", "0.7-4")
    k160, k170 = tmp_path / "k160.json", tmp_path / "k170.json"
    k160.write_bytes(b'{"packages": {"GLMMadaptive": "0.9-9"}}')
    k170.write_bytes(b'{"packages": {"lavaan": "0.7-4"}}')
    assert b.merge_extra_library(dest, l160, k160, dest) == ["GLMMadaptive"]
    assert b.merge_extra_library(dest, l170, k170, dest) == ["lavaan"]
    mk(l170, "GLMMadaptive", "9")          # adverse: a v1.7.0 addition replacing a v1.6.0 addition
    k170.write_bytes(b'{"packages": {"lavaan": "0.7-4", "GLMMadaptive": "9"}}')
    with pytest.raises(SystemExit, match="replace baseline"):
        b.merge_extra_library(dest, l170, k170, tmp_path / "d2")
    src = (ROOT / "packaging" / "build.py").read_text(encoding="utf-8")
    assert "for extra_lib, extra_lock in ADDITION_LIBRARIES:" in src


@pytest.mark.r
def test_INFRA_worker_loads_lavaan_and_semtools_from_library_v170(monkeypatch):
    from statexplore.rbridge import locate
    from statexplore.rbridge.worker import RWorker

    monkeypatch.delenv("STATEXPLORE_R_LIB_EXTRA", raising=False)
    if locate.find_rscript() is None or not (ROOT / "r/library_v170/lavaan").is_dir():
        pytest.skip("R or r/library_v170 not present")
    probe = ("sx_result <- list(lp = .libPaths(), lv = as.character(utils::packageVersion('lavaan')),"
             " st = as.character(utils::packageVersion('semTools')), lvp = find.package('lavaan'),"
             " jl = find.package('jsonlite'), mn = find.package('mnormt'))")
    w = RWorker()
    w.start()
    try:
        r = w.request("run", {"script": probe, "packages": ["lavaan", "semTools"]})
    finally:
        w.stop()
    norm = lambda p: os.path.normcase(os.path.realpath(str(p))).replace("\\", "/").rstrip("/")  # noqa: E731
    lp = [norm(p) for p in r.result["lp"]]
    assert lp[:3] == [norm(locate.r_library()), norm(ROOT / "r/library_v160"), norm(ROOT / "r/library_v170")]
    assert r.result["lv"] == "0.7.4" and r.result["st"] == "0.5.10"
    assert norm(r.result["lvp"]).startswith(norm(ROOT / "r/library_v170"))
    assert norm(r.result["mn"]).startswith(norm(locate.r_library()))       # dependency from the baseline library
    assert r.warnings == []


# ---- syntax: round trip -----------------------------------------------------------------------------------------------

RICH = """# second-order CFA with labels, fixed / free / start values and constraints
G =~ A + B
A =~ a1 + l2*a2 + start(0.7)*a3     ! lavaan comment style
B =~ NA*b1 + b2 +
     b3
B ~~ 1*B; a1 ~~ a2
y ~ c1*A + 0*x + `score (pre)`
y ~ 1
a1 ~ 0.5*1
ind := l2 * c1
tot := ind + 2*c1
l2 == c1
c1 > 0.1
"""


def test_SYN_rich_model_parses_to_expected_parameters():
    m = parse(RICH)
    got = [(p.op, p.lhs, p.rhs, p.value, p.label, p.start) for p in m.params]
    assert got == [
        ("=~", "G", "A", None, None, None), ("=~", "G", "B", None, None, None),
        ("=~", "A", "a1", None, None, None), ("=~", "A", "a2", None, ("l2",), None),
        ("=~", "A", "a3", None, None, (0.7,)),
        ("=~", "B", "b1", (None,), None, None), ("=~", "B", "b2", None, None, None),
        ("=~", "B", "b3", None, None, None),
        ("~~", "B", "B", (1.0,), None, None), ("~~", "a1", "a2", None, None, None),
        ("~", "y", "A", None, ("c1",), None), ("~", "y", "x", (0.0,), None, None),
        ("~", "y", "score (pre)", None, None, None), ("~1", "y", "", None, None, None),
        ("~1", "a1", "", (0.5,), None, None)]
    assert [(d.name, d.expr) for d in m.defined] == [("ind", "l2 * c1"), ("tot", "ind + 2 * c1")]
    assert [(c.lhs, c.op, c.rhs) for c in m.constraints] == [("l2", "==", "c1"), ("c1", ">", "0.1")]
    assert m.latents() == ["G", "A", "B"]
    assert m.observed() == ["a1", "a2", "a3", "b1", "b2", "b3", "y", "x", "score (pre)"]
    assert m.meta["source_syntax"] == RICH                                     # the source text is preserved


def test_SYN_exact_round_trip_and_canonical_identity():
    m = parse(RICH)
    text = emit(m)
    assert parse(text) == m                                                    # parse(emit(m)) == m
    assert emit(parse(text)) == text                                           # canonical text is a fixed point
    assert "`score (pre)`" in text and "B =~ NA*b1 + b2 + b3" in text and "a1 ~ 0.5*1" in text
    respaced = "\n\n".join(" ".join(line.split()) + "   # c" for line in text.splitlines())
    assert parse(respaced).model_hash() == m.model_hash()                     # spacing / comments: same model
    swapped = parse(text.replace("A =~ a1 + l2*a2", "A =~ l2*a2 + a1"))
    assert swapped.model_hash() != m.model_hash()                              # order = marker: a different model
    assert m.with_options(estimator="MLR").model_hash() != m.model_hash()
    assert m.with_meta(title="x").model_hash() == m.model_hash()              # meta is not hashed
    d = json.loads(json.dumps(m.to_dict()))
    assert SemModel.from_dict(d) == m and SemModel.from_dict(d).meta == m.meta
    assert json.loads(m.canonical_json())["schema"] == "sx-sem-model/1"


def test_SYN_multigroup_vectors_round_trip():
    m = parse("F =~ x1 + c(l1, l1)*x2 + c(1, NA)*x3 + start(c(0.5, 0.6))*x4\nx1 ~ c(i1, i2)*1",
              SemOptions(group="g"))
    assert m.params[1].label == ("l1", "l1") and m.params[2].value == (1.0, None)
    assert m.params[3].start == (0.5, 0.6) and m.params[4].op == "~1"
    assert parse(emit(m), m.options) == m


def test_SYN_stored_model_tamper_and_unknown_fields_refused():
    d = parse(CFA).to_dict()
    d2 = json.loads(json.dumps(d))
    d2["params"][1]["rhs"] = "a3x"
    with pytest.raises(SemRefused) as e:
        SemModel.from_dict(d2)
    assert e.value.rid == "sem.state.binding_mismatch"
    d3 = json.loads(json.dumps(d))
    d3["options"]["future_option"] = 1
    with pytest.raises(SemRefused, match="unknown fields"):
        SemModel.from_dict(d3)


REFUSALS = [
    ("A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3\ny ~ A:B", "sem.model.latent_interaction"),
    ("A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3\nAB =~ A:B", "sem.model.latent_interaction"),
    ("A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3\ny ~ A + B + A XWITH B", "sem.model.latent_interaction"),
    ("A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3\ny ~ A*B", "sem.model.latent_interaction"),
    ("y ~ x1 + x1:x2", "sem.model.observed_interaction"),
    ("y ~ x1 + x2 + x2*x1", "sem.model.observed_interaction"),
    ("y ~ x\nx ~ y", "sem.model.nonrecursive"),
    ("y ~ m\nm ~ x\nx ~ y", "sem.model.nonrecursive"),
    ("A =~ a1 + a2 + a3\nA ~ a1", "sem.model.nonrecursive"),
    ("y ~ y", "sem.model.nonrecursive"),
    ("a1 | t1 + t2", "sem.syntax.operator_not_allowed"),
    ("C <~ x1 + x2", "sem.syntax.operator_not_allowed"),
    ("A =~ a1 + a2\nA ~*~ A", "sem.syntax.operator_not_allowed"),
    ("A =~ a1 + label(\"l\")*a2", "sem.syntax.modifier_not_allowed"),
    ("A =~ a1 + equal(\"l\")*a2", "sem.syntax.modifier_not_allowed"),
    ("A =~ a1 + lower(0)*a2", "sem.syntax.modifier_not_allowed"),
    ("A =~ a1 + 1*2*a2", "sem.syntax.modifier_not_allowed"),
    ("A =~ a1 + a2\nx <- system('calc')", "sem.syntax.free_form"),
    ("A =~ a1 + a2$b", "sem.syntax.free_form"),
    ("A =~ a1 + a2\n{ q() }", "sem.syntax.free_form"),
    ("A =~ a1 + a2\nd := exp(1)", "sem.syntax.free_form"),
    ("A =~ a1 + a2\nfit = 1", "sem.syntax.free_form"),
    ("A =~ a1 + a2 + a1", "sem.syntax.duplicate"),
    ("x ~~ y\ny ~~ x", "sem.syntax.duplicate"),
    ("y ~ b*x\nd := b*q", "sem.model.undefined_label"),
    ("A =~ a1 + A*a2", "sem.model.latent_interaction"),
    ("y ~ b*x + b*z\nb ~ q", "sem.model.observed_interaction"),       # a model variable used as a label
    ("y ~ b*x + k*z\nb := k*2", "sem.model.ambiguous_name"),
    ("A =~ a1 + a2\nA", "sem.syntax.parse_error"),
    ("", "sem.model.empty"),
    ("y ~ c(a, b)*x", "sem.syntax.modifier_not_allowed"),           # per-group vector without groups
]


@pytest.mark.parametrize("text,rid", REFUSALS)
def test_SYN_refusals(text, rid):
    with pytest.raises(SemRefused) as e:
        parse(text)
    assert e.value.rid == rid, (e.value.rid, e.value.detail)
    assert e.value.alternative and e.value.reason


def test_SYN_latent_interaction_is_deferred_and_source_preserved():
    text = "A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3\ny ~ A + B + A:B\n"
    slot = S.SemSlot(parse(CFA))
    before = slot.model
    with pytest.raises(SemRefused) as e:
        slot.edit_syntax(text)
    assert e.value.rid == "sem.model.latent_interaction"
    assert "deferred" in e.value.reason and "no reduced model" in e.value.reason
    assert slot.model is before and slot.model.meta["source_syntax"] == CFA     # previous valid model intact


@pytest.mark.parametrize("opts,rid", [
    (dict(ordered=("a1",), missing="fiml", estimator="WLSMV"), "sem.options.ordinal_fiml"),
    (dict(ordered=("a1",), missing="fiml"), "sem.options.ordinal_fiml"),
    (dict(ordered=("a1",)), "sem.options.ordered_requires_wlsmv"),
    (dict(estimator="WLSMV", missing="fiml"), "sem.options.unsupported"),
    (dict(estimator="ULS"), "sem.options.unsupported"),
    (dict(cluster="school"), "sem.options.design_not_supported"),
    (dict(weights="w"), "sem.options.design_not_supported"),
    (dict(imputation="set1"), "sem.options.design_not_supported"),
    (dict(group_equal=("loadings",)), "sem.options.unsupported"),
    (dict(group="g", group_equal=("everything",)), "sem.options.unsupported"),
    (dict(group="g", group_partial=("A =~ zz",)), "sem.model.bad_constraint"),
    (dict(group="a1"), "sem.model.group_in_model"),
    (dict(ordered=("zz",), estimator="WLSMV"), "sem.options.unsupported"),
    (dict(conf=0.2), "sem.options.unsupported"),
])
def test_SYN_option_refusals(opts, rid):
    with pytest.raises(SemRefused) as e:
        parse(CFA, SemOptions(**opts))
    assert e.value.rid == rid, (e.value.rid, e.value.detail)


# ---- dataset binding --------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("text,opts,rid", [
    ("A =~ id + a1 + a2", {}, "sem.model.id_as_indicator"),                  # numeric ID never an indicator
    ("A =~ a1 + a2 + a3\na1 ~ id", {}, "sem.model.id_as_indicator"),
    ("A =~ a1 + a2 + group", {}, "sem.model.nominal_indicator"),
    ("A =~ a1 + a2 + zz", {}, "sem.model.unknown_name"),
    ("a1 =~ a2 + a3 + b1", {}, "sem.model.ambiguous_name"),                  # factor named like a variable
    ("A =~ a1 + b1*a2", {}, "sem.model.ambiguous_name"),                   # a dataset variable as a label
    ("A =~ a1 + a2 + a3", {"group": "a9"}, "sem.options.group_invalid"),
    ("A =~ a1 + a2 + a3", {"group": "b1"}, "sem.options.group_invalid"),
])
def test_BIND_dataset_refusals(text, opts, rid):
    ds = _ds()
    with pytest.raises(SemRefused) as e:
        B.bind(parse(text, SemOptions(**opts)), ds)
    assert e.value.rid == rid, (e.value.rid, e.value.detail)


def test_BIND_role_id_and_ordinal_undeclared(tmp_path):
    from statexplore.core.variables import Measure, Role

    ds = _ds()
    ds.set_variable_field("a3", "role", Role.ID)
    with pytest.raises(SemRefused) as e:
        B.bind(parse(CFA), ds)
    assert e.value.rid == "sem.model.id_as_indicator"
    ds = _ds("ordinal.csv")
    for n in ("a1", "a2", "a3", "b1", "b2", "b3"):
        ds.set_variable_field(n, "measure", Measure.ORDINAL)
    with pytest.raises(SemRefused) as e:                                       # never treated silently
        B.bind(parse(CFA), ds)
    assert e.value.rid == "sem.model.ordinal_undeclared"
    items = ("a1", "a2", "a3", "b1", "b2", "b3")
    b = B.bind(parse(CFA, SemOptions(estimator="WLSMV", ordered=items)), ds)
    assert b.kinds["a1"] == "ordered" and b.levels["a1"] == [1, 2, 3, 4, 5]
    b2 = B.bind(parse(CFA, SemOptions(treat_continuous=items)), ds)
    assert set(b2.kinds.values()) == {"continuous"}


def test_BIND_unusual_names_are_escaped_reversibly(tmp_path):
    import pandas as pd

    df = pd.read_csv(INPUTS / "continuous.csv").rename(columns={"a1": "score (pre)", "a2": "Größe", "a3": "x y+z"})
    p = tmp_path / "odd.csv"
    df.to_csv(p, index=False)
    ds = import_file(p)
    m = parse("Anx =~ `score (pre)` + `Größe` + `x y+z`\nDep =~ b1 + b2 + b3")
    b = B.bind(m, ds)
    t = b.names
    assert t.r("score (pre)") == ds.var("score (pre)").alias and t.r("Anx") == "sx_f1"
    assert t.from_r[t.r("x y+z")] == "x y+z" and t.kind["Anx"] == "latent"
    rtext = emit(b.model, name=t.r, label=t.r)
    assert "(" not in rtext and "`" not in rtext and "Größe" not in rtext
    assert parse(emit(m)) == m


def test_BIND_display_name_resolves_to_variable_name():
    ds = _ds()
    ds.set_variable_field("a1", "display_name", "Anxiety item 1")
    b = B.bind(parse("A =~ `Anxiety item 1` + a2 + a3"), ds)
    assert b.model.params[0].rhs == "a1"                                        # stored by the immutable name


# ---- preflight --------------------------------------------------------------------------------------------------------

def test_PRE_missing_fixture_counts_listwise_and_fiml():
    ds = _ds("missing.csv")
    m = parse(CFA, SemOptions(group="group"))
    _b, _v, pre = E.prepare(ds, m)
    assert pre.imported_n == 1200 and pre.analysis_n == 1080
    assert [(g["group"], g["rows"], g["analysis_n"]) for g in pre.per_group] == [("A", 600, 540), ("B", 600, 540)]
    assert any("120 rows with a missing value" in r for r in pre.reasons) and pre.reasons[-1].startswith("= analysis N 1,080")
    assert pre.patterns[0] == {"pattern": "000000", "missing": [], "rows": 1080}
    assert pre.patterns[1] == {"pattern": "100000", "missing": ["a1"], "rows": 120} and pre.n_patterns == 2
    assert len(pre.case_rows) == 1080 and 10 not in pre.case_rows and 1 in pre.case_rows   # row 10: a1 missing
    assert not pre.blocked
    _b, _v, fiml = E.prepare(ds, m.with_options(missing="fiml"))
    assert fiml.analysis_n == 1200 and [g["analysis_n"] for g in fiml.per_group] == [600, 600]
    assert [g["complete"] for g in fiml.per_group] == [540, 540]
    _b, _v, one = E.prepare(ds, parse(CFA))
    assert one.analysis_n == 1080 and one.per_group[0]["analysis_n"] == 1080


def test_PRE_filters_and_missing_group_are_reported():
    from statexplore.core.derive import FilterSpec

    ds = _ds("missing.csv")
    ds.add_filter(FilterSpec("id", "<=", 1000))
    _b, _v, pre = E.prepare(ds, parse(CFA))
    assert pre.after_filters_n == 1000 and pre.analysis_n == 900
    assert any("200 rows removed by row filters" in r for r in pre.reasons)


def test_PRE_blockers(tmp_path):
    def dup(df):
        df["b3"] = df["b2"]
        return df

    def const(df):
        df.loc[df["group"] == "B", "a2"] = 1.0
        return df

    pre = E.prepare(_copy_ds(tmp_path, "continuous.csv", dup), parse(CFA))[2]
    assert pre.blocked and {i.rid for i in pre.blockers()} >= {"sem.data.duplicate_columns",
                                                               "sem.data.not_positive_definite"}
    pre = E.prepare(_copy_ds(tmp_path, "continuous.csv", const), parse(CFA, SemOptions(group="group")))[2]
    assert pre.blockers()[0].rid == "sem.data.zero_variance" and "group B" in pre.blockers()[0].detail
    assert {i.rid for i in pre.blockers()} == {"sem.data.zero_variance", "sem.data.not_positive_definite"}
    pre = E.prepare(_copy_ds(tmp_path, "continuous.csv", const), parse(CFA))[2]
    assert not pre.blocked                                                     # constant only within one group


def test_PRE_empty_category_of_ordered_item_blocks(tmp_path):
    from statexplore.core.variables import Measure

    def drop_cat(df):
        df.loc[(df["group"] == "B") & (df["a2"] == 5), "a2"] = 4
        return df

    items = ("a1", "a2", "a3", "b1", "b2", "b3")
    ds = _copy_ds(tmp_path, "ordinal.csv", drop_cat)
    for n in items:
        ds.set_variable_field(n, "measure", Measure.ORDINAL)
        ds.var(n).value_labels = {float(k): str(k) for k in range(1, 6)}       # declared 5-point scale
    m = parse(CFA, SemOptions(estimator="WLSMV", ordered=items, group="group"))
    pre = E.prepare(ds, m)[2]
    assert pre.empty_categories == [{"variable": "a2", "group": "B", "category": "5"}]
    assert [i.rid for i in pre.blockers()] == ["sem.data.empty_category"]
    clean = _ds("ordinal.csv")
    for n in items:
        clean.set_variable_field(n, "measure", Measure.ORDINAL)
    assert not E.prepare(clean, m)[2].blocked                                   # every category in each group


def test_PRE_reverse_scored_mapping():
    from statexplore.core.derive import DerivedSpec

    ds = _ds()
    ds.add_derived(DerivedSpec("a3r", "reverse", ["a3"], {"min": -5, "max": 5}), confirmed=True)
    pre = E.prepare(ds, parse("A =~ a1 + a2 + a3r\nB =~ b1 + b2 + b3"))[2]
    assert pre.reverse_scored == [{"variable": "a3r", "source": "a3", "min": -5.0, "max": 5.0,
                                   "rule": "min + max - x"}]


def test_ENG_preflight_blocker_returns_invalid_without_running_r(tmp_path):
    def dup(df):
        df["b3"] = df["b2"]
        return df

    class NoR:
        def run(self, *a, **k):
            raise AssertionError("R must not run for a refused model")

    res, _ = E.fit(NoR(), _copy_ds(tmp_path, "continuous.csv", dup), parse(CFA))
    assert res.status.value == "invalid" and res.values["refusal"]["id"] == "sem.data.duplicate_columns"
    assert res.values["sem"]["state"] == "refused" and res.values["sem"]["preflight"]["blocked"] is True
    res, _ = E.fit(NoR(), _ds(), parse("A =~ id + a1 + a2"))
    assert res.values["refusal"]["id"] == "sem.model.id_as_indicator"


# ---- engine: end-to-end continuous ML CFA ------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def ml_fit(tmp_path_factory):
    from statexplore.analysis.session import RSession
    from statexplore.rbridge.locate import find_rscript
    from statexplore.rbridge.worker import RWorker

    need_sem_r()                                   # freeze fix: the app's own R libraries (tests/v170_rlib.py)
    ds = _ds()
    w = RWorker()
    w.start()
    try:
        sess = RSession(w, tmp_path_factory.mktemp("sem_ml"))
        res, art = E.fit(sess, ds, parse(CFA))
        yield ds, res, sess
    finally:
        w.stop()


@pytest.mark.r
def test_ENG_ml_cfa_end_to_end(ml_fit):
    ds, res, _sess = ml_fit
    assert res.status.value == "ok", res.messages
    c = res.values["sem"]
    assert c["schema"] == E.SEM_RESULT_SCHEMA and c["state"] == "fitted"
    assert c["model_hash"] == parse(CFA).model_hash() and c["model"]["model_hash"] == c["model_hash"]
    assert c["data_identity"] == B.data_identity(ds)
    assert c["convergence"]["converged"] is True and c["convergence"]["post_check"] is True
    assert c["engine"]["lavaan"] == "0.7.4" and c["engine"]["packages"]["lavaan"] == "0.7.4"
    assert c["engine"]["r_version"].startswith("R version 4.6.2")
    assert c["lavaan_options"]["estimator"] == "ML" and c["lavaan_options"]["missing"] == "listwise"
    assert c["sample"]["analysis_n"] == res.n_used == 1200 and c["sample"]["nobs"] == [1200]
    assert c["sample"]["case_rows"] == list(range(1, 1201))
    assert c["sample"]["engine_rows_sha256"] == c["sample"]["case_rows_sha256"]
    f = c["fit"]
    # v170/cfa successor edit: npar 13 -> 19 (meanstructure pinned TRUE, +6 intercepts); the other checks unchanged
    assert f["npar"] == 19 and f["df"] == 8 and f["chisq"] > 0 and 0 <= f["cfi"] <= 1 and f["rmsea"] >= 0
    ps = {(p["lhs"], p["op"], p["rhs"]): p for p in c["parameters"]}
    assert ps[("A", "=~", "a1")]["free"] == 0 and ps[("A", "=~", "a1")]["est"] == 1      # marker
    assert ps[("B", "=~", "b1")]["free"] == 0
    assert all(ps[k]["free"] > 0 and ps[k]["se"] > 0 for k in [("A", "=~", "a2"), ("A", "=~", "a3"),
                                                                ("B", "=~", "b2"), ("B", "=~", "b3"),
                                                                ("A", "~~", "B")])
    assert len([p for p in c["parameters"] if p["free"]]) == 19                  # v170/cfa: 13 + 6 intercepts
    assert 0 < ps[("A", "~~", "B")]["std_all"] < 1                             # factor correlation
    for p in c["parameters"]:                                                 # names mapped back, never R ids
        assert not (p["lhs"].startswith("sx_") or p["lhs"].startswith("v0"))
    names = [t.name for t in res.tables]          # v170/cfa successor edit: table list grows (cfa tables added)
    assert [t for t in names if t in ("Parameter estimates", "Model fit", "Analysis sample")] == \
        ["Parameter estimates", "Model fit", "Analysis sample"]
    assert "lavaan::sem(" in res.script and "sx_f1 =~ v003 + v004 + v005" in res.script
    assert res.values["analysis_provenance"]["input_sha256"]


@pytest.mark.r
def test_ENG_recorded_script_replays_exactly_in_fresh_r(ml_fit, tmp_path):
    from statexplore.rbridge.locate import find_rscript, r_library, r_libs_env

    _ds_, res, _sess = ml_fit
    script = tmp_path / "replay.R"
    out = tmp_path / "out.json"
    script.write_text(res.script + "\nwriteLines(jsonlite::toJSON(sx_result$blocks$parameters, digits = I(17), "
                      f"na = 'null'), {json.dumps(out.as_posix())})\n", encoding="utf-8")
    env = dict(os.environ, R_LIBS=r_libs_env(str(r_library())))
    env.pop("STATEXPLORE_R_LIB_EXTRA", None)
    done = subprocess.run([str(find_rscript()), "--vanilla", str(script)], env=env, capture_output=True, text=True,
                          timeout=600)
    assert done.returncode == 0, done.stderr[-2000:]
    fresh = json.loads(out.read_text(encoding="utf-8"))
    params = res.values["sem"]["parameters"]
    assert len(fresh["est"]) == len(params)
    for i, p in enumerate(params):                                            # bit-identical estimates and SEs
        assert fresh["est"][i] == p["est"] and fresh["se"][i] == p["se"], p


@pytest.mark.r
def test_ENG_multigroup_fiml_on_missing_fixture(r_session):
    need_sem_r()                                   # freeze fix: the app's own R libraries (tests/v170_rlib.py)
    ds = _ds("missing.csv")
    res, _ = E.fit(r_session, ds, parse(CFA, SemOptions(group="group", missing="fiml")))
    c = res.values["sem"]
    assert res.status.value in ("ok", "warning") and c["state"] == "fitted", res.messages
    assert c["sample"]["nobs"] == [600, 600] and res.n_used == 1200
    assert c["lavaan_options"]["missing"] == "ml"
    res2, _ = E.fit(r_session, ds, parse(CFA, SemOptions(group="group")))
    assert res2.values["sem"]["sample"]["nobs"] == [540, 540] and res2.n_used == 1080
    assert {p["group_label"] for p in res2.values["sem"]["parameters"] if p["group"]} == {"A", "B"}


# ---- invalidation and persistence ---------------------------------------------------------------------------------------

class _Res:
    """A minimal stand-in of a fitted AnalysisResult (only what state.py reads)."""

    def __init__(self, model, ds, state="fitted", status="ok"):
        import uuid

        from statexplore.core.schema import Status

        self.id = uuid.uuid4().hex[:12]
        self.title = "SEM"
        self.status = Status(status)
        self.values = {"sem": {"state": state, "model_hash": model.model_hash(),
                               "data_identity": B.data_identity(ds)}}


def test_STATE_edit_invalidates_until_refit_and_failed_edit_keeps_model():
    ds = _ds()
    slot = S.SemSlot(parse(CFA), "two factors")
    assert slot.status(ds).state == "unfitted"
    r1 = _Res(slot.model, ds)
    assert slot.record_fit(r1, ds) and slot.status(ds).current
    assert slot.result_status(r1, ds).current
    slot.edit_syntax(CFA + "a1 ~~ b1\n")                                        # model change -> stale
    st = slot.status(ds)
    assert st.state == "stale" and "model changed" in st.reasons[0]
    assert not slot.result_status(r1, ds).current
    good = slot.model
    with pytest.raises(SemRefused):
        slot.edit_syntax("A =~ a1 + a2\nA ~ A")                                # failed edit
    assert slot.model is good and slot.status(ds).state == "stale"
    with pytest.raises(SemRefused) as e:                                       # an old fit cannot be re-attached
        slot.record_fit(r1, ds)
    assert e.value.rid == "sem.state.binding_mismatch"
    failed = _Res(slot.model, ds, state="failed", status="failed")
    assert slot.record_fit(failed, ds) is False and slot.status(ds).state == "stale"   # stays stale
    r2 = _Res(slot.model, ds)
    assert slot.record_fit(r2, ds) and slot.status(ds).current
    assert slot.undo().model_hash() == parse(CFA).model_hash()                 # undo -> previous model
    assert slot.status(ds).state == "stale"
    cp = slot.copy("variant")
    assert cp.model == slot.model and cp.fitted is None and cp.id != slot.id


def test_STATE_data_change_invalidates():
    from statexplore.core.derive import FilterSpec

    ds = _ds()
    slot = S.SemSlot(parse(CFA))
    slot.record_fit(_Res(slot.model, ds), ds)
    ds.add_filter(FilterSpec("id", "<=", 1000))
    st = slot.status(ds)
    assert st.state == "stale" and "data view changed" in st.reasons[0]
    ds.remove_filter(0)
    assert slot.status(ds).current                                              # same view again
    ds.set_variable_field("a1", "display_name", "item one")
    assert slot.status(ds).state == "stale"


@pytest.mark.r
def test_STATE_stale_result_is_not_exported_as_current(ml_fit, tmp_path):
    from statexplore.core.project import Project
    from statexplore.export.bundle import ExportError
    from statexplore.export.exporters import export

    ds, res, _sess = ml_fit
    proj = Project(ds)
    proj.add_result(res, {})
    slot = proj.sem.add(S.SemSlot(parse(CFA)))
    assert slot.record_fit(res, ds)
    out = export(proj, [res.id], tmp_path / "ok", {"xlsx"})
    assert out
    slot.edit_syntax(CFA + "a1 ~~ b1\n")
    with pytest.raises(ExportError, match=r"sem\.state\.stale"):
        export(proj, [res.id], tmp_path / "stale", {"xlsx"})
    assert not (tmp_path / "stale").exists() or not any((tmp_path / "stale").rglob("*.xlsx"))


def test_PERSIST_format5_roundtrip_and_plain_project_unchanged(tmp_path):
    from statexplore.core import persistence
    from statexplore.core.project import PROJECT_VERSION_V170, Project

    ds = _ds()
    plain = tmp_path / "plain.sxp"
    Project(ds).save(plain)
    assert persistence.file_version(plain) == 2
    proj = Project(ds)
    slot = proj.sem.add(S.SemSlot(parse(CFA), "cfa"))
    slot.edit_syntax(CFA + "a1 ~~ a2\n")
    r = _Res(slot.model, ds)
    slot.record_fit(r, ds)
    p = tmp_path / "sem.sxp"
    proj.save(p)
    assert persistence.file_version(p) == PROJECT_VERSION_V170 == 5
    again = Project.open(p)
    s2 = again.sem.slots[0]
    assert s2.to_dict() == slot.to_dict() and s2.model == slot.model
    assert s2.status(again.dataset).current                                     # identity survives save / reopen
    assert again.loaded_version == 5 and len(s2.undo_stack) == 1


def test_PERSIST_bad_payload_refuses_project(tmp_path):
    from statexplore.core.project import Project, ProjectError

    proj = Project(_ds())
    proj.sem.add(S.SemSlot(parse(CFA)))
    p = tmp_path / "p.sxp"
    proj.save(p)
    for mutate in (lambda m: m.update(schema="sx-project-v170/9"),
                   lambda m: m["models"][0]["model"]["params"][0].update(rhs="a9")):
        q = tmp_path / "q.sxp"
        q.write_bytes(p.read_bytes())
        con = sqlite3.connect(q)
        meta = json.loads(con.execute("SELECT value FROM meta WHERE key = 'v170'").fetchone()[0])
        mutate(meta)
        con.execute("UPDATE meta SET value = ? WHERE key = 'v170'", (json.dumps(meta),))
        con.commit()
        con.close()
        with pytest.raises(ProjectError, match="SEM models"):
            Project.open(q)


OLD_PROJECTS = [ROOT / "tests/fixtures/v1_0_project.sxp",
                ROOT / "tests/fixtures/v151/store_v150_format3/project.sxp",
                ROOT / "tests/fixtures/v160/OWN160_14_sanitized/StatExplore_Test52S_Persistence.sxp"]


@pytest.mark.parametrize("src", OLD_PROJECTS, ids=lambda p: p.parent.name)
def test_PERSIST_older_projects_open_and_upgrade_with_backup(src, tmp_path):
    from statexplore.core import persistence
    from statexplore.core.project import Project

    p = tmp_path / "old.sxp"
    shutil.copy2(src, p)
    old_version = persistence.file_version(p)
    assert old_version < 5
    proj = Project.open(p)
    assert len(proj.sem) == 0
    nres = len(proj.results)
    proj.save(p)                                                               # no SEM content: format unchanged
    assert persistence.file_version(p) == max(old_version, proj.format_version()) and proj.format_version() < 5
    num = [n for n, v in proj.dataset.variables.items() if not v.is_categorical and v.storage.value == "numeric"
           and not proj.dataset.is_derived(n)][:3]
    if len(num) < 3:
        pytest.skip("fixture has fewer than three numeric variables")
    proj.sem.add(S.SemSlot(SemModel((Param("=~", "F", num[0]), Param("=~", "F", num[1]), Param("=~", "F", num[2])))))
    proj.save(p)
    assert persistence.file_version(p) == 5
    assert proj.backup_path is not None and proj.backup_path.is_file()
    again = Project.open(p)
    assert len(again.results) == nres and again.sem.slots[0].model == proj.sem.slots[0].model


@pytest.mark.r
def test_ENG_ordered_wlsmv_multigroup_route_runs(r_session):
    """Pipeline check of the ordered route (WLSMV, explicit ordered levels, groups); numbers are workstream D's."""
    from statexplore.core.variables import Measure

    need_sem_r()                                   # freeze fix: the app's own R libraries (tests/v170_rlib.py)
    ds = _ds("ordinal.csv")
    items = ("a1", "a2", "a3", "b1", "b2", "b3")
    for n in items:
        ds.set_variable_field(n, "measure", Measure.ORDINAL)
    res, _ = E.fit(r_session, ds, parse(CFA, SemOptions(estimator="WLSMV", ordered=items, group="group")))
    c = res.values["sem"]
    assert res.status.value == "ok" and c["state"] == "fitted", res.messages
    assert c["lavaan_options"]["estimator"] == "DWLS" and c["lavaan_options"]["parameterization"] == "delta"
    th = [p for p in c["parameters"] if p["op"] == "|"]
    assert len(th) == 6 * 4 * 2 and {p["lhs"] for p in th} == set(items)       # 4 thresholds per item and group
    assert 'ordered(as.character(sx_d$v003), levels = c("1", "2", "3", "4", "5"))' in res.script


@pytest.mark.r
def test_ENG_observed_paths_with_defined_effects(r_session):
    """paths.csv (README): exact slopes a = .5, b = .4, direct = .1, indirect = .2, total = .3; the fitted values
    agree within 1e-6 (the PLAN tolerance for lavaan vs independent references). x is listed in treat_continuous."""
    need_sem_r()                                   # freeze fix: the app's own R libraries (tests/v170_rlib.py)
    ds = _ds("paths.csv")
    tc = tuple(n for n in ("x", "m", "y") if ds.var(n).is_categorical)
    res, _ = E.fit(r_session, ds, parse("m ~ a*x\ny ~ b*m + cp*x\nind := a*b\ntot := cp + a*b",
                                        SemOptions(treat_continuous=tc)))
    assert res.status.value == "ok", res.messages
    est = {(p["lhs"], p["op"]): p["est"] for p in res.values["sem"]["parameters"] if p["op"] == ":="}
    ps = {(p["lhs"], p["rhs"]): p for p in res.values["sem"]["parameters"] if p["op"] == "~"}
    assert ps[("m", "x")]["label"] == "a" and abs(ps[("m", "x")]["est"] - 0.5) < 1e-6
    assert abs(ps[("y", "m")]["est"] - 0.4) < 1e-6 and abs(ps[("y", "x")]["est"] - 0.1) < 1e-6
    assert abs(est[("ind", ":=")] - 0.2) < 1e-6 and abs(est[("tot", ":=")] - 0.3) < 1e-6
    assert res.values["sem"]["fit"]["df"] == 0
