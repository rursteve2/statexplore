"""Build the ATA-CONTRACT-1.10.0 reference data (adapter 0.11.0) from the v1.6.0 permanent-fixture campaigns.

    python reference/x20/build_x20.py            (repository root = two levels above qa/)

Single source of every 1.10.0 case, sub-configuration and check (CASES / CHECKS below). It writes, deterministically:
  reference/x20/fixtures/x20_<case>.json   the case input bundle {"datasets": {name: CSV text}} = byte copies of the
                                           campaign CSV files (tests/fixtures/v160/PF1xx/...)
  reference/x20/refs/<name>                byte copies of the campaign's INDEPENDENT references (numpy / exact formula
                                           oracles and the separate native R scripts' outputs), committed by the method
                                           workstreams before the application was run against them
  reference/x20/X20_Case_Map.csv           case_id, fixture, dataset_sha256, configuration_json
  reference/x20/X20_Checks.csv             every check row (data-driven evaluation, controller/x20.py)
  reference/x20/X20_References.csv         reference file -> SHA-256 (pinned again in controller/x20.py)
  reference/contracts/ATA_Contract_v1_10_0.csv   case_id, check_id, oracle, policy, description (one row per check id)

Tolerance tiers are the binding ones of docs/v1.6.0/binding/CONTRACTS.md as used by each workstream's own tests:
  cf:k   |a - o| <= k max(1, |o|)     (closed form; CF 1e-10, SF 1e-7, PAR 1e-4)
  rel:k  |a / o - 1| <= k             (SE / df of iterative fits, 1e-3)
  exact  equality (counts, ids)
Adding a later workstream's case (G mediation, I multiple imputation, V AMD): add a CASES entry + CHECKS rows + its
references, rerun this script, add the case id to x20.IDS / the worker's X20 tuple and pin the new hashes. PENDING lists
the reserved ids; a pending case is never planned and never counted.
"""
import csv, hashlib, io, json, sys
from pathlib import Path

QA = Path(__file__).resolve().parents[2]          # qa/ata_adapter
REPO = QA.parents[1]
FX = REPO / 'tests/fixtures/v160'
OUT = QA / 'reference/x20'

PENDING: dict = {}          # round 2: ATA-225 (G), ATA-226 (I), ATA-227 (V) are now real cases

REFS = {  # reference name -> campaign file (byte copy)
    'pf107_expected.json': 'PF107_reliability/expected.json',
    'pf107_reference_r.json': 'PF107_reliability/reference_r.json',
    'pf109_expected_numpy.csv': 'PF109_agreement/expected_numpy.csv',
    'pf109_expected_native.csv': 'PF109_agreement/expected_native.csv',
    'pf110_expected_numpy.csv': 'PF110_icc_ba/expected_numpy.csv',
    'pf110_expected_native.csv': 'PF110_icc_ba/expected_native.csv',
    'pf111_expected.json': 'PF111_factor_matrices/expected.json',
    'pf113_expected.json': 'PF113_struct_lmm/expected.json',
    'pf114_expected.json': 'PF114_glmm/expected.json',
    'pf115_expected_oracle.json': 'PF115_within_growth/expected_oracle.json',
    'pf117_expected.json': 'PF117_mlmed/expected.json',
    'pf124_expected.csv': 'PF124_mi_contrasts/expected.csv',
    'pf125_folds_binary_cluster.csv': 'PF125_amd_group_time/folds_binary_cluster.csv',
}

CONT = 'continuous'
MEDV = {'outcome': ['y'], 'predictor': ['x'], 'mediator': ['m'], 'cluster': ['cluster']}
MEDBASE = dict(design='111', paths='fixed', interval='bootstrap', B=2000, R=20000, seed=1, weight='cluster', stage='none',
               target='within', w_values='', estimand='product', decomposition='within_between', order='x_m_y',
               identification='none', note='', conf=0.95)          # tests/test_v160_med_refusals.py BASE
MILAB = {'grp': {'1': 'A', '2': 'B'}, 'arm3': {'1': 'Control', '2': 'Low', '3': 'High'}, 'ybin': {'0': 'No', '1': 'Yes'}}
MIMEAS = {'grp': 'nominal', 'arm3': 'nominal', 'ybin': 'nominal', 'x1': CONT, 'x2': CONT, 'y': CONT}
K1_CONTRASTS = [   # tests/test_v160_mi_contrasts.py K1 (the PF124 oracle configuration)
    {'id': 'C1', 'label': 'High - Low', 'weights': {'arm3=High': 1, 'arm3=Low': -1}},
    {'id': 'C2', 'label': 'High vs Control > 0.2', 'weights': {'arm3=High': 1}, 'null': 0.2, 'alternative': 'greater'},
    {'id': 'C3', 'label': 'mean of active arms', 'weights': {'arm3=Low': 0.5, 'arm3=High': 0.5}, 'null': 1.5,
     'alternative': 'less', 'margin': {'type': 'noninferiority', 'margin': -0.2, 'direction': 'higher_better', 'alpha': 0.025}},
    {'id': 'C4', 'label': 'x1 slope', 'weights': {'x1': 1}, 'margin': {'type': 'equivalence', 'lower': 0.2, 'upper': 0.9, 'alpha': 0.05}}]
K1_JOINT = [{'id': 'J1', 'method': 'D1', 'rows': ['C1', 'x1']}, {'id': 'J2', 'method': 'D2', 'rows': ['arm3=Low', 'arm3=High']},
            {'id': 'J3', 'method': 'D1', 'rows': ['arm3=Low', 'arm3=High'], 'null': [0.3, 0.8]}]
AMDMODEL = {'outcome': 'event', 'predictors': ['x'], 'groups': [{'group': ['clinic']}], 'family': 'binomial', 'link': 'logit',
            'method': 'ML', 'inference': 'z', 'approximation': 'laplace'}
CASES = {
    'ATA-220': {'family': 'reliability', 'campaign': 'PF107', 'datasets': {'tau300.csv': 'PF107_reliability/tau300.csv'},
                'subs': [
        {'sub': 'alpha_feldt', 'dataset': 'tau300.csv', 'entry': 'framework', 'key': 'rel_alpha',
         'variables': {'items': ['t1', 't2', 't3', 't4', 't5', 't6']}, 'options': {'ci': 'feldt'}, 'measures': {}},
        {'sub': 'kr_non_binary', 'dataset': 'tau300.csv', 'entry': 'framework', 'key': 'rel_kr',
         'variables': {'items': ['t1', 't2', 't3', 't4', 't5', 't6']}, 'options': {}, 'measures': {}}]},
    'ATA-221': {'family': 'agreement', 'campaign': 'PF109 / PF110',
                'datasets': {'k2_nominal.csv': 'PF109_agreement/k2_nominal.csv', 'k2_ordinal.csv': 'PF109_agreement/k2_ordinal.csv',
                             'icc_balanced.csv': 'PF110_icc_ba/icc_balanced.csv'}, 'subs': [
        {'sub': 'kappa_nominal', 'dataset': 'k2_nominal.csv', 'entry': 'agreement', 'key': 'agree_kappa',
         'variables': {'raters': ['r1', 'r2']}, 'options': {'bootstrap': False}, 'measures': {'r1': 'nominal', 'r2': 'nominal'}},
        {'sub': 'icc_twoway_agreement', 'dataset': 'icc_balanced.csv', 'entry': 'agreement', 'key': 'agree_icc',
         'variables': {'raters': ['r1', 'r2', 'r3', 'r4']},
         'options': {'model': 'twoway', 'type': 'agreement', 'unit': 'single', 'universe': 'random'},
         'measures': {'r1': CONT, 'r2': CONT, 'r3': CONT, 'r4': CONT}},
        {'sub': 'weights_on_nominal', 'dataset': 'k2_ordinal.csv', 'entry': 'agreement', 'key': 'agree_kappa',
         'variables': {'raters': ['r1', 'r2']}, 'options': {'weights': 'linear'}, 'measures': {'r1': 'nominal', 'r2': 'nominal'}}]},
    'ATA-222': {'family': 'factor', 'campaign': 'PF111', 'datasets': {'cont12.csv': 'PF111_factor_matrices/cont12.csv'}, 'subs': [
        {'sub': 'pca_correlation', 'dataset': 'cont12.csv', 'entry': 'framework', 'key': 'fa_pca',
         'variables': {'items': ['i%02d' % j for j in range(1, 13)]}, 'options': {}, 'measures': {}},
        {'sub': 'efa_too_many_factors', 'dataset': 'cont12.csv', 'entry': 'framework', 'key': 'fa_efa',
         'variables': {'items': ['i%02d' % j for j in range(1, 13)]}, 'options': {'n_factors': 9, 'method': 'ml'}, 'measures': {}}]},
    'ATA-223': {'family': 'structured mixed', 'campaign': 'PF113 / PF114',
                'datasets': {'crossed.csv': 'PF113_struct_lmm/crossed.csv', 'nb2_ri.csv': 'PF114_glmm/nb2_ri.csv'}, 'subs': [
        {'sub': 'crossed_reml', 'dataset': 'crossed.csv', 'entry': 'framework', 'key': 'mixed_structured',
         'variables': {'outcome': ['y']},
         'options': {'formula': 'x + (1 | rater) + (1 | item)', 'crossed': 'rater x item', 'family': 'gaussian', 'link': '',
                     'method': 'REML', 'inference': 'satterthwaite', 'approximation': 'laplace', 'nagq': 15, 'conf': 0.95},
         'measures': {'x': CONT, 'y': CONT}},
        {'sub': 'nb2_ri_aghq', 'dataset': 'nb2_ri.csv', 'entry': 'framework', 'key': 'mixed_structured',
         'variables': {'outcome': ['y']},
         'options': {'formula': 'x + (1 | g) + offset(log(e))', 'crossed': '', 'family': 'nb2', 'link': '', 'method': 'ML',
                     'inference': 'z', 'approximation': 'aghq', 'nagq': 15, 'conf': 0.95},
         'measures': {'x': CONT, 'e': CONT, 'y': CONT}},
        {'sub': 'free_form_refused', 'dataset': 'crossed.csv', 'entry': 'framework', 'key': 'mixed_structured',
         'variables': {'outcome': ['y']},
         'options': {'formula': 'x + q(1) + (1 | rater)', 'crossed': 'rater x item', 'family': 'gaussian', 'link': '',
                     'method': 'REML', 'inference': 'satterthwaite', 'approximation': 'laplace', 'nagq': 15, 'conf': 0.95},
         'measures': {'x': CONT, 'y': CONT}}]},
    'ATA-224': {'family': 'longitudinal', 'campaign': 'PF115', 'datasets': {'growth.csv': 'PF115_within_growth/growth.csv'}, 'subs': [
        {'sub': 'quadratic_ri_ml', 'dataset': 'growth.csv', 'entry': 'framework', 'key': 'mixed_longitudinal',
         'variables': {'outcome': ['score'], 'time': ['week'], 'subject': ['sid']},
         'options': {'units': 'weeks', 'form': 'quadratic', 'random': 'intercept', 'residual': 'none', 'method': 'ML',
                     'inference': 'satterthwaite', 'times': '1;5;9'},
         'measures': {'sid': 'nominal', 'arm': 'nominal', 'week': CONT, 'score': CONT}},
        {'sub': 'units_undeclared', 'dataset': 'growth.csv', 'entry': 'framework', 'key': 'mixed_longitudinal',
         'variables': {'outcome': ['score'], 'time': ['week'], 'subject': ['sid']},
         'options': {'units': '', 'form': 'linear', 'random': 'intercept', 'residual': 'none', 'method': 'REML'},
         'measures': {'sid': 'nominal', 'arm': 'nominal', 'week': CONT, 'score': CONT}}]},
    'ATA-225': {'family': 'multilevel mediation', 'campaign': 'PF117', 'datasets': {'med111_opp.csv': 'PF117_mlmed/med111_opp.csv'}, 'subs': [
        {'sub': 'med111_fixed', 'dataset': 'med111_opp.csv', 'entry': 'mlmed', 'key': 'mlmed_mediation',
         'variables': MEDV, 'options': {'interval': 'mc_independent', 'B': 200, 'R': 2000},
         'measures': {'cluster': 'nominal', 'x': CONT, 'm': CONT, 'y': CONT}},
        {'sub': 'conflated_levels', 'dataset': 'med111_opp.csv', 'entry': 'mlmed', 'key': 'mlmed_mediation',
         'variables': MEDV, 'options': {**MEDBASE, 'decomposition': 'none'},
         'measures': {'cluster': 'nominal', 'x': CONT, 'm': CONT, 'y': CONT}}]},
    'ATA-226': {'family': 'MI custom contrasts', 'campaign': 'PF124',
                'datasets': {'PF124_data.csv': 'PF124_mi_contrasts/PF124_data.csv', 'PF124_completions.csv': 'PF124_mi_contrasts/PF124_completions.csv'},
                'subs': [
        {'sub': 'K1_contrasts', 'dataset': 'PF124_data.csv', 'entry': 'mi_pooled', 'completions': 'PF124_completions.csv', 'm': 8,
         'labels': MILAB, 'measures': MIMEAS,
         'spec': {'production_key': 'lm', 'variables': {'dependent': ['y'], 'predictors': ['x1', 'x2', 'grp', 'arm3']},
                  'contrast_specs': K1_CONTRASTS, 'joint_specs': K1_JOINT, 'contrast_adjust': 'holm'}},
        {'sub': 'route_without_coefficients', 'dataset': 'PF124_data.csv', 'entry': 'mi_pooled', 'completions': 'PF124_completions.csv', 'm': 8,
         'labels': MILAB, 'measures': MIMEAS,
         'spec': {'production_key': 't_independent', 'variables': {'dependent': ['y'], 'group': ['grp']},
                  'contrast_specs': [{'id': 'C', 'weights': {'difference': 1}}]}}]},
    'ATA-227': {'family': 'structured AMD validation', 'campaign': 'PF125', 'datasets': {'clustered_binary.csv': 'PF125_amd_group_time/clustered_binary.csv'}, 'subs': [
        {'sub': 'binary_cluster_parts', 'dataset': 'clustered_binary.csv', 'entry': 'amd_partitions',
         'measures': {'clinic': 'nominal', 'event': 'nominal', 'x': CONT}, 'model': AMDMODEL,
         'spec': {'target': 'cluster', 'k': 5, 'seed': 125}},
        {'sub': 'row_split_refused', 'dataset': 'clustered_binary.csv', 'entry': 'amd_check',
         'measures': {'clinic': 'nominal', 'event': 'nominal', 'x': CONT}, 'model': AMDMODEL, 'spec': {'target': 'rows'}}]},
}

# case_id, check_id, sub, kind, table, column, row, ref, tol, description
C = []
def chk(case, cid, sub, kind, table='', column='', row='', ref='', tol='exact', desc=''):
    C.append([case, f'{case}.{cid}', sub, kind, table, column, str(row), ref, tol, desc])

# ATA-220 reliability (R01 / R04 / R08 Feldt; R07 refusal)
A = 'ATA-220'
chk(A, 'typed', 'alpha_feldt', 'typed', ref='EXACT:sx-typed-result/0.12|R01', desc='R01 typed record: schema 0.12, capability R01, stored record verifies')
chk(A, 'n', 'alpha_feldt', 'n_used', ref='pf107_expected.json#cases|tau300|n', desc='listwise n = 294 (EXACT)')
chk(A, 'alpha', 'alpha_feldt', 'number', 'Reliability coefficients', 'estimate', '*', 'pf107_expected.json#cases|tau300|raw_alpha,std_alpha', 'cf:1e-10', 'raw and standardized alpha vs numpy closed form (CF)')
chk(A, 'alpha_native', 'alpha_feldt', 'number', 'Reliability coefficients', 'estimate', '*', 'pf107_reference_r.json#tau300|raw_alpha,std_alpha', 'cf:1e-12', 'raw and standardized alpha vs native psych::alpha')
chk(A, 'feldt', 'alpha_feldt', 'number', 'Reliability coefficients', 'ci_low,ci_high', '0', 'pf107_expected.json#cases|tau300|feldt', 'cf:1e-10', 'R08 Feldt interval of raw alpha (CF)')
chk(A, 'item_rest', 'alpha_feldt', 'number', 'Item statistics', 'item_rest_r', '*', 'pf107_expected.json#cases|tau300|item_rest', 'cf:1e-10', 'R04 item-rest correlations (CF)')
chk(A, 'if_deleted', 'alpha_feldt', 'number', 'Item statistics', 'alpha_if_deleted', '*', 'pf107_expected.json#cases|tau300|alpha_if_deleted', 'cf:1e-10', 'R04 alpha if item deleted (CF)')
chk(A, 'if_deleted_native', 'alpha_feldt', 'number', 'Item statistics', 'alpha_if_deleted', '*', 'pf107_reference_r.json#tau300|alpha_drop', 'cf:1e-12', 'R04 alpha if deleted vs native psych::alpha')
chk(A, 'refusal', 'kr_non_binary', 'refusal', ref='EXACT:r07.kr.non_binary', desc='KR-20 on non-binary items refused before R with id, reason and supported alternative')

# ATA-221 agreement (A01 Cohen kappa, A05 ICC; A01 refusal)
A = 'ATA-221'
chk(A, 'kappa_route', 'kappa_nominal', 'route', ref='EXACT:A01.cohen.unweighted', desc='exact route id of the unweighted Cohen kappa')
chk(A, 'kappa_typed', 'kappa_nominal', 'typed', ref='EXACT:sx-typed-result/0.12|A01', desc='A01 typed record')
chk(A, 'kappa_n', 'kappa_nominal', 'number', "Cohen's kappa", 'n', '0', 'pf109_expected_numpy.csv#k2_nominal|kappa.none.n', 'exact', 'pairs analysed (EXACT)')
for col, m in (('kappa', 'kappa'), ('se', 'se'), ('se_null', 'se0'), ('p_o', 'po'), ('p_e', 'pe'), ('ci_low', 'ci_low'), ('ci_high', 'ci_high'), ('z', 'z')):
    chk(A, 'kappa_numpy', 'kappa_nominal', 'number', "Cohen's kappa", col, '0', f'pf109_expected_numpy.csv#k2_nominal|kappa.none.{m}', 'cf:1e-10', 'kappa, SEs, p_o / p_e, interval, z vs numpy formulas (CF)')
chk(A, 'kappa_native', 'kappa_nominal', 'number', "Cohen's kappa", 'kappa', '0', 'pf109_expected_native.csv#k2_nominal|kappa.none.kappa', 'cf:1e-10', 'kappa vs native irr::kappa2')
chk(A, 'kappa_native', 'kappa_nominal', 'number', "Cohen's kappa", 'z', '0', 'pf109_expected_native.csv#k2_nominal|kappa.none.z', 'cf:1e-10', 'null-variance z vs native irr::kappa2')
chk(A, 'icc_route', 'icc_twoway_agreement', 'route', ref='EXACT:A05.icc.twoway_random.agreement.single', desc='exact route id of ICC(A,1), random raters')
chk(A, 'icc_typed', 'icc_twoway_agreement', 'typed', ref='EXACT:sx-typed-result/0.12|A05', desc='A05 typed record')
for col, m, tol in (('estimate', 'estimate', 'cf:1e-10'), ('F', 'F', 'cf:1e-10'), ('ci_low', 'lo', 'cf:1e-7'), ('ci_high', 'hi', 'cf:1e-7')):
    chk(A, 'icc_numpy', 'icc_twoway_agreement', 'number', 'Intraclass correlation', col, '0', f'pf110_expected_numpy.csv#icc_balanced|icc.twoway.agreement.single.{m}', tol, 'ICC(A,1), F, approximate interval vs McGraw & Wong closed forms (CF; interval SF)')
for col, m, tol in (('estimate', 'estimate', 'cf:1e-10'), ('ci_low', 'lo', 'cf:1e-7'), ('ci_high', 'hi', 'cf:1e-7')):
    chk(A, 'icc_native', 'icc_twoway_agreement', 'number', 'Intraclass correlation', col, '0', f'pf110_expected_native.csv#icc_balanced|icc.twoway.agreement.single.{m}', tol, 'ICC(A,1) and interval vs native psych::ICC')
chk(A, 'refusal', 'weights_on_nominal', 'refusal', ref='EXACT:a01.kappa.weights_nominal', desc='weights on nominal ratings refused with id, reason and alternative')

# ATA-222 factor analysis (F01 PCA; F02 refusal)
A = 'ATA-222'
chk(A, 'typed', 'pca_correlation', 'typed', ref='EXACT:sx-typed-result/0.12|F01', desc='F01 typed record')
chk(A, 'n', 'pca_correlation', 'n_used', ref='pf111_expected.json#cases|cont12|n_listwise', desc='listwise n (EXACT)')
chk(A, 'percent', 'pca_correlation', 'number', 'Eigenvalues and explained variance', 'percent', '*', 'pf111_expected.json#cases|cont12|pct_R', 'cf:1e-10', 'explained variance % from an independent eigensystem (CF)')
chk(A, 'cumulative', 'pca_correlation', 'number', 'Eigenvalues and explained variance', 'cumulative_percent', '*', 'pf111_expected.json#cases|cont12|cum_pct_R', 'cf:1e-10', 'cumulative % (CF)')
chk(A, 'refusal', 'efa_too_many_factors', 'refusal', ref='EXACT:f02.efa.too_many_factors', desc='ML EFA with more factors than identifiable refused before R')

# ATA-223 structured mixed models (L01 crossed LMM; L04 NB2 AGHQ through GLMMadaptive; L01 editor refusal)
A = 'ATA-223'
chk(A, 'crossed_typed', 'crossed_reml', 'typed', ref='EXACT:sx-typed-result/0.12|L01', desc='L01 typed record of the crossed LMM')
chk(A, 'crossed_beta', 'crossed_reml', 'number', 'Fixed effects', 'estimate', '*', 'pf113_expected.json#cases|crossed_reml|beta|(Intercept),x', 'cf:1e-4', 'crossed REML fixed effects vs the direct Gaussian likelihood oracle (PAR)')
chk(A, 'crossed_se', 'crossed_reml', 'number', 'Fixed effects', 'se', '*', 'pf113_expected.json#cases|crossed_reml|se|(Intercept),x', 'rel:1e-3', 'fixed-effect SEs (rel 1e-3)')
chk(A, 'nb2_engine', 'nb2_ri_aghq', 'cell', 'Model fit', 'engine', '0', 'EXACT:GLMMadaptive', desc='NB2 AGHQ route runs on the approved addition GLMMadaptive 0.9-9 (OWN-160-05)')
chk(A, 'nb2_typed', 'nb2_ri_aghq', 'typed', ref='EXACT:sx-typed-result/0.12|L01', desc='typed record of the NB2 GLMM')
chk(A, 'nb2_beta', 'nb2_ri_aghq', 'number', 'Fixed effects', 'estimate', '*', 'pf114_expected.json#cases|nb2_ri_aghq|beta', 'cf:1e-4', 'NB2 AGHQ fixed effects vs the independent numpy quadrature optimum (PAR)')
chk(A, 'refusal', 'free_form_refused', 'refusal', ref='EXACT:l01.editor.free_form', desc='free-form formula text refused before any R run')

# ATA-224 longitudinal growth (L07 quadratic growth; L07 refusal)
A = 'ATA-224'
chk(A, 'typed', 'quadratic_ri_ml', 'typed', ref='EXACT:sx-typed-result/0.12|L06', desc='typed record of the longitudinal kind (capability as registered)')
chk(A, 'n', 'quadratic_ri_ml', 'n_used', ref='pf115_expected_oracle.json#cases|G2_quadratic_ri_ml|n', desc='analysed rows (EXACT)')
chk(A, 'beta', 'quadratic_ri_ml', 'number', 'Fixed effects', 'estimate', '*', 'pf115_expected_oracle.json#cases|G2_quadratic_ri_ml|beta|c0,c1,c2', 'cf:1e-4', 'centred quadratic growth coefficients vs the analytic oracle (PAR)')
chk(A, 'se', 'quadratic_ri_ml', 'number', 'Fixed effects', 'se', '*', 'pf115_expected_oracle.json#cases|G2_quadratic_ri_ml|se|c0,c1,c2', 'rel:1e-3', 'growth coefficient SEs (rel 1e-3)')
chk(A, 'refusal', 'units_undeclared', 'refusal', ref='EXACT:l07.time.undeclared', desc='time without declared units refused with id, reason and alternative')


# ATA-225 multilevel mediation (M01 1-1-1 fixed paths; M01 refusal)
A = 'ATA-225'
chk(A, 'typed', 'med111_fixed', 'typed', ref='EXACT:sx-typed-result/0.12|M01', desc='M01 typed record')
chk(A, 'routes', 'med111_fixed', 'value', column='values|routes|0', ref='EXACT:M01.med111.fixed.within', desc='exact route id (within)')
chk(A, 'routes', 'med111_fixed', 'value', column='values|routes|1', ref='EXACT:M01.med111.fixed.between', desc='exact route id (between)')
chk(A, 'paths_m', 'med111_fixed', 'number', 'Path coefficients', 'estimate', '0:3', 'pf117_expected.json#med111_opp|M|beta', 'cf:1e-4', 'mediator equation within / between paths vs the independent oracle (PAR)')
chk(A, 'paths_y', 'med111_fixed', 'number', 'Path coefficients', 'estimate', '3:8', 'pf117_expected.json#med111_opp|Y|beta', 'cf:1e-4', 'outcome equation paths vs the independent oracle (PAR)')
chk(A, 'se', 'med111_fixed', 'number', 'Path coefficients', 'se', '0:3', 'pf117_expected.json#med111_opp|M|se', 'rel:1e-3', 'SEs (rel 1e-3)')
chk(A, 'indirect', 'med111_fixed', 'value', column='values|mlmed|quantities|ind.within', ref='pf117_expected.json#med111_opp|ind_within', tol='cf:1e-4', desc='level-specific indirect effects (PAR)')
chk(A, 'indirect', 'med111_fixed', 'value', column='values|mlmed|quantities|ind.between', ref='pf117_expected.json#med111_opp|ind_between', tol='cf:1e-4', desc='level-specific indirect effects (PAR)')
chk(A, 'n', 'med111_fixed', 'value', column='values|mlmed|n_obs', ref='pf117_expected.json#med111_opp|n_obs', desc='observations (EXACT)')
chk(A, 'refusal', 'conflated_levels', 'refusal', ref='EXACT:m01.conflated_levels', desc='conflated within / between levels refused with id, reason and alternative')

# ATA-226 MI custom contrasts (I07; pooled record sx-mi-pooled-result/1.1 and its reader)
A = 'ATA-226'
chk(A, 'schema', 'K1_contrasts', 'value', column='record|schema', ref='EXACT:sx-mi-pooled-result/1.1', desc='pooled record schema 1.1')
chk(A, 'schema', 'K1_contrasts', 'value', column='record|reader|schema', ref='EXACT:sx-mi-pooled-result/1.1', desc='the 1.1 record seals and verifies with the reader')
for cid in ('C1', 'C2', 'C3', 'C4'):
    for k in ('qbar', 'ubar', 'b', 't', 'se', 'df', 'fmi', 'riv', 'lambda', 'stat'):
        chk(A, 'contrasts', 'K1_contrasts', 'value', column=f'record|custom|contrasts|id={cid}|{k}', ref=f'pf124_expected.csv#K1.{cid}.{k}', tol='cf:1e-10', desc='custom contrasts: pooled estimate, variances, df, FMI, statistic vs the native oracle (CF)')
    chk(A, 'holm', 'K1_contrasts', 'value', column=f'record|custom|contrasts|id={cid}|p_adjusted', ref=f'pf124_expected.csv#K1.{cid}.p_holm', tol='cf:1e-10', desc='Holm-adjusted p (CF)')
chk(A, 'refusal', 'route_without_coefficients', 'value', column='record|custom|capability_id', ref='EXACT:i07.contrast.route', desc='a route without a coefficient vector: contrasts refused with its id')
chk(A, 'refusal', 'route_without_coefficients', 'value', column='record|custom|status', ref='EXACT:refused', desc='status refused, no contrast value')

# ATA-227 structured AMD validation (V02 grouped partitions; leakage refusal)
A = 'ATA-227'
for k in range(1, 6):
    chk(A, 'partitions', 'binary_cluster_parts', 'value', column=f'record|parts|part={k}|test', ref=f'pf125_folds_binary_cluster.csv#part={k}|role=test|row_id', desc='cluster-grouped test rows of every part = the committed independent partition (EXACT)')
chk(A, 'refusal', 'row_split_refused', 'refusal', ref='EXACT:v02.cv.leakage', desc='row-level split of clustered data refused (leakage) before any split')


def sha(b):
    return hashlib.sha256(b).hexdigest()


def csv_bytes(header, rows):
    buf = io.StringIO(); w = csv.writer(buf, lineterminator='\n'); w.writerow(header); w.writerows(rows)
    return buf.getvalue().encode('utf-8')


def build():
    (OUT / 'fixtures').mkdir(parents=True, exist_ok=True); (OUT / 'refs').mkdir(exist_ok=True)
    refrows = []
    for name, rel in sorted(REFS.items()):
        b = (FX / rel).read_bytes(); (OUT / 'refs' / name).write_bytes(b); refrows.append([name, 'tests/fixtures/v160/' + rel, sha(b)])
    maprows = []
    for case, c in CASES.items():
        bundle = {'datasets': {n: (FX / rel).read_bytes().decode('utf-8') for n, rel in sorted(c['datasets'].items())}}
        b = (json.dumps(bundle, indent=1, sort_keys=True) + '\n').encode('utf-8')
        fx = f'x20/fixtures/x20_{case}.json'; (QA / 'reference' / fx).write_bytes(b)
        cfg = {'kind': 'typed_route_family', 'family': c['family'], 'campaign': c['campaign'], 'measures': {}, 'fields': {'subs': c['subs']}}
        maprows.append([case, fx, sha(b), json.dumps(cfg, sort_keys=True)])
    (OUT / 'X20_Case_Map.csv').write_bytes(csv_bytes(['case_id', 'fixture', 'dataset_sha256', 'configuration_json'], maprows))
    (OUT / 'X20_Checks.csv').write_bytes(csv_bytes(['case_id', 'check_id', 'sub', 'kind', 'table', 'column', 'row', 'ref', 'tol', 'description'], C))
    (OUT / 'X20_References.csv').write_bytes(csv_bytes(['reference', 'source', 'sha256'], refrows))
    seen, crow = {}, []
    for r in C:
        if r[1] in seen:
            continue
        seen[r[1]] = 1
        oracle = r[7] if r[7].startswith('EXACT:') else 'REF:' + r[7].split('#')[0]
        crow.append([r[0], r[1], oracle, r[8], r[9]])
    (QA / 'reference/contracts/ATA_Contract_v1_10_0.csv').write_bytes(csv_bytes(['case_id', 'check_id', 'oracle', 'policy', 'description'], crow))
    for r in maprows:
        print(r[0], r[2])
    print('checks', len(C), 'contract rows', len(crow))


if __name__ == '__main__':
    build()
