"""Execution-only adapter against accepted alpha.2 source (ATA-001 ... ATA-008, ATA-R01), the Alpha.3 candidate
(ATA-CONTRACT-1.4 cases ATA-101 ... ATA-114, ATA-R02), the Alpha.5 candidate (ATA-CONTRACT-1.5.0 cases ATA-201 ...
ATA-206: screening, assistant, Visualization Studio, binding, AMD Poisson / BY), the Alpha.6 candidate
(ATA-CONTRACT-1.6.0 cases ATA-207 ... ATA-209: flexplot raw routes, flexplot fitted-route refusal, strict binding) and the
Alpha.7 candidate (ATA-CONTRACT-1.7.0 cases ATA-210 ... ATA-213: Studio saved plots / favourites / reopen without refit,
the historical ATA-108 band withheld and edited bounds refused, partition identities, a fresh robust band) and the
Beta.1 candidate (ATA-CONTRACT-1.8.0 cases ATA-214, ATA-215: standardized class probabilities / contrasts / slopes on the
stored-basis route of a clm fit; Teaching Studio project A / derived project B, input refusals, finder classification).
No oracle imports.
Run in an isolated subprocess, one case per process, on synthetic fixtures only.
"""
import argparse, hashlib, json, os, platform, sys, traceback, math
from pathlib import Path

CASES = ('ATA-001','ATA-002','ATA-003','ATA-004','ATA-005','ATA-006','ATA-007','ATA-008','ATA-R01',
         'ATA-101','ATA-102','ATA-103','ATA-104','ATA-105','ATA-106','ATA-107','ATA-108','ATA-109','ATA-110','ATA-111',
         'ATA-112','ATA-113','ATA-114','ATA-R02','ATA-201','ATA-202','ATA-203','ATA-204','ATA-205','ATA-206',
         'ATA-207','ATA-208','ATA-209','ATA-210','ATA-211','ATA-212','ATA-213','ATA-214','ATA-215')
# ATA-R01 (NC12): an unsupported request (GEE with a random intercept) that must be refused before any R process starts
# ATA-101 ... ATA-114, ATA-R02: ATA-CONTRACT-1.4 (Alpha.3 W1 methods); fixed requests below, no option from outside

DATASET_HASHES = {'ATA-001': 'd3ea4406a9e23b6c2296cd87b28287b652ec89f0457337ec8157eca579123f0f', 'ATA-002': '77e15168b85d1ab35fac89680c955888079c8200ff8a99bcb4e227da8278c90b', 'ATA-003': 'd3ea4406a9e23b6c2296cd87b28287b652ec89f0457337ec8157eca579123f0f', 'ATA-004': 'd3ea4406a9e23b6c2296cd87b28287b652ec89f0457337ec8157eca579123f0f', 'ATA-005': 'd3ea4406a9e23b6c2296cd87b28287b652ec89f0457337ec8157eca579123f0f', 'ATA-006': 'fcd572af06449f063cb670f7f31a7b637ea16ba0dc21c8ab3ba3906e1935b883', 'ATA-007': 'cc0507437e9319dfbae51005b73f2a9e7ee91228b52b4d377f22583f0d17321b', 'ATA-008': 'fcd572af06449f063cb670f7f31a7b637ea16ba0dc21c8ab3ba3906e1935b883', 'ATA-R01': 'fcd572af06449f063cb670f7f31a7b637ea16ba0dc21c8ab3ba3906e1935b883'}
_SX001, _SX003, _SX021 = ('d3ea4406a9e23b6c2296cd87b28287b652ec89f0457337ec8157eca579123f0f', 'c5a21c739398ccda59329326016aaad8f96812c6df146858a7ff2ab123f93081',
                          'a7681e35ca128c0e6162c25eeff4d6ada820eae959d465b4d6263ce2ba6f98d2')
DATASET_HASHES.update({'ATA-101': _SX001, 'ATA-102': '27cb78c94282daf43b9dee606eee48b37715e6a8da208ad72026be1917a3fd95', 'ATA-103': _SX001,
                       'ATA-104': _SX001, 'ATA-105': '1e8bd8c188895d22403971f63979109cf1c963d36367334cb951faf0aa7de10b', 'ATA-106': _SX001,
                       'ATA-107': _SX021, 'ATA-108': _SX001, 'ATA-109': '77e15168b85d1ab35fac89680c955888079c8200ff8a99bcb4e227da8278c90b',
                       'ATA-110': _SX003, 'ATA-111': _SX003, 'ATA-112': _SX001, 'ATA-113': _SX001,
                       'ATA-114': 'f5a776e61769d462c718bc886ef0007ab3696c2e7e235c5ca098fc8817d4ba1f', 'ATA-R02': _SX021})
# ATA-CONTRACT-1.4 requests: (analysis key, roles, options as entered, measurement levels, filters (variable, values), identity columns)
X14 = {
    'ATA-101': ('anova_welch', {'dependent': ['Score'], 'factor': ['Group']}, {'adjust': 'holm'}, {'Score': 'continuous', 'Group': 'nominal'}, None, ['ID']),
    'ATA-102': ('anova_factorial', {'dependent': ['y'], 'factors': ['A', 'B']}, {'ss_type': '2'}, {'y': 'continuous', 'A': 'nominal', 'B': 'nominal'}, ('scenario', ['unbalanced']), ['id']),
    'ATA-103': ('lm_hierarchical', {'dependent': ['Score'], 'block1': ['Age'], 'block2': ['Stress']}, {}, {'Score': 'continuous', 'Age': 'continuous', 'Stress': 'continuous'}, None, ['ID']),
    'ATA-104': ('binom_exact', {'outcome': ['Event']}, {'event': 1.0, 'p0': 0.5}, {'Event': 'binary'}, None, ['ID']),
    'ATA-105': ('mann_whitney', {'dependent': ['Untied'], 'group': ['Group']}, {'method': 'exact'}, {'Untied': 'continuous', 'Group': 'nominal'}, None, ['ID']),
    'ATA-106': ('kruskal_wallis', {'dependent': ['Score'], 'group': ['Group']}, {}, {'Score': 'continuous', 'Group': 'nominal'}, None, ['ID']),
    'ATA-107': ('equivalence_tost', {'dependent': ['y'], 'group': ['group']}, {'design': 'welch', 'first_group': 'treatment', 'second_group': 'control', 'lower': -2.0, 'upper': 2.0, 'rationale': 'PF005 welch_equiv margins'}, {'y': 'continuous', 'group': 'nominal'}, ('group', ['treatment', 'control']), ['id']),
    'ATA-108': ('lm_robust', {'dependent': ['Score'], 'predictors': ['Stress']}, {'hc_type': 'HC3'}, {'Score': 'continuous', 'Stress': 'continuous'}, None, ['ID']),
    'ATA-109': ('boot_paired', {'first': ['Post'], 'second': ['Pre']}, {'boot_draws': 2000, 'seed': 20261202}, {'Post': 'continuous', 'Pre': 'continuous'}, None, ['ID']),
    'ATA-110': ('glm_poisson', {'dependent': ['Count_Poisson'], 'predictors': ['Intervention', 'Workload'], 'exposure': ['ExposureDays']}, {'interactions': 'full'}, {'Count_Poisson': 'continuous', 'Intervention': 'continuous', 'Workload': 'continuous', 'ExposureDays': 'continuous'}, None, ['ID']),
    'ATA-111': ('glm_gamma', {'dependent': ['Positive_Gamma'], 'predictors': ['Intervention', 'Workload']}, {'interactions': 'full'}, {'Positive_Gamma': 'continuous', 'Intervention': 'continuous', 'Workload': 'continuous'}, None, ['ID']),
    'ATA-112': ('t_independent', {'dependent': ['Score'], 'group': ['Group']}, {}, {'Score': 'continuous', 'Group': 'nominal'}, ('Group', ['Control', 'Education']), ['ID']),
    'ATA-113': ('anova_oneway', {'dependent': ['Score'], 'factors': ['Group']}, {'adjust': 'holm'}, {'Score': 'continuous', 'Group': 'nominal'}, None, ['ID']),
    'ATA-R02': ('equivalence_tost', {'first': ['post'], 'second': ['pre']}, {'design': 'paired', 'lower': 1.0, 'upper': -1.0, 'rationale': 'PF005 bad_margin'}, {'post': 'continuous', 'pre': 'continuous'}, None, ['id']),
}
DESIGN_CASE = {'ATA-114': ('two_t', 60)}   # Research Design: the PF007 row of this case, evaluated at planned n
# ATA-CONTRACT-1.5.0 (adapter 0.5.0): synthetic fixtures of qa/ata_adapter/reference/x15/fixtures (pinned bytes)
X15 = ('ATA-201','ATA-202','ATA-203','ATA-204','ATA-205','ATA-206')
DATASET_HASHES.update({'ATA-201': '9538b05cb9f273593b83b981a8a9ada144239c1b7ed9b8748992869b9cc7a7db', 'ATA-202': '99edee1ffe6beb87daed55c06d3347de4eb4e1c19c14a921dd598b5c4a23eea5',
                       'ATA-203': '6cd20a50c12ec0b59f134f6a36d1ba3b9d4170bedb5298e455edda222464abcb', 'ATA-204': 'dbf765673845256bb500868a04fb5f6fc311ca020331c89b82282fe64fb157ad',
                       'ATA-205': 'dbf765673845256bb500868a04fb5f6fc311ca020331c89b82282fe64fb157ad', 'ATA-206': '046ea6da97056c26278273e703e061336f1afe0c390933620f64b7e0b3da8f89'})
X15_SCREEN = {'outcome': 'y', 'predictors': ['x1', 'x2', 'x3', 'g', 'const'], 'references': {'g': 'ctl'}}
X15_ADJUST = ('BH', 'BY', 'holm', 'bonferroni')
X15_MEASURES = {'ATA-201': {'y': 'continuous', 'x1': 'continuous', 'x2': 'continuous', 'x3': 'continuous', 'const': 'continuous', 'g': 'nominal'},
                'ATA-203': {'code': 'nominal', 'y': 'continuous', 'v': 'continuous'}, 'ATA-204': {'x': 'continuous', 'y': 'continuous'},
                'ATA-205': {'x': 'continuous', 'y': 'continuous'}, 'ATA-206': {'y': 'continuous', 'x': 'continuous', 'z': 'continuous', 'g': 'nominal'}}
# ATA-CONTRACT-1.6.0 (adapter 0.6.0): the same pinned synthetic fixtures (reference/x15/fixtures)
X16 = ('ATA-207','ATA-208','ATA-209')
DATASET_HASHES.update({'ATA-207': DATASET_HASHES['ATA-203'], 'ATA-208': DATASET_HASHES['ATA-204'], 'ATA-209': DATASET_HASHES['ATA-204']})
X15_MEASURES.update({'ATA-207': X15_MEASURES['ATA-203'], 'ATA-208': X15_MEASURES['ATA-204'], 'ATA-209': X15_MEASURES['ATA-204']})
X16_FLEX_RAW = {'ATA-207': {'hist': {'plot_type': 'histogram', 'x': 'v', 'bins': 4}, 'means': {'plot_type': 'means', 'x': 'code', 'y': 'y'},
                            'box': {'plot_type': 'box', 'x': 'code', 'y': 'y'}},
                'ATA-208': {'scatter': {'plot_type': 'scatter', 'x': 'x', 'y': 'y', 'trend': True}}}
X16_OTHER_FLEXPLOT = '0.26.0'   # ATA-208: a flexplot version other than the pinned one must be refused (engines.FLEXPLOT_VERSION)
# ATA-CONTRACT-1.7.0 (adapter 0.7.0): the 1.5.0 lm fixture (ATA-210, -212, -213) and the genuine archived alpha.3 ATA-108
# result (ATA-211: input bytes = cases/ATA-108/raw/result.json of the accepted alpha.3 pilot archive bdf75a9c)
X17 = ('ATA-210','ATA-211','ATA-212','ATA-213')
DATASET_HASHES.update({'ATA-210': DATASET_HASHES['ATA-204'], 'ATA-211': 'fbe1aeca4294e154333770fed30e6678fadf82e0a061f31f9b0a3e421aa4f957',
                       'ATA-212': DATASET_HASHES['ATA-204'], 'ATA-213': DATASET_HASHES['ATA-204']})
X15_MEASURES.update({'ATA-210': X15_MEASURES['ATA-204'], 'ATA-212': X15_MEASURES['ATA-204'], 'ATA-213': X15_MEASURES['ATA-204']})
X17_RAW = {'plot_type': 'scatter', 'x': 'x', 'y': 'y'}                     # ATA-210: the raw plot saved / reopened
X17_SAVED = [('ata raw', 'raw', True), ('ata fit', 'result', False)]       # ATA-210 A1: (name, mode, favourite) of the stored records
X17_SPLIT = {'target': 'rows', 'modes': ['holdout', 'cv', 'bootstrap'], 'k': 4, 'repeats': 1, 'B': 3, 'seed': 20261208}
X17_BAND_EDITS = ('reviewer_lo_1048', 'hi_below_fit', 'one_bound_missing', 'nan_bound', 'widened_band')
# ATA-CONTRACT-1.8.0 (adapter 0.8.0): byte copies of the acceptance kit's generated fixtures b1_d10.csv (ATA-214) and
# b1_teach_a.csv (ATA-215; project B is derived here: the outcome + 100 in exact decimals)
X18 = ('ATA-214','ATA-215')
DATASET_HASHES.update({'ATA-214': '842195c1c61b9bcc35ae0e454f51f86529cbd6ec4f47d2fb3e4534cda0d72097',
                       'ATA-215': 'dac3f8905d9cf9e30f91879bec6929b75832e490a05864ec755cf3ac6a5c687c'})
X15_MEASURES.update({'ATA-214': {'x': 'continuous', 'g': 'nominal', 'y': 'continuous', 'o': 'ordinal'},
                     'ATA-215': {'x1': 'continuous', 'x2': 'continuous', 'c': 'continuous', 'h': 'nominal', 'y': 'continuous'}})
X18_CLM_GRID = [-1.0, 0.5]
X18_TEACH_MODEL = {'outcome': 'y', 'terms': [['x1', 'x2']], 'family': 'gaussian'}
X18_ADVERSE = {'held_c_nan': {'held': {'c': 'nan'}}, 'held_c_inf': {'held': {'c': 'inf'}}, 'held_c_minus_inf': {'held': {'c': '-inf'}},
               'held_c_true': {'held': {'c': True}}, 'held_c_none': {'held': {'c': None}}, 'held_c_text': {'held': {'c': '1.5'}},
               'held_h_unknown': {'held': {'h': 'zz'}}, 'conf_0': {'conf': 0.0}, 'conf_1': {'conf': 1.0}, 'conf_1.5': {'conf': 1.5},
               'conf_nan': {'conf': 'nan'}, 'conf_true': {'conf': True}, 'mode_unknown': {'moderator_values': 'bogus'},
               'backend_unknown': {'backend': 'bogus'}, 'format_unknown': {'fmt': 'bogus'}, 'x_unknown': {'x': 'nope'},
               'x_equals_group': {'group': 'x1'}}
X18_VALID = {'defaults': {}, 'held_numeric_and_category': {'held': {'c': 1.5, 'h': 'q'}}, 'conf_0.9': {'conf': 0.9},
             'quantiles': {'moderator_values': 'quantiles'}, 'base_svg': {'backend': 'base', 'fmt': 'svg'}}
X18_MESSAGES = [["Levene's test found no unequal variance", 'assumption'], ['No convergence problems', 'unstable'],
                ['no evidence of heteroscedasticity (Breusch-Pagan p = 0.6)', 'assumption'],
                ['Complete separation was not detected', 'unstable'], ['The fit is not singular', 'unstable'],
                ["Levene's test: p = 0.43", 'assumption'], ['Sphericity (Mauchly) could not be computed for: w', 'assumption'],
                ["Levene's test", 'assumption'], ['The model did not converge.', 'unstable'],
                ['Separation detected (infinite estimates for: x)', 'unstable'], ['Residuals are not normally distributed', 'assumption'],
                ["Levene's test p = 0.012", 'assumption'], ['No convergence problems; boundary (singular) fit', 'unstable']]
X15_LABELS = {'code': {1: 'Same', 2: 'Same', 3: 'Other'}}    # ATA-203: two category codes share one value label (EXT-A4-03)
X15_STYLE = {'dpi': 72, 'width': 4.0, 'height': 3.0}
X15_AMD = {'outcome': 'y', 'candidates': ['x', 'z', 'g'], 'family': 'poisson', 'correction': 'BY', 'strategy': 'combinations',
           'workers': 1, 'max_models': None, 'max_minutes': None}
X15_AMD_COLS = ('idx', 'key', 'formula', 'test_id', 'test_type', 'label', 'status', 'n', 'statistic', 'df1', 'log_p', 'in_family',
                'log_p_adj', 'p_adj', 'family_id', 'family_size', 'adj_method', 'test_method')

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def safe(x):
    # JSON standard: preserve exceptional number type rather than emitting invalid JSON.
    if isinstance(x, float) and not math.isfinite(x):
        return {'exceptional_number': 'nan' if math.isnan(x) else 'positive_infinity' if x>0 else 'negative_infinity'}
    if isinstance(x, dict): return {str(k):safe(v) for k,v in x.items()}
    if isinstance(x,(tuple,list)): return [safe(v) for v in x]
    return x

def dump(p,x): Path(p).write_text(json.dumps(safe(x),indent=2,allow_nan=False,default=lambda x: x.item()),encoding='utf-8')

def setup(case, path):
    from statexplore.core.importers import import_file, CsvOptions
    from statexplore.core.derive import FilterSpec, DerivedSpec
    from statexplore.analysis import mixed, survey
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import validate
    if sha(path)!=DATASET_HASHES[case]: raise ValueError('fixture hash mismatch')
    ds=import_file(path,csv_options=CsvOptions(delimiter=',',encoding='utf-8'))
    roles={}; opts={}; kind=None; spec=None
    if case in ('ATA-001','ATA-003'):
        ds.set_variable_field('Score','measure','continuous'); ds.set_variable_field('Group','measure','nominal')
        if case=='ATA-001':
            ds.add_filter(FilterSpec('Group','in',['Control','Simulation']))
            ds.set_variable_field('Group','reference_level','Control')
            kind='t_welch'; roles={'dependent':['Score'],'group':['Group']}; opts={'alternative':'two.sided','conf':.95}
        else:
            kind='anova_oneway'; roles={'dependent':['Score'],'factors':['Group']}; opts={'adjust':'tukey','conf':.95}
    elif case=='ATA-002':
        for v in ('Post','Pre'): ds.set_variable_field(v,'measure','continuous')
        kind='t_paired'; roles={'first':['Post'],'second':['Pre']}; opts={'alternative':'two.sided','conf':.95}
    elif case=='ATA-004':
        for v in ('Stress','Score'): ds.set_variable_field(v,'measure','continuous')
        kind='cor_pair'; roles={'x':['Stress'],'y':['Score']}; opts={'method':'pearson','conf':.95}
    elif case=='ATA-005':
        for v in ('Age','Stress'): ds.set_variable_field(v,'measure','continuous')
        ds.set_variable_field('Event','measure','binary')
        # Production supports a finite recode, not arbitrary expression syntax. All canonical ages are integer 0..120.
        ages=ds.analysis_column('Age').dropna()
        if not all(float(a).is_integer() and 0<=a<=120 for a in ages): raise ValueError('age recode domain not satisfied')
        ds.add_derived(DerivedSpec('age10','recode',['Age'],{'mapping':[[a,(a-50)/10] for a in range(121)],'keep_other':False}))
        kind='logistic'; roles={'dependent':['Event'],'predictors':['Stress','age10']}; opts={'event':1.0,'interactions':'none','conf':.95}
    elif case in ('ATA-006','ATA-008','ATA-R01'):
        for v in ('Outcome','Time','Stress'): ds.set_variable_field(v,'measure','continuous')
        spec=mixed.MixedSpec(outcome='Outcome',id='ParticipantID',time='Time',predictors=['Stress'],interactions='none',terms=[['Time'],['Stress']],time_type='continuous',random='none' if case=='ATA-008' else 'intercept',residual='independent',cluster=None,method='ML',force_nlme=case=='ATA-006',family='gaussian',estimator='mixed' if case=='ATA-006' else 'gee',gee_corstr='independence')
        kind='mixed'
    elif case=='ATA-007':
        ds.set_variable_field('y','measure','continuous'); ds.set_variable_field('weight','measure','continuous')
        spec=survey.SurveyDesign(weight='weight',psu='psu',strata='stratum',nest=True,lonely_psu='fail')
        kind='survey'
    elif case in X14:
        kind,roles,opts,meas,filt,_=X14[case]; roles={k:list(v) for k,v in roles.items()}; opts=dict(opts)
        for v,m in meas.items(): ds.set_variable_field(v,'measure',m)
        if filt: ds.add_filter(FilterSpec(filt[0],'in',list(filt[1])))
        if case=='ATA-R02': return ds,kind,roles,opts,spec   # validated (and refused) in run_case, where it is recorded
    elif case in DESIGN_CASE:
        from statexplore.design import power
        import csv
        name,_=DESIGN_CASE[case]
        with open(path,newline='',encoding='utf-8') as f: row=[r for r in csv.DictReader(f) if r['case']==name]   # the pinned bytes, checked above
        if len(row)!=1: raise ValueError('design row not unique')
        r=row[0]; spec=power.DesignSpec(design=r['method'],effect=float(r['effect']),alpha=float(r['alpha']),target=float(r['target']),sides=int(r['sides']),ratio=float(r['ratio']),attrition=float(r['attrition'])).validate()
        return ds,'design',roles,opts,spec
    else: raise ValueError('unknown case')
    if kind not in ('mixed','survey'): opts=validate(BY_KEY[kind],ds,roles,opts)
    return ds,kind,roles,opts,spec

def run_case(case,path,out,rscript,rlib):
    import pandas as pd, numpy as np
    from statexplore.analysis import mixed,survey
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis
    from statexplore.analysis.session import RSession
    from statexplore.rbridge.worker import RWorker
    from statexplore.rbridge.locate import WORKER_SCRIPT
    ds,kind,roles,opts,spec=setup(case,path)
    aliases={v.name:v.alias for v in ds.variables.values()}
    dump(out/'environment.json',{'python':sys.version,'pandas':pd.__version__,'numpy':np.__version__,'platform':platform.platform(),'frozen':bool(getattr(sys,'frozen',False)),'rscript_sha256':sha(rscript),'worker_script_sha256':sha(WORKER_SCRIPT),'rscript':str(rscript),'rlib':str(rlib),'source_module':__import__('statexplore').__file__, 'app_version':__import__('statexplore').__version__, 'executable_sha256':sha(sys.executable) if getattr(sys,'frozen',False) else None})
    if case in DESIGN_CASE:   # Research Design (B-02): no dataset analysis and no R; the engine report is the result
        from dataclasses import asdict
        from statexplore.design import power
        n=DESIGN_CASE[case][1]
        dump(out/'configuration.json',{'case':case,'dataset_sha256':sha(path),'kind':kind,'spec':asdict(spec),'planned_n':n})
        dump(out/'design_report.json',power.report(spec,n)); dump(out/'worker_status.json',{'status':'COMPLETED'}); return
    dump(out/'configuration.json',{'case':case,'dataset_sha256':sha(path),'kind':kind,'roles':roles,'options':opts,'spec':spec.to_dict() if spec else None,'aliases':aliases,'metadata':[v.to_dict() for v in ds.variables.values()],'filters':[f.to_dict() for f in ds.filters],'derived':[s.to_dict() for s in ds.derived.values()]})
    class CaptureSession(RSession):
        def run(self,*a,**k):
            result,raw=super().run(*a,**k)
            dump(out/'native_r_response.json',raw)
            return result,raw
    if case=='ATA-R01':
        # the production validation boundary decides; only if it accepts does the request go on to R (and the controller
        # then fails the case: an unsupported request must never be fitted)
        try:
            mixed.validate(ds,spec)
        except mixed.MixedInputError as e:
            dump(out/'refusal.json',{'refused':True,'type':type(e).__name__,'message':str(e),'r_started':False})
            dump(out/'worker_status.json',{'status':'REFUSED'}); return
    if case=='ATA-R02':   # ATA-CONTRACT-1.4 refusal: the Analysis Builder validation boundary (framework.validate)
        from statexplore.analysis.framework import validate, AnalysisInputError
        try:
            opts=validate(BY_KEY[kind],ds,roles,opts)
        except AnalysisInputError as e:
            dump(out/'refusal.json',{'refused':True,'type':type(e).__name__,'message':str(e),'r_started':False})
            dump(out/'worker_status.json',{'status':'REFUSED'}); return
    with RWorker(rscript,extra_env={'STATEXPLORE_R_LIB':str(rlib),'R_LIBS_USER':str(rlib),'R_LIBS_SITE':str(rlib)}) as w:
        sess=CaptureSession(w,out/'session')
        if kind=='mixed': res,art=mixed.run(sess,ds,spec)
        elif kind=='survey': res,art=survey.run(sess,ds,spec,'mean',['y'])
        else: res,art=run_analysis(sess,ds,BY_KEY[kind],roles,opts)
        dump(out/'result.json',res.to_dict()); (out/'executed.R').write_bytes(res.script.encode('utf-8'))
        dump(out/'bound.json',sess.bound)
        for name,content in art.items():
            dest=out/'artifacts'/Path(name).name; dest.parent.mkdir(exist_ok=True); dest.write_bytes(content)
        if res.status.value not in ('ok','warning'): raise RuntimeError('production analysis status '+res.status.value)
        if case in X14:   # application surfaces derived from the result: typed record (W1.01 / W1.06) and report key facts (B-05)
            from statexplore.core.typed_result import typeable, typed_record
            from statexplore.analysis import reporting
            try: typed={'typeable':typeable(res.kind),'record':typed_record(res),'error':None}
            except Exception as e: typed={'typeable':typeable(res.kind),'record':None,'error':f'{type(e).__name__}: {e}'}   # recorded, scored by the contract
            dump(out/'typed.json',typed); dump(out/'key_facts.json',reporting.key_facts(reporting.gather(res)))
        # Read-only capture AFTER production result serialization. No statistical refit and no expected values.
        frame='sx_dd[sx_keep, , drop=FALSE]' if case=='ATA-007' else 'sx_d'
        idvars=X14[case][5] if case in X14 else ['ParticipantID','Time'] if case in ('ATA-006','ATA-008','ATA-R01') else ['id'] if case=='ATA-007' else ['ID']
        pairs=', '.join(f'{name}=as.character(sx_raw[ata_ix, "{aliases[name]}"])' for name in idvars)
        extras=''
        if case=='ATA-001': extras=f', group=as.character(ata_d[["{aliases["Group"]}"]])'
        if case=='ATA-005': extras=f', age10=as.numeric(ata_d[["{aliases["age10"]}"]]), event=as.integer(ata_d$sx_event)'
        native='NULL'
        if case=='ATA-005': native='list(class=class(sx_fit), nobs=stats::nobs(sx_fit), rows=rownames(stats::model.frame(sx_fit)), family=sx_fit$family$family, link=sx_fit$family$link, converged=sx_fit$converged, epsilon=sx_fit$control$epsilon, maxit=sx_fit$control$maxit, iter=sx_fit$iter, vcov=unname(as.matrix(stats::vcov(sx_fit))), vcov_names=colnames(stats::vcov(sx_fit)))'
        if case=='ATA-006': native='list(class=class(sx_fit), nobs=stats::nobs(sx_fit), rows=rownames(sx_fit$groups), method=sx_fit$method, groups=names(sx_fit$modelStruct$reStruct), vcov=unname(as.matrix(stats::vcov(sx_fit))), vcov_names=colnames(stats::vcov(sx_fit)))'
        if case=='ATA-007': native='list(class=class(sx_sub), nobs=nrow(sx_sub$variables), rows=rownames(sx_sub$variables))'
        if case=='ATA-008': native='list(class=class(sx_fit), nobs=stats::nobs(sx_fit), rows=rownames(stats::model.frame(sx_fit)), coef=as.numeric(stats::coef(sx_fit)), coef_names=names(stats::coef(sx_fit)), covariance=as.matrix(sx_fit$geese$vbeta), naive=as.matrix(sx_fit$geese$vbeta.naiv), scale=as.numeric(sx_fit$geese$gamma), qic=as.list(geepack::QIC(sx_fit)), error=sx_fit$geese$error, scale_fix=sx_fit$geese$model$scale.fix, corstr=sx_fit$geese$model$corstr, epsilon=sx_fit$geese$control$epsilon, maxit=sx_fit$geese$control$maxit, call=paste(deparse(sx_fit$call),collapse=" "))'
        probe=f'''ata_d <- {frame}\nata_ix <- match(rownames(ata_d), rownames(sx_raw))\nstopifnot(!anyNA(ata_ix), !anyDuplicated(ata_ix))\nsx_result <- list(row_index=as.integer(ata_ix), identities=list({pairs}){extras}, native={native})\n'''
        (out/'capture.R').write_text(probe,encoding='utf-8'); cap=w.run(probe,timeout=60)
        dump(out/'capture.json',cap.result); dump(out/'capture_versions.json',cap.versions); dump(out/'r_log.json',{'stderr_tail':w.stderr_tail,'capture_warnings':cap.warnings})
    dump(out/'worker_status.json',{'status':'COMPLETED'})

def _x15_import(case, path):
    from statexplore.core.importers import import_file, CsvOptions
    if sha(path)!=DATASET_HASHES[case]: raise ValueError('fixture hash mismatch')
    ds=import_file(path,csv_options=CsvOptions(delimiter=',',encoding='utf-8'))
    for v,m in X15_MEASURES.get(case,{}).items(): ds.set_variable_field(v,'measure',m)
    if case in ('ATA-203','ATA-207'):
        for v,labels in X15_LABELS.items(): ds.var(v).value_labels=dict(labels)
    return ds

def _payload_record(p):
    """The payload as the application holds it: its summary (to_dict) and every layer's rows (the numbers drawn)."""
    return {**p.to_dict(),'layer_rows':{ly.id:ly.rows for ly in p.layers}}

def _x15_render(w, p, s, name, out, rec):
    from statexplore.viz import render as R
    for eng in ('ggplot2','base'):
        o=R.render(w,p,s,eng,out/f'render_{eng}_{name}')
        dump(out/f'drawn_{eng}_{name}.json',o['drawn'])
        rec[f'{eng}/{name}']={'engine':eng,'file':o['file'].relative_to(out).as_posix(),'versions':o['versions'],'warnings':o['warnings'],
                              'app_verify_layers':R.verify_layers(p,s,o['drawn']),'payload_id':p.payload_id}

def _verdict(v):
    return {'status':v.status,'ok':v.ok,'problems':list(v.problems),'checked':list(v.checked),'text':v.text()}

def run_x15(case,path,out,rscript,rlib):
    """ATA-CONTRACT-1.5.0: execute the production code paths of the C+D workflows on the pinned synthetic fixture and
    write what they returned. No expected value enters this process."""
    import copy, csv
    import pandas as pd, numpy as np
    from statexplore.rbridge.worker import RWorker
    from statexplore.rbridge.locate import WORKER_SCRIPT
    from statexplore.analysis.session import RSession
    dump(out/'environment.json',{'python':sys.version,'pandas':pd.__version__,'numpy':np.__version__,'platform':platform.platform(),'frozen':bool(getattr(sys,'frozen',False)),'rscript_sha256':sha(rscript),'worker_script_sha256':sha(WORKER_SCRIPT),'rscript':str(rscript),'rlib':str(rlib),'source_module':__import__('statexplore').__file__, 'app_version':__import__('statexplore').__version__, 'executable_sha256':sha(sys.executable) if getattr(sys,'frozen',False) else None})
    ext={'STATEXPLORE_R_LIB':str(rlib),'R_LIBS_USER':str(rlib),'R_LIBS_SITE':str(rlib)}
    cfg={'case':case,'dataset_sha256':sha(path),'measures':X15_MEASURES.get(case,{})}
    if case=='ATA-202':   # Guided Analysis Assistant: no data, no R
        if sha(path)!=DATASET_HASHES[case]: raise ValueError('fixture hash mismatch')
        from statexplore.analysis import assistant as AS
        from statexplore.core.registry import REGISTRY_VERSION
        dump(out/'configuration.json',{**cfg,'kind':'assistant'})
        with open(path,newline='',encoding='utf-8') as f: paths=[(r['path_id'],json.loads(r['answers_json'])) for r in csv.DictReader(f)]
        recs=[]
        for pid,a in paths:
            adv=AS.recommend(a)
            recs.append({'path_id':pid,'answers':a,'status':adv.status,'reason':adv.reason,'recommended':[r.target.as_dict() for r in adv.recommendations],
                         'alternatives':[[x.target.as_dict() for x in r.alternatives] for r in adv.recommendations],
                         'eligibility_problems':AS.eligibility_problems(a,adv),'record_ruleset':AS.record(a,adv)['ruleset_version']})
        leaves=list(AS.iter_leaves()); bad=[]; counts={}
        for lf in leaves:
            adv=AS.recommend(lf); counts[adv.status]=counts.get(adv.status,0)+1
            pr=AS.eligibility_problems(lf,adv)
            if pr: bad.append({'answers':lf,'problems':pr})
        dump(out/'assistant.json',{'ruleset_version':AS.RULESET_VERSION,'registry_version':REGISTRY_VERSION,'paths':recs,'leaves':len(leaves),
                                   'leaf_status_counts':counts,'leaves_with_problems':len(bad),'problem_examples':bad[:20]})
        dump(out/'worker_status.json',{'status':'COMPLETED'}); return
    ds=_x15_import(case,path)
    with RWorker(rscript,extra_env=ext) as w:
        if case=='ATA-201':   # screening family under every adjustment; refusal of duplicated / inconsistent records
            from statexplore.analysis import screening as SC
            dump(out/'configuration.json',{**cfg,'kind':'screening','spec':X15_SCREEN,'adjust':list(X15_ADJUST)})
            recs={}
            for m in X15_ADJUST:
                spec=SC.ScreeningSpec(**copy.deepcopy(X15_SCREEN),adjust=m)
                res,_=SC.run(RSession(w,out/f'session_{m}'),ds,spec)
                dump(out/f'screening_{m}.json',res.to_dict()); (out/f'executed_{m}.R').write_bytes(res.script.encode('utf-8'))
                recs[m]=(spec,res)
            spec,res=recs['BH']; rec=res.values.get('screening') or {}
            cols=('key','n','n_missing','effect_name','effect','ci_low','ci_high','ci_method','statistic_name','statistic','df1','df2','log_p','diagnostics','failure')
            rows=[{c:h.get(c) for c in cols} for h in rec.get('hypotheses',[]) if h.get('status')!='refused']
            out_ref={}
            try:
                SC.finalize(ds,spec,SC.plan(ds,spec),rows+[copy.deepcopy(rows[0])],provenance=res.values.get('analysis_provenance'))
                out_ref['duplicate_row']={'refused':False}
            except SC.ScreeningError as e: out_ref['duplicate_row']={'refused':True,'type':type(e).__name__,'message':str(e)}
            tam=copy.deepcopy(rec); tam['hypotheses'].append(copy.deepcopy(tam['hypotheses'][0]))
            out_ref['stored_record_problems']=SC.validate_record(rec)
            out_ref['duplicate_record_problems']=SC.validate_record(tam)
            t2=copy.deepcopy(res); t2.values['screening']=tam
            try: SC.transfer_payload(t2,['x1']); out_ref['duplicate_record_transfer']={'refused':False}
            except SC.ScreeningError as e: out_ref['duplicate_record_transfer']={'refused':True,'type':type(e).__name__,'message':str(e)}
            dump(out/'screening_refusals.json',out_ref)
        elif case=='ATA-203':   # Studio raw payloads, actual ggplot2 / base drawings, export, consent refusal
            from statexplore.viz import payload as P, style as S, export as X, render as R
            dump(out/'configuration.json',{**cfg,'kind':'studio_raw','labels':{k:{str(a):b for a,b in v.items()} for k,v in X15_LABELS.items()},'style':X15_STYLE,
                                           'payloads':{'means':{'plot_type':'means','x':'code','y':'y'},'hist':{'plot_type':'histogram','x':'v','bins':4}}})
            pm=P.raw_payload(ds,P.RawSpec('means',x='code',y='y')); ph=P.raw_payload(ds,P.RawSpec('histogram',x='v',bins=4))
            s=S.effective(plot=dict(X15_STYLE)); ren={}
            for p,name in ((pm,'means'),(ph,'hist')):
                dump(out/f'payload_{name}.json',_payload_record(p)); (out/f'plot_data_{name}.csv').write_bytes(R.csv_bytes(p))
                _x15_render(w,p,s,name,out,ren)
            # identity: a fresh import gives the same payload id; one changed y value gives another
            again=P.raw_payload(_x15_import(case,path),P.RawSpec('means',x='code',y='y')).payload_id
            raw=path.read_bytes().split(b'\n'); f=raw[1].split(b','); f[2]=(b'%.3f'%(float(f[2])+0.001)); raw[1]=b','.join(f)
            (out/'identity').mkdir(); (out/'identity/changed_y.csv').write_bytes(b'\n'.join(raw))
            from statexplore.core.importers import import_file, CsvOptions
            dch=import_file(out/'identity/changed_y.csv',csv_options=CsvOptions(delimiter=',',encoding='utf-8'))
            for v,m in X15_MEASURES[case].items(): dch.set_variable_field(v,'measure',m)
            for v,labels in X15_LABELS.items(): dch.var(v).value_labels=dict(labels)
            changed=P.raw_payload(dch,P.RawSpec('means',x='code',y='y')).payload_id
            ren['identity']={'means':pm.payload_id,'means_fresh_import':again,'means_one_value_changed':changed}
            dump(out/'render.json',ren)
            ref=out/'export_refused'; ref.mkdir()
            try: X.export(w,pm,s,'ggplot2',ref,'png',include_data=True,consent=False); cons={'refused':False}
            except PermissionError as e: cons={'refused':True,'type':type(e).__name__,'message':str(e)}
            cons['written']=sorted(p.relative_to(ref).as_posix() for p in ref.rglob('*'))
            dump(out/'consent.json',cons)
            dest=out/'export'; dest.mkdir()
            ex=X.export(w,pm,s,'ggplot2',dest,'png',include_data=True,consent=True)
            dump(out/'export.json',{'folder':Path(ex['folder']).relative_to(out).as_posix(),'manifest':ex['manifest'],'problems':ex['problems']})
        elif case in ('ATA-204','ATA-205'):   # stored lm result -> fitted payloads (204) / binding verdicts (205)
            from statexplore.analysis.builders import BY_KEY
            from statexplore.analysis.framework import run_analysis
            roles={'dependent':['y'],'predictors':['x']}
            dump(out/'configuration.json',{**cfg,'kind':'lm','roles':roles,'options':{}})
            sess=RSession(w,out/'session'); res,_=run_analysis(sess,ds,BY_KEY['lm'],roles,{})
            dump(out/'result.json',res.to_dict()); (out/'executed.R').write_bytes(res.script.encode('utf-8')); dump(out/'bound.json',sess.bound)
            if res.status.value not in ('ok','warning'): raise RuntimeError('production analysis status '+res.status.value)
            from statexplore.viz import payload as P, style as S, render as R
            if case=='ATA-204':
                pays=P.fitted_payloads(res); s=S.effective(plot=dict(X15_STYLE)); ren={}
                dump(out/'payloads.json',[_payload_record(p) for p in pays])
                band=[p for p in pays if p.plot_type=='fitted_line_band']
                if len(band)!=1: raise RuntimeError(f'{len(band)} fitted line-band payloads')
                (out/'plot_data_band.csv').write_bytes(R.csv_bytes(band[0]))
                _x15_render(w,band[0],s,'band',out,ren); dump(out/'render.json',ren)
            else:
                from statexplore.core import binding as B
                from statexplore.core.importers import import_file, CsvOptions
                b=B.result_binding(res); v={}
                v['verified']=_verdict(B.verify_result(res,binding=b,dataset=ds))
                t1=copy.deepcopy(res); t1.values['plot_data']['binding']['rows']='0'*64
                v['tampered_plot_rows']=_verdict(B.verify_result(t1,binding=b,dataset=ds))
                b2=dict(b); b2['n_used']=(b2.get('n_used') or 0)-1
                v['tampered_binding']=_verdict(B.verify_result(res,binding=b2,dataset=ds))
                t3=copy.deepcopy(res); t3.values['analysis_provenance']['identity_schema']=3
                v['historical_identity_schema']=_verdict(B.verify_result(t3))
                raw=path.read_bytes().split(b'\n'); f=raw[1].split(b','); f[2]=(b'%.3f'%(float(f[2])+0.001)); raw[1]=b','.join(f)
                (out/'changed').mkdir(); (out/'changed/changed_y.csv').write_bytes(b'\n'.join(raw))
                dch=import_file(out/'changed/changed_y.csv',csv_options=CsvOptions(delimiter=',',encoding='utf-8'))
                for vv,m in X15_MEASURES[case].items(): dch.set_variable_field(vv,'measure',m)
                v['changed_data']=_verdict(B.verify_result(res,dataset=dch))
                try: P.fitted_payloads(t1); v['studio_tampered']={'refused':False}
                except P.PayloadError as e: v['studio_tampered']={'refused':True,'type':type(e).__name__,'message':str(e)}
                v['binding']=b
                dump(out/'binding.json',v)
        elif case=='ATA-206':   # AMD Poisson family search, Benjamini-Yekutieli families
            from statexplore.discovery import engine as E
            from statexplore.discovery.space import SearchSettings
            dump(out/'configuration.json',{**cfg,'kind':'discovery','settings':X15_AMD})
            run=E.create_run(ds,SearchSettings(**X15_AMD)); E.execute(run,ds,rscript=str(rscript),workdir=out/'amd')
            tf=E.tests_frame(run)
            rows=[{c:(None if (isinstance(x,float) and x!=x) else (x.item() if hasattr(x,'item') else x)) for c,x in zip(X15_AMD_COLS,vals)} for vals in zip(*(tf[c].tolist() for c in X15_AMD_COLS))]
            dump(out/'amd.json',{'run_id':run.id,'status':run.status,'family':run.family,'settings':run.settings.to_dict(),'engine':run.engine,'tests':rows,'headline':E.headline(run)})
        else: raise ValueError('unknown case')
    dump(out/'worker_status.json',{'status':'COMPLETED'})

def _render_versions(w):
    """{package: installed version or False} exactly as the Studio page reads it (its worker 'versions' request)."""
    res=w.request('versions',{'packages':['ggplot2','flexplot']}).result
    pk=(res or {}).get('packages') or {}
    return {k:(str(v) if v is not None else False) for k,v in pk.items()}

def run_x16(case,path,out,rscript,rlib):
    """ATA-CONTRACT-1.6.0: flexplot raw routes drawn by the bundled flexplot (ATA-207 / -208), the controlled refusal of
    flexplot for fitted payloads and for another flexplot version (ATA-208), strict binding verdicts (ATA-209). Writes
    what the production code returned; no expected value enters this process."""
    import copy
    import pandas as pd, numpy as np
    from statexplore.rbridge.worker import RWorker
    from statexplore.rbridge.locate import WORKER_SCRIPT
    from statexplore.analysis.session import RSession
    dump(out/'environment.json',{'python':sys.version,'pandas':pd.__version__,'numpy':np.__version__,'platform':platform.platform(),'frozen':bool(getattr(sys,'frozen',False)),'rscript_sha256':sha(rscript),'worker_script_sha256':sha(WORKER_SCRIPT),'rscript':str(rscript),'rlib':str(rlib),'source_module':__import__('statexplore').__file__, 'app_version':__import__('statexplore').__version__, 'executable_sha256':sha(sys.executable) if getattr(sys,'frozen',False) else None})
    ext={'STATEXPLORE_R_LIB':str(rlib),'R_LIBS_USER':str(rlib),'R_LIBS_SITE':str(rlib)}
    cfg={'case':case,'dataset_sha256':sha(path),'measures':X15_MEASURES.get(case,{})}
    ds=_x15_import(case,path)
    from statexplore.viz import payload as P, style as S, render as R, engines as E
    with RWorker(rscript,extra_env=ext) as w:
        res=None
        if case in ('ATA-208','ATA-209'):   # the stored lm result (fitted payloads / binding)
            from statexplore.analysis.builders import BY_KEY
            from statexplore.analysis.framework import run_analysis
            sess=RSession(w,out/'session'); res,_=run_analysis(sess,ds,BY_KEY['lm'],{'dependent':['y'],'predictors':['x']},{})
            dump(out/'result.json',res.to_dict()); (out/'executed.R').write_bytes(res.script.encode('utf-8'))
            if res.status.value not in ('ok','warning'): raise RuntimeError('production analysis status '+res.status.value)
        if case in X16_FLEX_RAW:
            dump(out/'configuration.json',{**cfg,'kind':'studio_flexplot','style':X15_STYLE,'payloads':X16_FLEX_RAW[case],
                                           **({'labels':{k:{str(a):b for a,b in v.items()} for k,v in X15_LABELS.items()}} if case=='ATA-207' else {}),
                                           **({'roles':{'dependent':['y'],'predictors':['x']},'options':{},'other_flexplot':X16_OTHER_FLEXPLOT} if case=='ATA-208' else {})})
            avail=_render_versions(w); s=S.effective(plot=dict(X15_STYLE)); ren={'available':avail}
            for name,spec in X16_FLEX_RAW[case].items():
                p=P.raw_payload(ds,P.RawSpec(**spec))
                dump(out/f'payload_{name}.json',_payload_record(p))
                try: ch=E.resolve(p,'flexplot',avail); choice={'engine':ch.engine,'reason':ch.reason}
                except ValueError as e: choice={'refused':True,'message':str(e)}
                rec={'choice':choice,'payload_id':p.payload_id}
                if choice.get('engine')=='flexplot':
                    o=R.render(w,p,s,'flexplot',out/f'render_flexplot_{name}')
                    dump(out/f'drawn_flexplot_{name}.json',o['drawn'])
                    (out/f'flex_data_{name}.csv').write_bytes((out/f'render_flexplot_{name}'/'flexplot_data.csv').read_bytes())   # the file flexplot read
                    rec.update(file=o['file'].relative_to(out).as_posix(),versions=o['versions'],warnings=o['warnings'],
                               app_verify_flexplot=R.verify_flexplot(p,s,o['drawn']))
                ren[name]=rec
            if case=='ATA-208':   # flexplot is refused for every fitted payload of the stored result, and for another version
                fit={}
                for p in P.fitted_payloads(res):
                    try: ch=E.resolve(p,'flexplot',avail); r1={'refused':False,'engine':ch.engine}
                    except ValueError as e: r1={'refused':True,'message':str(e)}
                    try: r1['ggplot2']=E.resolve(p,'ggplot2',avail).engine
                    except ValueError as e: r1['ggplot2']='refused: '+str(e)
                    fit.setdefault(p.plot_type,[]).append(r1)
                ren['fitted']=fit
                p=P.raw_payload(ds,P.RawSpec(**X16_FLEX_RAW[case]['scatter']))
                try: ch=E.resolve(p,'flexplot',{**avail,'flexplot':X16_OTHER_FLEXPLOT}); ren['other_version']={'refused':False,'engine':ch.engine}
                except ValueError as e: ren['other_version']={'refused':True,'message':str(e)}
            dump(out/'render.json',ren)
        elif case=='ATA-209':   # strict binding: a present, exact script fingerprint and complete binding (EXT-A4-07 reopened)
            from statexplore.core import binding as B
            dump(out/'configuration.json',{**cfg,'kind':'lm','roles':{'dependent':['y'],'predictors':['x']},'options':{}})
            v={}
            b=B.result_binding(res); v['binding']=b
            v['verified']=_verdict(B.verify_result(res,binding=b,dataset=ds))
            t_none=copy.deepcopy(res); t_none.values['analysis_provenance']['script_sha256']=None
            v['missing_script_hash']=_verdict(B.verify_result(t_none,dataset=ds))
            v['missing_script_hash_with_binding']=_verdict(B.verify_result(t_none,binding=B.result_binding(t_none),dataset=ds))
            t_del=copy.deepcopy(res); t_del.values['analysis_provenance'].pop('script_sha256',None)
            v['absent_script_hash']=_verdict(B.verify_result(t_del,dataset=ds))
            t_empty=copy.deepcopy(res); t_empty.values['analysis_provenance']['script_sha256']=''
            v['empty_script_hash']=_verdict(B.verify_result(t_empty,dataset=ds))
            t_scr=copy.deepcopy(res); t_scr.script=t_scr.script+'\n# edited after the fit\n'
            v['changed_script']=_verdict(B.verify_result(t_scr,dataset=ds))
            t_hash=copy.deepcopy(res); t_hash.values['analysis_provenance']['script_sha256']='0'*64
            v['changed_script_hash']=_verdict(B.verify_result(t_hash,dataset=ds))
            b2=dict(b); b2.pop('script_sha256')
            v['incomplete_binding']=_verdict(B.verify_result(res,binding=b2,dataset=ds))
            try: P.fitted_payloads(t_none); v['studio_missing_script']={'refused':False}
            except P.PayloadError as e: v['studio_missing_script']={'refused':True,'type':type(e).__name__,'message':str(e)}
            # the historical-looking result still loads and displays: a serialization round trip keeps it unchanged
            from statexplore.core.schema import AnalysisResult
            back=AnalysisResult.from_dict(json.loads(json.dumps(t_none.to_dict(),default=str)))
            v['missing_script_loads']={'loaded':back.to_dict()==json.loads(json.dumps(t_none.to_dict(),default=str)),
                                       'status':_verdict(B.verify_result(back,dataset=ds))['status']}
            dump(out/'binding.json',v)
        else: raise ValueError('unknown case')
    dump(out/'worker_status.json',{'status':'COMPLETED'})

def _env(rscript,rlib):
    import pandas as pd, numpy as np
    from statexplore.rbridge.locate import WORKER_SCRIPT
    return {'python':sys.version,'pandas':pd.__version__,'numpy':np.__version__,'platform':platform.platform(),'frozen':bool(getattr(sys,'frozen',False)),'rscript_sha256':sha(rscript),'worker_script_sha256':sha(WORKER_SCRIPT),'rscript':str(rscript),'rlib':str(rlib),'source_module':__import__('statexplore').__file__, 'app_version':__import__('statexplore').__version__, 'executable_sha256':sha(sys.executable) if getattr(sys,'frozen',False) else None}

def _err(fn):
    try: fn(); return None
    except Exception as e: return {'type':type(e).__name__,'message':str(e)[:400]}

def _band_edit(g,k):
    if k=='reviewer_lo_1048': g['lo'][0]=1048.38621272
    elif k=='hi_below_fit': g['hi'][5]=g['fit'][5]-0.1
    elif k=='one_bound_missing': g['lo'][2]=None
    elif k=='nan_bound': g['hi'][2]=float('nan')
    elif k=='widened_band': g['lo'][3]=g['lo'][3]-0.5; g['hi'][3]=g['hi'][3]+0.5
    else: raise ValueError('unknown edit '+k)

def _band_record(res):
    """What the production code says about the fitted line / band of a stored result: verification, withheld reason,
    the line / band payload (layers and rows) and the Plots-window panel."""
    from statexplore.analysis import plots as std
    from statexplore.viz import payload as P
    from statexplore.viz.binding import verify_result
    bad,done=verify_result(res)
    rec={'problems':list(bad),'checked':list(done),'band_withheld':std.band_withheld(res)}
    try:
        lb=[p for p in P.fitted_payloads(res) if p.plot_type=='fitted_line_band']
        rec['line_band']=[{'layers':[ly.id for ly in p.layers],'rows':{ly.id:ly.rows for ly in p.layers},'notes':list(p.notes),'interval':p.interval,'check':P.check(p),'payload_id':p.payload_id} for p in lb]
    except Exception as e: rec['studio']={'refused':True,'type':type(e).__name__,'message':str(e)[:400]}
    return rec

def run_x17(case,path,out,rscript,rlib):
    """ATA-CONTRACT-1.7.0: the alpha.7 corrections through the production code paths (no GUI; the A3 route of ATA-210 is
    worker/gui_worker.py). Writes what the production code returned; no expected value enters this process."""
    import copy
    if sha(path)!=DATASET_HASHES[case]: raise ValueError('fixture hash mismatch')
    dump(out/'environment.json',_env(rscript,rlib))
    cfg={'case':case,'dataset_sha256':sha(path),'measures':X15_MEASURES.get(case,{})}
    if case=='ATA-211':   # EXT-A3-03: the genuine historical robust result without stored covariance
        from statexplore.core.schema import AnalysisResult
        dump(out/'configuration.json',{**cfg,'kind':'historical_band','edits':list(X17_BAND_EDITS)})
        d=json.loads(Path(path).read_bytes())
        res=AnalysisResult.from_dict(copy.deepcopy(d))
        rec={'genuine':_band_record(res),'tables_unchanged':res.to_dict()['tables']==d['tables'],'edits':{},'inputs':{}}
        for k in X17_BAND_EDITS:
            m=copy.deepcopy(d); _band_edit(m['values']['plot_data']['grid'],k)
            rec['inputs'][k]=m['values']['plot_data']['grid']
            rec['edits'][k]=_band_record(AnalysisResult.from_dict(m))
        f=copy.deepcopy(d); g=f['values']['plot_data']['grid']   # a fully consistent forgery: cannot be refused, must not be drawn
        g['se_link'][3]*=2; g['lo'][3]=g['eta'][3]-g['quantile']*g['se_link'][3]; g['hi'][3]=g['eta'][3]+g['quantile']*g['se_link'][3]
        rec['forged']=_band_record(AnalysisResult.from_dict(f))
        dump(out/'band.json',rec)
    elif case=='ATA-212':   # EXT-A4-21: partition identities, legacy helper and verifier
        import pandas as pd
        from statexplore.discovery import partition as PV, validate as V
        dump(out/'configuration.json',{**cfg,'kind':'partition','split':X17_SPLIT})
        n=len(pd.read_csv(path))
        u=pd.DataFrame({'row_id':list(range(1,n+1)),'participant':[str(i) for i in range(1,n+1)],'cluster':''})
        vc=V.ValidationConfig(**X17_SPLIT); splits=V.make_splits(u,vc)
        units=[{'row_id':int(r),'participant':p,'cluster':c} for r,p,c in zip(u.row_id,u.participant,u.cluster)]
        man=V.manifest_records(u,splits); draws=V.draw_records(V.make_draws(u,vc)); c=vc.to_dict()
        ids=lambda probs: sorted({q[1:q.index(']')] for q in probs})
        chk=lambda fs: sorted({f.check for f in fs})
        rec={'n':n,'manifest':man,'splits':[{'id':sp['id'],'mode':sp['mode'],'folds':{str(k):v for k,v in sp['folds'].items()}} for sp in splits],
             'valid':{'helper':{sp['id']:V.check_split(u,sp,'rows',k=vc.k) for sp in splits},'manifest':chk(PV.verify_manifest(units,man,c)),'draws':chk(PV.verify_draws(units,draws,c))},
             'adverse':{},'inputs':{}}
        ho=next(sp for sp in splits if sp['id']=='holdout'); cv=next(sp for sp in splits if sp['id']=='cv1'); r0=1
        def helper(name,folds,**kw):
            rec['inputs'][name]={'split':(kw.pop('split',None) or ho)['id'],'folds':{str(k):v for k,v in folds.items()}}
            sp=dict(ho if rec['inputs'][name]['split']=='holdout' else cv,folds=folds)
            rec['adverse'][name]=ids(V.check_split(u,sp,'rows',**kw))
        helper('helper.extra_rows',{**ho['folds'],n+9999:1},k=vc.k)
        f=dict(ho['folds']); del f[6]; helper('helper.missing_rows',f,k=vc.k)
        helper('helper.empty_train',{r:1 for r in ho['folds']})
        helper('helper.empty_test',{r:0 for r in ho['folds']})
        helper('helper.illegal_fold',{**cv['folds'],r0:99},split=cv,k=vc.k)
        i_test=next(i for i,r in enumerate(man) if r['split']=='holdout' and r['fold']==0); i_first=next(i for i,r in enumerate(man) if r['split']=='holdout')
        def verifier(name,i,field,value):
            m=copy.deepcopy(man)
            if value is _ABSENT: m[i].pop(field)
            else: m[i][field]=value
            rec['inputs'][name]={'index':i,'record':m[i]}
            rec['adverse'][name]=chk(PV.verify_manifest(units,m,c))
        verifier('verifier.fold_0.9',i_test,'fold',0.9)
        verifier('verifier.fold_False',i_test,'fold',False)
        verifier('verifier.row_id_1.9',i_first,'row_id',man[i_first]['row_id']+0.9)
        verifier('verifier.row_id_missing',i_first,'row_id',_ABSENT)
        dump(out/'partition.json',rec)
    elif case in ('ATA-210','ATA-213'):
        from statexplore.rbridge.worker import RWorker
        from statexplore.analysis.session import RSession
        from statexplore.analysis.builders import BY_KEY
        import statexplore.analysis.framework as F
        ds=_x15_import(case,path)
        ext={'STATEXPLORE_R_LIB':str(rlib),'R_LIBS_USER':str(rlib),'R_LIBS_SITE':str(rlib)}
        with RWorker(rscript,extra_env=ext) as w:
            sess=RSession(w,out/'session')
            if case=='ATA-213':   # EXT-A3-03 positive: a fresh robust fit stores its covariance; its band is verified and drawn
                dump(out/'configuration.json',{**cfg,'kind':'lm_robust','roles':{'dependent':['y'],'predictors':['x']},'options':{'hc_type':'HC3'}})
                res,_=F.run_analysis(sess,ds,BY_KEY['lm_robust'],{'dependent':['y'],'predictors':['x']},{'hc_type':'HC3'})
                dump(out/'result.json',res.to_dict()); (out/'executed.R').write_bytes(res.script.encode('utf-8'))
                if res.status.value not in ('ok','warning'): raise RuntimeError('production analysis status '+res.status.value)
                from statexplore.core.schema import AnalysisResult
                rec={'fresh':_band_record(res)}
                d=res.to_dict(); g=d['values']['plot_data']['grid']; g['lo'][0]=g['fit'][0]+(g['fit'][0]-g['lo'][0])*0.5
                rec['edited']=_band_record(AnalysisResult.from_dict(d)); rec['edited_input_lo0']=g['lo'][0]
                dump(out/'band.json',rec)
            else:   # ATA-210 A1: persistence of saved / favourite plot records and reopen without refit (EXT-A6-01, D8)
                from statexplore.core.project import Project
                from statexplore.viz import payload as P
                from statexplore.gui.state import AppState
                calls=[]; real=F.run_analysis
                def counted(*a,**k): calls.append(1); return real(*a,**k)
                F.run_analysis=counted
                dump(out/'configuration.json',{**cfg,'kind':'studio_saved','roles':{'dependent':['y'],'predictors':['x']},'options':{},'raw':X17_RAW,'saved':X17_SAVED})
                res,art=F.run_analysis(sess,ds,BY_KEY['lm'],{'dependent':['y'],'predictors':['x']},{})
                dump(out/'result.json',res.to_dict()); (out/'executed.R').write_bytes(res.script.encode('utf-8'))
                if res.status.value not in ('ok','warning'): raise RuntimeError('production analysis status '+res.status.value)
                raw=P.raw_payload(ds,P.RawSpec(**X17_RAW)); fitted=[p.payload_id for p in P.fitted_payloads(res)]
                pr=Project(ds); pr.add_result(res,art)
                recs=[{'schema':1,'name':nm,'mode':mode,'engine':'ggplot2','payload_id':raw.payload_id if mode=='raw' else fitted[0],'favourite':fav,
                       **({'raw_spec':P.RawSpec(**X17_RAW).to_dict()} if mode=='raw' else {'result_id':res.id,'panel':0})} for nm,mode,fav in X17_SAVED]
                pr.settings.setdefault('viz',{})['saved']=copy.deepcopy(recs)
                f=out/'ata210.sxp'; pr.save(f)
                back=Project.open(f); r2=back.results[0]; ds2=back.dataset
                st=AppState(); flags=[]
                st.dirty=False; flags.append((st.dirty,st.plot_metadata_only))
                st.mark_plot_metadata_changed(); flags.append((st.dirty,st.plot_metadata_only))
                st.dirty=True; flags.append((st.dirty,st.plot_metadata_only))
                st.dirty=False; flags.append((st.dirty,st.plot_metadata_only))
                from statexplore.gui import main_window as MW
                rec={'fits':len(calls),'raw_payload_id':raw.payload_id,'raw_rebuilt':P.raw_payload(ds2,P.RawSpec.from_dict(back.settings['viz']['saved'][0]['raw_spec'])).payload_id,
                     'fitted_ids':fitted,'fitted_reopened':[p.payload_id for p in P.fitted_payloads(r2)],'result_equal':r2.to_dict()==res.to_dict(),
                     'saved_written':recs,'saved_reopened':back.settings.get('viz',{}).get('saved'),'d8_flags':flags,'d8_prompt':MW.PLOT_METADATA_ONLY_PROMPT}
                F.run_analysis=real
                dump(out/'studio_saved.json',rec)
    else: raise ValueError('unknown case')
    dump(out/'worker_status.json',{'status':'COMPLETED'})

_ABSENT=object()

def x18_derive_b(data):
    """ATA-215 project B: the input with every outcome (last column, 4 decimals) + 100 exactly (integer arithmetic)."""
    lines=data.decode('ascii').split('\n'); out=[lines[0]]
    for ln in lines[1:]:
        if not ln: out.append(ln); continue
        *head,y=ln.split(','); neg=y.startswith('-'); w,f=y.lstrip('-').split('.')
        k=(-1 if neg else 1)*(int(w)*10000+int(f))+1000000
        out.append(','.join(head+[('-' if k<0 else '')+f'{abs(k)//10000}.{abs(k)%10000:04d}']))
    return '\n'.join(out).encode('ascii')

def x18_projects(path,out):
    """(dataset A, dataset B) of ATA-215 imported from Synthetic_A.csv (the input) / Synthetic_B.csv (derived) in out."""
    from statexplore.core.importers import import_file, CsvOptions
    data=Path(path).read_bytes()
    if hashlib.sha256(data).hexdigest()!=DATASET_HASHES['ATA-215']: raise ValueError('fixture hash mismatch')
    (out/'Synthetic_A.csv').write_bytes(data); (out/'Synthetic_B.csv').write_bytes(x18_derive_b(data))
    dss=[]
    for n in ('Synthetic_A.csv','Synthetic_B.csv'):
        ds=import_file(out/n,csv_options=CsvOptions(delimiter=',',encoding='utf-8'))
        for v,m in X15_MEASURES['ATA-215'].items(): ds.set_variable_field(v,'measure',m)
        dss.append(ds)
    return dss

def x18_teaching_record(res):
    """What the production Teaching Studio drawing returned: plotted predictions, interaction estimate, script names."""
    def tab(name):
        t=next(t for t in res.tables if t.name.startswith(name)); return [dict(zip(t.columns,r)) for r in t.rows]
    return {'engine':res.to_dict().get('engine'),'status':res.status.value,'n_used':res.n_used,
            'predictions':[{k:r[k] for k in ('x1','x2','predicted','ci_low','ci_high')} for r in tab('Plotted predictions')],
            'interaction':tab('Interaction coefficient(s)')[0]['estimate'],
            'names_a':'"Synthetic_A.csv"' in res.script,'names_b':'"Synthetic_B.csv"' in res.script}

def _x18_value(v):
    return {'nan':float('nan'),'inf':float('inf'),'-inf':float('-inf')}.get(v,v) if isinstance(v,str) else v

def run_x18(case,path,out,rscript,rlib):
    """ATA-CONTRACT-1.8.0: the pre-beta corrections through the production code paths (no GUI; the A3 route of ATA-215
    is worker/gui_worker.py). Writes what the production code returned; no expected value enters this process."""
    if sha(path)!=DATASET_HASHES[case]: raise ValueError('fixture hash mismatch')
    dump(out/'environment.json',_env(rscript,rlib))
    cfg={'case':case,'dataset_sha256':sha(path),'measures':X15_MEASURES.get(case,{})}
    from statexplore.rbridge.worker import RWorker
    from statexplore.analysis.session import RSession
    ext={'STATEXPLORE_R_LIB':str(rlib),'R_LIBS_USER':str(rlib),'R_LIBS_SITE':str(rlib)}
    if case=='ATA-214':   # 42A-03: standardized class probabilities, class contrast and slopes on the stored-basis route
        from statexplore.analysis.builders import BY_KEY
        import statexplore.analysis.framework as F
        from statexplore.viz import payload as P, predict as PR
        roles={'dependent':['o'],'predictors':['x','g']}
        dump(out/'configuration.json',{**cfg,'kind':'clm_standardized','roles':roles,'grid':X18_CLM_GRID})
        ds=_x15_import(case,path); xa=ds.var('x').alias
        with RWorker(rscript,extra_env=ext) as w:
            sess=RSession(w,out/'session')
            res,_=F.run_analysis(sess,ds,BY_KEY['ordinal_reg'],roles,{})
            dump(out/'result.json',res.to_dict()); (out/'executed.R').write_bytes(res.script.encode('utf-8'))
            if res.status.value not in ('ok','warning'): raise RuntimeError('production analysis status '+res.status.value)
            o=PR.build(w,res,PR.GridSpec(values=list(X18_CLM_GRID),focal=xa,target='average',contrast=tuple(X18_CLM_GRID)))
            pay=o['payload']
            rec={'average':{'table':o['table'],'contrast':o['contrast'],'marginal':o['marginal'],'title':pay.title,
                            'payload_check':P.check(pay),'effect_problems':P.effect_problems(pay,o['contrast'],o['marginal'])},
                 'pi_refusal':_err(lambda: PR.validate(res,PR.GridSpec(values=[0.0],focal=xa,target='average',interval='prediction')))}
            dump(out/'predictions.json',rec)
    elif case=='ATA-215':   # EXT-A7-03 / -01 / -02: Teaching Studio drawings of A and derived B, input refusals, finder
        from statexplore.analysis import teaching as T, teaching_finder as TF
        from statexplore.analysis.models import ModelSpec
        dump(out/'configuration.json',{**cfg,'kind':'teaching_projects','model':X18_TEACH_MODEL,'adverse':X18_ADVERSE,
                                       'valid':X18_VALID,'messages':X18_MESSAGES})
        da,db=x18_projects(path,out)
        m=ModelSpec('y',[tuple(t) for t in X18_TEACH_MODEL['terms']],'gaussian')
        full=ModelSpec('y',[('x1','x2'),('c',),('h',)],'gaussian')
        rec={}
        with RWorker(rscript,extra_env=ext) as w:
            sess=RSession(w,out/'session')
            for side,ds in (('a',da),('b',db)):
                res,_=T.run(sess,ds,m,T.PlotSpec(x='x1',group='x2'))
                (out/f'executed_{side}.R').write_bytes(res.script.encode('utf-8'))
                rec[side]=x18_teaching_record(res)
        def outcome(kw):
            kw={k:({kk:_x18_value(vv) for kk,vv in v.items()} if k=='held' else _x18_value(v)) for k,v in kw.items()}
            e=_err(lambda: T.validate(da,full,T.PlotSpec(**{'x':'x1','group':'x2',**kw})))
            return e['type'] if e else 'accepted'
        rec['adverse']={k:outcome(kw) for k,kw in X18_ADVERSE.items()}
        rec['valid']={k:outcome(kw) for k,kw in X18_VALID.items()}
        rec['classify']={msg:TF.classify(msg,topic) for msg,topic in X18_MESSAGES}
        dump(out/'teaching.json',rec)
    else: raise ValueError('unknown case')
    dump(out/'worker_status.json',{'status':'COMPLETED'})

def main(argv=None):
    p=argparse.ArgumentParser(); p.add_argument('--case',choices=CASES,required=True); p.add_argument('--dataset',type=Path,required=True); p.add_argument('--out',type=Path,required=True); p.add_argument('--rscript',type=Path,required=True); p.add_argument('--rlib',type=Path,required=True)
    # Windowed exe: sys.stderr is None and Python 3.11's argparse writes the usage message unguarded
    # (AttributeError -> PyInstaller error dialog -> hang). Send it nowhere instead and exit 2.
    if sys.stderr is None: sys.stderr=open(os.devnull,'w')
    try: a=p.parse_args(argv)
    except SystemExit as e: return e.code if isinstance(e.code,int) else 2
    # The frozen QA exe is windowed: an unhandled exception would open a modal dialog and stall until the
    # controller timeout, so every failure path returns an exit code instead (argparse errors return 2 above).
    try: a.out.mkdir(parents=True,exist_ok=False)
    except OSError: return 3  # existing or unwritable output directory: refused, nothing written
    try: (run_x15 if a.case in X15 else run_x16 if a.case in X16 else run_x17 if a.case in X17 else run_x18 if a.case in X18 else run_case)(a.case,a.dataset.resolve(),a.out.resolve(),a.rscript.resolve(),a.rlib.resolve()); return 0
    except Exception as e:
        try: dump(a.out/'worker_status.json',{'status':'ERROR','type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()})
        except Exception: pass
        return 1
if __name__=='__main__': sys.exit(main())
