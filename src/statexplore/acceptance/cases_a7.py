"""Acceptance case A7 (SX-ACC-1.4.0a7-1): the alpha.7 corrections of the consolidated pre-beta directive (Final Rev3).

One check (or more) per correction, POSITIVE and NEGATIVE, on SYNTHETIC data the case generates deterministically (bytes
pinned in `contract.GENERATED_FIXTURES`, check A7.fixtures), real R fits through the application's own code, independent
values computed here (Python / SciPy written in the kit, or base R / ordinal / nnet refits written in the kit: kind
"oracle-R") and pinned reference data embedded in the application (`a7_data.py`: the genuine alpha.3 ATA-108 result, the
alpha.6 Research Design values).

  EXT-A6-01  Visualization Studio, in the application's own Qt (offscreen during the kit run) on a real MainWindow:
             the Save button CLICKED (QTest.mouseClick: Qt's clicked(bool) signal) and Ctrl+Shift+S (through the
             shortcut map) open the naming dialog and save; cancel / blank name save nothing and say so; a stray Boolean
             name is refused (the alpha.6 bug class); favourite by button and Ctrl+D; project save -> a NEW window opens
             it -> names, favourite and the exact plots (payload ids) restored with no model refit (fitting patched to
             fail). Only the modal dialogs are answered by the kit (QInputDialog.getText / QMessageBox).
  D8         Studio dirty flag: a drawing alone is a plot-metadata-only change with its own prompt text; an analytical
             change still gets the generic prompt
  EXT-A3-03  the genuine historical ATA-108 robust band (no covariance) stays readable with its band WITHHELD; the
             reviewer's edited bound (1048.38621272) and other impossible bounds are refused; a fresh robust fit
             stores its covariance and its band is verified and drawn
  EXT-A3-07  Research Design public boundaries: Boolean / text / NaN / infinite / huge values are controlled
             DesignError refusals; alpha.6 reference values unchanged bit for bit, two-sample t power = SciPy nct
  EXT-A4-21  the 8 adverse partition controls refused with their check ids; valid ordinary, grouped, temporal and
             bootstrap plans pass
  D1         ordinal / multinomial AMD validation: class probabilities = independent clm / multinom refits on the
             training rows; log loss, multiclass Brier, RPS and accuracy = an independent loop recomputation
  D2         Gamma / longitudinal / non-count exposure refused with capability ids; the offset helper adds the exposure
             exactly once and refuses a second offset
  D3         lm natural-spline prediction (CI and opt-in PI) and clm class probabilities = independent R refits;
             a prediction interval refused for non-lm classes (PRED-PI-UNSUPPORTED)
  ANOVA      repeated-measures cell descriptives (participants vs observations, mean / SD / SE / t interval) = independent
             values from the analysed participants
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import os
import random
import statistics
import time
from pathlib import Path
from typing import Any

SEED = 20261208
CHECK_IDS = ["A7.fixtures",
             "A7.studio.save_click", "A7.studio.save_shortcut", "A7.studio.cancel_blank", "A7.studio.bool_name_refused",
             "A7.studio.favourite", "A7.studio.reopen", "A7.d8.metadata_prompt",
             "A7.band.historical_withheld", "A7.band.edited_bound_refused", "A7.band.fresh_robust",
             "A7.power.invalid_inputs", "A7.power.reference_values",
             "A7.partition.adverse", "A7.partition.valid",
             "A7.amd.ordinal_metrics", "A7.amd.multinomial_metrics", "A7.amd.exposure_refused", "A7.amd.offset_once",
             "A7.pred.spline_lm", "A7.pred.clm_probs", "A7.pred.pi_refused",
             "A7.rm.cells"]


# ---- deterministic synthetic data (random.Random with a string seed: stable across Python versions) -----------------------
def _poisson(r: random.Random, lam: float) -> int:
    k, p, lim = 0, 1.0, math.exp(-lam)
    while True:
        p *= r.random()
        if p <= lim:
            return k
        k += 1


def _main(r: random.Random) -> list[str]:
    """160 rows, 40 participants (pid) x 4: a curved Gaussian y (spline), a binary event, a count with exposure t and a
    positive outcome gy (Gamma)."""
    out = ["id,pid,x,g,t,y,ev,cnt,gy"]
    for i in range(1, 161):
        x = round(r.gauss(0, 1), 4); g = r.choice("abc"); t = round(r.uniform(0.5, 4.0), 3)
        y = round(math.sin(1.5 * x) + 0.6 * (g == "b") + r.gauss(0, 0.5), 4)
        ev = int(r.random() < 1 / (1 + math.exp(-(0.2 + 0.9 * x))))
        cnt = _poisson(r, t * math.exp(0.1 + 0.3 * x))
        gy = round(math.exp(0.2 + 0.3 * x) * r.gammavariate(2.0, 0.5), 4) or 0.0001
        out.append(f"{i},{(i - 1) // 4 + 1},{x!r},{g},{t!r},{y!r},{ev},{cnt},{gy!r}")
    return out


def _cat(r: random.Random) -> list[str]:
    """240 rows: a 3-category outcome y (codes 1 < 2 < 3) from a latent logistic model in x and g, a noise predictor z."""
    out = ["y,x,g,z"]
    for _ in range(240):
        x = round(r.gauss(0, 1), 4); g = r.choice("ab"); z = round(r.gauss(0, 1), 4)
        u = r.random()
        lat = 0.9 * x + 0.8 * (g == "b") + math.log(u / (1 - u))
        out.append(f"{1 + (lat > -0.5) + (lat > 1.0)},{x!r},{g},{z!r}")
    return out


def _rm(r: random.Random) -> list[str]:
    """12 participants x 3 within cells; participant 4 lacks cell c (excluded by the analysis) and participant 2 has two
    rows in cell a (one value per participant per cell: their mean)."""
    out = ["id,cond,y"]
    for i in range(1, 13):
        s = r.gauss(50, 8)
        for j, c in enumerate("abc"):
            if i == 4 and c == "c":
                continue
            for _ in range(2 if (i == 2 and c == "a") else 1):
                out.append(f"{i},{c},{round(s + 2.5 * j + r.gauss(0, 3 + j), 4)!r}")
    return out


GENERATORS = {"a7_main.csv": _main, "a7_cat.csv": _cat, "a7_rm.csv": _rm}


def write_fixtures(folder: Path) -> dict[str, Path]:
    folder.mkdir(parents=True, exist_ok=True)
    out = {}
    for name, fn in GENERATORS.items():
        p = folder / name
        p.write_bytes(("\n".join(fn(random.Random(f"{SEED}:{name}"))) + "\n").encode("ascii"))
        out[name] = p
    return out


def _imp(path: Path, measures: dict[str, str]):
    from ..core.importers import CsvOptions, import_file

    ds = import_file(path, csv_options=CsvOptions(delimiter=",", encoding="utf-8"))
    for v, m in measures.items():
        ds.set_variable_field(v, "measure", m)
    return ds


MAIN_MEASURES = {"id": "continuous", "pid": "nominal", "x": "continuous", "g": "nominal", "t": "continuous",
                 "y": "continuous", "ev": "nominal", "cnt": "continuous", "gy": "continuous"}


def _sha(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def _err(fn) -> str:
    """'' when fn() returns, else '<ExceptionType>: <message>'."""
    try:
        fn()
    except Exception as e:      # noqa: BLE001 - the type and text are the evidence
        return f"{type(e).__name__}: {e}"
    return ""


def _close(a, b, rel: float, abs_: float = 0.0) -> bool:
    try:
        return all(math.isfinite(float(x)) and abs(float(x) - float(y)) <= max(rel * abs(float(y)), abs_)
                   for x, y in zip(a, b, strict=True))
    except (TypeError, ValueError):
        return False


def _oracle(w, code: str, packages=()) -> Any:
    """An INDEPENDENT R computation written here (own refit from the CSV; never the application's code)."""
    return w.run("sx_result <- local({\n" + code + "\n})", packages=list(packages), timeout=300).result


def _guarded(ctx, declared: list[tuple[str, str]], fn) -> None:
    """Run fn(check); every declared check that fn did not record (an exception stopped it) is recorded as FAIL with
    the reason, so a failing step never silently drops checks."""
    done: set[str] = set()

    def check(cid, *a, **k):
        done.add(cid)
        return ctx.check(cid, *a, **k)
    why = "not reached"
    try:
        fn(check)
    except Exception as e:      # noqa: BLE001
        import traceback

        why = f"{type(e).__name__}: {e}"
        ctx.log("step failed: " + traceback.format_exc()[-3000:])
    for cid, name in declared:
        if cid not in done:
            ctx.check(cid, name, "the step completed", why, ok=False)


def case_a7(ctx) -> None:
    """The alpha.7 corrections (see the module text)."""
    from ..analysis.builders import BY_KEY
    from ..analysis.framework import run_analysis
    from ..analysis.session import RSession
    from . import a7_data, contract

    files = write_fixtures(ctx.dir("data"))
    ctx.check("A7.fixtures", "generated synthetic fixtures equal the pinned SHA-256",
              {n: contract.GENERATED_FIXTURES[n] for n in GENERATORS}, {n: _sha(p) for n, p in files.items()})
    ds = _imp(files["a7_main.csv"], MAIN_MEASURES)
    _studio(ctx, files)
    _historical_band(ctx, a7_data)
    _power(ctx, a7_data)
    _partitions(ctx)
    _exposure_refused(ctx, files)
    w = ctx.worker()
    try:
        ses = RSession(w, ctx.dir("session"))

        def fit(key, roles, opts=None, d=None):
            res, _ = run_analysis(ses, d or ds, BY_KEY[key], roles, opts or {})
            if res.status.value not in ("ok", "warning"):
                raise RuntimeError(f"{key} fit failed: {res.messages}")
            return res

        _fresh_band(ctx, fit)
        _offset_once(ctx, w)
        _validation(ctx, w, ses, files)
        _predictions(ctx, w, fit, ds, files)
        _rm_cells(ctx, fit, files)
    finally:
        w.stop()


# ---- EXT-A6-01 / decision 8: the Studio in the application's own Qt ------------------------------------------------------
STUDIO_CHECKS = [
    ("A7.studio.save_click", "EXT-A6-01: a real click on Save plot opens the naming dialog and saves"),
    ("A7.studio.save_shortcut", "EXT-A6-01: Ctrl+Shift+S opens the naming dialog and saves"),
    ("A7.studio.cancel_blank", "EXT-A6-01: cancel / blank name save nothing, visibly"),
    ("A7.studio.bool_name_refused", "EXT-A6-01: a Boolean name (clicked(bool)) is refused"),
    ("A7.studio.favourite", "EXT-A6-01: favourite by button and Ctrl+D"),
    ("A7.studio.reopen", "EXT-A6-01: save / reopen restores plots and favourite, no refit"),
    ("A7.d8.metadata_prompt", "Decision 8: plot-metadata-only prompt"),
]


def _rebind(swaps: dict) -> None:
    """Replace every module binding of the given functions in the application ({function: replacement}); also the
    `from ... import run_analysis` copies held by the GUI pages, so no route can fit unnoticed."""
    import sys

    for name, mod in list(sys.modules.items()):
        if not name.startswith("statexplore") or mod is None:
            continue
        for attr, v in list(vars(mod).items()):
            for f, g in swaps.items():
                if v is f:
                    setattr(mod, attr, g)


def _restore(blocked: dict) -> None:
    """Undo _rebind(blocked): every binding that holds a replacement gets its original function back."""
    if blocked:
        _rebind({g: f for f, g in blocked.items()})


def _wait(app, cond, timeout: float, what: str, state=None) -> None:
    """Wait for cond(); on timeout the error also records `state()` (FAUD-12: a stall must be diagnosable)."""
    from PySide6.QtCore import QEventLoop

    t0 = time.monotonic()
    while not cond():
        app.processEvents(QEventLoop.AllEvents, 50)
        if time.monotonic() - t0 > timeout:
            extra = ""
            if state is not None:
                try:
                    extra = "; state at timeout: " + str(state())
                except Exception as e:  # noqa: BLE001 - diagnostics never mask the timeout
                    extra = f"; state unavailable ({type(e).__name__}: {e})"
            raise TimeoutError("timed out waiting for " + what + extra)
        time.sleep(0.01)


def _studio(ctx, files) -> None:
    _guarded(ctx, STUDIO_CHECKS, lambda check: _studio_steps(ctx, files, check))


def _studio_steps(ctx, files, check) -> None:   # noqa: C901 - one linear GUI scenario
    from ..core import profile

    if not os.environ.get("QT_QPA_PLATFORM"):
        from PySide6.QtWidgets import QApplication

        if QApplication.instance() is None:
            os.environ["QT_QPA_PLATFORM"] = "offscreen"     # no window flashes during the kit run
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QInputDialog, QMessageBox

    app = QApplication.instance() or QApplication([])
    # the kit never touches the owner's settings / recovery folders: an isolated profile inside the run's work folder
    old_profile = os.environ.get(profile.PROFILE_ENV)
    profile.set_profile_dir(ctx.dir("studio_profile"))
    import statexplore.analysis.framework as F
    import statexplore.analysis.mixed as MX
    import statexplore.analysis.survey as SV
    import statexplore.viz.predict as PR

    from ..analysis.builders import BY_KEY
    from ..core.project import Project
    from ..gui.main_window import PLOT_METADATA_ONLY_PROMPT, SECTIONS, MainWindow
    from ..gui.state import AppState

    names: list = []
    asked: list[str] = []
    boxes: list[tuple[str, str]] = []
    answers: list = []

    def get_text(parent, title, label, *a, **k):
        asked.append(str(title))
        return names.pop(0) if names else ("", False)

    def box(kind):
        def f(parent, title, text, *a, **k):
            boxes.append((kind, str(text)))
            return answers.pop(0) if answers else QMessageBox.Ok
        return staticmethod(f)
    saved_attrs = {k: QMessageBox.__dict__.get(k) for k in ("information", "warning", "question", "critical")}
    saved_text = QInputDialog.__dict__.get("getText")
    fitting = [F.run_analysis, MX.run, SV.run, PR.build]     # every model fit / prediction-grid entry point
    blocked: dict = {}
    windows = []
    QInputDialog.getText = staticmethod(get_text)
    for k in saved_attrs:
        setattr(QMessageBox, k, box(k))
    try:
        def window():
            w = MainWindow(AppState())
            w.resize(1536, 864)
            w.show()
            QTest.qWaitForWindowExposed(w, 5000)
            activate(w)
            windows.append(w)
            return w

        def activate(w):
            """Keyboard shortcuts reach only the ACTIVE window (as for a user at the screen)."""
            w.raise_()
            w.activateWindow()
            QTest.qWaitForWindowActive(w, 5000)
            app.processEvents()

        def studio(w):
            w.sidebar.setCurrentRow(SECTIONS.index("Visualization Studio"))
            app.processEvents()
            page = w.pages["Visualization Studio"]
            page.activateWindow()
            return page

        def key(widget, k, mods):
            activate(widget.window())
            widget.setFocus(Qt.OtherFocusReason)
            app.processEvents()
            QTest.keyClick(widget, k, mods)
            app.processEvents()

        def draw(page):
            page.generate()
            _wait(app, lambda: bool(page.last) and page.last.get("folder") == page._workdir / f"g{page.generation}",
                  300, "the Studio drawing")
            _wait(app, page.save_btn.isEnabled, 30, "the Save button")

        def bars(page):
            page.mode.setCurrentIndex(page.mode.findData("raw"))
            page.ptype.setCurrentIndex(page.ptype.findData("bar"))
            page.role_combo["x"].setCurrentIndex(page.role_combo["x"].findData("g"))
            app.processEvents()

        def select(page, name):
            page.saved_filter.setCurrentIndex(page.saved_filter.findData("saved"))
            rows = [page.saved.item(i).text() for i in range(page.saved.count())]
            page.saved.setCurrentRow(next(i for i, t in enumerate(rows) if name in t))
            app.processEvents()

        ds = _imp(files["a7_main.csv"], MAIN_MEASURES)
        w = window()
        st = w.state
        st.set_project(Project(ds))
        path = ctx.dir("studio") / "a7_studio.sxp"
        if not w._save_to(path):
            raise RuntimeError("the new project could not be saved")
        res, _ = F.run_analysis(st.r_session(), ds, BY_KEY["lm"], {"dependent": ["y"], "predictors": ["x"]}, {})
        st.add_result(res, {})
        if not (w._save_to(path) and not st.dirty):
            raise RuntimeError("the project with its lm result could not be saved")
        page = studio(w)
        saved = lambda: st.project.settings.get("viz", {}).get("saved", [])  # noqa: E731
        # --- decision 8: a drawing alone is plot metadata only (recent list); its own prompt; Cancel keeps everything
        bars(page)
        draw(page)
        meta_only = (st.dirty, st.plot_metadata_only, w.windowTitle().endswith("*"))
        answers.append(QMessageBox.Cancel)
        cancel = w._confirm_discard()
        d8_box = boxes[-1] if boxes else None
        # --- EXT-A6-01: the real click (Qt emits clicked(False); before alpha.7 it reached save_plot(name=False))
        names.append(("a7 bars", True))
        QTest.mouseClick(page.save_btn, Qt.LeftButton)
        app.processEvents()
        check("A7.studio.save_click", "EXT-A6-01: a real click on 'Save plot to project' opens the naming dialog once, "
              "saves the named plot, lists it at once (Saved filter, selected) and says so in the status line",
              (["Save plot"], ["a7 bars"], "saved", 1, True),
              (list(asked), [r["name"] for r in saved()], page.saved_filter.currentData(), page.saved.count(),
               "a7 bars" in page.status.text() and "Saved" in page.status.text()), evidence=page.status.text())
        names[:] = [("a7 second", True)]
        key(page.gen_btn, Qt.Key_S, Qt.ControlModifier | Qt.ShiftModifier)
        check("A7.studio.save_shortcut", "EXT-A6-01: Ctrl+Shift+S (through the shortcut map) opens the naming dialog "
              "and saves", (["Save plot"] * 2, ["a7 bars", "a7 second"], 2),
              (list(asked), [r["name"] for r in saved()], page.saved.count()))
        names[:] = [("ignored", False)]
        QTest.mouseClick(page.save_btn, Qt.LeftButton)
        app.processEvents()
        cancelled = (len(saved()), "cancel" in page.status.text().lower())
        names[:] = [("   ", True)]
        nb = len(boxes)
        QTest.mouseClick(page.save_btn, Qt.LeftButton)
        app.processEvents()
        blank = (len(saved()), [k for k, t in boxes[nb:] if "name" in t.lower()])
        check("A7.studio.cancel_blank", "EXT-A6-01 negative: Cancel saves nothing (status says cancelled); a blank name "
              "saves nothing and shows a warning", ((2, True), (2, ["warning"])), (cancelled, blank),
              evidence=page.status.text())
        e_bool = _err(lambda: page.save_plot(False))
        n_asked = len(asked)
        named = page.save_plot("a7 programmatic")
        check("A7.studio.bool_name_refused", "EXT-A6-01 negative: save_plot(False) (what clicked(bool) delivered) is a "
              "TypeError, never a name; the programmatic named save still works without a dialog",
              ("TypeError", True, n_asked, "a7 programmatic"),
              (e_bool.split(":")[0], named, len(asked), saved()[-1]["name"]), evidence=e_bool)
        # a fitted panel of the stored result (no refit) saved by the button too
        page.mode.setCurrentIndex(page.mode.findData("result"))
        page.result_combo.setCurrentIndex(page.result_combo.findData(res.id))
        page.panel_combo.setCurrentIndex(next(i for i in range(page.panel_combo.count())
                                              if page.panel_combo.itemText(i).startswith("Fitted relationship")))
        app.processEvents()
        draw(page)
        fit_pid = page.last["payload"].payload_id
        names[:] = [("a7 fit line", True)]
        QTest.mouseClick(page.save_btn, Qt.LeftButton)
        app.processEvents()
        bar_pid = next(r["payload_id"] for r in saved() if r["name"] == "a7 bars")
        # favourite by button and by Ctrl+D (on, then off)
        select(page, "a7 fit line")
        QTest.mouseClick(page.fav_btn, Qt.LeftButton)
        app.processEvents()
        fav = {r["name"]: bool(r.get("favourite")) for r in saved()}
        select(page, "a7 bars")
        key(page.saved, Qt.Key_D, Qt.ControlModifier)
        on = bool(next(r for r in saved() if r["name"] == "a7 bars").get("favourite"))
        key(page.saved, Qt.Key_D, Qt.ControlModifier)
        off = bool(next(r for r in saved() if r["name"] == "a7 bars").get("favourite"))
        page.saved_filter.setCurrentIndex(page.saved_filter.findData("favourites"))
        app.processEvents()
        shown = [page.saved.item(i).text() for i in range(page.saved.count())]
        check("A7.studio.favourite", "EXT-A6-01: the Favourite button marks the fitted plot (star); Ctrl+D toggles "
              "another on and off; the Favourites filter shows exactly the favourite",
              (True, False, True, False, 1, True),
              (fav.get("a7 fit line"), fav.get("a7 bars"), on, off, len(shown), bool(shown) and shown[0].startswith("★ a7 fit line")),
              evidence=json.dumps(shown, ensure_ascii=False))
        # --- save, then a NEW window ("restart") opens the project; nothing may be refitted
        ok_save = w._save_to(path) and not st.dirty
        result_ids = [r.id for r in st.project.results]
        want = [(r["name"], bool(r.get("favourite"))) for r in saved()]

        def boom(f):
            def refused(*a, **k):
                raise AssertionError(f"an implicit model fit / prediction grid was started ({f.__module__}.{f.__name__})")
            return refused
        blocked.update({f: boom(f) for f in fitting})
        _rebind(blocked)
        nb = len(boxes)
        w2 = window()
        w2.open_project(str(path))
        app.processEvents()
        opened_clean = not w2.state.dirty
        page2 = studio(w2)
        got = [(r["name"], bool(r.get("favourite"))) for r in w2.state.project.settings["viz"]["saved"]]
        redrawn = {}
        for name, pid in (("a7 fit line", fit_pid), ("a7 bars", bar_pid)):
            select(page2, name)
            key(page2.saved, Qt.Key_Return, Qt.NoModifier)
            _wait(app, lambda pid=pid: bool(page2.last) and page2.last["payload"].payload_id == pid, 300,
                  f"the saved plot {name}", state=lambda: {
                      "status": page2.status.text(), "generation": page2.generation,
                      "available": page2.available, "last": bool(page2.last),
                      "r_busy": getattr(w2.state, "_r_busy", None), "dirty": w2.state.dirty,
                      # v1.5 (A09, F140-QUAL-01): diagnostics only - the page's redraw pipeline at the timeout
                      "redraw": list(getattr(page2, "redraw_log", []))[-12:]})
            redrawn[name] = page2.snapshot_problem() == ""
        stale = [t for k, t in boxes[nb:] if "changed since" in t]
        check("A7.studio.reopen", "EXT-A6-01: project saved; a new window opens it: saved names and the favourite are "
              "restored, both saved plots redraw with their identical payload ids from the current data, no stale-data "
              "notice, the results are unchanged and nothing is refitted (model fitting / grid code patched to fail); the "
              "opened project is clean and redrawing changes at most the plot list (decision 8)",
              (True, want, {"a7 fit line": True, "a7 bars": True}, [], result_ids, True, False),
              (ok_save, got, redrawn, stale, [r.id for r in w2.state.project.results], opened_clean,
               w2.state.dirty and not w2.state.plot_metadata_only))
        _restore(blocked)
        blocked.clear()
        # --- decision 8: an analytical change is NOT reported as plot metadata
        st.mark_plot_metadata_changed()
        st.notify_metadata_changed()
        analytic = (st.dirty, st.plot_metadata_only)
        answers.append(QMessageBox.Cancel)
        w._confirm_discard()
        generic = boxes[-1][1] if boxes else None
        check("A7.d8.metadata_prompt", "Decision 8: drawing a plot is a plot-metadata-only change (dirty, title *); the "
              "prompt is the plot-list text ('No data, model fit, sample or result changed') and Cancel keeps "
              "everything; an analytical change is not plot metadata and gets the generic prompt",
              ((True, True, True), False, ("question", PLOT_METADATA_ONLY_PROMPT), (True, False),
               "Save the current project first?"),
              (meta_only, cancel, d8_box, analytic, generic),
              ok=meta_only == (True, True, True) and cancel is False and d8_box == ("question", PLOT_METADATA_ONLY_PROMPT)
              and "No data, model fit, sample or result changed" in PLOT_METADATA_ONLY_PROMPT
              and analytic == (True, False) and generic == "Save the current project first?")
    finally:
        _restore(blocked)
        for k, v in saved_attrs.items():
            if v is not None:
                setattr(QMessageBox, k, v)
            else:
                try:
                    delattr(QMessageBox, k)
                except AttributeError:
                    pass
        if saved_text is not None:
            QInputDialog.getText = saved_text
        else:
            try:
                del QInputDialog.getText
            except AttributeError:
                pass
        for w in windows:
            try:
                w.state.dirty = False
                w.pages["Visualization Studio"].cleanup()
                w.state.shutdown_r()
                w.close()
                w.deleteLater()
            except Exception:       # noqa: BLE001 - cleanup only
                pass
        app.processEvents()
        if old_profile is None:
            os.environ.pop(profile.PROFILE_ENV, None)
        else:
            os.environ[profile.PROFILE_ENV] = old_profile


# ---- EXT-A3-03 ------------------------------------------------------------------------------------------------------------
def _historical_band(ctx, a7_data) -> None:
    from ..analysis import plots as std
    from ..core.schema import AnalysisResult
    from ..viz import payload as P
    from ..viz.binding import verify_result

    b = a7_data.ATA108_JSON.encode("ascii")
    if hashlib.sha256(b).hexdigest() != a7_data.ATA108_SHA256:
        for cid in ("A7.band.historical_withheld", "A7.band.edited_bound_refused"):
            ctx.check(cid, "EXT-A3-03: genuine ATA-108 record", a7_data.ATA108_SHA256, "embedded record changed")
        return
    d = json.loads(b)
    try:
        g = d["values"]["plot_data"]["grid"]
        res = AnalysisResult.from_dict(copy.deepcopy(d))
        bad, done = verify_result(AnalysisResult.from_dict(copy.deepcopy(d)))
        lb = next(p for p in P.fitted_payloads(res) if p.plot_type == "fitted_line_band")
        fit = next(ly for ly in lb.layers if ly.id == "fit")
        got = (d["kind"], "vcov" in d["values"]["plot_data"], bad, any("WITHHELD" in c and c.startswith("NOT verified") for c in done),
               std.BAND_UNVERIFIED in std.band_withheld(res), [ly.id for ly in lb.layers], fit.rows["y"] == g["fit"],
               P.check(lb), res.to_dict()["tables"] == d["tables"])
    except Exception as e:      # noqa: BLE001
        got = f"{type(e).__name__}: {e}"
    ctx.check("A7.band.historical_withheld", "EXT-A3-03: the genuine alpha.3 ATA-108 robust result (no stored covariance) "
              "stays readable: verification passes with the band declared NOT verified / WITHHELD "
              "(BAND-UNVERIFIED-NO-COVARIANCE); the fitted line is drawn, the band is not; its tables are unchanged",
              ("lm_robust", False, [], True, True, ["fit"], True, [], True), got, kind="app",
              evidence=a7_data.ATA108_SOURCE)

    def mutated(fn):
        m = copy.deepcopy(d)
        fn(m["values"]["plot_data"]["grid"])
        bad, _ = verify_result(AnalysisResult.from_dict(copy.deepcopy(m)))
        return bool(bad), _err(lambda: P.fitted_payloads(AnalysisResult.from_dict(m))).split(":")[0], (bad or [""])[0][:160]
    edits = {"reviewer_lo_1048.38621272": lambda g: g["lo"].__setitem__(0, 1048.38621272),
             "hi_below_fit": lambda g: g["hi"].__setitem__(5, g["fit"][5] - 0.1),
             "one_bound_missing": lambda g: g["lo"].__setitem__(2, None),
             "nan_bound": lambda g: g["hi"].__setitem__(2, float("nan")),
             "widened_band": lambda g: (g["lo"].__setitem__(3, g["lo"][3] - 0.5), g["hi"].__setitem__(3, g["hi"][3] + 0.5))}
    got = {k: mutated(f) for k, f in edits.items()}
    ctx.check("A7.band.edited_bound_refused", "EXT-A3-03 negative: the reviewer's edited lower bound 1048.38621272 "
              "(estimate 48.38621272), a bound below / above the fit, a one-sided missing bound, a NaN bound and a "
              "widened band are refused by verification and by the Studio (PayloadError)",
              {k: (True, "PayloadError") for k in edits}, {k: v[:2] for k, v in got.items()},
              evidence=json.dumps({k: v[2] for k, v in got.items()}))


def _fresh_band(ctx, fit) -> None:
    from ..analysis import plots as std
    from ..viz import payload as P
    from ..viz.binding import verify_result

    try:
        res = fit("lm_robust", {"dependent": ["y"], "predictors": ["x"]}, {"hc_type": "HC3"})
        pd_ = res.values["plot_data"]
        lb = next(p for p in P.fitted_payloads(res) if p.plot_type == "fitted_line_band")
        band = next((ly for ly in lb.layers if ly.id == "band"), None)
        dd = res.to_dict()
        gg = dd["values"]["plot_data"]["grid"]
        gg["lo"][0] = gg["fit"][0] + (gg["fit"][0] - gg["lo"][0]) * 0.5
        got = (pd_.get("vcov") is not None, std.band_withheld(res), verify_result(res)[0],
               std.legacy_band_problems(pd_, pd_["grid"]), band is not None and band.rows["lo"] == pd_["grid"]["lo"],
               bool(verify_result(type(res).from_dict(dd))[0]))
    except Exception as e:      # noqa: BLE001
        got = f"{type(e).__name__}: {e}"
    ctx.check("A7.band.fresh_robust", "EXT-A3-03 positive: a fresh lm_robust HC3 fit stores its covariance; its band is "
              "verified (no problems, also by the possibility checks) and drawn; an edit of its band is refused",
              (True, "", [], [], True, True), got, kind="app+R")


# ---- EXT-A3-07 ------------------------------------------------------------------------------------------------------------
def _power(ctx, a7_data) -> None:
    from ..design import power as PW

    bad_values = {"true": True, "false": False, "text": "0.5", "none": None, "nan": float("nan"), "inf": float("inf"),
                  "-inf": -float("inf"), "huge_int": 10 ** 400, "complex": 1 + 2j}
    entries = {"power": lambda s: PW.power(s, 50), "solve_n": PW.solve_n, "mde": lambda s: PW.mde(s, 50),
               "curve": lambda s: PW.curve(s, 4, 100), "report": lambda s: PW.report(s, 50),
               "r_code": lambda s: PW.r_code(s, 50)}
    got: dict[str, Any] = {}
    for label, v in bad_values.items():
        got[f"effect={label}"] = sorted({_err(lambda f=f, v=v: f(PW.DesignSpec("two_t", v))).split(":")[0] for f in entries.values()})
        got[f"alpha={label}"] = sorted({_err(lambda f=f, v=v: f(PW.DesignSpec("two_t", 0.5, alpha=v))).split(":")[0] for f in entries.values()})
        if v is not None:
            got[f"explicit_effect={label}"] = [_err(lambda v=v: PW.power(PW.DesignSpec("two_t", 0.5), 50, v)).split(":")[0]]
            got[f"n={label}"] = [_err(lambda v=v: PW.power(PW.DesignSpec("two_t", 0.5), v)).split(":")[0]]
    ctx.check("A7.power.invalid_inputs", "EXT-A3-07: Boolean, text, None, NaN, infinite, huge-integer and complex effect "
              "/ alpha / explicit effect / n are controlled DesignError refusals in power, solve_n, mde, curve, report and "
              "r_code (never TypeError / OverflowError / a number)", {k: ["DesignError"] for k in got}, got)
    import scipy.stats as sst

    pinned = {}
    for design, kw, n, pw, min_n, mde in a7_data.POWER_PINNED:
        s = PW.DesignSpec(design, **kw)
        pinned[design] = (repr(PW.power(s, n)) == pw, PW.solve_n(s).min_n == min_n, repr(PW.mde(s, n)[0]) == mde)
    # independent: two-sample t power (equal groups of n, two-sided) from the noncentral t distribution
    n, d = 64, 0.5
    df, ncp = 2 * n - 2, d * math.sqrt(n / 2)
    tc = sst.t.ppf(0.975, df)
    ind = float(sst.nct.sf(tc, df, ncp) + sst.nct.cdf(-tc, df, ncp))
    app = PW.power(PW.DesignSpec("two_t", 0.5), n)
    null = PW.power(PW.DesignSpec("two_t", 0.5).validate(), 50, 0)
    ctx.check("A7.power.reference_values", "EXT-A3-07: valid values unchanged: 8 alpha.6 reference designs (power, "
              "minimal n, MDE; repr bit for bit); two-sample t power at d = 0.5, n = 64 per group = SciPy noncentral t "
              "(1e-10); the null effect stays computable through power() (= alpha 0.05)",
              ({k: (True, True, True) for k in pinned}, True, True),
              (pinned, abs(app - ind) <= 1e-10, abs(null - 0.05) <= 1e-12), tol="bit for bit; abs 1e-10 / 1e-12",
              evidence=f"app {app!r}, SciPy {ind!r}, null {null!r}")


# ---- EXT-A4-21 ------------------------------------------------------------------------------------------------------------
def _units(kind: str):
    import numpy as np
    import pandas as pd

    if kind == "rows":
        return pd.DataFrame({"row_id": np.arange(1, 41), "participant": [str(i) for i in range(1, 41)], "cluster": ""})
    if kind == "participant":
        rid = np.arange(1, 61)
        return pd.DataFrame({"row_id": rid, "participant": [repr(("id", (i - 1) // 3)) for i in rid], "cluster": ""})
    rows = []
    r = 0
    for c in range(6):
        for p in range(4):
            for _ in range(2):
                r += 1
                rows.append((r, repr(("c", c, "id", p)), repr(("c", c))))
    return pd.DataFrame(rows, columns=["row_id", "participant", "cluster"])


PLANS = {"rows": ("rows", dict(target="rows", modes=["holdout", "cv", "bootstrap"], k=4, repeats=2, B=3)),
         "participant": ("participant", dict(target="participant", modes=["holdout", "cv", "bootstrap"], k=5, B=3)),
         "cluster": ("cluster", dict(target="cluster", modes=["holdout", "cv", "bootstrap"], k=3, B=3)),
         "participant_in_cluster": ("cluster", dict(target="participant_in_cluster", modes=["holdout", "cv", "bootstrap"], k=2, B=3))}


def _plan(name: str):
    from ..discovery import validate as V

    kind, kw = PLANS[name]
    u = _units(kind)
    cfg = V.ValidationConfig(**kw)
    splits = V.make_splits(u, cfg)
    units = [{"row_id": int(r), "participant": p, "cluster": c} for r, p, c in zip(u.row_id, u.participant, u.cluster)]
    return u, cfg, units, V.manifest_records(u, splits), V.draw_records(V.make_draws(u, cfg)), splits


def _partitions(ctx) -> None:
    from ..discovery import partition as PV
    from ..discovery import validate as V

    def ids(problems):
        return sorted({p[1:p.index("]")] for p in problems})

    def checks(findings):
        return sorted({f.check for f in findings})
    try:
        u, cfg, units, man, draws, splits = _plan("rows")
        ho = next(s for s in splits if s["id"] == "holdout")
        cv = next(s for s in splits if s["id"] == "cv1")
        r0 = int(u["row_id"].iloc[0])
        pu, pcfg, punits, pman, _, psplits = _plan("participant")
        pf = dict(psplits[0]["folds"]); del pf[int(pu["row_id"].iloc[5])]

        def m_edit(fn):
            m = copy.deepcopy(man)
            fn(m)
            return checks(PV.verify_manifest(units, m, cfg.to_dict()))
        i_test = next(i for i, r in enumerate(man) if r["split"] == "holdout" and r["fold"] == 0)
        i_first = next(i for i, r in enumerate(man) if r["split"] == "holdout")
        got = {
            "helper.extra_rows": ids(V.check_split(u, dict(ho, folds={**ho["folds"], 9999: 1}), "rows", k=cfg.k)),
            "helper.missing_rows": ids(V.check_split(pu, dict(psplits[0], folds=pf), "participant", k=pcfg.k)),
            "helper.empty_parts": ids(V.check_split(u, dict(ho, folds={r: 1 for r in ho["folds"]}), "rows"))
            + ids(V.check_split(u, dict(ho, folds={r: 0 for r in ho["folds"]}), "rows")),
            "helper.illegal_fold": ids(V.check_split(u, dict(cv, folds={**cv["folds"], r0: 99}), "rows", k=cfg.k)),
            "verifier.fold_0.9": m_edit(lambda m: m[i_test].__setitem__("fold", 0.9)),
            "verifier.fold_False": m_edit(lambda m: m[i_test].__setitem__("fold", False)),
            "verifier.row_id_1.9": m_edit(lambda m: m[i_first].__setitem__("row_id", m[i_first]["row_id"] + 0.9)),
            "verifier.row_id_missing": m_edit(lambda m: m[i_first].pop("row_id")),
        }
    except Exception as e:      # noqa: BLE001
        got = f"{type(e).__name__}: {e}"
    want = {"helper.extra_rows": ["id.unexpected"], "helper.missing_rows": ["id.missing"],
            "helper.empty_parts": ["fold.empty_train", "fold.empty_test"], "helper.illegal_fold": ["fold.illegal"],
            "verifier.fold_0.9": ["fold.malformed"], "verifier.fold_False": ["fold.malformed"],
            "verifier.row_id_1.9": ["id.malformed", "id.missing"], "verifier.row_id_missing": ["id.malformed", "id.missing"]}
    ok = isinstance(got, dict) and set(got) == set(want) and all(
        got[k] == want[k] if k.startswith("helper.") and k != "helper.illegal_fold" else set(want[k]) <= set(got[k])
        for k in want) and set(got["helper.illegal_fold"]) <= {"fold.illegal", "fold.empty_test"} \
        and set(got["verifier.fold_0.9"]) <= {"fold.malformed", "id.missing", "fold.empty_test"}
    ctx.check("A7.partition.adverse", "EXT-A4-21: the 8 adverse controls are refused with their check ids: inherited "
              "helper extra / missing / empty / illegal partitions; new verifier fold 0.9, fold False, row id 1.9, "
              "missing row id (never coerced, no uncontrolled KeyError)", want, got, ok=ok)
    try:
        valid = {}
        for name in PLANS:
            u, cfg, units, man, draws, splits = _plan(name)
            valid[name] = ([p for sp in splits for p in V.check_split(u, sp, cfg.target, k=cfg.k)],
                           checks(PV.verify_manifest(units, man, cfg.to_dict())), checks(PV.verify_draws(units, draws, cfg.to_dict())))
        import pandas as pd

        times = {i: float((i - 1) % 6) for i in range(1, 61)}
        u = pd.DataFrame({"row_id": list(times), "participant": [repr(("id", (i - 1) // 6)) for i in times], "cluster": ""})
        cfg = V.ValidationConfig(target="forecast", modes=["time"], time_cuts=[3.0, 4.0])
        sp = V.make_splits(u, cfg, times)
        units = [{"row_id": int(r), "participant": p, "cluster": c} for r, p, c in zip(u.row_id, u.participant, u.cluster)]
        valid["temporal"] = (V.check_split(u, sp[0], "forecast", times, cuts=cfg.time_cuts),
                             checks(PV.verify_manifest(units, V.manifest_records(u, sp), cfg.to_dict(), times)), [])
        leak = dict(sp[0], folds={**sp[0]["folds"], next(r for r, t in times.items() if t == 5.0): 0})
        chron = ids(V.check_split(u, leak, "forecast", times))
    except Exception as e:      # noqa: BLE001
        valid, chron = f"{type(e).__name__}: {e}", None
    ctx.check("A7.partition.valid", "EXT-A4-21 positive: valid ordinary, grouped (participant, cluster, participants in "
              "clusters), bootstrap and temporal plans pass the inherited helper, the manifest and draw verifiers; the "
              "design-aware time rule still refuses a later row in training",
              ({k: ([], [], []) for k in list(PLANS) + ["temporal"]}, ["time.chronology"]), (valid, chron))


# ---- decision 2 -----------------------------------------------------------------------------------------------------------
def _exposure_refused(ctx, files) -> None:
    from ..discovery.space import EXPOSURE_CAPABILITIES, SearchSettings, SearchSpaceError, validate_settings

    ds = _imp(files["a7_main.csv"], MAIN_MEASURES)

    def cap(outcome, **kw):
        try:
            return validate_settings(ds, SearchSettings(outcome, ["x"], exposure="t", strategy="main", **kw))
        except SearchSpaceError as e:
            return getattr(e, "capability", None) or f"no capability: {e}"
        except Exception as e:      # noqa: BLE001
            return f"{type(e).__name__}: {e}"
    got = {"poisson": cap("cnt", family="poisson"), "gamma": cap("gy", family="gamma"),
           "gaussian": cap("gy", family="gaussian"), "inferred_family": cap("gy"),
           "longitudinal_poisson": cap("cnt", family="poisson", participant="pid")}
    want = {"poisson": "poisson", "gamma": "amd.exposure.gamma", "gaussian": "amd.exposure.family",
            "inferred_family": "amd.exposure.family", "longitudinal_poisson": "amd.exposure.longitudinal"}
    try:
        gamma_plain = validate_settings(ds, SearchSettings("gy", ["x"], family="gamma", strategy="main"))
    except Exception as e:      # noqa: BLE001
        gamma_plain = f"{type(e).__name__}: {e}"
    ctx.check("A7.amd.exposure_refused", "Decision 2: an exposure is accepted for an ordinary Poisson search; Gamma, "
              "non-count and longitudinal exposure searches are refused with their capability ids; Gamma without "
              "exposure stays Gamma (no family substitution)", (want, True, "gamma"),
              (got, all(v in EXPOSURE_CAPABILITIES for k, v in want.items() if k != "poisson"), gamma_plain))


def _offset_once(ctx, w) -> None:
    import re

    from ..discovery import rcode

    try:
        src = rcode.DISCOVERY_HELPERS
        add = re.search(r"^sx_add <- function.*$", src, re.M).group(0)
        off = re.search(r"^sx_offf <- function\(f\) \{.*?^\}", src, re.M | re.S).group(0)
        code = "\n".join([add, "sx_glm4 <- function() TRUE", 'sx_disc_exposure <- "t"', off,
                          "f1 <- sx_offf(y ~ x); f2 <- sx_offf(f1)",
                          'e <- tryCatch({sx_offf(y ~ x + offset(log(u))); "accepted"}, error = function(e) conditionMessage(e))',
                          'sx_disc_exposure <- ""; f0 <- sx_offf(y ~ x)',
                          'sx_result <- list(n1 = length(attr(terms(f1), "offset")), n2 = length(attr(terms(f2), "offset")),'
                          ' f2 = paste(deparse(f2), collapse = " "), second = e, f0 = paste(deparse(f0), collapse = " "))'])
        r = w.run(code, timeout=60).result
        got = (r["n1"], r["n2"], "offset(log(t))" in r["f2"], "exactly once" in str(r["second"]), "offset" in r["f0"])
    except Exception as e:      # noqa: BLE001
        got = f"{type(e).__name__}: {e}"
    ctx.check("A7.amd.offset_once", "Decision 2: the shipped AMD offset helper adds offset(log(exposure)) exactly once "
              "(applied twice: still one); a formula with a second, different offset is refused ('exactly once'), never "
              "summed; no exposure: no offset", (1, 1, True, True, False), got, kind="app+R")


# ---- decision 1 -----------------------------------------------------------------------------------------------------------
def _cat_by_hand(y: list[int], P: list[list[float]], ordinal: bool) -> dict[str, float]:
    """Independent, loop-based metric definitions (not the application's vectorised code)."""
    n, K = len(y), len(P[0])
    ll = br = rps = acc = 0.0
    for yi, p in zip(y, P):
        ll -= math.log(min(max(p[yi - 1], 1e-12), 1 - 1e-12))
        br += sum((p[k] - (1.0 if k == yi - 1 else 0.0)) ** 2 for k in range(K))
        c = o = s = 0.0
        for k in range(K - 1):
            c += p[k]
            o += 1.0 if k == yi - 1 else 0.0
            s += (c - o) ** 2
        rps += s / (K - 1)
        acc += 1.0 if max(range(K), key=lambda k: (p[k], -k)) == yi - 1 else 0.0
    out = {"log_loss": ll / n, "Brier_multiclass": br / n, "accuracy": acc / n}
    if ordinal:
        out["ranked_probability_score"] = rps / n
    return out


def _validation(ctx, w, ses, files) -> None:
    from ..discovery import validate as V
    from ..discovery.engine import create_run, execute, results_frame
    from ..discovery.space import SearchSettings

    path = files["a7_cat.csv"]
    for family, cid, measure, extra, pkg, tol_p, fitcode, metrics in (
            ("ordinal", "A7.amd.ordinal_metrics", "ordinal", {}, ["ordinal"], 1e-5,
             "d$y <- factor(d$y, levels = 1:3, ordered = TRUE); m <- ordinal::clm(y ~ x + g, data = d[train, ])\n"
             "p <- stats::predict(m, newdata = d[test, c('x', 'g')], type = 'prob')$fit",
             ("log_loss", "Brier_multiclass", "ranked_probability_score", "accuracy")),
            ("multinomial", "A7.amd.multinomial_metrics", "nominal", {"reference": 3.0}, ["nnet"], 1e-4,
             "d$y <- factor(d$y, levels = 1:3); m <- nnet::multinom(y ~ x + g, data = d[train, ], trace = FALSE, "
             "maxit = 1000, reltol = 1e-14)\np <- stats::predict(m, newdata = d[test, c('x', 'g')], type = 'probs')",
             ("log_loss", "Brier_multiclass", "accuracy"))):
        try:
            ds = _imp(path, {"y": measure, "x": "continuous", "g": "nominal", "z": "continuous"})
            run = create_run(ds, SearchSettings(outcome="y", candidates=["x", "g", "z"], workers=1, max_models=None,
                                                max_minutes=None, family=family, strategy="main", **extra))
            execute(run, ds, workdir=ctx.dir(f"amd_{family}"))
            rf = results_frame(run)
            idx = int(rf[rf["formula"] == "y ~ x + g"].iloc[0]["idx"])
            cfg = V.ValidationConfig(target="rows", modes=["holdout"], pipeline="fixed", seed=7, candidate=idx)
            refused = V.refusals(run, cfg)
            v = V.ValidationRunner(ses, ds, run, cfg).execute()
            test = sorted({int(r["row_id"]) for r in v["manifest"] if r["split"] == "holdout" and r["fold"] == 1})
            train = sorted({int(r["row_id"]) for r in v["manifest"] if r["split"] == "holdout" and r["fold"] == 0})
            probs: dict[int, list[float]] = {}
            for r in sorted(v["class_probs"], key=lambda r: (r["row_id"], r["class_index"])):
                probs.setdefault(int(r["row_id"]), []).append(float(r["probability"]))
            pred = {int(r["row_id"]): r for r in v["predictions"]}
            o = _oracle(w, f"d <- utils::read.csv('{path.as_posix()}')\ntrain <- c({', '.join(map(str, train))})\n"
                           f"test <- c({', '.join(map(str, test))})\n{fitcode}\n"
                           "list(p = unname(as.vector(t(p))), y = as.integer(d$y[test]))", pkg)
            orp = [list(o["p"][i * 3:(i + 1) * 3]) for i in range(len(test))]
            got_p = [probs.get(r, [math.nan] * 3) for r in test]
            y = [int(pred[r]["observed"]) for r in test]
            perf = next(p for p in v["performance"] if p["split"] == "holdout" and p["weighting"] == "fold")
            mine, ref = _cat_by_hand(y, got_p, family == "ordinal"), _cat_by_hand(y, orp, family == "ordinal")
            got = {"status": v["status"], "refusals": refused, "classes": v["classes"], "metric_kind": v["metric_kind"],
                   "rows": (len(test), len(probs), len(pred)), "observed = data": y == [int(x) for x in o["y"]],
                   "probabilities = independent refit": all(_close(a, b, 0, tol_p) for a, b in zip(got_p, orp)),
                   "sum to one": all(abs(math.fsum(p) - 1) < 1e-9 for p in got_p),
                   "metrics = recomputation": all(abs(perf[m] - mine[m]) <= 1e-10 * max(1, abs(mine[m])) for m in metrics),
                   "metrics = independent refit": all(abs(perf[m] - ref[m]) <= 1e-3 * max(1, abs(ref[m])) for m in metrics
                                                      if m != "accuracy"),
                   "metric set": sorted(k for k in ("log_loss", "Brier_multiclass", "ranked_probability_score", "accuracy")
                                        if k in perf)}
            want = {"status": "complete", "refusals": [], "classes": ["1", "2", "3"], "metric_kind": family,
                    "rows": (len(test), len(test), len(test)), "observed = data": True,
                    "probabilities = independent refit": True, "sum to one": True, "metrics = recomputation": True,
                    "metrics = independent refit": True, "metric set": sorted(metrics)}
            ev = json.dumps({m: [perf[m], mine[m], ref[m]] for m in metrics})
        except Exception as e:      # noqa: BLE001
            got, want, ev = f"{type(e).__name__}: {e}", "completed", ""
        ctx.check(cid, f"Decision 1: {family} AMD validation (holdout, fixed candidate y ~ x + g): no refusal; classes in "
                  f"the declared order 1 < 2 < 3{' (reference category 3 not moved first)' if extra else ''}; held-out "
                  f"class probabilities = an independent {'ordinal::clm' if family == 'ordinal' else 'nnet::multinom'} "
                  f"refit on the training rows (abs {tol_p:g}); "
                  f"{', '.join(metrics)} = an independent loop recomputation (rel 1e-10) and agree with the refit's "
                  "probabilities (rel 1e-3)", want, got, kind="oracle-R", evidence=ev)


# ---- decision 3 -----------------------------------------------------------------------------------------------------------
def _predictions(ctx, w, fit, ds, files) -> None:
    from ..viz import payload as P
    from ..viz import predict as PR

    xa, ga = ds.var("x").alias, ds.var("g").alias
    grid = [-2.0, -0.5, 0.0, 0.7, 1.8]
    try:
        spl = fit("lm", {"dependent": ["y"], "predictors": ["g"], "nonlinear": ["x"]}, {"nl_type": "spline"})
        e = PR.assess(spl)
        out = PR.build(w, spl, PR.GridSpec(values=grid, focal=xa, settings={ga: "b"}, interval="prediction"))
        o = _oracle(w, f"""d <- utils::read.csv('{files["a7_main.csv"].as_posix()}'); d$g <- factor(d$g)
            f <- stats::lm(y ~ g + splines::ns(x, df = 2), data = d)
            nd <- data.frame(x = c({', '.join(map(repr, grid))}), g = factor('b', levels = levels(d$g)))
            pc <- stats::predict(f, nd, se.fit = TRUE, interval = 'confidence')
            pp <- stats::predict(f, nd, interval = 'prediction')
            list(fit = unname(pc$fit[, 1]), se = unname(pc$se.fit), lo = unname(pc$fit[, 2]), hi = unname(pc$fit[, 3]),
                 plo = unname(pp[, 2]), phi = unname(pp[, 3]))""", ["splines"])
        ci = [r for r in out["table"] if r["interval"] == "confidence (mean)"]
        pi = [r for r in out["table"] if r["interval"] == "prediction (new observation)"]
        got = (e.ok, e.route, [r["x"] for r in ci],
               _close([r["estimate"] for r in ci], o["fit"], 1e-9, 1e-12), _close([r["se"] for r in ci], o["se"], 1e-9, 1e-12),
               _close([r["lower"] for r in ci] + [r["upper"] for r in ci], o["lo"] + o["hi"], 1e-9, 1e-12),
               _close([r["lower"] for r in pi] + [r["upper"] for r in pi], o["plo"] + o["phi"], 1e-9, 1e-12),
               P.check(out["payload"]))
    except Exception as ex:      # noqa: BLE001
        got = f"{type(ex).__name__}: {ex}"
    ctx.check("A7.pred.spline_lm", "Decision 3: lm with a natural spline (stored basis route): estimates, SE, 95% CI and "
              "the opt-in prediction interval at 5 x values = stats::predict on an independent lm(y ~ g + ns(x, 2)) refit",
              (True, "basis", grid, True, True, True, True, []), got, tol="rel 1e-9", kind="oracle-R")
    cpath = files["a7_cat.csv"]
    dsc = _imp(cpath, {"y": "ordinal", "x": "continuous", "g": "nominal", "z": "continuous"})
    cx, cg = dsc.var("x").alias, dsc.var("g").alias
    clm = None
    try:
        clm = fit("ordinal_reg", {"dependent": ["y"], "predictors": ["x", "g"]}, d=dsc)
        out = PR.build(w, clm, PR.GridSpec(values=[-1.0, 0.5], focal=cx, settings={cg: "b"}))
        o = _oracle(w, f"""d <- utils::read.csv('{cpath.as_posix()}'); d$g <- factor(d$g)
            d$y <- factor(d$y, levels = 1:3, ordered = TRUE); m <- ordinal::clm(y ~ x + g, data = d)
            p <- stats::predict(m, newdata = data.frame(x = c(-1, 0.5), g = factor('b', levels = levels(d$g))), type = 'prob')$fit
            list(p = unname(as.vector(t(p))))""", ["ordinal"])
        rows = out["table"]
        got = ([(r["x"], r["class"]) for r in rows], _close([r["estimate"] for r in rows], o["p"], 0, 1e-5),
               [abs(math.fsum(r["estimate"] for r in rows if r["x"] == v) - 1) < 1e-12 for v in (-1.0, 0.5)],
               all(0 < r["lower"] < r["estimate"] < r["upper"] < 1 for r in rows), out["payload"].series_order)
    except Exception as ex:      # noqa: BLE001
        got = f"{type(ex).__name__}: {ex}"
    ctx.check("A7.pred.clm_probs", "Decision 3: ordinal (clm) class-probability grid: rows per x and class in the stored "
              "order, probabilities = an independent ordinal::clm refit's predict(type = 'prob') (abs 1e-5), sum to one, "
              "bounded intervals", ([(v, c) for v in (-1.0, 0.5) for c in ("1", "2", "3")], True, [True, True], True,
                                    ["1", "2", "3"]), got, kind="oracle-R")
    refusals = {}
    for name, mk in (("clm", lambda: clm), ("logistic", lambda: fit("logistic", {"dependent": ["ev"], "predictors": ["x"]})),
                     ("lm_robust", lambda: fit("lm_robust", {"dependent": ["y"], "predictors": ["x"]}))):
        try:
            res = mk()
            if res is None:
                raise RuntimeError("no clm result")
            focal = cx if name == "clm" else xa
            refusals[name] = "PRED-PI-UNSUPPORTED" in _err(lambda: PR.validate(res, PR.GridSpec(values=[0.0], focal=focal,
                                                                                                interval="prediction")))
            refusals[name + " (CI allowed)"] = _err(lambda: PR.validate(res, PR.GridSpec(values=[0.0], focal=focal))) == ""
        except Exception as ex:      # noqa: BLE001
            refusals[name] = f"{type(ex).__name__}: {ex}"
    ctx.check("A7.pred.pi_refused", "Decision 3 negative: a prediction interval is refused for non-lm classes (clm, "
              "logistic, lm_robust) with PRED-PI-UNSUPPORTED; their confidence-interval grids stay allowed (no default PI)",
              {k: True for k in ("clm", "clm (CI allowed)", "logistic", "logistic (CI allowed)", "lm_robust",
                                 "lm_robust (CI allowed)")}, refusals)


# ---- RM ANOVA cell descriptives -------------------------------------------------------------------------------------------
def _rm_cells(ctx, fit, files) -> None:
    import scipy.stats as sst

    from ..analysis.effect_table import group_tables

    path = files["a7_rm.csv"]
    rows = [ln.split(",") for ln in path.read_text(encoding="ascii").splitlines()[1:]]
    cells = sorted({c for _, c, _ in rows})
    by: dict[str, dict[str, list[float]]] = {}
    for i, c, y in rows:
        by.setdefault(i, {}).setdefault(c, []).append(float(y))
    complete = {i: v for i, v in by.items() if set(v) == set(cells)}
    want = {}
    for c in cells:
        vals = [statistics.fmean(v[c]) for v in complete.values()]
        n = len(vals)
        m, sd = statistics.fmean(vals), statistics.stdev(vals)
        se = sd / math.sqrt(n)
        q = float(sst.t.ppf(0.975, n - 1))
        want[c] = (n, sum(len(v[c]) for v in complete.values()), m, sd, se, m - q * se, m + q * se)
    try:
        ds = _imp(path, {"id": "continuous", "cond": "nominal", "y": "continuous"})
        res = fit("anova_rm", {"dependent": ["y"], "id": ["id"], "within": ["cond"]}, d=ds)
        (tab,) = [t for t in group_tables(res) if t.name == "Cell descriptives (observed): participants per cell"]
        cix = tab.columns.index
        got = {str(r[cix("cond")]): (r[cix("n_participants")], r[cix("n_observations")], r[cix("mean")], r[cix("sd")],
                                     r[cix("se")], r[cix("ci_low")], r[cix("ci_high")]) for r in tab.rows}
        ok = set(got) == set(want) and all(got[c][:2] == want[c][:2] and _close(got[c][2:], want[c][2:], 1e-10, 1e-12)
                                           for c in want) \
            and res.n_used == len(complete) and tab.name not in [t.name for t in res.tables] \
            and all(s in (tab.notes or "") for s in ("n_participants", "n_observations", "must not be used to compare cells"))
    except Exception as e:      # noqa: BLE001
        got, ok = f"{type(e).__name__}: {e}", False
    ctx.check("A7.rm.cells", "ANOVA-GROUPS (directive section 2): repeated-measures ANOVA cell descriptives: participants "
              "analysed (11; participant 4 lacks a cell) vs observations (12 in cell a: a replicate row), mean / SD / SE "
              "/ t interval of the participant means = independent values; supplementary block (result tables unchanged) "
              "with the dependence note", want, got, ok=ok, tol="rel 1e-10", kind="app+R")
