"""Write ATA-CONTRACT-1.7.0 (adapter 0.7.0): reference/contracts/ATA_Contract_v1_7_0.csv (A1 checks of the Alpha.7 cases
ATA-210 ... ATA-213), reference/contracts/ATA_Contract_v1_7_0_gui.csv (A3 checks of ATA-210) and
reference/x17/X17_Case_Map.csv (input, SHA-256 and the declared request of each case). Inputs: the pinned 1.5.0 lm fixture
reference/x15/fixtures/x15_lm.csv and the genuine archived alpha.3 ATA-108 result reference/x17/fixtures/
ATA-108_alpha3_result.json (cases/ATA-108/raw/result.json of the accepted alpha.3 pilot archive bdf75a9c, byte copy).
Additive: no 1.3 / 1.4.x / 1.5.0 / 1.6.0 file is touched. A changed CSV needs a NEW contract identity (tasks/lessons.md).

    python reference/contracts/build_contract_x17.py

Oracle notation as in 1.5.0 / 1.6.0: X15:<key> = frozen 1.5.0 dual-leg reference; EXACT:<json> = declared literal;
INCLUDES:<json> = at least these (and only the allowed) check ids; SELF:<rule> = recomputed by the controller from the
pinned input / the returned evidence (exact rational arithmetic).
"""
import csv
import hashlib
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from controller import x17  # noqa: E402

CONTRACT, CONTRACT_GUI, CASE_MAP = x17.CONTRACT, x17.CONTRACT_GUI, x17.CASE_MAP
A1, A3 = [], []


def row(case, check, oracle, policy, text, gui=False):
    (A3 if gui else A1).append((case, f'{case}.{"gui." if gui else ""}{check}', oracle, policy, text))


RUNTIME = 'EXACT:"run runtime rule: candidate inventory = Accepted_R_Package_Lock.json + Approved_R_Package_Additions_1.4.0-alpha.6.csv"'
# ---- ATA-210 Studio saved plots (A1: persistence) ----------------------------------------------------------------------
c = 'ATA-210'
row(c, 'runtime', RUNTIME, 'lock', 'R / packages of the stored lm fit equal the run runtime pins')
row(c, 'fits', 'EXACT:1', 'exact', 'one model fit in the whole case: saving and reopening the project and rebuilding payloads never refit')
row(c, 'result_reopened', 'SELF:the saved result', 'exact', 'the lm result reopened from the saved project equals the saved result (40 rows)')
row(c, 'raw_rebuilt', 'SELF:the saved payload id', 'identity', 'the raw scatter payload rebuilt from the reopened raw_spec has the saved payload id')
row(c, 'fitted_rebuilt', 'SELF:the saved payload ids', 'identity', 'the fitted payloads of the reopened result have the saved payload ids (no refit)')
row(c, 'saved_roundtrip', 'EXACT:' + json.dumps(x17.SAVED), 'exact', 'the saved / favourite plot records round-trip unchanged through the project file')
row(c, 'd8_flags', 'EXACT:[[false, false], [true, true], [true, false], [false, false]]', 'exact',
    'decision 8: (dirty, plot_metadata_only) clean; after a plot-list change; after an analytical change; after save / discard')
row(c, 'd8_prompt', 'EXACT:' + json.dumps(list(x17.D8_SENTENCES)), 'exact', 'decision 8: the plot-metadata-only prompt states that only the plot list changed and nothing analytical')
# ---- ATA-210 A3 ------------------------------------------------------------------------------------------------------------
G = [('after_draw', 'EXACT:{"dirty": true, "plot_metadata_only": true, "title_star": true}', 'exact', 'decision 8: a drawing alone is a plot-metadata-only change; the window title shows *'),
     ('d8_prompt', 'EXACT:' + json.dumps(list(x17.D8_SENTENCES)), 'exact', 'decision 8: the close / open prompt is the plot-list question; Cancel keeps everything'),
     ('click', 'EXACT:{"asked": ["Save plot"], "saved": ["ata raw"]}', 'exact', 'EXT-A6-01: the REAL click on Save plot to project (clicked(bool)) opens the naming dialog and saves; Saved list shown, entry selected, status names it'),
     ('shortcut', 'EXACT:{"asked": ["Save plot"], "saved": ["ata raw", "ata second"]}', 'exact', 'EXT-A6-01: Ctrl+Shift+S in the active main window opens the naming dialog and saves'),
     ('cancel', 'EXACT:{"saved": ["ata raw", "ata second"]}', 'refusal', 'EXT-A6-01: Cancel saves nothing; the status says so'),
     ('blank', 'EXACT:{"saved": ["ata raw", "ata second"], "warning": "name"}', 'refusal', 'EXT-A6-01: a blank name saves nothing; one warning'),
     ('fit_saved', 'EXACT:["ata raw", "ata second", "ata fit"]', 'exact', 'the fitted line of the stored lm saved by the button'),
     ('favourite_button', 'EXACT:{"ata fit": true}', 'exact', 'the Favourite button marks the selected saved plot'),
     ('ctrl_d', 'EXACT:{"ata raw": true, "ata second": false}', 'exact', 'Ctrl+D on the list toggles a favourite (once: on; twice: on and off)'),
     ('favourites_filter', 'EXACT:["ata fit", "ata raw"]', 'exact', 'the Favourites filter lists exactly the starred plots'),
     ('saved_clean', 'EXACT:true', 'exact', 'no unsaved change after the project save, nor after opening it in a new window'),
     ('reopen_saved', 'SELF:names, favourites and payload ids before the save', 'identity', 'a NEW main window opens the project: names, favourite flags and payload ids identical'),
     ('reopen_plots', 'SELF:the saved payload ids', 'identity', 'both saved plots reopen (Enter) with their saved payload ids; snapshot current'),
     ('no_refit', 'EXACT:{"fit": 1, "after save": 0}', 'exact', 'one model fit in the case (Analysis Builder); no fit and no prediction grid after the save (counted)'),
     ('results_unchanged', 'SELF:the result list before the save', 'exact', 'the result list is unchanged; only the plot list may be dirty'),
     ('no_stale_notice', 'EXACT:[]', 'exact', 'no "changed since it was saved" notice (or any message) while reopening'),
     ('raw_parity', 'SELF:A1 raw_payload_id', 'identity', 'the raw scatter saved through the page has the payload id of the A1 payload of the same specification'),
     ('privacy', 'EXACT:keys within the saved-plot schema; no paths', 'exact', 'the saved records hold settings and identities only (no file paths, no row values)'),
     ('drawn', 'EXACT:"Drawn."', 'exact', 'the raw scatter and the fitted line were drawn by ggplot2 and verified (no problems)')]
for k, o, p, t in G:
    row(c, k, o, p, t, gui=True)
# ---- ATA-211 historical ATA-108 band -----------------------------------------------------------------------------------------
c = 'ATA-211'
row(c, 'input_genuine', 'EXACT:{"kind": "lm_robust", "vcov": false, "lo0": 46.20064856, "fit0": 48.38621272}', 'exact',
    'the input is the archived alpha.3 ATA-108 result: lm_robust HC3, no stored covariance')
row(c, 'readable', 'EXACT:{"problems": [], "checked": "NOT verified ... WITHHELD"}', 'exact', 'the historical result verifies (no problem) with its band declared NOT verified / WITHHELD')
row(c, 'withheld', 'EXACT:"' + x17.BAND_UNVERIFIED + '"', 'exact', 'the withheld reason carries the stable capability id')
row(c, 'line_only', 'SELF:input grid x, fit', 'exact', 'the line / band payload draws the stored fitted line only (no band layer) with an "Interval band withheld" note')
row(c, 'tables_unchanged', 'EXACT:true', 'exact', 'the result tables of the historical record are unchanged (readable)')
for k in x17.BAND_EDITS:
    row(c, f'edited.{k}', 'EXACT:{"problems": "non-empty", "studio": "PayloadError"}', 'refusal',
        f'edit {k}: refused by verification and by the Studio (nothing drawn)' + (' (the reviewer\'s lower bound 1048.38621272, estimate 48.38621272)' if k == 'reviewer_lo_1048' else ''))
row(c, 'edited_inputs', 'SELF:input grid with exactly the declared edit', 'exact', 'each refused input is the genuine grid with exactly the declared edit')
row(c, 'forged_not_drawn', 'EXACT:{"problems": [], "layers": ["fit"]}', 'exact', 'a fully consistent forgery of bounds and standard error cannot be refused without covariance: it is never drawn')
# ---- ATA-212 partitions ----------------------------------------------------------------------------------------------------
c = 'ATA-212'
row(c, 'manifest_structure', 'SELF:rows 1..40 once per split; holdout {0, 1}; CV 1..4', 'exact', 'the returned valid manifest: complete roster, exact integer identities, legal non-empty folds')
row(c, 'valid.helper', 'EXACT:[]', 'exact', 'the inherited helper (validate.check_split) accepts every valid split')
row(c, 'valid.manifest', 'EXACT:[]', 'exact', 'partition.verify_manifest accepts the valid manifest')
row(c, 'valid.draws', 'EXACT:[]', 'exact', 'partition.verify_draws accepts the bootstrap draws (multiplicities preserved)')
for name, (pol, need, allowed) in x17.ADVERSE.items():
    row(c, f'adverse.{name}', ('EXACT:' if pol == 'exact' else 'INCLUDES:') + json.dumps(need) + (f' within {json.dumps(allowed)}' if allowed else ''),
        'refusal', f'EXT-A4-21 adverse control {name}: refused with its check id(s)')
row(c, 'adverse_inputs', 'SELF:valid plan with exactly the declared edit', 'exact', 'each adverse input is the valid plan with exactly the declared edit (0.9, False, 1.9, absent row id, extra / missing / empty / illegal parts)')
# ---- ATA-213 fresh robust band -----------------------------------------------------------------------------------------------
c = 'ATA-213'
row(c, 'runtime', RUNTIME, 'lock', 'R / packages of the lm_robust fit equal the run runtime pins')
row(c, 'vcov', 'SELF:exact HC3 covariance of the fixture', 'numeric', 'the stored coefficient covariance = the exact HC3 sandwich (rel 1e-9)')
row(c, 'verified', 'EXACT:{"problems": [], "band_withheld": ""}', 'exact', 'the fresh band verifies and is not withheld')
row(c, 'band_drawn', 'EXACT:["band", "fit"]', 'exact', 'the line / band payload holds the band and the line; payload check []')
row(c, 'quantile', 'X15:lm.qt', 'numeric', 'the band quantile = qt(0.975, 38)')
row(c, 'band_hc3', 'SELF:exact OLS + exact HC3 + X15:lm.qt', 'numeric', 'every drawn grid point: line and band = exact OLS and HC3 band of the fixture (rel 1e-9)')
row(c, 'edited_refused', 'EXACT:{"problems": "non-empty", "studio": "PayloadError"}', 'refusal', 'an edited bound of the CURRENT fit is refused')


def text(rows):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator='\n')
    w.writerow(['case_id', 'check_id', 'oracle', 'policy', 'description'])
    w.writerows(rows)
    return buf.getvalue()


def case_map():
    lm = 'x15/fixtures/x15_lm.csv'; hist = 'x17/fixtures/ATA-108_alpha3_result.json'
    meas = {'x': 'continuous', 'y': 'continuous'}
    rows = [('ATA-210', lm, {'kind': 'studio_saved', 'measures': meas, 'fields': {'roles': {'dependent': ['y'], 'predictors': ['x']}, 'options': {},
                                                                                  'raw': x17.RAW, 'saved': [list(t) for t in x17.SAVED]}}),
            ('ATA-211', hist, {'kind': 'historical_band', 'measures': {}, 'fields': {'edits': list(x17.BAND_EDITS)}}),
            ('ATA-212', lm, {'kind': 'partition', 'measures': meas, 'fields': {'split': x17.SPLIT}}),
            ('ATA-213', lm, {'kind': 'lm_robust', 'measures': meas, 'fields': {'roles': {'dependent': ['y'], 'predictors': ['x']}, 'options': {'hc_type': 'HC3'}}})]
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
