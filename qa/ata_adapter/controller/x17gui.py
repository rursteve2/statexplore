"""ATA-CONTRACT-1.7.0 A3: ATA-210 through the real pages (adapter 0.7.0, --ata-gui seam, worker/gui_worker.py run_x17).

  ATA-210  EXT-A6-01 / decision 8 on a real MainWindow: lm fitted through the Analysis Builder page; a raw scatter drawn in
           the Studio; the drawing alone is a plot-metadata-only change with its own prompt (Cancel keeps everything); the
           Save button CLICKED (Qt's clicked(bool) signal) and Ctrl+Shift+S (the shortcut map of the active window) open
           the naming dialog and save, the list switches to Saved plots at once; Cancel and a blank name save nothing,
           visibly; the fitted line saved too; the Favourite button and Ctrl+D (on, and on / off); the Favourites filter;
           project saved; a NEW main window opens it: names, favourites and payload ids restored, both plots reopened
           with Enter from the current data, results unchanged, NO model fit or prediction grid computed after the save
           (counted), no stale-data notice; the raw payload id equals the A1 one (parity); the saved records hold
           settings and identities only (privacy).

The seam answers only the modal dialogs (QInputDialog.getText with its declared names; QMessageBox recorded). Checks are
predeclared in reference/contracts/ATA_Contract_v1_7_0_gui.csv. Verdicts PASS | FAIL | MISSING; status GUI_PASS | FAIL |
INCOMPLETE.
"""
import re
from pathlib import Path

from controller import contract, x15, x17

IDS = ('ATA-210',)
CONTRACT = x17.CONTRACT_GUI
NAMES = ['ata raw', 'ata second', 'ata fit']
ALLOWED_KEYS = {'schema', 'name', 'mode', 'engine', 'engine_b', 'overrides', 'payload_id', 'created', 'raw_spec', 'result_id',
                'panel', 'grid', 'models', 'favourite'}


def load_contract():
    return x17.load_contract(CONTRACT, list(IDS))


class _GuiChecks(x15._Checks):
    def records(self):
        rows = [r for r in load_contract() if r['case_id'] == self.case]
        extra = sorted(set(self.got) - {r['check_id'] for r in rows})
        if extra:
            raise contract.ContractError(f'{self.case}: undeclared GUI checks evaluated: {extra}')
        return [{'case_id': self.case, 'check_id': r['check_id'], 'oracle': r['oracle'], 'policy': r['policy'], 'contract': x17.VERSION,
                 **(self.got.get(r['check_id']) or {'verdict': 'MISSING', 'detail': 'no evidence for this check'})} for r in rows]


def _g210(A, d, g, rec, refs, ck):
    c = 'ATA-210.gui'
    st = rec.get('steps') or {}
    ad = rec.get('after_draw') or {}
    ck.put(f'{c}.after_draw', ad == {'dirty': True, 'plot_metadata_only': True, 'title_star': True}, ad,
           {'dirty': True, 'plot_metadata_only': True, 'title_star': True})
    pr = rec.get('prompt') or []
    ok = len(pr) == 1 and pr[0].get('kind') == 'question' and all(s in str(pr[0].get('text')) for s in x17.D8_SENTENCES)
    ck.put(f'{c}.d8_prompt', ok and rec.get('confirm_discard') is False, {'prompt': pr, 'confirm_discard': rec.get('confirm_discard')},
           {'question containing': list(x17.D8_SENTENCES), 'Cancel': False})
    cl = st.get('click') or {}
    ck.put(f'{c}.click', cl.get('asked') == ['Save plot'] and cl.get('saved') == ['ata raw'] and cl.get('filter') == 'saved'
           and cl.get('current_row') == 0 and 'ata raw' in str(cl.get('status')) and not cl.get('boxes'),
           {k: cl.get(k) for k in ('asked', 'saved', 'filter', 'current_row', 'status', 'boxes')},
           'the click opens the naming dialog once; "ata raw" saved, Saved filter shown, selected; status names it')
    sh = st.get('shortcut') or {}
    ck.put(f'{c}.shortcut', sh.get('asked') == ['Save plot'] and sh.get('saved') == ['ata raw', 'ata second'] and sh.get('current_row') == 1,
           {k: sh.get(k) for k in ('asked', 'saved', 'current_row', 'status')}, 'Ctrl+Shift+S opens the naming dialog; "ata second" saved')
    ca = st.get('cancel') or {}
    ck.put(f'{c}.cancel', ca.get('asked') == ['Save plot'] and ca.get('saved') == ['ata raw', 'ata second'] and 'cancel' in str(ca.get('status')).lower()
           and not ca.get('boxes'), {k: ca.get(k) for k in ('asked', 'saved', 'status', 'boxes')}, 'Cancel: nothing saved; the status says so')
    bl = st.get('blank') or {}
    bx = bl.get('boxes') or []
    ck.put(f'{c}.blank', bl.get('asked') == ['Save plot'] and bl.get('saved') == ['ata raw', 'ata second'] and len(bx) == 1
           and bx[0].get('kind') == 'warning' and 'name' in str(bx[0].get('text')).lower(),
           {k: bl.get(k) for k in ('asked', 'saved', 'status', 'boxes')}, 'a blank name: nothing saved; one warning naming the missing name')
    ft = st.get('fit') or {}
    ck.put(f'{c}.fit_saved', ft.get('asked') == ['Save plot'] and ft.get('saved') == ['ata raw', 'ata second', 'ata fit'],
           ft, 'the fitted line of the stored lm saved by the button')
    ck.put(f'{c}.favourite_button', st.get('favourite_button') == {'ata raw': False, 'ata second': False, 'ata fit': True},
           st.get('favourite_button'), {'ata fit': True})
    ck.put(f'{c}.ctrl_d', st.get('ctrl_d_on') == {'ata raw': True, 'ata second': False, 'ata fit': True}
           and st.get('ctrl_d_twice') == {'ata raw': True, 'ata second': False, 'ata fit': True},
           {'once on ata raw': st.get('ctrl_d_on'), 'twice on ata second': st.get('ctrl_d_twice')}, 'Ctrl+D toggles: on, and on / off')
    ff = st.get('favourites_filter') or []
    ck.put(f'{c}.favourites_filter', len(ff) == 2 and all(t.startswith('★ ') for t in ff) and sorted(t[2:].split('  (')[0] for t in ff) == ['ata fit', 'ata raw'],
           ff, 'exactly the two favourites, starred')
    ck.put(f'{c}.saved_clean', rec.get('saved_clean') is True and rec.get('reopen_clean') is True,
           {'after save': rec.get('saved_clean'), 'after reopen': rec.get('reopen_clean')}, 'no unsaved change after save / after opening')
    ro = rec.get('reopen') or {}
    before = rec.get('saved_before')
    ck.put(f'{c}.reopen_saved', bool(before) and ro.get('saved') == before and [b[0] for b in before] == NAMES,
           {'before': before, 'reopened': ro.get('saved')}, 'names, favourite flags and payload ids identical in the new window')
    pl = ro.get('plots') or {}
    pid = {b[0]: b[2] for b in before or []}
    ck.put(f'{c}.reopen_plots', set(pl) == {'ata raw', 'ata fit'} and all(pl[k].get('payload_id') == pid.get(k) and pl[k].get('snapshot_problem') == '' for k in pl),
           pl, 'both saved plots redraw (Enter) with their saved payload ids from the current data')
    ck.put(f'{c}.no_refit', isinstance(ro.get('calls_before'), dict) and ro.get('calls_after') == ro.get('calls_before') and ro.get('calls_before', {}).get('fit') == 1,
           {'before': ro.get('calls_before'), 'after': ro.get('calls_after')}, 'one fit in the case (the Analysis Builder); none after the save')
    ck.put(f'{c}.results_unchanged', bool(ro.get('results')) and ro.get('results') == ro.get('results_before') == [rec.get('result_id_a3')]
           and ro.get('analytical_dirty') is False, {'results': ro.get('results'), 'analytical_dirty': ro.get('analytical_dirty')},
           'the result list is unchanged and only the plot list may be dirty')
    stale = [b for b in ro.get('boxes') or [] if 'changed since' in str(b.get('text'))]
    ck.put(f'{c}.no_stale_notice', not stale and not ro.get('boxes'), ro.get('boxes'), 'no message while reopening')
    a1 = A.load(d / 'raw/studio_saved.json') if (d / 'raw/studio_saved.json').is_file() else {}
    raw = next((b for b in before or [] if b[0] == 'ata raw'), None)
    ck.put(f'{c}.raw_parity', raw is not None and isinstance(a1.get('raw_payload_id'), str) and raw[2] == a1['raw_payload_id'],
           {'A3': raw and raw[2], 'A1': a1.get('raw_payload_id')}, 'the raw scatter saved through the page = the A1 payload of the same specification')
    recs = rec.get('saved_records') or []
    blob = str(recs)
    leak = [k for r in recs for k in r if k not in ALLOWED_KEYS] + re.findall(r'[A-Za-z]:\\\\|/Users/|\\\\Users\\\\|AppData|\.sxp', blob)
    ck.put(f'{c}.privacy', bool(recs) and not leak, leak or sorted({k for r in recs for k in r}),
           {'keys within': sorted(ALLOWED_KEYS), 'no paths': True})
    dr = rec.get('draws') or []
    ck.put(f'{c}.drawn', len(dr) == 2 and all(x.get('drawn') and x.get('problems') == [] and str(x.get('status')).startswith('Drawn.') for x in dr),
           [{k: x.get(k) for k in ('name', 'status', 'problems')} for x in dr], 'the raw scatter and the fitted line were drawn and verified')


EVALUATORS = {'ATA-210': _g210}


def evaluate_gui(c, d, refs, worker_sha=None, module_root=None, process_required=True):
    """A3 evaluation of ATA-210 from the --ata-gui evidence (gui/)."""
    from controller import adapter as A
    d = Path(d); g = d / 'gui'
    f = A.process_failure(d, 'gui', process_required); A.require(f is None, f)
    A.require(A.load(g / 'gui_status.json')['status'] == 'COMPLETED', 'GUI worker incomplete')
    env = A.load(g / 'gui_environment.json')
    A.require(env['dataset_sha256'] == A.sha(d / 'input.csv'), 'GUI run used another dataset')
    A.require(env['app_version'] == A.expected_app_version(d), 'application version mismatch (GUI)')
    A.require((env['frozen'] is False and worker_sha is None) or (env['frozen'] is True and env['executable_sha256'] == worker_sha), 'GUI worker mode/executable mismatch')
    if module_root is not None:
        A.require(env['source_module'].replace('\\', '/').casefold().startswith(module_root.replace('\\', '/').rstrip('/').casefold() + '/'),
                  'GUI run did not load the verified application module')
    run = A.load(d.parent.parent / 'run_manifest.json')
    A.require(env.get('gui_rscript_sha256') == run['rscript_sha256'], 'GUI session used another Rscript than the controller verified')
    A.require(env.get('settings_file') == 'settings.ini', 'GUI session did not use the isolated settings file')
    rec = A.load(g / 'gui_2xx.json'); A.require(rec.get('case') == c, 'GUI record is for another case')
    ck = _GuiChecks(c)
    EVALUATORS[c](A, d, g, rec, refs, ck)
    recs = ck.records(); A.dump(d / 'gui_checks.json', recs)
    n = {v: sum(r['verdict'] == v for r in recs) for v in ('PASS', 'FAIL', 'MISSING')}
    status = 'FAIL' if n['FAIL'] else 'INCOMPLETE' if n['MISSING'] else 'GUI_PASS'
    return {'status': status, 'platform': env['platform'], 'contract': {'contract': x17.VERSION, 'checks': len(recs), 'pass': n['PASS'],
                                                                         'fail': n['FAIL'], 'missing': n['MISSING']}}
