"""ATA-CONTRACT-1.8.0 A3: ATA-215 through the real pages (adapter 0.8.0, --ata-gui seam, worker/gui_worker.py run_x18).

  ATA-215  EXT-A7-03 on a real MainWindow's Teaching Studio: project A (the pinned input) and project B (derived: the
           outcome + 100 exactly) opened with the real AppState.set_project; the model sent by the real show_in_teaching
           signal; Draw clicked in A (drawing, report, View Code naming A's file); after the switch to B nothing of A is
           shown or offered, and View Code / Save graph forced enabled (or A's output put back) do nothing, nothing is
           drawn; a Draw request of A held by the seam, computed on A's data and delivered after the switch is dropped
           (not shown, recorded nowhere, its late error not shown); an explicit Draw in B is recorded in B only, its code
           names B's file only and its plotted predictions = exact OLS of B (rational arithmetic) = the A1 drawing of B.

The seam answers only QMessageBox (recorded), QFileDialog.getSaveFileName (a file of the case folder) and the code window
(recorded). Checks are predeclared in reference/contracts/ATA_Contract_v1_8_0_gui.csv. Verdicts PASS | FAIL | MISSING;
status GUI_PASS | FAIL | INCOMPLETE.
"""
from pathlib import Path

from controller import contract, x15, x18

IDS = ('ATA-215',)
CONTRACT = x18.CONTRACT_GUI
ALL = {'current': True, 'code_enabled': True, 'save_enabled': True, 'image': True, 'report': True}
NONE = {k: False for k in ALL}


def load_contract():
    return x18.load_contract(CONTRACT, list(IDS))


class _GuiChecks(x15._Checks):
    def records(self):
        rows = [r for r in load_contract() if r['case_id'] == self.case]
        extra = sorted(set(self.got) - {r['check_id'] for r in rows})
        if extra:
            raise contract.ContractError(f'{self.case}: undeclared GUI checks evaluated: {extra}')
        return [{'case_id': self.case, 'check_id': r['check_id'], 'oracle': r['oracle'], 'policy': r['policy'], 'contract': x18.VERSION,
                 **(self.got.get(r['check_id']) or {'verdict': 'MISSING', 'detail': 'no evidence for this check'})} for r in rows]


def _g215(A, d, g, rec, refs, ck):
    c = 'ATA-215.gui'
    a = rec.get('a') or {}
    code = a.get('code') or {}
    ck.put(f'{c}.same_project', a.get('shown') == ALL and a.get('draws') == 1 and a.get('result_ids') == [a.get('result_id')]
           and code.get('result_id') == a.get('result_id') and code.get('names_a') is True and code.get('names_b') is False,
           {'shown': a.get('shown'), 'draws': a.get('draws'), 'code': code}, {'shown': ALL, 'draws': 1, 'code names': 'Synthetic_A.csv only'})
    sw = rec.get('switch') or {}
    ck.put(f'{c}.switch_clears', sw.get('shown') == NONE and 'different project' in str(sw.get('note')),
           {'shown': sw.get('shown'), 'note': sw.get('note')}, {'shown': NONE, 'note': 'a different project is open'})
    ck.put(f'{c}.actions_guarded', sw.get('code_windows') == 0 and sw.get('stale_file') is False and sw.get('reinjected_cleared') is True,
           {k: sw.get(k) for k in ('code_windows', 'stale_file', 'reinjected_cleared')},
           {'code_windows': 0, 'stale_file': False, 'reinjected_cleared': True})
    ck.put(f'{c}.no_hidden_fit', sw.get('draws') == 0 and sw.get('b_results') == [], {'draws': sw.get('draws'), 'b_results': sw.get('b_results')},
           {'draws': 0, 'b_results': []})
    dl = rec.get('delayed') or {}
    ck.put(f'{c}.delayed_dropped', dl.get('shown') == NONE and dl.get('late_error_shown') is False and dl.get('b_results') == []
           and dl.get('a_results') == dl.get('a_results_before') == 1,
           {k: dl.get(k) for k in ('shown', 'late_error_shown', 'a_results_before', 'a_results', 'b_results')},
           {'shown': NONE, 'late_error_shown': False, 'a_results': 1, 'b_results': []})
    b = rec.get('b') or {}
    bc = b.get('code') or {}
    ck.put(f'{c}.b_recorded', b.get('shown') == ALL and b.get('b_results') == [b.get('result_id')] and b.get('a_results') == 1
           and bc.get('result_id') == b.get('result_id') and bc.get('names_b') is True and bc.get('names_a') is False,
           {k: b.get(k) for k in ('shown', 'b_results', 'a_results', 'code')}, 'B only: one result, its code names Synthetic_B.csv only')
    beta = x18.ols_inter(x18.derive_b((d / 'input.csv').read_bytes()))
    pr = b.get('predictions') or []
    ck.put(f'{c}.b_numbers', len(pr) >= 9 and all(x18._close(r.get('predicted'), x18.predict_inter(beta, r.get('x1'), r.get('x2')), 1e-9, 1e-9) for r in pr),
           pr[:3], 'SELF: exact OLS of y ~ x1 * x2 of the derived B file (rel 1e-9)')
    a1 = A.load(d / 'raw/teaching.json') if (d / 'raw/teaching.json').is_file() else {}
    pb = [(r.get('x1'), r.get('x2'), r.get('predicted')) for r in (a1.get('b') or {}).get('predictions') or []]
    ck.put(f'{c}.parity', bool(pb) and len(pb) == len(pr) and all(p[:2] == (r.get('x1'), r.get('x2')) and x18._close(r.get('predicted'), p[2], 1e-12, 1e-12)
                                                                   for p, r in zip(pb, pr)),
           {'A3': pr[:2], 'A1': pb[:2]}, 'the page drawing of B = the A1 drawing of B')
    ck.put(f'{c}.draws', rec.get('draws') == 3 and not rec.get('boxes'), {'draws': rec.get('draws'), 'boxes': rec.get('boxes')},
           {'draws': 3, 'boxes': []})


EVALUATORS = {'ATA-215': _g215}


def evaluate_gui(c, d, refs, worker_sha=None, module_root=None, process_required=True):
    """A3 evaluation of ATA-215 from the --ata-gui evidence (gui/)."""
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
    return {'status': status, 'platform': env['platform'], 'contract': {'contract': x18.VERSION, 'checks': len(recs), 'pass': n['PASS'],
                                                                         'fail': n['FAIL'], 'missing': n['MISSING']}}
