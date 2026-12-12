"""Acceptance case B3 (SX-ACC-1.4.0b3-1): the Beta.3 final corrections after v1.4.0-beta.2, positive and negative,
executed inside the application that runs the kit (the frozen executable for a kit run), on SYNTHETIC data the case
generates deterministically (bytes pinned in `contract.GENERATED_FIXTURES`, check B3.fixtures) and on two GENUINE
beta.2 records embedded in the application (`b3_data.py`, SHA-256 re-verified at every use).

  C23 (decision 3)  Adjusted standardized Pearson residuals of the chi-square independence analysis (assoc_table): the
                    new table equals a FRESH Rscript `chisq.test(correct = FALSE)$stdres` (rel 1e-12) and the
                    closed form (O - E) / sqrt(E (1 - r_i/n)(1 - c_j/n)) computed here (rel 1e-10) on 3 x 4 and 2 x 2
                    tables (one with a zero cell); the same residuals under chisq / Yates / Fisher / Fisher Monte Carlo
                    (and R's own $stdres does not depend on the continuity correction); renamed categories permute and
                    swapped roles transpose the matrix; a category present only with a missing partner is omitted (no
                    NA / 0 residual shown); the typed record (schema 0.11) carries the residuals as recorded, equal to
                    the table, and reads back as stored after save / reopen; the genuine beta.2 (schema 0.10) record
                    reads unchanged with an explicit `not_recorded` (never recomputed), a forged 0.10 claim is
                    refused; the exported R bundle replays the residual table in a fresh Rscript (rel 1e-12).
  B2-STAT-D03       Multinomial fitting rule 2 (decision 2): an ill-scaled fit (cost: mean 5000, SD 100; rate: SD
                    0.01) and a scale ratio of 1e8 are the maximum likelihood - every coefficient within the PF024
                    tolerance (atol 2e-6 + rtol 2e-4, unchanged) AND within 1e-6 SE of an independent Newton-Raphson
                    on centred and scaled columns written here (not nnet, not the app), SE rel 1e-6, converged, not
                    refused; K = 4 with x * factor: Type II LR = oracle deviance differences (relatives excluded,
                    abs 1e-6); the not-at-maximum flag `multinom.fit.not_at_mle` (a fault-injected fit with the Newton
                    stage disabled is flagged, never converged; identifier in the R text and the C42 registry); the
                    genuine beta.2 (fit rules 4) search stays history (named compatibility, never reused, rows as
                    recorded), its candidate script reproduces the stored row under its ORIGINAL rule in a fresh R and
                    not under rule 2, its validation record replays with its own stored script (zero FAIL); fit rules
                    are family scoped (a Gaussian search recorded under rules 4 stays continuable).
  B2-VAL-O01        Fit budget exhausted INSIDE a bootstrap draw (decision 4): PARTIAL (never FAILED) with exact
                    counters (used = cap, denied = 1), draws [fitted, budget], ledger [fitted, budget, not_run,
                    not_run], roster / partition identity verified; the export replays in a fresh Rscript with exit 0,
                    both fit-budget checks PASS and only the committed parts reproduced; the archive relabelled
                    (budget draw claimed fitted) fails its named check (exit 1); a multinomial run stopped the same way
                    is PARTIAL with the estimand UNAVAILABLE and replays; a cap equal to the whole cost is COMPLETE at
                    the cap with nothing refused.
  B3-ISO-01         The modal code window (View Code) of a result in project A: after another project was opened by a
                    real background import (while the window is open, inside its folder dialog, inside its .R save
                    dialog) nothing is written and the window says "Nothing was saved: another project was opened";
                    positive controls without a switch write the bundle (with the consented data) and the .R file.

Not replayed here (source-suite coverage, see docs/v1.4.0-beta.3/WS_KIT_NOTES.md): the ISO S-08 / S-11 / S-12 / S-13
regression controls (beta.2 fixes, now deterministic GUI tests in tests/test_b3_iso.py) and the EVID evidence tooling
(tools/ata_junit_reconcile.py, tools/run_aud23_03.py: developer tools that are not part of the application).
"""
from __future__ import annotations

import copy
import csv
import json
import math
import random
import shutil
from decimal import Decimal
from pathlib import Path
from typing import Callable

from .cases_a7 import _close, _err, _guarded, _imp, _sha
from .cases_b1 import _dec, _q
from .cases_b2 import (ISO_MEASURES, _box_open, _click, _dialog_open, _fit, _iso, _modal, _Script, _table,
                       _with_window)

SEED = 20261212
CHECK_IDS = ["B3.fixtures",
             "B3.c23.stdres_rxc", "B3.c23.stdres_2x2_tests", "B3.c23.orientation", "B3.c23.zero_margin",
             "B3.c23.typed", "B3.c23.historical_not_recorded", "B3.c23.replay",
             "B3.d03.ill_scaled_mle", "B3.d03.ratio_1e8", "B3.d03.type2_k4", "B3.d03.not_at_mle_flagged",
             "B3.d03.history_search", "B3.d03.history_candidate_replay", "B3.d03.history_validation_replay",
             "B3.d03.family_scope",
             "B3.val.mid_draw_partial", "B3.val.mid_draw_replay", "B3.val.tamper_fails", "B3.val.multinomial_partial",
             "B3.val.cap_total_complete",
             "B3.iso01.positive_saves", "B3.iso01.switch_refused"]
MEASURE_IDS: list[str] = []

# ---- C23 tables (the workstream's suggested tables) ------------------------------------------------------------------------
T3X4 = [[12, 5, 9, 4], [7, 11, 6, 10], [3, 8, 14, 6]]
T2X2 = [[30, 70], [15, 85]]
T2X2_ZERO = [[0, 20], [6, 14]]
T_MARGIN = [[2, 3, 1], [4, 0, 2]]       # + a category r3 that only occurs with a missing partner
RN, CN = ["z", "b", "m"], ["q", "d", "x", "a"]     # renamed categories whose sort order differs
RESID = "Adjusted standardized residuals (Pearson)"
NOT_RECORDED = ("not recorded in this historical result (computed before StatExplore 1.4.0-beta.3); not "
                "recomputed")
ASSOC_TABLES = ["Contingency table (observed counts)", "Expected counts (under independence)", "Test of independence",
                "Association measures", RESID]

# ---- D03 -----------------------------------------------------------------------------------------------------------------
PF_ATOL, PF_RTOL = 2e-6, 2e-4          # PF024 multi.* (Permanent Fixtures v0.16.0 PF019_031/expected.csv), not relaxed
SE_UNITS = 1e-6                        # rule 2's claim: every coefficient within 1e-6 SE of the maximum
COEF = "Coefficients (baseline-category logits)"
TERM_TESTS = "Term tests (likelihood-ratio, Type II)"
NOT_AT_MLE = "multinom.fit.not_at_mle"
SEPARATION = "multinom.fit.separation"


# ==== deterministic synthetic data (random.Random with a string seed: stable across Python versions) -----------------------
def _sdec(k: int, exp: int, offset: int = 0) -> str:
    """offset + k * 10**exp as exact decimal text (k = a standard normal draw in ten-thousandths)."""
    return format(Decimal(offset) + Decimal(k).scaleb(exp), "f")


def _choose(r: random.Random, weights: list[float], labels: list[str]) -> str:
    u, acc = r.random() * sum(weights), 0.0
    for w, lab in zip(weights, labels):
        acc += w
        if u < acc:
            return lab
    return labels[-1]


def _ill(r: random.Random) -> list[str]:
    """300 rows: 3 unordered classes y (a, b, c) on cost (mean 5000, SD 100: 50 SD from zero) and rate (SD 0.01)."""
    out = ["y,cost,rate"]
    for _ in range(300):
        ka, kb = _q(r.gauss(0, 1)), _q(r.gauss(0, 1))
        za, zb = ka / 1e4, kb / 1e4
        y = _choose(r, [1.0, math.exp(0.2 + 0.8 * za - 0.5 * zb), math.exp(-0.3 - 0.6 * za + 0.9 * zb)], ["a", "b", "c"])
        out.append(f"{y},{_sdec(ka, -2, 5000)},{_sdec(kb, -6)}")
    return out


def _r1e8(r: random.Random) -> list[str]:
    """300 rows: u (SD 1e4) and w (SD 1e-4): a scale ratio of 1e8 (beta.2 refused it as a 'singular' Hessian)."""
    out = ["y,u,w"]
    for _ in range(300):
        ka, kb = _q(r.gauss(0, 1)), _q(r.gauss(0, 1))
        za, zb = ka / 1e4, kb / 1e4
        y = _choose(r, [1.0, math.exp(0.8 * za - 0.5 * zb), math.exp(-0.6 * za + 0.9 * zb)], ["a", "b", "c"])
        out.append(f"{y},{_sdec(ka, 0)},{_sdec(kb, -8)}")
    return out


def _k4(r: random.Random) -> list[str]:
    """400 rows: K = 4 classes (reference = the LAST, d), x (mean 5e4, SD 1e3) crossed with a 3-level factor g."""
    out = ["y,x,g"]
    for _ in range(400):
        g = r.choice("uvw")
        k = _q(r.gauss(0, 1))
        z = k / 1e4
        eta = [0.0, 0.5 * z + (g == "v"), -0.4 * z + 0.3 * (g == "w") * z, 0.2]
        out.append(f"{_choose(r, [math.exp(e) for e in eta], list('abcd'))},{_sdec(k, -1, 50000)},{g}")
    return out


def _val_g(r: random.Random) -> list[str]:
    """200 rows: Gaussian y = 1 + 0.5 x + 0.3 g + e, binary g, noise z (3 candidates, main effects)."""
    out = ["y,x,g,z"]
    for _ in range(200):
        x, g, z = _q(r.gauss(0, 1)), r.randrange(2), _q(r.gauss(0, 1))
        y = _q(1 + 0.5 * x / 1e4 + 0.3 * g + r.gauss(0, 1))
        out.append(f"{_dec(y)},{_dec(x)},{g},{_dec(z)}")
    return out


def _val_mn(r: random.Random) -> list[str]:
    """200 rows: 3 unordered classes y (1, 2, 3) on x and g, noise z."""
    out = ["y,x,g,z"]
    for _ in range(200):
        x, g, z = _q(r.gauss(0, 1)), r.randrange(2), _q(r.gauss(0, 1))
        y = _choose(r, [1.0, math.exp(0.3 + 0.9 * x / 1e4), math.exp(-0.2 + 0.8 * g)], ["1", "2", "3"])
        out.append(f"{y},{_dec(x)},{g},{_dec(z)}")
    return out


def _named(tab: list[list[int]], rn: list[str], cn: list[str]):
    def gen(r: random.Random) -> list[str]:
        out = ["r,c"]
        for i, row in enumerate(tab):
            for j, n in enumerate(row):
                out += [f"{rn[i]},{cn[j]}"] * n
        return out
    return gen


def _margin(r: random.Random) -> list[str]:
    """T_MARGIN as rows, plus r3 twice with a missing column category and one row with a missing row category."""
    return _table(T_MARGIN)(r) + ["r3,", "r3,", ",c1"]


GENERATORS: dict[str, Callable[[random.Random], list[str]]] = {
    "b3_c23_3x4.csv": _table(T3X4), "b3_c23_3x4_named.csv": _named(T3X4, RN, CN), "b3_c23_2x2.csv": _table(T2X2),
    "b3_c23_2x2_zero.csv": _table(T2X2_ZERO), "b3_c23_margin.csv": _margin,
    "b3_d03_ill.csv": _ill, "b3_d03_r1e8.csv": _r1e8, "b3_d03_k4.csv": _k4,
    "b3_val_g.csv": _val_g, "b3_val_mn.csv": _val_mn,
    "b3_iso_a.csv": _iso(0), "b3_iso_b.csv": _iso(1_000_000)}


def write_fixtures(folder: Path) -> dict[str, Path]:
    folder.mkdir(parents=True, exist_ok=True)
    out = {}
    for name, fn in GENERATORS.items():
        p = folder / name
        p.write_bytes(("\n".join(fn(random.Random(f"{SEED}:{name}"))) + "\n").encode("ascii"))
        out[name] = p
    return out


def fixtures(ctx) -> dict[str, Path]:
    from . import contract

    files = write_fixtures(ctx.dir("data"))
    ctx.check("B3.fixtures", "generated synthetic fixtures equal the pinned SHA-256",
              {n: contract.GENERATED_FIXTURES.get(n) for n in GENERATORS}, {n: _sha(p) for n, p in files.items()})
    return files


def _rows(path: Path) -> list[dict[str, str]]:
    lines = Path(path).read_text(encoding="ascii").splitlines()
    head = lines[0].split(",")
    return [dict(zip(head, ln.split(","))) for ln in lines[1:]]


def case_b3(ctx) -> None:
    """The Beta.3 corrections (see the module text)."""
    from ..analysis.session import RSession

    files = fixtures(ctx)
    w = ctx.worker()
    try:
        ses = RSession(w, ctx.dir("session"))
        _guarded(ctx, C23, lambda check: _c23(ctx, ses, files, check))
        _d03(ctx, w, ses, files)
        _guarded(ctx, VAL, lambda check: _val(ctx, ses, files, check))
        _with_window(ctx, "iso01", ISO01, lambda g, check: _iso01(ctx, g, files, ses, check))
    finally:
        w.stop()


# ==== C23 ===================================================================================================================
C23 = [("B3.c23.stdres_rxc", "C23: r x c adjusted residuals vs fresh R and the closed form"),
       ("B3.c23.stdres_2x2_tests", "C23: 2 x 2 residuals identical under every test request; zero cell vs fresh R"),
       ("B3.c23.orientation", "C23: renamed categories permute, swapped roles transpose"),
       ("B3.c23.zero_margin", "C23: a category with only missing partners is omitted"),
       ("B3.c23.typed", "C23: typed record 0.11 recorded = table, reads back after save / reopen"),
       ("B3.c23.historical_not_recorded", "C23: genuine beta.2 record reads unchanged as not_recorded"),
       ("B3.c23.replay", "C23: exported bundle replays the residual table in fresh R")]


def _adjusted(obs: list[list[int]]) -> list[list[float]]:
    """Independent closed form (Agresti 2013 eq. 2.5 / Haberman 1973), written here: (O - E) / sqrt(E (1 - r/n)(1 - c/n))."""
    n = sum(map(sum, obs))
    rs, cs = [sum(r) for r in obs], [sum(c) for c in zip(*obs)]
    return [[(obs[i][j] - rs[i] * cs[j] / n) / math.sqrt(rs[i] * cs[j] / n * (1 - rs[i] / n) * (1 - cs[j] / n))
             for j in range(len(cs))] for i in range(len(rs))]


def _pearson(obs: list[list[int]]) -> list[list[float]]:
    n = sum(map(sum, obs))
    rs, cs = [sum(r) for r in obs], [sum(c) for c in zip(*obs)]
    return [[(obs[i][j] - rs[i] * cs[j] / n) / math.sqrt(rs[i] * cs[j] / n) for j in range(len(cs))]
            for i in range(len(rs))]


def _flat(m) -> list:
    return [x for row in m for x in row]


def _resid(res):
    t = next(t for t in res.tables if t.name == RESID)
    return t, [[math.nan if v is None else float(v) for v in r] for r in t.rows]


def _assoc(ses, path: Path, opts=None, row="r", col="c"):
    ds = _imp(path, {"r": "nominal", "c": "nominal"})
    return _fit(ses, "assoc_table", {"row": [row], "col": [col]}, opts or {}, d=ds), ds


def _r_matrix(m: list[list[int]]) -> str:
    return f"matrix(c({', '.join(str(m[i][j]) for j in range(len(m[0])) for i in range(len(m)))}), nrow = {len(m)})"


def _c23(ctx, ses, files, check) -> None:   # noqa: C901 - one linear scenario
    from ..core import typed_result as tr
    from ..core.project import Project

    mats = {"m3x4": T3X4, "m2x2": T2X2, "m2x2_zero": T2X2_ZERO, "margin": T_MARGIN,
            "margin_unreduced": T_MARGIN + [[0, 0, 0]]}
    code = ("mats <- list(" + ", ".join(f"{k} = {_r_matrix(v)}" for k, v in mats.items()) + ")\n"
            "out <- lapply(mats, function(m) { a <- suppressWarnings(chisq.test(m, correct = FALSE))\n"
            "  b <- suppressWarnings(chisq.test(m))\n"
            "  list(stdres = unclass(a$stdres), stdres_default = unclass(b$stdres), pearson = unclass(a$residuals)) })\n"
            "out$version <- R.version.string\n"
            "jsonlite::write_json(out, 'b3_c23.json', digits = NA, auto_unbox = TRUE, na = 'null')\n")
    r = ctx.oracle(code, "b3_c23")
    if r.returncode != 0:
        raise RuntimeError("fresh R stdres oracle failed: " + r.stderr[-500:])
    o = json.loads((ctx.dir("oracle") / "b3_c23.json").read_text(encoding="utf-8"))
    tol = "app vs fresh R rel 1e-12 (abs 1e-14); app vs closed form rel 1e-10 (abs 1e-12)"

    # ---- r x c
    res, ds3 = _assoc(ses, files["b3_c23_3x4.csv"])
    t, got = _resid(res)
    ok = {"tables (names, order; residuals appended last)": [x.name for x in res.tables] == ASSOC_TABLES,
          "rows / columns = the contingency table's": (t.row_names, t.columns) == (["r1", "r2", "r3"],
                                                                                 ["c1", "c2", "c3", "c4"]),
          "= fresh R chisq.test(correct = FALSE)$stdres": _close(_flat(got), _flat(o["m3x4"]["stdres"]), 1e-12, 1e-14),
          "= closed form": _close(_flat(got), _flat(_adjusted(T3X4)), 1e-10, 1e-12),
          "not the ordinary Pearson residuals (fresh R $residuals = own (O - E)/sqrt(E), and differ)":
              _close(_flat(o["m3x4"]["pearson"]), _flat(_pearson(T3X4)), 1e-12, 1e-14)
              and max(abs(a - b) for a, b in zip(_flat(got), _flat(_pearson(T3X4)))) > 1e-3,
          "note names the quantity, the R call and NOT the ordinary Pearson residuals":
              "NOT the ordinary Pearson residuals (O - E) / sqrt(E)" in t.notes
              and "chisq.test(correct = FALSE)$stdres" in t.notes and "Adjusted standardized Pearson residual" in t.notes}
    check("B3.c23.stdres_rxc", "C23: chi-square test of independence on a 3 x 4 table: the new table 'Adjusted "
          "standardized residuals (Pearson)' (appended after the four existing tables) equals a fresh Rscript "
          "chisq.test(correct = FALSE)$stdres and the closed form (O - E) / sqrt(E (1 - r/n)(1 - c/n)) computed here; it "
          "is labelled as distinct from the ordinary Pearson residuals", {k: True for k in ok}, ok, tol=tol, kind="app+R",
          evidence=json.dumps({"app": got, "R": o["version"]})[:400])

    # ---- 2 x 2: every test request, zero cell
    per = {}
    for test in ("chisq", "chisq_yates", "fisher", "fisher_mc"):
        per[test] = _resid(_assoc(ses, files["b3_c23_2x2.csv"], {"test": test, **({"seed": 3} if test == "fisher_mc"
                                                                                    else {})})[0])[1]
    zr = _resid(_assoc(ses, files["b3_c23_2x2_zero.csv"], {"test": "fisher"})[0])[1]
    ok = {"chisq = fresh R": _close(_flat(per["chisq"]), _flat(o["m2x2"]["stdres"]), 1e-12, 1e-14),
          "chisq = closed form": _close(_flat(per["chisq"]), _flat(_adjusted(T2X2)), 1e-10, 1e-12),
          "Yates / Fisher / Fisher Monte Carlo identical to chisq": all(per[k] == per["chisq"] for k in per),
          "R's $stdres does not depend on the continuity correction":
              o["m2x2"]["stdres_default"] == o["m2x2"]["stdres"],
          "zero-cell 2 x 2 = fresh R": _close(_flat(zr), _flat(o["m2x2_zero"]["stdres"]), 1e-12, 1e-14),
          "zero-cell 2 x 2 = closed form": _close(_flat(zr), _flat(_adjusted(T2X2_ZERO)), 1e-10, 1e-12)}
    check("B3.c23.stdres_2x2_tests", "C23: on a 2 x 2 table the residuals are the same under chisq, chisq_yates, "
          "fisher and fisher_mc (they describe the table, not the test) and equal fresh R / the closed form; a 2 x 2 "
          "with a zero cell equals fresh R", {k: True for k in ok}, ok, tol=tol + "; identical across requests",
          kind="app+R", evidence=json.dumps({"2x2": per["chisq"], "zero": zr}))

    # ---- orientation
    base = got
    res2, ds2 = _assoc(ses, files["b3_c23_3x4_named.csv"])
    t2, got2 = _resid(res2)
    pr, pc = [RN.index(x) for x in t2.row_names], [CN.index(x) for x in t2.columns]
    res3, _ = _assoc(ses, files["b3_c23_3x4_named.csv"], row="c", col="r")
    t3, got3 = _resid(res3)
    ar3 = tr.typed_record(res3)["descriptives"]["adjusted_residuals"]
    ok = {"renamed: shown in sorted category order": (t2.row_names, t2.columns) == (sorted(RN), sorted(CN)),
          "renamed: the permuted matrix": _close(_flat(got2), _flat([[base[i][j] for j in pc] for i in pr]), 1e-13, 1e-15),
          "swapped roles: rows / columns exchanged": (t3.row_names, t3.columns) == (t2.columns, t2.row_names),
          "swapped roles: the transposed matrix": _close(_flat(got3), _flat([list(c) for c in zip(*got2)]), 1e-13, 1e-15),
          "typed record orientation = the table's": (ar3["rows"], ar3["columns"], ar3["values"])
              == (t3.row_names, t3.columns, [list(x) for x in t3.rows])}
    check("B3.c23.orientation", "C23 orientation: renamed categories (other sort order) give the permuted matrix in the "
          "shown category order; swapped row / column roles give the transposed matrix; the typed record carries the "
          "table's orientation", {k: True for k in ok}, ok, tol="rel 1e-13", kind="app+R")

    # ---- zero margin / missing partner
    res4, _ = _assoc(ses, files["b3_c23_margin.csv"])
    t4, got4 = _resid(res4)
    ok = {"category with only missing partners omitted": t4.row_names == ["r1", "r2"],
          "complete cases on both variables (n = 12)": res4.n_used == 12,
          "every shown residual defined (no NA / NaN)": all(math.isfinite(x) for x in _flat(got4)),
          "= fresh R on the complete-case table": _close(_flat(got4), _flat(o["margin"]["stdres"]), 1e-12, 1e-14),
          "positive control: fresh R on the unreduced table gives NaN for the empty row":
              all(v is None for v in o["margin_unreduced"]["stdres"][2])}
    check("B3.c23.zero_margin", "C23: a row category present only with a missing column partner (zero margin after "
          "complete cases) is omitted, so no NA / 0 residual is shown; the values equal fresh R on the complete-case "
          "table", {k: True for k in ok}, ok, tol=tol, kind="app+R")

    # ---- typed record, save / reopen, report
    from ..analysis import reporting as rep

    proj = Project(ds3)
    proj.add_result(res)
    rec = proj.typed.get(res.id) or {}
    f = ctx.dir("c23_typed") / "c23.sxp"
    proj.save(f)
    back, how = Project.open(f).typed_record(res)
    ar = (rec.get("descriptives") or {}).get("adjusted_residuals") or {}
    text = rep._results(rep.gather(res, rec), "apa", None)
    flat = _flat(ar.get("values") or [[0]])
    big = max(flat, key=abs)
    ok = {"schema 0.11": rec.get("schema") == tr.TYPED_SCHEMA == "sx-typed-result/0.11-provisional",
          "status recorded": ar.get("status") == "recorded",
          "values = the table (exact), rows / columns": (ar.get("values"), ar.get("rows"), ar.get("columns"))
              == ([list(x) for x in t.rows], t.row_names, t.columns),
          "reads back as stored after save / reopen": (how, back == rec) == ("stored", True),
          "an edited residual in the record is refused": "differs" in _err(lambda: tr.verify_stored(
              _edit(rec, lambda d: d["descriptives"]["adjusted_residuals"]["values"][1].__setitem__(2, 0.5)), res)),
          "a 0.10 label over a result with residuals is refused": "no reader for them" in _err(
              lambda: tr.verify_stored({**rec, "schema": tr.SCHEMA_010}, res)),
          "report states the residuals from the record (largest, not multiplicity-adjusted)":
              "Cell residuals: adjusted standardized Pearson residuals" in text
              and f"largest in absolute value {rep.fmt_number(big)}" in text}
    check("B3.c23.typed", "C23: the new result's typed record (schema 0.11-provisional) carries adjusted_residuals = "
          "recorded with values identical to the table and reads back as stored after a real save / reopen; an edited "
          "value or a 0.10 label is refused; the Results text states them from the record", {k: True for k in ok}, ok,
          kind="app+R")

    # ---- genuine beta.2 record
    from ..core.schema import AnalysisResult
    from . import b3_data

    d = json.loads(b3_data.load("C23_B2_RECORD"))
    hres = AnalysisResult.from_dict(d["result"])
    hback = tr.verify_stored(d["typed"], hres)
    har = hback["descriptives"]["adjusted_residuals"]
    forged = _edit(d["typed"], lambda x: x["descriptives"].__setitem__(
        "adjusted_residuals", {"status": "recorded", "values": [[0.0]]}))
    ok = {"genuine beta.2 kind / schema 0.10": (d["kind"], d["typed"]["schema"]) == ("assoc_table", tr.SCHEMA_010),
          "stored tables have no residual table": all(x.name != RESID for x in hres.tables),
          "stored record not rewritten (no residual block)": "adjusted_residuals" not in d["typed"]["descriptives"],
          "reads as not_recorded, values None, stated reason": (har["status"], har["values"], har["reason"])
              == ("not_recorded", None, NOT_RECORDED),
          "every other fact exactly as stored": {k: v for k, v in hback["descriptives"].items()
                                                 if k != "adjusted_residuals"} == d["typed"]["descriptives"],
          "report says not recorded": f"Cell residuals: {NOT_RECORDED}." in rep._results(rep.gather(hres, hback),
                                                                                         "apa", None),
          "a forged 0.10 residual claim is refused as an edited record": _err(lambda: tr.verify_stored(forged, hres))
              == "TypedResultError: stored typed record differs from its result (edited or stale record)"}
    check("B3.c23.historical_not_recorded", "C23 history: the GENUINE beta.2 assoc_table record (schema 0.10, embedded, "
          "SHA-256 verified) reads as stored with an explicit adjusted_residuals = not_recorded (values None, reason "
          "stated, nothing recomputed); a 0.10 record claiming residuals is refused", {k: True for k in ok}, ok,
          kind="app", evidence=f"sha256 {b3_data.C23_B2_RECORD_SHA256}")

    # ---- export bundle replayed in fresh R
    from ..export import exporters

    written = exporters.export(proj, [res.id], ctx.dir("c23_export"), {"R"}, include_data=True)
    sub = f"{exporters.slug(res.title)}_{res.id}"
    folder = written[-1].parent / sub
    rr = ctx.run_r(folder, f"{sub}.R")
    out = json.loads((folder / f"result_{res.id}.json").read_text(encoding="utf-8")) if rr.returncode == 0 else {}
    ft = next((x for x in out.get("tables", []) if x.get("name") == RESID), None)
    replay = [[ft["data"][c][i] for c in t.columns] for i in range(len(t.row_names))] if ft else []
    typed = json.loads((written[-1].parent / exporters.TYPED_EXPORT).read_text(encoding="utf-8"))
    ok = {"script computes $stdres": "$stdres" in (folder / f"{sub}.R").read_text(encoding="utf-8"),
          "fresh Rscript exit 0": rr.returncode == 0,
          "replayed residual table = stored": bool(replay) and _close(_flat(replay), _flat(got), 1e-12, 1e-15),
          "exported typed record values = the table": [x["descriptives"]["adjusted_residuals"]["values"]
                                                       for x in typed["records"]] == [[list(x) for x in t.rows]]}
    check("B3.c23.replay", "C23: the exported R reproducibility bundle of the 3 x 4 result (with data) run in a fresh "
          "Rscript reproduces the residual table; the exported typed record carries the same values",
          {k: True for k in ok}, ok, tol="rel 1e-12", kind="script-R", evidence=rr.stderr[-300:])


def _edit(rec: dict, fn) -> dict:
    out = copy.deepcopy(rec)
    fn(out)
    return out


# ==== B2-STAT-D03 ==========================================================================================================
D03_FITS = [("B3.d03.ill_scaled_mle", "D03: ill-scaled multinomial fit is the MLE"),
            ("B3.d03.ratio_1e8", "D03: scale ratio 1e8 not refused, the MLE"),
            ("B3.d03.type2_k4", "D03: K = 4 x * factor coefficients and Type II LR"),
            ("B3.d03.not_at_mle_flagged", "D03: a fit not at the maximum is flagged with its identifier"),
            ("B3.d03.family_scope", "D03: fit rules are family scoped")]
D03_HIST = [("B3.d03.history_search", "D03 history: the beta.2 search stays history"),
            ("B3.d03.history_candidate_replay", "D03 history: candidate script replays under its original rule"),
            ("B3.d03.history_validation_replay", "D03 history: validation record replays with its own script")]


def _design(rows: list[dict[str, str]], terms: list[tuple[str, ...]], levels: dict[str, list[str]]):
    """(X, column names in the app's naming, term index per column). Factors: treatment coding against the first level
    (`var=level`); an interaction is the product of its variables' columns."""
    import numpy as np

    def cols(v):
        if v in levels:
            return [(f"{v}={lv}", np.array([1.0 if r[v] == lv else 0.0 for r in rows])) for lv in levels[v][1:]]
        return [(v, np.array([float(r[v]) for r in rows]))]
    X, names, assign = [np.ones(len(rows))], ["(Intercept)"], [0]
    for j, t in enumerate(terms, start=1):
        combo = cols(t[0])
        for v in t[1:]:
            combo = [(f"{a}:{b}", x * z) for a, x in combo for b, z in cols(v)]
        for nm, x in combo:
            X.append(x)
            names.append(nm)
            assign.append(j)
    return np.column_stack(X), names, assign


def _mle(X, y, K: int) -> dict:
    """Independent maximum likelihood of the baseline-category logit (written here, not nnet, not the app): Newton-
    Raphson on the exact log-likelihood with every non-intercept column CENTRED and SCALED, iterated to a Newton
    decrement < 1e-12 (step halving), back-transformed to the original columns (coefficients and covariance)."""
    import numpy as np

    n, p = X.shape
    mu, sd = X[:, 1:].mean(0), X[:, 1:].std(0, ddof=1)
    sd[sd == 0] = 1.0
    Xs = np.c_[np.ones(n), (X[:, 1:] - mu) / sd]
    Y = np.zeros((n, K))
    Y[np.arange(n), y] = 1
    eps = np.finfo(float).eps

    def state(B):
        eta = np.c_[np.zeros(n), Xs @ B.T]
        m = eta.max(1, keepdims=True)
        lse = m[:, 0] + np.log(np.exp(eta - m).sum(1))
        return float((Y * eta).sum() - lse.sum()), np.exp(eta - lse[:, None])

    def info(P):
        q = (K - 1) * p
        I = np.zeros((q, q))   # noqa: E741
        for k in range(K - 1):
            for l in range(K - 1):   # noqa: E741
                w = P[:, k + 1] * ((k == l) - P[:, l + 1])
                I[k * p:(k + 1) * p, l * p:(l + 1) * p] = Xs.T @ (Xs * w[:, None])
        return I
    B = np.zeros((K - 1, p))
    ll, P = state(B)
    dec = math.inf
    for _ in range(200):
        g = ((Y[:, 1:] - P[:, 1:]).T @ Xs).ravel()
        I = info(P)   # noqa: E741
        s = np.linalg.solve(I, g)
        dec = float(np.sqrt(max(g @ s, 0.0)))
        if dec < 1e-12:
            break
        t = 1.0
        while True:
            B1 = B + t * s.reshape(K - 1, p)
            ll1, P1 = state(B1)
            if ll1 >= ll - 64 * eps * (1 + abs(ll)) or t < 1e-12:
                break
            t /= 2
        B, ll, P = B1, ll1, P1
    else:
        raise RuntimeError("the reference Newton-Raphson did not converge")
    A = np.eye(p)
    A[0, 1:] = -mu / sd
    A[np.arange(1, p), np.arange(1, p)] = 1 / sd
    Bo = B @ A.T
    Ab = np.kron(np.eye(K - 1), A)
    V = Ab @ np.linalg.inv(I) @ Ab.T
    return {"B": Bo, "se": np.sqrt(np.diag(V)).reshape(Bo.shape), "deviance": -2 * ll, "decrement": dec}


def _table_rows(res, name: str) -> list[dict]:
    t = next(t for t in res.tables if t.name == name)
    return [dict(zip(t.columns, r), _row=(t.row_names or [None] * len(t.rows))[i]) for i, r in enumerate(t.rows)]


def _wald_ok(got: dict, b: float, se: float) -> bool:
    """BETA3-AUD-06: the row's Wald z, two-sided p and 95% CI (RRR scale) against the reference (scipy, not R): z and p
    abs 1e-5 (the coefficient is within 1e-6 SE, the SE rel 1e-6); each CI bound within 4e-6 SE on the log scale (a
    bound beyond exp()'s range must be shown as no value / 0 / inf, never a wrong finite number)."""
    from scipy import stats as sst

    z = b / se
    ok = abs(float(got["z"]) - z) <= 1e-5 and abs(float(got["p"]) - 2 * sst.norm.sf(abs(z))) <= 1e-5
    q = sst.norm.ppf(0.975)
    for col, lb in (("ci_low", b - q * se), ("ci_high", b + q * se)):
        v = got.get(col)
        if -700 < lb < 700:
            ok &= v is not None and float(v) > 0 and abs(math.log(float(v)) - lb) <= 4e-6 * se
        else:
            ok &= v is None or (isinstance(v, (int, float)) and (math.isinf(v) or v == 0 or math.isnan(v)))
    return bool(ok)


def _vs_reference(res, ref, order: list[str], names: list[str]) -> dict:
    """Every coefficient row of the app against the reference: PF024 tolerance, |dB| <= 1e-6 SE, SE rel 1e-6, and
    (BETA3-AUD-06) Wald z / p and the 95% CI."""
    co = _table_rows(res, COEF)
    out = {"rows": len(co) == (len(order) - 1) * len(names), "reference category": {r.get("reference_category")
                                                                                    for r in co} == {order[0]},
           "PF024": True, "1e-6 SE": True, "SE rel 1e-6": True, "Wald z, p, CI": True, "worst |dB|/SE": 0.0}
    for k, cat in enumerate(order[1:]):
        for j, nm in enumerate(names):
            hit = [r for r in co if r.get("comparison_category") == cat and r.get("term") == nm]
            if len(hit) != 1:
                out["rows"] = f"missing {cat} / {nm}"
                continue
            b, se, got = float(ref["B"][k, j]), float(ref["se"][k, j]), hit[0]
            z = abs(float(got["B"]) - b) / se
            out["worst |dB|/SE"] = max(out["worst |dB|/SE"], z)
            out["PF024"] &= abs(float(got["B"]) - b) <= PF_ATOL + PF_RTOL * abs(b)
            out["1e-6 SE"] &= z <= SE_UNITS
            out["SE rel 1e-6"] &= abs(float(got["se"]) - se) <= 1e-6 * se
            out["Wald z, p, CI"] &= _wald_ok(got, b, se)
    return out


def _lr_ok(row: dict, lr: float, df: int) -> bool:
    """BETA3-AUD-06: a likelihood-ratio row (LR_chi2, df, p) against the oracle LR; p = scipy's upper chi-square tail of
    the oracle LR (abs 1e-6) AND of the row's own statistic (abs 1e-12: the right tail of the right distribution)."""
    from scipy import stats as sst

    got = float(row["LR_chi2"])
    return (abs(got - lr) <= 1e-6 and int(row["df"]) == df and abs(float(row["p"]) - sst.chi2.sf(lr, df)) <= 1e-6
            and abs(float(row["p"]) - sst.chi2.sf(got, df)) <= 1e-12)


def _mn_fit(ses, path: Path, measures: dict, roles: dict, opts=None):
    from ..analysis.builders import BY_KEY
    from ..analysis.framework import run_analysis

    ds = _imp(path, measures)
    return run_analysis(ses, ds, BY_KEY["multinom_reg"], roles, opts or {})[0], ds


def _mle_check(ctx, ses, files, check, cid: str, fname: str, cols: tuple[str, str], what: str) -> None:
    import numpy as np

    rows = _rows(files[fname])
    res, _ = _mn_fit(ses, files[fname], {"y": "nominal", cols[0]: "continuous", cols[1]: "continuous"},
                     {"dependent": ["y"], "predictors": list(cols)})
    order = ["a", "b", "c"]
    X, names, _ = _design(rows, [(cols[0],), (cols[1],)], {})
    yc = np.array([order.index(r["y"]) for r in rows])
    ref = _mle(X, yc, 3)
    ref0 = _mle(X[:, :1], yc, 3)                           # the intercept-only (null) model
    if res.status.value not in ("ok", "warning"):
        check(cid, what, "a fit", {"status": res.status.value, "messages": res.messages[:3]}, ok=False, kind="app+R")
        return
    cmp_ = _vs_reference(res, ref, order, names)
    fit = _table_rows(res, "Model fit")[0]
    sup = (res.values.get("supplement") or {}).get("multinom_fit") or {}
    ok = {"not refused (status ok or warning)": res.status.value in ("ok", "warning"),
          "coefficient rows": cmp_["rows"] is True, "reference category a": cmp_["reference category"],
          "every coefficient within PF024 atol 2e-6 + rtol 2e-4": cmp_["PF024"],
          "every coefficient within 1e-6 SE of the reference": cmp_["1e-6 SE"],
          "every SE rel 1e-6": cmp_["SE rel 1e-6"],
          "every Wald z / two-sided p (abs 1e-5) and 95% CI bound (4e-6 SE, log scale) = reference": cmp_["Wald z, p, CI"],
          "model LR test: chi2 = null - model deviance (abs 1e-6), df 4, p = upper chi-square tail (abs 1e-6)":
              _lr_ok(fit, ref0["deviance"] - ref["deviance"], 4),
          "converged (table), rule 2, decrement <= 1e-6": (bool(fit.get("converged")), sup.get("rule"),
                                                          sup.get("converged"), (sup.get("decrement") or 1) <= 1e-6)
              == (True, 2, True, True),
          "deviance = reference (abs 1e-7)": abs(float(fit["deviance"]) - ref["deviance"]) <= 1e-7,
          "not flagged": not any(NOT_AT_MLE in m for m in res.messages)}
    check(cid, what, {k: True for k in ok}, ok, tol="PF024 atol 2e-6 + rtol 2e-4 and |dB| <= 1e-6 SE; SE rel 1e-6; "
          "Wald z / p abs 1e-5, CI 4e-6 SE (log); LR abs 1e-6, p abs 1e-6; deviance abs 1e-7", kind="app+R",
          evidence=json.dumps({"status": res.status.value, "worst |dB|/SE": cmp_["worst |dB|/SE"],
                               "decrement": sup.get("decrement"), "ref decrement": ref["decrement"],
                               "messages": [m[:80] for m in res.messages]})[:400])


def _d03(ctx, w, ses, files) -> None:
    """Each D03 check is its own guarded step: one failing step never hides another's result."""
    _guarded(ctx, D03_FITS[:1], lambda check: _mle_check(
        ctx, ses, files, check, "B3.d03.ill_scaled_mle", "b3_d03_ill.csv", ("cost", "rate"),
        "B2-STAT-D03: multinomial on ill-scaled predictors (cost: mean 5000 = 50 SD from zero, SD 100; rate: SD 0.01; "
        "n = 300) is the maximum likelihood: every coefficient within the PF024 tolerance and within 1e-6 SE of an "
        "independent Newton-Raphson (centred / scaled columns, decrement < 1e-12), SE rel 1e-6, converged under rule 2 "
        "(Newton decrement <= 1e-6), deviance equal"))
    _guarded(ctx, D03_FITS[1:2], lambda check: _mle_check(
        ctx, ses, files, check, "B3.d03.ratio_1e8", "b3_d03_r1e8.csv", ("u", "w"),
        "B2-STAT-D03: scale ratio 1e8 (u: SD 1e4; w: SD 1e-4; beta.2 refused it as a singular Hessian): not refused, "
        "finite SE, every coefficient and SE equal the independent reference"))
    _guarded(ctx, D03_FITS[2:3], lambda check: _d03_k4(ctx, ses, files, check))
    _guarded(ctx, D03_FITS[3:4], lambda check: _d03_flag(ctx, ses, files, check))
    _guarded(ctx, D03_FITS[4:5], lambda check: _d03_family(ctx, files, check))
    hist: dict = {}
    _guarded(ctx, D03_HIST[:1], lambda check: _d03_hist_search(ctx, check, hist))
    _guarded(ctx, D03_HIST[1:2], lambda check: _d03_hist_candidate(ctx, w, check, hist))
    _guarded(ctx, D03_HIST[2:3], lambda check: _d03_hist_validation(ctx, check, hist))


def _d03_k4(ctx, ses, files, check) -> None:
    import numpy as np

    # ---- K = 4, x * factor, reference = the last category
    rows = _rows(files["b3_d03_k4.csv"])
    res, _ = _mn_fit(ses, files["b3_d03_k4.csv"], {"y": "nominal", "x": "continuous", "g": "nominal"},
                     {"dependent": ["y"], "predictors": ["x", "g"]}, {"reference": "d", "interactions": "two_way"})
    order, lv = ["d", "a", "b", "c"], {"g": ["u", "v", "w"]}
    X, names, assign = _design(rows, [("x",), ("g",), ("x", "g")], lv)
    yc = np.array([order.index(r["y"]) for r in rows])
    ref = _mle(X, yc, 4)
    cmp_ = _vs_reference(res, ref, order, names)

    def dev(drop):
        return _mle(X[:, np.array([a not in drop for a in assign])], yc, 4)["deviance"]
    want = {"x": dev({1, 3}) - dev({3}), "g": dev({2, 3}) - dev({3}), "x:g": dev({3}) - ref["deviance"]}
    tt = {r["term"]: r for r in _table_rows(res, TERM_TESTS)}
    ok = {"status ok": res.status.value == "ok", "coefficient rows": cmp_["rows"] is True,
          "reference d": cmp_["reference category"], "categories a, b, c in order":
              list(dict.fromkeys(r["comparison_category"] for r in _table_rows(res, COEF))) == ["a", "b", "c"],
          "coefficients within 1e-6 SE and PF024": cmp_["1e-6 SE"] and cmp_["PF024"], "SE rel 1e-6": cmp_["SE rel 1e-6"],
          "Wald z, p and 95% CI of every row = reference": cmp_["Wald z, p, CI"],
          "Type II LR = oracle deviance differences (abs 1e-6)":
              all(t in tt and abs(float(tt[t]["LR_chi2"]) - v) <= 1e-6 for t, v in want.items()),
          "Type II df 3 / 6 / 6": [int(tt[t]["df"]) for t in ("x", "g", "x:g") if t in tt] == [3, 6, 6],
          "Type II p = upper chi-square tail of the oracle LR (abs 1e-6)":
              all(t in tt and _lr_ok(tt[t], v, d) for (t, v), d in zip(want.items(), (3, 6, 6)))}
    check("B3.d03.type2_k4", "B2-STAT-D03: K = 4 (reference = the last category d), an ill-scaled x (mean 5e4, SD 1e3) "
          "crossed with a 3-level factor: every (category vs d, term) coefficient equals the independent reference, and "
          "the Type II LR of x, g and x:g equal the oracle deviance differences with relatives excluded (car::Anova's "
          "definition; reduced models fitted here) with their p-values; Wald p and CI of every row",
          {k: True for k in ok}, ok, tol="1e-6 SE; Wald z / p abs 1e-5, CI 4e-6 SE (log); LR abs 1e-6, p abs 1e-6",
          kind="app+R", evidence=json.dumps({"worst |dB|/SE": cmp_["worst |dB|/SE"], "LR": want}))



def _d03_flag(ctx, ses, files, check) -> None:
    """The flag: identifier in the build, and a fault-injected fit not at the maximum."""
    from ..analysis import multinom_rule as MR
    from ..core.registry import capability

    old = "st <- sx_mn_polish(m, formula, data)"
    static = {"identifier constant": MR.NOT_AT_MLE == NOT_AT_MLE,
              "R text: identifier and tolerance": f'sx_mn_id <- "{NOT_AT_MLE}"' in MR.MULTINOM_R_HELPERS
              and "sx_mn_tol <- 1e-6" in MR.MULTINOM_R_HELPERS,
              "C42 registry limitation names the identifier": any(f"[{NOT_AT_MLE}]" in x
                                                                   for x in capability("multinom_reg").limitations),
              "fault-injection point present once": MR.MULTINOM_R_HELPERS.count(old) == 1,
              "R text and registry: separation identifier (BETA3-AUD-02)":
                  f'sx_mn_sep_id <- "{SEPARATION}"' in MR.MULTINOM_R_HELPERS and MR.SEPARATION == SEPARATION
                  and any(f"[{SEPARATION}]" in x for x in capability("multinom_reg").limitations)}
    saved = MR.MULTINOM_R_HELPERS
    try:      # the Newton stage disabled (maxit 0): the check runs on nnet's own stop of the ill-scaled fit
        MR.MULTINOM_R_HELPERS = saved.replace(old, old[:-1] + ", maxit = 0L)")
        bad, _ = _mn_fit(ses, files["b3_d03_ill.csv"], {"y": "nominal", "cost": "continuous", "rate": "continuous"},
                         {"dependent": ["y"], "predictors": ["cost", "rate"]})
    finally:
        MR.MULTINOM_R_HELPERS = saved
    sup = (bad.values.get("supplement") or {}).get("multinom_fit") or {}
    flagged = [m for m in bad.messages if f"[{NOT_AT_MLE}]" in m]
    from ..core.typed_result import typed_record

    # BETA3-AUD-02: complete separation (x < -2: a, -2..2: b, > 2: c; no finite maximum) is flagged, never converged
    sep_csv = ctx.dir("d03_sep") / "b3_d03_sep.csv"
    sep_csv.write_text("x,y\n" + "".join(f"{x / 2:g},{'a' if x < -4 else 'b' if x <= 4 else 'c'}\n"
                                         for x in range(-15, 16) if abs(x) not in (4, 5)), encoding="utf-8")
    sres, _ = _mn_fit(ses, sep_csv, {"y": "nominal", "x": "continuous"}, {"dependent": ["y"], "predictors": ["x"]})
    ssup = (sres.values.get("supplement") or {}).get("multinom_fit") or {}
    ok_sep = {"separated fit: flagged [multinom.fit.separation], converged FALSE (table, diagnostics), warning":
              (sres.status.value, any(m.startswith(f"Check: The model did not converge to the maximum likelihood "
                                                   f"[{SEPARATION}]") for m in sres.messages),
               bool(_table_rows(sres, "Model fit")[0].get("converged")), ssup.get("converged"), ssup.get("separation"))
              == ("warning", True, False, False, True)}
    ok = {**static, **ok_sep, "status warning": bad.status.value == "warning",
          "message: did not converge to the maximum likelihood (Newton decrement)": any(
              m.startswith("Check: The model did not converge to the maximum likelihood") and "Newton decrement" in m
              for m in flagged),
          "converged FALSE (table, stored diagnostics, typed record)":
              (bool(_table_rows(bad, "Model fit")[0].get("converged")), sup.get("converged"),
               typed_record(bad)["fit"]["converged"]) == (False, False, False),
          "decrement > 1e-6, no Newton iteration": (sup.get("decrement") or 0) > 1e-6 and sup.get("newton_iter") == 0}
    check("B3.d03.not_at_mle_flagged", "B2-STAT-D03 flag control: the build's R text and the C42 registry carry the "
          f"stable identifier {NOT_AT_MLE} and the 1e-6 tolerance; a fault-injected fit with the Newton stage disabled "
          "(nnet's own stop, beta.2's estimate; restored afterwards) is flagged with the identifier, converged = FALSE "
          "everywhere, status warning - never presented as converged; a completely separated fit (no finite maximum) "
          f"is flagged {SEPARATION} (BETA3-AUD-02)", {k: True for k in ok}, ok, kind="app+R",
          evidence=json.dumps({"decrement": sup.get("decrement"), "flagged": flagged[:2]})[:400])



def _d03_family(ctx, files, check) -> None:
    from ..discovery import engine as E
    from ..discovery.rcode import FIT_RULES_R
    from ..discovery.space import FAMILIES

    ds = _imp(files["b3_val_g.csv"], {"y": "continuous", "x": "continuous", "g": "nominal", "z": "continuous"})
    g = _search(ctx, ds, "d03_gauss", outcome="y", family="gaussian")
    g.engine = {**g.engine, "fit_rules": 4}           # as recorded by beta.2 (fit rules 4)
    eng = {"r_version": "x", "packages": {}, "fit_rules": 4}
    ok = {"current fit rules 5 (engine and R text)": E.FIT_RULES == FIT_RULES_R == 5,
          "multinomial rules 4 / 5 distinct": (E.family_rules(4, "multinomial"), E.family_rules(5, "multinomial"))
              == (4, 5),
          "every other family (all engine families + lmm / gee): rules 4 = rules 5": all(
              E.family_rules(4, f) == E.family_rules(5, f) == 4
              for f in sorted((set(FAMILIES) | {"lmm", "gee"}) - {"multinomial"})),
          "the engine families include gamma and quasipoisson": {"gamma", "quasipoisson"} <= set(FAMILIES),
          "engine identity: gaussian equal, multinomial different":
              (E._engine_id(eng, "gaussian") == E._engine_id({**eng, "fit_rules": 5}, "gaussian"),
               E._engine_id(eng, "multinomial") != E._engine_id({**eng, "fit_rules": 5}, "multinomial")) == (True, True),
          "a real Gaussian search recorded under rules 4 stays continuable": "fit rules" not in g.compatibility(),
          "its rows are reused by a new search under rules 5": len(E.cache_from(E.create_run(ds, g.settings), [g], ds))
              == len(g.rows) > 0}
    check("B3.d03.family_scope", "B2-STAT-D03: fit rules are family scoped - only the multinomial rule changed (5); a "
          "real Gaussian search recorded under fit rules 4 has no compatibility note and its rows are reused by a new "
          "rules-5 search", {k: True for k in ok}, ok, kind="app+R")


def _search(ctx, ds, label: str, **kw):
    from ..discovery.engine import create_run, execute
    from ..discovery.space import SearchSettings

    base = dict(candidates=["x", "g", "z"], workers=1, max_models=None, max_minutes=None, strategy="main")
    base.update(kw)
    run = create_run(ds, SearchSettings(**base))
    execute(run, ds, workdir=ctx.dir(f"search_{label}"))
    return run


def _hist_project(ctx, hist: dict):
    """The genuine beta.2 project (embedded, SHA-256 verified), opened once from a fresh copy."""
    from ..core.project import Project
    from . import b3_data

    if "proj" not in hist:
        p = ctx.dir("d03_hist") / "beta2_multinomial_ill_scaled.sxp"
        p.write_bytes(b3_data.load("D03_SXP"))
        hist["proj"] = Project.open(p)
    proj = hist["proj"]
    return proj, proj.searches[-1]


def _d03_hist_search(ctx, check, hist: dict) -> None:
    from ..discovery import engine as E
    from ..export.audit import audit_record

    proj, run = _hist_project(ctx, hist)
    before = json.dumps(run.rows, sort_keys=True, default=str)
    why = run.compatibility()
    rec = audit_record(run, proj.dataset)
    ll = {r["formula"].replace(" ", "").split("~")[1]: r["loglik"] for r in run.rows}
    ok = {"genuine beta.2 search: multinomial, fit rules 4, 7 rows": (run.family, run.engine.get("fit_rules"),
                                                                      len(run.rows)) == ("multinomial", 4, 7),
          "compatibility names fit rules 4 and the multinomial fitting rule": "fit rules 4" in why
              and "multinomial fitting rule" in why,
          "no row reused by a new search": E.cache_from(E.create_run(proj.dataset, run.settings), proj.searches) == {},
          "audit record: rows of fit rules 4, historical old rules": (rec["search"]["fit_rules_of_rows"],
                                                                      rec["search"]["historical_old_rules"]) == (4, True),
          "rows kept as recorded (beta.2: cost + rate + z below its nested cost + rate)":
              ll.get("cost+rate+z", 0) < ll.get("cost+rate", 0)
              and json.dumps(run.rows, sort_keys=True, default=str) == before}
    check("B3.d03.history_search", "B2-STAT-D03 history: the GENUINE beta.2 multinomial search (fit rules 4, embedded "
          "project, SHA-256 verified) opens as labelled history - compatibility names fit rules 4 and the multinomial "
          "fitting rule, a new search reuses none of its rows, the audit record states the old rules, the stored rows "
          "are unchanged", {k: True for k in ok}, ok, kind="app", evidence=why[:300])



def _d03_hist_candidate(ctx, w, check, hist: dict) -> None:
    from ..analysis.session import RSession
    from ..discovery.rcode import candidate_script
    from ..discovery.space import enumerate_candidates, view

    proj, run = _hist_project(ctx, hist)
    row = next(r for r in run.rows if r["formula"].replace(" ", "").endswith("~cost+rate"))
    cand = next(c for c in enumerate_candidates(run.settings) if c.index == row["idx"])
    v = view(proj.dataset, run.settings)
    s = RSession(w, ctx.dir("d03_rs"))
    s.ensure_data(v)
    out = {}
    for label, fr in (("original", 4), ("current", None)):
        d = ctx.dir(f"d03_cand_{label}")
        script = candidate_script(s.load_script, v, run.settings, run.family, cand, expected=row, fit_rules=fr)
        (d / "cand.R").write_text(script, encoding="utf-8")
        (d / "run_cand.R").write_text("source('cand.R')\n", encoding="utf-8")
        out[label] = (ctx.run_r(d, "run_cand.R", timeout=900), script)
    (ro, so), (rc, sc) = out["original"], out["current"]
    ok = {"original: rule 1 under fit rules 4": "sx_disc_mn_rule <- 1L" in so and "fit-rules-4" in so,
          "original: fresh R reproduces the stored row (exit 0)": ro.returncode == 0
              and "Reproduced within tolerance" in ro.stdout,
          "current: rule 2": "sx_disc_mn_rule <- 2L" in sc,
          "control: rule 2 does not reproduce the beta.2 row (logLik differs)": rc.returncode != 0
              and "logLik differs from the app" in rc.stderr}
    check("B3.d03.history_candidate_replay", "B2-STAT-D03 history: the regenerated candidate script of the beta.2 row "
          "cost + rate reproduces the stored values in a fresh Rscript under its ORIGINAL rule (rule 1, fit rules 4); "
          "the same script under the current rule 2 does not (control: the rule changed and is versioned, never "
          "silently applied to history)", {k: True for k in ok}, ok, kind="script-R",
          evidence=(ro.stderr[-150:] + " | " + rc.stderr[-150:]))



def _d03_hist_validation(ctx, check, hist: dict) -> None:
    from ..discovery import validate as V

    proj, run = _hist_project(ctx, hist)
    vrec = run.validation_runs[0]
    keep = copy.deepcopy(run.validation_runs)
    vfiles = V.export(vrec, str(ctx.dir("d03_val_export")), ds=proj.dataset, run=run, include_data=True)
    bundle = Path(vfiles[-1]).parent
    rs = (bundle / "validation_reproduce.R").read_text(encoding="utf-8")
    r, by = _replay(ctx, bundle, "d03_history")
    ok = {"stored script: rule 1 refits (as fitted)": "maxit = 1000, model = FALSE)," in rs and "sx_multinom" not in rs,
          **_replay_facts(r, by, 200), "record not rewritten": run.validation_runs == keep}
    check("B3.d03.history_validation_replay", "B2-STAT-D03 history: the beta.2 AMD validation record of that search "
          "(fixed candidate cost + rate, holdout + bootstrap, rule-1 refits) is exported and replayed in a fresh "
          "Rscript by its STORED script: every check passes, the record is unchanged", {k: True for k in ok}, ok,
          kind="script-R", evidence=f"{len(by)} checks")


# ==== B2-VAL-O01 ===========================================================================================================
VAL = [("B3.val.mid_draw_partial", "VAL-O01: budget exhausted inside a draw's selection is PARTIAL, exact counters"),
       ("B3.val.mid_draw_replay", "VAL-O01: the partial run replays in fresh R, budget checks PASS"),
       ("B3.val.tamper_fails", "VAL-O01: the budget draw relabelled fitted fails a named replay check"),
       ("B3.val.multinomial_partial", "VAL-O01: multinomial mid-draw stop PARTIAL, estimand unavailable, replays"),
       ("B3.val.cap_total_complete", "VAL-O01: cap = total cost is COMPLETE at the cap")]
BUDGET_CHECKS = ["fit budget: the replayed chunks stopped by the hard cap are exactly the recorded ones",
                 "fit budget: replayed fits within each chunk's recorded allowance (all of it where the cap stopped the "
                 "chunk)", "replay scope: replayed statuses equal the committed statuses", "bootstrap draws: status"]


def _replay(ctx, bundle: Path, label: str, tamper=None):
    dst = ctx.dir("replay") / label
    shutil.rmtree(dst, ignore_errors=True)
    shutil.copytree(bundle, dst)
    (dst / "validation_check_results.csv").unlink(missing_ok=True)
    if tamper is not None:
        tamper(dst)
    r = ctx.run_r(dst, "validation_reproduce.R", timeout=1800)
    f = dst / "validation_check_results.csv"
    rows = []
    if f.is_file():
        with open(f, newline="", encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
    by: dict[str, str] = {}
    for x in rows:          # a check name may repeat: FAIL wins
        k = x.get("check", "")
        by[k] = "FAIL" if "FAIL" in (by.get(k), x.get("status")) else x.get("status", "")
    return r, by


# The only checks of these replays that may be NOT APPLICABLE: optional archive files this validation does not write,
# and the multinomial coefficient estimands (explicitly UNAVAILABLE, OD-B2-01). Everything else must PASS.
NA_ALLOWED = ("file ", "bootstrap coefficient estimands: UNAVAILABLE [amd.validation.estimand.multinomial_coefficients]")


def _replay_facts(r, by: dict, min_pass: int) -> dict:
    """BETA3-AUD-12: 'zero FAIL' alone accepts a replay whose checks are all not applicable."""
    other = sorted(k for k, st in by.items() if st != "PASS" and not (st == "NOT APPLICABLE" and k.startswith(NA_ALLOWED)))
    return {"fresh Rscript exit 0": r.returncode == 0, "zero FAIL": [k for k, st in by.items() if st == "FAIL"] == [],
            "every check PASS except NOT APPLICABLE optional files / the unavailable multinomial estimand": other == [],
            f"at least {min_pass} checks PASS": sum(st == "PASS" for st in by.values()) >= min_pass}


def _relabel(fname: str):
    def tamper(d: Path) -> None:
        p = d / fname
        with open(p, newline="", encoding="utf-8") as fh:
            rd = csv.DictReader(fh)
            fields, rows = rd.fieldnames, list(rd)
        for r in rows:
            if r.get("status") == "budget":
                r["status"] = "fitted"
        with open(p, "w", newline="", encoding="utf-8") as fh:
            wr = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n")
            wr.writeheader()
            wr.writerows(rows)
    return tamper


def _partial_facts(v: dict, n_fitted: int, cap: int) -> dict:
    from ..discovery import partition as PV
    from ..discovery import validate as V

    fb = v.get("fit_budget") or {}
    boot = v.get("bootstrap") or []
    bd = boot[-1] if boot else {}
    stab = v.get("stability") or [{}]
    return {"status partial": v.get("status") == "partial",
            "no verification failure / lower bound": not any("Partition verification failed" in p or "lower bound" in p
                                                             for p in v.get("problems", [])),
            "fit budget used = cap, denied 1, counters known, exhausted":
                (fb.get("used"), fb.get("denied"), fb.get("counters_known"), fb.get("exhausted")) == (cap, 1, True, True),
            "draws [fitted..., budget]": [b.get("status") for b in boot] == ["fitted"] * n_fitted + ["budget"],
            "budget draw claims nothing (reason, no selection / estimate, not_fitted)":
                str(bd.get("reason", "")).startswith("fit budget") and not bd.get("selected")
                and V._missing(bd.get("estimate")) and bd.get("coef_status") == "not_fitted",
            "roster verified, partition identity set": (v.get("partition") or {}).get("roster_verified") is True
                and bool(v.get("partition_identity")),
            "record re-verification: no finding": PV.verify_record(v)["findings"] == [],
            "stability: attempted n + 1, successful n": (stab[0].get("attempted"), stab[0].get("successful"))
                == (n_fitted + 1, n_fitted)}


def _val(ctx, ses, files, check) -> None:   # noqa: C901 - one linear scenario
    from ..discovery import validate as V
    from ..discovery.space import view

    ds = _imp(files["b3_val_g.csv"], {"y": "continuous", "x": "continuous", "g": "nominal", "z": "continuous"})
    run = _search(ctx, ds, "val_gauss", outcome="y", family="gaussian")
    cfg = V.ValidationConfig(target="rows", modes=["bootstrap"], pipeline="pipeline", rule="p", B=4, seed=3)

    def go(cap, chunk=1, d=ds, rn=run, c=cfg):
        r = V.ValidationRunner(ses, d, rn, c)
        r.chunk, r.budget["cap"] = chunk, cap
        return r.execute()
    full = go(100_000)
    cost = [a["used"] for a in full["execution"]["attempts"]]
    if full["status"] != "complete" or len(cost) != 4 or min(cost) < 3:
        raise RuntimeError(f"precondition: uncapped run complete with 4 measured draws: {full['status']} {cost}")
    cap = cost[0] + cost[1] // 2                 # about half of draw 2's fits: the cap stops it inside the selection
    v = go(cap)
    facts = _partial_facts(v, 1, cap)
    n2 = sum(1 for t in v.get("trace", []) if t.get("part") == "boot2")
    facts |= {"ledger [fitted, budget, not_run, not_run]": [p.get("status") for p in v["execution"]["parts"]]
              == ["fitted", "budget", "not_run", "not_run"],
              "draw 2 stopped inside its selection (1 <= evaluated < candidates)": 1 <= n2 < len(v["candidates"])}
    check("B3.val.mid_draw_partial", "B2-VAL-O01: Gaussian main-effects search, bootstrap B = 4 with one draw per chunk, "
          "hard cap = draw 1's measured cost + half of draw 2's: the cap stops draw 2 INSIDE its selection; the run is "
          "PARTIAL (beta.2: FAILED with a roster finding and lower-bound counters) with exact counters, the interrupted "
          "draw a budget draw that claims nothing, identity verified", {k: True for k in facts}, facts, kind="app+R",
          evidence=json.dumps({"cost": cost, "cap": cap, "fit_budget": v.get("fit_budget")}, default=str)[:400])

    files_v = V.export(v, str(ctx.dir("val_export")), ds=view(ds, run.settings), include_data=True)
    bundle = Path(files_v[-1]).parent
    r, by = _replay(ctx, bundle, "val_partial")
    ok = {**_replay_facts(r, by, 120),
          "only the committed parts reproduced": "only its 2 committed part(s) of 4 planned were reproduced" in r.stdout,
          "budget / scope / draw-status checks PASS": {c: by.get(c) for c in BUDGET_CHECKS}
              == {c: "PASS" for c in BUDGET_CHECKS}}
    check("B3.val.mid_draw_replay", "B2-VAL-O01: the PARTIAL run's export replayed in a fresh Rscript: exit 0, no FAIL, "
          "only its 2 committed parts of 4 reproduced, both fit-budget checks (cap-stopped chunks, allowance) and the "
          "draw-status / scope checks PASS", {k: True for k in ok}, ok, kind="script-R", evidence=f"{len(by)} checks")

    got = {}
    for fname, named in (("bootstrap_results.csv", "bootstrap draws: status"),
                         ("execution_ledger.csv", "execution ledger: status")):
        rt, byt = _replay(ctx, bundle, "tamper_" + fname[:-4], _relabel(fname))
        got[fname] = (rt.returncode, byt.get(named))
    check("B3.val.tamper_fails", "B2-VAL-O01 negative control: the interrupted draw relabelled 'fitted' in the archive "
          "(bootstrap_results.csv; execution_ledger.csv) fails the replay with exit 1 at the named check",
          {"bootstrap_results.csv": (1, "FAIL"), "execution_ledger.csv": (1, "FAIL")}, got, kind="script-R")

    dm = _imp(files["b3_val_mn.csv"], {"y": "nominal", "x": "continuous", "g": "nominal", "z": "continuous"})
    rm = _search(ctx, dm, "val_mn", outcome="y", family="multinomial", reference=dm.levels("y")[-1])
    cm = V.ValidationConfig(target="rows", modes=["bootstrap"], pipeline="pipeline", rule="p", B=3, seed=3)
    c1 = go(100_000, d=dm, rn=rm, c=cm)["execution"]["attempts"][0]["used"]
    vm = go(c1 + 1, d=dm, rn=rm, c=cm)
    facts = _partial_facts(vm, 1, c1 + 1)
    rr, bym = _replay(ctx, Path(V.export(vm, str(ctx.dir("val_mn_export")), ds=view(dm, rm.settings),
                                         include_data=True)[-1]).parent, "val_mn")
    facts |= {"fitted draw: coefficient estimands unavailable": (vm.get("bootstrap") or [{}])[0].get("coef_status")
              == "unavailable",
              "estimand availability unavailable": V.estimand_availability(vm).get("status") == "unavailable",
              **{f"replay: {k}": v for k, v in _replay_facts(rr, bym, 100).items()}}
    check("B3.val.multinomial_partial", "B2-VAL-O01 with OD-B2-01: a multinomial validation (B = 3) stopped by the cap "
          "inside draw 2 (cap = draw 1's cost + 1) is PARTIAL with exact counters, its coefficient estimands stay "
          "explicitly UNAVAILABLE, and the committed scope replays in a fresh Rscript", {k: True for k in facts}, facts,
          kind="app+R", evidence=f"cap {c1 + 1}")

    vc = go(sum(cost))
    fb = vc.get("fit_budget") or {}
    ok = {"complete": vc.get("status") == "complete", "at the cap, nothing refused": (fb.get("at_cap"), fb.get("denied"),
                                                                                     fb.get("used")) == (True, 0, sum(cost)),
          "same selections as the uncapped run": [b.get("selected_key") for b in vc.get("bootstrap", [])]
              == [b.get("selected_key") for b in full["bootstrap"]]}
    check("B3.val.cap_total_complete", "B2-VAL-O01 regression guard (AUD135-05): a cap equal to the whole measured cost "
          "gives a COMPLETE run at the cap with no refused fit and the uncapped selections", {k: True for k in ok}, ok,
          kind="app+R", evidence=f"cap {sum(cost)}")


# ==== B3-ISO-01 ============================================================================================================
ISO01 = [("B3.iso01.positive_saves", "B3-ISO-01 positive controls: the code window saves without a switch"),
         ("B3.iso01.switch_refused", "B3-ISO-01: the code window saves nothing after a project switch")]
BUNDLE, SAVE_R = "Save reproducibility bundle", "Save as .R"


def _button(text: str):
    from PySide6.QtWidgets import QPushButton

    def act():
        m = _modal()
        found = [b for b in m.findChildren(QPushButton) if b.text().replace("&", "").rstrip("…") == text]
        if len(found) != 1:
            raise RuntimeError(f"button {text!r}: {[b.text() for b in m.findChildren(QPushButton)]}")
        found[0].click()
    return act


def _code_open():
    from ..gui.pages.eda import CodeDialog

    return lambda: _modal(CodeDialog) is not None


def _close_code():
    from ..gui.pages.eda import CodeDialog

    m = _modal(CodeDialog)
    if m is None:
        raise RuntimeError("the code window is not open")
    m.reject()


def _accept_dir(folder: Path):
    def act():
        from PySide6.QtWidgets import QFileDialog

        from . import native_dialogs as ND

        dlg = _modal(QFileDialog)
        if dlg is None:
            raise RuntimeError("no file dialog open")
        ND.accept(dlg, kind="folder", folder=Path(folder))   # v1.5 (A10): native dialog from outside the process
    return act


def _accept_name(path: Path):
    def act():
        from PySide6.QtWidgets import QFileDialog

        from . import native_dialogs as ND

        dlg = _modal(QFileDialog)
        if dlg is None:
            raise RuntimeError("no file dialog open")
        ND.accept(dlg, kind="save", folder=path.parent, name=path.name)   # v1.5 (A10): see native_dialogs
    return act


def _files(folder: Path) -> list[str]:
    return sorted(p.name for p in folder.rglob("*") if p.is_file())


def _iso01(ctx, g, files, ses, check) -> None:
    from PySide6.QtWidgets import QFileDialog, QMessageBox

    from ..analysis.builders import BY_KEY
    from ..analysis.framework import run_analysis
    from ..core.project import Project

    page = g.page("Analysis Builder")

    def open_a(tag: str):
        a = Project(_imp(files["b3_iso_a.csv"], ISO_MEASURES))
        g.st.set_project(a)
        res, art = run_analysis(ses, a.dataset, BY_KEY["t_welch"], {"dependent": ["y"], "group": ["g"]}, {})
        if res.status.value not in ("ok", "warning") or not res.script:
            raise RuntimeError(f"the Welch fit failed: {res.messages}")
        g.st.add_result(res, art)
        if not g.w._save_to(ctx.dir("iso01") / f"A_{tag}.sxp"):
            raise RuntimeError("A could not be saved")
        page._show(res, art)
        g.pump()
        if not page.code_btn.isEnabled() or g.st.dirty:
            raise RuntimeError("precondition: A clean with a result whose code can be shown")
        return a

    data_yes = (_box_open("Include the data"), _click(QMessageBox.Yes), "include the data: Yes")
    pos = {}
    for route, label in (("bundle", BUNDLE), ("save_r", SAVE_R)):
        open_a(f"pos_{route}")
        out = ctx.dir(f"iso01_pos_{route}")
        n0 = len(g.notes)
        steps = [(_code_open(), _button(label), f"press {label}")]
        steps += ([(_dialog_open(QFileDialog), _accept_dir(out), "folder accepted"), data_yes] if route == "bundle" else
                  [(_dialog_open(QFileDialog), _accept_name(out / "analysis.R"), "file name accepted")])
        steps += [(_code_open(), _close_code, "close the code window")]
        s = _Script(steps).start()
        page.code_btn.click()                       # the real modal exec() of the code window
        pos[route] = {"script": s.done(), "files": _files(out),
                      "withdrawn note": any("Nothing was saved" in t for _, t in g.notes[n0:])}
    check("B3.iso01.positive_saves", "B3-ISO-01 positive controls (no switch): View Code of a real Welch result in A, "
          "Save reproducibility bundle (data consented) writes the script and the data, Save as .R writes the script",
          {"bundle": True, "save_r": True},
          {"bundle": pos["bundle"]["script"] == [] and {"analysis.R", "analysis_data.csv"} <= set(pos["bundle"]["files"])
           and not pos["bundle"]["withdrawn note"],
           "save_r": pos["save_r"]["script"] == [] and pos["save_r"]["files"] == ["analysis.R"]
           and not pos["save_r"]["withdrawn note"]}, evidence=json.dumps(pos)[:400])

    got = {}
    for route in ("bundle: switch while the window is open", "bundle: switch inside the folder dialog",
                  "save .R: switch inside the file dialog"):
        a = open_a(f"sw_{len(got)}")
        out = ctx.dir(f"iso01_switch_{len(got)}")
        n0 = len(g.notes)
        g.start_import(files["b3_iso_b.csv"])        # held at the barrier
        switched = g.switched(a)
        rel = lambda: g.gate.release(files["b3_iso_b.csv"])   # noqa: E731
        if route.startswith("bundle: switch while"):
            steps = [(_code_open(), rel, "release the import while the code window is open"),
                     (lambda: switched() and _code_open()(), _button(BUNDLE), "press save after the switch")]
        elif route.startswith("bundle"):
            steps = [(_code_open(), _button(BUNDLE), "press save"),
                     (_dialog_open(QFileDialog), rel, "release the import inside the folder dialog"),
                     (lambda: switched() and _dialog_open(QFileDialog)(), _accept_dir(out), "accept after the switch")]
        else:
            steps = [(_code_open(), _button(SAVE_R), "press save as .R"),
                     (_dialog_open(QFileDialog), rel, "release the import inside the file dialog"),
                     (lambda: switched() and _dialog_open(QFileDialog)(), _accept_name(out / "analysis.R"),
                      "accept after the switch")]
        steps += [(_code_open(), _close_code, "close the code window")]
        s = _Script(steps).start()
        page.code_btn.click()
        errs = s.done()
        b = g.st.project
        got[route] = {"script": errs, "switched to B": b is not a and b is not None and b.dataset.n_rows == 80,
                      "files written": _files(out),
                      "note": any("Nothing was saved: another project was opened" in t for _, t in g.notes[n0:])}
    want = {k: {"script": [], "switched to B": True, "files written": [], "note": True} for k in got}
    check("B3.iso01.switch_refused", "B3-ISO-01: a real background import (held by the barrier, released at the step "
          "named) replaces A while A's modal code window is open / inside its folder dialog / inside its .R save "
          "dialog: nothing is written (no script, no data) and the window says 'Nothing was saved: another project "
          "was opened'", want, got)
