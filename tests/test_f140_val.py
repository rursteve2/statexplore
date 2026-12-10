"""v1.4.0 final workstream VAL: B3-MAN-04 (validation replay fails on display vs canonical coefficient identity) and the
directive §3 observation (internal aliases such as `v0031` shown as validation coefficient labels).

B3-MAN-04. Through beta.3 the Validation tab's completion callback (`ValidationPanel._done`) rewrote the stored record:
every bootstrap draw's and stability row's `coefficient` - by schema the canonical design name the exported
reproduction script replays (`v002`) - became a display string by alias-prefix replacement (`x1`). The exported
`bootstrap_results.csv` then failed `bootstrap draws: coefficient` under direct Rscript and source() although the
replayed estimate was identical. The kit and every test called the runner + export directly (never `_done`), so they
exported unmutated records and passed.

§3. The display label (`coef_display` / `sx_coef_display`) matched aliases with the greedy pattern `^(v\\d{3,})` and
split on ':', so a factor coefficient `v003` + level `1` = `v0031` was shown raw, a level containing ':' broke the label
and categorical time leaked `sx_timef<level>`.

v1.4.0: R returns the canonical identity and the display label as separate fields (exact design parse against the
levels R used, recorded alias map, refusal of ambiguous identities); record schema 4 / evidence schema 3 carry both in
every coefficient table; the Validation tab stores the record unchanged; the replay and an app-file identity check
verify both; historical (beta.3-layout) records are exported with their canonical identities restored exactly from
their own coefficient records (verified against the recorded alias map) - never rewritten.

Every test name starts with the finding id. Synthetic data only (the beta.3 evidence bundle is synthetic: b1_replay).
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import shutil
import subprocess
import time
import zipfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402

from statexplore.discovery import validate as V  # noqa: E402

FIX = Path(__file__).parent / "fixtures" / "f140_val"
BETA3_BUNDLE = FIX / "validation_72ef9617a657_20261210-145616.zip"
BETA3_BUNDLE_SHA = "8f19e016a18e2da32f01df1b5044f1c781302f49112a1fe2b1896387d872ec5b"
HIST_SXP = FIX / "f140_beta3_validation.sxp"
HIST_CSV = FIX / "f140_hist.csv"
ALIAS_RE = re.compile(r"\bv\d{3,}")
FAIL_COEF = "bootstrap draws: coefficient"


# ================================================================ helpers

def _rscript_env():
    lib = Path(__file__).resolve().parents[1] / "r" / "library"
    return dict(os.environ, R_LIBS=str(lib), R_LIBS_USER=str(lib), OPENBLAS_NUM_THREADS="1")


def _run(folder: Path, how: str = "direct", name: str | None = None, tamper=None, pre: str = ""):
    """Run the bundle's validation_reproduce.R in a fresh copy: directly (`Rscript validation_reproduce.R`) or through
    source() (optionally after `pre`, R code run first in the same session). Returns (process, checks, seconds)."""
    from statexplore.rbridge.locate import find_rscript

    dst = folder.parent / (name or f"run_{how}")
    shutil.rmtree(dst, ignore_errors=True)
    shutil.copytree(folder, dst)
    (dst / "validation_check_results.csv").unlink(missing_ok=True)
    if tamper is not None:
        tamper(dst)
    args = ["validation_reproduce.R"] if how == "direct" else ["-e", pre + "source('validation_reproduce.R')"]
    t0 = time.perf_counter()
    r = subprocess.run([str(find_rscript()), "--vanilla", *args], cwd=dst, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=3600, env=_rscript_env())
    sec = time.perf_counter() - t0
    f = dst / "validation_check_results.csv"
    chk = pd.read_csv(f, keep_default_na=False, dtype=str) if f.exists() else \
        pd.DataFrame(columns=["check", "status", "detail"])
    return r, chk, sec


def _fails(chk) -> list[str]:
    return chk.loc[chk["status"] == "FAIL", "check"].tolist()


def _green(r, chk):
    assert r.returncode == 0 and not _fails(chk) and len(chk) > 20, (_fails(chk), r.stdout[-1500:], r.stderr[-2500:])


def _red(r, chk, names):
    got = set(_fails(chk))
    assert r.returncode != 0 and set(names) <= got, (sorted(got), r.stdout[-800:], r.stderr[-800:])


def _edit(path: Path, fn) -> None:
    d = pd.read_csv(path, keep_default_na=False, dtype=str)
    path.write_bytes(fn(d).to_csv(index=False, lineterminator="\n").encode())


def _frame(n: int = 300, seed: int = 140):
    """y (Gaussian) with a numeric x, a factor g (numeric-looking levels 1/2/3), a factor h whose levels contain ':',
    a numeric variable literally named "v002" (an internal alias name of ANOTHER variable), a numeric variable with a
    space and non-ASCII letters, and binary / count / positive / three-class outcomes."""
    rng = np.random.default_rng(seed)
    x, g = rng.normal(size=n), rng.integers(1, 4, n)
    h = rng.choice(["09:00", "10:00", "11:00"], n)
    w, u = rng.normal(size=n), rng.normal(size=n)
    eta = 0.3 + 0.5 * x + 0.4 * (g == 2) + 0.8 * (g == 3) + 0.3 * (h == "10:00") + 0.5 * x * (g == 2)
    y = eta + 0.18 * w + rng.normal(size=n)
    ys = 0.12 * x + 0.12 * w + 0.08 * u + rng.normal(size=n)      # near-equal weak effects: selection varies
    yb = (rng.random(n) < 1 / (1 + np.exp(-(eta - 0.6)))).astype(float)
    yc = rng.poisson(np.exp(0.2 + 0.3 * x + 0.3 * (g == 3))).astype(float)
    yp = rng.gamma(4.0, np.exp(0.2 + 0.2 * x + 0.2 * (g == 2)) / 4.0)
    P = np.column_stack([np.ones(n), np.exp(0.3 + 0.9 * x), np.exp(-0.2 + 0.8 * (g == 2))])
    P /= P.sum(1, keepdims=True)
    ym = np.array([rng.choice(3, p=r) for r in P]) + 1.0
    return pd.DataFrame({"y": np.round(y, 6), "x": np.round(x, 6), "g": g.astype(float), "h": h,
                         "v002": np.round(w, 6), "größe x": np.round(u, 6), "ys": np.round(ys, 6), "yb": yb, "yc": yc,
                         "yp": np.round(yp, 6), "ym": ym})


def _dataset(tmp: Path, df: pd.DataFrame, name: str = "f140.csv"):
    from statexplore.core.importers import import_file

    p = tmp / name
    p.write_bytes(df.to_csv(index=False, lineterminator="\n").encode("utf-8"))
    ds = import_file(p)
    for k, m in (("g", "nominal"), ("yb", "nominal"), ("ym", "nominal")):
        if k in df:
            ds.set_variable_field(k, "measure", m)
    return ds


def _search(ds, tmp: Path, **kw):
    from statexplore.discovery.engine import create_run, execute
    from statexplore.discovery.space import SearchSettings

    base = dict(outcome="y", family="gaussian", workers=1, max_models=None, max_minutes=None, strategy="main")
    base.update(kw)
    run = create_run(ds, SearchSettings(**base))
    execute(run, ds, workdir=tmp / f"w_{run.id}")
    assert run.status == "complete"
    return run


def _validate(r_worker, ds, run, tmp: Path, **kw):
    from statexplore.analysis.session import RSession

    chunk, cap = kw.pop("chunk", None), kw.pop("cap", None)
    cfg = dict(target="rows", modes=["bootstrap"], B=5, seed=7, max_fits=100_000)
    cfg.update(kw)
    r = V.ValidationRunner(RSession(r_worker, tmp / f"rs_{run.id}_{cfg['seed']}_{cap}"), ds, run, V.ValidationConfig(**cfg))
    if chunk is not None:
        r.chunk = chunk
    if cap is not None:                     # a hard cap below the workload (as test_b3_val drives B2-VAL-O01)
        r.budget["cap"] = cap
    return r.execute()


def _export(v, ds, run, folder: Path, include_data: bool = True) -> Path:
    from statexplore.discovery.space import view

    folder.mkdir(parents=True, exist_ok=True)
    files = V.export(v, str(folder), ds=view(ds, run.settings), include_data=include_data)
    return Path(files[-1]).parent


def _shown(v) -> str:
    return "\n".join(" ".join(str(c) for c in cols) + "\n" + "\n".join(" ".join(str(x) for x in r) for r in rows)
                     for _, cols, rows, _ in V.tables(v))


# ================================================================ pure (no R)

def test_b3_man_04_identity_check_accepts_unfitted_draws_and_rejects_mismatches():
    """Draws that never produced a fit (budget / cancelled / failed; also producers without per-draw counts) claim no
    coefficient and are consistent; a draw naming a display string, a label that differs, a count that differs, a
    duplicated record or two labels for one canonical name are rejected."""
    C = [{"b": 1, "coefficient": "v0032", "coefficient_label": "g [2]", "estimate": 0.4, "term": "v003"},
         {"b": 1, "coefficient": "v0033", "coefficient_label": "g [3]", "estimate": 0.8, "term": "v003"}]
    ok = {"b": 1, "status": "fitted", "coefficient": "v0033", "coefficient_label": "g [3]", "estimate": 0.8,
          "n_coef": 2, "coef_status": "estimated"}
    unfit = [{"b": 2, "status": "budget", "coefficient": "", "coefficient_label": "", "n_coef": 0},
             {"b": 3, "status": "fitted", "coefficient": "", "n_coef": None},          # producer without counts
             {"b": 4, "status": "failed", "coefficient": "", "coefficient_label": "", "n_coef": 0},
             {"b": 5, "status": "fitted", "coefficient": "", "coefficient_label": "", "n_coef": 0,
              "coef_status": "none"}]
    assert V.coefficient_identity_problems([ok] + unfit, C) == []
    bad = [([dict(ok, coefficient="g [3]")], C),                              # the beta.3 display-in-identity defect
           ([dict(ok, coefficient_label="g [2]")], C),
           ([dict(ok, estimate=0.81)], C),
           ([dict(ok, n_coef=1)], C),
           ([ok], C + [dict(C[1])]),                                           # duplicated record
           ([ok], [C[0], dict(C[1], coefficient_label="x")] + [dict(C[1], b=6)]),
           ([ok, {"b": 3, "status": "fitted", "coefficient": "", "n_coef": None}], C + [dict(C[0], b=3)]),
           ([{"b": 2, "status": "budget", "coefficient": "", "n_coef": 0}], [dict(C[0], b=2)])]
    for boot, coefs in bad:
        assert V.coefficient_identity_problems(boot, coefs), (boot, coefs)


def test_b3_man_04_recorded_alias_map_and_beta3_relabel_are_exact():
    """The historical mapping is read exactly from a stored script's `sx_alias` line (codegen.r_str escapes, unicode,
    quotes, backslashes, non-BMP); anything else is None. beta3_relabel replicates the beta.3 tab's prefix rewrite."""
    from statexplore.rbridge.codegen import r_str

    names = {"v001": "a b", "v002": 'é:"q\\', "v010": "\U0001f600 x", "v003": "v002"}
    line = "sx_alias <- c(" + ", ".join(f"{a} = {r_str(n)}" for a, n in sorted(names.items())) + ")"
    assert V.recorded_alias_map("x <- 1\n" + line + "\ny <- 2") == names
    assert V.recorded_alias_map("sx_alias <- character()") == {}
    for broken in ("", line + "\n" + line, line.replace(", v002", " v002"), line[:-1], 'sx_alias <- c(v001 = "a\\q")'):
        assert V.recorded_alias_map(broken) is None, broken
    m = {"v002": "x1", "v003": "g"}
    assert V.beta3_relabel("v002", m) == "x1" and V.beta3_relabel("v0031", m) == "g1"
    assert V.beta3_relabel("v002:v0031", m) == "x1:v0031" and V.beta3_relabel("", m) == ""


def test_b3_man_04_evidence_schema_3_columns_and_versions():
    assert V.RECORD_SCHEMA == 4 and V.EVIDENCE_SCHEMA_VERSION == 3 and V.EVIDENCE_OF_RECORD == {3: 2, 4: 3}
    for key in ("coefs", "stability"):
        c2 = [c[0] for c in V.evidence_columns(key, schema=2)]
        assert [c[0] for c in V.evidence_columns(key, schema=3)] == c2 + ["coefficient_label"]
        assert "coefficient_label" not in [c[0] for c in V.evidence_columns(key, schema=1)] or key == "never"
    assert [c[0] for c in V.evidence_columns("bootstrap", schema=3)] == \
        [c[0] for c in V.evidence_columns("bootstrap", schema=2)]
    assert "coefficient_label" in V._r_schema(3) and V._r_schema(2).count("coefficient_label") == 2


# ================================================================ RED evidence: the exact beta.3 export

@pytest.mark.r
@pytest.mark.parametrize("how", ["direct", "source"])
def test_b3_man_04_exact_beta3_bundle_fails_its_own_script(tmp_path, how):
    """The owner's exact beta.3 export (16,000 rows, Gaussian, candidate main|x1, B = 1; pinned bytes) run with its own
    script: exit status 1 / error, 139 checks = 133 PASS, 5 NOT APPLICABLE, 1 FAIL `bootstrap draws: coefficient`.
    The original bytes are preserved; the evidence shows the canonical identity IS recoverable from the bundle's own
    records (the draw's last coefficient record is v002 with the identical estimate text, and the recorded alias map
    relabels v002 to exactly the stored 'x1'), which is what the version-aware export of historical records uses."""
    assert hashlib.sha256(BETA3_BUNDLE.read_bytes()).hexdigest() == BETA3_BUNDLE_SHA
    src = tmp_path / "zip"
    with zipfile.ZipFile(BETA3_BUNDLE) as z:
        z.extractall(src)
    folder = next(p for p in src.iterdir() if p.is_dir())
    r, chk, sec = _run(folder, how, name=f"b3_{how}")
    counts = chk["status"].value_counts().to_dict()
    print(how, f"{sec:.1f} s", counts, _fails(chk))
    assert r.returncode != 0 and _fails(chk) == [FAIL_COEF]
    assert counts == {"PASS": 133, "NOT APPLICABLE": 5, "FAIL": 1}
    assert {"fit budget: the replayed chunks stopped by the hard cap are exactly the recorded ones",
            "fit budget: replayed fits within each chunk's recorded allowance (all of it where the cap stopped the chunk)"} \
        <= set(chk.loc[chk["status"] == "PASS", "check"])
    B = pd.read_csv(folder / "bootstrap_results.csv", dtype=str, keep_default_na=False)
    C = pd.read_csv(folder / "bootstrap_coefficients.csv", dtype=str, keep_default_na=False)
    names = V.recorded_alias_map((folder / "validation_reproduce.R").read_text(encoding="utf-8"))
    assert B.loc[0, "coefficient"] == "x1" and C.iloc[-1]["coefficient"] == "v002"
    assert V.beta3_relabel("v002", names) == "x1" and B.loc[0, "estimate"] == C.iloc[-1]["estimate"]


# ================================================================ module data (real R)

@pytest.fixture(scope="module")
def gs(r_worker, tmp_path_factory):
    tmp = tmp_path_factory.mktemp("f140val")
    df = _frame()
    ds = _dataset(tmp, df)
    return {"tmp": tmp, "df": df, "ds": ds, "w": r_worker}


@pytest.fixture(scope="module")
def fac(gs):
    """Gaussian, one candidate y ~ x + g + h (factor levels '1'..'3' and '09:00'..), bootstrap B = 5, and a factorial
    x / g search (interactions), B = 5."""
    ds, tmp = gs["ds"], gs["tmp"]
    run = _search(ds, tmp, candidates=["x", "g", "h"], min_predictors=3, max_predictors=3)
    v = _validate(gs["w"], ds, run, tmp, B=5, seed=21)
    frun = _search(ds, tmp, candidates=["x", "g"], strategy="factorial", max_predictors=2)
    fv = _validate(gs["w"], ds, frun, tmp, B=5, seed=22)
    return {"run": run, "v": v, "frun": frun, "fv": fv}


def _labels(v) -> dict[str, str]:
    return {c["coefficient"]: c["coefficient_label"] for c in v["coefs"]}


@pytest.mark.r
def test_b3_man_04_canonical_identity_and_separate_labels_factor_levels_and_colons(fac, gs):
    """§3 + B3-MAN-04: canonical identities are the design names; labels read in variable names with the exact level
    (numeric-looking levels and levels containing ':' included), never an internal alias; the draw summary names its
    last coefficient record; stability carries canonical + label; the results tables show labels only."""
    v = fac["v"]
    assert v["status"] == "complete" and v["schema"] == 4 and v["evidence_schema"] == 3, v["problems"]
    assert V.coefficient_identity_problems(v["bootstrap"], v["coefs"]) == []
    lab = _labels(v)
    al = {x.display_name: x.alias for x in gs["ds"].variables.values()}
    g, h = al["g"], al["h"]
    want = {f"{g}2": "g [2]", f"{g}3": "g [3]", f"{h}10:00": "h [10:00]", f"{h}11:00": "h [11:00]", al["x"]: "x"}
    assert {k: lab[k] for k in lab} == {k: want[k] for k in lab} and len(lab) >= 2, lab
    assert all(not ALIAS_RE.search(t) for t in lab.values()), lab
    for b in v["bootstrap"]:
        last = [c for c in v["coefs"] if c["b"] == b["b"]][-1]
        assert (b["coefficient"], b["coefficient_label"], b["estimate"]) == \
            (last["coefficient"], last["coefficient_label"], last["estimate"])
    st = [r for r in v["stability"] if r["selected"]]
    assert st and all(r["coefficient"] in lab and r["coefficient_label"] == lab[r["coefficient"]] for r in st)
    assert v["coefficient_names"][g] == "g" and v["coefficient_names"][al["v002"]] == "v002"
    shown = _shown(v)
    assert "g [" in shown or "h [" in shown
    assert not ALIAS_RE.search(shown.replace("v002", "")), shown[:3000]       # the literal user name "v002" excepted


@pytest.mark.r
def test_b3_man_04_estimates_match_an_independent_least_squares_refit(fac, gs):
    """Independent numerical check: every coefficient of draw 1..B equals numpy least squares of y on the treatment-
    coded design (intercept, x, g2, g3, h10:00, h11:00) over the exact drawn rows (bootstrap_draws, with multiplicity)."""
    v, df = fac["v"], gs["df"]
    rows = pd.DataFrame(v["draws"])
    X = np.column_stack([np.ones(len(df)), df["x"], df["g"] == 2, df["g"] == 3, df["h"] == "10:00",
                         df["h"] == "11:00"]).astype(float)
    col = {"x": 1, "g [2]": 2, "g [3]": 3, "h [10:00]": 4, "h [11:00]": 5}
    n = 0
    for b in sorted(set(rows["b"])):
        ids = rows.loc[rows["b"] == b, "row_id"].astype(int).to_numpy() - 1     # row ids are 1-based data rows
        beta = np.linalg.lstsq(X[ids], df["y"].to_numpy()[ids], rcond=None)[0]
        for c in (c for c in v["coefs"] if c["b"] == b):
            assert abs(c["estimate"] - beta[col[c["coefficient_label"]]]) <= 1e-8 * (1 + abs(beta[col[c["coefficient_label"]]]))
            n += 1
    assert n >= 5


@pytest.mark.r
@pytest.mark.parametrize("how", ["direct", "source"])
def test_b3_man_04_factor_export_replays_green_direct_and_source(fac, gs, how):
    v, run = fac["v"], fac["run"]
    folder = _export(v, gs["ds"], run, gs["tmp"] / f"exp_fac_{how}")
    r, chk, _ = _run(folder, how)
    _green(r, chk)
    passed = set(chk.loc[chk["status"] == "PASS", "check"])
    assert {FAIL_COEF, "bootstrap draws: coefficient_label", "bootstrap coefficients: coefficient_label",
            "stability (recomputed from the reproduced draws and the declared pool): coefficient",
            "stability (recomputed from the reproduced draws and the declared pool): coefficient_label",
            "coefficient display names: the replayed setup's recorded map equals the embedded declaration"} <= passed
    assert any(c.startswith("coefficient identity (app files)") for c in passed)
    B = pd.read_csv(folder / "bootstrap_results.csv", dtype=str, keep_default_na=False)
    S = pd.read_csv(folder / "stability.csv", dtype=str, keep_default_na=False)
    assert list(S.columns)[-1] == "coefficient_label" and set(B["coefficient"]) <= set(_labels(v))


@pytest.mark.r
def test_b3_man_04_interactions_and_selection_variation_replay_green(fac, gs):
    """Factorial x / g search: interaction coefficients (x × g [k]) labelled exactly; replay green."""
    fv = fac["fv"]
    assert fv["status"] == "complete", fv["problems"]
    lab = _labels(fv)
    assert all(not ALIAS_RE.search(t) for t in lab.values()), lab
    folder = _export(fv, gs["ds"], fac["frun"], gs["tmp"] / "exp_fact")
    r, chk, _ = _run(folder, "direct")
    _green(r, chk)
    print("factorial selections:", [b["selected"] for b in fv["bootstrap"]], lab)


@pytest.mark.r
def test_b3_man_04_adverse_names_and_selected_model_variation(gs):
    """A variable literally named 'v002' (alias v005) beside x (alias v002), a name with a space and non-ASCII letters,
    one predictor per model so different draws select different models: identities stay canonical, labels are the
    recorded names, the replay is green directly and through source()."""
    ds, tmp = gs["ds"], gs["tmp"]
    run = _search(ds, tmp, outcome="ys", candidates=["x", "v002", "größe x", "h"], max_predictors=1)
    v = _validate(gs["w"], ds, run, tmp, B=10, seed=5)
    assert v["status"] == "complete", v["problems"]
    al = {x.display_name: x.alias for x in ds.variables.values()}
    lab = _labels(v)
    for name in ("x", "v002", "größe x"):
        if al[name] in lab:
            assert lab[al[name]] == name
    assert al["v002"] != "v002" and al["x"] == "v002"            # the collision this fixture is built for
    sel = {b["selected_index"] for b in v["bootstrap"] if b["status"] == "fitted"}
    print("selected:", [b["selected"] for b in v["bootstrap"]])
    assert len(sel) >= 2, "the fixture must produce selection variation"
    folder = _export(v, ds, run, tmp / "exp_adv")
    for how in ("direct", "source"):
        r, chk, _ = _run(folder, how, name=f"adv_{how}")
        _green(r, chk)


@pytest.mark.r
@pytest.mark.parametrize("family,outcome,extra", [("binomial", "yb", {"event": 1.0}), ("poisson", "yc", {}),
                                                  ("gamma", "yp", {})])
def test_b3_man_04_other_eligible_families(gs, family, outcome, extra):
    ds, tmp = gs["ds"], gs["tmp"]
    run = _search(ds, tmp, outcome=outcome, family=family, candidates=["x", "g"], min_predictors=2, max_predictors=2,
                  **extra)
    v = _validate(gs["w"], ds, run, tmp, B=3, seed=9)
    assert v["status"] == "complete" and v["coefficient_estimands"]["status"] == "supported", v["problems"]
    lab = _labels(v)
    assert lab and all(not ALIAS_RE.search(t) for t in lab.values()), lab
    folder = _export(v, ds, run, tmp / f"exp_{family}")
    r, chk, _ = _run(folder, "direct", name=f"fam_{family}")
    _green(r, chk)


@pytest.mark.r
def test_b3_man_04_budget_capped_partial_replays_green(gs):
    """A fit budget that stops the run after the first draws: PARTIAL, unfitted draws claim no coefficient, the
    identity check accepts them, both fit-budget checks and the replay are green."""
    ds, tmp = gs["ds"], gs["tmp"]
    run = _search(ds, tmp, candidates=["x", "g", "h"], max_predictors=1)
    full = _validate(gs["w"], ds, run, tmp, B=4, seed=31)
    per = full["fit_budget"]["used"] // 4
    v = _validate(gs["w"], ds, run, tmp, B=4, seed=31, cap=2 * per + 1, chunk=1)
    assert v["status"] == "partial", (v["status"], v["problems"])
    assert any(b["status"] in ("budget",) for b in v["bootstrap"]) or \
        len(v["bootstrap"]) < 4
    assert V.coefficient_identity_problems(v["bootstrap"], v["coefs"]) == []
    folder = _export(v, ds, run, tmp / "exp_budget")
    r, chk, _ = _run(folder, "direct", name="budget")
    _green(r, chk)
    passed = set(chk.loc[chk["status"] == "PASS", "check"])
    assert any(c.startswith("fit budget: the replayed chunks stopped") for c in passed)


@pytest.mark.r
def test_b3_man_04_multinomial_negative_control(gs):
    """Multinomial: coefficient estimands UNAVAILABLE (never PASS / zero), no coefficient files, empty identity and
    label fields; selection / predictive replay green."""
    ds, tmp = gs["ds"], gs["tmp"]
    run = _search(ds, tmp, outcome="ym", family="multinomial", candidates=["x", "g"], max_predictors=2)
    v = _validate(gs["w"], ds, run, tmp, B=2, seed=4, modes=["holdout", "bootstrap"])
    assert v["status"] == "complete" and v["coefficient_estimands"]["status"] == "unavailable", v["problems"]
    assert v["coefs"] == [] and all(b["coefficient"] == "" and b["coefficient_label"] == "" for b in v["bootstrap"])
    folder = _export(v, ds, run, tmp / "exp_mn")
    names = {p.name for p in folder.iterdir()}
    assert "bootstrap_coefficients.csv" not in names and "bootstrap_estimands.csv" not in names
    r, chk, _ = _run(folder, "direct", name="mn")
    _green(r, chk)
    na = chk.loc[chk["check"].str.startswith("bootstrap coefficient estimands: UNAVAILABLE"), "status"].tolist()
    assert na and set(na) == {"NOT APPLICABLE"}
    assert (chk.loc[chk["check"].str.startswith("performance"), "status"] == "PASS").all()


# ================================================================ tamper / absence

def _tampers(g2: str):
    def col(file, column, fn):
        return lambda m: _edit(m / file, lambda d: d.assign(**{column: [fn(x) for x in d[column]]}))

    def script(old, new):
        def t(m):
            p = m / "validation_reproduce.R"
            s = p.read_text(encoding="utf-8")
            assert old in s
            p.write_text(s.replace(old, new, 1), encoding="utf-8")
        return t
    return [
        ("draw identity = display (the beta.3 defect)", lambda m: _edit(
            m / "bootstrap_results.csv", lambda d: d.assign(coefficient=d["coefficient_label"])), [FAIL_COEF]),
        ("draw label altered", col("bootstrap_results.csv", "coefficient_label", lambda x: x + " " if x else x),
         ["bootstrap draws: coefficient_label"]),
        ("coefficient label altered", col("bootstrap_coefficients.csv", "coefficient_label",
                                          lambda x: "x" if x.startswith("g") else x),
         ["bootstrap coefficients: coefficient_label"]),
        ("stability identity = label", col("stability.csv", "coefficient", lambda x: "g" if x else x),
         ["stability (recomputed from the reproduced draws and the declared pool): coefficient"]),
        ("estimate changed", col("bootstrap_coefficients.csv", "estimate", lambda x: repr(float(x) + 1e-3)),
         ["bootstrap coefficients: estimate"]),
        ("duplicated coefficient row", lambda m: _edit(m / "bootstrap_coefficients.csv",
                                                       lambda d: pd.concat([d, d.iloc[[0]]], ignore_index=True)),
         ["bootstrap coefficients: unique keys (app)"]),
        ("missing coefficient row", lambda m: _edit(m / "bootstrap_coefficients.csv", lambda d: d.iloc[1:]),
         ["bootstrap coefficients: same rows"]),
        ("alias map altered in the setup", script('sx_val_alias <- c(', 'sx_val_alias <- c(v999 = "zz", '),
         ["coefficient display names: the replayed setup's recorded map equals the embedded declaration"]),
        ("file removed", lambda m: (m / "bootstrap_coefficients.csv").unlink(), ["file bootstrap_coefficients.csv"]),
    ]


@pytest.mark.r
def test_b3_man_04_tampered_or_missing_evidence_fails_named_checks(fac, gs):
    v = fac["v"]
    g2 = next(k for k, t in _labels(v).items() if t == "g [2]") if "g [2]" in _labels(v).values() else \
        next(iter(_labels(v)))
    folder = _export(v, gs["ds"], fac["run"], gs["tmp"] / "exp_tamper")
    for i, (what, fn, names) in enumerate(_tampers(g2)):
        r, chk, _ = _run(folder, "direct", name=f"t{i}", tamper=fn)
        _red(r, chk, names)
        print("tamper", what, "->", _fails(chk)[:4])


@pytest.mark.r
def test_b3_man_04_source_into_a_dirty_session_cannot_leak(fac, gs):
    """Objects of an earlier run in the same R session (a recorded budget, replayed class probabilities, an estimand
    status, an alias map) are reset by the script: source() after planting them is still green."""
    folder = _export(fac["v"], gs["ds"], fac["run"], gs["tmp"] / "exp_dirty")
    pre = ("sx_rec_budget <- data.frame(chunk = 9L, remaining = 1L, used = 7L, denied = 3L); "
           "sx_PR <- data.frame(a = 1); sx_ES <- data.frame(status = 'unavailable', capability = 'x'); "
           "sx_val_alias <- c(v001 = 'leak'); ")
    r, chk, _ = _run(folder, "source", name="dirty", pre=pre)
    _green(r, chk)
    assert "UNAVAILABLE" not in r.stdout


@pytest.mark.r
def test_b3_man_04_altered_schema4_record_is_refused_before_writing(fac, gs, tmp_path):
    v = copy.deepcopy(fac["v"])
    b = next(x for x in v["bootstrap"] if x["coefficient"])
    b["coefficient"] = b["coefficient_label"]                    # display string in the identity field
    with pytest.raises(V.EvidenceError, match="coefficient identities are inconsistent"):
        _export(v, gs["ds"], fac["run"], tmp_path / "refused")
    assert not any((tmp_path / "refused").iterdir())
    v2 = copy.deepcopy(fac["v"])
    v2["schema"] = 3
    v2["evidence_schema"] = 2                                    # a schema-4 record relabelled as schema 3
    assert V.estimand_availability(v2)["status"] == "invalid"


# ================================================================ historical (beta.3-layout) records

@pytest.mark.r
def test_b3_man_04_historical_beta3_record_exports_with_restored_identity_and_replays(tmp_path):
    """A project saved by the EXACT beta.3 code (tests/fixtures/f140_val, built through beta.3's own
    ValidationPanel._done: draw and stability coefficients relabelled). The record is read unchanged; the export keeps
    its evidence schema 2 and its stored beta.3 script, restores the canonical identities exactly from its own
    coefficient records (verified against the stored alias map) and replays green directly and through source(). The
    same export WITHOUT the restoration fails `bootstrap draws: coefficient` (non-vacuous); an altered record is refused
    with nothing written; the fixture bytes are unchanged."""
    from statexplore.core.project import Project

    sha = hashlib.sha256(HIST_SXP.read_bytes()).hexdigest()
    p = tmp_path / "h.sxp"
    shutil.copyfile(HIST_SXP, p)
    shutil.copyfile(HIST_CSV, tmp_path / HIST_CSV.name)
    proj = Project.open(p)
    run = proj.searches[0]
    v = run.validation_runs[0]
    before = copy.deepcopy(v)
    assert v["schema"] == 3 and v["evidence_schema"] == 2
    assert any(b["coefficient"] and not b["coefficient"].startswith("v") for b in v["bootstrap"]), "fixture relabelled"
    folder = _export(v, proj.dataset, run, tmp_path / "exp")
    assert v == before
    man = json.loads((folder / "validation_manifest.json").read_text(encoding="utf-8"))
    assert man["evidence_schema"] == 2 and man["coefficient_identity"]["restored_draws"] >= 1
    exported = (folder / "validation_reproduce.R").read_text(encoding="utf-8")   # the stored beta.3 verifier, not a new one
    assert "sx_coef_display <- function" in exported and "sx_val_alias" not in exported
    assert "sx_coef_display <- function" in v["reproduce_script"]
    for how in ("direct", "source"):
        r, chk, _ = _run(folder, how, name=f"h_{how}")
        _green(r, chk)
    # non-vacuous: as recorded (no restoration) the stored script fails the draw identity
    orig = V.legacy_coefficient_identity
    try:
        V.legacy_coefficient_identity = lambda x: (x, {"layout": "as recorded"})
        f2 = _export(v, proj.dataset, run, tmp_path / "exp_raw")
    finally:
        V.legacy_coefficient_identity = orig
    r, chk, _ = _run(f2, "direct", name="h_raw")
    _red(r, chk, [FAIL_COEF])
    # an unexplained difference refuses the export
    bad = copy.deepcopy(v)
    next(b for b in bad["bootstrap"] if b["coefficient"])["coefficient"] = "zz"
    with pytest.raises(V.EvidenceError, match="cannot be verified"):
        _export(bad, proj.dataset, run, tmp_path / "refused")
    assert not any((tmp_path / "refused").iterdir())
    assert hashlib.sha256(HIST_SXP.read_bytes()).hexdigest() == sha


# ================================================================ real GUI (Validation panel: Run + Export)

def _window(monkeypatch, tmp_path):
    from b2_iso_util import make_window

    return make_window(monkeypatch, tmp_path)


def _gui_validate(w, st, qtbot, ds, run, B: int, seed: int):
    from PySide6.QtCore import Qt

    from statexplore.core.project import Project

    proj = Project(ds)
    proj.searches.append(run)
    st.set_project(proj)                                                  # real project_changed
    page = w.pages["Automated Model Discovery"]
    panel = page.validation_panel
    assert page.run is run
    panel.target.setCurrentIndex(panel.target.findData("rows"))
    panel.pipeline.setCurrentIndex(panel.pipeline.findData("pipeline"))
    for k, c in panel.mode_checks.items():
        if c.isChecked() != (k == "bootstrap"):
            c.click()
    panel.B.setValue(B)
    if hasattr(panel, "seed"):
        panel.seed.setValue(seed)
    n0 = len(run.validation_runs)
    qtbot.mouseClick(panel.run_btn, Qt.LeftButton)
    qtbot.waitUntil(lambda: len(run.validation_runs) == n0 + 1, timeout=3_000_000)
    qtbot.waitUntil(lambda: "RUNNING" not in panel.status.text(), timeout=60_000)
    return panel, run.validation_runs[-1]


def _gui_export(panel, dest: Path, answer):
    from PySide6.QtWidgets import QFileDialog

    from b2_iso_util import Script, accept_file_dialog, box_open, click_box, dialog_open

    dest.mkdir(parents=True, exist_ok=True)
    s = Script([(dialog_open(QFileDialog), accept_file_dialog(dest), "destination"),
                (box_open("Include the data?"), click_box(answer), "consent")]).start()
    panel.export_btn.click()
    s.check()
    subs = [p for p in dest.iterdir() if p.is_dir()]
    return subs


@pytest.mark.r
@pytest.mark.parametrize("answer", ["yes", "no", "cancel"])
def test_b3_man_04_gui_route_record_unchanged_labels_shown_and_consent(gs, qtbot, monkeypatch, tmp_path, answer):
    """Real window: Run clicked in the Validation panel; the stored record keeps canonical identities (red on beta.3:
    the completion rewrote them); the panel shows labels, never an internal alias (red on beta.3: 'v0031'); the real
    Export button with the real destination dialog and consent question: Yes = runnable bundle with data, green replay
    directly and through source(); No = code-only, no data file; Cancel = nothing written; never a '.incomplete'."""
    from PySide6.QtWidgets import QMessageBox

    from b2_iso_util import close_window

    ds, tmp = gs["ds"], gs["tmp"]
    run = _search(ds, tmp, candidates=["x", "g", "h"], min_predictors=3, max_predictors=3)
    w, st = _window(monkeypatch, tmp_path)
    try:
        seen = []
        for kind in ("information", "warning"):
            monkeypatch.setattr(QMessageBox, kind, staticmethod(lambda *a, k=kind, **kw: seen.append((k, a[2]))))
        panel, v = _gui_validate(w, st, qtbot, ds, run, B=3, seed=17)
        assert v["status"] == "complete", v["problems"]
        al = {x.display_name: x.alias for x in ds.variables.values()}
        coefs = {c["coefficient"] for c in v["coefs"]}
        assert all(b["coefficient"] in coefs for b in v["bootstrap"] if b["coefficient"]), \
            [b["coefficient"] for b in v["bootstrap"]]                     # canonical, never a display string
        assert all(r["coefficient"] == "" or r["coefficient"].startswith((al["x"], al["g"], al["h"]))
                   for r in v["stability"])
        txt = panel.view.toPlainText()
        assert ("g [" in txt or "h [" in txt) and not ALIAS_RE.search(txt.replace("v002", "")), txt[-3000:]
        ans = {"yes": QMessageBox.Yes, "no": QMessageBox.No, "cancel": QMessageBox.Cancel}[answer]
        dest = tmp_path / "dest"
        subs = _gui_export(panel, dest, ans)
        tree = [p.relative_to(dest).as_posix() for p in dest.rglob("*")]
        assert not any(".incomplete" in t for t in tree), tree
        if answer == "cancel":
            assert subs == [] and tree == []
            return
        assert len(subs) == 1
        folder = subs[0]
        inv = json.loads((folder / "bundle_inventory.json").read_text(encoding="utf-8"))
        has_data = (folder / "validation_reproduce_data.csv").exists()
        assert has_data is (answer == "yes") and inv["data_included"] is (answer == "yes")
        assert inv["data_consent"] is (answer == "yes")
        listed = {f["path"] for f in inv["files"]}
        on_disk = {p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()} - {"bundle_inventory.json"}
        assert listed == on_disk, (listed ^ on_disk)
        if answer == "yes":
            for how in ("direct", "source"):
                r, chk, _ = _run(folder, how, name=f"gui_{how}")
                _green(r, chk)
    finally:
        st.dirty = False
        close_window(w)


@pytest.mark.r
@pytest.mark.slow
@pytest.mark.parametrize("B", [1, 5])
def test_b3_man_04_gui_16k_gaussian_replay_direct_and_source(r_worker, qtbot, monkeypatch, tmp_path, B):
    """The owner's manual case through the REAL Validation panel: b1_replay.csv (16,000 rows, the kit's generator),
    Gaussian search with the single candidate main|x1, bootstrap B = 1 (manual RP1) and B = 5 (final manual-equivalent),
    exported with data through the real Export button; the bundle's own script directly and through source(): exit 0,
    zero FAIL, identical check results, both fit-budget checks PASS; durations recorded (direct <= 3 x source + 10 s).
    Red on beta.3: `bootstrap draws: coefficient` FAILs both ways."""
    import random

    from PySide6.QtWidgets import QMessageBox

    from b2_iso_util import close_window
    from statexplore.acceptance import cases_b1 as K

    data = tmp_path / "b1_replay.csv"         # the kit's pinned generator (same bytes as the owner's fixture)
    gen = K.GENERATORS["b1_replay.csv"]
    data.write_bytes(("\n".join(gen(random.Random(f"{K.SEED}:b1_replay.csv"))) + "\n").encode("ascii"))
    from statexplore.acceptance.contract import GENERATED_FIXTURES
    assert hashlib.sha256(data.read_bytes()).hexdigest() == GENERATED_FIXTURES["b1_replay.csv"]
    from statexplore.core.importers import import_file

    ds = import_file(data)
    run = _search(ds, tmp_path, candidates=["x1"], max_predictors=1)
    w, st = _window(monkeypatch, tmp_path)
    try:
        for kind in ("information", "warning"):
            monkeypatch.setattr(QMessageBox, kind, staticmethod(lambda *a, **kw: None))
        panel, v = _gui_validate(w, st, qtbot, ds, run, B=B, seed=133)
        assert v["status"] == "complete" and int(v["bootstrap"][0]["n"]) == 16_000, v["problems"]
        assert v["bootstrap"][0]["coefficient"] == "v002" and v["bootstrap"][0]["coefficient_label"] == "x1"
        subs = _gui_export(panel, tmp_path / "dest", QMessageBox.Yes)
        folder = subs[0]
        rs, cs, ts = _run(folder, "source", name="big_source")
        rd, cd, td = _run(folder, "direct", name="big_direct")
        print(f"B={B}: direct {td:.1f} s, source {ts:.1f} s, checks {len(cd)}")
        _green(rd, cd)
        _green(rs, cs)
        assert cd.equals(cs) and td <= 3 * ts + 10
        passed = set(cd.loc[cd["status"] == "PASS", "check"])
        assert sum(c.startswith("fit budget:") for c in passed) >= 2 and FAIL_COEF in passed
    finally:
        st.dirty = False
        close_window(w)
