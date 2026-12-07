"""Write ATA-CONTRACT-1.6.0 (adapter 0.6.0): reference/contracts/ATA_Contract_v1_6_0.csv (the predeclared checks of the
Alpha.6 cases ATA-207 ... ATA-209) and reference/x16/X16_Case_Map.csv (fixture, SHA-256 and the declared request of each
case; the fixtures are the pinned 1.5.0 synthetic files in reference/x15/fixtures). Additive: no 1.3 / 1.4.x / 1.5.0 file
is touched. A changed CSV needs a NEW contract identity (tasks/lessons.md).

    python reference/contracts/build_contract_x16.py

Oracle notation as in 1.5.0: X15:<key> = frozen 1.5.0 dual-leg reference; EXACT:<json> = declared literal; SELF:<rule> =
recomputed by the controller from the pinned fixture / the returned evidence (exact rational arithmetic, file SHA-256).
"""
import csv
import hashlib
import io
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONTRACT = ROOT / 'reference/contracts/ATA_Contract_v1_6_0.csv'
CASE_MAP = ROOT / 'reference/x16/X16_Case_Map.csv'
FX = ROOT / 'reference/x15/fixtures'
ROWS = []


def row(case, check, oracle, policy, text):
    ROWS.append((case, f'{case}.{check}', oracle, policy, text))


RUNTIME = 'EXACT:"run runtime rule: candidate inventory = Accepted_R_Package_Lock.json + Approved_R_Package_Additions_1.4.0-alpha.6.csv"'
FLEX = 'EXACT:"0.27.0"'
STYLE = {'dpi': 72, 'width': 4.0, 'height': 3.0}
# ---- ATA-207 flexplot raw routes (Studio fixture) ---------------------------------------------------------------------
c = 'ATA-207'
row(c, 'runtime', RUNTIME, 'lock', 'R / packages of the three drawings equal the run runtime pins; drawn with flexplot 0.27.0')
row(c, 'available', FLEX, 'exact', 'the Studio query of the bundled library ("versions" request) reports flexplot 0.27.0 and ggplot2')
for n in ('hist', 'means', 'box'):
    row(c, f'choice.{n}', 'EXACT:"Manual choice: flexplot draws"', 'exact', f'engines.resolve accepts flexplot for the raw {n} payload with its labelled reason')
row(c, 'identity', 'SELF:payload id, SHA-256 of the returned flexplot data file', 'identity', 'each drawing names its payload and read exactly the returned data file')
row(c, 'figure', 'EXACT:[288, 216]', 'exact', 'PNG IHDR of each drawing (4 x 3 in at 72 dpi), read by the controller')
row(c, 'app_verify', 'EXACT:[]', 'exact', 'render.verify_flexplot reports no problem for any drawing')
row(c, 'data.hist', 'SELF:fixture column v', 'exact', 'the file flexplot read holds exactly the 15 fixture values of v (no cap, no recoding)')
row(c, 'hist.bins', 'SELF:right-closed counts on the drawn edges', 'exact', 'flexplot\'s own bins: contiguous, cover every value, counts = right-closed counts of the fixture (first bin closed), exact rational comparison')
for n in ('means', 'box'):
    row(c, f'data.{n}', 'SELF:fixture rows per code', 'exact', f'{n}: three distinct labels, each exactly the y values of one code (codes 1 and 2 share the label "Same": never pooled)')
    row(c, f'{n}.points', 'SELF:fixture rows per code', 'numeric', f'{n}: every drawn raw point lies in its category column and equals a fixture row (rel 1e-12)')
    row(c, f'{n}.summary', 'SELF:exact type-7 median and quartiles per code', 'numeric', f'{n}: flexplot\'s summary (point and error bar) = median, first and third quartile (R type 7) of each code, exact rational arithmetic (rel 1e-9)')
# ---- ATA-208 flexplot scatter + fitted-route refusal (lm fixture) ------------------------------------------------------
c = 'ATA-208'
row(c, 'runtime', RUNTIME, 'lock', 'R / packages of the stored lm fit and of the drawing equal the run runtime pins; flexplot 0.27.0')
row(c, 'available', FLEX, 'exact', 'the Studio query of the bundled library reports flexplot 0.27.0 and ggplot2')
row(c, 'choice.scatter', 'EXACT:"Manual choice: flexplot draws"', 'exact', 'engines.resolve accepts flexplot for the raw scatter payload with its labelled reason')
row(c, 'identity', 'SELF:payload id, SHA-256 of the returned flexplot data file', 'identity', 'the drawing names its payload and read exactly the returned data file')
row(c, 'figure', 'EXACT:[288, 216]', 'exact', 'PNG IHDR of the drawing')
row(c, 'app_verify', 'EXACT:[]', 'exact', 'render.verify_flexplot reports no problem')
row(c, 'data.scatter', 'SELF:fixture rows (x, y)', 'exact', 'the file flexplot read holds exactly the 40 fixture rows')
row(c, 'scatter.points', 'SELF:fixture rows (x, y)', 'numeric', 'the 40 drawn points equal the fixture rows (rel 1e-12)')
row(c, 'scatter.line', 'SELF:exact OLS + X15:lm.qt', 'numeric', 'flexplot\'s lm line and 95% band at every drawn x = exact OLS of the fixture with qt(0.975, 38) (rel 1e-9); spans the observed x range')
row(c, 'fitted.line_band', 'EXACT:"flexplot cannot draw this plot: flexplot is not offered for fitted results (fitted_line_band): flexplot would refit the model"', 'refusal',
    'the stored lm line / band payload: flexplot refused by the Studio gate (engines.resolve) with its class reason (no refit, no claim of fitted equivalence)')
row(c, 'fitted.every_class', 'EXACT:controller/x16.py FITTED_REFUSAL', 'refusal', 'every fitted payload of the stored lm: flexplot refused with the declared reason of its class')
row(c, 'fitted.ggplot2_control', 'EXACT:"ggplot2"', 'exact', 'control: ggplot2 is accepted for the same fitted payloads (the refusal is specific to flexplot)')
row(c, 'other_version', 'EXACT:"flexplot cannot draw this plot: flexplot 0.26.0 is installed, but only the bundled, verified flexplot 0.27.0"', 'refusal',
    'a flexplot version other than the pinned 0.27.0 is refused (pinned API)')
# ---- ATA-209 strict binding (lm fixture) -----------------------------------------------------------------------------
c = 'ATA-209'
row(c, 'runtime', RUNTIME, 'lock', 'R / packages of the fit equal the run runtime pins')
row(c, 'verified', 'EXACT:"verified"', 'exact', 'unchanged result + its complete binding + the same data: verified, five checks performed, no problem')
for k, st, why in (('missing_script_hash', 'unverifiable', 'script fingerprint None'), ('missing_script_hash_with_binding', 'unverifiable', 'script fingerprint None, with the binding derived from that result'),
                   ('absent_script_hash', 'unverifiable', 'script fingerprint field absent'), ('empty_script_hash', 'unverifiable', 'empty script fingerprint'),
                   ('changed_script', 'mismatch', 'script edited after the fit'), ('changed_script_hash', 'mismatch', 'another script fingerprint'),
                   ('incomplete_binding', 'unverifiable', 'stored binding without its script_sha256 field')):
    row(c, k, f'EXACT:"{st}"', 'exact', f'{why}: {st} (EXT-A4-07 reopened: absence is never agreement)')
row(c, 'studio_refuses', 'EXACT:"PayloadError"', 'refusal', 'the Studio refuses to draw the result without a script fingerprint')
row(c, 'result_still_loads', 'EXACT:{"loaded": true, "status": "unverifiable"}', 'exact', 'that result still loads (AnalysisResult round trip unchanged) and stays unverifiable')
row(c, 'binding_record', 'SELF:result id, script SHA-256, provenance', 'identity', 'result_binding fields equal the result\'s own id, rows, data identity and the SHA-256 of its script')


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


LABELS = {'code': {'1': 'Same', '2': 'Same', '3': 'Other'}}
MEAS_S = {'code': 'nominal', 'v': 'continuous', 'y': 'continuous'}
MEAS_L = {'x': 'continuous', 'y': 'continuous'}
ROLES = {'dependent': ['y'], 'predictors': ['x']}
CASES = [
    ('ATA-207', 'x15_studio.csv', {'kind': 'studio_flexplot', 'measures': MEAS_S, 'fields': {
        'labels': LABELS, 'style': STYLE, 'payloads': {'hist': {'plot_type': 'histogram', 'x': 'v', 'bins': 4},
                                                       'means': {'plot_type': 'means', 'x': 'code', 'y': 'y'},
                                                       'box': {'plot_type': 'box', 'x': 'code', 'y': 'y'}}}}),
    ('ATA-208', 'x15_lm.csv', {'kind': 'studio_flexplot', 'measures': MEAS_L, 'fields': {
        'style': STYLE, 'roles': ROLES, 'options': {}, 'other_flexplot': '0.26.0',
        'payloads': {'scatter': {'plot_type': 'scatter', 'x': 'x', 'y': 'y', 'trend': True}}}}),
    ('ATA-209', 'x15_lm.csv', {'kind': 'lm', 'measures': MEAS_L, 'fields': {'roles': ROLES, 'options': {}}}),
]


def write(path, header, rows):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator='\n'); w.writerow(header); w.writerows(rows)
    path.write_bytes(buf.getvalue().encode('utf-8'))


def build(contract=CONTRACT, case_map=CASE_MAP):
    write(Path(contract), ('case_id', 'check_id', 'oracle', 'policy', 'description'), ROWS)
    write(Path(case_map), ('case_id', 'fixture', 'dataset_sha256', 'configuration_json'),
          [(c, f, sha(FX / f), json.dumps(cfg, sort_keys=True)) for c, f, cfg in CASES])
    return len(ROWS)


def main():
    n = build()
    print(n, 'checks;', CONTRACT.name, sha(CONTRACT)); print(CASE_MAP.name, sha(CASE_MAP))


if __name__ == '__main__':
    main()
