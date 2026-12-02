"""Execution-only A3 adapter seam: run one pilot case through the REAL Qt pages and record what is displayed.

Dataset preparation is identical to the A1 worker (same `setup`). Then the real MainWindow is built, the case's page
is opened from the sidebar, the request is entered into the page's own form widgets (Analysis Builder slots and options,
the Mixed page's load_spec + form, the Survey page's design controls), the form state is read back and must equal the
request, and the page's own Run / Fit button is clicked. Recorded: the displayed result document (headings and table
cells read from the rendered QTextDocument), the result object behind it, the Copy-tables clipboard text and the form
state. No oracle, no expected values, no statistical computation here. One case per process.
"""
import argparse, json, os, sys, time, traceback
from pathlib import Path

try:  # frozen QA build / candidate source
    from statexplore.ata_pilot import CASES, DESIGN_CASE, setup, sha, dump
except ImportError:  # source pilot against the accepted alpha.2 source (no seam module): sibling worker file
    from pilot_worker import CASES, DESIGN_CASE, setup, sha, dump

PAGES = {'mixed': 'Mixed & Longitudinal Models', 'survey': 'Survey Analysis', 'design': 'Research Design'}


def isolate_settings(ini):
    """Every QSettings object of this QA process reads / writes the empty INI file `ini`, never the owner's registry
    (FABLE-W0-05-01 / R6-01): the class is replaced in PySide6.QtCore itself - so function-local
    `from PySide6.QtCore import QSettings` gets it too - and in every already imported statexplore module."""
    import PySide6.QtCore as qc
    base = getattr(qc, '_ata_original_QSettings', qc.QSettings)
    qc._ata_original_QSettings = base

    class IsolatedSettings(base):
        def __init__(self, *args, **kwargs):
            super().__init__(ini, base.IniFormat)
    qc.QSettings = IsolatedSettings
    for name, mod in list(sys.modules.items()):
        q = getattr(mod, 'QSettings', None)
        if name.startswith('statexplore.') and isinstance(q, type) and issubclass(q, base):
            mod.QSettings = IsolatedSettings
    return IsolatedSettings


def page_error(page):
    """Mixed / Survey pages report a failed fit as red text in the output, not as a dialog (R6-02)."""
    html = page.output.toHtml().lower()
    return page.output.toPlainText().strip() if '#c62828' in html else None


def wait(app, cond, timeout, what, dialogs=(), page=None):
    from PySide6.QtCore import QEventLoop
    t0 = time.monotonic()
    while not cond():
        if dialogs:
            raise RuntimeError('the page showed a message instead of a result: ' + json.dumps(list(dialogs)))
        if page is not None and page_error(page):
            raise RuntimeError('the page showed an error instead of a result: ' + page_error(page)[:2000])
        app.processEvents(QEventLoop.AllEvents, 50)
        if time.monotonic() - t0 > timeout:
            raise TimeoutError('timed out waiting for ' + what)
        time.sleep(0.01)


def displayed_tables(doc):
    """[{'title', 'rows': [[cell text]]}] in document order; title = the nearest preceding level-3 heading."""
    from PySide6.QtGui import QTextCursor
    out, seen, heading = [], set(), None
    block = doc.begin()
    while block.isValid():
        table = QTextCursor(block).currentTable()
        if table is not None:
            key = table.firstPosition()
            if key not in seen:
                seen.add(key)
                rows = []
                for r in range(table.rows()):
                    row = []
                    for c in range(table.columns()):
                        cell = table.cellAt(r, c)
                        cur = cell.firstCursorPosition()
                        cur.setPosition(cell.lastCursorPosition().position(), QTextCursor.KeepAnchor)
                        row.append(cur.selectedText().replace(' ', '\n').strip())
                    rows.append(row)
                out.append({'title': heading, 'rows': rows})
        elif block.blockFormat().headingLevel() == 3:
            heading = block.text().strip()
        block = block.next()
    return out


def click_when_enabled(app, button, what, dialogs):
    """The application disables Run / Fit while it is busy (MainWindow warms up R 300 ms after start); a click on a
    disabled button is silently ignored. Wait until the page enables it, then click."""
    wait(app, button.isEnabled, 300, what + ' to become enabled', dialogs)
    button.click()


def set_combo(combo, value, what):
    i = combo.findData(value)
    if i < 0:
        raise ValueError(f'{what}: value {value!r} not offered by the form')
    combo.setCurrentIndex(i)


def run_case(case, path, out, rscript, rlib, offscreen):
    ds, kind, roles, opts, spec = setup(case, path)       # pinned input checked BEFORE the environment is touched
    if offscreen:
        os.environ['QT_QPA_PLATFORM'] = 'offscreen'
    os.environ['STATEXPLORE_RSCRIPT'] = str(rscript)
    os.environ['STATEXPLORE_R_LIB'] = str(rlib)
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication, QCheckBox, QComboBox, QLineEdit, QMessageBox
    app = QApplication.instance() or QApplication([])
    from statexplore.core.project import Project
    from statexplore.gui.main_window import SECTIONS, MainWindow
    from statexplore.gui.state import AppState
    ini = str(out / 'settings.ini')
    isolate_settings(ini)
    dialogs = []

    def record(box_kind):
        # a modal message box would block the unattended run until the time limit: record it and fail fast (05-03)
        def box(parent, title, text, *a, **k):
            dialogs.append({'kind': box_kind, 'title': str(title), 'text': str(text)})
            return QMessageBox.Ok
        return box
    for box_kind in ('information', 'warning', 'critical', 'question'):
        setattr(QMessageBox, box_kind, staticmethod(record(box_kind)))
    w = MainWindow(AppState())
    w.resize(1400, 950)
    w.show()
    w.state.set_project(Project(ds))
    page_name = PAGES.get(kind, 'Analysis Builder')
    w.sidebar.setCurrentRow(SECTIONS.index(page_name))
    app.processEvents()
    page = w.pages[page_name]
    if w.stack.currentWidget() is not page:
        raise RuntimeError('sidebar did not open ' + page_name)
    form = {}
    if page_name == 'Analysis Builder':
        from PySide6.QtCore import Qt
        items = [page.tree.topLevelItem(i).child(j) for i in range(page.tree.topLevelItemCount())
                 for j in range(page.tree.topLevelItem(i).childCount())
                 if page.tree.topLevelItem(i).child(j).data(0, Qt.UserRole) == kind]
        if len(items) != 1:
            raise RuntimeError(f'analysis {kind} not uniquely offered by the Analysis Builder')
        page.tree.setCurrentItem(items[0])
        app.processEvents()
        for slot, names in roles.items():
            sw = page.slot_widgets[slot]
            if sw.multi:
                sw.selector.set_selected(names)
            else:
                set_combo(sw.combo, names[0], slot)
        for k, v in opts.items():
            ow = page.option_widgets[k]
            if isinstance(ow, QComboBox) and v is None:   # an unset level choice: the form's own '— choose —' entry
                if ow.count() == 0 or ow.itemData(0) is not None:
                    raise ValueError(f'{k}: the form offers no unset choice')
                ow.setCurrentIndex(0)
            elif isinstance(ow, QComboBox):
                set_combo(ow, v, k)
            elif isinstance(ow, QLineEdit):
                ow.setText(v)
            elif isinstance(ow, QCheckBox):
                ow.setChecked(bool(v))
            else:
                ow.setValue(v)
        app.processEvents()
        vars_, o = page._values()
        vars_ = {k: v for k, v in vars_.items() if v}   # slots left empty by the request (e.g. block 3) are not roles
        form = {'variables': vars_, 'options': o}
        if vars_ != roles or o != opts:
            raise RuntimeError(f'form state differs from the request: {form} vs {roles} {opts}')
        click_when_enabled(app, page.run_btn, 'the Run button', dialogs)
        wait(app, lambda: page.current is not None, 300, 'the Analysis Builder result', dialogs, page)
        result = page.current[0]
    elif kind == 'mixed':
        page.load_spec(spec)
        app.processEvents()
        got = page._spec().to_dict()
        form = {'spec': got}
        if got != spec.to_dict():
            raise RuntimeError('Mixed page form differs from the requested specification: ' + json.dumps(
                {k: (got.get(k), v) for k, v in spec.to_dict().items() if got.get(k) != v}, default=str))
        click_when_enabled(app, page.fit_btn, 'the Fit button', dialogs)
        wait(app, lambda: page.current is not None, 300, 'the Mixed page result', dialogs, page)
        result = page.current
        if page.fitted_spec.to_dict() != spec.to_dict():
            raise RuntimeError('fitted specification differs from the request')
    elif kind == 'design':   # Research Design (B-02): the form's own widgets, Calculate, the page's report
        from dataclasses import asdict
        n = DESIGN_CASE[case][1]
        set_combo(page.design, spec.design, 'design'); app.processEvents()
        page.effect.setValue(spec.effect); page.alpha.setValue(spec.alpha); page.target.setValue(spec.target)
        set_combo(page.sides, spec.sides, 'sides'); page.ratio.setValue(spec.ratio); page.attrition.setValue(spec.attrition)
        page.m.setValue(spec.cluster_size); page.icc.setValue(spec.icc); page.use_n.setChecked(True); page.n.setValue(n)
        app.processEvents()
        got = asdict(page.spec())
        form = {'spec': got, 'planned_n': page.n.value()}
        if {k: got[k] for k in ('design', 'effect', 'alpha', 'target', 'sides', 'ratio', 'attrition', 'cluster_size', 'icc')} != \
                {k: asdict(spec)[k] for k in ('design', 'effect', 'alpha', 'target', 'sides', 'ratio', 'attrition', 'cluster_size', 'icc')} or page.n.value() != n:
            raise RuntimeError('Research Design form differs from the request: ' + json.dumps(form, default=str))
        click_when_enabled(app, page.calc, 'the Calculate button', dialogs)
        wait(app, lambda: page.last is not None, 60, 'the Research Design report', dialogs)
        result = page.last
    else:
        set_combo(page.weight, spec.weight, 'weight'); set_combo(page.psu, spec.psu, 'psu'); set_combo(page.strata, spec.strata, 'strata')
        page.nest.setChecked(spec.nest); set_combo(page.lonely, spec.lonely_psu, 'lonely_psu'); set_combo(page.kind, 'mean', 'analysis')
        page.var_sel.set_selected(['y'])
        app.processEvents()
        d = page.design()
        form = {'design': d.to_dict(), 'kind': page.kind.currentData(), 'variables': page.var_sel.selected()}
        if d.to_dict() != spec.to_dict() or form['variables'] != ['y']:
            raise RuntimeError('Survey page form differs from the request: ' + json.dumps(form, default=str))
        click_when_enabled(app, page.run_btn, 'the Run button', dialogs)
        wait(app, lambda: page.current is not None, 300, 'the Survey page result', dialogs, page)
        result = page.current
    app.processEvents()
    page.copy_btn.click()
    app.processEvents()
    output = page.out if kind == 'design' else page.output
    dump(out / 'gui_form.json', form)
    dump(out / 'gui_result.json', result if kind == 'design' else result.to_dict())
    dump(out / 'gui_display.json', {'page': page_name, 'title': w.windowTitle(), 'tables': displayed_tables(output.document()),
                                    'text': output.toPlainText()})
    (out / 'gui_clipboard.tsv').write_text(QApplication.clipboard().text(), encoding='utf-8')
    rs = getattr(w.state._worker, 'rscript', None)
    if dialogs:
        raise RuntimeError('unexpected message: ' + json.dumps(dialogs))
    dump(out / 'gui_environment.json', {'platform': app.platformName(), 'frozen': bool(getattr(sys, 'frozen', False)),
                                        'gui_rscript_sha256': sha(rs) if rs else None,
                                        'settings_file': 'settings.ini' if Path(w.state.settings.fileName()).resolve() == Path(ini).resolve() else w.state.settings.fileName(),
                                        'executable_sha256': sha(sys.executable) if getattr(sys, 'frozen', False) else None,
                                        'app_version': __import__('statexplore').__version__,
                                        'source_module': __import__('statexplore').__file__, 'dataset_sha256': sha(path)})
    w.state.dirty = False
    w.state.shutdown_r()
    w.close()
    dump(out / 'gui_status.json', {'status': 'COMPLETED'})


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument('--case', choices=CASES, required=True); p.add_argument('--dataset', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True); p.add_argument('--rscript', type=Path, required=True)
    p.add_argument('--rlib', type=Path, required=True); p.add_argument('--offscreen', action='store_true')
    if sys.stderr is None:  # windowed exe: argparse would write to None (see ata_pilot)
        sys.stderr = open(os.devnull, 'w')
    try:
        a = p.parse_args(argv)
    except SystemExit as e:
        return e.code if isinstance(e.code, int) else 2
    try:
        a.out.mkdir(parents=True, exist_ok=False)
    except OSError:
        return 3
    try:
        run_case(a.case, a.dataset.resolve(), a.out.resolve(), a.rscript.resolve(), a.rlib.resolve(), a.offscreen)
        return 0
    except Exception as e:
        try:
            dump(a.out / 'gui_status.json', {'status': 'ERROR', 'type': type(e).__name__, 'message': str(e), 'traceback': traceback.format_exc()})
        except Exception:
            pass
        return 1


if __name__ == '__main__':
    sys.exit(main())
