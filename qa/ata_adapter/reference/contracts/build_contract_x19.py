"""Write ATA-CONTRACT-1.9.0 (adapter 0.10.0): reference/contracts/ATA_Contract_v1_9_0.csv (A1 checks of the v1.5.0 cases
ATA-216 ... ATA-219), reference/x19/X19_Case_Map.csv (input, SHA-256 and the declared request of each case) and the three
derived worker inputs of reference/x19/fixtures/ (x19_pool_inputs.json, x19_pf07_long.csv, x19_prec_values.csv; declared
derivations in controller/x19.py, re-derived by x19.case_map() at every run). The other inputs / references are byte copies
(pinned in controller/x19.py REFERENCES): V15-PF06 cases.json / expected.csv / pf043_fits.json, V15-PF07 PF07_data.csv /
PF07_completions.csv / expected.csv / adverse.json, V15-PF15 cases.json, x19_edu_basic.csv (the V15-PF15 'basic' data,
tests/v150_rcode_data.py seed 1501, written by DataFrame.to_csv with LF line ends) and the v1.4 display golden
(reference/x19/make_v14_golden.py). Additive: no 1.3 / 1.4.x / 1.5.0 / 1.6.0 / 1.7.0 / 1.8.0 file is touched. A changed CSV
needs a NEW contract identity (tasks/lessons.md).

    python reference/contracts/build_contract_x19.py

Oracle notation as in 1.5.0 - 1.8.0: EXACT:<json> = declared literal; REF:<file> = the pinned archived reference;
SELF:<rule> = recomputed by the controller from the pinned input / the returned evidence.
"""
import csv
import hashlib
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from controller import x19  # noqa: E402

CONTRACT, CASE_MAP = x19.CONTRACT, x19.CASE_MAP
FX = ROOT / 'reference' / x19.FX
A1 = []


def row(case, check, oracle, policy, text):
    A1.append((case, f'{case}.{check}', oracle, policy, text))


RUNTIME = ('EXACT:"run runtime rule: candidate inventory = Accepted_R_Package_Lock.json + '
           'Approved_R_Package_Additions_1.5.0.csv (mice 3.20.0 added)"')
# ---- ATA-216 M08 / M10 Rubin pooling algebra (V15-PF06) -------------------------------------------------------------------
c = 'ATA-216'
row(c, 'version', 'EXACT:"%s"' % x19.POOLING_VERSION, 'exact', 'the pooling module identifies its rules (statexplore.mi.pooling)')
row(c, 'scalar', 'REF:pf06_expected.csv', 'pf06 classes',
    'M08: 14 ok scalar cases (S01-S14): qbar, ubar, b, t, riv, lambda, Barnard-Rubin df (mice 3.20.0 form, no small-lambda '
    'guard), FMI, SE, statistic, CI, p, log p (alg rel 1e-12; cond rel 1e-6; tail rel 1e-10 abs 1e-14; tailp rel 1e-10 abs 1e-300)')
row(c, 'scalar_adverse', 'REF:pf06_cases.json', 'exact',
    'A01-A10 (m = 1, shape, negative variance, NaN / Inf, zero within / total variance, invalid dfcom / null) refused with '
    'the predeclared status / reason, never a finite variance, df, p or CI')
row(c, 'underflow', 'REF:pf06_expected.csv', 'tail', 'S12 / S13: p underflows to 0; log p carries the value (60-digit reference)')
row(c, 'vector', 'REF:pf06_expected.csv', 'pf06 classes', 'M08 vector pooling: every pooled term and the full T of V01-V06 (incl. the PF043 fits)')
row(c, 'contrasts', 'REF:pf06_expected.csv', 'pf06 classes', 'pooled contrasts L\'Q from the same Q_i / U_i')
row(c, 'contrast_identity', "SELF:L'TL of the recorded pooled T (exact rational)", 'rel 1e-12', 'a contrast\'s total variance equals L\'TL')
row(c, 'd1', 'REF:pf06_expected.csv', 'pf06 classes',
    'M10 D1 (Li, Raghunathan & Rubin; Reiter df for finite nu_com, VA6 limit 4); VA7 singular / VA8 Reiter undefined nonestimable')
row(c, 'vector_adverse', 'REF:pf06_cases.json', 'exact', 'VA1-VA5 refused / invalid with the predeclared reason; no T, no pooled term')
row(c, 'd2', 'REF:pf06_expected.csv', 'pf06 classes', 'D2 (mice 3.20.0 D2.chisq), D203 truncated at 0 (untruncated kept), adverse D2 statuses')
# ---- ATA-217 MI-R01 ... MI-R05 on fixed completions (V15-PF07) -------------------------------------------------------------
c = 'ATA-217'
row(c, 'runtime', RUNTIME, 'lock', 'R / packages (mice included) of every pooled route equal the run runtime pins')
row(c, 'routes', 'EXACT:' + json.dumps({cid: {'status': 'ok', 'schema': 'sx-mi-pooled-result/1.0', 'route': x19.MI_ROUTE[cid], 'm': 5}
                                        for cid in x19.MI_CONFIGS}), 'exact',
    'the five pooled routes return the typed record sx-mi-pooled-result/1.0 of their route, m = 5, native cross-check agrees')
row(c, 'per_imputation', 'REF:pf07_expected.csv', 'fit', 'per-imputation estimate (1e-9 SE), SE (rel 1e-9), n and complete-data df of each production fit')
row(c, 'pooled', 'REF:pf07_expected.csv', 'pool', 'pooled qbar / ubar / b / t / df / riv / lambda / FMI / SE / CI / log p of every term')
row(c, 'ratios', 'REF:pf07_expected.csv', 'pool', 'odds ratios (C07) and rate ratios with exposure (C08) and their bounds')
row(c, 'ratio_rule', 'SELF:exp of the pooled estimate and of the pooled bounds', 'rel 1e-15',
    'the ratio scale is the inverse link of the pooled values (never a mean of exponentiated estimates); declared complete-data df')
row(c, 'contrast_d1', 'REF:pf07_expected.csv', 'pool', 'C05 contrast arm3 High - Low; D1 (Reiter df) of C05 arm3 / all slopes and C07 all')
row(c, 'adverse', 'REF:pf07_adverse.json', 'exact',
    'AD1 failed fit (imputation 3) -> withheld fit_failed; AD3 invalid category; AD6 observed value changed; AD8 m = 1: refused')
row(c, 'sample', 'EXACT:{"rows_in_view": 160, "analysed_per_imputation": [160, 160, 160, 160, 160]}', 'exact',
    'every completed dataset analyses all rows of the frozen view; complete cases fewer; five data hashes')
# ---- ATA-218 educational R code in a fresh R (V15-PF15) ----------------------------------------------------------------------
c = 'ATA-218'
row(c, 'runtime', RUNTIME, 'lock', 'R / packages of the six production analyses equal the run runtime pins')
row(c, 'routes', 'EXACT:' + json.dumps({cid: ['ok', x19.EDU_STATUS, x19.EDU_ROUTES[cid]] for cid in x19.EDU_CASES}), 'exact',
    'R01: each result has its analysis-specific route, status EXACT_EQUIVALENT')
row(c, 'exported', 'EXACT:{"exported": "shown code", "data_file": "analysis_data.csv"}', 'exact',
    'R06: the exported analysis.R is byte-identical to the shown code; consented data file; no absolute path in the manifest')
row(c, 'safe_code', 'SELF:no executable unsafe call', 'exact', 'R05: no executable install / system / shell / download / source / setwd / removal line')
row(c, 'fresh_r', 'EXACT:{"returncode": 0}', 'exact', 'R02: every exported script runs in a fresh ordinary Rscript --vanilla; every probe evaluates')
row(c, 'agreement', 'REF:pf15_cases.json', 'case rel',
    'R04: the 20 probed values of the six cases agree with the application\'s typed result (rel 1e-9 / 1e-8 as declared, abs 1e-12)')
# ---- ATA-219 A11 display precision -------------------------------------------------------------------------------------------
c = 'ATA-219'
row(c, 'policy', 'EXACT:' + json.dumps({'policy': x19.PREC_POLICY, 'exact_view_before': False}), 'exact',
    'the default adaptive policy (at least 4 significant digits and 3 decimals, p floor 1e-300) is in force')
row(c, 'cells_half_unit', 'SELF:display.parse half a unit of the last shown digit', 'half unit', 'each result cell is within half a unit of its value')
row(c, 'cells_floor', 'SELF:display.precise_enough', 'exact', 'the accepted display-precision floor (FABLE-W0-05-02) holds for every cell')
row(c, 'p_half_unit', 'SELF:display.parse half a unit; "< 1e-300" only below 1e-300', 'half unit', 'p cells')
row(c, 'p_floor', 'SELF:display.precise_enough (p)', 'exact', 'p cells: 4 decimals or a 2-digit mantissa')
row(c, 'never_zero', 'SELF:shown value', 'exact', 'a nonzero value is never shown as 0; a p / probability below 1 never as 1')
row(c, 'alpha_refs', 'SELF:shown value against 0.1 / 0.05 / 0.01 / 0.001', 'exact', 'a p near an alpha level is never shown at or across it')
row(c, 'bounds', 'SELF:shown value in (0, 1)', 'exact',
    'a probability inside (0, 1) is shown inside (0, 1) within half a unit, or (not representable in 8 significant digits) as "< 1" / "> 0"')
row(c, 'distinct', 'SELF:distinct texts', 'exact', 'distinct values of one column stay distinct (column expansion)')
row(c, 'specials', 'EXACT:' + json.dumps(x19.PREC_SPECIALS, ensure_ascii=False), 'exact', 'missing, not estimable, infinities, booleans')
row(c, 'exact_view', 'SELF:float(text) == value', 'exact', 'the exact-value view round-trips every double; it is switched off again')
row(c, 'v14_profile', 'REF:x19_prec_v14_golden.json', 'exact', 'stored / exported text (numfmt.v14_profile) = the v1.4.0 fmt_cell output')
row(c, 'log_tail', 'EXACT:"< 1e-300 (log10 p = <2 decimals>)"', 'exact', 'a p below the floor with a known log tail shows the log10 magnitude')


def text(rows):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator='\n')
    w.writerow(['case_id', 'check_id', 'oracle', 'policy', 'description'])
    w.writerows(rows)
    return buf.getvalue()


EDU_MEASURES = {'rating': 'ordinal', 'falls': 'continuous', 'nb_count': 'continuous'}


def case_map():
    rows = [('ATA-216', x19.FX + 'x19_pool_inputs.json', {'kind': 'mi_pooling_algebra', 'measures': {}, 'fields': {}}),
            ('ATA-217', x19.FX + 'x19_pf07_long.csv',
             {'kind': 'mi_pooled_routes', 'measures': {},
              'fields': {'labels': x19.MI_LABELS, 'configs': x19.MI_CONFIGS, 'adverse': x19.MI_ADVERSE}}),
            ('ATA-218', x19.FX + 'x19_edu_basic.csv',
             {'kind': 'edu_code_fresh_r', 'measures': EDU_MEASURES, 'fields': {'cases': x19.edu_definitions()}}),
            ('ATA-219', x19.FX + 'x19_prec_values.csv', {'kind': 'display_precision', 'measures': {}, 'fields': {}})]
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator='\n')
    w.writerow(['case_id', 'fixture', 'dataset_sha256', 'configuration_json'])
    for cid, f, cfg in rows:
        w.writerow([cid, f, hashlib.sha256((ROOT / 'reference' / f).read_bytes()).hexdigest(),
                    json.dumps(cfg, sort_keys=True, ensure_ascii=False)])
    return buf.getvalue()


def write_inputs(fx=FX):
    for case, name in (('ATA-216', 'x19_pool_inputs.json'), ('ATA-217', 'x19_pf07_long.csv'), ('ATA-219', 'x19_prec_values.csv')):
        (Path(fx) / name).write_bytes(x19.DERIVED[case]())


def build(contract_path=CONTRACT, map_path=CASE_MAP, fx=FX):
    """Write the derived inputs and the two contract files; returns the number of A1 checks."""
    write_inputs(fx)
    Path(map_path).parent.mkdir(parents=True, exist_ok=True)
    for p, t in ((contract_path, text(A1)), (map_path, case_map())):
        Path(p).write_bytes(t.encode('utf-8'))
        print(Path(p).name, len(t.splitlines()) - 1, hashlib.sha256(t.encode('utf-8')).hexdigest())
    return len(A1)


def main():
    build()


if __name__ == '__main__':
    main()
