"""Execution-only A3 adapter seam: run one pilot case through the REAL Qt pages and record what is displayed.

Dataset preparation is identical to the A1 worker (same `setup`). Then the real MainWindow is built, the case's page
is opened from the sidebar, the request is entered into the page's own form widgets (Analysis Builder slots and options,
the Mixed page's load_spec + form, the Survey page's design controls), the form state is read back and must equal the
request, and the page's own Run / Fit button is clicked. Recorded: the displayed result document (headings and table
cells read from the rendered QTextDocument), the result object behind it, the Copy-tables clipboard text and the form
state. No oracle, no expected values, no statistical computation here. One case per process.

Adapter 0.6.0 (ATA-CONTRACT-1.6.0): the C + D cases with a page route (GUI_2XX) run through their real pages too:
Statistical Screening (ATA-201: the four adjustment runs from the page's own form), Guided Assistant (ATA-202: the eight
declared answer paths clicked into the question boxes), Visualization Studio raw mode (ATA-203 ggplot2 / base, ATA-207
flexplot, ATA-208 flexplot scatter) and result mode (ATA-204 band, ATA-205 / ATA-209 refusal of a result that fails
verification, ATA-208 flexplot refused per fitted panel) after an lm fitted through the Analysis Builder page. What the
pages drew (the renderer records of the page's own drawings) and displayed is recorded; nothing is computed here.
Automated Model Discovery (ATA-206) has no A3 route (A1 only).

Adapter 0.7.0 (ATA-CONTRACT-1.7.0): ATA-210 (EXT-A6-01 / decision 8) on a real MainWindow: lm fitted through the Analysis
Builder page, a raw scatter and the fitted line drawn in the Studio, the Save button CLICKED (QTest.mouseClick: Qt's
clicked(bool) signal) and Ctrl+Shift+S pressed (through the shortcut map of the active window), Cancel and a blank name,
the Favourite button and Ctrl+D, the plot-metadata-only prompt, project saved, a NEW MainWindow opens it and both saved
plots are reopened with Enter while model fitting is counted. Only the modal dialogs are answered by the seam
(QInputDialog.getText with the declared names, QMessageBox recorded): a modal dialog would block an unattended run.

Adapter 0.8.0 (ATA-CONTRACT-1.8.0): ATA-215 (EXT-A7-03) on a real MainWindow's Teaching Studio: project A (the input,
saved as Synthetic_A.csv) and project B (derived: outcome + 100) opened with the real AppState.set_project; the model sent
by the real show_in_teaching signal; Draw / View Code / Save graph CLICKED; what the page shows and offers is recorded
after the switch, with View Code / Save graph forced enabled; a Draw request of A held by the seam, computed on A's data
and delivered after the switch to B; an explicit Draw in B. Drawings counted at every module binding of teaching.run.
Only QMessageBox, QFileDialog.getSaveFileName (a file of the case folder) and the code window (recorded) are answered.
"""
import argparse, json, os, sys, time, traceback
from pathlib import Path

try:  # frozen QA build / candidate source
    from statexplore.ata_pilot import CASES, DESIGN_CASE, setup, sha, dump
except ImportError:  # source pilot against the accepted alpha.2 source (no seam module): sibling worker file
    from pilot_worker import CASES, DESIGN_CASE, setup, sha, dump
GUI_2XX = ('ATA-201', 'ATA-202', 'ATA-203', 'ATA-204', 'ATA-205', 'ATA-207', 'ATA-208', 'ATA-209')   # adapter 0.6.0 A3 routes
GUI_X17 = ('ATA-210',)   # adapter 0.7.0 A3 route (ATA-CONTRACT-1.7.0)
GUI_X18 = ('ATA-215',)   # adapter 0.8.0 A3 route (ATA-CONTRACT-1.8.0)
X17_NAMES = [('ata raw', True), ('ata second', True), ('ignored', False), ('   ', True), ('ata fit', True)]   # the seam's answers, in order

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
    if case in GUI_2XX:
        return run_2xx(case, path, out, rscript, rlib, offscreen)
    if case in GUI_X17:
        return run_x17(case, path, out, rscript, rlib, offscreen)
    if case in GUI_X18:
        return run_x18(case, path, out, rscript, rlib, offscreen)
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


# ---- adapter 0.6.0: A3 routes of the C + D cases ----------------------------------------------------------------------------
def _pilot():
    try:
        import statexplore.ata_pilot as m
    except ImportError:
        import pilot_worker as m
    return m


def _open(app, w, name):
    from statexplore.gui.main_window import SECTIONS
    w.sidebar.setCurrentRow(SECTIONS.index(name))
    app.processEvents()
    page = w.pages[name]
    if w.stack.currentWidget() is not page:
        raise RuntimeError('sidebar did not open ' + name)
    return page


def _idle(app, w, dialogs, what, timeout=300):
    wait(app, lambda: not w.state._busy, timeout, what + ' (application idle)', dialogs)


def _builder_lm(app, w, dialogs):
    """Fit y ~ x through the Analysis Builder page's own form and Run button (as the A3 pilots of the W0 cases)."""
    from PySide6.QtCore import Qt
    page = _open(app, w, 'Analysis Builder')
    items = [page.tree.topLevelItem(i).child(j) for i in range(page.tree.topLevelItemCount())
             for j in range(page.tree.topLevelItem(i).childCount())
             if page.tree.topLevelItem(i).child(j).data(0, Qt.UserRole) == 'lm']
    if len(items) != 1:
        raise RuntimeError('lm not uniquely offered by the Analysis Builder')
    page.tree.setCurrentItem(items[0]); app.processEvents()
    set_combo(page.slot_widgets['dependent'].combo, 'y', 'dependent')
    page.slot_widgets['predictors'].selector.set_selected(['x'])
    app.processEvents()
    vars_, o = page._values(); vars_ = {k: v for k, v in vars_.items() if v}
    if vars_ != {'dependent': ['y'], 'predictors': ['x']}:   # options: the form's own defaults (recorded with the result)
        raise RuntimeError(f'Analysis Builder form differs from the request: {vars_} {o}')
    click_when_enabled(app, page.run_btn, 'the Run button', dialogs)
    wait(app, lambda: page.current is not None, 300, 'the Analysis Builder result', dialogs, page)
    _idle(app, w, dialogs, 'the lm fit')
    return page.current[0]


def _engine_items(page):
    m = page.engine.model()
    return {page.engine.itemData(i): {'enabled': m.item(i).isEnabled(), 'tooltip': m.item(i).toolTip()} for i in range(page.engine.count())}


def _studio_draw(app, w, page, dialogs, out, name, engine, *, raw=None, result_id=None, panel_type=None):
    """Enter the request into the Studio's own controls, press Generate and record what the page drew / displayed."""
    import shutil as _sh
    if raw is not None:
        set_combo(page.mode, 'raw', 'mode'); app.processEvents()
        set_combo(page.ptype, raw['plot_type'], 'plot type'); app.processEvents()
        for role in ('x', 'y', 'group', 'panel'):
            c = page.role_combo[role]
            if c.isEnabled():
                set_combo(c, raw.get(role), role)
        page.bins.setValue(int(raw.get('bins') or 0))
        page.trend.setChecked(bool(raw.get('trend')))
        app.processEvents()
        got = page.raw_spec()
        if (got.plot_type, got.x, got.y, got.bins, got.trend) != (raw['plot_type'], raw.get('x'), raw.get('y'), raw.get('bins'), bool(raw.get('trend'))):
            raise RuntimeError(f'Studio form differs from the request: {got.to_dict()} vs {raw}')
    else:
        set_combo(page.mode, 'result', 'mode'); app.processEvents()
        page.refresh(); app.processEvents()
        set_combo(page.result_combo, result_id, 'result'); app.processEvents()
        if panel_type is not None:
            pays = page._source_payloads(page._result(result_id))
            idx = [i for i, p in enumerate(pays) if p.plot_type == panel_type]
            if len(idx) != 1:
                raise RuntimeError(f'{len(idx)} {panel_type} panels offered')
            set_combo(page.panel_combo, idx[0], 'panel')
        app.processEvents()
    items = _engine_items(page)
    set_combo(page.engine, engine, 'renderer'); app.processEvents()
    page.status.setText('')
    click_when_enabled(app, page.gen_btn, 'the Generate button', dialogs)
    wait(app, lambda: page.status.text().startswith(('Drawn.', 'Not drawn:')), 300, 'the Studio drawing', dialogs)
    _idle(app, w, dialogs, 'the Studio drawing')
    rec = {'name': name, 'requested': engine, 'status': page.status.text(), 'caption': page.cap_a.text(), 'engine_items': items,
           'res_note': page.res_note.text(), 'drawn': bool(page.last), 'available': page.available}
    if page.last:
        last = page.last; r0 = last['results'][0]; ch = last['choices'][0]
        rec.update(payload_id=last['payload'].payload_id, choice={'engine': ch.engine, 'reason': ch.reason}, problems=last['problems'][0],
                   versions=r0['versions'], audit=page.audit.toPlainText(), style=last['style'])
        dump(out / f'drawn_{ch.engine}_{name}.json', r0['drawn'])
        dump(out / f'payload_{name}.json', {**last['payload'].to_dict(), 'layer_rows': {ly.id: ly.rows for ly in last['payload'].layers}})
        src = Path(r0['file']).parent
        dest = out / f'render_{ch.engine}_{name}'; dest.mkdir()
        for f in src.iterdir():
            if f.is_file():
                _sh.copy2(f, dest / f.name)
        rec['file'] = f'render_{ch.engine}_{name}/' + Path(r0['file']).name
        if ch.engine == 'flexplot':
            (out / f'flex_data_{name}.csv').write_bytes((src / 'flexplot_data.csv').read_bytes())
    return rec


def _screening(app, w, dialogs, P):
    page = _open(app, w, 'Statistical Screening'); runs = {}
    spec_decl = P.X15_SCREEN
    for m in P.X15_ADJUST:
        set_combo(page.outcome, spec_decl['outcome'], 'outcome'); app.processEvents()
        page.pred_sel.set_selected(list(spec_decl['predictors'])); app.processEvents()
        set_combo(page.adjust, m, 'adjustment'); app.processEvents()
        page.preview_btn.click(); app.processEvents()
        for i in range(page.plan_table.rowCount()):   # the reference category of g, chosen in the plan table
            combo = page.plan_table.cellWidget(i, 3)
            if combo is not None and page.tests[i].predictor in spec_decl['references']:
                set_combo(combo, spec_decl['references'][page.tests[i].predictor], 'reference'); app.processEvents()
        page.confirm.setChecked(True); app.processEvents()
        sp = page.spec()
        # the reference category actually planned (the plan table's choice; the page's default when already that level)
        form = {'outcome': sp.outcome, 'predictors': list(sp.predictors),
                'references': {t.predictor: t.reference for t in page.tests if t.predictor in spec_decl['references']}, 'adjust': sp.adjust}
        if form != {**spec_decl, 'adjust': m}:
            raise RuntimeError(f'Screening form differs from the request: {form}')
        prev = page.current
        click_when_enabled(app, page.run_btn, 'the Run screening button', dialogs)
        wait(app, lambda: page.current is not None and page.current is not prev, 300, 'the screening result', dialogs, page)
        _idle(app, w, dialogs, 'the screening run')
        rows = [[page.model.item(i, j).text() for j in range(page.model.columnCount())] for i in range(page.model.rowCount())]
        heads = [page.model.headerData(j, __import__('PySide6.QtCore', fromlist=['Qt']).Qt.Horizontal) for j in range(page.model.columnCount())]
        runs[m] = {'form': form, 'spec': sp.__dict__ if hasattr(sp, '__dict__') else None, 'result': page.current.to_dict(),
                   'table_header': heads, 'table': rows, 'plan': [[page.plan_table.item(i, j).text() if page.plan_table.item(i, j) else
                                                                   (page.plan_table.cellWidget(i, j).currentText() if page.plan_table.cellWidget(i, j) else '')
                                                                   for j in range(page.plan_table.columnCount())] for i in range(page.plan_table.rowCount())],
                   'send_enabled': page.send_btn.isEnabled(), 'output_text': page.output.toPlainText()}
    return {'screening': runs}


def _assistant(app, w, dialogs, P, path):
    import csv as _csv
    page = _open(app, w, 'Guided Assistant'); out = []
    with open(path, newline='', encoding='utf-8') as f:
        paths = [(r['path_id'], json.loads(r['answers_json'])) for r in _csv.DictReader(f)]
    for pid, answers in paths:
        page.reset(); app.processEvents()
        todo = dict(answers)
        while todo:   # click the answer buttons of each question when the page shows it (the path decides the order)
            shown = [k for k in todo if page.boxes[k].isVisible()]
            if not shown:
                break   # the remaining declared answers belong to questions this path never asks (recorded)
            key = shown[0]; value = todo.pop(key)
            for v in (value if isinstance(value, list) else [value]):
                page.boxes[key].buttons[v].setChecked(True); app.processEvents()
        if page.answers() != {k: v for k, v in answers.items() if k not in todo}:
            raise RuntimeError(f'{pid}: the page holds other answers {page.answers()}')
        cards = [b.parentWidget().title() for b, _t in page.open_buttons]   # the recommendation cards shown now
        out.append({'path_id': pid, 'answers': page.answers(), 'not_asked': sorted(todo), 'status_heading': page.status_label.text(), 'cards': cards,
                    'open_buttons': [{'text': b.text(), **t.as_dict()} for b, t in page.open_buttons],
                    'advice': {'status': page.advice.status, 'reason': page.advice.reason},
                    'status_visible': page.status_label.isVisible()})
    return {'assistant': out}


def run_2xx(case, path, out, rscript, rlib, offscreen):
    """A3 route of one ATA-2xx case (adapter 0.6.0)."""
    import copy
    P = _pilot()
    if sha(path) != P.DATASET_HASHES[case]:
        raise ValueError('fixture hash mismatch')
    ds = None if case == 'ATA-202' else P._x15_import(case, path)
    if offscreen:
        os.environ['QT_QPA_PLATFORM'] = 'offscreen'
    os.environ['STATEXPLORE_RSCRIPT'] = str(rscript)
    os.environ['STATEXPLORE_R_LIB'] = str(rlib)
    from PySide6.QtWidgets import QApplication, QMessageBox
    app = QApplication.instance() or QApplication([])
    from statexplore.core.project import Project
    from statexplore.gui.main_window import MainWindow
    from statexplore.gui.state import AppState
    ini = str(out / 'settings.ini')
    isolate_settings(ini)
    dialogs = []

    def record(box_kind):
        def box(parent, title, text, *a, **k):
            dialogs.append({'kind': box_kind, 'title': str(title), 'text': str(text)})
            return QMessageBox.Ok
        return box
    for box_kind in ('information', 'warning', 'critical', 'question'):
        setattr(QMessageBox, box_kind, staticmethod(record(box_kind)))
    w = MainWindow(AppState())
    w.resize(1400, 950)
    w.show()
    if ds is not None:
        w.state.set_project(Project(ds))
    app.processEvents()
    rec = {'case': case}
    if case == 'ATA-201':
        rec.update(_screening(app, w, dialogs, P))
    elif case == 'ATA-202':
        rec.update(_assistant(app, w, dialogs, P, path))
    else:
        studio_needed = True
        lm = None
        if case in ('ATA-204', 'ATA-205', 'ATA-208', 'ATA-209'):
            lm = _builder_lm(app, w, dialogs)
            dump(out / 'gui_result.json', lm.to_dict())
        page = _open(app, w, 'Visualization Studio')
        page.set_style({**page.style_values(), **P.X15_STYLE}); app.processEvents()
        draws = []
        if case == 'ATA-203':
            for eng in ('ggplot2', 'base'):
                for name, spec in (('means', {'plot_type': 'means', 'x': 'code', 'y': 'y'}), ('hist', {'plot_type': 'histogram', 'x': 'v', 'bins': 4})):
                    draws.append(_studio_draw(app, w, page, dialogs, out, name, eng, raw=spec))
        elif case == 'ATA-207':
            draws.append(_studio_draw(app, w, page, dialogs, out, 'control', 'ggplot2', raw=P.X16_FLEX_RAW['ATA-207']['means']))
            for name, spec in P.X16_FLEX_RAW['ATA-207'].items():
                draws.append(_studio_draw(app, w, page, dialogs, out, name, 'flexplot', raw=spec))
        elif case == 'ATA-208':
            draws.append(_studio_draw(app, w, page, dialogs, out, 'control', 'ggplot2', raw=P.X16_FLEX_RAW['ATA-208']['scatter']))
            draws.append(_studio_draw(app, w, page, dialogs, out, 'scatter', 'flexplot', raw=P.X16_FLEX_RAW['ATA-208']['scatter']))
            panels = {}
            set_combo(page.mode, 'result', 'mode'); page.refresh(); app.processEvents()
            set_combo(page.result_combo, lm.id, 'result'); app.processEvents()
            pays = page._source_payloads(page._result(lm.id))
            for i in range(page.panel_combo.count()):
                k = page.panel_combo.itemData(i)
                if not isinstance(k, int):
                    continue
                page.panel_combo.setCurrentIndex(i); app.processEvents()
                page.build_payload(); page._update_engine_state(); app.processEvents()
                panels.setdefault(pays[k].plot_type, []).append(_engine_items(page))
            rec['fitted_panels'] = panels
        elif case == 'ATA-204':
            for eng in ('ggplot2', 'base'):
                draws.append(_studio_draw(app, w, page, dialogs, out, 'band', eng, result_id=lm.id, panel_type='fitted_line_band'))
        elif case in ('ATA-205', 'ATA-209'):
            draws.append(_studio_draw(app, w, page, dialogs, out, 'control', 'ggplot2', result_id=lm.id, panel_type='fitted_line_band'))
            t = copy.deepcopy(lm); t.id = 'atatamper' + lm.id[:3]; t.values['plot_data']['binding']['result_id'] = t.id
            if case == 'ATA-205':
                t.values['plot_data']['binding']['rows'] = '0' * 64
            else:
                t.values['analysis_provenance']['script_sha256'] = None
            w.state.add_result(t, {}); app.processEvents()
            draws.append(_studio_draw(app, w, page, dialogs, out, 'tampered', 'ggplot2', result_id=t.id))
            rec['tampered_id'] = t.id
        rec['draws'] = draws
    dump(out / 'gui_2xx.json', rec)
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


def run_x17(case, path, out, rscript, rlib, offscreen):
    """A3 route of ATA-210 (adapter 0.7.0): saved plots, favourites, the plot-list prompt and reopen in a new window."""
    P = _pilot()
    if sha(path) != P.DATASET_HASHES[case]:
        raise ValueError('fixture hash mismatch')
    ds = P._x15_import(case, path)
    if offscreen:
        os.environ['QT_QPA_PLATFORM'] = 'offscreen'
    os.environ['STATEXPLORE_RSCRIPT'] = str(rscript)
    os.environ['STATEXPLORE_R_LIB'] = str(rlib)
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QInputDialog, QMessageBox
    app = QApplication.instance() or QApplication([])
    import statexplore.analysis.framework as F
    import statexplore.viz.predict as PR
    from statexplore.core.project import Project
    from statexplore.gui.main_window import MainWindow
    from statexplore.gui.state import AppState
    ini = str(out / 'settings.ini')
    isolate_settings(ini)
    dialogs, boxes, asked, names = [], [], [], list(X17_NAMES)

    def record(box_kind):
        def box(parent, title, text, *a, **k):
            boxes.append({'kind': box_kind, 'title': str(title), 'text': str(text)})
            return QMessageBox.Cancel if box_kind == 'question' else QMessageBox.Ok
        return box
    for box_kind in ('information', 'warning', 'critical', 'question'):
        setattr(QMessageBox, box_kind, staticmethod(record(box_kind)))

    def get_text(parent, title, label, *a, **k):
        asked.append(str(title))
        return names.pop(0) if names else ('', False)
    QInputDialog.getText = staticmethod(get_text)
    import statexplore.analysis.mixed as MX
    import statexplore.analysis.survey as SV
    calls = {'fit': 0, 'grid': 0}
    real = {'fit': [F.run_analysis, MX.run, SV.run], 'grid': [PR.build]}

    def counter(kind, f):
        def g(*a, **k):
            calls[kind] += 1
            return f(*a, **k)
        return g
    swaps = {id(f): (f, counter(kind, f)) for kind, fs in real.items() for f in fs}

    def bind(on):
        """Every module binding of the fitting / grid entry points (also `from ... import run_analysis` copies in pages)."""
        for name, mod in list(sys.modules.items()):
            if not name.startswith('statexplore') or mod is None:
                continue
            for attr, v in list(vars(mod).items()):
                for f, g in swaps.values():
                    if (on and v is f) or (not on and v is g):
                        setattr(mod, attr, g if on else f)
    bind(True)
    windows = []

    def window():
        w = MainWindow(AppState())
        w.resize(1400, 950)
        w.show()
        QTest.qWaitForWindowExposed(w, 10000)
        activate(w)
        windows.append(w)
        return w

    def activate(w):
        w.raise_()
        w.activateWindow()
        QTest.qWaitForWindowActive(w, 10000)
        app.processEvents()

    def key(widget, k, mods):
        activate(widget.window())
        widget.setFocus(Qt.OtherFocusReason)
        app.processEvents()
        QTest.keyClick(widget, k, mods)
        app.processEvents()

    def click(button):
        wait(app, button.isEnabled, 60, button.text() + ' to become enabled')
        QTest.mouseClick(button, Qt.LeftButton)
        app.processEvents()

    def saved(w):
        return copy_.deepcopy(w.state.project.settings.get('viz', {}).get('saved', []))

    def shown(page):
        return [page.saved.item(i).text() for i in range(page.saved.count())]

    def select(page, name):
        set_combo(page.saved_filter, 'saved', 'saved filter'); app.processEvents()
        rows = shown(page)
        hit = [i for i, t in enumerate(rows) if name in t]
        if len(hit) != 1:
            raise RuntimeError(f'saved plot {name!r} not listed once: {rows}')
        page.saved.setCurrentRow(hit[0]); app.processEvents()

    import copy as copy_
    w = window()
    w.state.set_project(Project(ds))
    app.processEvents()
    lm = _builder_lm(app, w, dialogs)
    page = _open(app, w, 'Visualization Studio')
    page.set_style({**page.style_values(), **P.X15_STYLE}); app.processEvents()
    rec = {'case': case, 'result_id_a3': lm.id}
    proj = out / 'ata210.sxp'
    if not w._save_to(proj):
        raise RuntimeError('the project could not be saved')
    draws = [_studio_draw(app, w, page, dialogs, out, 'raw', 'ggplot2', raw=P.X17_RAW)]
    rec['after_draw'] = {'dirty': w.state.dirty, 'plot_metadata_only': w.state.plot_metadata_only, 'title_star': w.windowTitle().endswith('*')}
    nb = len(boxes)
    rec['confirm_discard'] = w._confirm_discard()            # the seam answers Cancel
    rec['prompt'] = boxes[nb:]
    steps = {}
    for name, act in (('click', lambda: click(page.save_btn)),
                      ('shortcut', lambda: key(page.gen_btn, Qt.Key_S, Qt.ControlModifier | Qt.ShiftModifier)),
                      ('cancel', lambda: click(page.save_btn)), ('blank', lambda: click(page.save_btn))):
        na, nb = len(asked), len(boxes)
        act()
        steps[name] = {'asked': asked[na:], 'saved': [r['name'] for r in saved(w)], 'status': page.status.text(), 'boxes': boxes[nb:],
                       'filter': page.saved_filter.currentData(), 'shown': shown(page), 'current_row': page.saved.currentRow()}
    draws.append(_studio_draw(app, w, page, dialogs, out, 'fit', 'ggplot2', result_id=lm.id, panel_type='fitted_line_band'))
    na = len(asked)
    click(page.save_btn)
    steps['fit'] = {'asked': asked[na:], 'saved': [r['name'] for r in saved(w)], 'status': page.status.text()}
    select(page, 'ata fit')
    click(page.fav_btn)
    steps['favourite_button'] = {r['name']: bool(r.get('favourite')) for r in saved(w)}
    select(page, 'ata raw')
    key(page.saved, Qt.Key_D, Qt.ControlModifier)
    steps['ctrl_d_on'] = {r['name']: bool(r.get('favourite')) for r in saved(w)}
    select(page, 'ata second')
    key(page.saved, Qt.Key_D, Qt.ControlModifier)
    key(page.saved, Qt.Key_D, Qt.ControlModifier)
    steps['ctrl_d_twice'] = {r['name']: bool(r.get('favourite')) for r in saved(w)}
    set_combo(page.saved_filter, 'favourites', 'saved filter'); app.processEvents()
    steps['favourites_filter'] = shown(page)
    rec['steps'] = steps
    rec['saved_records'] = saved(w)
    rec['saved_before'] = [(r['name'], bool(r.get('favourite')), r.get('payload_id')) for r in saved(w)]
    if not w._save_to(proj):
        raise RuntimeError('the project could not be saved')
    rec['saved_clean'] = not w.state.dirty
    results = [r.id for r in w.state.project.results]
    calls_before = dict(calls)
    nb = len(boxes)
    w2 = window()
    w2.open_project(str(proj))
    app.processEvents()
    rec['reopen_clean'] = not w2.state.dirty
    page2 = _open(app, w2, 'Visualization Studio')
    reopened = {}
    for name in ('ata raw', 'ata fit'):
        pid = next(r['payload_id'] for r in rec['saved_records'] if r['name'] == name)
        select(page2, name)
        key(page2.saved, Qt.Key_Return, Qt.NoModifier)
        wait(app, lambda pid=pid: bool(page2.last) and page2.last['payload'].payload_id == pid, 300, 'the reopened plot ' + name)
        _idle(app, w2, dialogs, 'the reopened plot')
        reopened[name] = {'payload_id': page2.last['payload'].payload_id, 'snapshot_problem': page2.snapshot_problem()}
    rec['reopen'] = {'saved': [(r['name'], bool(r.get('favourite')), r.get('payload_id')) for r in saved(w2)], 'plots': reopened,
                     'results': [r.id for r in w2.state.project.results], 'results_before': results,
                     'calls_before': calls_before, 'calls_after': dict(calls), 'boxes': boxes[nb:],
                     'analytical_dirty': w2.state.dirty and not w2.state.plot_metadata_only}
    rec['draws'] = draws
    bind(False)
    dump(out / 'gui_2xx.json', rec)
    rs = getattr(w.state._worker, 'rscript', None)
    if dialogs:
        raise RuntimeError('unexpected message: ' + json.dumps(dialogs))
    dump(out / 'gui_environment.json', {'platform': app.platformName(), 'frozen': bool(getattr(sys, 'frozen', False)),
                                        'gui_rscript_sha256': sha(rs) if rs else None,
                                        'settings_file': 'settings.ini' if Path(w.state.settings.fileName()).resolve() == Path(ini).resolve() else w.state.settings.fileName(),
                                        'executable_sha256': sha(sys.executable) if getattr(sys, 'frozen', False) else None,
                                        'app_version': __import__('statexplore').__version__,
                                        'source_module': __import__('statexplore').__file__, 'dataset_sha256': sha(path)})
    for x in windows:
        x.state.dirty = False
        x.state.shutdown_r()
        x.close()
    dump(out / 'gui_status.json', {'status': 'COMPLETED'})


def run_x18(case, path, out, rscript, rlib, offscreen):
    """A3 route of ATA-215 (adapter 0.8.0): Teaching Studio project isolation on a real MainWindow."""
    P = _pilot()
    if sha(path) != P.DATASET_HASHES[case]:
        raise ValueError('fixture hash mismatch')
    da, db = P.x18_projects(path, out)
    if offscreen:
        os.environ['QT_QPA_PLATFORM'] = 'offscreen'
    os.environ['STATEXPLORE_RSCRIPT'] = str(rscript)
    os.environ['STATEXPLORE_R_LIB'] = str(rlib)
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox
    app = QApplication.instance() or QApplication([])
    import statexplore.analysis.teaching as T
    from statexplore.analysis.models import ModelSpec
    from statexplore.core.project import Project
    from statexplore.gui.main_window import SECTIONS, MainWindow
    from statexplore.gui.pages import eda as EDA
    from statexplore.gui.state import AppState
    ini = str(out / 'settings.ini')
    isolate_settings(ini)
    boxes, codes, saves = [], [], []

    def record(box_kind):
        def box(parent, title, text, *a, **k):
            boxes.append({'kind': box_kind, 'title': str(title), 'text': str(text)})
            return QMessageBox.Ok
        return box
    for box_kind in ('information', 'warning', 'critical', 'question'):
        setattr(QMessageBox, box_kind, staticmethod(record(box_kind)))
    QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: (str(saves.pop(0)), '*.png') if saves else ('', ''))
    EDA.CodeDialog.exec = lambda dlg: codes.append({'result_id': getattr(dlg.result, 'id', None),
                                                    'names_a': any('"Synthetic_A.csv"' in t for t in dlg.scripts.values()),
                                                    'names_b': any('"Synthetic_B.csv"' in t for t in dlg.scripts.values())}) or 0
    draws = []
    real_run = T.run

    def counted(*a, **k):
        draws.append(1)
        return real_run(*a, **k)
    for name, mod in list(sys.modules.items()):      # every module binding of the drawing entry point
        if name.startswith('statexplore') and mod is not None and getattr(mod, 'run', None) is real_run:
            mod.run = counted
    w = MainWindow(AppState())
    w.resize(1400, 950)
    w.show()
    QTest.qWaitForWindowExposed(w, 10000)
    st = w.state
    w.sidebar.setCurrentRow(SECTIONS.index('Teaching Studio'))
    app.processEvents()
    page = w.pages['Teaching Studio']
    A, B = Project(da), Project(db)

    def shown():
        txt = page.output.toPlainText()
        return {'current': page.current is not None, 'code_enabled': page.code_btn.isEnabled(), 'save_enabled': page.save_btn.isEnabled(),
                'image': '<img' in page.output.toHtml(), 'report': any(x in txt for x in ('Interpretation', 'Interaction test', 'Plotted predictions'))}

    def draw():
        wait(app, page.draw_btn.isEnabled, 300, 'the Draw button')
        QTest.mouseClick(page.draw_btn, Qt.LeftButton)
        wait(app, lambda: page.current is not None or '#c62828' in page.output.toHtml(), 300, 'the drawing')
        wait(app, lambda: st._busy == 0, 300, 'the worker')
        if page.current is None:
            raise RuntimeError('the drawing failed: ' + page.output.toPlainText()[:1000])
        return page.current[0]
    rec = {'case': case}
    st.set_project(A)
    app.processEvents()
    st.show_in_teaching.emit(ModelSpec('y', [('x1', 'x2')], 'gaussian'))
    app.processEvents()
    res_a = draw()
    rec['a'] = {'shown': shown(), 'draws': len(draws), 'result_ids': [r.id for r in A.results], 'result_id': res_a.id}
    QTest.mouseClick(page.code_btn, Qt.LeftButton)
    rec['a']['code'] = codes[-1] if codes else None
    old = (page.current, page._current_ctx)
    n_draws, n_codes = len(draws), len(codes)
    st.set_project(B)
    app.processEvents()
    after = shown()
    note = page.output.toPlainText()
    for b in (page.code_btn, page.save_btn):
        b.setEnabled(True)
    stale = out / 'stale.png'
    saves[:] = [stale, stale]
    QTest.mouseClick(page.code_btn, Qt.LeftButton)
    QTest.mouseClick(page.save_btn, Qt.LeftButton)
    page.current, page._current_ctx = old
    page._view_code()
    saves.clear()
    rec['switch'] = {'shown': after, 'note': note[:400], 'code_windows': len(codes) - n_codes, 'stale_file': stale.exists(),
                     'reinjected_cleared': page.current is None, 'draws': len(draws) - n_draws, 'b_results': [r.id for r in B.results]}
    held = []
    st.run_r = lambda fn, done, err, **_kw: held.append((fn, done, err))     # _kw: run_r's options (cancel, keep_on_cancel)
    st.set_project(A)
    app.processEvents()
    QTest.mouseClick(page.draw_btn, Qt.LeftButton)
    app.processEvents()
    if len(held) != 1:
        raise RuntimeError(f'the Draw click queued {len(held)} requests')
    fn, done, err = held.pop()
    late_out = fn(st.r_session())
    n_a = len(A.results)
    st.set_project(B)
    app.processEvents()
    done(late_out)
    err('ATA-215 late failure of the A request')
    app.processEvents()
    del st.run_r
    rec['delayed'] = {'shown': shown(), 'late_error_shown': 'ATA-215 late failure' in page.output.toPlainText(),
                      'a_results_before': n_a, 'a_results': len(A.results), 'b_results': [r.id for r in B.results],
                      'late_result_id': late_out[0].id}
    n_codes = len(codes)
    res_b = draw()
    QTest.mouseClick(page.code_btn, Qt.LeftButton)
    t = next(t for t in res_b.tables if t.name.startswith('Plotted predictions'))
    rec['b'] = {'shown': shown(), 'result_id': res_b.id, 'b_results': [r.id for r in B.results], 'a_results': len(A.results),
                'code': codes[-1] if len(codes) > n_codes else None,
                'predictions': [{k: r[t.columns.index(k)] for k in ('x1', 'x2', 'predicted')} for r in t.rows]}
    rec['draws'] = len(draws)
    rec['boxes'] = boxes
    for name, mod in list(sys.modules.items()):
        if name.startswith('statexplore') and mod is not None and getattr(mod, 'run', None) is counted:
            mod.run = real_run
    dump(out / 'gui_2xx.json', rec)
    rs = getattr(st._worker, 'rscript', None)
    dump(out / 'gui_environment.json', {'platform': app.platformName(), 'frozen': bool(getattr(sys, 'frozen', False)),
                                        'gui_rscript_sha256': sha(rs) if rs else None,
                                        'settings_file': 'settings.ini' if Path(st.settings.fileName()).resolve() == Path(ini).resolve() else st.settings.fileName(),
                                        'executable_sha256': sha(sys.executable) if getattr(sys, 'frozen', False) else None,
                                        'app_version': __import__('statexplore').__version__,
                                        'source_module': __import__('statexplore').__file__, 'dataset_sha256': sha(path)})
    st.dirty = False
    st.shutdown_r()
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
