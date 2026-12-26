"""Acceptance cases of SX-ACC-1.5.0-1 (v1.5.0): C15, P15, R15, T15, M15 and N1, executed inside the application that
runs the kit (the frozen executable for a kit run), on synthetic data generated here or on pinned reference inputs
embedded in the application (`v150_data`, generated from the committed source-suite fixtures by
tools/make_v150_kit_data.py and re-derived by tests/test_v150_kit.py).

  C15  carry-forward corrections (WS carry): A07 (F140-OD-01) coefficient wording from VERIFIED design metadata on a
       real spline fit and the read-time notice on GENUINE v1.4.0 records (stored bytes unchanged); A08 (F140-AUD-T01)
       visible refusal reasons with stable ids (Survey Studio route on real pages, Discovery validation targets of a
       genuine repeated-measures search, Visualization Studio snapshot with keyboard shortcuts inert) and every id seen
       declared in the registry. A09 adds no check (case A7 records the redraw log on a timeout; threshold unchanged).
  P15  adaptive display precision (WS prec, A11): pinned default examples, a real fit rendered honestly (every shown
       number within half a displayed unit of the stored value, the v1.4 display floor kept), p never shown as 0 (real
       underflow fit), exact view and Copy exact values = the stored values, stored / typed / exported outputs
       identical under every display policy.
  R15  educational R code (WS rcode): every production key has a code route with a status; the code window opens on
       "Your analysis in R" with no execution control; a sample of routes exported with consent and run in a FRESH
       ordinary Rscript agrees with the application's result.
  T15  Teaching Studio 2.0 (WS teach): the shipped library loads from this installation (manifest pinned), zero
       uncovered production routes, a simulation replays exactly from its seed (pinned digest), the synthetic sandbox
       never mutates the user's project (memory and file).
  M15  missing data / MI and pooling (WS mi + pool): Little's MCAR vs the native reference (V15-PF02) and its
       categorical refusal; plan recommendation (rationale, adaptive m); a small mice run replaying the native mice
       3.20.0 chains bit for bit (V15-PF03); set save / reopen with the trust root and per-imputation checksums (and a
       tampered blob refused); Rubin pooling vs the two-oracle V15-PF06 references; core routes MI-R01..R05 fitted per
       imputation by the production bodies vs native mice / mitml (V15-PF07); refused routes R18 / R19 / R22 with ids;
       the sealed pooled-record digest (tamper fails).
  N1   native Windows file dialogs (A10 / F140-QUAL-04): the nine checks of `native_suite.NATIVE_CHECKS` on a REAL
       display; on an offscreen / minimal platform every N1 check is BLOCKED (never a PASS), so only a real-display run
       can satisfy the contract.

Not replayed here (source-suite coverage, see docs/v1.5.0/WS_KIT_NOTES.md): every MI adverse control, every PF15
route, every simulation's statistical reference and every A08 page (tests/test_v150_*.py).
"""
from __future__ import annotations

import hashlib
import io
import json
import math
import os
import re
import sqlite3
import subprocess
import sys
import time
import zipfile
from pathlib import Path
from typing import Any

from .cases_a7 import _guarded, _sha, _wait

SEED = 20261215

# ---- declared checks per case (each guarded step declares exactly its own ids) -----------------------------------------
C15_A07 = [("C15.a07.basis_wording", "A07: spline basis rows of a real b1_d10 lm are basis columns (no per-unit reading); "
                                     "factor rows name the reference level; numbers = native lm"),
           ("C15.a07.historical_notice", "A07: genuine v1.4.0 records get the F140-OD-01 read-time notice on the basis "
                                         "rows; stored record and file bytes unchanged")]
C15_ROUTE = [("C15.a08.route_visible", "A08: Survey page - a real survey mean has a Studio route (no refusal); a result "
                                       "without a route shows [UI-STUDIO-ROUTE] visibly, inert by click / Space, "
                                       "cleared by a project switch")]
C15_VAL = [("C15.a08.val_targets", "A08: genuine repeated-measures search - refused validation targets named in a visible "
                                   "[UI-VAL-TARGET] line; a project without searches clears it")]
C15_STUDIO = [("C15.a08.studio_snapshot", "A08: Visualization Studio - settings changed after drawing: "
                                          "[UI-STUDIO-SNAPSHOT] visible, Export / Save and Ctrl+Shift+E / S inert; "
                                          "the drawn settings again: no note")]
C15_IDS = [("C15.a08.ids_declared", "A08: every [UI-...] id seen on screen during C15 is declared in "
                                    "registry.UI_REFUSALS (and every declared id is a valid id)")]
C15_CHECKS = [("C15.fixtures", "embedded genuine records equal their pins")] + C15_A07 + C15_ROUTE + C15_VAL + \
    C15_STUDIO + C15_IDS

P15_PURE = [("P15.default_pinned", "default display policy: pinned examples of fmt_num / fmt_p (PRECISION_POLICY.md "
                                   "section 8)")]
P15_R = [("P15.render_honest", "a real lm result rendered: every shown number is within half a displayed unit of the "
                               "stored value, >= 4 significant digits / >= 3 decimals (v1.4 display floor)"),
         ("P15.p_never_zero", "a real underflow fit: the p cell is never 0 ('< 1e-300' with the log tail); p values of "
                              "extreme size never shown as 0 or 1"),
         ("P15.exact_view_copy", "View > Exact values shows, and Copy exact values copies, the stored values"),
         ("P15.export_identity", "stored result, digest, typed record, Copy tables TSV, XLSX cells and data CSV bytes "
                                 "are identical under every display policy and exact view")]
P15_CHECKS = P15_PURE + P15_R

R15_STATIC = [("R15.routes_complete", "every production key (builders, mixed, survey, design) has an educational code "
                                      "route with a declared status; NOT_AVAILABLE routes give a reason")]
R15_GUI = [("R15.window_default_tab", "the code window of a real result opens on 'Your analysis in R' with the status "
                                      "shown; the exact script view is unchanged"),
           ("R15.no_execution_control", "the code window has no run / console / execute control")]
R15_FRESH = [("R15.fresh_r_agreement", "Welch t, lm, logistic and Poisson-with-exposure: the exported educational code "
                                       "run in a FRESH ordinary Rscript agrees with the application's result")]
R15_CHECKS = R15_STATIC + R15_GUI + R15_FRESH

T15_PURE = [("T15.library_loads", "the teaching library loads and validates from this installation; manifest pinned"),
            ("T15.coverage_complete", "zero production routes without a lesson (no exceptions)"),
            ("T15.sim_seed_replay", "a simulation replays exactly from its seed (pinned digest); another seed differs")]
T15_GUI = [("T15.sandbox_no_mutation", "the synthetic sandbox opens a new unsaved project; the user's project (memory and "
                                       "file bytes) is unchanged")]
T15_CHECKS = T15_PURE + T15_GUI

M15_PURE = [("M15.fixtures", "embedded V15 reference inputs equal their pins"),
            ("M15.mcar.reference", "Little's MCAR test on V15-PF02 = native norm::em.norm + Little d2 (predeclared "
                                   "tolerances); no MCAR claim"),
            ("M15.mcar.categorical_refused", "a categorical variable: refused with mi.mcar.categorical_variable, no "
                                             "statistic"),
            ("M15.plan.recommend", "plan recommendation on V15-PF03: PMM target, rationale, adaptive m rule, budget flag "
                                   "blocks the run until an explicit recorded override"),
            ("M15.pool.pf06_rubin", "Rubin scalar pooling (Barnard-Rubin df, FMI, p / log p) = V15-PF06 native mice / "
                                    "exact references; adverse inputs refused with their reason"),
            ("M15.refused.r18_r19", "AMD + MI selection / validation refused with mi.route.r18 / r19 and a reason"),
            ("M15.refused.r22", "non-poolable analyses refused with mi.route.r22.refused; the core routes are poolable")]
M15_R = [("M15.engine.native_replay", "a small mice run (V15-PF03, m = 3, maxit = 3) replays the native mice 3.20.0 "
                                      "chains bit for bit; observed cells unchanged"),
         ("M15.set.save_reopen", "the set saved in a project (format 3) reopens with the same manifest digest and "
                                 "per-imputation checksums; a tampered blob is refused (mi.store.integrity)"),
         ("M15.pool.pf07_core", "MI-R01..R05 on the V15-PF07 fixed completions: per-imputation fits and pooled values = "
                                "native R / mice references"),
         ("M15.record.sealed", "the pooled record is sealed (sx-mi-pooled-result/1.0); verify passes; a tampered value "
                               "fails with a digest mismatch")]
M15_CHECKS = M15_PURE + M15_R


def _ids(groups) -> list[str]:
    return [c for c, _ in groups]


CHECK_IDS = {"C15": _ids(C15_CHECKS), "P15": _ids(P15_CHECKS), "R15": _ids(R15_CHECKS), "T15": _ids(T15_CHECKS),
             "M15": _ids(M15_CHECKS)}

# T15: SIM03 (reps 120, seed 11); the digest of its empirical quantities (float hex) is contract.SIM_REPLAY_SHA256
SIM_REPLAY = ("SIM03", {"reps": 120}, 11)


# ==== shared helpers =====================================================================================================
def _data(name: str) -> bytes:
    from . import v150_data

    return v150_data.load(name)


def _write(ctx, name: str, data: bytes) -> Path:
    p = ctx.dir("data") / name
    p.write_bytes(data)
    return p


def _imp(path: Path, measures: dict[str, str]):
    from ..core.importers import CsvOptions, import_file

    ds = import_file(path, csv_options=CsvOptions(delimiter=",", encoding="utf-8"))
    for v, m in measures.items():
        ds.set_variable_field(v, "measure", m)
    return ds


def _frame_ds(raw, measures: dict[str, str] | None = None, path: str = "kit.csv"):
    """A Dataset straight from a frame (the MI unit-test construction: storage numeric, measures as given)."""
    from ..core.dataset import Dataset, SourceInfo
    from ..core.variables import Measure, Storage, VariableMeta, make_alias

    metas = [VariableMeta(c, make_alias(i), Storage.NUMERIC, Measure((measures or {}).get(c, "continuous")))
             for i, c in enumerate(raw.columns)]
    return Dataset(raw, metas, SourceInfo(path=path, format="csv"))


def _session(ctx, w, name: str):
    from ..analysis.session import RSession

    return RSession(w, ctx.dir(f"session_{name}"))


class _Gui:
    """A QApplication (offscreen unless a platform was chosen), message boxes recorded instead of shown (restored on
    close), unhandled slot exceptions recorded. Each page under test is a real widget shown on a real top level."""

    def __init__(self):
        if not os.environ.get("QT_QPA_PLATFORM"):
            from PySide6.QtWidgets import QApplication

            if QApplication.instance() is None:
                os.environ["QT_QPA_PLATFORM"] = "offscreen"
        from PySide6.QtWidgets import QApplication, QMessageBox

        self.app = QApplication.instance() or QApplication([])
        self.boxes: list[tuple[str, str]] = []
        self._saved = {k: QMessageBox.__dict__.get(k) for k in ("information", "warning", "critical", "question")}

        def note(kind):
            def f(*a, **kw):
                self.boxes.append((kind, str(a[2]) if len(a) > 2 else str(kw.get("text", ""))))
                return QMessageBox.Yes if kind == "question" else QMessageBox.Ok
            return staticmethod(f)
        for k in self._saved:
            setattr(QMessageBox, k, note(k))
        self.errors: list[str] = []
        self._hook = sys.excepthook
        sys.excepthook = lambda t, v, tb: self.errors.append(f"{t.__name__}: {v}")
        self.widgets: list = []

    def pump(self, seconds: float = 0.05) -> None:
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.app.processEvents()
            time.sleep(0.01)

    def show(self, w, size=(1500, 1000)) -> None:
        from PySide6.QtTest import QTest

        self.widgets.append(w)
        w.resize(*size)
        w.show()
        QTest.qWaitForWindowExposed(w, 5000)
        w.activateWindow()
        _wait(self.app, lambda: w.isActiveWindow(), 5, "the window to become active")
        self.pump(0.1)

    def close(self) -> None:
        from PySide6.QtWidgets import QMessageBox

        try:
            for w in reversed(self.widgets):
                try:
                    w.close()
                    w.deleteLater()
                except Exception:       # noqa: BLE001 - cleanup only
                    pass
            self.app.processEvents()
        finally:
            sys.excepthook = self._hook
            for k, v in self._saved.items():
                if v is not None:
                    setattr(QMessageBox, k, v)
                else:
                    try:
                        delattr(QMessageBox, k)
                    except AttributeError:
                        pass


class _Deferred:
    """`AppState.run_r` replaced: the page's own requests are queued; the case decides when each one completes and
    computes it on the case's own R session (the A08 source-suite harness)."""

    def __init__(self, st, session=None):
        self.jobs: list = []
        self.session = session
        st.run_r = lambda fn, done, err, **_kw: self.jobs.append((fn, done, err))

    def compute(self, i: int = -1):
        return self.jobs[i][0](self.session)

    def complete(self, out, i: int = -1) -> None:
        self.jobs.pop(i)[1](out)


_UI_ID = re.compile(r"\[(UI-[A-Z0-9-]+)\]")


def _visible(top, ref_id: str) -> list:
    from PySide6.QtWidgets import QLabel

    return [w for w in top.findChildren(QLabel) if w.isVisible() and f"[{ref_id}]" in w.text()]


def _seen_ids(top) -> set[str]:
    from PySide6.QtWidgets import QLabel

    return {m for w in top.findChildren(QLabel) if w.isVisible() for m in _UI_ID.findall(w.text())}


def _tab_reaches(app, lab) -> bool:
    """The reason is a Tab stop in its window's focus chain and a real Tab key press from the preceding tab stop puts
    the keyboard focus on it (the A08 source-suite rule, without qtbot)."""
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    if not lab.focusPolicy() & Qt.TabFocus:
        return False
    w, steps = lab.window(), 0
    while steps < 20000:
        w = w.nextInFocusChain()
        steps += 1
        if w is lab or w is lab.window():
            break
    if w is not lab:
        return False
    prev = lab.previousInFocusChain()
    while prev is not lab.window() and not (prev.isVisible() and prev.isEnabled() and prev.focusPolicy() & Qt.TabFocus):
        prev = prev.previousInFocusChain()
    win = lab.window()
    win.activateWindow()
    prev.setFocus(Qt.TabFocusReason)
    app.processEvents()
    QTest.keyClick(win, Qt.Key_Tab)
    app.processEvents()
    return QApplication.focusWidget() is lab


def _refusal_shown(app, top, ref_id: str, reason: str, controls) -> tuple[bool, str]:
    """(ok, evidence): a visible label states [ref_id] with a human reason containing `reason`, named for assistive
    technology, keyboard reachable; every refused control is disabled and carries the id in its description."""
    shown = _visible(top, ref_id)
    if not shown:
        return False, f"no visible text states [{ref_id}]"
    lab = shown[0]
    human = lab.text().split(f"[{ref_id}]")[0].split(":", 1)[-1].strip()
    ok = (reason in lab.text() and len(human) >= 15 and bool(lab.accessibleName())
          and f"[{ref_id}]" in lab.accessibleDescription()
          and all((not c.isEnabled()) and bool(c.accessibleName()) and f"[{ref_id}]" in c.accessibleDescription()
                  for c in controls))
    tab = _tab_reaches(app, lab)
    return ok and tab, f"label {lab.text()!r}; tab reachable {tab}"


def _a08_frame(shift: float = 0.0):
    """The A08 source-suite data: 12 participants x 3 times, a factor, a site, weights and a Gaussian outcome."""
    import numpy as np
    import pandas as pd

    rng = np.random.default_rng(11)
    n_id, n_t = 12, 3
    pid = np.repeat(np.arange(1, n_id + 1), n_t)
    t = np.tile(np.arange(n_t), n_id)
    x = rng.normal(size=pid.size).round(4)
    g = np.where(pid % 2 == 0, "a", "b")
    site = np.where(pid <= 6, "s1", "s2")
    w = (1 + rng.uniform(size=pid.size)).round(3)
    y = (10 + 2 * x + 0.5 * t + rng.normal(size=pid.size)).round(4) + shift
    return pd.DataFrame({"pid": pid, "t": t, "g": g, "site": site, "x": x, "w": w, "y": y})


def _a08_project(ctx, folder: str, shift: float = 0.0):
    from ..core.importers import import_file
    from ..core.project import Project

    d = ctx.dir(folder)
    p = d / "data.csv"
    _a08_frame(shift).to_csv(p, index=False)
    return Project(import_file(p))


# ==== C15: carry-forward ==================================================================================================
def case_c15(ctx) -> None:
    """Carry-forward corrections A07 / A08 (see the module text)."""
    from . import v150_data

    got = {}
    for name in ("A07_D10_SXP", "A7_MMRM_VAL_SXP"):
        try:
            got[name] = hashlib.sha256(v150_data.load(name)).hexdigest()
        except Exception as e:      # noqa: BLE001 - a changed embedding is refused by load()
            got[name] = f"{type(e).__name__}: {e}"
    ctx.check("C15.fixtures", "embedded genuine v1.4.0 / alpha.7 records equal their pins",
              {k: v150_data.SHA256[k] for k in got}, got)
    seen: set[str] = set()
    w = ctx.worker()
    try:
        ses = _session(ctx, w, "c15")
        _guarded(ctx, C15_A07, lambda check: _c15_a07(ctx, w, ses, check))
        _guarded(ctx, C15_ROUTE, lambda check: _c15_route(ctx, ses, seen, check))
    finally:
        w.stop()
    _guarded(ctx, C15_VAL, lambda check: _c15_val(ctx, seen, check))
    _guarded(ctx, C15_STUDIO, lambda check: _c15_studio(ctx, seen, check))
    _guarded(ctx, C15_IDS, lambda check: _c15_ids(ctx, seen, check))


GENERIC_OLS = "OLS coefficient B (change in the mean outcome per unit / vs the reference level, other terms fixed)"
NOT_PER_UNIT = "not an effect per unit of the original variable"
OD01 = "F140-OD-01"


def _coef_effects(rec) -> dict[str, dict]:
    return {e["hypothesis"][5:]: e for e in rec["effects"] if e["hypothesis"].startswith("coef:")
            and e["effect_id"] != "coef.std_beta"}


def _c15_a07(ctx, w, ses, check) -> None:
    import random

    from ..analysis.builders import BY_KEY
    from ..analysis.framework import run_analysis
    from ..core.project import Project
    from ..core.typed_result import typed_record
    from .cases_b1 import GENERATORS as B1_GEN
    from .cases_b1 import SEED as B1_SEED
    from .contract import GENERATED_FIXTURES

    p = ctx.dir("data") / "b1_d10.csv"
    p.write_bytes(("\n".join(B1_GEN["b1_d10.csv"](random.Random(f"{B1_SEED}:b1_d10.csv"))) + "\n").encode("ascii"))
    pin_ok = _sha(p) == GENERATED_FIXTURES["b1_d10.csv"]
    ds = _imp(p, {"x": "continuous", "y": "continuous", "g": "nominal"})
    res, _ = run_analysis(ses, ds, BY_KEY["lm"], {"dependent": ["y"], "predictors": ["g"], "nonlinear": ["x"]},
                          {"nl_type": "spline"})
    eff = _coef_effects(typed_record(res))
    call = "splines::ns(x, df = 2)"
    basis = [eff.get(f"{call}{k}", {}) for k in (1, 2)]
    ora = w.run("sx_result <- local({ d <- utils::read.csv(\"" + p.as_posix() + "\"); d$g <- factor(d$g)\n"
                "list(b = unname(stats::coef(stats::lm(y ~ g + splines::ns(x, df = 2), data = d)))) })",
                timeout=120).result
    t = res.tables[0]
    est = [r[1] for r in t.rows]
    num_ok = len(est) == len(ora["b"]) and all(abs(a - b) <= 1e-12 * max(1.0, abs(b)) for a, b in zip(est, ora["b"]))
    got = (pin_ok, list(eff),
           [(f"design column {k + 1} of 2 of {call}" in b.get("estimand", ""), NOT_PER_UNIT in b.get("estimand", ""),
             b.get("orientation")) for k, b in enumerate(basis)],
           [eff.get(f"g={lv}", {}).get("orientation") for lv in ("b", "c")],
           any(e.get("estimand") == GENERIC_OLS for e in eff.values()),
           [eff[r[0]]["estimate"] for r in t.rows if r[0] in eff] == est, num_ok)
    want = (True, ["(Intercept)", "g=b", "g=c", f"{call}1", f"{call}2"],
            [(True, True, "none (a basis column has no per-unit direction of its own)")] * 2,
            ["level b vs the reference level a", "level c vs the reference level a"], False, True, True)
    check("C15.a07.basis_wording", dict(C15_A07)["C15.a07.basis_wording"], want, got, kind="app+R",
          tol="estimates rel 1e-12 vs a native lm (oracle-R)")
    # genuine v1.4.0 records (exact v1.4.0 tree): read now with a notice, stored record and file bytes unchanged
    src = _data("A07_D10_SXP")
    path = ctx.dir("a07") / "v140_a07_d10.sxp"
    path.write_bytes(src)
    before = _sha(path)
    con = sqlite3.connect(path)
    try:
        raw = {rid: json.loads(r) for rid, r in con.execute("select result_id, record from typed_results")}
    finally:
        con.close()
    proj = Project.open(path)
    rows = []
    for r in proj.results:
        stored = proj.typed[r.id]
        rec, how = proj.typed_record(r)
        old = {(e["effect_id"], e["hypothesis"]): e for e in stored["effects"]}
        noted, quoted = set(), True
        for e in rec["effects"]:
            notes = [n for n in e.get("notes") or [] if OD01 in n]
            if notes:
                noted.add(e["hypothesis"][5:])
                o = old[(e["effect_id"], e["hypothesis"])]
                quoted = quoted and o["estimand"] in notes[0] and "Numbers are unchanged" in notes[0]
        rows.append((r.id, how, sorted(noted), quoted, stored == raw.get(r.id)))
    del proj
    want = [("beb5d73842f3", "stored", sorted({"(Intercept)", f"{call}1", f"{call}2"}), True, True),
            ("d21344dec251", "stored", sorted({"(Intercept)", "poly(x, 2, raw = TRUE)1", "poly(x, 2, raw = TRUE)2"}),
             True, True)]
    check("C15.a07.historical_notice", dict(C15_A07)["C15.a07.historical_notice"], (want, True),
          (sorted(rows), _sha(path) == before == v150_data_sha("A07_D10_SXP")))


def v150_data_sha(name: str) -> str:
    from . import v150_data

    return v150_data.SHA256[name]


def _c15_route(ctx, ses, seen: set, check) -> None:
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    from ..core.schema import AnalysisResult, EngineInfo
    from ..gui.pages.survey import SurveyPage
    from ..gui.state import AppState

    g = _Gui()
    try:
        st = AppState()
        d = _Deferred(st, ses)
        page = SurveyPage(st)
        st.set_project(_a08_project(ctx, "route_a"))
        g.show(page)
        tip0 = page.studio_btn.toolTip()
        page.weight.setCurrentIndex(page.weight.findData("w"))
        page.kind.setCurrentIndex(page.kind.findData("mean"))
        page.var_sel.set_selected(["y"])
        page.run_btn.click()
        n1 = len(d.jobs)
        d.complete(d.compute())                                    # a REAL survey mean (R): it has a Studio route
        pos = (page.current is not None and page.current.kind == "survey", page.studio_btn.isEnabled(),
               _visible(page, "UI-STUDIO-ROUTE") == [])
        seen |= _seen_ids(page)
        page.run_btn.click()
        n2 = len(d.jobs)
        nores = AnalysisResult(kind="discovery_stability", title="selection frequencies (no Studio route)",
                               engine=EngineInfo("R", "R"), script="x <- 1\n", inputs={})
        d.complete((nores, {}))                                    # a result without any Studio route
        ok, ev = _refusal_shown(g.app, page, "UI-STUDIO-ROUTE", "selection frequencies", [page.studio_btn])
        seen |= _seen_ids(page)
        shown: list = []
        st.show_in_studio.connect(shown.append)
        page.studio_btn.click()
        QTest.keyClick(page.studio_btn, Qt.Key_Space)
        st.set_project(_a08_project(ctx, "route_b", 100.0))       # real switch: no stale reason / tooltip
        g.pump()
        cleared = (_visible(page, "UI-STUDIO-ROUTE") == [],
                   "[UI-STUDIO-ROUTE]" not in page.studio_btn.accessibleDescription(),
                   page.studio_btn.toolTip() == tip0)
        check("C15.a08.route_visible", dict(C15_ROUTE)["C15.a08.route_visible"],
              (1, (True, True, True), 1, True, [], (True, True, True), [], []),
              (n1, pos, n2, ok, shown, cleared, g.boxes, g.errors), kind="app+R", evidence=ev)
    finally:
        g.close()
        try:
            st.shutdown_r()
        except Exception:       # noqa: BLE001
            pass


def _c15_val(ctx, seen: set, check) -> None:
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    from ..core.project import Project
    from ..gui.pages.discovery import DiscoveryPage
    from ..gui.state import AppState

    g = _Gui()
    try:
        p = ctx.dir("val") / "historical.sxp"
        p.write_bytes(_data("A7_MMRM_VAL_SXP"))
        st = AppState()
        _Deferred(st)
        page = DiscoveryPage(st)
        g.show(page, (1600, 1100))
        st.set_project(Project.open(str(p)))
        g.pump()
        panel = page.validation_panel
        _scroll_to(page, panel.target)
        model = panel.target.model()
        refused = [panel.target.itemText(i) for i in range(panel.target.count()) if not model.item(i).isEnabled()]
        lab = _visible(page, "UI-VAL-TARGET")
        lab_text = lab[0].text() if lab else None
        seen |= _seen_ids(page)
        named = bool(lab) and all(t in lab[0].text() for t in refused) and "repeated measures" in lab[0].text()
        desc = "[UI-VAL-TARGET]" in panel.target.accessibleDescription()
        tab = bool(lab) and _tab_reaches(g.app, lab[0])
        allowed = [i for i in range(panel.target.count()) if model.item(i).isEnabled()]
        panel.target.setCurrentIndex(allowed[0])
        panel.target.setFocus()
        kb = True
        for _ in range(panel.target.count() + 1):
            QTest.keyClick(panel.target, Qt.Key_Down)
            kb = kb and model.item(panel.target.currentIndex()).isEnabled()
        st.set_project(_a08_project(ctx, "val_b"))
        g.pump()
        cleared = (page.run is None, _visible(page, "UI-VAL-TARGET") == [],
                   "[UI-VAL-TARGET]" not in panel.target.accessibleDescription(),
                   all(model.item(i).isEnabled() and not model.item(i).toolTip() for i in range(panel.target.count())))
        check("C15.a08.val_targets", dict(C15_VAL)["C15.a08.val_targets"],
              (True, True, True, True, True, (True, True, True, True), [], []),
              (len(refused) > 0, named, desc, tab, kb, cleared, g.boxes, g.errors),
              evidence=f"refused targets {refused}; label {lab_text!r}")
    finally:
        g.close()


def _scroll_to(page, w) -> None:
    """Bring the tab holding `w` forward and scroll it into view (the A08 source-suite helper)."""
    from PySide6.QtWidgets import QApplication, QScrollArea, QTabWidget

    p = w.parentWidget()
    while p is not None and p is not page:
        if isinstance(p, QTabWidget):
            for i in range(p.count()):
                if p.widget(i).isAncestorOf(w):
                    p.setCurrentIndex(i)
        p = p.parentWidget()
    p = w.parentWidget()
    while p is not None and p is not page:
        if isinstance(p, QScrollArea):
            p.ensureWidgetVisible(w)
        p = p.parentWidget()
    QApplication.processEvents()


def _c15_studio(ctx, seen: set, check) -> None:
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    from ..gui.pages.studio import StudioPage
    from ..gui.state import AppState

    g = _Gui()
    st = AppState()
    page = None
    try:
        st.set_project(_a08_project(ctx, "studio_a"))
        page = StudioPage(st)
        page.available = {"ggplot2": True, "flexplot": False}
        g.show(page, (1500, 1050))
        page.ptype.setCurrentIndex(page.ptype.findData("box"))
        page.role_combo["x"].setCurrentIndex(page.role_combo["x"].findData("g"))
        page.role_combo["y"].setCurrentIndex(page.role_combo["y"].findData("y"))
        page.gen_btn.click()
        _wait(g.app, lambda: bool(page.last), 300, "the Studio drawing")
        drawn = (page.export_btn.isEnabled(), page.save_btn.isEnabled(), _visible(page, "UI-STUDIO-SNAPSHOT") == [])
        page.conf.setValue(0.9)                                    # the drawing on screen is now out of date
        g.pump()
        ok, ev = _refusal_shown(g.app, page, "UI-STUDIO-SNAPSHOT", "settings changed", [page.export_btn, page.save_btn])
        seen |= _seen_ids(page)
        opened: list = []
        real = page.export_dialog, page.save_plot
        page.export_dialog = lambda *a, **k: opened.append("export")
        page.save_plot = lambda *a, **k: opened.append("save")
        try:
            page.activateWindow()
            page.mode.setFocus()
            QTest.keyClick(page.mode, Qt.Key_E, Qt.ControlModifier | Qt.ShiftModifier)
            QTest.keyClick(page.mode, Qt.Key_S, Qt.ControlModifier | Qt.ShiftModifier)
            page.export_btn.click()
            page.save_btn.click()
        finally:
            page.export_dialog, page.save_plot = real
        page.conf.setValue(0.95)                                   # the drawn settings again: available, no note
        g.pump()
        back = (page.export_btn.isEnabled(), _visible(page, "UI-STUDIO-SNAPSHOT") == [],
                "[UI-STUDIO-SNAPSHOT]" not in page.export_btn.accessibleDescription())
        check("C15.a08.studio_snapshot", dict(C15_STUDIO)["C15.a08.studio_snapshot"],
              ((True, True, True), True, [], (True, True, True), [], []),
              (drawn, ok, opened, back, g.boxes, g.errors), kind="app+R", evidence=ev)
    finally:
        try:
            if page is not None:
                page.cleanup()
        except Exception:       # noqa: BLE001
            pass
        g.close()
        st.shutdown_r()


def _c15_ids(ctx, seen: set, check) -> None:
    from ..core import registry as R

    ids = dict(R.UI_REFUSALS)
    valid = all(re.fullmatch(r"UI-[A-Z0-9-]+", k) and v for k, v in ids.items())
    check("C15.a08.ids_declared", dict(C15_IDS)["C15.a08.ids_declared"], (True, True, []),
          (valid, {"UI-STUDIO-ROUTE", "UI-VAL-TARGET", "UI-STUDIO-SNAPSHOT"} <= seen, sorted(seen - set(ids))),
          evidence=f"seen {sorted(seen)}")


# ==== P15: display precision =============================================================================================
# PRECISION_POLICY.md section 8 examples under the DEFAULT policy (literal; tests/test_v150_prec_policy.py pins the same)
P15_NUM = [(0.123456, {}, "0.1235"), (12.3456, {}, "12.346"), (1234.5678, {}, "1234.568"), (0.0123456, {}, "0.01235"),
           (0.00056789, {}, "0.0005679"), (1.23456e-05, {}, "1.235e-05"), (1234567.89, {}, "1.235e+06"),
           (3.57e45, {"kind": "ratio"}, "3.570e+45"), (-1.5, {}, "-1.500"), (0.5, {}, "0.5000"), (2.0, {}, "2"),
           (25000.0, {"group": True}, "25,000"), (0.0, {}, "0"), (None, {}, "—"), (float("nan"), {}, "n/e"),
           (0.99996, {"kind": "probability"}, "0.99996"), (1 - 1e-12, {"kind": "probability"}, "< 1"),
           (37.4823, {"kind": "df"}, "37.482")]
P15_P = [(0.0123, {}, "0.0123"), (1.234e-05, {}, "1.23e-05"), (0.0, {}, "< 1e-300"), (1e-320, {}, "< 1e-300"),
         (0.0, {"log10_p": -412.345}, "< 1e-300 (log10 p = -412.35)"), (0.99996, {}, "0.99996"),
         (0.049996, {"refs": (0.05,)}, "0.049996"), (1.0, {}, "1.0000")]


def case_p15(ctx) -> None:
    """Adaptive display precision A11 (see the module text)."""
    from ..core import numfmt as nf

    old = nf.get_policy()
    try:
        nf.set_policy(nf.Policy())
        nf.set_exact_view(False)
        _guarded(ctx, P15_PURE, lambda check: _p15_pinned(ctx, check))
        w = ctx.worker()
        try:
            ses = _session(ctx, w, "p15")
            _guarded(ctx, P15_R, lambda check: _p15_real(ctx, ses, check))
        finally:
            w.stop()
    finally:
        nf.set_policy(old)
        nf.set_exact_view(False)


def _p15_pinned(ctx, check) -> None:
    from ..core import numfmt as nf

    got = [nf.fmt_num(x, **kw) for x, kw, _ in P15_NUM] + [nf.fmt_p(p, **kw) for p, kw, _ in P15_P]
    want = [t for _, _, t in P15_NUM] + [t for _, _, t in P15_P]
    check("P15.default_pinned", dict(P15_PURE)["P15.default_pinned"], want, got)


def _p15_data(ctx) -> tuple[Path, Path]:
    """Two synthetic files: an ordinary regression (n 60) and a near-exact one whose slope p underflows to 0 in R."""
    import random

    r = random.Random(f"{SEED}:p15")
    a = ["y,x1,x2"]
    for _ in range(60):
        x1, x2 = round(r.gauss(0, 1), 4), round(r.gauss(5, 2), 4)
        a.append(f"{0.8 + 0.37 * x1 - 0.021 * x2 + r.gauss(0, 0.9):.5f},{x1},{x2}")
    b = ["y,x"]
    for i in range(200):
        x = round(i / 10 + r.random() / 100, 5)
        b.append(f"{2 + 3 * x + r.gauss(0, 1e-6):.9f},{x}")
    pa, pb = ctx.dir("data") / "p15_lm.csv", ctx.dir("data") / "p15_underflow.csv"
    pa.write_bytes(("\n".join(a) + "\n").encode("ascii"))
    pb.write_bytes(("\n".join(b) + "\n").encode("ascii"))
    return pa, pb


def _cells(view) -> list[list[str]]:
    from PySide6.QtGui import QTextCursor

    doc, out, seen, block = view.document(), [], set(), view.document().begin()
    while block.isValid():
        tab = QTextCursor(block).currentTable()
        if tab is not None and tab.firstPosition() not in seen:
            seen.add(tab.firstPosition())
            for r in range(tab.rows()):
                row = []
                for c in range(tab.columns()):
                    cell = tab.cellAt(r, c)
                    cur = cell.firstCursorPosition()
                    cur.setPosition(cell.lastCursorPosition().position(), QTextCursor.KeepAnchor)
                    row.append(cur.selectedText().strip())
                out.append(row)
        block = block.next()
    return out


_SHOWN = re.compile(r"^([+-−]?)(\d+)(?:\.(\d+))?(?:e([+-]\d+))?$")


def _honest(text: str, raw: float) -> tuple[bool, str]:
    """Independent of numfmt: the shown number, read back, is within half a unit of its last shown digit of the stored
    value, and carries >= 4 significant digits or >= 3 decimals (v1.4 floor) unless it is an exact integer."""
    t = text.replace(",", "")
    m = _SHOWN.match(t)
    if not m:
        return False, f"unparsed {text!r}"
    sign, ip, fp, ex = m.groups()
    fp = fp or ""
    e = int(ex) if ex else 0
    unit = 10.0 ** (e - len(fp))
    val = float(("-" if sign in ("-", "−") else "") + ip + ("." + fp if fp else "") + (f"e{e}" if ex else ""))
    within = abs(val - raw) <= 0.5 * unit * (1 + 1e-9) + 1e-300
    digits = len((ip + fp).lstrip("0"))
    floor = float(raw).is_integer() and not fp or digits >= 4 or len(fp) >= 3
    return within and floor, f"{text!r} vs {raw!r}"


def _p15_real(ctx, ses, check) -> None:   # noqa: C901 - one linear scenario
    from dataclasses import replace

    from PySide6.QtGui import QTextDocument
    from PySide6.QtWidgets import QApplication, QTextBrowser

    from ..analysis.builders import BY_KEY
    from ..analysis.framework import run_analysis
    from ..analysis.interpret import brief, tables_tsv
    from ..core import numfmt as nf
    from ..core.identity import digest
    from ..core.typed_result import typed_record
    from ..export import exporters
    from ..gui.result_view import build_html, render
    from ..gui.widgets import precision
    from ..gui.widgets.result_actions import ResultTablesDialog

    pa, pb = _p15_data(ctx)
    dsa = _imp(pa, {"y": "continuous", "x1": "continuous", "x2": "continuous"})
    dsb = _imp(pb, {"y": "continuous", "x": "continuous"})
    res, _ = run_analysis(ses, dsa, BY_KEY["lm"], {"dependent": ["y"], "predictors": ["x1", "x2"]}, {})
    und, _ = run_analysis(ses, dsb, BY_KEY["lm"], {"dependent": ["y"], "predictors": ["x"]}, {})
    g = _Gui()
    try:
        view = QTextBrowser()
        g.widgets.append(view)
        render(view, res, {})
        cells = _cells(view)
        coef = next(t for t in res.tables if t.name == "Coefficients")
        bad, n = [], 0
        for row in coef.rows:
            shown = next((c for c in cells if c and c[0] == row[0] and len(c) >= 4), None)
            if shown is None:
                bad.append(f"row {row[0]} not rendered")
                continue
            for col in ("estimate", "se", "ci_low", "ci_high"):
                if col in coef.columns:
                    j = coef.columns.index(col)
                    ok, ev = _honest(shown[j], float(row[j]))
                    n += 1
                    if not ok:
                        bad.append(ev)
        check("P15.render_honest", dict(P15_R)["P15.render_honest"], (True, []), (n >= 9, bad), kind="app+R",
              evidence=f"{n} cells checked")
        # p never 0: a real underflow (R returns p = 0 for the slope) and extreme sizes
        render(view, und, {})
        ucoef = next(t for t in und.tables if t.name == "Coefficients")
        jp = ucoef.columns.index("p")
        xrow = next(r for r in ucoef.rows if r[0] == "x")
        utext = next(c for c in _cells(view) if c and c[0] == "x" and len(c) > jp)[jp]
        extreme = [nf.fmt_p(p) for p in (5e-324, 1e-310, 1e-300, 1e-200, 1e-5, 0.99999, 0.999999999, 1 - 1e-15)]
        check("P15.p_never_zero", dict(P15_R)["P15.p_never_zero"], (True, True, True, []),
              (float(xrow[jp]) < 1e-300, utext.startswith("< 1e-300"), utext not in ("0", "0.0000"),
               [t for t in extreme if t in ("0", "0.0000", "1", "1.0000")]), kind="app+R",
              evidence=f"stored p {xrow[jp]!r}, shown {utext!r}; extremes {extreme}")
        # exact view and Copy exact values
        j_est = coef.columns.index("estimate")
        nf.set_exact_view(True)
        render(view, res, {})
        ex = [next(c for c in _cells(view) if c and c[0] == r[0] and len(c) >= 4)[j_est] for r in coef.rows]
        nf.set_exact_view(False)
        render(view, res, {})
        rounded = [next(c for c in _cells(view) if c and c[0] == r[0] and len(c) >= 4)[j_est] for r in coef.rows]
        dlg = ResultTablesDialog(res, None)
        g.widgets.append(dlg)
        dlg.view.selectionModel().select(dlg.proxy.index(0, j_est), dlg.view.selectionModel().SelectionFlag.Select)
        menu = precision.ExactViewMenus.menu_for(dlg.view)
        next(a for a in menu.actions() if a.text() == precision.COPY_EXACT).trigger()
        copied = QApplication.clipboard().text()
        vmenu = precision.ExactViewMenus.menu_for(view)
        next(a for a in vmenu.actions() if a.text() == precision.COPY_TABLES_EXACT).trigger()
        tsv = QApplication.clipboard().text()
        stored = [repr(float(r[j_est])) for r in coef.rows]
        check("P15.exact_view_copy", dict(P15_R)["P15.exact_view_copy"],
              (stored, True, stored[0], True),
              (ex, rounded != ex, copied.strip(), tsv == tables_tsv(res)), kind="app+R")
        # presentation only: nothing stored or exported depends on the display policy
        pols = [nf.Policy(), nf.Policy(mode="significant", sig=2), nf.Policy(mode="fixed", decimals=1),
                nf.Policy(mode="significant", sig=12, max_sig=12)]
        out = []
        import openpyxl

        for i, pol in enumerate(pols):
            nf.set_policy(pol)
            for ev in (False, True):
                nf.set_exact_view(ev)
                build_html(QTextDocument(), res, {})
                tag = f"{i}{int(ev)}"
                xl = ctx.dir("p15_exports") / f"t{tag}.xlsx"
                dc = ctx.dir("p15_exports") / f"d{tag}.csv"
                exporters.write_xlsx([res], xl)
                exporters.export_data_csv(dsa, dc)
                wb = openpyxl.load_workbook(xl)
                cellv = [[c.value for c in row] for ws in wb.worksheets for row in ws.iter_rows()]
                out.append((json.dumps(res.to_dict(), sort_keys=True), digest([res.to_dict()]), tables_tsv(res),
                            dc.read_bytes(), json.dumps(cellv, default=str), brief(replace(res, values={})),
                            json.dumps(typed_record(res), sort_keys=True, default=str)))
        nf.set_policy(nf.Policy())
        nf.set_exact_view(False)
        check("P15.export_identity", dict(P15_R)["P15.export_identity"], (8, 1), (len(out), len(set(out))),
              kind="app+R")
    finally:
        g.close()


# ==== R15: educational R code =============================================================================================
def case_r15(ctx) -> None:
    """Educational R code R01-R06 (see the module text)."""
    _guarded(ctx, R15_STATIC, lambda check: _r15_static(ctx, check))
    w = ctx.worker()
    try:
        ses = _session(ctx, w, "r15")
        files = _r15_data(ctx)
        _guarded(ctx, R15_GUI, lambda check: _r15_gui(ctx, ses, files, check))
        _guarded(ctx, R15_FRESH, lambda check: _r15_fresh(ctx, ses, files, check))
    finally:
        w.stop()


def _r15_static(ctx, check) -> None:
    from ..analysis.builders import SPECS
    from ..analysis.mixed import ENGINE_TITLES
    from ..analysis.survey import KINDS
    from ..design.power import DESIGNS
    from ..export.edu_code import STATUSES
    from ..export.edu_code_routes import routes

    R = routes()
    missing = [s.key for s in SPECS if s.key not in R]
    missing += [f"mixed.{e}" for e in ENGINE_TITLES if f"mixed.{e}" not in R]
    missing += [f"survey.{k}" for k in KINDS if f"survey.{k}" not in R]
    missing += [f"design.{d}" for d in DESIGNS if f"design.{d}" not in R]
    bad = [r.key for r in R.values() if r.status not in STATUSES or not r.method_ids
           or (r.status == "NOT_AVAILABLE") != (r.build is None and r.key.split(".")[0] != "design")
           or (r.status == "NOT_AVAILABLE" and not r.reason)]
    counts: dict[str, int] = {}
    for r in R.values():
        counts[r.status] = counts.get(r.status, 0) + 1
    check("R15.routes_complete", dict(R15_STATIC)["R15.routes_complete"], ([], [], True),
          (missing, bad, len(R) >= len(SPECS)), evidence=json.dumps(counts, sort_keys=True))


def _r15_data(ctx) -> dict[str, Path]:
    """Synthetic data with awkward names (space, parenthesis, colon, non-ASCII level): 120 rows."""
    import random

    r = random.Random(f"{SEED}:r15")
    rows = ["score (pre),grp:a,log(x),event,falls,days"]
    for _ in range(120):
        g = r.choice(["control", "therapy é"])
        x = round(r.gauss(0, 1), 4)
        y = 50 + 4 * (g != "control") + 2 * x + r.gauss(0, 6)
        lin = -0.5 + 0.8 * x + 0.6 * (g != "control")
        ev = "event" if r.random() < 1 / (1 + math.exp(-lin)) else "none"
        days = round(r.uniform(5, 30), 2)
        mu = days * math.exp(-2.5 + 0.3 * x + 0.4 * (g != "control"))
        k, p, lim = 0, 1.0, math.exp(-mu)          # Poisson draw (Knuth)
        while True:
            p *= r.random()
            if p <= lim:
                break
            k += 1
        rows.append(f"{y:.3f},{g},{x},{ev},{k},{days}")
    p = ctx.dir("data") / "r15.csv"
    p.write_bytes(("\n".join(rows) + "\n").encode("utf-8"))
    return {"r15": p}


R15_CASES = [  # (key, roles, options, measures, [(probe name, table, column, row, R expression)], rel) - V15-PF15 probes
    ("t_welch", {"dependent": ["score (pre)"], "group": ["grp:a"]}, {"conf": 0.95}, {},
     [("t", "", "t", 0, "test$statistic"), ("df", "", "df", 0, "test$parameter"), ("p", "", "p", 0, "test$p.value"),
      ("lo", "", "ci_low", 0, "test$conf.int[1]"), ("hi", "", "ci_high", 0, "test$conf.int[2]")], 1e-9),
    ("lm", {"dependent": ["score (pre)"], "predictors": ["grp:a", "log(x)"]}, {}, {},
     [("b1", "Coefficients", "estimate", 1, "coef(fit)[2]"), ("se2", "Coefficients", "se", 2,
                                                              "summary(fit)$coefficients[3, 2]"),
      ("lo2", "Coefficients", "ci_low", 2, "confint(fit)[3, 1]"), ("r2", "Model fit", "R2", 0, "summary(fit)$r.squared")],
     1e-9),
    ("logistic", {"dependent": ["event"], "predictors": ["log(x)", "grp:a"]}, {"event": "event"}, {"event": "nominal"},
     [("b1", "Coefficients", "B", 1, "coef(fit)[2]"), ("se2", "Coefficients", "se", 2, "summary(fit)$coefficients[3, 2]"),
      ("orlo", "Coefficients", "or_ci_low", 1, "exp(ci[2, 1])")], 1e-8),
    ("glm_poisson", {"dependent": ["falls"], "predictors": ["log(x)", "grp:a"], "exposure": ["days"]}, {},
     {"falls": "continuous", "days": "continuous"},
     [("b", "Coefficients", "B", 1, "coef(fit)[2]"), ("se", "Coefficients", "se", 1, "sqrt(diag(vcov(fit)))[2]"),
      ("lo", "Coefficients", "ci_low", 1, "ci[2, 1]")], 1e-8),
]


def _r15_ds(files, measures):
    base = {"score (pre)": "continuous", "log(x)": "continuous", "grp:a": "nominal"}
    base.update(measures)
    return _imp(files["r15"], base)


def _r15_gui(ctx, ses, files, check) -> None:
    from PySide6.QtWidgets import QAbstractButton, QWidget

    from ..analysis.builders import BY_KEY
    from ..analysis.framework import run_analysis
    from ..core.project import Project
    from ..export.code_views import VIEW_ORDER
    from ..gui.edu_code_panel import TAB_ANALYSIS, TAB_FULL, TAB_TEMPLATE
    from ..gui.pages.eda import CodeDialog
    from ..gui.state import AppState

    ds = _r15_ds(files, {})
    res, _ = run_analysis(ses, ds, BY_KEY["t_welch"], {"dependent": ["score (pre)"], "group": ["grp:a"]}, {})
    g = _Gui()
    try:
        st = AppState()
        st.set_project(Project(ds))
        owner = QWidget()
        owner.state = st
        g.widgets.append(owner)
        dlg = CodeDialog(res, owner, dataset=ds, project=st.project)
        g.show(dlg, (1100, 800))
        tabs = dlg.code_tabs
        got = ([tabs.tabText(i) for i in range(tabs.count())], tabs.currentIndex(),
               tabs.currentWidget() is dlg.edu_panel,
               dlg.edu_panel.text.toPlainText().startswith("# Your analysis in R: Welch t-test"),
               "Exact equivalent" in dlg.edu_panel.status_label.text(),
               [dlg.mode.itemData(i) for i in range(dlg.mode.count())] == list(VIEW_ORDER),
               dlg.text.toPlainText() == res.script)
        check("R15.window_default_tab", dict(R15_GUI)["R15.window_default_tab"],
              ([TAB_ANALYSIS, TAB_TEMPLATE, TAB_FULL], 0, True, True, True, True, True), got, kind="app+R")
        texts = [b.text().lower() for b in dlg.findChildren(QAbstractButton)]
        exe = [t for t in texts if "run" in t or "console" in t or "execute" in t]
        check("R15.no_execution_control", dict(R15_GUI)["R15.no_execution_control"], ([], [], []),
              (exe, g.boxes, g.errors), evidence=f"buttons {texts}")
    finally:
        g.close()


def _table_value(res, table: str, column: str, row: int):
    for t in res.tables:
        if t.name == table or t.name.startswith(table):
            return t.rows[int(row)][t.columns.index(column)]
    raise KeyError(f"no table {table!r} in {[t.name for t in res.tables]}")


def _run_fresh(ctx, folder: Path, probes: dict[str, str]) -> tuple[int, dict, str]:
    """The exported analysis.R in a FRESH ordinary Rscript (working directory = the export folder; only the bundled
    package library), then the probes written as JSON with 17 significant digits."""
    from ..rbridge.locate import r_library

    lib = Path(r_library()).as_posix()
    lines = [f".libPaths(c({json.dumps(lib)}, .libPaths()))",
             "source(\"analysis.R\", local = globalenv(), encoding = \"UTF-8\")", "sx_probe <- list()"]
    for k, expr in probes.items():
        lines.append(f"sx_probe[[{json.dumps(k)}]] <- tryCatch(as.numeric(unname(unlist({expr}))), "
                     "error = function(e) paste('ERROR', conditionMessage(e)))")
    lines.append("writeLines(jsonlite::toJSON(sx_probe, digits = I(17), auto_unbox = TRUE, na = 'null'), "
                 "'probe.json', useBytes = TRUE)")
    (folder / "_kit_probe.R").write_bytes(("\n".join(lines) + "\n").encode("utf-8"))
    env = {k: v for k, v in os.environ.items() if not k.startswith("R_")}
    env["R_LIBS_USER"] = "NULL_NOT_USED"
    r = subprocess.run([str(ctx.rscript), "--vanilla", "_kit_probe.R"], cwd=folder, capture_output=True, timeout=600,
                       env=env, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    (ctx.work / "logs").mkdir(parents=True, exist_ok=True)
    (ctx.work / "logs" / f"R15_fresh_{folder.name}.txt").write_bytes(
        b"exit %d\n--- stdout\n" % r.returncode + r.stdout + b"\n--- stderr\n" + r.stderr)
    pj = folder / "probe.json"
    vals = json.loads(pj.read_text(encoding="utf-8")) if pj.is_file() else {}
    return r.returncode, vals, r.stderr.decode("utf-8", "replace")[-500:]


def _r15_fresh(ctx, ses, files, check) -> None:
    from ..analysis.builders import BY_KEY
    from ..analysis.framework import run_analysis
    from ..export import edu_data
    from ..export.edu_code import EXACT_EQUIVALENT, for_result

    out = []
    for key, roles, opts, measures, probes, rel in R15_CASES:
        ds = _r15_ds(files, measures)
        res, _ = run_analysis(ses, ds, BY_KEY[key], roles, opts)
        edu = for_result(res)
        folder = edu_data.export(edu, res, ds, ctx.dir("r15_export"), include_data=True, name=f"export_{key}")
        same = (folder / "analysis.R").read_bytes() == edu.code.encode("utf-8")
        rc, vals, err = _run_fresh(ctx, folder, {p[0]: p[4] for p in probes})
        bad = []
        for name, table, col, row, _expr in probes:
            got = vals.get(name)
            got = got[0] if isinstance(got, list) else got
            want = _table_value(res, table, col, row)
            if not isinstance(got, (int, float)) or not isinstance(want, (int, float)) or \
                    abs(float(got) - float(want)) > rel * max(abs(float(got)), abs(float(want)), 1e-300):
                bad.append(f"{name}: R {got!r} vs app {want!r}")
        out.append((key, res.status.value in ("ok", "warning"), edu.status == EXACT_EQUIVALENT, same, rc, bad))
        if rc != 0:
            ctx.log(f"R15 {key}: Rscript exit {rc}: {err}")
    check("R15.fresh_r_agreement", dict(R15_FRESH)["R15.fresh_r_agreement"],
          [(c[0], True, True, True, 0, []) for c in R15_CASES], out, tol="rel 1e-9 (t, lm) / 1e-8 (GLM)",
          kind="script-R")


# ==== T15: Teaching Studio 2.0 ============================================================================================
def case_t15(ctx) -> None:
    """Teaching Studio 2.0 T01-T09 (see the module text)."""
    _guarded(ctx, T15_PURE, lambda check: _t15_pure(ctx, check))
    from .cases_b2 import _with_window

    _with_window(ctx, "t15", T15_GUI, lambda win, check: _t15_sandbox(ctx, win, check))


def sim_digest() -> str:
    from ..teaching_library import simulate as sim

    sid, params, seed = SIM_REPLAY
    r = sim.run(sid, dict(params), seed=seed)
    emp = {k: {kk: (float(vv).hex() if isinstance(vv, float) else vv) for kk, vv in sorted(v.items())}
           for k, v in sorted(r.empirical.items())}
    return hashlib.sha256(json.dumps(emp, sort_keys=True).encode("utf-8")).hexdigest()


def _t15_pure(ctx, check) -> None:
    from .. import teaching_library as TL
    from ..teaching_library import simulate as sim
    from . import contract

    TL.load.cache_clear()
    lib = TL.load()
    root = TL._data_dir()
    man = Path(str(root)) / "manifest.json"
    frozen_home = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else None
    inside = frozen_home is None or Path(str(root)).resolve().is_relative_to(frozen_home)
    got = (lib.version, len(lib.lessons) > 0, len(lib.manifest.get("files") or {}), len(TL.content_files()),
           man.is_file() and TL.file_digest(man) == contract.TEACHING_LIBRARY_MANIFEST, inside)
    want = ("2.0.0", True, len(TL.content_files()), len(lib.manifest.get("files") or {}), True, True)
    check("T15.library_loads", dict(T15_PURE)["T15.library_loads"], want, got,
          evidence=f"{len(lib.lessons)} lessons from {root}")
    check("T15.coverage_complete", dict(T15_PURE)["T15.coverage_complete"], ([], {}),
          (TL.uncovered_routes(lib), dict(TL.EXCEPTIONS)))
    sid, params, seed = SIM_REPLAY
    a, b = sim.run(sid, dict(params), seed=seed), sim.run(sid, dict(params), seed=seed)
    c = sim.run(sid, dict(params), seed=seed + 1)
    check("T15.sim_seed_replay", dict(T15_PURE)["T15.sim_seed_replay"], (True, True, contract.SIM_REPLAY_SHA256),
          (a.empirical == b.empirical and a.payload == b.payload, a.empirical != c.empirical, sim_digest()))


def _t15_sandbox(ctx, win, check) -> None:
    from ..core.project import Project
    from ..teaching_library.datasets import to_dataset

    st = win.st
    user = Project(to_dataset("ds.education", ctx.dir("t15_user")))
    upath = ctx.dir("t15_user") / "user project.sxp"
    user.save(upath)
    st.set_project(Project.open(upath))
    st.dirty = False
    user = st.project
    before = user.dataset.analysis_frame(list(user.dataset.variables)).copy()
    nres, fbytes = len(user.results), _sha(upath)
    studio = win.page("Teaching Studio 2.0")
    studio.open_lesson("method.C02")
    win.pump(0.2)
    enabled = studio.sandbox_btn.isEnabled()
    studio.sandbox_btn.click()
    win.pump(0.3)
    p = st.project
    check("T15.sandbox_no_mutation", dict(T15_GUI)["T15.sandbox_no_mutation"],
          (True, True, "ds.wards", True, nres, True, fbytes),
          (enabled, p is not user, (p.settings.get("teaching_sandbox") or {}).get("dataset") if p else None,
           p is not None and p.path is None, len(user.results),
           user.dataset.analysis_frame(list(user.dataset.variables)).equals(before), _sha(upath)))


# ==== M15: missing data / MI / pooling ====================================================================================
M15_DATA = ("PF02_MCAR_CSV", "PF02_CATEGORICAL_CSV", "PF02_EXPECTED_JSON", "MI_DEFAULTS_JSON", "PF03_SX009_CSV",
            "MICE_REF_PF03", "PF06_CASES_JSON", "PF06_EXPECTED_CSV", "PF07_DATA_CSV", "PF07_COMPLETIONS_CSV",
            "PF07_EXPECTED_CSV")


def case_m15(ctx) -> None:
    """Missing data / MI and pooling M01-M13, MI-R01..R22 (see the module text)."""
    from . import v150_data

    got = {}
    for name in M15_DATA:
        try:
            got[name] = hashlib.sha256(v150_data.load(name)).hexdigest()
        except Exception as e:      # noqa: BLE001
            got[name] = f"{type(e).__name__}: {e}"
    ctx.check("M15.fixtures", dict(M15_PURE)["M15.fixtures"], {k: v150_data.SHA256[k] for k in M15_DATA}, got)
    _guarded(ctx, [x for x in M15_PURE if x[0] != "M15.fixtures"], lambda check: _m15_pure(ctx, check))
    _guarded(ctx, M15_R, lambda check: _m15_r(ctx, check))


def _csv_frame(data: bytes):
    import pandas as pd

    return pd.read_csv(io.BytesIO(data))


def _m15_pure(ctx, check) -> None:   # noqa: C901 - one linear scenario
    import csv
    from fractions import Fraction

    import numpy as np

    from ..mi import amd_mi
    from ..mi import defaults as D
    from ..mi import pooling as P
    from ..mi import routes as R
    from ..mi.capabilities import MIRefusal
    from ..mi.mcar import little_mcar
    from ..mi.missingness import freeze_view
    from ..mi.plan import TargetSpec, recommend, require_runnable

    exp = json.loads(_data("PF02_EXPECTED_JSON"))["pf02_mcar"]["tight"]
    tol = json.loads(_data("MI_DEFAULTS_JSON"))["mcar_little"]["tolerance_vs_tight_native"]
    r = little_mcar(freeze_view(_frame_ds(_csv_frame(_data("PF02_MCAR_CSV")), path="pf02_mcar.csv"),
                                ["x1", "x2", "x3"]))
    ok = (r.status == "ok" and r.df == exp["df"] and r.n_patterns == exp["n_patterns"] and r.n_used == exp["n_used"]
          and abs(r.statistic - exp["statistic"]) <= tol["statistic_abs"] + tol["statistic_rel"] * abs(exp["statistic"])
          and abs(r.p_value - exp["p_value"]) <= tol["p_rel"] * exp["p_value"]
          and abs(r.log_p - exp["log_p"]) <= tol["p_rel"]
          and float(np.max(np.abs(np.array(r.mu) - np.array(exp["mu"])))) <= tol["mu_sigma_abs"]
          and [(p["pattern"], p["rows"]) for p in r.patterns] == [(p["pattern"], p["rows"]) for p in exp["patterns"]])
    claims = [c for c in ("data are mcar", "proves mcar", "is mcar")
              if c in json.dumps({k: v for k, v in r.to_dict().items() if k != "caveat"}).lower()]
    check("M15.mcar.reference", dict(M15_PURE)["M15.mcar.reference"], (True, [], True),
          (ok, claims, "does NOT prove MCAR" in r.caveat), tol=json.dumps(tol),
          evidence=f"statistic {r.statistic!r} vs {exp['statistic']!r}, df {r.df}, p {r.p_value!r}")
    rc = little_mcar(freeze_view(_frame_ds(_csv_frame(_data("PF02_CATEGORICAL_CSV")), {"region": "nominal"},
                                           "pf02_categorical.csv"), ["x1", "x2", "region"]))
    check("M15.mcar.categorical_refused", dict(M15_PURE)["M15.mcar.categorical_refused"],
          ("refused", "mi.mcar.categorical_variable", None, None, True),
          (rc.status, rc.capability_id, rc.statistic, rc.p_value, bool(rc.reason)))
    # plan recommendation on V15-PF03 (PF044 data / model)
    ds = _frame_ds(_csv_frame(_data("PF03_SX009_CSV")), path="SX009_Missingness.csv")
    view = freeze_view(ds, ["x", "group", "y_mar"])
    rec = recommend(view, ["y_mar"], auxiliaries=["x", "group"], seed=44004, maxit=3)
    pct = 100 * int(view.missing_mask("y_mar").sum()) / view.n_rows
    lim = D.ResourceLimits(max_m=max(2, rec.plan.m - 1))
    rec2 = recommend(view, ["y_mar"], auxiliaries=["x", "group"], seed=44004, maxit=3, limits=lim)
    try:
        require_runnable(rec2.plan, view, lim)
        blocked = ""
    except MIRefusal as e:
        blocked = e.capability_id
    chosen = rec2.plan.with_m(lim.max_m, recommended=rec2.plan.m)
    flags = require_runnable(chosen, view, lim)
    check("M15.plan.recommend", dict(M15_PURE)["M15.plan.recommend"],
          ((TargetSpec("y_mar", "pmm", ("x", "group"), 5),), True, max(20, D.round_half_up(pct)), False,
           "mi.plan.unresolved_blocking", True, True),
          (rec.plan.targets, {"method:y_mar", "predictors:y_mar", "m", "maxit", "seed", "purpose"}
           <= {k for k, _ in rec.plan.rationale},
           rec.plan.m, rec2.runnable, blocked, any(f.capability_id == "mi.plan.user_override_m" for f in flags),
           chosen.plan_id != rec2.plan.plan_id), evidence=f"missing {pct:.2f}% -> m {rec.plan.m}")
    # Rubin scalar pooling vs V15-PF06 (native mice 3.20.0 / exact rational references)
    cases = json.loads(_data("PF06_CASES_JSON"))
    exp_rows = list(csv.DictReader(io.StringIO(_data("PF06_EXPECTED_CSV").decode("utf-8"))))
    TOL = {"alg": (1e-12, 0.0), "cond": (1e-6, 0.0), "tail": (1e-10, 1e-14), "tailp": (1e-10, 1e-300)}
    keys = {"m": "m", "qbar": "qbar", "ubar": "ubar", "b": "b", "t": "t", "riv": "riv", "lambda": "lambda_", "df": "df",
            "fmi": "fmi", "se": "se", "stat": "stat", "ci_low": "ci_low", "ci_high": "ci_high", "logp": "log_p", "p": "p"}

    def val(text):
        return float(Fraction(text)) if "/" in text else float(text)

    def close(a, e, cls):
        if a is None:
            return False
        a = float(a)
        if math.isinf(e) or math.isinf(a):
            return a == e
        rel, ab = TOL[cls]
        return abs(a - e) <= max(ab, rel * max(abs(a), abs(e)))
    bad, n, adverse = [], 0, []
    for cs in cases["scalar"]:
        res = P.pool_scalar([float(x) for x in cs["Q"]], [float(x) for x in cs["U"]], float(cs["dfcom"]),
                            null=float(cs.get("null", 0)), alternative=cs.get("alternative", "two.sided"))
        if cs["status"] != "ok":
            adverse.append((cs["id"], (res.status, res.reason) == (cs["status"], cs["reason"]) and res.p is None
                            and res.t is None))
            continue
        for row in exp_rows:
            if row["case"] != cs["id"] or row["tolerance_class"] == "status" or row["key"] not in keys:
                continue
            e = val(row["expected"])
            if row["key"] == "p" and e == 0.0:
                ok = res.p == 0.0
            else:
                ok = close(getattr(res, keys[row["key"]]), e, row["tolerance_class"])
            n += 1
            if not ok:
                bad.append(f"{cs['id']}.{row['key']}: {getattr(res, keys[row['key']])!r} vs {e!r}")
    check("M15.pool.pf06_rubin", dict(M15_PURE)["M15.pool.pf06_rubin"], (True, [], True, True),
          (n >= 50, bad, len(adverse) > 0, all(a[1] for a in adverse)), tol="alg rel 1e-12 / cond 1e-6 / tail 1e-10",
          evidence=f"{n} keys compared; adverse {adverse}")
    s18, w18 = amd_mi.refusal("selection")
    s19, w19 = amd_mi.refusal("validation")
    check("M15.refused.r18_r19", dict(M15_PURE)["M15.refused.r18_r19"],
          ("mi.route.r18.refused", True, "mi.route.r19.refused", True, "refused", "refused"),
          (s18, "Alternatives" in w18 and len(w18) > 40, s19, len(w19) > 40, R.ROUTES["MI-R18"].status,
           R.ROUTES["MI-R19"].status))
    from ..analysis.builders import SPECS

    refused = {}
    for s in SPECS:
        if not R.mi_pool_allowed(s.key):
            refused[s.key] = R.refusal_text(s.key)
    core = {"t_one_sample", "t_independent", "t_welch", "t_paired", "lm", "ancova", "logistic", "glm_poisson"}
    check("M15.refused.r22", dict(M15_PURE)["M15.refused.r22"], (True, [], True, [f"MI-R{i:02d}" for i in range(1, 23)]),
          ("mann_whitney" in refused and "anova_rm" in refused,
           sorted(k for k, (cap, why) in refused.items() if cap != "mi.route.r22.refused" or not why),
           core <= {s.key for s in SPECS if R.mi_pool_allowed(s.key)}, sorted(R.ROUTES)),
          evidence=f"{len(refused)} production keys refused")


def _m15_r(ctx, check) -> None:   # noqa: C901 - one linear scenario
    import csv
    import re as _re

    import numpy as np
    import pandas as pd

    from ..core.project import Project
    from ..core.schema import AnalysisResult, EngineInfo
    from ..mi import engine, store
    from ..mi import records as REC
    from ..mi import routes as R
    from ..mi.capabilities import MIRefusal
    from ..mi.missingness import CellState, freeze_view
    from ..mi.plan import recommend

    # ---- small mice run: bit-identical replay of the native mice 3.20.0 chains (V15-PF03) ----
    ref = json.loads(_data("MICE_REF_PF03"))["chains"]
    ds = _frame_ds(_csv_frame(_data("PF03_SX009_CSV")), path="SX009_Missingness.csv")
    view = freeze_view(ds, ["x", "group", "y_mar"])
    rec = recommend(view, ["y_mar"], auxiliaries=["x", "group"], seed=44004, maxit=3)
    plan = rec.plan.with_m(3, recommended=rec.plan.m)
    s = engine.run(plan, view, ctx.dir("m15_engine"), ds=ds)
    pos = np.flatnonzero(view.missing_mask("y_mar"))
    hex_ok = s.is_complete and s.m == 3 and all(
        [float(x).hex() for x in s.imputed[i]["y_mar"]] == [float.fromhex(x).hex() for x in ref[i]["values"]["y"]]
        and (pos + 1).tolist() == ref[i]["values"]["y.rows"] for i in range(3))
    obs = view.state("y_mar") == CellState.OBSERVED
    y = view.values["y_mar"].to_numpy()
    kept = all(np.array_equal(df["y_mar"].to_numpy()[obs], y[obs]) for df in s.completed_all())
    check("M15.engine.native_replay", dict(M15_R)["M15.engine.native_replay"], (True, True, True, [1, 2, 3]),
          (hex_ok, kept, s.eligible_for_pooling, s.manifest.get("streams")), kind="app+R",
          tol="exact (float hex)", evidence=f"{len(pos)} imputed cells x 3 chains; set {s.set_id}")
    # ---- set saved in a project, reopened, checksums; a tampered blob refused ----
    proj = Project(ds)
    store.attach(proj, s)
    res = AnalysisResult(kind="mi_pooled_kit", title="pooled (kit)", engine=EngineInfo(engine="R", version="R"),
                         script="", inputs={})
    res.values["imputation_set"] = {"set_id": s.set_id, "manifest_sha256": s.manifest_sha256}
    proj.results.append(res)
    pth = ctx.dir("m15_project") / "mi.sxp"
    proj.save(pth)
    back = Project.open(pth)
    got = back.imputation_sets.get(s.set_id)
    sums = [store.frame_sha256(got.completed(i)) for i in range(1, 4)]
    want_sums = [m["completed_sha256"] for m in s.manifest["imputations"]]
    con = sqlite3.connect(pth)
    try:
        fmt = json.loads(con.execute("SELECT value FROM meta WHERE key = 'version'").fetchone()[0])
        (blob,) = con.execute("SELECT archive FROM imputation_sets").fetchone()
    finally:
        con.close()
    zin = zipfile.ZipFile(io.BytesIO(bytes(blob)))
    members = {i.filename: zin.read(i) for i in zin.infolist()}
    victim = next(k for k in sorted(members) if k != "manifest.json" and b"1" in members[k])
    members[victim] = members[victim].replace(b"1", b"2", 1)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for k, v in members.items():
            z.writestr(k, v)
    bad_p = ctx.dir("m15_project") / "tampered.sxp"
    bad_p.write_bytes(pth.read_bytes())
    con = sqlite3.connect(bad_p)
    try:
        con.execute("UPDATE imputation_sets SET archive = ?", (buf.getvalue(),))
        con.commit()
    finally:
        con.close()
    try:
        Project.open(bad_p).imputation_sets.get(s.set_id)
        tamper = "not refused"
    except MIRefusal as e:
        tamper = e.capability_id
    check("M15.set.save_reopen", dict(M15_R)["M15.set.save_reopen"],
          (3, s.manifest_sha256, want_sums, True, "mi.store.integrity"),
          (fmt, got.manifest_sha256, sums, got.completed(2).equals(s.completed(2)), tamper), kind="app+R",
          evidence=f"project format {fmt}; tampered member {victim}")
    # ---- MI-R01..R05 on the fixed completions of V15-PF07 ----
    exp: dict[str, dict[str, float]] = {}
    for row in csv.DictReader(io.StringIO(_data("PF07_EXPECTED_CSV").decode("utf-8"))):
        exp.setdefault(row["config"], {})[row["key"]] = float(row["expected"])
    p7 = _write(ctx, "PF07_data.csv", _data("PF07_DATA_CSV"))
    from ..core.importers import import_file

    d7 = import_file(p7)
    labels = {"grp": {1: "A", 2: "B"}, "arm3": {1: "Control", 2: "Low", 3: "High"}, "ybin": {0: "No", 1: "Yes"}}
    for v in d7.variables:
        if v in labels:
            d7.set_variable_field(v, "measure", "nominal")
            d7.var(v).value_labels = dict(labels[v])
        elif d7.var(v).storage.value == "numeric":
            d7.set_variable_field(v, "measure", "continuous")
    long = pd.read_csv(io.BytesIO(_data("PF07_COMPLETIONS_CSV")), keep_default_na=True)
    comp = []
    for i in sorted(long[".imp"].unique()):
        f = long[long[".imp"] == i].drop(columns=[".imp", ".id"]).reset_index(drop=True)
        f.index = d7.raw.index
        comp.append(f)
    configs = {
        "C01": R.MIAnalysisSpec("t_one_sample", {"dependent": ["y"]}, {"mu": 0.0}),
        "C04": R.MIAnalysisSpec("t_paired", {"first": ["post"], "second": ["pre"]}),
        "C05": R.MIAnalysisSpec("lm", {"dependent": ["y"], "predictors": ["x1", "x2", "grp", "arm3"]}),
        "C07": R.MIAnalysisSpec("logistic", {"dependent": ["ybin"], "predictors": ["x1", "grp"]}),
        "C08": R.MIAnalysisSpec("glm_poisson", {"dependent": ["count"], "predictors": ["x1", "grp"],
                                                "exposure": ["time"]})}
    amap = {v.alias: v.name for v in d7.variables.values()}
    ident = R.SetIdentity(set_id="PF07-fixed", plan_id="fixture", plan_hash="n/a", m_planned=5)
    w = ctx.worker()
    out, bad, n = {}, [], 0
    try:
        for cid, spec in configs.items():
            rr = R.run(w, d7, spec, comp, ident, workdir=ctx.dir(f"m15_pf07_{cid}"))
            out[cid] = rr
            if rr.get("status") not in ("ok", "warning"):
                bad.append(f"{cid}: {rr.get('status')} {rr.get('reason')} {rr.get('message')}")
                continue
            e = exp[cid]
            for t in rr["terms"]:
                name = t["term_r"] if cid in ("C01", "C04") else _re.sub(r"v\d{3,4}", lambda m: amap.get(m.group(0),
                                                                                                    m.group(0)), t["term_r"])
                se = e[f"pooled.{name}.se"]
                for k in ("qbar", "ubar", "b", "t", "df", "riv", "lambda", "fmi", "se", "ci_low", "ci_high"):
                    got_v = math.inf if t[k] == "Inf" else float(t[k])
                    want_v = e[f"pooled.{name}.{k}"]
                    ok = (abs(got_v - want_v) / se <= 1e-9) if k in ("qbar", "ci_low", "ci_high") else \
                        abs(got_v - want_v) <= 1e-9 * abs(want_v)
                    n += 1
                    if not ok:
                        bad.append(f"{cid} {name}.{k}: {got_v!r} vs {want_v!r}")
                for p in rr["per_imputation"]:
                    i = p["imputation"]
                    sei = math.sqrt(e[f"imp{i}.cov[{name},{name}]"])
                    n += 1
                    if abs(p["estimates"][t["term"]] - e[f"imp{i}.{name}.est"]) / sei > 1e-9:
                        bad.append(f"{cid} imp{i} {name} estimate")
    finally:
        w.stop()
    check("M15.pool.pf07_core", dict(M15_R)["M15.pool.pf07_core"], (True, []), (n >= 100, bad), kind="app+R",
          tol="pooled rel 1e-9 (location keys on the SE scale); per-imputation estimates 1e-9 SE",
          evidence=f"{n} values; routes {[out[c].get('route_id') for c in out]}")
    # ---- the sealed pooled record ----
    r5 = out.get("C05") or {}
    sealed = REC.seal(r5) if r5.get("status") in ("ok", "warning") else {}
    try:
        REC.verify(sealed)
        verified = True
    except Exception as e:      # noqa: BLE001
        verified = f"{type(e).__name__}: {e}"
    tampered = json.loads(json.dumps(sealed))
    msg = ""
    try:
        tampered["terms"][1]["qbar"] = float(tampered["terms"][1]["qbar"]) + 1e-6
        REC.verify(tampered)
        msg = "tampered record verified"
    except REC.RecordError as e:
        msg = str(e)
    except Exception as e:      # noqa: BLE001
        msg = f"{type(e).__name__}: {e}"
    check("M15.record.sealed", dict(M15_R)["M15.record.sealed"],
          (R.RESULT_SCHEMA, "MI-R03", 5, True, True),
          (sealed.get("schema"), sealed.get("route_id"), len(sealed.get("per_imputation") or []), verified,
           "digest mismatch" in msg), kind="app+R", evidence=msg)


# ==== N1: native Windows file dialogs =====================================================================================
def case_n1(ctx) -> None:
    """Native Windows file dialogs on a REAL display (native_suite); BLOCKED offscreen, never a PASS."""
    from . import native_dialogs as ND
    from . import native_suite as NS
    from ..core import profile

    declared = dict(NS.NATIVE_CHECKS)
    before = list(ND.ROUTES)
    old_profile = os.environ.get(profile.PROFILE_ENV)
    out = ctx.dir("n1")
    rows: list[dict[str, Any]] = []
    why = ""
    try:
        NS.run(out)
        found = sorted(out.glob("native_dialogs_results_*.json"))
        rows = json.loads(found[-1].read_text(encoding="utf-8"))["results"] if found else []
        n1_routes = list(ND.ROUTES)
    except Exception as e:      # noqa: BLE001 - a crash is a FAIL of every unrecorded N1 check
        why = f"{type(e).__name__}: {e}"
        n1_routes = list(ND.ROUTES)
    finally:
        ND.ROUTES[:] = before + [dict(r, case="N1") for r in n1_routes if r not in before]
        ND.set_workdir(ctx.work)
        if old_profile is None:
            os.environ.pop(profile.PROFILE_ENV, None)
        else:
            os.environ[profile.PROFILE_ENV] = old_profile
    done = set()
    for r in rows:
        cid = r.get("check_id")
        if cid not in declared or cid in done:
            why = why or f"{cid}: {r.get('actual')}"
            continue
        done.add(cid)
        if r.get("status") == "BLOCKED":
            ctx.blocked(cid, declared[cid], f"{r.get('actual')} - {r.get('evidence')}")
        else:
            ctx.check(cid, declared[cid], r.get("expected"), r.get("actual"), ok=r.get("status") == "PASS",
                      kind="app", evidence=str(r.get("evidence", ""))[:400])
    for cid, name in NS.NATIVE_CHECKS:
        if cid not in done:
            ctx.check(cid, name, "recorded by the native-dialog suite", why or "not recorded", ok=False)


from .cases_g15 import case_g15  # noqa: E402  (the MI workspace GUI, MIGUI-K01..K10)

CASES = [("C15", case_c15), ("P15", case_p15), ("R15", case_r15), ("T15", case_t15), ("M15", case_m15),
         ("G15", case_g15), ("N1", case_n1)]
