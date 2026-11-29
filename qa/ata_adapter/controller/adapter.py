"""Independent controller (source pilot, or frozen QA pilot with --worker-exe). No production code or expected values
cross the worker boundary."""
from pathlib import Path
import argparse,csv,hashlib,json,math,os,sys,subprocess,zipfile,uuid,datetime,shutil,traceback
from decimal import Decimal
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(ROOT/'reference'))
from verify_design import verify, PIN
from compare_frozen_anchors import compare
SRC_PIN='b9c24312434938cf11927f6712e19405172381e62d21a92505f51c74bee94d82'
PORTABLE_PIN='b81784d2571323782aa1a32f5d1920cce49c8d08699f69dfe3e24df6b757380b'
IDS=[f'ATA-{i:03}' for i in range(1,9)]
WORKER_R_PIN='d7fe1f46f05448d93014014778a7df1d0565edabf909f50d54f77f1b494ac5f5' # statexplore/r/worker.R in the pinned source zip (v0.2.1)
LOCK_MEMBER='StatExplore/rlib/packages.lock.json' # accepted R package lock; copy in reference/ is checked against the portable at run time
ENV_KEEP=('SYSTEMROOT','WINDIR','SYSTEMDRIVE','PATH','PATHEXT','COMSPEC','TEMP','TMP','USERPROFILE','HOMEDRIVE','HOMEPATH','APPDATA',
          'LOCALAPPDATA','PROGRAMDATA','PROGRAMFILES','NUMBER_OF_PROCESSORS','PROCESSOR_ARCHITECTURE','OS','USERNAME','COMPUTERNAME')

def sha(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda:f.read(1<<20),b''):h.update(b)
    return h.hexdigest()
def require(b,msg):
    if not b:raise ValueError(msg)
def readcsv(p):
    with Path(p).open(newline='',encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def _unique(pairs):
    keys=[k for k,_ in pairs];require(len(keys)==len(set(keys)),'duplicate JSON object key');return dict(pairs)
def load(p):return json.loads(Path(p).read_text(encoding='utf-8'),object_pairs_hook=_unique,parse_constant=lambda v: (_ for _ in ()).throw(ValueError('nonstandard JSON '+v)))
def lock():return load(ROOT/'reference/Accepted_R_Package_Lock.json')
def dump(p,d):Path(p).write_text(json.dumps(d,indent=2,allow_nan=False),encoding='utf-8')
def rows(r,table):
    ts=[t for t in r['tables'] if t['name']==table];require(len(ts)==1,'missing or duplicate table '+table);t=ts[0]
    require(len(t['columns'])==len(set(t['columns'])),'duplicate columns '+table)
    require(all(len(x)==len(t['columns']) for x in t['rows']),'malformed table '+table)
    return [dict(zip(t['columns'],x)) for x in t['rows']]
def cell(r,t,col,**selector):
    xs=[x for x in rows(r,t) if all(x.get(k)==v for k,v in selector.items())];require(len(xs)==1,f'nonunique selection {t} {selector}')
    require(col in xs[0],f'missing column {t}.{col}');v=xs[0][col];require(type(v) in (int,float) and math.isfinite(v),f'nonfinite/non-numeric {t}.{col}');return v

def extract(c,r):
    # semantic selection, no positional coefficient extraction.
    def one(t,col,**s):return cell(r,t,col,**s)
    if c in IDS[:3]:
        t={'ATA-001':'Welch t-test','ATA-002':'Paired-samples t-test','ATA-003':'ANOVA table'}[c];sel={'effect':'Group'} if c=='ATA-003' else {};p=one(t,'p',**sel);require(0<p<=1,'invalid p');return {'statistic':one(t,'F' if c=='ATA-003' else 't',**sel),'p_value':p,'log10_p':math.log10(p)}
    if c=='ATA-004':return {f'pearson.{i}':one('Pearson correlation',col) for i,col in enumerate(['r','p','ci_low','ci_high'],1)}
    if c=='ATA-005':return {f'binary.coef.{i}':one('Coefficients','B',term=t) for i,t in enumerate(['(Intercept)','Stress','age10'],1)}
    if c=='ATA-006':
        out={f'ri.ml.coef.{i}':one('Fixed effects','estimate',term=t) for i,t in enumerate(['(Intercept)','Time','Stress'],1)}
        out.update({'ri.ml.random.1':one('Random effects (variance components)','variance_or_cov',group='ParticipantID',term='(Intercept)'), 'ri.ml.residual':one('Random effects (variance components)','variance_or_cov',group='Residual',term='(residual)'), 'ri.ml.ll':one('Model fit','logLik')});return out
    if c=='ATA-007':return {'design.df':one('Survey design','design_df'),'mean.1':one('Weighted means','mean',variable='y'),'mean.2':one('Weighted means','se',variable='y')}
    return {} # fixed-scale PF034C is not comparable to the app default-scale configuration

def listify(v):return v if isinstance(v,list) else [v]
def verify_sample(c,cap,roster,dataset):
    ix=listify(cap['row_index']);require(all(type(x)==int for x in ix),'noninteger R row index');require(len(ix)==len(set(ix)),'duplicate R rows')
    expected={int(x['csv_data_row_1based']):json.loads(x['identity_json']) for x in roster};require(set(ix)==set(expected),'wrong analysis membership')
    require(set(cap['identities'])==set(next(iter(expected.values()))),'wrong identity columns')
    for k,values in cap['identities'].items():
        require(listify(values)==[expected[i][k] for i in ix],f'wrong raw identity {k}')
    if c in ('ATA-005','ATA-006','ATA-007','ATA-008'):
        native=cap['native'];require(native['nobs']==len(ix),'native nobs mismatch');nr=listify(native['rows']);require(len(nr)==len(ix) and set(nr)==set(map(str,ix)),'native fit/domain row IDs mismatch')
    if c=='ATA-001':require(listify(cap['group'])==[dataset[i-1]['Group'] for i in ix],'wrong factor mapping')
    if c=='ATA-005':
        require(cap['native']['family']=='binomial' and cap['native']['link']=='logit' and cap['native']['converged'] is True,'incorrect logistic family or convergence')
        require(all(abs(a-(float(dataset[i-1]['Age'])-50)/10)<=1e-14 for i,a in zip(ix,listify(cap['age10']))) and len(listify(cap['age10']))==len(ix),'wrong age10')
        require(listify(cap['event'])==[int(dataset[i-1]['Event']) for i in ix],'wrong binary event')
    if c=='ATA-006':require('lme' in listify(cap['native']['class']) and cap['native']['method']=='ML' and listify(cap['native']['groups'])==['sx_id'],'wrong ML/random-intercept fit')
    return len(ix)

def extra_extract(c,r):
    if c=='ATA-001':
        o={k:cell(r,'Welch t-test',k) for k in ('difference','df','ci_low','ci_high')};o['d']=cell(r,'Effect size','estimate',measure="Cohen's d");return o
    if c=='ATA-002':
        o={k:cell(r,'Paired-samples t-test',k) for k in ('mean_difference','sd_difference','df','ci_low','ci_high')};o['dz']=cell(r,'Effect size','estimate',measure="Cohen's d_z");return o
    if c=='ATA-003':return {k:cell(r,'ANOVA table',k,effect='Group') for k in ('df1','df2','MSE','partial_eta2')}
    if c=='ATA-004':return {k:cell(r,'Pearson correlation',k) for k in ('df','n')}
    if c=='ATA-005':return {k:cell(r,'Model fit',k) for k in ('events','non_events')}
    if c=='ATA-006':return {k:cell(r,'Model fit',k) for k in ('observations','participants')}
    if c=='ATA-007':return {k:cell(r,'Weighted means',k,variable='y') for k in ('n','ci_low','ci_high')}
    return {}

def supplemental_checks(c,r,data,cap):
    from controller.supplemental import expected,gee_independence,logistic_newton
    import numpy as np
    obs=extra_extract(c,r); exp=expected(c,data); require(set(obs)==set(exp),'supplemental key mismatch')
    out=[]
    def add(k,a,e,at=2e-9,rt=2e-6):
        # observed values must already be JSON numbers (no string/bool coercion); expected values come from NumPy
        require(type(a) in (int,float),f'non-numeric observed value {c}.{k}');a,e=float(a),float(e);ok=math.isfinite(a) and math.isfinite(e) and abs(a-e)<=at+rt*abs(e)
        out.append({'case_id':c,'reference_key':k,'expected':repr(e),'observed':repr(a),'abs_error':repr(abs(a-e)),'allowed_error':repr(at+rt*abs(e)),'anchor_verdict':'PASS' if ok else 'FAIL','scope':'draft_supplemental_not_archived_PF'})
    for k in exp:
        exact=k in ('df1','df2','n','events','non_events','observations','participants') or (k=='df' and c!='ATA-001');add(k,obs[k],exp[k],0 if exact else 2e-9,0 if exact else 2e-6)
    if c=='ATA-008':
        native=cap['native']; ref=gee_independence(data)
        require(type(native['error']) is int and native['error']==0,'GEE did not converge')
        require(native['scale_fix'] is False and native['corstr']=='independence','GEE effective control is not default estimated-scale independence')
        # v0.2.1: scale is an independent check (sum(e^2)/N), no longer an input to the reference.
        add('scale',native['scale'],ref['scale']);add('display_scale',cell(r,'Model fit','scale'),ref['scale'])
        for k,at,rt in [('coef',2e-9,2e-6),('covariance',2e-7,2e-5),('naive',2e-7,2e-5)]:
            a=np.asarray(native[k]);e=np.asarray(ref[k]);require(a.shape==e.shape,'GEE '+k+' shape mismatch')
            for ix in np.ndindex(e.shape):add(k+str(ix),a[ix].item(),e[ix],at,rt) # .item(): str stays str and is refused
        for k in ('QIC','QICu','Quasi Lik','CIC'):add(k,native['qic'][k],ref[k],2e-6,2e-5)
        # Also compare the actual displayed-result layer, not just native fit capture.
        for i,term in enumerate(('(Intercept)','Time','Stress')):
            add('display_coef_'+term,cell(r,'Coefficients (population-average)','estimate',term=term),ref['coef'][i]);add('display_robust_se_'+term,cell(r,'Coefficients (population-average)','robust_se',term=term),np.sqrt(ref['covariance'][i,i]),2e-7,2e-5)
        add('display_QIC',cell(r,'Model fit','QIC'),ref['QIC'],2e-6,2e-5)
        # Scale is intentionally NOT asserted equal to the original fixed-scale initialization.
    if c=='ATA-005':
        # Independent ML fit; the application's glm uses R defaults (epsilon=1e-8, maxit=25), the archived
        # PF024 reference used epsilon=1e-12, maxit=300. Agreement is checked at the archived PF024 tolerance.
        ref=logistic_newton(data)
        for i,term in enumerate(('(Intercept)','Stress','age10')):
            add('newton_coef_'+term,cell(r,'Coefficients','B',term=term),ref['coef'][i]);add('newton_se_'+term,cell(r,'Coefficients','se',term=term),ref['se'][i],2e-9,2e-6)
    return out

def verify_configuration(c,cfg,r):
    simple={
      'ATA-001':('t_welch',{'dependent':['Score'],'group':['Group']},{'alternative':'two.sided','conf':.95}),
      'ATA-002':('t_paired',{'first':['Post'],'second':['Pre']},{'alternative':'two.sided','conf':.95}),
      'ATA-003':('anova_oneway',{'dependent':['Score'],'factors':['Group']},{'adjust':'tukey','conf':.95}),
      'ATA-004':('cor_pair',{'x':['Stress'],'y':['Score']},{'method':'pearson','conf':.95}),
      'ATA-005':('logistic',{'dependent':['Event'],'predictors':['Stress','age10']},{'max_predictors':6,'event':1.0,'interactions':'none','conf':.95})}  # v0.2.1: production validate() adds the max_predictors guard default (6); it does not affect the fit
    if c in simple:
        kind,roles,opts=simple[c];require(cfg['kind']==r['kind']==kind and cfg['roles']==roles and cfg['options']==opts,'analysis configuration mismatch')
        require({k:[x['name'] for x in v] for k,v in r['inputs']['variables'].items()}==roles and r['inputs']['options']==opts,'native inputs mismatch')
        if c=='ATA-001':require(cfg['filters']==[{'variable':'Group','op':'in','value':['Control','Simulation']}],'Welch filter mismatch')
        else:require(not cfg['filters'],'unexpected filter')
    elif c in ('ATA-006','ATA-008'):
        s=cfg['spec'];require(cfg['kind']=='mixed' and r['kind']=='mixed_model' and r['inputs']['spec']==s,'native mixed spec mismatch')
        required={'outcome':'Outcome','id':'ParticipantID','time':'Time','time_type':'continuous','predictors':['Stress'],'terms':[['Time'],['Stress']],'cluster':None,'method':'ML','family':'gaussian','residual':'independent','random':'intercept' if c=='ATA-006' else 'none','estimator':'mixed' if c=='ATA-006' else 'gee','force_nlme':c=='ATA-006','gee_corstr':'independence'}
        require(all(s.get(k)==v for k,v in required.items()) and not cfg['filters'],'incompatible longitudinal configuration')
    elif c=='ATA-007':
        d=cfg['spec'];require(cfg['kind']==r['kind']=='survey' and r['inputs']['design']==d and r['inputs']['analysis']=='mean' and r['inputs']['variables']==['y'],'native survey configuration mismatch')
        require(all(d.get(k)==v for k,v in {'weight':'weight','psu':'psu','strata':'stratum','fpc':None,'nest':True,'lonely_psu':'fail','replicate_weights':[]}.items()) and not cfg['filters'],'survey design mismatch')

def evaluate(c,d,case,roster,keys,worker_sha=None,module_root=None):
    r=load(d/'raw/result.json'); cap=load(d/'raw/capture.json'); cfg=load(d/'raw/configuration.json'); env=load(d/'raw/environment.json'); prov=r['values']['analysis_provenance']; bound=load(d/'raw/bound.json')
    require(load(d/'raw/worker_status.json')['status']=='COMPLETED','worker incomplete');require(r['status'] in ('ok','warning'),'bad analysis status')
    verify_configuration(c,cfg,r)
    require(cfg['case']==c and cfg['dataset_sha256']==case['dataset_sha256']==sha(d/'input.csv'),'fixture identity mismatch')
    require(prov['input_sha256']==bound['input_sha256']==sha(d/'raw/session/data.csv'),'fit input CSV mismatch');require(prov['script_sha256']==sha(d/'raw/executed.R'),'script hash mismatch')
    require(prov['content_id']==bound['content_id'] and prov['view_id']==bound['view_id'],'view identity mismatch');require(r['script'].encode()==(d/'raw/executed.R').read_bytes(),'serialized script mismatch')
    require(r['engine']['engine']=='R' and r['engine']['version'].startswith('R version 4.6.2'),'unexpected R runtime');require(env['app_version']=='1.4.0-alpha.2','application version mismatch')
    require((env['frozen'] is False and worker_sha is None) or (env['frozen'] is True and env['executable_sha256']==worker_sha),'worker mode/executable mismatch')
    require(env['worker_script_sha256']==WORKER_R_PIN,'R worker script differs from the pinned source')
    if module_root is not None:require(env['source_module'].replace('\\','/').casefold().startswith(module_root.replace('\\','/').rstrip('/').casefold()+'/'),'application module not loaded from the pinned source / verified QA tree')
    pins=lock();require(r['engine']['version']==pins['R'],'R version differs from the accepted lock')
    for pkg,ver in {**r['engine']['packages'],**load(d/'raw/capture_versions.json')['packages']}.items():require(type(ver) is str and str(pins['packages'].get(pkg)).replace('-','.')==ver.replace('-','.'),f'R package {pkg} {ver} differs from the accepted lock') # lock 3.1-5 == packageVersion 3.1.5
    n=verify_sample(c,cap,roster,readcsv(d/'input.csv'));require(r['n_used']==n,'result n mismatch')
    obs=extract(c,r); observed=[{'case_id':c,'reference_key':k,'value':repr(v)} for k,v in obs.items()];dump(d/'observations.json',observed)
    checks=compare(keys,observed)
    extra=supplemental_checks(c,r,readcsv(d/'input.csv'),cap);dump(d/'supplemental_checks.json',extra)
    if any(x['anchor_verdict']!='PASS' for x in checks):status='FAIL'
    elif any(x['anchor_verdict']!='PASS' for x in extra):status='REVIEW' # draft convention mismatch requires adjudication
    elif c=='ATA-008':status='BLOCKED' # original PF034C fixed-scale oracle incompatible; draft PF034C-R1 result reported separately, needs owner/independent adoption
    elif r['status']=='warning' or r['messages']:status='REVIEW'
    else:status='ANCHORS_PASS' # not full A1: supplemental metrics, GUI and warning policy pending
    summary={'case_id':c,'status':status,'n_used':n,'anchors':len(checks),'passed':sum(x['anchor_verdict']=='PASS' for x in checks),'messages':r['messages'],'draft_checks':len(extra),'draft_passed':sum(x['anchor_verdict']=='PASS' for x in extra)}
    if c=='ATA-008':summary['proposed_reference']='PF034C-R1 draft default-scale: '+('ALL_DRAFT_CHECKS_PASS' if all(x['anchor_verdict']=='PASS' for x in extra) else 'DRAFT_MISMATCH')+' (not adopted)'
    return summary,checks

def manifest(out):
    fs=sorted(p for p in out.rglob('*') if p.is_file() and p.name!='RESULT_SHA256SUMS.txt');(out/'RESULT_SHA256SUMS.txt').write_text(''.join(f'{sha(p)}  {p.relative_to(out).as_posix()}\n' for p in fs),encoding='utf-8')
def run(a):
    # archive identities pinned to the explicitly accepted artifacts. No extraction of arbitrary archives.
    require(sha(a.source)==SRC_PIN,'source archive not accepted alpha.2');require(sha(a.portable)==PORTABLE_PIN,'portable archive not accepted alpha.2');verify(a.fixtures)
    require(a.rscript.is_file() and a.rlib.is_dir(),'R executable/library missing')
    require(0<a.timeout<=86400,'timeout must be 1..86400 seconds')
    require((a.worker_exe is None)==(a.worker_sha is None),'provide both worker executable and independently verified SHA-256')
    if a.worker_sha:a.worker_sha=a.worker_sha.lower()
    require((a.worker_exe is None)==(a.worker_tree is None),'frozen mode needs --worker-tree (trusted SHA-256 manifest of the QA build)')
    if a.worker_exe:
        require(sha(a.worker_exe)==a.worker_sha,'worker executable hash mismatch')
        # The whole onedir build (exe, _internal: Python, packages, worker.R) is pinned, not just the exe.
        qa=a.worker_exe.resolve().parent;listed={}
        for line in a.worker_tree.read_text(encoding='utf-8').splitlines():
            digest,name=line.split('  ',1);require(name.casefold() not in listed,'duplicate QA manifest entry');listed[name.casefold()]=(name,digest)
        require(listed.get(a.worker_exe.name.casefold(),(None,None))[1]==a.worker_sha,'QA manifest does not list the verified executable')
        present={p.relative_to(qa).as_posix().casefold():p for p in qa.rglob('*') if p.is_file() and p.relative_to(qa).parts[0].casefold() not in ('r','rlib')}
        require(set(present)==set(listed),'QA build tree has unexpected or missing files')
        for k,(name,digest) in listed.items():require(sha(present[k])==digest,'QA build file mismatch '+name)
        print('Verified QA build files:',len(listed),flush=True)
    require(a.worker_exe or not getattr(sys,'frozen',False),'the self-contained controller runs frozen QA mode only (--worker-exe/--worker-sha); source mode needs a Python environment')
    with zipfile.ZipFile(a.portable) as z:
        names=[n for n in z.namelist() if n.endswith('/R/bin/x64/Rscript.exe')];require(len(names)==1,'portable R locator ambiguous');require(hashlib.sha256(z.read(names[0])).hexdigest()==sha(a.rscript),'Rscript differs from accepted portable')
        # Verify all bundled R/rlib payloads before using an extracted runtime.
        base=a.rlib.resolve().parent;require(a.rlib.resolve()==base/'rlib' and a.rscript.resolve()==base/'R/bin/x64/Rscript.exe','select exact portable R and rlib siblings')
        count=0; expected_files=set()
        for info in z.infolist():
            if info.is_dir() or not info.filename.startswith(('StatExplore/R/','StatExplore/rlib/')):continue
            relative=info.filename.removeprefix('StatExplore/');expected_files.add(relative.casefold());path=base/relative
            require(path.is_file() and sha(path)==hashlib.sha256(z.read(info)).hexdigest(),'runtime payload mismatch '+relative);count+=1
        actual_files={p.relative_to(base).as_posix().casefold() for folder in ('R','rlib') for p in (base/folder).rglob('*') if p.is_file()}
        require(actual_files==expected_files,'unexpected or missing runtime files')
        print('Verified bundled R runtime/library files:',count,flush=True)
        require(z.read(LOCK_MEMBER)==(ROOT/'reference/Accepted_R_Package_Lock.json').read_bytes(),'controller R package lock differs from the accepted portable')
    out=a.out.resolve()/('ATA_Pilot_'+datetime.datetime.now().strftime('%Y%m%d_%H%M%S')+'_'+uuid.uuid4().hex[:8]);out.mkdir(parents=True)
    cases=readcsv(ROOT/'reference/Pilot_Case_Map.csv');keys=readcsv(ROOT/'reference/Pilot_Reference_Keys.csv');rosters=readcsv(ROOT/'reference/Pilot_Expected_Input_Rosters.csv')
    dump(out/'run_manifest.json',{'adapter':'0.2.1','baseline':'1.4.0-alpha.2','mode':'FROZEN_QA_PILOT_UNACCEPTED_HOST' if a.worker_exe else 'SOURCE_REAL_R_PILOT_NOT_PORTABLE','worker_sha256':a.worker_sha,'worker_tree_sha256':sha(a.worker_tree) if a.worker_tree else None,'source_sha256':SRC_PIN,'portable_sha256':PORTABLE_PIN,'fixture_sha256':PIN,'planned':IDS,'timeout_seconds':a.timeout,'rscript_sha256':sha(a.rscript),'note':'25 frozen anchors only; 30 fixed-scale GEE checks blocked; not full A1 acceptance'})
    summaries=[];checks=[]
    # Keep source tree outside returned evidence. Worker gets only fixture, case and runtime paths, never reference records.
    import tempfile
    with tempfile.TemporaryDirectory(prefix='ata-source-') as tmp:
        with zipfile.ZipFile(a.source) as z:z.extractall(tmp)
        roots=list(Path(tmp).glob('*/src'));require(len(roots)==1,'source root ambiguous')
        # Minimal environment: no host R_LIBS / R_HOME / PYTHON* settings reach the worker or Rscript.
        wenv={k:v for k,v in os.environ.items() if k.upper() in ENV_KEEP};rl=str(a.rlib.resolve())
        wenv.update(PYTHONPATH=str(roots[0]),PYTHONNOUSERSITE='1',STATEXPLORE_R_LIB=rl,R_LIBS=rl,R_LIBS_USER=rl,R_LIBS_SITE=rl)
        module_root=(a.worker_exe.resolve().parent if a.worker_exe else roots[0]).as_posix()
        mf=load(out/'run_manifest.json');mf['worker_module_root']=module_root;dump(out/'run_manifest.json',mf)
        with zipfile.ZipFile(a.fixtures) as z:
            for case in cases:
                c=case['case_id'];d=out/'cases'/c;d.mkdir(parents=True);data=z.read('StatExplore_Permanent_Fixtures_v0.16.0/'+case['dataset_member']);(d/'input.csv').write_bytes(data)
                try:
                    require(sha(d/'input.csv')==case['dataset_sha256'],'wrong dataset')
                    cmd=([str(a.worker_exe.resolve()),'--ata-pilot'] if a.worker_exe else [sys.executable,str(ROOT/'worker/pilot_worker.py')])+['--case',c,'--dataset',str(d/'input.csv'),'--out',str(d/'raw'),'--rscript',str(a.rscript.resolve()),'--rlib',str(a.rlib.resolve())]
                    with (d/'worker.log').open('wb') as log:
                        p=subprocess.Popen(cmd,env=wenv,cwd=tmp,stdout=log,stderr=subprocess.STDOUT)
                        try:rc=p.wait(timeout=a.timeout)
                        except subprocess.TimeoutExpired:
                            if os.name=='nt':subprocess.run(['taskkill','/F','/T','/PID',str(p.pid)],capture_output=True)
                            else:p.kill()
                            p.wait();raise RuntimeError('worker timeout')
                    require(rc==0,'worker exit '+str(rc));summary,cc=evaluate(c,d,case,[r for r in rosters if r['case_id']==c],[k for k in keys if k['case_id']==c],a.worker_sha,module_root);checks+=cc
                except Exception as e:
                    summary={'case_id':c,'status':'FAIL' if (d/'raw/result.json').is_file() else 'BLOCKED','detail':str(e)};(d/'review_error.txt').write_text(traceback.format_exc(),encoding='utf-8')
                summaries.append(summary);print(c,summary['status'],flush=True)
    require([s['case_id'] for s in summaries]==IDS,'missing case');dump(out/'summary.json',summaries);dump(out/'checks.json',checks);manifest(out)
    archive=shutil.make_archive(str(out),'zip',out);print('Returned evidence:',archive);return 2 # pilot never claims complete gate

def main():
    p=argparse.ArgumentParser();
    for arg in ('source','portable','fixtures','rscript','rlib','out'):p.add_argument('--'+arg,type=Path,required=True)
    p.add_argument('--worker-exe',type=Path);p.add_argument('--worker-sha');p.add_argument('--worker-tree',type=Path,help='trusted SHA-256 manifest of every QA build file except R/ and rlib/');p.add_argument('--timeout',type=int,default=600,help='per-case worker time limit in seconds (default 600)');return run(p.parse_args())
if __name__=='__main__':sys.exit(main())
