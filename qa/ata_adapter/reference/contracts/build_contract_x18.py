"""Write ATA-CONTRACT-1.8.0 (adapter 0.8.0): reference/contracts/ATA_Contract_v1_8_0.csv (A1 checks of the pre-beta cases
ATA-214, ATA-215), reference/contracts/ATA_Contract_v1_8_0_gui.csv (A3 checks of ATA-215) and
reference/x18/X18_Case_Map.csv (input, SHA-256 and the declared request of each case). Inputs: reference/x18/fixtures/
x18_clm.csv and x18_teach_a.csv (byte copies of the acceptance kit's generated fixtures b1_d10.csv / b1_teach_a.csv,
SX-ACC-1.4.0b1-1). Additive: no 1.3 / 1.4.x / 1.5.0 / 1.6.0 / 1.7.0 file is touched. A changed CSV needs a NEW contract
identity (tasks/lessons.md).

    python reference/contracts/build_contract_x18.py

Oracle notation as in 1.5.0 - 1.7.0: EXACT:<json> = declared literal; SELF:<rule> = recomputed by the controller from the
pinned input / the returned evidence.
"""
import csv
import hashlib
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from controller import x18  # noqa: E402

CONTRACT, CONTRACT_GUI, CASE_MAP = x18.CONTRACT, x18.CONTRACT_GUI, x18.CASE_MAP
A1, A3 = [], []


def row(case, check, oracle, policy, text, gui=False):
    (A3 if gui else A1).append((case, f'{case}.{"gui." if gui else ""}{check}', oracle, policy, text))


RUNTIME = 'EXACT:"run runtime rule: candidate inventory = Accepted_R_Package_Lock.json + Approved_R_Package_Additions_1.4.0-alpha.6.csv"'
# ---- ATA-214 42A-03 (D-10): clm standardized class probabilities / contrast / slopes on the stored-basis route ------------
c = 'ATA-214'
row(c, 'runtime', RUNTIME, 'lock', 'R / packages of the clm fit equal the run runtime pins')
row(c, 'basis', 'EXACT:{"status": "ok", "class": "clm", "classes": ["1", "2", "3"]}', 'exact',
    'the fit stores its prediction basis (clm, classes in the declared order 1 < 2 < 3)')
row(c, 'mle', 'SELF:score of the clm log-likelihood of the input at the stored coefficients', 'abs 1e-4',
    'the stored thresholds / slopes are the maximum-likelihood fit of THIS input (every score component <= 1e-4)')
row(c, 'standardized', 'SELF:mean over the 240 input rows of P(o = k | x = v, g_i) from the stored coefficients', 'rel 1e-9',
    '42A-03: standardized (row-averaged) class probabilities at x = -1 and 0.5 (formerly refused PRED-BASIS-AVERAGE)')
row(c, 'sum_one', 'EXACT:1', 'abs 1e-12', 'the standardized class probabilities of each x sum to one')
row(c, 'contrast', 'SELF:difference of the standardized class probabilities x -1 -> 0.5', 'rel 1e-9',
    '42A-03: class contrast per class in the stored class order, summing to zero (formerly refused)')
row(c, 'contrast_se', 'SELF:delta method with the observed information of the input (numerical Hessian of the analytic score)',
    'rel 2e-3', 'the class contrasts\' standard errors')
row(c, 'slopes', 'SELF:mean over the input rows of the analytic d P(o = k) / d x at x = -1 and 0.5', 'rel 1e-5',
    '42A-03: standardized class slopes (central difference, stated) (formerly the note PRED-SLOPE-BASIS)')
row(c, 'checks', 'EXACT:{"payload_check": [], "effect_problems": []}', 'exact',
    'the payload and effect checks of the application are empty; the payload is labelled standardized')
row(c, 'pi_refused', 'EXACT:"PRED-PI-UNSUPPORTED"', 'includes', 'a prediction interval of a class-probability target stays refused')
# ---- ATA-215 Teaching Studio (A1) ----------------------------------------------------------------------------------------
c = 'ATA-215'
row(c, 'runtime', RUNTIME, 'lock', 'R / packages of the teaching fit equal the run runtime pins')
row(c, 'b_derived', 'SELF:the input with every outcome + 100 (exact decimals)', 'exact', 'project B written by the worker')
row(c, 'predictions_a', 'SELF:exact OLS of y ~ x1 * x2 of the input (rational arithmetic)', 'rel 1e-9',
    'the production drawing of A: plotted predictions')
row(c, 'predictions_b', 'SELF:exact OLS of y ~ x1 * x2 of the derived B file (rational arithmetic)', 'rel 1e-9',
    'EXT-A7-03: the production drawing of B: plotted predictions of B\'s data')
row(c, 'shift', 'EXACT:100', 'abs 1e-8', 'B - A = 100 at every plotted point (and in the exact OLS intercepts)')
row(c, 'interaction', 'SELF:exact OLS interaction coefficient', 'rel 1e-9', 'the interaction estimate of A and B (equal)')
row(c, 'script_identity', 'EXACT:{"a names A": true, "b names A": false, "b names B": true}', 'exact',
    'EXT-A7-03: B\'s generated code names B\'s file only')
row(c, 'input_refused', 'EXACT:' + json.dumps({k: 'TeachingInputError' for k in x18.ADVERSE}), 'exact',
    'EXT-A7-01: NaN / +-Inf / Boolean / None / text held numbers, an unknown category, invalid confidence levels, an '
    'unknown mode / backend / format / axis and duplicate axes refused with TeachingInputError (validate)')
row(c, 'input_valid', 'EXACT:' + json.dumps({k: 'accepted' for k in x18.VALID}), 'exact', 'EXT-A7-01: valid settings accepted')
row(c, 'finder_classify', 'EXACT:' + json.dumps({m: v for m, _, v in x18.MESSAGES}), 'exact',
    'EXT-A7-02: neutral / negated / missing / unknown messages are never positive; real positives are')
# ---- ATA-215 (A3) --------------------------------------------------------------------------------------------------------
G = dict(gui=True)
row(c, 'same_project', 'EXACT:{"shown": "all", "draws": 1, "code names": "Synthetic_A.csv"}', 'exact',
    'positive control in A: drawing, report, View Code / Save graph offered; the code window names A\'s file', **G)
row(c, 'switch_clears', 'EXACT:{"shown": "nothing", "note": "a different project is open"}', 'exact',
    'EXT-A7-03: after the real set_project A -> B nothing of A is shown or offered', **G)
row(c, 'actions_guarded', 'EXACT:{"code_windows": 0, "stale_file": false, "reinjected_cleared": true}', 'exact',
    'View Code / Save graph forced enabled, or A\'s output put back, do nothing', **G)
row(c, 'no_hidden_fit', 'EXACT:{"draws": 0, "b_results": []}', 'exact', 'nothing drawn or recorded by the switch', **G)
row(c, 'delayed_dropped', 'EXACT:{"shown": "nothing", "late_error_shown": false, "a_results": 1, "b_results": []}', 'exact',
    'a Draw of A computed on A\'s data and delivered after the switch is dropped; its late error is not shown', **G)
row(c, 'b_recorded', 'EXACT:{"b_results": 1, "a_results": 1, "code names": "Synthetic_B.csv"}', 'exact',
    'an explicit Draw in B is recorded in B only; its code names B\'s file only', **G)
row(c, 'b_numbers', 'SELF:exact OLS of y ~ x1 * x2 of the derived B file (rational arithmetic)', 'rel 1e-9',
    'the page\'s B drawing has B\'s exact numbers', **G)
row(c, 'parity', 'SELF:the A1 drawing of B (raw/teaching.json)', 'rel 1e-12', 'page drawing of B = production drawing of B', **G)
row(c, 'draws', 'EXACT:{"draws": 3, "boxes": []}', 'exact', 'three drawings in the case (A, the held A request, B); no message', **G)


def text(rows):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator='\n')
    w.writerow(['case_id', 'check_id', 'oracle', 'policy', 'description'])
    w.writerows(rows)
    return buf.getvalue()


def case_map():
    teach_meas = {'x1': 'continuous', 'x2': 'continuous', 'c': 'continuous', 'h': 'nominal', 'y': 'continuous'}
    rows = [('ATA-214', 'x18/fixtures/x18_clm.csv',
             {'kind': 'clm_standardized', 'measures': {'x': 'continuous', 'g': 'nominal', 'y': 'continuous', 'o': 'ordinal'},
              'fields': {'roles': {'dependent': ['o'], 'predictors': ['x', 'g']}, 'grid': x18.CLM_GRID}}),
            ('ATA-215', 'x18/fixtures/x18_teach_a.csv',
             {'kind': 'teaching_projects', 'measures': teach_meas,
              'fields': {'model': x18.TEACH_MODEL, 'adverse': x18.ADVERSE, 'valid': x18.VALID,
                         'messages': [[m, t] for m, t, _ in x18.MESSAGES]}})]
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator='\n')
    w.writerow(['case_id', 'fixture', 'dataset_sha256', 'configuration_json'])
    for cid, f, cfg in rows:
        w.writerow([cid, f, hashlib.sha256((ROOT / 'reference' / f).read_bytes()).hexdigest(), json.dumps(cfg, sort_keys=True)])
    return buf.getvalue()


def build(contract_path=CONTRACT, gui_path=CONTRACT_GUI, map_path=CASE_MAP):
    """Write the three files; returns (A1 checks, A3 checks)."""
    Path(map_path).parent.mkdir(parents=True, exist_ok=True)
    for p, t in ((contract_path, text(A1)), (gui_path, text(A3)), (map_path, case_map())):
        Path(p).write_bytes(t.encode('utf-8'))
        print(Path(p).name, len(t.splitlines()) - 1, hashlib.sha256(t.encode('utf-8')).hexdigest())
    return len(A1), len(A3)


def main():
    build()


if __name__ == '__main__':
    main()
