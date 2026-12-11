"""Acceptance case F1 (SX-ACC-1.4.0-1): the v1.4.0 final-release corrections after the Beta.3 HOLD (directive
"v1.4.0 Final Release Correction" §2 / §3), positive and negative, executed inside the application that runs the kit (the
frozen executable for a kit run), on SYNTHETIC data the case generates deterministically with the pinned generators of
the earlier cases plus one new file (bytes pinned in `contract.GENERATED_FIXTURES`, check F1.fixtures). The genuine
beta.2 project the owner's manual opens by hand (D03(2)) is pinned in `contract.MANUAL_FIXTURES`; F1.fixtures verifies
the copy embedded in the application, which is the one the kit builder ships in the kit's `fixtures` folder.

  B3-MAN-01  Johnson-Neyman ownership in ONE R worker: Teaching Gaussian continuous moderator (b1_teach_a, its own JN
             = an independent OLS + t-quantile JN computed here), then the binary categorical-moderator draws on
             b2_iso_a and b2_iso_c (no JN value, table, sentence or typed payload), then A again (its own JN); the
             persistent session's objects after Teaching requests equal those the data load created (request isolation);
             the exported teaching script run in a FRESH Rscript returns the same values and tables as the session
             (JN for the Gaussian result only).
  B3-MAN-02  Interpretation reads the model's term structure: b1_d10 additive y ~ g + splines::ns(x, df = 2) has no
             interaction claim and no per-unit reading of the basis coefficients (coefficients = a native lm in R,
             narrative-only correction); the ill-scaled multinomial (b3_d03_ill) states the relative risk ratio with the
             table's format (3.570e+45, never a run of 12 or more digits); the C23 3 x 4 interpretation names the largest
             adjusted residual (2.644, r1 / c1) and carries no "small association" label.
  B3-MAN-03  Visualization Studio on a real main window: the 20,001-row spline fit's refusal is VISIBLE at result level
             with [PRED-NO-ROWS] and its reason, no grid panel, no worker request and no prediction build for the
             selection, cleared on an eligible selection and a project switch; the 20,000-row boundary fit is eligible,
             a 180,000-prediction standardized grid is computed from the stored basis (no fitting script) and a
             240,000-prediction request is refused PRED-BUDGET before R, visibly; the default standardized grid of the
             b1_d10 spline lm and ordinal clm ends exactly at the observed min / max (no extrapolation note) while a
             requested end beyond the range keeps the genuine note.
  B3-MAN-04  The owner's replay: b1_replay (16,000 rows), Gaussian search main|x1, bootstrap B = 1 validated and exported
             with data through the REAL Validation panel; the bundle's own script directly and through source(): exit
             0, zero FAIL, identical check files, both fit-budget checks PASS, no `.incomplete` left; the draw summary
             names its last coefficient record (canonical design name, separate label); the beta.3 defect put back
             (draw identity = display label) fails `bootstrap draws: coefficient`; multinomial coefficient estimands are
             NOT APPLICABLE in the replay (never PASS, no coefficient files); numeric-looking and ':' factor levels get
             alias-free labels in the record, the tables and the replay.

Not replayed here (source-suite coverage, see docs/v1.4.0/WS_KIT_NOTES.md): the A -> B GUI Teaching route, cancel / R
error mid-request and historical beta.3 contamination disclosure (tests/test_f140_iso*.py); every interpretation family
(tests/test_f140_interp.py); the other refusal IDs at result level (tests/test_f140_studio.py); B > 1 families,
budget-capped partial, the complete tamper list and historical beta.3 export restore (tests/test_f140_val.py).
"""
from __future__ import annotations

import csv
import json
import math
import random
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

from .cases_a7 import _guarded, _imp, _sha, _wait

SEED = 20261213
CHECK_IDS = ["F1.fixtures",
             "F1.man01.jn_owner", "F1.man01.env_clean", "F1.man01.fresh_equal",
             "F1.man02.spline_narrative", "F1.man02.ill_scaled_rrr", "F1.man02.c23_results_line",
             "F1.man03.no_rows_visible", "F1.man03.boundary_20000", "F1.man03.default_grid_ends",
             "F1.man04.panel_replay_16k", "F1.man04.draw_identity", "F1.man04.tamper_draw_coefficient",
             "F1.man04.multinomial_not_applicable", "F1.man04.labels_alias_free"]
MEASURE_IDS: list[str] = []
# the earlier cases' generated files this case uses (their generators and pins are unchanged)
REUSED = {"cases_b1": ["b1_teach_a.csv", "b1_d10.csv", "b1_big.csv", "b1_replay.csv"],
          "cases_b2": ["b2_iso_a.csv", "b2_iso_c.csv", "b2_val.csv"],
          "cases_b3": ["b3_c23_3x4.csv", "b3_d03_ill.csv"]}
D03_SXP = "beta2_multinomial_ill_scaled.sxp"     # the owner's manual D03(2) project (contract.MANUAL_FIXTURES)

JN_TABLE = "Johnson-Neyman interval"
JN_SENTENCES = ("The slope is significant when the moderator is ", "The slope is not significant anywhere")
INTER = "The model contains interactions"
ALIAS_RE = re.compile(r"\bv\d{3,}")
FIT_CALL = re.compile(r"(?<![\w.])(?:stats::)?(?:lm|glm|clm|lmer|glmer|svyglm|update)\s*\(")
FAIL_COEF = "bootstrap draws: coefficient"
GRID = "grid"
TEACH_M = {"x1": "continuous", "x2": "continuous", "c": "continuous", "h": "nominal", "y": "continuous"}
ISO_M = {"g": "nominal", "x": "continuous", "y": "continuous", "resp": "nominal", "k": "nominal"}
D10_M = {"x": "continuous", "g": "nominal", "y": "continuous", "o": "ordinal"}
BIG_M = {"x": "continuous", "g": "nominal", "y": "continuous"}
LAB_M = {"y": "continuous", "x": "continuous", "g": "nominal", "h": "nominal"}


# ==== fixtures ===========================================================================================================
def _labels_csv(r: random.Random) -> list[str]:
    """300 rows: Gaussian y on x, a factor g with numeric-looking levels 1 / 2 / 3 and a factor h whose levels start with
    a digit and contain ':' (clock times) - the label shapes of the §3 alias leak (`x:v0033`, `h11:00`)."""
    out = ["y,x,g,h"]
    for _ in range(300):
        x = round(r.gauss(0, 1), 4)
        g = r.randrange(1, 4)
        h = r.choice(["09:00", "10:00", "11:00"])
        y = 0.3 + 0.5 * x + 0.4 * (g == 2) + 0.8 * (g == 3) + 0.3 * (h == "10:00") - 0.2 * (h == "11:00") + r.gauss(0, 1)
        out.append(f"{y:.4f},{x:.4f},{g},{h}")
    return out


GENERATORS = {"f1_labels.csv": _labels_csv}


def write_fixtures(folder: Path) -> dict[str, Path]:
    """The new F1 file plus the reused files of cases B1 / B2 / B3 (their own generators, unchanged)."""
    import importlib

    folder.mkdir(parents=True, exist_ok=True)
    out: dict[str, Path] = {}
    for mod, names in REUSED.items():
        files = importlib.import_module(f"statexplore.acceptance.{mod}").write_fixtures(folder)
        out.update({n: files[n] for n in names})
        for n, p in files.items():          # keep only what F1 uses (each file kept is verified by F1.fixtures)
            if n not in names:
                p.unlink(missing_ok=True)
    for name, fn in GENERATORS.items():
        p = folder / name
        p.write_bytes(("\n".join(fn(random.Random(f"{SEED}:{name}"))) + "\n").encode("ascii"))
        out[name] = p
    return out


def fixtures(ctx) -> dict[str, Path]:
    import hashlib

    from . import b3_data, contract

    files = write_fixtures(ctx.dir("data"))
    want = {n: contract.GENERATED_FIXTURES.get(n) for n in files}
    got = {n: _sha(p) for n, p in files.items()}
    want[D03_SXP] = contract.MANUAL_FIXTURES.get(D03_SXP)
    try:
        got[D03_SXP] = hashlib.sha256(b3_data.load("D03_SXP")).hexdigest()
    except Exception as e:      # noqa: BLE001 - a changed embedding is refused by b3_data.load
        got[D03_SXP] = f"{type(e).__name__}: {e}"
    ctx.check("F1.fixtures", "generated synthetic fixtures (F1 + the reused B1 / B2 / B3 files) and the embedded beta.2 "
              "project shipped for the manual D03(2) step equal their pins", want, got)
    return files


def case_f1(ctx) -> None:
    """The v1.4.0 final corrections (see the module text)."""
    from ..analysis.session import RSession

    files = fixtures(ctx)
    w = ctx.worker()
    try:
        ses = _capture(w, ctx.dir("session"))
        _guarded(ctx, MAN01, lambda check: _man01(ctx, w, ses, files, check))
        _guarded(ctx, MAN02, lambda check: _man02(ctx, w, RSession(w, ctx.dir("session2")), files, check))
        _guarded(ctx, MAN04_R, lambda check: _man04_r(ctx, RSession(w, ctx.dir("session4")), files, check))
    finally:
        w.stop()
    _guarded(ctx, MAN03, lambda check: _man03(ctx, files, check))
    _guarded(ctx, MAN04_GUI, lambda check: _man04_gui(ctx, files, check))


# ==== helpers ============================================================================================================
def _capture(worker, folder):
    """The application's RSession, keeping the raw R response of the last request (the payload R returned)."""
    from ..analysis.session import RSession

    class Capture(RSession):
        raw = None

        def run(self, *a, **k):
            res, raw = super().run(*a, **k)
            self.raw = raw
            return res, raw
    return Capture(worker, folder)


def _num_equal(a, b) -> bool:
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_num_equal(x, y) for x, y in zip(a, b))
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_num_equal(a[k], b[k]) for k in a)
    if isinstance(a, float) or isinstance(b, float):
        if a is None or b is None:
            return a is b
        return math.isclose(float(a), float(b), rel_tol=1e-9, abs_tol=1e-12)
    return a == b


def _next_request_objects(ses, ds) -> tuple[list[str], int]:
    """What the NEXT analysis request starts from: the objects it sees in the persistent session and the number of open
    graphics devices (an analysis request through the application's RSession.run; housekeeping marks excluded)."""
    from ..analysis.session import RSession

    body = "sx_result <- list(objs = I(ls(environment(), all.names = TRUE)), dev = length(grDevices::dev.list()))"
    _res, raw = RSession.run(ses, ds, kind="probe", title="probe", body=body, packages=[], inputs={})
    return sorted(o for o in (raw["objs"] or []) if not o.startswith(".sx_keep")), int(raw["dev"])


def _read_csv(path: Path) -> list[dict[str, str]]:
    with Path(path).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _write_csv(path: Path, rows: list[dict[str, str]]) -> None:
    with Path(path).open("w", encoding="utf-8", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        wr.writeheader()
        wr.writerows(rows)


def _replay(ctx, bundle: Path, label: str, how: str = "direct", tamper=None):
    """Run the bundle's own validation_reproduce.R in a fresh copy (directly or through source()) in a fresh Rscript.
    Returns (exit code, check rows, check file bytes, stdout, seconds)."""
    dst = ctx.dir("replay") / label
    shutil.rmtree(dst, ignore_errors=True)
    shutil.copytree(bundle, dst)
    (dst / "validation_check_results.csv").unlink(missing_ok=True)
    if tamper is not None:
        tamper(dst)
    args = ["validation_reproduce.R"] if how == "direct" else ["-e", "source('validation_reproduce.R')"]
    t0 = time.perf_counter()
    r = subprocess.run([str(ctx.rscript), "--vanilla", *args], cwd=dst, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=3600, env=ctx.r_env(),
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    sec = time.perf_counter() - t0
    (ctx.work / "logs").mkdir(parents=True, exist_ok=True)
    (ctx.work / "logs" / f"F1_replay_{label}.txt").write_text(
        f"exit {r.returncode}, {sec:.2f} s\n--- stdout\n{r.stdout}\n--- stderr\n{r.stderr}", encoding="utf-8")
    f = dst / "validation_check_results.csv"
    return r.returncode, (_read_csv(f) if f.is_file() else []), (f.read_bytes() if f.is_file() else b""), r.stdout, sec


def _fails(rows) -> list[str]:
    return [r["check"] for r in rows if r["status"] == "FAIL"]


def _passed(rows) -> set[str]:
    return {r["check"] for r in rows if r["status"] == "PASS"}


def _search(ctx, ds, label: str, **kw):
    from ..discovery.engine import create_run, execute
    from ..discovery.space import SearchSettings

    base = dict(outcome="y", family="gaussian", workers=1, max_models=None, max_minutes=None, strategy="main")
    base.update(kw)
    run = create_run(ds, SearchSettings(**base))
    execute(run, ds, workdir=ctx.dir(f"search_{label}"))
    if run.status != "complete":
        raise RuntimeError(f"search {label}: {run.status}")
    return run


def _validate(ses, ds, run, **kw):
    from ..discovery import validate as V

    cfg = dict(target="rows", modes=["bootstrap"], B=3, seed=7, max_fits=100_000)
    cfg.update(kw)
    return V.ValidationRunner(ses, ds, run, V.ValidationConfig(**cfg)).execute()


def _export_val(ctx, v, ds, run, label: str) -> Path:
    from ..discovery import validate as V
    from ..discovery.space import view

    folder = ctx.dir(f"val_export_{label}")
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    out = V.export(v, str(folder), ds=view(ds, run.settings), include_data=True)
    return Path(out[-1]).parent


# ==== B3-MAN-01 ==========================================================================================================
MAN01 = [("F1.man01.jn_owner", "B3-MAN-01: JN only for its own eligible Gaussian model in one worker"),
         ("F1.man01.env_clean", "B3-MAN-01: no request inherits objects of an earlier Teaching request"),
         ("F1.man01.fresh_equal", "B3-MAN-01: the exported teaching script in a fresh Rscript equals the session")]


def _jn_oracle(path: Path) -> tuple[float, float, bool, str]:
    """Independent JN of y ~ x1 * x2 + c + h (b1_teach_a): NumPy OLS with treatment dummies for h, SciPy t quantile;
    the moderator values where |slope(x2) / se| = t crit for slope(x2) = b_x1 + b_x1:x2 * x2."""
    import numpy as np
    import scipy.stats as sst

    rows = _read_csv(path)
    col = {k: np.array([float(r[k]) for r in rows]) for k in ("x1", "x2", "c", "y")}
    lv = sorted({r["h"] for r in rows})
    X = np.column_stack([np.ones(len(rows)), col["x1"], col["x2"], col["c"]]
                        + [np.array([float(r["h"] == v) for r in rows]) for v in lv[1:]] + [col["x1"] * col["x2"]])
    b, *_ = np.linalg.lstsq(X, col["y"], rcond=None)
    e = col["y"] - X @ b
    df = len(rows) - X.shape[1]
    V = float(e @ e) / df * np.linalg.inv(X.T @ X)
    t2 = sst.t.ppf(0.975, df) ** 2
    i, k = 1, X.shape[1] - 1
    A = b[k] ** 2 - t2 * V[k, k]
    B = 2 * (b[i] * b[k] - t2 * V[i, k])
    C = b[i] ** 2 - t2 * V[i, i]
    disc = B * B - 4 * A * C
    if disc < 0:
        raise RuntimeError("the fixture has no finite JN interval (the positive control needs one)")
    r1, r2 = sorted(((-B - math.sqrt(disc)) / (2 * A), (-B + math.sqrt(disc)) / (2 * A)))
    lo, hi = float(col["x2"].min()), float(col["x2"].max())
    word = f"below {r1:.4g} or above {r2:.4g}" if A > 0 else f"between {r1:.4g} and {r2:.4g}"
    return float(r1), float(r2), bool(A > 0), f"{JN_SENTENCES[0]}{word} (observed range {lo:.4g} to {hi:.4g})."


def _own_jn(res, raw, ora) -> bool:
    lo, hi, outside, text = ora
    t = [t for t in res.tables if t.name == JN_TABLE]
    if res.status.value not in ("ok", "warning") or len(t) != 1 or not raw or not raw["values"].get("jn"):
        return False
    row = dict(zip(t[0].columns, t[0].rows[0]))
    rel = lambda a, b: math.isclose(float(a), b, rel_tol=1e-9)          # noqa: E731
    jn = raw["values"]["jn"]
    return (rel(row["lower"], lo) and rel(row["upper"], hi) and bool(row["significant_outside"]) is outside
            and t[0].notes == text and jn.get("text") == text and len(jn.get("bounds") or []) == 2
            and rel(jn["bounds"][0], lo) and rel(jn["bounds"][1], hi) and text in res.values["interpretation"])


def _no_jn(res, raw) -> bool:
    """Ineligible model: no JN value, text, table, typed payload or generated JN code (not merely hidden)."""
    interp = res.values.get("interpretation") or ""
    record = json.dumps(res.to_dict(), default=str)
    return (res.status.value in ("ok", "warning") and raw is not None and raw["values"].get("jn") is None
            and not [t for t in res.tables if "Johnson" in t.name or "Johnson" in (t.notes or "")]
            and not any(s in interp for s in JN_SENTENCES) and "Johnson" not in record
            and "moderator is between" not in record and "moderator is below" not in record
            and JN_TABLE not in (res.script or ""))


def _man01(ctx, w, ses, files, check) -> None:
    from ..analysis import teaching
    from ..analysis.models import ModelSpec
    from ..core.project import Project
    from ..export.exporters import export

    gauss = (ModelSpec("y", [("x1",), ("x2",), ("c",), ("h",), ("x1", "x2")], "gaussian"),
             teaching.PlotSpec(x="x1", group="x2"))
    binary = (ModelSpec("resp", [("g",), ("x",), ("g", "x")], "binomial"), teaching.PlotSpec(x="x", group="g"))
    ora = _jn_oracle(files["b1_teach_a.csv"])
    data = {n: _imp(files[n], TEACH_M if "teach" in n else ISO_M)
            for n in ("b1_teach_a.csv", "b2_iso_a.csv", "b2_iso_c.csv")}

    def draw(name, spec):
        res, art = teaching.run(ses, data[name], *spec)
        return res, ses.raw, art

    # the owner's sequence (Gaussian JN, then the binary draws on A and C), reverse order and a repeat, ONE worker
    seq = [("b1_teach_a.csv", gauss), ("b2_iso_a.csv", binary), ("b2_iso_c.csv", binary), ("b1_teach_a.csv", gauss),
           ("b2_iso_c.csv", binary), ("b2_iso_a.csv", binary)]
    got, kept = [], {}
    for name, spec in seq:
        res, raw, art = draw(name, spec)
        got.append(_own_jn(res, raw, ora) if spec is gauss else _no_jn(res, raw))
        kept.setdefault(name, (res, raw, art))
    check("F1.man01.jn_owner", "B3-MAN-01: Teaching Gaussian continuous moderator (b1_teach_a, y ~ x1 * x2 + c + h) has "
          "its OWN Johnson-Neyman interval (table, R payload and interpretation = an independent NumPy OLS + SciPy t JN, "
          "rel 1e-9); the binary categorical-moderator draws on b2_iso_a and b2_iso_c (resp ~ g * x) that follow in the "
          "SAME worker carry no JN value, table, sentence, typed payload or JN code; reverse order and repeats",
          [True] * len(seq), got, tol="rel 1e-9", kind="app+R",
          evidence=f"oracle bounds {ora[0]:.6g} / {ora[1]:.6g}; {ora[3]}")

    a = data["b1_teach_a.csv"]
    base, _dev = _next_request_objects(ses, a)
    after, readable = [], []
    for name, spec in (("b1_teach_a.csv", gauss), ("b1_teach_a.csv", gauss)):
        res, raw, _art = draw(name, spec)
        # ATA adapter compatibility: a read-only probe right after the request still sees its objects
        readable.append(w.run("sx_result <- exists(\"sx_d\", inherits = FALSE) && exists(\"sx_jn\", inherits = FALSE)")
                        .result is True)
        after.append(_next_request_objects(ses, a))
    leaked = sorted({o for objs, _d in after for o in objs} - set(base))
    check("F1.man01.env_clean", "B3-MAN-01: after Teaching requests (an eligible JN request included) the NEXT request "
          "starts from exactly the objects the data load created (no sx_jn / sx_fit / sx_tabs is inherited) and no open "
          "graphics device; right after a request its objects are still readable by a read-only probe (ATA capture)",
          (True, True, [], [True, True]), ("dat" in base and not {"sx_jn", "sx_fit", "sx_tabs"} & set(base),
                                           all(x == (base, 0) for x in after), leaked, readable), kind="app+R",
          evidence=f"{len(base)} objects")

    facts = []
    for name in ("b1_teach_a.csv", "b2_iso_a.csv"):
        res, raw, art = kept[name]
        proj = Project(data[name])
        proj.add_result(res, art)
        out = ctx.dir(f"teach_export_{name[:-4]}")
        shutil.rmtree(out, ignore_errors=True)
        out.mkdir(parents=True)
        paths = export(proj, [res.id], out, {"R"}, include_data=True)
        root = Path(paths[0]) if Path(paths[0]).is_dir() else Path(paths[0]).parent
        scripts = [s for s in root.rglob("*.R") if s.stem == s.parent.name]
        if len(scripts) != 1:
            raise RuntimeError(f"{name}: expected one exported script, found {scripts}")
        sp = scripts[0]
        r = ctx.run_r(sp.parent, sp.name, timeout=600)
        (ctx.work / "logs").mkdir(parents=True, exist_ok=True)
        (ctx.work / "logs" / f"F1_teach_{name[:-4]}.txt").write_text(
            f"exit {r.returncode}\n--- stdout\n{r.stdout}\n--- stderr\n{r.stderr}", encoding="utf-8")
        fp = sp.parent / f"result_{res.id}.json"
        fresh = json.loads(fp.read_text(encoding="utf-8")) if fp.is_file() else {"values": {}, "tables": []}
        facts.append((r.returncode, (fresh["values"].get("jn") is not None), _num_equal(fresh["values"], raw["values"]),
                      [t["name"] for t in fresh["tables"]] == [t["name"] for t in raw["tables"]],
                      _num_equal(fresh["tables"], raw["tables"])))
    check("F1.man01.fresh_equal", "B3-MAN-01: each result's exported teaching script (R bundle with data) run in a FRESH "
          "Rscript returns the same values and tables as the persistent session (rel 1e-9): JN present for the "
          "Gaussian b1_teach_a result, absent for the b2_iso_a binary result drawn after it",
          [(0, True, True, True, True), (0, False, True, True, True)], facts, tol="rel 1e-9", kind="script-R")


# ==== B3-MAN-02 ==========================================================================================================
MAN02 = [("F1.man02.spline_narrative", "B3-MAN-02: additive spline is not an interaction; basis terms not per unit"),
         ("F1.man02.ill_scaled_rrr", "B3-MAN-02 / §3: the ill-scaled RRR in prose uses the table format"),
         ("F1.man02.c23_results_line", "§3: the C23 interpretation names the largest adjusted residual")]


def _fit(ses, ds, key, roles, opts=None):
    from ..analysis.builders import BY_KEY
    from ..analysis.framework import run_analysis

    res, _ = run_analysis(ses, ds, BY_KEY[key], roles, opts or {})
    if res.status.value not in ("ok", "warning"):
        raise RuntimeError(f"{key} fit failed: {res.messages}")
    return res


def _man02(ctx, w, ses, files, check) -> None:
    from ..analysis.reporting import fmt_number

    d10 = _imp(files["b1_d10.csv"], D10_M)
    res = _fit(ses, d10, "lm", {"dependent": ["y"], "predictors": ["g"], "nonlinear": ["x"]}, {"nl_type": "spline"})
    text = res.values.get("interpretation") or ""
    basis = ["splines::ns(x, df = 2)1", "splines::ns(x, df = 2)2"]
    t = next(t for t in res.tables if t.name.startswith("Coefficients"))
    terms = [str(r[t.columns.index("term")]) for r in t.rows]
    seg = {b: text.split(f"{b}: ", 1)[1].split(");", 1)[0] if f"{b}: " in text else "" for b in basis}
    path = str(files["b1_d10.csv"]).replace("\\", "/")
    native = w.run("sx_result <- local({ d <- utils::read.csv(\"" + path + "\"); d$g <- factor(d$g)\n"
                   "f <- stats::lm(y ~ g + splines::ns(x, df = 2), data = d)\nunname(stats::coef(f)) })",
                   timeout=120).result                  # one local() expression: leaves nothing behind
    est = [float(r[1]) for r in t.rows]                   # column 1: the estimate (term, estimate, SE, ...)
    same = len(native) == len(est) and all(math.isclose(a, float(b), rel_tol=1e-12, abs_tol=1e-14)
                                           for a, b in zip(est, native))
    check("F1.man02.spline_narrative", "B3-MAN-02 (manual D10(1)): b1_d10 linear regression y ~ g + splines::ns(x, df = "
          "2) (additive): the interpretation makes no interaction claim, names the spline coefficients as the exception "
          "to a per-unit reading and calls each basis coefficient 'not an effect per unit of the predictor'; the "
          "coefficients equal a native lm() of the same file in R (rel 1e-12: the correction is narrative only)",
          (["(Intercept)", "g=b", "g=c"] + basis, False, True, [True, True], True),
          (terms, INTER in text, "the exceptions are the coefficients of splines::ns(x, df = 2)" in text,
           ["not an effect per unit of the predictor" in seg[b] for b in basis], same),
          tol="rel 1e-12", kind="app+R", evidence=text[:600])

    ill = _imp(files["b3_d03_ill.csv"], {"y": "nominal", "cost": "continuous", "rate": "continuous"})
    res = _fit(ses, ill, "multinom_reg", {"dependent": ["y"], "predictors": ["cost", "rate"]})
    t = next(t for t in res.tables if t.name.startswith("Coefficients"))
    rrr = [r[t.columns.index("RRR")] for r in t.rows if r[0] == "c" and r[1] == "rate"]
    text = res.values.get("interpretation") or ""
    shown = fmt_number(rrr[0]) if rrr else ""
    check("F1.man02.ill_scaled_rrr", "B3-MAN-02 / §3 (manual D03(1)): b3_d03_ill multinomial y ~ cost + rate: the "
          "interpretation states the relative risk ratio of rate (class c) with the result table's format 3.570e+45 and "
          "contains no run of 12 or more digits (beta.3 printed a 47-digit fixed-point number); stored RRR unchanged",
          ("3.570e+45", True, None, True), (shown, f"relative risk ratio {shown}" in text,
                                           (re.search(r"\d{12,}", text) or [None])[0], bool(rrr) and rrr[0] > 1e45),
          kind="app+R", evidence=text[:600])

    c23 = _imp(files["b3_c23_3x4.csv"], {"r": "nominal", "c": "nominal"})
    res = _fit(ses, c23, "assoc_table", {"row": ["r"], "col": ["c"]})
    text = res.values.get("interpretation") or ""
    m = re.search(r"Cell residuals: adjusted standardized Pearson residuals .*?largest in absolute value ([-0-9.]+) "
                  r"\(row (\w+), column (\w+);", text)
    check("F1.man02.c23_results_line", "§3 (manual C23): b3_c23_3x4 chi-square interpretation (the Results text shown "
          "under the result) has the line naming the largest adjusted standardized residual (2.644, row r1, column c1) "
          "and no 'small association' label for Cramer's V",
          (("2.644", "r1", "c1"), False), (m.groups() if m else None, "small association" in text), kind="app+R",
          evidence=text[:600])


# ==== B3-MAN-03 (real main window, Visualization Studio) =================================================================
MAN03 = [("F1.man03.no_rows_visible", "B3-MAN-03: the 20,001-row PRED-NO-ROWS refusal is visible, no worker request"),
         ("F1.man03.boundary_20000", "B3-MAN-03: 20,000 rows eligible, grid computed; over budget PRED-BUDGET"),
         ("F1.man03.default_grid_ends", "§3: default grid ends = observed min / max, no false extrapolation note")]


class _Ledger:
    """Every request that reaches an R worker (class-level wrap of RWorker.request, the single path of run()) with its
    script, and every prediction build; restored by close()."""

    def __init__(self):
        from ..rbridge.worker import RWorker
        from ..viz import predict as PR

        self.requests: list[tuple[str, str]] = []
        self.builds = 0
        self._req0, self._build0 = RWorker.__dict__["request"], PR.__dict__["build"]
        req0, build0 = self._req0, self._build0

        def request(w, cmd, args=None, *a, **k):
            self.requests.append((cmd, str((args or {}).get("script", ""))))
            return req0(w, cmd, args, *a, **k)

        def build(*a, **k):
            self.builds += 1
            return build0(*a, **k)
        RWorker.request = request
        PR.build = build

    def fits(self) -> list[str]:
        return [s for _, s in self.requests if FIT_CALL.search(s)]

    def close(self) -> None:
        from ..rbridge.worker import RWorker
        from ..viz import predict as PR

        RWorker.request = self._req0
        PR.build = self._build0


def _studio_state(page) -> dict[str, Any]:
    from PySide6.QtWidgets import QLabel

    n = getattr(page, "pred_note", None)          # the result-level label (absent before v1.4.0 final)
    return {"visible_ids": sorted({m for w in page.findChildren(QLabel) if w.isVisible()
                                   for m in re.findall(r"\[(PRED-[A-Z-]+)\]", w.text())}),
            "pred_note_visible": n is not None and n.isVisible(), "pred_note": n.text() if n is not None else "",
            "panels": [page.panel_combo.itemData(i) for i in range(page.panel_combo.count())],
            "grid_box_visible": page.grid_box.isVisible()}


def _man03(ctx, files, check) -> None:   # noqa: C901 - one linear GUI scenario
    from ..core.project import Project
    from ..viz import predict as PR
    from .cases_b1 import _Gui

    lines = files["b1_big.csv"].read_bytes().split(b"\n")
    p20 = ctx.dir("data_man03") / "b1_big_20000.csv"
    p20.write_bytes(b"\n".join(lines[:20_001]) + b"\n")
    g = _Gui(ctx)
    led = None
    try:
        app, st = g.app, g.st
        page = g.page("Visualization Studio")
        page.available = {"ggplot2": True, "flexplot": False}    # no versions request: every counted call is the Studio's

        def select(rid):
            page.mode.setCurrentIndex(page.mode.findData("result"))
            page.result_combo.setCurrentIndex(page.result_combo.findData(rid))
            app.processEvents()

        def drawn():
            gen0 = page.generation
            page.gen_btn.click()
            _wait(app, lambda: page.generation != gen0 and bool(page.last)
                  and page.last.get("folder") == page._workdir / f"g{page.generation}", 600, "the Studio drawing")

        # ---- 20,001 rows: refused, visible, nothing reaches R ------------------------------------------------------
        big = _imp(files["b1_big.csv"], BIG_M)
        st.set_project(Project(big))
        sess = st.r_session()
        spl = _fit(sess, big, "lm", {"dependent": ["y"], "predictors": ["g"], "nonlinear": ["x"]}, {"nl_type": "spline"})
        plain = _fit(sess, big, "lm", {"dependent": ["y"], "predictors": ["g", "x"]})
        el = PR.assess(spl)
        st.add_result(spl, {})
        st.add_result(plain, {})
        proj_a = st.project
        app.processEvents()
        led = _Ledger()
        select(spl.id)
        s_ref = _studio_state(page)
        shot = ctx.dir("screens") / "F1_man03_20001_refusal.png"
        page.window().grab().save(str(shot))
        select(plain.id)
        s_ok = _studio_state(page)
        select(spl.id)
        s_back = _studio_state(page)
        st.set_project(Project(_imp(files["b1_d10.csv"], D10_M)))
        app.processEvents()
        s_switch = _studio_state(page)
        st.set_project(proj_a)
        select(spl.id)
        s_a = _studio_state(page)
        n_sel, b_sel = len(led.requests), led.builds
        check("F1.man03.no_rows_visible", "B3-MAN-03 (manual D10(3)): b1_big (20,001 rows) y ~ g + ns(x) in the "
              "Visualization Studio of a real main window: selecting the result shows, at result level and visible, "
              "'not available' with the storage-limit reason and [PRED-NO-ROWS]; no grid panel, other stored panels "
              "kept; selecting an eligible result and a project switch clear it, back to the result shows it again; "
              "no worker request and no prediction build for any of this (nothing refitted)",
              ((False, "PRED-NO-ROWS"), (True, ["PRED-NO-ROWS"], True, True, False, True),
               (False, [], True), (True, ["PRED-NO-ROWS"]), (False, []), (True, ["PRED-NO-ROWS"]), (0, 0)),
              ((el.ok, el.capability),
               (s_ref["pred_note_visible"], s_ref["visible_ids"], "not available" in s_ref["pred_note"]
                and "storage limit" in s_ref["pred_note"], GRID not in s_ref["panels"], s_ref["grid_box_visible"],
                len(s_ref["panels"]) > 0),
               (s_ok["pred_note_visible"], s_ok["visible_ids"], GRID in s_ok["panels"]),
               (s_back["pred_note_visible"], s_back["visible_ids"]),
               (s_switch["pred_note_visible"], s_switch["visible_ids"]),
               (s_a["pred_note_visible"], s_a["visible_ids"]), (n_sel, b_sel)),
              kind="app+R", evidence=f"{s_ref['pred_note']}; screenshot {shot.name}")

        # ---- 20,000 rows: eligible; within budget computed from the stored basis; over budget refused before R -----
        led.close()
        led = None
        d20 = _imp(p20, BIG_M)
        st.set_project(Project(d20))
        sess = st.r_session()
        r20 = _fit(sess, d20, "lm", {"dependent": ["y"], "predictors": ["g"], "nonlinear": ["x"]}, {"nl_type": "spline"})
        st.add_result(r20, {})
        app.processEvents()
        led = _Ledger()
        select(r20.id)
        s20 = _studio_state(page)
        page.panel_combo.setCurrentIndex(page.panel_combo.findData(GRID))
        page.grid_focal.setCurrentIndex(page.grid_focal.findData(d20.var("x").alias))
        page.grid_target.setCurrentIndex(page.grid_target.findData("average"))
        page.grid_values.setText("-1, 0, 1")              # 20,000 x 3 values x 3 (slopes) = 180,000 <= 200,000
        app.processEvents()
        drawn()
        pay = page.last["payload"]
        ok_grid = (pay.plot_type, page.last["problems"], led.builds, led.fits())
        n0 = len(led.requests)
        page.grid_values.setText("-1, 0, 1, 2")          # 240,000 > 200,000
        page.tabs.setCurrentIndex(page.tabs.indexOf(page.code))
        page.gen_btn.click()
        _wait(app, lambda: "PRED-BUDGET" in page.status.text(), 120, "the PRED-BUDGET status")
        check("F1.man03.boundary_20000", "B3-MAN-03: the first 20,000 rows of b1_big (the boundary): eligible, no refusal "
              "shown, grid offered; a standardized grid of 3 values (180,000 row predictions) is computed from the stored "
              "basis (1 prediction build, no fitting script); 4 values (240,000 > 200,000) are refused PRED-BUDGET "
              "before R (no worker request), the reason visible while the R code tab is shown",
              (20_000, False, [], True, ("fitted_prediction_grid", [[]], 1, []), (0, True, True)),
              (r20.n_used, s20["pred_note_visible"], s20["visible_ids"], GRID in s20["panels"], ok_grid,
               (len(led.requests) - n0, page.status.isVisible(), "200,000" in page.status.text())),
              kind="app+R", evidence=page.status.text()[:300])
        led.close()
        led = None

        # ---- default grid ends (spline lm and ordinal clm on b1_d10) ----------------------------------------------
        d10 = _imp(files["b1_d10.csv"], D10_M)
        st.set_project(Project(d10))
        sess = st.r_session()
        fits = [_fit(sess, d10, "lm", {"dependent": ["y"], "predictors": ["g"], "nonlinear": ["x"]},
                     {"nl_type": "spline"}),
                _fit(sess, d10, "ordinal_reg", {"dependent": ["o"], "predictors": ["x", "g"]})]
        for r in fits:
            st.add_result(r, {})
        app.processEvents()
        xa = d10.var("x").alias
        facts = []
        for r in fits:
            obs = PR.observed_values(r, xa)
            lo, hi = min(obs), max(obs)
            select(r.id)
            page.panel_combo.setCurrentIndex(page.panel_combo.findData(GRID))
            page.grid_focal.setCurrentIndex(page.grid_focal.findData(xa))
            page.grid_target.setCurrentIndex(page.grid_target.findData("average"))
            page.grid_values.setText("")
            app.processEvents()
            drawn()
            notes = [n for n in page.last["payload"].notes if "outside the observed range" in n]
            vals = page.grid_spec().values
            default = ((lo, hi), page.last["problems"], notes, (vals[0], vals[-1]), all(lo <= v <= hi for v in vals))
            page.grid_to.setValue(3.5)
            app.processEvents()
            drawn()
            far = [n for n in page.last["payload"].notes if "outside the observed range" in n]
            facts.append((default, (page.grid_spec().values[-1], len(far), bool(far) and "-3.0948 to 2.7104" in far[0])))
        want = (((-3.0948, 2.7104), [[]], [], (-3.0948, 2.7104), True), (3.5, 1, True))
        check("F1.man03.default_grid_ends", "§3 (manual D10(1) endpoint warning): b1_d10 spline lm and ordinal clm, "
              "standardized default grid over x drawn in the Studio: its first / last values are exactly the observed "
              "min / max (-3.0948 / 2.7104) and no 'outside the observed range' note appears; a requested end of 3.5 is "
              "kept as requested (not clamped) and gives exactly one genuine note naming the observed range",
              [want, want], facts, kind="app+R")
    finally:
        if led is not None:
            led.close()
        g.close()


# ==== B3-MAN-04 ==========================================================================================================
MAN04_GUI = [("F1.man04.panel_replay_16k", "B3-MAN-04: 16k Gaussian B = 1 panel export replays green both ways"),
             ("F1.man04.draw_identity", "B3-MAN-04: the draw summary names its last coefficient record"),
             ("F1.man04.tamper_draw_coefficient", "B3-MAN-04: the beta.3 draw identity put back fails its check")]
MAN04_R = [("F1.man04.multinomial_not_applicable", "B3-MAN-04: multinomial coefficient estimands NOT APPLICABLE"),
           ("F1.man04.labels_alias_free", "§3: numeric-looking and ':' levels get alias-free labels")]


def _man04_gui(ctx, files, check) -> None:
    from ..discovery import validate as V
    from .cases_b1 import _panel_validate_export

    d = _imp(files["b1_replay.csv"], {"y": "continuous", "x1": "continuous", "x2": "continuous"})
    run = _search(ctx, d, "replay16k", candidates=["x1"], max_predictors=1)
    dest = ctx.dir("val_export_16k")
    shutil.rmtree(dest, ignore_errors=True)
    dest.mkdir(parents=True)
    v = _panel_validate_export(ctx, d, run, dest)
    tree = sorted(p.relative_to(dest).as_posix() for p in dest.rglob("*"))
    bundle = next(p.parent for p in dest.rglob("bundle_inventory.json"))
    inv = json.loads((bundle / "bundle_inventory.json").read_text(encoding="utf-8"))
    rs, cs, bs, os_, ts = _replay(ctx, bundle, "16k_source", "source")
    rd, cd, bd, od, td = _replay(ctx, bundle, "16k_direct", "direct")
    budget = sorted(c for c in _passed(cd) if c.startswith("fit budget:"))
    check("F1.man04.panel_replay_16k", "B3-MAN-04 (manual RP1): b1_replay (16,000 rows), Gaussian search main|x1, "
          "bootstrap B = 1 validated (Run clicked) and exported with data (Export button, consent Yes) through the REAL "
          "Validation panel; the bundle's own validation_reproduce.R run directly (Rscript) and through source(): both "
          "exit 0 with zero FAIL, byte-identical check files, both fit-budget checks and `bootstrap draws: coefficient` "
          "PASS; data included by consent; no `.incomplete` folder left",
          ("complete", 16_000, (0, 0), ([], []), True, 2, True, True, []),
          (v["status"], int(v["bootstrap"][0]["n"]) if v.get("bootstrap") else None, (rd, rs),
           (_fails(cd), _fails(cs)), bool(bd) and bd == bs, len(budget), FAIL_COEF in _passed(cd),
           bool(inv.get("data_included")) and (bundle / "validation_reproduce_data.csv").is_file(),
           [t for t in tree if ".incomplete" in t]),
          kind="script-R", evidence=json.dumps({"direct_s": round(td, 2), "source_s": round(ts, 2), "checks": len(cd),
                                                "bundle": bundle.name}))

    b_rows = _read_csv(bundle / "bootstrap_results.csv")
    c_rows = _read_csv(bundle / "bootstrap_coefficients.csv")
    alias = d.var("x1").alias
    last = {r["b"]: r for r in c_rows}                     # the last coefficient record of each draw
    fitted = [r for r in b_rows if r["status"] == "fitted"]
    probe = getattr(V, "coefficient_identity_problems", None)      # the record's own identity check (v1.4.0 final)
    identity = probe(v["bootstrap"], v["coefs"]) if probe else ["the application has no coefficient identity check"]
    check("F1.man04.draw_identity", "B3-MAN-04: the stored record and bootstrap_results.csv name the draw by the "
          "canonical design name of its LAST coefficient record (x1's alias, with the same estimate) and carry the "
          "display label separately ('x1'); the record's identity check finds no problem",
          (1, [(alias, "x1")], [True], []),
          (len(fitted), [(r["coefficient"], r.get("coefficient_label")) for r in fitted],
           [(r["coefficient"], r["estimate"]) == (last[r["b"]]["coefficient"], last[r["b"]]["estimate"])
            for r in fitted if r["b"] in last], identity),
          kind="app+R")

    def beta3(dst: Path) -> None:
        rows = _read_csv(dst / "bootstrap_results.csv")
        for r in rows:
            r["coefficient"] = r["coefficient_label"]
        _write_csv(dst / "bootstrap_results.csv", rows)
    rt, ct, _b, _o, _t = _replay(ctx, bundle, "16k_tamper", "direct", tamper=beta3)
    check("F1.man04.tamper_draw_coefficient", "B3-MAN-04 adverse: the same bundle with the beta.3 defect put back "
          "(bootstrap_results.csv coefficient = its display label) fails: exit 1 and `bootstrap draws: coefficient` "
          "FAIL", (True, True), (rt != 0, FAIL_COEF in _fails(ct)), kind="script-R",
          evidence="; ".join(_fails(ct)[:6]))


def _man04_r(ctx, ses, files, check) -> None:
    from ..discovery import validate as V

    mn = _imp(files["b2_val.csv"], {"y": "nominal", "yb": "nominal", "x": "continuous", "g": "nominal",
                                    "z": "continuous"})
    run = _search(ctx, mn, "mn", family="multinomial", candidates=["x", "g"], max_predictors=2)
    v = _validate(ses, mn, run, B=2, seed=4, modes=["holdout", "bootstrap"])
    folder = _export_val(ctx, v, mn, run, "mn")
    names = {p.name for p in folder.iterdir()}
    rc, rows, _b, out, _t = _replay(ctx, folder, "mn_direct", "direct")
    na = sorted({r["status"] for r in rows if r["check"].startswith("bootstrap coefficient estimands: UNAVAILABLE")})
    check("F1.man04.multinomial_not_applicable", "B3-MAN-04 negative control (manual RP2): b2_val multinomial search "
          "(x, g), holdout + bootstrap B = 2: the record says coefficient estimands unavailable with no coefficient "
          "rows or draw identities, the export has no coefficient / estimand files, and the fresh Rscript replay exits "
          "0 with zero FAIL, the UNAVAILABLE line NOT APPLICABLE (never PASS) and every performance check PASS",
          ("complete", "unavailable", [], True, False, 0, [], ["NOT APPLICABLE"], True),
          (v["status"], (v.get("coefficient_estimands") or {}).get("status"), v.get("coefs"),
           all(b.get("coefficient", "") == "" and b.get("coefficient_label", "") == "" for b in v["bootstrap"]),
           bool({"bootstrap_coefficients.csv", "bootstrap_estimands.csv"} & names), rc, _fails(rows), na,
           bool(rows) and all(r["status"] == "PASS" for r in rows if r["check"].startswith("performance"))),
          kind="script-R")

    lab = _imp(files["f1_labels.csv"], LAB_M)
    run = _search(ctx, lab, "labels", candidates=["x", "g", "h"], min_predictors=3, max_predictors=3)
    v = _validate(ses, lab, run, B=3, seed=21)
    al = {x.display_name: x.alias for x in lab.variables.values()}
    labels = {c["coefficient"]: c.get("coefficient_label") for c in v.get("coefs", [])}
    want = {al["x"]: "x", f"{al['g']}2": "g [2]", f"{al['g']}3": "g [3]", f"{al['h']}10:00": "h [10:00]",
            f"{al['h']}11:00": "h [11:00]"}
    shown = "\n".join(" ".join(str(c) for c in cols) + "\n" + "\n".join(" ".join(str(x) for x in r) for r in rows_)
                      for _, cols, rows_, _ in V.tables(v))
    folder = _export_val(ctx, v, lab, run, "labels")
    rc, rows, _b, _o, _t = _replay(ctx, folder, "labels_direct", "direct")
    check("F1.man04.labels_alias_free", "§3 + B3-MAN-04: Gaussian y ~ x + g + h with numeric-looking levels (g 1 / 2 / "
          "3) and digit-leading levels containing ':' (h 09:00 / 10:00 / 11:00): canonical identities are the design "
          "names, labels read 'g [2]', 'h [10:00]' (never an internal alias v0nn or a split at ':'); the validation "
          "tables show no alias; the export replays in a fresh Rscript with exit 0, zero FAIL and the label checks PASS",
          ("complete", want, [], 0, [], True),
          (v["status"], labels, ALIAS_RE.findall(shown), rc, _fails(rows),
           {"bootstrap draws: coefficient_label", "bootstrap coefficients: coefficient_label"} <= _passed(rows)),
          kind="script-R", evidence=json.dumps(labels))
