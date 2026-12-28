"""P180 (v1.8.0, SX-ACC-1.8.0-1): the Meta-analysis page driven in a real main window (cases_b2._Win: isolated profile, real pages, real
AppState, the bundled R and metafor). Buttons are pressed with their own click() method; no input is sent to the desktop. A dialog
nobody expected or an exception in an application slot fails every check of its window. Expected numbers are the independent reference
values embedded in x180_data; a phase in which Stop is pressed is reached by an event of the application, never by a pause.

  P180.page.example          restraints table: suggested columns taken over, direction confirmed, run, result = reference
  P180.page.zero_cell        Z01: the run is blocked, no choice is preselected, the 0.5 choice shows its consequence first; result = reference
  P180.plots.drawn           forest, leave-one-out and funnel plot of the result: a picture, 12 studies, a study can be selected
  P180.state.out_of_date     a changed level marks the result as out of date; undo makes it current again
  P180.export.current_only   an out-of-date result cannot be exported: button off, page and export refuse, nothing written; a current one can
  P180.project.reopen        saved and opened again: the same numbers, still current, the same step
  P180.stop.queued           Stop while the run waits behind another R job; that job is not disturbed
  P180.stop.active           Stop while R calculates: prompt, nothing recorded, the R process is gone
  P180.stop.finished         Stop after R has answered and before the result is shown: nothing recorded
  P180.stop.next_fit         after each Stop the next run gives the reference result, identical every time
"""
from __future__ import annotations

import threading
import time

from . import x180_data as D

PAGE_CHECKS = [
    ("P180.page.example", "worked example from the columns to the result"),
    ("P180.page.zero_cell", "a zero cell blocks the run until a choice is confirmed; the 0.5 result is the reference"),
    ("P180.plots.drawn", "forest, leave-one-out and funnel plot drawn, a study selected"),
    ("P180.state.out_of_date", "a changed setting marks the result as out of date; undo makes it current"),
    ("P180.export.current_only", "export refused while the result is out of date, possible when it is current"),
    ("P180.project.reopen", "saved and opened again: same numbers, current, same step"),
]
STOP_CHECKS = [
    ("P180.stop.queued", "Stop a run that waits behind another R job; the other job completes"),
    ("P180.stop.active", "Stop while R calculates: prompt, nothing recorded, R process ended"),
    ("P180.stop.finished", "Stop after R has answered and before the result is shown: nothing recorded"),
    ("P180.stop.next_fit", "the next run after each Stop gives the reference result"),
]
_NAME = dict(PAGE_CHECKS + STOP_CHECKS)
CHECK_IDS = {"P180": list(_NAME)}
WAIT, TOL = 180.0, 1e-6
KEYS = (("estimate", "estimate"), ("tau2", "tau2"), ("se_used", "se"), ("low", "ci_lower"), ("high", "ci_upper"))


def _reference(name: str) -> dict:
    import json

    return json.loads(D.load("reference.json"))["pools"][name]


def _until(g, cond, what: str, seconds: float = WAIT) -> None:
    end = time.monotonic() + seconds
    while not cond():
        if time.monotonic() > end:
            raise RuntimeError(f"not reached in {seconds:.0f} s: {what}")
        g.pump(0.02)


def _open(ctx, g, name: str, text: bytes | None = None):
    from ..core.importers import import_file
    from ..core.project import Project

    p = ctx.dir("data") / f"{name}.csv"
    p.write_bytes(D.load(f"{name}.csv") if text is None else text)
    g.st.set_project(Project(import_file(p)))
    page = g.page("Meta-analysis")
    g.pump()
    return page


def _map(g, page) -> None:
    """The Map step as a person does it: take the suggestions over, confirm the direction."""
    page.go("Map")
    page.map.use.click()
    page.map.confirm.setChecked(True)
    g.pump()


def _run(g, page) -> None:
    page.go("Run")
    if not page.run.run.isEnabled():
        raise RuntimeError(f"the run is not offered: {page.run.why.text()}")
    page.run.run.click()


def _idle(g, page, what: str) -> None:
    _until(g, lambda: page.ctl.running is None and not g.st._busy, what)


def _numbers(page) -> list | None:
    r = page.ctl.result()
    m = (r.values["meta"].get("main") or {}) if r is not None else {}
    return [m.get(a) for a, _b in KEYS] if m else None


def _close(got: list | None, ref: dict) -> bool:
    want = [ref["estimate"], ref["tau2"], *(ref["modified_kh"][b] for _a, b in KEYS[2:])]
    return got is not None and all(isinstance(x, (int, float)) and abs(x - y) <= TOL * max(1.0, abs(y)) for x, y in zip(got, want))


def _page(ctx, g, check) -> None:
    # -- worked example
    page = _open(ctx, g, "restraints")
    untouched = page.ctl.slot is None and not page.map.confirm.isChecked()
    _map(g, page)
    page.go("Check")
    ck = page.ctl.check()[0]
    page.ctl.change(leave_one_out=True)
    _run(g, page)
    _idle(g, page, "the worked example")
    ref, first = _reference("restraints|RR|none|REML"), _numbers(page)
    check("P180.page.example", _NAME["P180.page.example"],
          {"nothing_confirmed_before": True, "studies": 12, "blocked": False, "reference": True, "step": "Interpret", "current": True},
          {"nothing_confirmed_before": untouched, "studies": ck.k, "blocked": ck.blocked, "reference": _close(first, ref), "step": page.step,
           "current": "Current result" in page.results.banner.text()}, kind="app+R", tol="1e-6 x max(1, |ref|)", evidence=f"{first}; {page.head.text()}")
    _plots(g, page, check)
    _states(ctx, g, page, check, first)
    # -- zero cell
    from ..gui.meta import decisions as DC

    page = _open(ctx, g, "Z01")
    _map(g, page)
    page.go("Run")
    blocked = not page.run.run.isEnabled()
    before = g.st.dataset.raw.copy(deep=True)
    page.go("Check")
    box = page.check.box
    if not page.check.select_issue("meta.sparse.pause"):
        raise RuntimeError("the zero cell is not among the findings")
    ids, preselected = [c.id for c in DC.choices(box.issue, box.ck)], any(b.isChecked() for b in box.group.buttons())
    box.group.buttons()[ids.index("add_half")].click()
    box.preview()
    shown, unchanged = box.effect.text(), page.ctl.syn.sparse == "pause"
    box.reason.setText("acceptance check")
    box.ok.click()
    g.pump()
    _run(g, page)
    _idle(g, page, "the zero-cell example")
    got = _numbers(page)
    check("P180.page.zero_cell", _NAME["P180.page.zero_cell"],
          {"run_blocked": True, "preselected": False, "consequence_first": True, "reference": True, "counts_unchanged": True, "labelled": True},
          {"run_blocked": blocked, "preselected": preselected, "consequence_first": "Ward-01" in shown and unchanged,
           "reference": _close(got, _reference("Z01|RR|half|REML")), "counts_unchanged": bool(before.equals(g.st.dataset.raw)),
           "labelled": any("0.5" in t.text() for t in _labels(page.results.pages["summary"]))}, kind="app+R", tol="1e-6 x max(1, |ref|)",
          evidence=f"choices {ids}; {shown[:200]}")


def _labels(w) -> list:
    from PySide6.QtWidgets import QLabel

    return w.findChildren(QLabel)


def _plots(g, page, check) -> None:
    from PySide6.QtGui import QImage

    want, got = {}, {}
    for kind in ("forest", "leave_one_out", "funnel"):
        tab = page.results.plots[kind]
        page.results.tabs.setCurrentWidget(tab)
        _until(g, lambda t=tab: t.done and not t.waiting, f"the {kind} plot", 60)
        note, image = tab.note.text(), False
        if tab.view.has_image():
            img = tab.view._pix.toImage().convertToFormat(QImage.Format_Grayscale8)
            image = any(img.pixelColor(x, y).lightness() < 128 for x in range(0, img.width(), 3) for y in range(0, img.height(), 3))
        tab.step(1)
        g.pump()
        want[kind] = {"note": "", "ink": True, "studies": 12, "selected_and_framed": True}
        got[kind] = {"note": note, "ink": image, "studies": len(set(tab.plot.order)) if tab.plot is not None else 0,
                     "selected_and_framed": tab.row is not None and tab.view.mark is not None}
    check("P180.plots.drawn", _NAME["P180.plots.drawn"], want, got)


def _states(ctx, g, page, check, first) -> None:
    from ..core.project import Project
    from ..export.bundle import ExportError
    from ..export.meta_export import export_publication

    ctl, project, res = page.ctl, page.ctl.state.project, page.results

    def state():
        page.go("Interpret")
        g.pump()
        return {"out_of_date": "OUT OF DATE" in res.banner.text(), "current": ctl.status(ctl.result()).current, "export": res.export.isEnabled()}

    def export(folder):
        try:
            return len(export_publication(project, ctl.result().id, folder, include_data=False, formats=("svg",)))
        except ExportError:
            return "refused"
    ctl.change(level=0.9)
    changed, stale_dir, now_dir = state(), ctx.dir("export_stale"), ctx.dir("export_current")
    res._export()                                         # also when it is reached without the button: no dialog, no file
    note, tried, left = res.export_note.text(), export(stale_dir), [p.name for p in stale_dir.rglob("*")]
    page.btn["undo"].click()
    back = state()
    check("P180.state.out_of_date", _NAME["P180.state.out_of_date"],
          [{"out_of_date": True, "current": False, "export": False}, {"out_of_date": False, "current": True, "export": True}, first], [changed, back, _numbers(page)])
    written = export(now_dir)
    check("P180.export.current_only", _NAME["P180.export.current_only"], {"page": True, "export": "refused", "files": [], "current_writes": True},
          {"page": note.startswith("Not exported"), "export": tried, "files": left, "current_writes": isinstance(written, int) and written > 3},
          evidence=f"{note}; {written} files for the current result")
    path = ctx.dir("project") / "meta.sxp"
    step = page.step
    if not g.w._save_to(path):
        raise RuntimeError("the project was not saved")
    g.st.dirty = False
    ok = g.w.open_project(str(path))
    page = g.page("Meta-analysis")
    page.go(page.step)
    g.pump(0.2)
    check("P180.project.reopen", _NAME["P180.project.reopen"], {"opened": True, "format": 6, "numbers": first, "current": True, "step": step},
          {"opened": ok, "format": Project.open(path).loaded_version, "numbers": _numbers(page), "current": page.ctl.status(page.ctl.result()).current, "step": page.step})


def _many(k: int) -> bytes:
    rows = [f"S{i:04d},{(i * 37 % 101) / 200:.4f},{0.05 + (i * 13 % 17) / 200:.4f}" for i in range(1, k + 1)]
    return ("study,yi,se\n" + "\n".join(rows) + "\n").encode()


def _stop(ctx, g, check) -> None:
    from ..rbridge.worker import RWorker

    sent, request, wait, ours = threading.Event(), RWorker.request, RWorker._await, {"on": False}

    def _request(w, cmd, args=None, *a, **k):
        ours["on"] = "metafor" in ((args or {}).get("script") or "")
        return request(w, cmd, args, *a, **k)

    def _wait(w, req_id, *a, **k):                         # the script was written to R, its answer is awaited
        if ours["on"] and req_id != "ready":
            sent.set()
        return wait(w, req_id, *a, **k)
    st, ref = g.st, _reference("restraints|RR|none|REML")
    same: list = []

    def press(page):
        page.go("Run")
        on = page.run.stop.isEnabled()
        page.run.stop.click()
        g.pump()
        return on

    def after(page):
        return {"stopped": "Stopped" in page.run.message.text(), "results": len(st.project.results), "stop_off": not page.run.stop.isEnabled(), "run_offered": page.run.run.isEnabled()}

    def fit(page):
        _run(g, page)
        _idle(g, page, "a run after Stop")
        same.append(_numbers(page))
    want = {"stopped": True, "stop_off": True, "run_offered": True, "button": True}
    RWorker.request, RWorker._await = _request, _wait
    try:
        page = _open(ctx, g, "restraints")
        _map(g, page)
        fit(page)                                         # R is running now
        if not sent.is_set():
            raise RuntimeError("the calculation was not seen on its way to R: the Stop checks would prove nothing")
        n = len(st.project.results)
        # -- queued
        release, other = threading.Event(), []
        st.run_r(lambda _s: release.wait(WAIT), other.append, lambda m: other.append(m))
        sent.clear()
        try:
            _run(g, page)
            g.pump(0.2)
            on = press(page)
            started = sent.is_set()
        finally:
            release.set()
        _idle(g, page, "Stop of a waiting run")
        check("P180.stop.queued", _NAME["P180.stop.queued"], {**want, "results": n, "sent_to_r": False, "other_job": [True]},
              {**after(page), "button": on, "sent_to_r": started or sent.is_set(), "other_job": other}, kind="app+R")
        fit(page)
        # -- finished, not shown: the worker thread is waited for without processing events
        n = len(st.project.results)
        _run(g, page)
        done = st._r_pool.waitForDone(int(WAIT * 1000))
        on = press(page)
        _idle(g, page, "Stop after the answer")
        check("P180.stop.finished", _NAME["P180.stop.finished"], {**want, "results": n, "r_finished": True}, {**after(page), "button": on, "r_finished": bool(done)}, kind="app+R")
        fit(page)
        # -- active: 600 studies, each left out once
        page = _open(ctx, g, "many", _many(600))
        page.ctl.set(page.ctl.syn.with_(kind="generic", measure="GEN", columns={"study": "study", "yi": "yi", "se": "se"}, direction_confirmed=True,
                                        leave_one_out=True, leave_one_out_confirmed=True))
        sent.clear()
        _run(g, page)
        _until(g, sent.is_set, "the calculation in R")
        proc, busy = st._worker._proc, page.ctl.running is not None
        t0 = time.monotonic()
        on = press(page)
        _idle(g, page, "Stop of a running calculation")
        _until(g, lambda: proc.poll() is not None, "the end of the R process", 30)
        took = time.monotonic() - t0
        check("P180.stop.active", _NAME["P180.stop.active"], {**want, "results": 0, "was_running": True, "prompt": True},
              {**after(page), "button": on, "was_running": busy, "prompt": took < 30}, kind="app+R", evidence=f"R ended {took:.1f} s after Stop")
        page = _open(ctx, g, "restraints")
        _map(g, page)
        fit(page)
        check("P180.stop.next_fit", _NAME["P180.stop.next_fit"], {"runs": 4, "reference": [True] * 4, "identical": True},
              {"runs": len(same), "reference": [_close(x, ref) for x in same], "identical": all(x == same[0] for x in same)}, kind="app+R",
              tol="1e-6 x max(1, |ref|); identical to each other", evidence=str(same[0]))
    finally:
        RWorker.request, RWorker._await = request, wait


def case_p180(ctx) -> None:
    from PySide6.QtWidgets import QApplication

    from ..gui import gui_gc
    from .cases_b2 import _with_window

    app = QApplication.instance() or QApplication([])
    gui_gc.install(app)                     # as main() does: no garbage collection on a drawing thread
    try:
        _with_window(ctx, "meta_page", PAGE_CHECKS, lambda g, check: _page(ctx, g, check))
        _with_window(ctx, "meta_stop", STOP_CHECKS, lambda g, check: _stop(ctx, g, check))
    finally:
        gui_gc.uninstall()


CASES = [("P180", case_p180)]
