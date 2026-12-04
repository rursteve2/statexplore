"""Write ATA-CONTRACT-1.5.0 (adapter 0.5.0): reference/contracts/ATA_Contract_v1_5_0.csv (the predeclared checks of the
C + D cases ATA-201 ... ATA-206) and reference/x15/X15_Case_Map.csv (fixture, SHA-256 and the declared request of each
case). Additive: no 1.3 / 1.4.x file is touched. A changed CSV needs a NEW contract identity (tasks/lessons.md).

    python reference/contracts/build_contract_x15.py

Oracle notation: X15:<key> = frozen dual-leg reference (reference/x15/ATA_X15_expected.csv; '*' = every key with that
prefix); EXACT:<json> = declared literal; SELF:<rule> = recomputed by the controller from the fixture or the returned
evidence (exact rational arithmetic, file SHA-256, a documented identity rule); several oracles are joined by ' + '.
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONTRACT = ROOT / 'reference/contracts/ATA_Contract_v1_5_0.csv'
CASE_MAP = ROOT / 'reference/x15/X15_Case_Map.csv'
FX = ROOT / 'reference/x15/fixtures'
M = ('BH', 'BY', 'holm', 'bonferroni')
P = ('x1', 'x2', 'x3', 'g')

ROWS = []


def row(case, check, oracle, policy, text):
    ROWS.append((case, f'{case}.{check}', oracle, policy, text))


LOCK = 'EXACT:"Accepted_R_Package_Lock.json"'
# ---- ATA-201 screening -----------------------------------------------------------------------------------------------
c = 'ATA-201'
row(c, 'runtime', LOCK, 'lock', 'R version and every R package the four screening runs report equal the accepted lock')
row(c, 'schema', 'EXACT:["sx-screening/2", true]', 'exact', 'every record is sx-screening/2 with a bound run identity (view + script)')
for m in M:
    row(c, f'family_id.{m}', f'X15:scr.fid.{m}', 'exact', f'family id of the {m} run = documented rule over the declared hypotheses')
for p in P + ('const',):
    row(c, f'hypothesis_id.{p}', f'X15:scr.hid.{p}', 'exact', f'hypothesis id of {p} (identical in the four runs) = documented rule over its declared identity')
row(c, 'members', 'X15:scr.hid.*', 'exact', 'family member ids in the declared order x1, x2, x3, g, const (every run)')
row(c, 'family_size', 'EXACT:{"m": 4, "m_planned": 5, "m_valid": 4, "complete": false, "denominator_policy": "valid"}', 'exact',
    'm = 4 valid tests (const refused, disclosed), 5 planned, family incomplete, adjustment = the run\'s method')
for p in P:
    row(c, f'n.{p}', f'X15:scr.n.{p}', 'exact', f'per-test complete-case n of {p} (x2 / x3 have missing values; identical in every run)')
for p in P:
    row(c, f'p.{p}', f'X15:scr.p.{p}', 'numeric', f'raw p of {p}: R cor.test / Welch t.test and SciPy (P_TAIL)')
for m in M:
    row(c, f'p_adj.{m}', f'X15:scr.padj.{m}.*', 'numeric', f'{m}-adjusted p of x1, x2, x3, g: R p.adjust(n = 4) of the reference p and exact rational p.adjust (PADJ)')
for m in M:
    row(c, f'arith.{m}', 'SELF:exact p.adjust of the returned raw p', 'numeric', f'{m}: adjusted p = exact rational p.adjust of the application\'s OWN raw p (rel 1e-12)')
row(c, 'refused.const', 'EXACT:"refused: constant"', 'exact', 'the constant predictor is refused, carries no p and no adjusted p')
row(c, 'duplicate_row', 'EXACT:"ScreeningError: duplicate result rows for hypothesis"', 'refusal', 'a duplicated R result row rejects the run (finalize): nothing adjusted')
row(c, 'duplicate_record', 'EXACT:"duplicate or missing hypothesis keys"', 'refusal', 'validate_record: the stored record is consistent; a record with a duplicated hypothesis is not')
row(c, 'duplicate_transfer', 'EXACT:"This screening record is not consistent and cannot be transferred"', 'refusal', 'transfer of the duplicated record to Discovery is refused')
# ---- ATA-202 assistant -------------------------------------------------------------------------------------------------
c = 'ATA-202'
row(c, 'ruleset', 'EXACT:"c07-2"', 'exact', 'RULESET_VERSION and the logged ruleset of every path')
for pid in ('P01_survey_paired', 'P02_survey_one_sample', 'P03_ordinal_paired_two', 'P04_skewed_paired_two',
            'P05_contradictory_dependence', 'P06_unknown_outcome', 'P07_survey_unsure', 'P08_ordinal_paired_three'):
    row(c, f'path.{pid}', 'EXACT:controller/x15.py ASSISTANT_PATHS', 'exact', f'{pid}: status, recommended targets and reason as declared for ruleset c07-2')
row(c, 'ordinal_no_signed_rank', 'EXACT:"wilcoxon_paired" not offered', 'exact', 'ordinal paired outcome: no Wilcoxon signed-rank test as recommendation or alternative (EXT-A4-10)')
row(c, 'paths_eligible', 'EXACT:[]', 'exact', 'eligibility_problems is empty for every declared path')
row(c, 'tree', 'EXACT:{"leaves": 614, "with_problems": 0}', 'exact', 'iter_leaves: 614 complete answer paths of ruleset c07-2, none with an eligibility problem')
# ---- ATA-203 studio raw ------------------------------------------------------------------------------------------------
c = 'ATA-203'
row(c, 'runtime', LOCK, 'lock', 'R / ggplot2 versions of the four drawings equal the accepted lock')
row(c, 'categories', 'EXACT:["Same", "Same <distinct>", "Other"]', 'exact', 'codes 1 and 2 share the value label Same: three distinct category labels, never pooled (EXT-A4-03)')
for k in (1, 2, 3):
    row(c, f'mean.{k}', f'X15:studio.mean.{k} + X15:studio.lo.{k} + X15:studio.hi.{k}', 'numeric', f'code {k}: payload mean and 95% t interval (MEAN)')
row(c, 'bins', 'X15:studio.bin.*', 'exact', 'histogram (4 bins, observations on every edge): edges 0..4 and right-closed counts = R hist (EXT-A4-02)')
for e in ('ggplot2', 'base'):
    row(c, f'drawn.{e}.means', 'X15:studio.* + SELF:fixture rows', 'tuples', f'{e}: the DRAWN means, intervals and raw points (category, y) equal the independent values (rel 1e-9)')
    row(c, f'drawn.{e}.hist', 'X15:studio.bin.*', 'tuples', f'{e}: the DRAWN bins (xmin, xmax, count) equal the independent counts')
for e in ('ggplot2', 'base'):
    row(c, f'identity.{e}', 'SELF:SHA-256 of the returned plot data', 'identity', f'{e}: each drawing record names its payload id and the SHA-256 of the plot data it read')
row(c, 'app_verify', 'EXACT:[]', 'exact', 'the application\'s own render.verify_layers found nothing for the four drawings')
row(c, 'payload_identity', 'SELF:fresh import / one changed value', 'identity', 'payload id: equal after a fresh import, different after one changed value')
row(c, 'export.files', 'SELF:SHA-256 of the returned bundle', 'identity', 'export bundle: every manifest SHA-256 equals its file; no unlisted file')
row(c, 'export.verification', 'EXACT:"sx-viz-export/2" + SELF:payload id, plot-data SHA-256', 'identity', 'manifest schema, verification status ok, this payload id, this plot data')
row(c, 'export.figure', 'EXACT:[288, 216]', 'exact', 'PNG header 288 x 216 px = manifest pixels (4 x 3 in at 72 dpi); row-level data included with consent')
row(c, 'consent_refused', 'EXACT:"PermissionError"', 'refusal', 'export of row-level plot data without consent: PermissionError, nothing written (EXT-A4-04)')
# ---- ATA-204 fitted ----------------------------------------------------------------------------------------------------
c = 'ATA-204'
row(c, 'runtime', LOCK, 'lock', 'R version / packages of the fit and of the drawings equal the accepted lock')
row(c, 'coefficients', 'X15:lm.b0 + X15:lm.b1', 'numeric', 'stored lm coefficients = R lm and exact OLS (OLS)')
row(c, 'sample', 'X15:lm.n + SELF:result binding', 'identity', 'n 40; the fitted payload is bound to this result id and its analysed-row fingerprint')
row(c, 'band', 'X15:lm.qt + SELF:exact OLS', 'tuples', 'payload fitted mean and 95% confidence band at every grid x = exact OLS (rel 1e-9); grid spans the observed x')
for e in ('ggplot2', 'base'):
    row(c, f'drawn.{e}', 'X15:lm.qt + SELF:exact OLS', 'tuples', f'{e}: the DRAWN line and band equal exact OLS (rel 1e-9)')
for e in ('ggplot2', 'base'):
    row(c, f'identity.{e}', 'SELF:SHA-256 of the returned plot data', 'identity', f'{e}: drawing record names the payload and the data it read')
row(c, 'app_verify', 'EXACT:[]', 'exact', 'the application\'s own render.verify_layers found nothing')
# ---- ATA-205 binding ---------------------------------------------------------------------------------------------------
c = 'ATA-205'
row(c, 'runtime', LOCK, 'lock', 'R version / packages of the fit equal the accepted lock')
row(c, 'verified', 'EXACT:"verified"', 'exact', 'unchanged result + its binding + the same data: verified, five checks performed')
row(c, 'tampered_plot_rows', 'EXACT:"mismatch"', 'exact', 'plot data bound to other rows: mismatch')
row(c, 'tampered_binding', 'EXACT:"mismatch"', 'exact', 'a stored binding with another n: mismatch (n_used)')
row(c, 'historical_identity_schema', 'EXACT:"unverifiable"', 'exact', 'identity schema 3 (historical): unverifiable')
row(c, 'changed_data', 'EXACT:"mismatch"', 'exact', 'one changed data value: mismatch (content identity)')
row(c, 'studio_refuses', 'EXACT:"PayloadError"', 'refusal', 'the Studio refuses to draw the tampered result')
row(c, 'binding_record', 'SELF:result id, script SHA-256, provenance', 'identity', 'result_binding fields equal the result\'s own id, rows, data identity and the SHA-256 of its script')
# ---- ATA-206 AMD -------------------------------------------------------------------------------------------------------
c = 'ATA-206'
row(c, 'runtime', LOCK, 'lock', 'R version / packages of the search workers equal the accepted lock')
row(c, 'search', 'EXACT:{"status": "complete", "family": "poisson", "models": 10}', 'exact', 'Poisson search, BY, 10 models, every fit ok on 150 rows')
row(c, 'family_sizes', 'EXACT:{"interaction_term": 15, "overall": 10, "joint_interaction": 4}', 'exact', 'one BY family per hypothesis type, sizes as the grammar declares')
row(c, 'family_ids', 'SELF:amdfam- + SHA-256(run, type, BY, members)', 'identity', 'every family id = the documented rule over the returned run id and members')
row(c, 'by_arith', 'SELF:exact BY of the returned log p', 'numeric', 'adjusted log p = log of the exact rational BY value within each family (abs 1e-11)')
row(c, 'methods', 'EXACT:"Benjamini-Yekutieli within" + "likelihood-ratio test"', 'exact', 'adjustment label and test method of every in-family test')
for t in ('0.0', '0.1', '1.0', '1.1', '9.0', '9.1', '9.2', '9.3', '9.4'):
    row(c, f'lr.{t}', f'X15:amd.lr.{t}', 'numeric', f'likelihood-ratio statistic of test {t} = R glm and statsmodels deviance difference (GLM_LR)')

CASES = [   # case, fixture, declared request (kind, measurement levels, fields the worker must have used)
    ('ATA-201', 'x15_screening.csv', {'kind': 'screening', 'measures': {'y': 'continuous', 'x1': 'continuous', 'x2': 'continuous', 'x3': 'continuous', 'const': 'continuous', 'g': 'nominal'},
                                      'fields': {'spec': {'outcome': 'y', 'predictors': ['x1', 'x2', 'x3', 'g', 'const'], 'references': {'g': 'ctl'}}, 'adjust': list(M)}}),
    ('ATA-202', 'x15_assistant_paths.csv', {'kind': 'assistant', 'measures': {}, 'fields': {}}),
    ('ATA-203', 'x15_studio.csv', {'kind': 'studio_raw', 'measures': {'code': 'nominal', 'y': 'continuous', 'v': 'continuous'},
                                   'fields': {'labels': {'code': {'1': 'Same', '2': 'Same', '3': 'Other'}}, 'style': {'dpi': 72, 'width': 4.0, 'height': 3.0},
                                              'payloads': {'means': {'plot_type': 'means', 'x': 'code', 'y': 'y'}, 'hist': {'plot_type': 'histogram', 'x': 'v', 'bins': 4}}}}),
    ('ATA-204', 'x15_lm.csv', {'kind': 'lm', 'measures': {'x': 'continuous', 'y': 'continuous'}, 'fields': {'roles': {'dependent': ['y'], 'predictors': ['x']}, 'options': {}}}),
    ('ATA-205', 'x15_lm.csv', {'kind': 'lm', 'measures': {'x': 'continuous', 'y': 'continuous'}, 'fields': {'roles': {'dependent': ['y'], 'predictors': ['x']}, 'options': {}}}),
    ('ATA-206', 'x15_counts.csv', {'kind': 'discovery', 'measures': {'y': 'continuous', 'x': 'continuous', 'z': 'continuous', 'g': 'nominal'},
                                   'fields': {'settings': {'outcome': 'y', 'candidates': ['x', 'z', 'g'], 'family': 'poisson', 'correction': 'BY',
                                                           'strategy': 'combinations', 'workers': 1, 'max_models': None, 'max_minutes': None}}}),
]


def _q(v):
    v = str(v)
    return '"' + v.replace('"', '""') + '"' if any(ch in v for ch in ',"\n') else v


def build(contract_path=CONTRACT, case_map_path=CASE_MAP):
    lines = ['case_id,check_id,oracle,policy,description'] + [','.join(_q(x) for x in r) for r in ROWS]
    Path(contract_path).write_bytes(('\n'.join(lines) + '\n').encode('utf-8'))
    cm = ['case_id,fixture,dataset_sha256,configuration_json']
    for case, fx, conf in CASES:
        cm.append(','.join([case, fx, hashlib.sha256((FX / fx).read_bytes()).hexdigest(), _q(json.dumps(conf, sort_keys=True))]))
    Path(case_map_path).write_bytes(('\n'.join(cm) + '\n').encode('utf-8'))
    return len(ROWS)


if __name__ == '__main__':
    print(build(), 'checks written to', CONTRACT.name, '; case map', CASE_MAP.name)
