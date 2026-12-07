"""Acceptance case A5 (SX-ACC-1.4.0a5-1): the Alpha.4 Milestone C + D workflows as corrected in Alpha.5.

Statistical Screening (BH / BY / Holm / Bonferroni family, hypothesis and family identities, duplicate-record refusal),
the Guided Analysis Assistant (fixed answer paths, the whole c07-2 tree), the Visualization Studio (codes sharing a
value label, histogram values on bin edges, the ACTUAL ggplot2 and base R drawings verified tuple-wise against
independent values, export manifest SHA-256, consent refusal, a fitted lm line and band), core.binding verdicts
(verified / mismatch / unverifiable) and Automated Model Discovery (Poisson search with Benjamini-Yekutieli families).

Fixtures are synthetic and generated here deterministically (Python's Mersenne Twister, string seeds, fixed decimals,
LF): the bytes must equal the SHA-256 pinned in `contract.GENERATED_FIXTURES` (check A5.fixtures; the same bytes as the
ATA adapter's ATA-CONTRACT-1.5.0 fixtures). Independent values come from ONE fresh Rscript (oracle-R: cor.test, t.test,
p.adjust, hist, lm / predict, glm) reading the generated files, from exact rational arithmetic written here, and from the
documented identity rules; nothing expected is taken from the application output.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import random
import struct
from fractions import Fraction
from pathlib import Path
from typing import Any

SEED = 20261203
METHODS = ("BH", "BY", "holm", "bonferroni")
PRED = ("x1", "x2", "x3", "g")
SCREEN = {"outcome": "y", "predictors": ["x1", "x2", "x3", "g", "const"], "references": {"g": "ctl"}}
STYLE = {"dpi": 72, "width": 4.0, "height": 3.0}
AMD = {"outcome": "y", "candidates": ["x", "z", "g"], "family": "poisson", "correction": "BY", "strategy": "combinations",
       "workers": 1, "max_models": None, "max_minutes": None}
AMD_TESTS = {"combo|x + z + x:z": ("y ~ x * z", [("0.0", "y ~ x + z"), ("0.1", "y ~ 1")]),
             "combo|g + x + g:x": ("y ~ x * g", [("1.0", "y ~ x + g"), ("1.1", "y ~ 1")]),
             "combo|g + x + z + g:x + g:z + x:z": ("y ~ x + z + g + x:z + x:g + z:g",
                                                   [("9.0", "y ~ x + z + g"), ("9.1", "y ~ x + z + g + x:g + z:g"),
                                                    ("9.2", "y ~ x + z + g + x:z + z:g"), ("9.3", "y ~ x + z + g + x:z + x:g"),
                                                    ("9.4", "y ~ 1")])}
PATHS = {   # path -> (answers, status, recommended Analysis Builder keys, reason prefix); ruleset c07-2
    "survey_paired": ({"objective": "compare", "survey": "yes", "outcome": "continuous", "groups": "two", "dependence": ["paired"]},
                      "unsupported", [], "Paired / repeated comparisons under a complex survey design are not offered"),
    "survey_one_sample": ({"objective": "compare", "survey": "yes", "outcome": "continuous", "groups": "one"}, "unsupported", [],
                          "A design-based test of a population mean or proportion against a reference value is not offered"),
    "ordinal_paired_two": ({"objective": "compare", "survey": "no", "outcome": "ordinal", "groups": "two", "dependence": ["paired"],
                            "clusters": "no", "missing": "none"}, "recommend", ["sign_paired"], ""),
    "skewed_paired_two": ({"objective": "compare", "survey": "no", "outcome": "skewed", "groups": "two", "dependence": ["paired"],
                           "clusters": "no", "missing": "none"}, "recommend", ["wilcoxon_paired"], ""),
    "contradictory": ({"objective": "compare", "survey": "no", "outcome": "continuous", "groups": "two",
                       "dependence": ["independent", "paired"]}, "clarify", [], ""),
    "unknown_outcome": ({"objective": "compare", "survey": "no", "outcome": "unknown"}, "clarify", [], "The outcome type decides the method"),
    "survey_unsure": ({"objective": "compare", "survey": "unsure"}, "clarify", [],
                      "Whether a complex survey design applies cannot be inferred from the data"),
    "ordinal_paired_three": ({"objective": "compare", "survey": "no", "outcome": "ordinal", "groups": "three_plus",
                              "dependence": ["paired"], "clusters": "no", "missing": "none"}, "recommend", ["friedman"], ""),
}


# ---- deterministic synthetic fixtures (identical bytes to qa/ata_adapter/reference/x15/make_fixtures.py) ---------------------
def _f(v: float, d: int) -> str:
    return f"{v:.{d}f}"


def _screening(r: random.Random) -> list[str]:
    rows = ["id,y,x1,x2,x3,g,const"]
    for i in range(1, 61):
        x1, x2, x3 = r.gauss(0, 1), r.gauss(0, 1), r.gauss(0, 1)
        g = "trt" if r.random() < 0.5 else "ctl"
        y = 0.45 * x1 + 0.15 * x2 + (0.5 if g == "trt" else 0.0) + r.gauss(0, 1)
        rows.append(",".join([str(i), _f(y, 4), _f(x1, 4), "" if i % 9 == 0 else _f(x2, 4), "" if i % 7 == 0 else _f(x3, 4), g, "5"]))
    return rows


def _studio(r: random.Random) -> list[str]:
    codes = [1] * 5 + [2] * 6 + [3] * 4
    v = [0, 1, 1, 2, 3, 4, 0.5, 1.5, 2, 2.25, 3, 3.5, 1, 2.75, 4]
    rows = ["id,code,y,v"]
    for i, c in enumerate(codes, 1):
        y = {1: 10.0, 2: 20.0, 3: 15.0}[c] + r.gauss(0, 2)
        rows.append(f"{i},{c},{_f(y, 3)},{v[i - 1]}")
    return rows


def _lm(r: random.Random) -> list[str]:
    rows = ["id,x,y"]
    for i in range(1, 41):
        x = round(r.uniform(0, 10), 2)
        rows.append(f"{i},{_f(x, 2)},{_f(2.0 + 0.7 * x + r.gauss(0, 1.5), 3)}")
    return rows


def _poisson(r: random.Random, mu: float) -> int:
    lim, k, p = math.exp(-mu), 0, 1.0
    while True:
        p *= r.random()
        if p <= lim:
            return k
        k += 1


def _counts(r: random.Random) -> list[str]:
    rows = ["id,y,x,z,g"]
    for i in range(1, 151):
        x, z = round(r.gauss(0, 1), 3), round(r.gauss(0, 1), 3)
        g = 1 if r.random() < 0.5 else 0
        rows.append(f"{i},{_poisson(r, math.exp(0.3 + 0.4 * x + 0.3 * g + 0.4 * x * g))},{_f(x, 3)},{_f(z, 3)},{g}")
    return rows


GENERATORS = {"x15_screening.csv": _screening, "x15_studio.csv": _studio, "x15_lm.csv": _lm, "x15_counts.csv": _counts}


def write_fixtures(folder: Path) -> dict[str, Path]:
    folder.mkdir(parents=True, exist_ok=True)
    out = {}
    for name, fn in GENERATORS.items():
        r = random.Random(f"{SEED}:{name}")
        p = folder / name
        p.write_bytes(("\n".join(fn(r)) + "\n").encode("ascii"))
        out[name] = p
    return out


# ---- independent helpers ---------------------------------------------------------------------------------------------------
def padj_exact(p: list[float], m: int, method: str, keys: list[str]) -> list[Fraction]:
    """R's p.adjust(p, method, n = m) in exact rational arithmetic (ties ordered by key; tied values are equal anyway)."""
    q = [Fraction(v) for v in p]
    order = sorted(range(len(q)), key=lambda i: (q[i], str(keys[i])))
    out: list[Any] = [None] * len(q)
    if method == "bonferroni":
        return [min(Fraction(1), m * v) for v in q]
    if method == "holm":
        run = Fraction(0)
        for j, i in enumerate(order, 1):
            run = max(run, (m - j + 1) * q[i])
            out[i] = min(Fraction(1), run)
        return out
    h = Fraction(0)
    for k in range(1, m + 1):
        h += Fraction(1, k)
    h = h if method == "BY" else Fraction(1)
    run = None
    for j in range(len(order), 0, -1):
        i = order[j - 1]
        v = h * m * q[i] / j
        run = v if run is None else min(run, v)
        out[i] = min(Fraction(1), run)
    return out


def _digest(x: Any) -> str:
    return hashlib.sha256(json.dumps(x, sort_keys=True, separators=(",", ":"), default=str).encode()).hexdigest()


def declared_ids() -> tuple[dict[str, str], dict[str, str]]:
    """Hypothesis and family ids of the declared screening family by the documented sx-screening/2 rule (EXT-A4-05)."""
    base = {"v": 2, "outcome": "y", "outcome_kind": "", "event": None, "alternative": "two.sided", "rank_scores": None,
            "design": "independent"}
    ident = {x: {**base, "predictor": x, "pair_type": "cont_cont", "method": "pearson", "reference": None, "comparison": None}
             for x in ("x1", "x2", "x3")}
    ident["g"] = {**base, "predictor": "g", "pair_type": "cont_bin", "method": "welch", "reference": "ctl", "comparison": "trt"}
    ident["const"] = {**base, "predictor": "const", "pair_type": "", "method": "", "reference": None, "comparison": None}
    ids = {k: "h2-" + _digest(v)[:20] for k, v in ident.items()}
    order = ["x1", "x2", "x3", "g", "const"]
    fam = {m: "fam-v2-" + _digest({"v": 2, "outcome": "y", "hypotheses": [ids[k] for k in order], "adjust": m,
                                   "denominator": "valid", "sample": "per_test", "alternative": "two.sided",
                                   "design": "independent"})[:20] for m in METHODS}
    return ids, fam


def amd_family_id(run_id: str, test_type: str, correction: str, members: list[str]) -> str:
    body = json.dumps({"run": run_id, "type": test_type, "correction": correction, "members": list(members)}, sort_keys=True)
    return "amdfam-" + hashlib.sha256(body.encode()).hexdigest()[:16]


def drawn_tuples(drawn: dict, layer: str, part: str, cols: tuple[str, ...]) -> list[tuple] | None:
    eng = drawn.get("engine")
    if eng == "ggplot2":
        g = [x for x in drawn.get("geoms") or [] if isinstance(x, dict) and x.get("layer") == layer and x.get("part") == part]
        if len(g) != 1:
            return None
        recs = [g[0].get("data") or {}]
    elif eng == "base":
        recs = [x for x in drawn.get("recorded") or [] if isinstance(x, dict) and x.get("layer") == layer and x.get("part") == part]
        if not recs:
            return None
    else:
        return None
    out = []
    for d in recs:
        vs = [d.get(c) if isinstance(d.get(c), list) else [d.get(c)] for c in cols]
        for i in range(max(len(v) for v in vs)):
            out.append(tuple((v[i] if i < len(v) else None) for v in vs))
    return out


def same_multiset(got: list[tuple] | None, want: list[tuple], rel: float) -> str:
    if got is None:
        return "not drawn"
    if any(any(not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v) for v in t) for t in got):
        return "a drawn coordinate is missing or not finite"
    if len(got) != len(want):
        return f"{len(got)} drawn elements, {len(want)} expected"
    for a, b in zip(sorted(got), sorted(want)):
        if any(abs(x - y) > rel * max(1.0, abs(y)) for x, y in zip(a, b)):
            return f"drawn {a} differs from {b}"
    return ""


def png_size(p: Path) -> list[int] | None:
    b = Path(p).read_bytes()[:24]
    if b[:8] != b"\x89PNG\r\n\x1a\n" or b[12:16] != b"IHDR":
        return None
    return list(struct.unpack(">II", b[16:24]))


def _sha(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


ORACLE = r'''
fx <- "{fx}"; o <- function(k, v) cat(sprintf("%s %.17g\n", k, v))
s <- utils::read.csv(file.path(fx, "x15_screening.csv"), colClasses = c(g = "character"))
p <- c()
for (x in c("x1", "x2", "x3")) {{ cc <- stats::complete.cases(s$y, s[[x]]); o(paste0("scr.n.", x), sum(cc))
  p[x] <- stats::cor.test(s$y[cc], s[[x]][cc])$p.value }}
o("scr.n.g", sum(stats::complete.cases(s$y, s$g)))
p["g"] <- stats::t.test(s$y[s$g == "trt"], s$y[s$g == "ctl"], var.equal = FALSE)$p.value
for (k in names(p)) o(paste0("scr.p.", k), p[[k]])
for (m in c("BH", "BY", "holm", "bonferroni")) {{ a <- stats::p.adjust(p, m, n = 4)
  for (k in names(p)) o(paste0("scr.padj.", m, ".", k), a[[k]]) }}
st <- utils::read.csv(file.path(fx, "x15_studio.csv"))
for (c in 1:3) {{ y <- st$y[st$code == c]; n <- length(y); m <- mean(y); h <- stats::qt(0.975, n - 1) * stats::sd(y) / sqrt(n)
  o(paste0("studio.mean.", c), m); o(paste0("studio.lo.", c), m - h); o(paste0("studio.hi.", c), m + h) }}
hc <- graphics::hist(st$v, breaks = c(0, 1, 2, 3, 4), right = TRUE, include.lowest = TRUE, plot = FALSE)$counts
for (i in 1:4) o(paste0("studio.bin.", i), hc[i])
l <- utils::read.csv(file.path(fx, "x15_lm.csv")); f <- stats::lm(y ~ x, data = l)
gx <- utils::read.csv("{grid}")$x
pr <- stats::predict(f, newdata = data.frame(x = gx), interval = "confidence", level = 0.95)
for (i in seq_along(gx)) cat(sprintf("band %.17g %.17g %.17g %.17g\n", gx[i], pr[i, "fit"], pr[i, "lwr"], pr[i, "upr"]))
cn <- utils::read.csv(file.path(fx, "x15_counts.csv")); cn$g <- factor(cn$g)
dev <- function(fm) stats::deviance(stats::glm(stats::as.formula(fm), family = stats::poisson(), data = cn,
                                               control = stats::glm.control(epsilon = 1e-11, maxit = 200)))
'''


def _imp(path: Path, measures: dict[str, str], labels: dict[str, dict] | None = None):
    from ..core.importers import CsvOptions, import_file

    ds = import_file(path, csv_options=CsvOptions(delimiter=",", encoding="utf-8"))
    for v, m in measures.items():
        ds.set_variable_field(v, "measure", m)
    for v, lab in (labels or {}).items():
        ds.var(v).value_labels = dict(lab)
    return ds


def case_a5(ctx) -> None:
    """Alpha.5 C + D workflows: screening family (BH, BY, Holm, Bonferroni) and identities vs independent R, assistant
    paths, Visualization Studio raw / fitted payloads drawn by ggplot2 and base R and verified, export manifest, consent
    refusal, binding verdicts, AMD Poisson search with BY families vs independent R glm."""
    from ..analysis import assistant as AS
    from ..analysis import screening as SC
    from ..analysis.builders import BY_KEY
    from ..analysis.framework import run_analysis
    from ..analysis.session import RSession
    from ..core import binding as B
    from ..discovery import engine as E
    from ..discovery.space import SearchSettings
    from ..viz import export as X
    from ..viz import payload as P
    from ..viz import render as R
    from ..viz import style as S
    from . import contract

    files = write_fixtures(ctx.dir("data"))
    got = {n: _sha(p) for n, p in files.items()}
    ctx.check("A5.fixtures", "generated synthetic fixtures equal the pinned SHA-256 (same bytes as the ATA 1.5.0 fixtures)",
              {n: contract.GENERATED_FIXTURES[n] for n in GENERATORS}, got)   # alpha.6: the table also pins the A6 files
    ds_s = _imp(files["x15_screening.csv"], {"y": "continuous", "x1": "continuous", "x2": "continuous", "x3": "continuous",
                                            "const": "continuous", "g": "nominal"})
    ds_v = _imp(files["x15_studio.csv"], {"code": "nominal", "y": "continuous", "v": "continuous"},
                {"code": {1: "Same", 2: "Same", 3: "Other"}})
    ds_l = _imp(files["x15_lm.csv"], {"x": "continuous", "y": "continuous"})
    ds_c = _imp(files["x15_counts.csv"], {"y": "continuous", "x": "continuous", "z": "continuous", "g": "nominal"})
    s = S.effective(plot=dict(STYLE))
    w = ctx.worker()
    try:
        scr = {}
        for m in METHODS:
            res, _ = SC.run(RSession(w, ctx.dir(f"scr_{m}")), ds_s, SC.ScreeningSpec(**copy.deepcopy(SCREEN), adjust=m))
            scr[m] = res
        pm = P.raw_payload(ds_v, P.RawSpec("means", x="code", y="y"))
        ph = P.raw_payload(ds_v, P.RawSpec("histogram", x="v", bins=4))
        drawn = {(eng, n): R.render(w, p, s, eng, ctx.dir(f"r_{eng}_{n}"))["drawn"] for eng in ("ggplot2", "base")
                 for p, n in ((pm, "means"), (ph, "hist"))}
        app_verify = {k: R.verify_layers(pm if k[1] == "means" else ph, s, v) for k, v in drawn.items()}
        refused_dir = ctx.dir("export_refused")
        try:
            X.export(w, pm, s, "ggplot2", refused_dir, "png", include_data=True, consent=False)
            consent: dict[str, Any] = {"refused": False}
        except PermissionError as e:
            consent = {"refused": True, "message": str(e)}
        consent["written"] = sorted(p.name for p in refused_dir.rglob("*"))
        ex = X.export(w, pm, s, "ggplot2", ctx.dir("export"), "png", include_data=True, consent=True)
        lm, _ = run_analysis(RSession(w, ctx.dir("lm")), ds_l, BY_KEY["lm"], {"dependent": ["y"], "predictors": ["x"]}, {})
        band = [p for p in P.fitted_payloads(lm) if p.plot_type == "fitted_line_band"]
        band_drawn = {eng: R.render(w, band[0], s, eng, ctx.dir(f"band_{eng}"))["drawn"] for eng in ("ggplot2", "base")} if band else {}
        band_verify = {eng: R.verify_layers(band[0], s, d) for eng, d in band_drawn.items()}
    finally:
        w.stop()
    # binding verdicts (no R)
    bnd = B.result_binding(lm)
    t1 = copy.deepcopy(lm)
    t1.values["plot_data"]["binding"]["rows"] = "0" * 64
    t3 = copy.deepcopy(lm)
    t3.values["analysis_provenance"]["identity_schema"] = 3
    raw = files["x15_lm.csv"].read_bytes().split(b"\n")
    f1 = raw[1].split(b",")
    f1[2] = b"%.3f" % (float(f1[2]) + 0.001)
    raw[1] = b",".join(f1)
    ch = ctx.dir("data_changed") / "x15_lm_changed.csv"
    ch.write_bytes(b"\n".join(raw))
    verdicts = {"verified": B.verify_result(lm, binding=bnd, dataset=ds_l).status,
                "plot_rows": B.verify_result(t1, binding=bnd, dataset=ds_l).status,
                "historical": B.verify_result(t3).status,
                "changed_data": B.verify_result(lm, dataset=_imp(ch, {"x": "continuous", "y": "continuous"})).status}
    try:
        P.fitted_payloads(t1)
        studio_refused = False
    except P.PayloadError:
        studio_refused = True
    # AMD (its own R workers)
    run = E.create_run(ds_c, SearchSettings(**AMD))
    E.execute(run, ds_c, workdir=ctx.dir("amd"))
    tf = E.tests_frame(run)
    # ---- independent R (one fresh Rscript) ----
    grid = ctx.dir("oracle") / "grid.csv"
    bx = band[0].layers[0].rows.get("x") if band else []
    grid.write_bytes(("x\n" + "".join(f"{float(v)!r}\n" for v in bx)).encode("ascii"))
    code = ORACLE.format(fx=files["x15_lm.csv"].parent.as_posix(), grid=grid.as_posix())
    for _key, (full, tests) in AMD_TESTS.items():
        for tid, red in tests:
            code += f'o("amd.lr.{tid}", dev("{red}") - dev("{full}"))\n'
    o = ctx.oracle(code, "o_a5")
    ref: dict[str, float] = {}
    oband: list[tuple] = []
    for ln in o.stdout.strip().splitlines():
        parts = ln.split()
        if parts[0] == "band":
            oband.append(tuple(float(v) for v in parts[1:]))
        else:
            ref[parts[0]] = float(parts[1])
    if o.returncode or not ref:
        raise RuntimeError(f"the independent R oracle failed (exit {o.returncode}): {o.stderr[-400:]}")

    def rel_ok(a: Any, e: float, rel: float) -> bool:
        return isinstance(a, (int, float)) and not isinstance(a, bool) and math.isfinite(a) and abs(a - e) <= rel * max(abs(e), 1e-300)

    # ---- screening ----
    hyp = {m: {h["predictor"]: h for h in (r.values.get("screening") or {}).get("hypotheses", [])} for m, r in scr.items()}
    ctx.check("A5.screen.n", "per-test complete-case n of x1, x2, x3, g (missing values in x2 / x3) = oracle-R; identical in all runs",
              [int(ref[f"scr.n.{p}"]) for p in PRED], [hyp["BH"].get(p, {}).get("n") for p in PRED],
              ok=all(hyp[m].get(p, {}).get("n") == ref[f"scr.n.{p}"] for m in METHODS for p in PRED), kind="app+R")
    ctx.check("A5.screen.p", "raw p (Pearson x1..x3, Welch g) = oracle-R cor.test / t.test", [ref[f"scr.p.{p}"] for p in PRED],
              [hyp["BH"].get(p, {}).get("p") for p in PRED],
              ok=all(rel_ok(hyp[m].get(p, {}).get("p"), ref[f"scr.p.{p}"], 1e-10) for m in METHODS for p in PRED),
              tol="rel 1e-10", kind="app+R")
    ctx.check("A5.screen.adjusted", "BH, BY, Holm, Bonferroni adjusted p = oracle-R p.adjust(n = 4) of the oracle p",
              {m: [ref[f"scr.padj.{m}.{p}"] for p in PRED] for m in METHODS},
              {m: [hyp[m].get(p, {}).get("p_adj") for p in PRED] for m in METHODS},
              ok=all(rel_ok(hyp[m].get(p, {}).get("p_adj"), ref[f"scr.padj.{m}.{p}"], 1e-9) for m in METHODS for p in PRED),
              tol="rel 1e-9", kind="app+R")
    try:
        exact = {m: [float(v) for v in padj_exact([hyp[m][p]["p"] for p in PRED], 4, m, [hyp[m][p]["key"] for p in PRED])]
                 for m in METHODS}
        ok = all(rel_ok(hyp[m][p]["p_adj"], e, 1e-12) for m in METHODS for p, e in zip(PRED, exact[m]))
    except (KeyError, TypeError) as e:
        exact, ok = {"error": str(e)}, False
    ctx.check("A5.screen.arith", "adjusted p = exact rational p.adjust of the application's OWN raw p (each method)", exact,
              {m: [hyp[m].get(p, {}).get("p_adj") for p in PRED] for m in METHODS}, ok=ok, tol="rel 1e-12")
    ids, fam = declared_ids()
    got_ids = {m: (r.values.get("screening") or {}).get("family", {}).get("member_ids") for m, r in scr.items()}
    got_fam = {m: (r.values.get("screening") or {}).get("family", {}).get("id") for m, r in scr.items()}
    want_ids = [ids[k] for k in ("x1", "x2", "x3", "g", "const")]
    ctx.check("A5.screen.identity", "hypothesis ids (every run) and the four family ids = documented sx-screening/2 rule over "
              "the declared hypotheses", {"members": want_ids, "families": fam}, {"members": got_ids, "families": got_fam},
              ok=all(v == want_ids for v in got_ids.values()) and got_fam == fam)
    fams = {m: {k: (r.values.get("screening") or {}).get("family", {}).get(k) for k in ("m", "m_planned", "m_valid", "complete")}
            for m, r in scr.items()}
    const_ok = all(hyp[m].get("const", {}).get("status") == "refused" and hyp[m]["const"].get("p_adj") is None for m in METHODS)
    ctx.check("A5.screen.family", "m 4 (valid denominator), 5 planned, 4 valid, family incomplete, const refused; sx-screening/2",
              {"m": 4, "m_planned": 5, "m_valid": 4, "complete": False}, fams,
              ok=all(v == {"m": 4, "m_planned": 5, "m_valid": 4, "complete": False} for v in fams.values()) and const_ok
              and all((r.values.get("screening") or {}).get("schema") == "sx-screening/2" for r in scr.values()))
    rec = scr["BH"].values.get("screening") or {}
    cols = ("key", "n", "n_missing", "effect_name", "effect", "ci_low", "ci_high", "ci_method", "statistic_name", "statistic",
            "df1", "df2", "log_p", "diagnostics", "failure")
    rows = [{c: h.get(c) for c in cols} for h in rec.get("hypotheses", []) if h.get("status") != "refused"]
    spec = SC.ScreeningSpec(**copy.deepcopy(SCREEN), adjust="BH")
    try:
        SC.finalize(ds_s, spec, SC.plan(ds_s, spec), rows + [copy.deepcopy(rows[0])])
        dup_row = "accepted"
    except SC.ScreeningError as e:
        dup_row = str(e)
    tam = copy.deepcopy(rec)
    tam["hypotheses"].append(copy.deepcopy(tam["hypotheses"][0]))
    t2 = copy.deepcopy(scr["BH"])
    t2.values["screening"] = tam
    try:
        SC.transfer_payload(t2, ["x1"])
        transfer = "accepted"
    except SC.ScreeningError as e:
        transfer = str(e)
    probs = SC.validate_record(tam)
    ctx.check("A5.screen.duplicate", "a duplicated R row rejects the run; a duplicated stored hypothesis fails validate_record "
              "and its transfer is refused; the stored record validates",
              "refused / refused / refused / []", [dup_row[:60], probs[:1], transfer[:60], SC.validate_record(rec)],
              ok=dup_row.startswith("duplicate result rows") and "duplicate or missing hypothesis keys" in probs
              and transfer.startswith("This screening record is not consistent") and SC.validate_record(rec) == [])
    # ---- assistant ----
    seen = {}
    for name, (answers, st, keys, why) in PATHS.items():
        adv = AS.recommend(answers)
        seen[name] = (adv.status, [r.target.key for r in adv.recommendations], adv.reason, AS.eligibility_problems(answers, adv),
                      [a.target.key for r in adv.recommendations for a in r.alternatives])
    ok = all(seen[n][0] == st and seen[n][1] == keys and seen[n][2].startswith(why) and seen[n][3] == []
             for n, (_a, st, keys, why) in PATHS.items()) and "wilcoxon_paired" not in seen["ordinal_paired_two"][4]
    ctx.check("A5.assist.paths", "eight declared answer paths (survey paired / one-sample refused, ordinal paired -> sign test "
              "without signed-rank alternative, clarifications) as ruleset c07-2 declares",
              {n: (v[1], v[2], v[3]) for n, v in PATHS.items()}, {n: v[:2] for n, v in seen.items()}, ok=ok, kind="app")
    leaves = list(AS.iter_leaves())
    bad = sum(bool(AS.eligibility_problems(lf)) for lf in leaves)
    ctx.check("A5.assist.tree", "ruleset c07-2: 614 complete answer paths, none with an eligibility problem",
              ["c07-2", 614, 0], [AS.RULESET_VERSION, len(leaves), bad], kind="app")
    # ---- studio raw ----
    xc = pm.x_categories or []
    ctx.check("A5.studio.labels", "codes 1 and 2 share the label Same: three distinct category labels (never pooled)",
              "Same, Same <distinct>, Other", xc, ok=len(xc) == 3 and len(set(xc)) == 3 and xc[0] == "Same" and xc[2] == "Other"
              and str(xc[1]).startswith("Same"), kind="app")
    means = next((ly for ly in pm.layers if ly.id == "means"), None)
    want_m = [(float(c), ref[f"studio.mean.{c}"], ref[f"studio.lo.{c}"], ref[f"studio.hi.{c}"]) for c in (1, 2, 3)]
    got_m = list(zip(means.rows["x"], means.rows["y"], means.rows["lo"], means.rows["hi"])) if means else []
    ctx.check("A5.studio.means", "payload means and 95% t intervals per code = oracle-R mean / qt / sd", want_m, got_m,
              ok=not same_multiset(got_m, want_m, 1e-12), tol="rel 1e-12", kind="app")
    want_b = [(float(i - 1), float(i), ref[f"studio.bin.{i}"]) for i in range(1, 5)]
    bins = ph.layers[0].rows
    got_b = list(zip(bins.get("xmin", []), bins.get("xmax", []), bins.get("y", [])))
    ctx.check("A5.studio.hist", "4 bins with observations on every edge: right-closed counts = oracle-R hist()", want_b, got_b,
              ok=got_b == want_b, kind="app")
    import csv

    with open(files["x15_studio.csv"], newline="", encoding="ascii") as fh:
        pts = [(float(r["code"]), float(r["y"])) for r in csv.DictReader(fh)]       # raw points: (category position, y)
    for eng in ("ggplot2", "base"):
        dm, dh = drawn[(eng, "means")], drawn[(eng, "hist")]
        problems = [x for x in (
            same_multiset(drawn_tuples(dm, "means", "main", ("x", "y")), [(a, b) for a, b, _, _ in want_m], 1e-9),
            same_multiset(drawn_tuples(dm, "means", "interval", ("x", "ymin", "ymax")), [(a, c, d) for a, _, c, d in want_m], 1e-9),
            same_multiset([(float(round(x)), y) for x, y in (drawn_tuples(dm, "points", "main", ("x", "y")) or [])
                           if isinstance(x, (int, float))], pts, 1e-9),
            same_multiset(drawn_tuples(dh, "bins", "main", ("xmin", "xmax", "ymax" if eng == "ggplot2" else "y")), want_b, 0.0)) if x]
        problems += [f"{k[1]}: {v}" for k, v in app_verify.items() if k[0] == eng and v]
        problems += ["drawn payload id / data SHA-256 differ" for k, v in drawn.items() if k[0] == eng and
                     (v.get("payload") != (pm if k[1] == "means" else ph).payload_id or v.get("data_sha256") !=
                      hashlib.sha256(R.csv_bytes(pm if k[1] == "means" else ph)).hexdigest())]
        ctx.check(f"A5.studio.drawn.{eng}", f"{eng}: the ACTUALLY drawn means, intervals, raw points and bins equal the oracle "
                  "values; drawing records name the payload and its data SHA-256; verify_layers found nothing",
                  [], problems, tol="rel 1e-9", kind="app+R")
    man = ex["manifest"]
    folder = Path(ex["folder"])
    files_ok = {n: _sha(folder / n) for n in man.get("files", {}) if (folder / n).is_file()} == man.get("files") and \
        sorted(p.name for p in folder.iterdir()) == sorted(set(man.get("files", {})) | {"manifest.json"})
    v = man.get("verification") or {}
    ctx.check("A5.studio.export", "export bundle: every manifest SHA-256 equals its file, verification ok for this payload and "
              "this plot data, PNG header 288 x 216 px = manifest pixels",
              True, {"files_ok": files_ok, "verification": v.get("status"), "png": png_size(folder / "figure.png")},
              ok=files_ok and man.get("schema") == "sx-viz-export/2" and v.get("status") == "ok" and v.get("payload_id") == pm.payload_id
              and v.get("data_sha256") == hashlib.sha256(R.csv_bytes(pm)).hexdigest() == man["files"].get("plot_data.csv")
              and png_size(folder / "figure.png") == (man.get("figure") or {}).get("pixels") == [288, 216], kind="app+R")
    ctx.check("A5.studio.consent", "row-level plot data without consent: PermissionError, nothing written", "refused, nothing written",
              consent, ok=consent.get("refused") is True and "individual observed values" in consent.get("message", "")
              and consent["written"] == [], kind="app")
    # ---- fitted ----
    if band:
        lr = band[0].layers
        rib = next(ly for ly in lr if ly.id == "band").rows
        fit = next(ly for ly in lr if ly.id == "fit").rows
        want_fit = [(x, f) for x, f, _, _ in oband]
        want_rib = [(x, lo, hi) for x, _, lo, hi in oband]
        probs = [x for x in (same_multiset(list(zip(fit["x"], fit["y"])), want_fit, 1e-9),
                             same_multiset(list(zip(rib["x"], rib["lo"], rib["hi"])), want_rib, 1e-9)) if x]
        dprobs = []
        for eng, d in band_drawn.items():
            dprobs += [f"{eng}: {x}" for x in (same_multiset(drawn_tuples(d, "fit", "main", ("x", "y")), want_fit, 1e-9),
                                               same_multiset(drawn_tuples(d, "band", "main", ("x", "ymin", "ymax")), want_rib, 1e-9)) if x]
            dprobs += [f"{eng}: verify_layers {band_verify[eng]}"] if band_verify[eng] else []
    else:
        probs = dprobs = ["no fitted line-band payload"]
    ctx.check("A5.fitted.band", "stored lm: fitted mean and 95% confidence band at every grid x = oracle-R predict(interval = "
              "'confidence'); payload bound to the result and its rows", [], probs + ([] if band and band[0].source.get("binding") ==
                                                                                   {"result_id": lm.id, "rows": B.analysed_rows(lm)} else ["binding"]),
              tol="rel 1e-9", kind="app+R")
    ctx.check("A5.fitted.drawn", "the ACTUALLY drawn line and band (ggplot2 and base R) = oracle-R predict", [], dprobs,
              tol="rel 1e-9", kind="app+R")
    # ---- binding ----
    ctx.check("A5.binding.verdicts", "core.binding: unchanged -> verified; plot data bound to other rows -> mismatch; identity "
              "schema 3 -> unverifiable; one changed data value -> mismatch",
              {"verified": "verified", "plot_rows": "mismatch", "historical": "unverifiable", "changed_data": "mismatch"}, verdicts)
    ctx.check("A5.binding.studio_refuses", "the Studio refuses to draw the result whose plot data is bound to other rows", True,
              studio_refused)
    # ---- AMD ----
    fam_rows = tf[tf["in_family"]]
    groups = {k: g for k, g in fam_rows.groupby("test_type", sort=False)}
    sizes = {k: len(g) for k, g in groups.items()}
    fid_ok = all((g["family_id"] == amd_family_id(run.id, k, "BY", [str(x) for x in g["test_id"]])).all() for k, g in groups.items())
    ctx.check("A5.amd.families", "Poisson search (10 models): one BY family per hypothesis type (15 interaction terms, 10 "
              "whole-model, 4 joint), family ids = documented rule, every adjustment labelled Benjamini-Yekutieli",
              {"interaction_term": 15, "overall": 10, "joint_interaction": 4}, sizes,
              ok=run.status == "complete" and sizes == {"interaction_term": 15, "overall": 10, "joint_interaction": 4} and fid_ok
              and fam_rows["adj_method"].str.startswith("Benjamini-Yekutieli").all(), kind="app+R")
    worst = 0.0
    for k, g in groups.items():
        lp = [float(x) for x in g["log_p"]]
        ex_ = padj_exact([math.exp(x) for x in lp], len(lp), "BY", [str(x) for x in g["test_id"]])
        worst = max([worst] + [abs(float(a) - math.log(e)) for a, e in zip(g["log_p_adj"], ex_)])
    ctx.check("A5.amd.by", "adjusted log p = log of the exact rational BY value of the returned log p within each family", "<= 1e-11",
              worst, ok=worst <= 1e-11, tol="abs 1e-11 (log p)", kind="app+R")
    lrs = {}
    for key, (_full, tests) in AMD_TESTS.items():
        for tid, _red in tests:
            hit = tf[(tf["key"] == key) & (tf["test_id"] == tid)]
            lrs[tid] = float(hit["statistic"].iloc[0]) if len(hit) == 1 else None
    ctx.check("A5.amd.lr", "9 likelihood-ratio statistics (interaction, joint, whole-model) = oracle-R glm deviance differences "
              "(epsilon 1e-11)", {t: ref[f"amd.lr.{t}"] for t in lrs}, lrs,
              ok=all(v is not None and abs(v - ref[f"amd.lr.{t}"]) <= 1e-7 + 1e-9 * abs(ref[f"amd.lr.{t}"]) for t, v in lrs.items()),
              tol="abs 1e-7 + rel 1e-9", kind="app+R")
