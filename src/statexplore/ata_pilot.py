"""Execution-only adapter against accepted alpha.2 source. No oracle imports.
Run in an isolated subprocess, one case per process, on synthetic fixtures only.
"""
import argparse, hashlib, json, os, platform, sys, traceback, math
from pathlib import Path

CASES = ('ATA-001','ATA-002','ATA-003','ATA-004','ATA-005','ATA-006','ATA-007','ATA-008','ATA-R01')
# ATA-R01 (NC12): an unsupported request (GEE with a random intercept) that must be refused before any R process starts

DATASET_HASHES = {'ATA-001': 'd3ea4406a9e23b6c2296cd87b28287b652ec89f0457337ec8157eca579123f0f', 'ATA-002': '77e15168b85d1ab35fac89680c955888079c8200ff8a99bcb4e227da8278c90b', 'ATA-003': 'd3ea4406a9e23b6c2296cd87b28287b652ec89f0457337ec8157eca579123f0f', 'ATA-004': 'd3ea4406a9e23b6c2296cd87b28287b652ec89f0457337ec8157eca579123f0f', 'ATA-005': 'd3ea4406a9e23b6c2296cd87b28287b652ec89f0457337ec8157eca579123f0f', 'ATA-006': 'fcd572af06449f063cb670f7f31a7b637ea16ba0dc21c8ab3ba3906e1935b883', 'ATA-007': 'cc0507437e9319dfbae51005b73f2a9e7ee91228b52b4d377f22583f0d17321b', 'ATA-008': 'fcd572af06449f063cb670f7f31a7b637ea16ba0dc21c8ab3ba3906e1935b883', 'ATA-R01': 'fcd572af06449f063cb670f7f31a7b637ea16ba0dc21c8ab3ba3906e1935b883'}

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
        # Read-only capture AFTER production result serialization. No statistical refit and no expected values.
        frame='sx_dd[sx_keep, , drop=FALSE]' if case=='ATA-007' else 'sx_d'
        idvars=['ParticipantID','Time'] if case in ('ATA-006','ATA-008','ATA-R01') else ['id'] if case=='ATA-007' else ['ID']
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
