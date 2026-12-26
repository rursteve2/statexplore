"""Acceptance case B1 (SX-ACC-1.4.0b1-1): the pre-beta corrections of the final pre-beta directive (Final Rev2) after
v1.4.0-alpha.7, positive and negative, on SYNTHETIC data the case generates deterministically (bytes pinned in
`contract.GENERATED_FIXTURES`, check B1.fixtures), real R fits through the application's own code and independent values
computed here (Python / NumPy / SciPy written in the kit, or base R / ordinal / numDeriv refits written in the kit: kind
"oracle-R").

  EXT-A7-03  Teaching Studio on a REAL MainWindow in the application's own Qt (offscreen during the kit run): project A
             and project B have the same schema and B's outcome is A's + 100 exactly (written decimals). Same-project
             positive control (draw, View Code, Save graph, Add to comparison set); a real `set_project` A -> B clears
             the graph / report / code / save and guards every action whatever the button state (an old output pair put
             back is refused), nothing is fitted; Add to comparison set in B carries none of A's model origin; a held A
             completion delivered after the switch is dropped (not shown, recorded nowhere) and its late error is not
             shown; an explicit Draw in B gives B's exact numbers (independent OLS of B's file, intercept + 100, same
             interaction, different image) without changing either dataset.
  EXT-A7-03  isolation audit on two other pages of the same window (Exploratory Data Analysis, Model Comparison): a real
             A fit completed after the switch is not shown and not recorded in A or B (stale note); an explicit B
             request is shown, recorded in B and computed on B's data (EDA: mean = A's + 100 = the file's mean).
  EXT-A7-01  adverse held values (NaN, +-Inf, Boolean, None, text, unknown category), confidence levels and moderator
             mode / backend / format / axes refused with TeachingInputError before any code; typed nan / inf / 1e999 in
             the real held-value widget + Draw: no worker, controlled "Not drawn" message, results unchanged; valid
             controls draw with the typed 1.5 and category q, predictions and 95% CI = independent OLS.
  EXT-A7-02  Teaching Example Finder: neutral / negated / missing / unknown messages not flagged and a neutral project
             lists nothing (also through the real Finder button); positive messages and a real unequal-variance ANOVA
             (saved structured diagnostic) are listed with their source identity.
  42A-02     GLMM / CLMM / MMRM (workflow A and a workflow B pool comparing an mmrm structure) / survey-declared AMD
             validation refused with their stable capability ids and the deferral text, nothing sent to R, nothing
             stored; an eligible Gaussian search still validates (complete, verified roster).
  42A-03     spline lm: standardized means and their contrast = mean(predict()) of an independent refit, delta SEs from
             the refit's own design; conditional and standardized slopes = numDeriv on the refit's predict(); clm
             standardized class contrast = averaged predict(type = 'prob') differences of an independent clm refit;
             a real fit over 20,001 analysed rows refused PRED-NO-ROWS for every target before R (no hidden fit).
  A7-P01     a moderate exported validation bundle (16,000-row bootstrap draw manifest) with the launcher: a direct
             `Rscript validation_reproduce.R` run completes with the identical check roster (bytes) and stdout as
             `source()`, within a time bound relative to source(); the launcher is inert under source() from a wrapper.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import random
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

from .cases_a7 import _close, _err, _guarded, _imp, _oracle, _sha, _wait

SEED = 20261209
CHECK_IDS = ["B1.fixtures",
             "B1.teach.same_project", "B1.teach.switch_clears", "B1.teach.comparison_add", "B1.teach.delayed_dropped",
             "B1.teach.b_draw_exact",
             "B1.iso.eda_late", "B1.iso.comparison_late",
             "B1.teach.input_refused", "B1.teach.input_valid",
             "B1.finder.neutral", "B1.finder.positive",
             "B1.val.deferred_refused", "B1.val.eligible",
             "B1.d10.standardized", "B1.d10.slope", "B1.d10.class_contrast", "B1.d10.no_rows_refused",
             "B1.replay.direct_vs_source", "B1.replay.time_bound", "B1.replay.launcher_inert"]
MEASURE_IDS = ["B1.replay_direct_s", "B1.replay_source_s"]
SHIFT_UNITS = 1_000_000            # +100 in ten-thousandths: B's outcome is A's + 100 exactly in the written decimals
REPLAY_ROWS = 16_000
BIG_ROWS = 20_001                  # one row above plots.MAX_POINTS (the analysed rows are not stored above 20,000)


# ---- deterministic synthetic data (random.Random with a string seed: stable across Python versions) -----------------------
def _dec(k: int) -> str:
    """k ten-thousandths as exact decimal text (integer arithmetic: no binary rounding in the written file)."""
    s = "-" if k < 0 else ""
    return f"{s}{abs(k) // 10000}.{abs(k) % 10000:04d}"


def _q(v: float) -> int:
    return int(round(v * 10000))


def _teach(shift: int):
    def gen(r: random.Random) -> list[str]:
        """90 rows: y ~ x1 * x2 + c + h (the owner's Teaching Studio walkthrough shape); B = A with y + 100."""
        out = ["x1,x2,c,h,y"]
        for _ in range(90):
            x1, x2, c = _q(r.gauss(0, 1)), _q(r.gauss(1, 2)), _q(r.gauss(0, 1))
            h = r.choice("pqr")
            y = 10 + 0.5 * x1 / 1e4 + 0.3 * x2 / 1e4 - 0.02 * (x1 / 1e4) * (x2 / 1e4) + 0.4 * c / 1e4 \
                + (0.8 if h == "q" else 0.0) + r.gauss(0, 1)
            out.append(f"{_dec(x1)},{_dec(x2)},{_dec(c)},{h},{_dec(_q(y) + shift)}")
        return out
    return gen


def _anova(r: random.Random) -> list[str]:
    """120 rows, 3 groups: y_eq equal variances, y_un the third group's SD x 8 (a real unequal-variance ANOVA)."""
    out = ["g,y_eq,y_un"]
    for i in range(120):
        g = "abc"[i // 40]
        out.append(f"{g},{_dec(_q(r.gauss(0, 1)))},{_dec(_q(r.gauss(0, 1) * (8.0 if g == 'c' else 1.0)))}")
    return out


def _long(r: random.Random) -> list[str]:
    """12 clusters x 5 participants x 4 occasions: Gaussian Y, binary YB, 3-category YO (the 42A-02 searches)."""
    out = ["SCHOOL,ID,TIME,GROUP,X,Y,YB,YO"]
    pid = 0
    for c in range(12):
        uc = r.gauss(0, 0.5)
        for _ in range(5):
            pid += 1
            g, x, u = pid % 2, _q(r.gauss(0, 1)), r.gauss(0, 0.8)
            for t in range(4):
                eta = -0.3 + 0.4 * g + 0.3 * x / 1e4 + 0.2 * t + u + uc
                yb = int(r.random() < 1 / (1 + math.exp(-eta)))
                uu = r.random()
                lat = eta + math.log(uu / (1 - uu))
                yo = 1 + (lat > -0.5) + (lat > 1.0)
                out.append(f"{c + 1},{pid},{t},{g},{_dec(x)},{_dec(_q(10 + eta + r.gauss(0, 0.7)))},{yb},{yo}")
    return out


def _d10(r: random.Random) -> list[str]:
    """240 rows: a curved Gaussian y in x (spline), a factor g and a 3-category ordinal o."""
    out = ["x,g,y,o"]
    for _ in range(240):
        x, g = _q(r.gauss(0, 1)), r.choice("abc")
        y = math.sin(1.4 * x / 1e4) + 0.5 * (g == "b") + r.gauss(0, 0.6)
        uu = r.random()
        lat = 0.9 * x / 1e4 + 0.7 * (g == "c") + math.log(uu / (1 - uu))
        out.append(f"{_dec(x)},{g},{_dec(_q(y))},{1 + (lat > -0.4) + (lat > 1.1)}")
    return out


def _big(r: random.Random) -> list[str]:
    out = ["x,g,y"]
    for _ in range(BIG_ROWS):
        x, g = _q(r.gauss(0, 1)), r.choice("ab")
        out.append(f"{_dec(x)},{g},{_dec(_q(math.sin(x / 1e4) + 0.3 * (g == 'b') + r.gauss(0, 0.5)))}")
    return out


def _replay(r: random.Random) -> list[str]:
    out = ["y,x1,x2"]
    for _ in range(REPLAY_ROWS):
        x1, x2 = _q(r.gauss(0, 1)), _q(r.gauss(0, 1))
        out.append(f"{_dec(_q(1 + x1 / 1e4 + 0.5 * (x1 / 1e4) * (x2 / 1e4) + r.gauss(0, 1)))},{_dec(x1)},{_dec(x2)}")
    return out


GENERATORS = {"b1_teach_a.csv": _teach(0), "b1_teach_b.csv": _teach(SHIFT_UNITS), "b1_anova.csv": _anova,
              "b1_long.csv": _long, "b1_d10.csv": _d10, "b1_big.csv": _big, "b1_replay.csv": _replay}
# B's file is generated from the SAME random stream as A's (seed of A's name): only the outcome differs, by exactly +100
_STREAM = {"b1_teach_b.csv": "b1_teach_a.csv"}


def write_fixtures(folder: Path) -> dict[str, Path]:
    folder.mkdir(parents=True, exist_ok=True)
    out = {}
    for name, fn in GENERATORS.items():
        p = folder / name
        p.write_bytes(("\n".join(fn(random.Random(f"{SEED}:{_STREAM.get(name, name)}"))) + "\n").encode("ascii"))
        out[name] = p
    return out


TEACH_MEASURES = {"x1": "continuous", "x2": "continuous", "c": "continuous", "h": "nominal", "y": "continuous"}


def _csv_rows(path: Path) -> tuple[list[str], list[list[str]]]:
    lines = Path(path).read_text(encoding="ascii").splitlines()
    return lines[0].split(","), [ln.split(",") for ln in lines[1:]]


def _ols(path: Path, cols: list, x_rows: list[list[float]] | None = None, level: float = 0.95):
    """Independent OLS of y on the given design columns of the CSV (NumPy; no application code). cols: callables of
    a row dict -> value. Returns (beta, predict(rows) -> (fit, lo, hi))."""
    import numpy as np
    import scipy.stats as sst

    head, rows = _csv_rows(path)
    recs = [dict(zip(head, r)) for r in rows]
    X = np.array([[1.0] + [float(f(d)) for f in cols] for d in recs])
    y = np.array([float(d["y"]) for d in recs])
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    res = y - X @ beta
    dfr = len(y) - X.shape[1]
    s2 = float(res @ res) / dfr
    XtXi = np.linalg.inv(X.T @ X)
    q = float(sst.t.ppf(1 - (1 - level) / 2, dfr))

    def predict(rows_: list[dict]):
        G = np.array([[1.0] + [float(f(d)) for f in cols] for d in rows_])
        fit = G @ beta
        se = np.sqrt(np.einsum("ij,jk,ik->i", G, XtXi, G) * s2)
        return fit, fit - q * se, fit + q * se
    return beta, predict, recs


def fixtures(ctx) -> dict[str, Path]:
    from . import contract

    files = write_fixtures(ctx.dir("data"))
    ctx.check("B1.fixtures", "generated synthetic fixtures equal the pinned SHA-256 (B = A with the outcome + 100)",
              {n: contract.GENERATED_FIXTURES[n] for n in GENERATORS}, {n: _sha(p) for n, p in files.items()})
    return files


def fitter(ses):
    """fit(key, roles, opts, d): a real analysis through the application's run_analysis (status ok / warning)."""
    from ..analysis.builders import BY_KEY
    from ..analysis.framework import run_analysis

    def fit(key, roles, opts=None, d=None):
        res, _ = run_analysis(ses, d, BY_KEY[key], roles, opts or {})
        if res.status.value not in ("ok", "warning"):
            raise RuntimeError(f"{key} fit failed: {res.messages}")
        return res
    return fit


def case_b1(ctx) -> None:
    """The pre-beta corrections (see the module text)."""
    from ..analysis.session import RSession

    files = fixtures(ctx)
    w = ctx.worker()
    try:
        ses = RSession(w, ctx.dir("session"))
        fit = fitter(ses)
        _gui(ctx, files, fit)
        _validation(ctx, ses, files)
        _d10(ctx, w, fit, files)
        _replay(ctx, w, files)
    finally:
        w.stop()


# ---- EXT-A7-03 / EXT-A7-01 / EXT-A7-02 on a real main window ---------------------------------------------------------------
TEACH_CHECKS = [
    ("B1.teach.same_project", "EXT-A7-03 positive control: draw, View Code, Save graph, Add to set in the same project"),
    ("B1.teach.switch_clears", "EXT-A7-03: set_project A -> B clears and guards the Teaching Studio output"),
    ("B1.teach.comparison_add", "EXT-A7-03: Add to comparison set in B carries none of A's model origin"),
    ("B1.teach.delayed_dropped", "EXT-A7-03: a delayed A completion / error after the switch is dropped"),
    ("B1.teach.b_draw_exact", "EXT-A7-03: an explicit Draw in B gives B's exact numbers"),
]
ISO_CHECKS = [("B1.iso.eda_late", "EXT-A7-03 audit: EDA late A completion not shown / recorded"),
              ("B1.iso.comparison_late", "EXT-A7-03 audit: Model Comparison late A completion not shown / recorded")]
INPUT_CHECKS = [("B1.teach.input_refused", "EXT-A7-01: adverse Teaching Studio inputs refused before any worker"),
                ("B1.teach.input_valid", "EXT-A7-01: valid held values draw the exact model predictions")]
FINDER_CHECKS = [("B1.finder.neutral", "EXT-A7-02: neutral / negated messages are not flagged"),
                 ("B1.finder.positive", "EXT-A7-02: positive messages / saved diagnostics are flagged")]


class _Gui:
    """One real MainWindow with an isolated profile; modal dialogs answered by the kit (a modal dialog would block an
    unattended run): QMessageBox (recorded), QFileDialog.getSaveFileName (a path of the run) and CodeDialog.exec
    (records what the dialog would show)."""

    def __init__(self, ctx):
        from ..core import profile

        if not os.environ.get("QT_QPA_PLATFORM"):
            from PySide6.QtWidgets import QApplication

            if QApplication.instance() is None:
                os.environ["QT_QPA_PLATFORM"] = "offscreen"
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox

        from ..gui.main_window import MainWindow
        from ..gui.pages import eda as EDA
        from ..gui.state import AppState

        self.app = QApplication.instance() or QApplication([])
        self.old_profile = os.environ.get(profile.PROFILE_ENV)
        profile.set_profile_dir(ctx.dir("gui_profile"))
        self.boxes: list[tuple[str, str]] = []
        self.codes: list = []
        self.save_to: list[Path] = []
        self._saved = {k: QMessageBox.__dict__.get(k) for k in ("information", "warning", "question", "critical")}
        self._fd = QFileDialog.__dict__.get("getSaveFileName")
        self._exec = EDA.CodeDialog.__dict__.get("exec")

        def box(kind):
            def f(parent, title, text, *a, **k):
                self.boxes.append((kind, str(text)))
                return QMessageBox.Yes if kind == "question" else QMessageBox.Ok
            return staticmethod(f)
        for k in self._saved:
            setattr(QMessageBox, k, box(k))
        QFileDialog.getSaveFileName = staticmethod(
            lambda *a, **k: (str(self.save_to.pop(0)), "*.png") if self.save_to else ("", ""))
        EDA.CodeDialog.exec = lambda dlg: self.codes.append((dlg.result, dict(dlg.scripts))) or 0
        self.w = MainWindow(AppState())
        self.w.resize(1536, 864)
        self.w.show()
        QTest.qWaitForWindowExposed(self.w, 5000)
        self.st = self.w.state
        self.runs: list[str] = []
        self._orig_run_r = self.st.run_r

        def counting(fn, done, err, **kw):         # kw: run_r's options (cancel, keep_on_cancel), forwarded
            self.runs.append("run")
            return self._orig_run_r(fn, done, err, **kw)
        self.st.run_r = counting

    def page(self, name: str):
        from ..gui.main_window import SECTIONS

        self.w.sidebar.setCurrentRow(SECTIONS.index(name))
        self.app.processEvents()
        return self.w.pages[name]

    def idle(self, timeout: float = 300) -> None:
        _wait(self.app, lambda: self.st._busy == 0, timeout, "the R worker")
        self.app.processEvents()

    def close(self) -> None:
        from PySide6.QtWidgets import QFileDialog, QMessageBox

        from ..core import profile
        from ..gui.pages import eda as EDA

        try:
            self.idle(120)
        except Exception:       # noqa: BLE001 - cleanup only
            pass
        try:
            del self.st.run_r
        except AttributeError:
            pass
        try:
            self.st.dirty = False
            self.w.pages["Visualization Studio"].cleanup()
            self.st.shutdown_r()
            self.w.close()
            self.w.deleteLater()
        except Exception:       # noqa: BLE001 - cleanup only
            pass
        for k, v in self._saved.items():
            if v is not None:
                setattr(QMessageBox, k, v)
            else:
                try:
                    delattr(QMessageBox, k)
                except AttributeError:
                    pass
        for cls, name, v in ((QFileDialog, "getSaveFileName", self._fd), (EDA.CodeDialog, "exec", self._exec)):
            if v is not None:
                setattr(cls, name, v)
            else:
                try:
                    delattr(cls, name)
                except AttributeError:
                    pass
        self.app.processEvents()
        if self.old_profile is None:
            os.environ.pop(profile.PROFILE_ENV, None)
        else:
            os.environ[profile.PROFILE_ENV] = self.old_profile


def _gui(ctx, files, fit) -> None:
    from ..core.project import Project

    ids = [c for c, _ in TEACH_CHECKS + ISO_CHECKS + INPUT_CHECKS + FINDER_CHECKS]
    g = None
    try:
        g = _Gui(ctx)
        A = Project(_imp(files["b1_teach_a.csv"], TEACH_MEASURES))
        B = Project(_imp(files["b1_teach_b.csv"], TEACH_MEASURES))
        _guarded(ctx, TEACH_CHECKS, lambda check: _teach_steps(ctx, g, files, A, B, check))
        _guarded(ctx, ISO_CHECKS, lambda check: _iso_steps(ctx, g, files, check))
        _guarded(ctx, INPUT_CHECKS, lambda check: _input_steps(ctx, g, files, check))
        _guarded(ctx, FINDER_CHECKS, lambda check: _finder_steps(ctx, g, files, fit, check))
    except Exception as e:      # noqa: BLE001 - the window could not be built: every GUI check fails with the reason
        done = {r["check_id"] for r in ctx.rows}
        for cid in ids:
            if cid not in done:
                ctx.check(cid, "the GUI step completed", "completed", f"{type(e).__name__}: {e}", ok=False)
    finally:
        if g is not None:
            g.close()


def _tab(res, name):
    t = next(t for t in res.tables if t.name.startswith(name))
    return t.columns, t.rows


def _col(res, name, col):
    cols, rows = _tab(res, name)
    i = cols.index(col)
    return [r[i] for r in rows]


def _shown_teaching(page) -> dict[str, Any]:
    """What the Teaching Studio shows and offers now."""
    text = page.output.toPlainText()
    return {"current": page.current is not None, "code_enabled": page.code_btn.isEnabled(),
            "save_enabled": page.save_btn.isEnabled(), "image": "<img" in page.output.toHtml(),
            "report": any(s in text for s in ("Interpretation", "Interaction test", "Plotted predictions"))}


NOTHING_SHOWN = {"current": False, "code_enabled": False, "save_enabled": False, "image": False, "report": False}


def _draw_click(g, page, timeout: float = 300):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    _wait(g.app, page.draw_btn.isEnabled, 60, "the Draw button")
    QTest.mouseClick(page.draw_btn, Qt.LeftButton)
    g.app.processEvents()
    _wait(g.app, lambda: page.current is not None or "color:#c62828" in page.output.toHtml(), timeout, "the drawing")
    g.idle()
    if page.current is None:
        raise RuntimeError("the drawing failed: " + page.output.toPlainText()[:500])
    return page.current


def _teach_steps(ctx, g, files, A, B, check) -> None:   # noqa: C901 - one linear GUI scenario
    import numpy as np
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    from ..analysis.models import ModelSpec

    page = g.page("Teaching Studio")
    raw = lambda p: hashlib.sha256(p.dataset.analysis_frame(list(p.dataset.variables)).to_csv().encode()).hexdigest()  # noqa: E731
    ha, hb = raw(A), raw(B)
    origin = ModelSpec("y", [("x1", "x2")], "gaussian", label="from search", source="search b1-origin",
                       selected_from=12)
    g.st.set_project(A)
    g.st.show_in_teaching.emit(origin)                       # the real signal of the Comparison / Discovery route
    g.app.processEvents()
    res_a, art_a = _draw_click(g, page)
    shown_a = _shown_teaching(page)
    QTest.mouseClick(page.code_btn, Qt.LeftButton)
    code_a = g.codes[-1] if g.codes else (None, {})
    out_a = ctx.dir("teach") / "a.png"
    g.save_to.append(out_a)
    QTest.mouseClick(page.save_btn, Qt.LeftButton)
    g.app.processEvents()
    key = res_a.plots[0] if res_a.plots else ""
    QTest.mouseClick(page.add_btn, Qt.LeftButton)
    g.app.processEvents()
    a_models = [(m.source, m.selected_from) for m in A.models]
    check("B1.teach.same_project", "EXT-A7-03 positive control (project A, real MainWindow, real Draw click): the drawing "
          "is shown with its report; View Code opens A's own result whose script names A's file; Save graph writes A's "
          "PNG bytes; Add to comparison set adds the model with its origin to A",
          ({"current": True, "code_enabled": True, "save_enabled": True, "image": True, "report": True}, True, True,
           True, [res_a.id], [("search b1-origin", 12)]),
          (shown_a, code_a[0] is res_a, any('"b1_teach_a.csv"' in s for s in code_a[1].values()),
           out_a.is_file() and bool(key) and out_a.read_bytes() == art_a.get(key), [r.id for r in A.results], a_models),
          kind="app+R", evidence=f"result {res_a.id}; png sha256 {hashlib.sha256(art_a.get(key, b'')).hexdigest()}")

    # --- real project switch A -> B (same schema, y + 100)
    old = (page.current, page._current_ctx)
    n_runs, n_codes = len(g.runs), len(g.codes)
    g.st.set_project(B)
    g.app.processEvents()
    after = _shown_teaching(page)
    note = page.output.toPlainText()
    for b in (page.code_btn, page.save_btn):                # forced enabled: the actions are guarded themselves
        b.setEnabled(True)
    stale_png = ctx.dir("teach") / "stale.png"
    g.save_to[:] = [stale_png, stale_png]
    QTest.mouseClick(page.code_btn, Qt.LeftButton)
    QTest.mouseClick(page.save_btn, Qt.LeftButton)
    page._view_code()
    page._save_graph()
    page.current, page._current_ctx = old                   # an old output pair put back by mistake
    page._view_code()
    reinjected = page.current is None
    g.save_to.clear()
    g.app.processEvents()
    check("B1.teach.switch_clears", "EXT-A7-03: a real set_project A -> B (same schema, outcome + 100) clears the graph, "
          "report, code and save before anything can be seen; View Code / Save graph do nothing even when their "
          "buttons are forced enabled or A's output pair is put back; no worker request, nothing recorded in B",
          (NOTHING_SHOWN, True, 0, False, True, 0, []),
          (after, "different project" in note, len(g.codes) - n_codes, stale_png.exists(), reinjected,
           len(g.runs) - n_runs, [r.id for r in B.results]), evidence=note[:300])

    QTest.mouseClick(page.add_btn, Qt.LeftButton)
    g.app.processEvents()
    b_models = [(m.outcome, m.variables, m.source, m.selected_from, list(m.sample_vars)) for m in B.models]
    check("B1.teach.comparison_add", "EXT-A7-03: after the switch the editor may keep the variable choices (no fit), "
          "but Add to comparison set adds to B a model WITHOUT A's origin (source 'manual', no candidate count); A's "
          "set is unchanged", ([("y", ["x1", "x2"], "manual", None, [])], [("search b1-origin", 12)], 0),
          (b_models, [(m.source, m.selected_from) for m in A.models], len(g.runs) - n_runs))

    # --- a held A request: computed on A's data, delivered after the switch to B
    held: list = []
    g.st.run_r = lambda fn, done, err, **_kw: held.append((fn, done, err))
    try:
        g.st.set_project(A)
        g.app.processEvents()
        QTest.mouseClick(page.draw_btn, Qt.LeftButton)
        g.app.processEvents()
        if len(held) != 1:
            raise RuntimeError(f"the Draw click queued {len(held)} requests")
        fn, done, err = held.pop()
        out = fn(g.st.r_session())                           # the real A computation
        n_a = len(A.results)
        g.st.set_project(B)
        g.app.processEvents()
        done(out)
        err("SX-B1 late failure of the A request")
        g.app.processEvents()
        late = _shown_teaching(page)
        txt = page.output.toPlainText()
    finally:
        g.st.run_r = lambda fn, done, err, **kw: (g.runs.append("run"), g._orig_run_r(fn, done, err, **kw))[1]
    check("B1.teach.delayed_dropped", "EXT-A7-03: an A drawing computed on A's data and delivered after the switch to B "
          "is dropped (not shown, recorded neither in A nor in B) and its late error is not shown",
          (NOTHING_SHOWN, False, n_a, []), (late, "SX-B1 late failure" in txt, len(A.results), [r.id for r in B.results]),
          kind="app+R", evidence=f"held result {out[0].id}")

    # --- explicit Draw in B
    n_codes = len(g.codes)
    res_b, art_b = _draw_click(g, page)
    QTest.mouseClick(page.code_btn, Qt.LeftButton)
    code_b = g.codes[-1] if len(g.codes) > n_codes else (None, {})
    ya = [float(r[4]) for r in _csv_rows(files["b1_teach_a.csv"])[1]]
    yb = [float(r[4]) for r in _csv_rows(files["b1_teach_b.csv"])[1]]
    cols = [lambda d: d["x1"], lambda d: d["x2"], lambda d: float(d["x1"]) * float(d["x2"])]
    beta_a, _, _ = _ols(files["b1_teach_a.csv"], cols)
    beta_b, pred_b, _ = _ols(files["b1_teach_b.csv"], cols)
    pc, pr = _tab(res_b, "Plotted predictions")
    grid = [dict(zip(pc, r)) for r in pr]
    fit_b = pred_b([{"x1": d["x1"], "x2": d["x2"]} for d in grid])[0]
    got_pred = [float(d["predicted"]) for d in grid]
    ia, ib = _col(res_a, "Interaction coefficient(s)", "estimate"), _col(res_b, "Interaction coefficient(s)", "estimate")
    png_b = hashlib.sha256(art_b.get(res_b.plots[0], b"") if res_b.plots else b"").hexdigest()
    png_a = hashlib.sha256(art_a.get(key, b"")).hexdigest()
    got = {"recorded": ([r.id for r in B.results], len(A.results)),
           "code = B's result, B's file only": (code_b[0] is res_b,
                                                any('"b1_teach_b.csv"' in s for s in code_b[1].values()),
                                                any('"b1_teach_a.csv"' in s for s in code_b[1].values())),
           "n used": res_b.n_used, "mean(y_B) - mean(y_A)": round(sum(yb) / len(yb) - sum(ya) / len(ya), 9),
           "intercept_B - intercept_A (independent OLS)": round(float(beta_b[0] - beta_a[0]), 8),
           "interaction equal (A vs B)": _close(ib, ia, 1e-9, 1e-12),
           "interaction = independent OLS": _close(ib, [float(beta_b[3])], 1e-8, 1e-12),
           "predictions = independent OLS of B": _close(got_pred, list(fit_b), 1e-9, 1e-9),
           "image differs from A's": png_b != png_a, "data unchanged": (raw(A), raw(B)) == (ha, hb)}
    want = {"recorded": ([res_b.id], n_a), "code = B's result, B's file only": (True, True, False), "n used": 90,
            "mean(y_B) - mean(y_A)": 100.0, "intercept_B - intercept_A (independent OLS)": 100.0,
            "interaction equal (A vs B)": True, "interaction = independent OLS": True,
            "predictions = independent OLS of B": True, "image differs from A's": True, "data unchanged": True}
    check("B1.teach.b_draw_exact", "EXT-A7-03: an explicit Draw in B (real click) is recorded in B only and computed on "
          "B's exact data: script names B's file only, mean(y) + 100, independent OLS of B's file intercept + 100, "
          "interaction equal to A's, plotted predictions = independent OLS of B (rel 1e-9), a different image, no data "
          "mutation", want, got, tol="rel 1e-9", kind="app+R",
          evidence=json.dumps({"png_a": png_a, "png_b": png_b, "result_b": res_b.id}))
    g.st.set_project(None)
    g.app.processEvents()


# ---- EXT-A7-03 isolation audit: EDA and Model Comparison ------------------------------------------------------------------
def _iso_steps(ctx, g, files, check) -> None:
    from ..analysis.models import ModelSpec
    from ..core.project import Project
    from ..gui.isolation import STALE_NOTE

    def held_run():
        jobs: list = []
        g.st.run_r = lambda fn, done, err, **_kw: jobs.append((fn, done, err))
        return jobs

    def restore():
        g.st.run_r = lambda fn, done, err, **kw: (g.runs.append("run"), g._orig_run_r(fn, done, err, **kw))[1]

    def describe_mean(res) -> float:
        for t in res.tables:
            cols = [str(c).lower() for c in t.columns]
            if "mean" in cols:
                i = cols.index("mean")
                for k, row in enumerate(t.rows):
                    label = " ".join(str(v) for v in ([t.row_names[k]] if t.row_names else []) + list(row[:2]))
                    if "y" in label.split() or label.strip().startswith("y"):
                        return float(row[i])
        raise RuntimeError("no mean of y in the describe result")

    yb = [float(r[4]) for r in _csv_rows(files["b1_teach_b.csv"])[1]]
    # --- EDA
    A = Project(_imp(files["b1_teach_a.csv"], TEACH_MEASURES))
    B = Project(_imp(files["b1_teach_b.csv"], TEACH_MEASURES))
    page = g.page("Exploratory Data Analysis")
    g.st.set_project(A)
    g.app.processEvents()
    jobs = held_run()
    try:
        page.selector.set_selected(["y"])
        page.desc_btn.click()
        if len(jobs) != 1:
            raise RuntimeError(f"Describe queued {len(jobs)} requests")
        fn, done, err = jobs.pop()
        out_a = fn(g.st.r_session())                       # the real A describe ...
        g.st.set_project(B)
        g.app.processEvents()
        done(out_a)                                          # ... arrives after the switch
        late = (page.last_result is not None, page.code_btn.isEnabled(), STALE_NOTE in page.messages.text(),
                len(A.results), len(B.results))
        page.selector.set_selected(["y"])
        page.desc_btn.click()
        fn, done, err = jobs.pop()
        done(fn(g.st.r_session()))                           # explicit B request
        res_b = B.results[-1] if B.results else None
        explicit = (page.last_result is res_b and res_b is not None, len(B.results), len(A.results))
        ma, mb = describe_mean(out_a), describe_mean(res_b)
    finally:
        restore()
    check("B1.iso.eda_late", "EXT-A7-03 audit, Exploratory Data Analysis (real MainWindow page, real Describe click): "
          "A's real describe completed after the switch to B is not shown, its code is not offered, the stale note is "
          "shown and it is recorded neither in A nor in B; an explicit Describe in B is shown and recorded in B, its "
          "mean of y = A's + 100 = the mean of B's file",
          ((False, False, True, 0, 0), (True, 1, 0), True, True),
          (late, explicit, abs(mb - ma - 100) < 1e-6, abs(mb - sum(yb) / len(yb)) < 1e-6), tol="abs 1e-6",
          kind="app+R", evidence=json.dumps({"mean_a": ma, "mean_b": mb}))

    # --- Model Comparison
    A = Project(_imp(files["b1_teach_a.csv"], TEACH_MEASURES))
    B = Project(_imp(files["b1_teach_b.csv"], TEACH_MEASURES))
    page = g.page("Model Comparison")
    g.st.set_project(A)
    g.app.processEvents()
    jobs = held_run()
    try:
        g.st.add_model(ModelSpec("y", [("x1",)], "gaussian", label="m1"))
        g.st.add_model(ModelSpec("y", [("x1",), ("x2",)], "gaussian", label="m2"))
        g.app.processEvents()
        page.compare_btn.click()
        if len(jobs) != 1:
            raise RuntimeError(f"Compare queued {len(jobs)} requests")
        fn, done, err = jobs.pop()
        out_a = fn(g.st.r_session())
        n_a = len(A.results)
        g.st.set_project(B)
        g.app.processEvents()
        done(out_a)
        err("SX-B1 late comparison failure")
        g.app.processEvents()
        txt = page.output.toPlainText()
        late = (page.current is not None, page.code_btn.isEnabled(), STALE_NOTE in txt,
                "SX-B1 late comparison failure" in txt or any("SX-B1 late" in t for _, t in g.boxes), len(A.results) - n_a,
                len(B.results))
        g.st.add_model(ModelSpec("y", [("x1",)], "gaussian", label="m1"))
        g.st.add_model(ModelSpec("y", [("x1",), ("x2",)], "gaussian", label="m2"))
        g.app.processEvents()
        page.compare_btn.click()
        fn, done, err = jobs.pop()
        done(fn(g.st.r_session()))
        res_b = B.results[-1] if B.results else None
        explicit = (page.current is res_b and res_b is not None, len(B.results), res_b is not None and
                    res_b.id != out_a[0].id)
    finally:
        restore()
    check("B1.iso.comparison_late", "EXT-A7-03 audit, Model Comparison (real MainWindow page, real Compare click): A's "
          "real comparison completed after the switch is not shown, its code is not offered, the stale note is shown, "
          "it is recorded neither in A nor in B and its late error is not shown; an explicit Compare in B is shown and "
          "recorded in B", ((False, False, True, False, 0, 0), (True, 1, True)), (late, explicit), kind="app+R")
    g.st.set_project(None)
    g.app.processEvents()


# ---- EXT-A7-01 ------------------------------------------------------------------------------------------------------------
def _input_steps(ctx, g, files, check) -> None:
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    from ..analysis import teaching as T
    from ..analysis.models import ModelSpec
    from ..core.project import Project

    A = Project(_imp(files["b1_teach_a.csv"], TEACH_MEASURES))
    ds = A.dataset
    full = ModelSpec("y", [("x1", "x2"), ("c",), ("h",)], "gaussian")
    base = dict(x="x1", group="x2")
    bad = {"held c = NaN": dict(held={"c": float("nan")}), "held c = +Inf": dict(held={"c": float("inf")}),
           "held c = -Inf": dict(held={"c": float("-inf")}), "held c = True": dict(held={"c": True}),
           "held c = None": dict(held={"c": None}), "held c = '1.5' (text)": dict(held={"c": "1.5"}),
           "held h = unknown category": dict(held={"h": "zz"}), "held = plotted x1": dict(held={"x1": 0.0}),
           "conf = 0": dict(conf=0.0), "conf = 1": dict(conf=1.0), "conf = 1.5": dict(conf=1.5),
           "conf = NaN": dict(conf=float("nan")), "conf = True": dict(conf=True),
           "moderator mode": dict(moderator_values="bogus"), "backend": dict(backend="bogus"),
           "format": dict(fmt="bogus"), "unknown x": dict(x="nope"), "x = group": dict(group="x1")}
    direct = {}
    for k, kw in bad.items():
        spec = T.PlotSpec(**{**base, **kw})
        e = _err(lambda spec=spec: T.validate(ds, full, spec))
        direct[k] = e.split(":")[0] or "accepted"
    page = g.page("Teaching Studio")
    g.st.set_project(A)
    g.app.processEvents()
    g.st.show_in_teaching.emit(full)
    g.app.processEvents()
    queued: list = []
    g.st.run_r = lambda fn, done, err, **_kw: queued.append(fn)       # a request that reaches the worker is only recorded
    gui = {}
    try:
        c = page.held_widgets["c"]
        for typed in ("nan", "inf", "-inf", "1e999", "abc"):
            c.lineEdit().clear()
            QTest.keyClicks(c.lineEdit(), typed)
            nb = len(g.boxes)
            QTest.mouseClick(page.draw_btn, Qt.LeftButton)
            g.app.processEvents()
            gui[typed] = (len(queued), page.output.toPlainText().startswith("Not drawn"), len(g.boxes) > nb,
                          page.current is None)
    finally:
        g.st.run_r = lambda fn, done, err, **kw: (g.runs.append("run"), g._orig_run_r(fn, done, err, **kw))[1]
    check("B1.teach.input_refused", "EXT-A7-01: NaN / +-Inf / Boolean / None / text held numbers, an unknown category, a "
          "plotted held variable, confidence levels 0 / 1 / 1.5 / NaN / True, an unknown moderator mode / backend / "
          "format / axis and duplicate axes are refused with TeachingInputError (validate); typed nan / inf / -inf / "
          "1e999 / abc in the real held-value widget + a real Draw click: no worker request, 'Not drawn: ...' shown, a "
          "message, no stale display, no result recorded",
          ({k: "TeachingInputError" for k in bad}, {t: (0, True, True, True) for t in gui}, 0),
          (direct, gui, len(A.results)))

    # valid controls: the documented settings validate; a typed 1.5 and category q draw the exact model predictions
    valid = {}
    for k, kw in {"defaults": {}, "held c = 1.5, h = q": dict(held={"c": 1.5, "h": "q"}), "conf 0.9": dict(conf=0.9),
                  "quantiles": dict(moderator_values="quantiles"), "base R, svg": dict(backend="base", fmt="svg")}.items():
        valid[k] = _err(lambda kw=kw: T.validate(ds, full, T.PlotSpec(**{**base, **kw}))) or "accepted"
    c = page.held_widgets["c"]
    c.lineEdit().clear()
    QTest.keyClicks(c.lineEdit(), "1.5")
    h = page.held_widgets["h"]
    h.setCurrentIndex(h.findText("q"))
    g.app.processEvents()
    res, _ = _draw_click(g, page)
    pc, pr = _tab(res, "Plotted predictions")
    grid = [dict(zip(pc, r)) for r in pr]
    cols = [lambda d: d["x1"], lambda d: d["x2"], lambda d: float(d["x1"]) * float(d["x2"]), lambda d: d["c"],
            lambda d: 1.0 if d["h"] == "q" else 0.0, lambda d: 1.0 if d["h"] == "r" else 0.0]
    _, pred, _ = _ols(files["b1_teach_a.csv"], cols)
    fit, lo, hi = pred([{"x1": d["x1"], "x2": d["x2"], "c": 1.5, "h": "q"} for d in grid])
    got = (valid, sorted({float(d["c"]) for d in grid}), sorted({str(d["h"]) for d in grid}),
           _close([float(d["predicted"]) for d in grid], list(fit), 1e-9, 1e-9),
           _close([float(d["ci_low"]) for d in grid] + [float(d["ci_high"]) for d in grid], list(lo) + list(hi),
                  1e-9, 1e-9), [r.id for r in A.results])
    check("B1.teach.input_valid", "EXT-A7-01 valid controls: default / held numeric and category / confidence 0.9 / "
          "quantiles / base R + svg settings validate; typed 1.5 for c and category q through the real widgets draw: "
          "every plotted row holds c = 1.5 and h = q, predictions and 95% CI = independent OLS of y ~ x1 * x2 + c + h "
          "(rel 1e-9)", ({k: "accepted" for k in valid}, [1.5], ["q"], True, True, [res.id]), got, tol="rel 1e-9",
          kind="app+R")
    g.st.set_project(None)
    g.app.processEvents()


# ---- EXT-A7-02 ------------------------------------------------------------------------------------------------------------
NEUTRAL_MESSAGES = [("Levene's test found no unequal variance", "assumption"), ("No convergence problems", "unstable"),
                    ("no evidence of heteroscedasticity (Breusch-Pagan p = 0.6)", "assumption"),
                    ("Complete separation was not detected", "unstable"), ("The fit is not singular", "unstable"),
                    ("Levene's test: p = 0.43", "assumption"),
                    ("Sphericity (Mauchly) could not be computed for: w", "assumption"),
                    ("Levene's test", "assumption")]
POSITIVE_MESSAGES = [("The model did not converge.", "unstable"),
                     ("Separation detected (infinite estimates for: x)", "unstable"),
                     ("Residuals are not normally distributed", "assumption"), ("Levene's test p = 0.012", "assumption"),
                     ("No convergence problems; boundary (singular) fit", "unstable")]


def _finder_steps(ctx, g, files, fit, check) -> None:
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QTableWidget

    from ..analysis import teaching_finder as TF
    from ..core.project import Project

    def gui_rows(project):
        page = g.page("Teaching Studio")
        g.st.set_project(project)
        g.app.processEvents()
        QTest.mouseClick(page.finder_btn, Qt.LeftButton)
        g.app.processEvents()
        tab = page._examples_dialog.findChild(QTableWidget) if page._examples_dialog is not None else None
        rows = [(tab.item(i, 0).text(), tab.item(i, 3).text()) for i in range(tab.rowCount())] if tab else None
        if page._examples_dialog is not None:
            page._examples_dialog.close()
        return rows

    meas = {"g": "nominal", "y_eq": "continuous", "y_un": "continuous"}
    neutral = Project(_imp(files["b1_anova.csv"], meas))
    r_eq = fit("anova_oneway", {"dependent": ["y_eq"], "factors": ["g"]}, d=neutral.dataset)
    r_eq.messages += ["Check: " + t + "." for t, _ in NEUTRAL_MESSAGES]          # the owner's neutral probes
    neutral.add_result(r_eq)
    eq_status = [x["status"] for x in (neutral.assessment(r_eq) or {}).get("items", [])
                 if x["check"].startswith("Equal variances")]
    cls_n = {t: TF.classify(t, topic) for t, topic in NEUTRAL_MESSAGES}
    found_n = [(e.category, e.source) for e in TF.find(neutral)]
    check("B1.finder.neutral", "EXT-A7-02: neutral / negated / p above .05 / not computed / named-test-only messages are "
          "not problems (classify: never 'positive'); an equal-variance ANOVA (saved status no_detected_concern) with "
          "those messages appended lists nothing, also through the real Finder button",
          ({t: True for t, _ in NEUTRAL_MESSAGES}, ["no_detected_concern"], [], []),
          ({t: v != "positive" for t, v in cls_n.items()}, eq_status, found_n, gui_rows(neutral)),
          evidence=json.dumps(cls_n))
    positive = Project(_imp(files["b1_anova.csv"], meas))
    r_un = fit("anova_oneway", {"dependent": ["y_un"], "factors": ["g"]}, d=positive.dataset)
    positive.add_result(r_un)
    un_status = [x["status"] for x in (positive.assessment(r_un) or {}).get("items", [])
                 if x["check"].startswith("Equal variances")]
    cls_p = {t: TF.classify(t, topic) for t, topic in POSITIVE_MESSAGES}
    ex = TF.find(positive)
    hit = [e for e in ex if e.source == f"result {r_un.id}" and e.category == "Assumption problem flagged"]
    rows = gui_rows(positive) or []
    check("B1.finder.positive", "EXT-A7-02: positive messages (did not converge, separation detected, not normally "
          "distributed, Levene p = .012, a mixed message with a singular fit) are 'positive'; a real unequal-variance "
          "ANOVA (saved status review_recommended) is listed as 'Assumption problem flagged' with its result id and the "
          "status / rule in the detail, also through the real Finder button",
          ({t: "positive" for t, _ in POSITIVE_MESSAGES}, ["review_recommended"], 1, True, True),
          (cls_p, un_status, len(hit), bool(hit) and hit[0].detail.startswith("Equal variances")
           and "review recommended" in hit[0].detail,
           ("Assumption problem flagged", f"result {r_un.id}") in rows), evidence=hit[0].detail if hit else "")
    g.st.set_project(None)
    g.app.processEvents()


# ---- 42A-02 ---------------------------------------------------------------------------------------------------------------
class _Counting:
    """An R session proxy that counts every request (a refusal must send none)."""

    def __init__(self, inner):
        self.inner, self.calls = inner, []

    def run(self, *a, **k):
        self.calls.append(k.get("kind"))
        return self.inner.run(*a, **k)

    def __getattr__(self, name):
        return getattr(self.inner, name)


def _validation(ctx, ses, files) -> None:
    import copy

    from ..analysis import validation as AV
    from ..discovery import validate as V
    from ..discovery.engine import create_run, execute
    from ..discovery.space import SearchSettings

    n_search = [0]

    def search(ds, **kw):
        base = dict(workers=1, max_models=None, max_minutes=None, strategy="main")
        base.update(kw)
        run = create_run(ds, SearchSettings(**base))
        n_search[0] += 1
        execute(run, ds, workdir=ctx.dir(f"amd_{n_search[0]}"))
        return run

    try:
        ds = _imp(files["b1_long.csv"], {"SCHOOL": "nominal", "ID": "nominal", "TIME": "continuous",
                                         "GROUP": "nominal", "X": "continuous", "Y": "continuous", "YB": "nominal",
                                         "YO": "ordinal"})
        lon = dict(outcome="Y", family="gaussian", candidates=["GROUP", "X"], required=["TIME"], participant="ID",
                   time="TIME", study="longitudinal", structure="ri")
        part = V.ValidationConfig(target="participant", modes=["holdout"])
        runs = {
            "glmm": (search(ds, **{**lon, "outcome": "YB", "family": "binomial", "event": 1.0,
                                   "structure": "glmer_ri"}), part, "amd.validation.family.glmm"),
            "clmm": (search(ds, **{**lon, "outcome": "YO", "family": "ordinal", "structure": "clmm_ri"}), part,
                     "amd.validation.family.clmm"),
            "mmrm": (search(ds, **{**lon, "structure": "mmrm_us", "time_type": "categorical"}), part,
                     "amd.validation.mmrm"),
            "mmrm workflow B": (search(ds, **{**lon, "workflow": "structure", "structures": ["ri", "mmrm_us"],
                                              "candidates": ["GROUP"]}),
                                V.ValidationConfig(target="participant", modes=["holdout"], rule="aic"),
                                "amd.validation.mmrm"),
        }
        sv = search(ds, outcome="Y", family="gaussian", candidates=["GROUP", "X"])
        sv.settings.survey = {"weights": "X", "psu": "SCHOOL"}           # a declared design (no shipped route makes one)
        runs["survey"] = (sv, V.ValidationConfig(target="rows", modes=["holdout"]), "amd.validation.survey")
        got = {}
        for name, (run, cfg, cap) in runs.items():
            before = copy.deepcopy(run.validation_runs)
            info = V.feasibility(ds, run, cfg)
            feas = any(p.startswith(f"[{cap}] ") and "scope deferral" in p for p in info["problems"])
            prox = _Counting(ses)
            try:
                V.ValidationRunner(prox, ds, run, cfg).execute()
                runner = "ran"
            except V.ValidationError as e:
                runner = cap in getattr(e, "capabilities", []) and f"[{cap}]" in str(e) and "42A-02" in str(e)
            work = {}
            for fn in (AV.stability, AV.procedure_cv):
                p2 = _Counting(ses)
                try:
                    fn(p2, ds, run, AV.ResampleSpec(resamples=5, folds=3, seed=1))
                    work[fn.__name__] = "ran"
                except AV.ValidationInputError as e:
                    ok = (cap in (getattr(e, "capabilities", None) or []) and f"[{cap}]" in str(e)) or \
                        (name == "mmrm workflow B" and fn is AV.procedure_cv and "Workflow B" in str(e))
                    work[fn.__name__] = (ok, len(p2.calls))
            got[name] = {"search": run.status, "deferred": V.deferred(run, cfg), "feasibility": feas,
                         "runner refusal": runner, "R requests": len(prox.calls),
                         "stored": run.validation_runs != before, "workspace": work}
        want = {name: {"search": "complete", "deferred": [cap], "feasibility": True, "runner refusal": True,
                       "R requests": 0, "stored": False,
                       "workspace": {"stability": (True, 0), "procedure_cv": (True, 0)}}
                for name, (_, _, cap) in runs.items()}
    except Exception as e:      # noqa: BLE001
        got, want = f"{type(e).__name__}: {e}", "completed"
    ctx.check("B1.val.deferred_refused", "42A-02: AMD validation of real GLMM (glmer), CLMM, mmrm (workflow A) and a "
              "workflow B pool comparing an mmrm structure, and of a search declaring a survey design, is refused with "
              "its stable capability id and the deferral text (feasibility '[id] ... scope deferral', ValidationRunner "
              "ValidationError naming 42A-02, the Validation & Uncertainty workspace too): no R request, no record",
              want, got, kind="app+R")
    try:
        dsa = _imp(files["b1_teach_a.csv"], TEACH_MEASURES)
        run = search(dsa, outcome="y", family="gaussian", candidates=["x1", "x2", "c"])
        cfg = V.ValidationConfig(target="rows", modes=["holdout"], pipeline="pipeline", rule="p", seed=11)
        v = V.ValidationRunner(ses, dsa, run, cfg).execute()
        perf = [p for p in v["performance"] if p["weighting"] == "fold"]
        got = (V.deferred(run, cfg), V.refusals(run, cfg), v["status"], v["metric_kind"],
               bool(v["partition"]["roster_verified"]), v["search_id"] == run.id,
               bool(perf) and all(math.isfinite(p["RMSE"]) for p in perf), V.deferral_notes(v, run))
    except Exception as e:      # noqa: BLE001
        got = f"{type(e).__name__}: {e}"
    ctx.check("B1.val.eligible", "42A-02 positive control: an eligible Gaussian search still validates (whole pipeline, "
              "holdout): not deferred, no refusal, complete, Gaussian metrics finite, roster verified, its own search "
              "identity, no deferral note", ([], [], "complete", "gaussian", True, True, True, []), got, kind="app+R")


# ---- 42A-03 ---------------------------------------------------------------------------------------------------------------
def _d10(ctx, w, fit, files) -> None:
    from ..viz import payload as P
    from ..viz import predict as PR

    path = files["b1_d10.csv"].as_posix()
    meas = {"x": "continuous", "g": "nominal", "y": "continuous", "o": "ordinal"}
    ds = _imp(files["b1_d10.csv"], meas)
    xa, ga = ds.var("x").alias, ds.var("g").alias
    grid = [-1.5, -0.4, 0.0, 0.9]
    spl = std = cond = None
    try:
        spl = fit("lm", {"dependent": ["y"], "predictors": ["g"], "nonlinear": ["x"]}, {"nl_type": "spline"}, d=ds)
        std = PR.build(w, spl, PR.GridSpec(values=grid, focal=xa, target="average", contrast=(0.0, 1.0)))
        cond = PR.build(w, spl, PR.GridSpec(values=grid, focal=xa, settings={ga: "b"}))
        o = _oracle(w, f"""d <- utils::read.csv('{path}'); d$g <- factor(d$g)
            f <- stats::lm(y ~ g + splines::ns(x, df = 2), data = d)
            tt <- stats::delete.response(stats::terms(f)); V <- stats::vcov(f); b <- stats::coef(f)
            at <- function(v) {{ nd <- d; nd$x <- v; nd }}
            gm <- function(v) colMeans(stats::model.matrix(tt, at(v)))      # the average design row (linear in b)
            grid <- c({', '.join(map(repr, grid))})
            est <- sapply(grid, function(v) mean(stats::predict(f, at(v))))
            se <- sapply(grid, function(v) {{ a <- gm(v); sqrt(drop(t(a) %*% V %*% a)) }})
            ca <- gm(1) - gm(0)
            sl <- sapply(grid, function(v) numDeriv::grad(function(z) mean(stats::predict(f, at(z))), v))
            sls <- sapply(grid, function(v) {{ a <- drop(numDeriv::jacobian(gm, v)); sqrt(drop(t(a) %*% V %*% a)) }})
            csl <- sapply(grid, function(v) numDeriv::grad(function(z) stats::predict(f,
                     data.frame(x = z, g = factor('b', levels = levels(d$g)))), v))
            list(est = est, se = se, con = mean(stats::predict(f, at(1))) - mean(stats::predict(f, at(0))),
                 cse = sqrt(drop(t(ca) %*% V %*% ca)), sl = sl, sls = sls, csl = csl)""", ["splines", "numDeriv"])
        rows = [r for r in std["table"] if r["interval"] == "confidence (standardized mean)"]
        c = std["contrast"] or {}
        got = ([r["x"] for r in rows], _close([r["estimate"] for r in rows], o["est"], 1e-9, 1e-12),
               _close([r["se"] for r in rows], o["se"], 1e-7, 1e-12),
               str(c.get("measure", "")).startswith("difference of the standardized means"),
               _close([c.get("estimate"), c.get("se")], [o["con"], o["cse"]], 1e-7, 1e-12),
               "average of the inverse link" in std["payload"].title, P.check(std["payload"]))
        ev = json.dumps({"app": [r["estimate"] for r in rows], "oracle": o["est"]})
    except Exception as e:      # noqa: BLE001
        got, o, ev = f"{type(e).__name__}: {e}", None, ""
    ctx.check("B1.d10.standardized", "42A-03: spline lm y ~ g + ns(x, 2), standardized (row-averaged) mean at 4 x values "
              "= mean(predict()) over the analysed rows of an independent lm refit (rel 1e-9), delta SE from the refit's "
              "own average design row and vcov (rel 1e-7); contrast of the standardized means x 0 -> 1 (estimate, SE); "
              "labelled as the average of the inverse link (formerly refused PRED-BASIS-AVERAGE)",
              (grid, True, True, True, True, True, []), got, tol="rel 1e-9", kind="oracle-R", evidence=ev)
    try:
        if o is None:
            raise RuntimeError("no oracle values (previous step failed)")
        me, mc = std["marginal"] or {}, cond["marginal"] or {}
        got = (me.get("x"), "central difference" in str(me.get("method", "")),
               _close(me.get("effect") or [], o["sl"], 1e-6, 1e-9), _close(me.get("se") or [], o["sls"], 1e-5, 1e-9),
               _close(mc.get("effect") or [], o["csl"], 1e-7, 1e-9),
               P.effect_problems(std["payload"], std["contrast"], std["marginal"]))
        ev = json.dumps({"std": me.get("effect"), "oracle": o["sl"], "cond": mc.get("effect"), "oracle_c": o["csl"]})
    except Exception as e:      # noqa: BLE001
        got, ev = f"{type(e).__name__}: {e}", ""
    ctx.check("B1.d10.slope", "42A-03: slopes on the basis route (formerly the note PRED-SLOPE-BASIS): standardized slope "
              "= numDeriv::grad of mean(predict()) of the refit (rel 1e-6), its delta SE (rel 1e-5); conditional slope "
              "at g = b = numDeriv::grad of predict() (rel 1e-7); stated as a central difference; payload effect checks "
              "pass", (grid, True, True, True, True, []), got, tol="rel 1e-6", kind="oracle-R", evidence=ev)
    try:
        dso = _imp(files["b1_d10.csv"], meas)
        cx = dso.var("x").alias
        clm = fit("ordinal_reg", {"dependent": ["o"], "predictors": ["x", "g"]}, d=dso)
        out = PR.build(w, clm, PR.GridSpec(values=[-1.0, 0.5], focal=cx, target="average", contrast=(-1.0, 0.5)))
        o2 = _oracle(w, f"""d <- utils::read.csv('{path}'); d$g <- factor(d$g)
            d$o <- factor(d$o, levels = 1:3, ordered = TRUE); m <- ordinal::clm(o ~ x + g, data = d)
            avg <- function(v) {{ nd <- d; nd$x <- v; colMeans(stats::predict(m, newdata = nd[, c('x', 'g')],
                                                                              type = 'prob')$fit) }}
            list(dif = unname(avg(0.5) - avg(-1)))""", ["ordinal"])
        cc = out["contrast"] or {}
        ks = cc.get("classes") or []
        got = ([k["class"] for k in ks], _close([k["estimate"] for k in ks], o2["dif"], 0, 1e-5),
               abs(math.fsum(k["estimate"] for k in ks)) < 1e-12 if ks else False,
               all(k["se"] > 0 for k in ks) if ks else False,
               P.effect_problems(out["payload"], out["contrast"], out["marginal"]))
        ev = json.dumps({"app": [k["estimate"] for k in ks], "oracle": o2["dif"]})
    except Exception as e:      # noqa: BLE001
        got, ev = f"{type(e).__name__}: {e}", ""
    ctx.check("B1.d10.class_contrast", "42A-03: ordinal clm o ~ x + g, standardized class-probability contrast x -1 -> 0.5 "
              "per class in the stored class order = the difference of predict(type = 'prob') averaged over the rows of "
              "an independent ordinal::clm refit (abs 1e-5), summing to zero, with positive SEs; payload effect checks "
              "pass (formerly refused)", (["1", "2", "3"], True, True, True, []), got, tol="abs 1e-5", kind="oracle-R",
              evidence=ev)
    try:
        from ..viz import payload as P2

        dsb = _imp(files["b1_big.csv"], {"x": "continuous", "g": "nominal", "y": "continuous"})
        bx, bg = dsb.var("x").alias, dsb.var("g").alias
        big = fit("lm", {"dependent": ["y"], "predictors": ["g"], "nonlinear": ["x"]}, {"nl_type": "spline"}, d=dsb)

        class Spy:
            calls = 0

            def run(self, *a, **k):
                Spy.calls += 1
                raise AssertionError("nothing may reach R")

            request = run
        el = PR.assess(big)
        refused = {}
        for name, gs in (("conditional", PR.GridSpec(values=[0.0, 1.0], focal=bx, settings={bg: "b"})),
                         ("standardized", PR.GridSpec(values=[0.0, 1.0], focal=bx, target="average")),
                         ("contrast", PR.GridSpec(values=[0.0, 1.0], focal=bx, target="average", contrast=(0.0, 1.0)))):
            try:
                PR.build(Spy(), big, gs)
                refused[name] = "built"
            except P2.PayloadError as e:
                refused[name] = "PRED-NO-ROWS" in str(e)
        small = PR.assess(spl) if spl is not None else None
        got = (big.n_used, el.ok, el.capability, "storage limit" in el.reason, refused, Spy.calls,
               small is not None and small.ok)
    except Exception as e:      # noqa: BLE001
        got = f"{type(e).__name__}: {e}"
    ctx.check("B1.d10.no_rows_refused", "42A-03 individual budget refusal: a real spline lm over 20,001 analysed rows (rows "
              "not stored above 20,000) is refused PRED-NO-ROWS with the storage-limit reason for conditional, "
              "standardized and contrast requests, before anything reaches R (no hidden fit); the 240-row fit stays "
              "eligible", (BIG_ROWS, False, "PRED-NO-ROWS", True, {"conditional": True, "standardized": True,
                                                                   "contrast": True}, 0, True), got, kind="app+R")


# ---- A7-P01 ---------------------------------------------------------------------------------------------------------------
def _panel_validate_export(ctx, d, run, dest: Path) -> dict[str, Any]:
    """B3-MAN-04: validate (bootstrap, rows, B = 1, seed 1) and export with data through the real Validation panel of a
    real MainWindow (the kit's _Gui: QMessageBox.question answers Yes; the destination dialog returns `dest`)."""
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QFileDialog

    from ..core.project import Project

    g = _Gui(ctx)
    fd = QFileDialog.__dict__.get("getExistingDirectory")
    QFileDialog.getExistingDirectory = staticmethod(lambda *a, **k: str(dest))
    try:
        proj = Project(d)
        proj.searches.append(run)
        g.st.set_project(proj)
        page = g.page("Automated Model Discovery")
        panel = page.validation_panel
        if page.run is not run:
            raise RuntimeError("the Discovery page does not show the replay search")
        panel.target.setCurrentIndex(panel.target.findData("rows"))
        panel.pipeline.setCurrentIndex(panel.pipeline.findData("pipeline"))
        for k, c in panel.mode_checks.items():
            if c.isChecked() != (k == "bootstrap"):
                c.click()
        panel.B.setValue(1)
        panel.seed.setValue(1)
        n0 = len(run.validation_runs)
        _wait(g.app, lambda: panel.run_btn.isEnabled(), 120, "the Run button")
        QTest.mouseClick(panel.run_btn, Qt.LeftButton)
        _wait(g.app, lambda: len(run.validation_runs) == n0 + 1, 3600, "the validation")
        g.idle()
        panel.export_btn.click()
        g.app.processEvents()
        return run.validation_runs[-1]
    finally:
        if fd is not None:
            QFileDialog.getExistingDirectory = fd
        else:
            try:
                delattr(QFileDialog, "getExistingDirectory")
            except AttributeError:
                pass
        g.close()


def _replay(ctx, w, files) -> None:
    from ..discovery.engine import create_run, execute
    from ..discovery.space import SearchSettings
    from ..export.exporters import DIRECT_RUN_MARKER

    ids = ["B1.replay.direct_vs_source", "B1.replay.time_bound", "B1.replay.launcher_inert"]
    try:
        d = _imp(files["b1_replay.csv"], {"y": "continuous", "x1": "continuous", "x2": "continuous"})
        run = create_run(d, SearchSettings(outcome="y", candidates=["x1", "x2"], family="gaussian", strategy="focal",
                                           covariate_mode="focal", max_predictors=2, workers=1, max_models=None,
                                           max_minutes=None))
        execute(run, d, workdir=ctx.dir("replay_search"))
        exp = ctx.dir("replay_export")
        shutil.rmtree(exp, ignore_errors=True)
        exp.mkdir(parents=True)
        # B3-MAN-04 (v1.4.0): the record is produced and exported through the REAL Validation panel (Run click, its
        # completion callback, the Export button with the destination dialog and the consent question answered Yes),
        # as the owner does. Through beta.3 this case called the runner and V.export directly and so never passed the
        # panel's completion callback - the only place that rewrote the stored draw coefficient into a display
        # string - and reported PASS while the owner's export failed `bootstrap draws: coefficient`.
        v = _panel_validate_export(ctx, d, run, exp)
        if v["status"] != "complete" or int(v["bootstrap"][0]["n"]) != REPLAY_ROWS:
            raise RuntimeError(f"validation {v['status']}: {v.get('problems')}")
        bundle = next(p.parent for p in exp.rglob("bundle_inventory.json"))
        res_b = bundle / "bootstrap_results.csv"
        res_c = bundle / "bootstrap_coefficients.csv"
        with res_b.open(encoding="utf-8", newline="") as fb, res_c.open(encoding="utf-8", newline="") as fc:
            import csv as _csv

            rb, rc = list(_csv.DictReader(fb)), list(_csv.DictReader(fc))
        # the draw summary names the canonical design name (and estimate) of its last coefficient record
        identity = bool(rb) and bool(rc) and all(
            (r["coefficient"], r["estimate"]) == (next(c for c in reversed(rc) if c["b"] == r["b"])["coefficient"],
                                                  next(c for c in reversed(rc) if c["b"] == r["b"])["estimate"])
            for r in rb if r["status"] == "fitted")
        script = bundle / "validation_reproduce.R"
        text = script.read_text(encoding="utf-8")
        first = text.splitlines()[0] if text else ""
        lines = text.count("\n")

        def go(label: str, args: list[str], extra: dict[str, str] | None = None):
            dst = ctx.dir("replay") / label
            shutil.rmtree(dst, ignore_errors=True)
            shutil.copytree(bundle, dst)
            (dst / "validation_check_results.csv").unlink(missing_ok=True)
            for n, t in (extra or {}).items():
                (dst / n).write_text(t, encoding="utf-8")
            t0 = time.perf_counter()
            r = subprocess.run([str(ctx.rscript), "--vanilla", *args], cwd=dst, capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=3600, env=ctx.r_env(),
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            wall = time.perf_counter() - t0
            (ctx.work / "logs").mkdir(parents=True, exist_ok=True)
            (ctx.work / "logs" / f"B1_replay_{label}.txt").write_text(
                f"exit {r.returncode}, {wall:.2f} s\n--- stdout\n{r.stdout}\n--- stderr\n{r.stderr}", encoding="utf-8")
            res = dst / "validation_check_results.csv"
            return r, wall, (res.read_bytes() if res.is_file() else b"")

        rs, ts, cs = go("source", ["-e", "source('validation_reproduce.R')"])
        rd, td, cd = go("direct", ["validation_reproduce.R"])
        rw, tw, cw = go("wrapper", ["sx_wrapper.R"], {"sx_wrapper.R": "source('validation_reproduce.R')\n"
                                                                     "cat('SX-B1-AFTER-SOURCE\\n')\n"})
        ctx.measure("B1.replay_direct_s", "A7-P01: direct Rscript run of the 16,000-row validation bundle (wall)",
                    round(td, 3), "s")
        ctx.measure("B1.replay_source_s", "A7-P01: the same bundle through source() (wall)", round(ts, 3), "s")
        roster = [ln.split(",")[0] for ln in cs.decode("utf-8", "replace").splitlines()[1:]]
        status = cs.decode("utf-8", "replace")
        ctx.check("B1.replay.direct_vs_source", f"A7-P01: a moderate exported validation bundle (bootstrap draw manifest of "
                  f"{REPLAY_ROWS:,} rows, script of {lines:,} lines), validated and exported through the real Validation "
                  "panel (B3-MAN-04), run directly (Rscript validation_reproduce.R) and "
                  "through source(): both exit 0 with no FAIL, the check result file is byte-identical (same roster and "
                  "values), stdout is identical, and the draw summary names its last coefficient record's canonical "
                  "design name and estimate",
                  (0, 0, True, True, True, True, True),
                  (rd.returncode, rs.returncode, bool(cs) and cd == cs, len(roster) > 10, '"FAIL"' not in status,
                   rd.stdout == rs.stdout, identity), kind="script-R",
                  evidence=f"checks {len(roster)}; sha256 {hashlib.sha256(cd).hexdigest()}")
        bound = 3 * ts + 10
        ctx.check("B1.replay.time_bound", "A7-P01: the direct run completes within 3 x the source() time + 10 s (the "
                  "alpha.7 file-mode REPL re-parsed the pending literal after every line: O(lines^2))",
                  f"<= {bound:.1f} s", f"{td:.1f} s", ok=rd.returncode == 0 and td <= bound, tol="3 x source + 10 s",
                  kind="script-R", evidence=json.dumps({"direct_s": td, "source_s": ts, "wrapper_s": tw}))
        ctx.check("B1.replay.launcher_inert", "A7-P01: the script's first line is the launcher marker; source()d from a "
                  "wrapper the launcher does nothing (the wrapper's next line still runs, exit 0) and the check results "
                  "are identical", (True, 0, True, True),
                  (first == DIRECT_RUN_MARKER, rw.returncode, "SX-B1-AFTER-SOURCE" in rw.stdout, bool(cw) and cw == cs),
                  kind="script-R", evidence=first[:120])
    except Exception as e:      # noqa: BLE001
        done = {r["check_id"] for r in ctx.rows}
        for cid in ids:
            if cid not in done:
                ctx.check(cid, "A7-P01 replay step completed", "completed", f"{type(e).__name__}: {e}", ok=False)
        mdone = {m["id"] for m in ctx.measures}
        for mid in MEASURE_IDS:
            if mid not in mdone:
                ctx.measure(mid, "A7-P01 replay (not measured: the step failed)", None, "s")
