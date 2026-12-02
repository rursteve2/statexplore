"""Execution-only adapter against accepted alpha.2 source (ATA-001 ... ATA-008, ATA-R01) and the Alpha.3 candidate
(ATA-CONTRACT-1.4 cases ATA-101 ... ATA-114, ATA-R02). No oracle imports.
Run in an isolated subprocess, one case per process, on synthetic fixtures only.
"""
import argparse, hashlib, json, os, platform, sys, traceback, math
from pathlib import Path

CASES = ('ATA-001','ATA-002','ATA-003','ATA-004','ATA-005','ATA-006','ATA-007','ATA-008','ATA-R01',
         'ATA-101','ATA-102','ATA-103','ATA-104','ATA-105','ATA-106','ATA-107','ATA-108','ATA-109','ATA-110','ATA-111',
         'ATA-112','ATA-113','ATA-114','ATA-R02')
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
    try: run_case(a.case,a.dataset.resolve(),a.out.resolve(),a.rscript.resolve(),a.rlib.resolve()); return 0
    except Exception as e:
        try: dump(a.out/'worker_status.json',{'status':'ERROR','type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()})
        except Exception: pass
        return 1
if __name__=='__main__': sys.exit(main())
