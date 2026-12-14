"""Read-only source probes. PYTHONPATH=<v1.5.0-source>/src python reproduce.py. Synthetic data only; no native R/Qt/Parquet execution."""
import json, math, platform, tempfile, sqlite3, io, zipfile, hashlib
from pathlib import Path
import numpy as np, pandas as pd, scipy
from statexplore.teaching_library import load, render, simulate
from statexplore.design.power import DesignSpec, report
from statexplore.export.edu_code import for_result
from statexplore.analysis.reporting import Fact
from statexplore.core import numfmt
from statexplore.core.dataset import Dataset, SourceInfo
from statexplore.core.variables import VariableMeta, Storage, Measure, make_alias
from statexplore.mi import store, missingness, plan

def capture(f):
    try: return f()
    except Exception as e: return {'exception':type(e).__name__, 'message':str(e)}
def ds(frame):
    return Dataset(frame,[VariableMeta(c,make_alias(i),Storage.NUMERIC,Measure.CONTINUOUS) for i,c in enumerate(frame)],SourceInfo(path='synthetic.csv',format='csv'))
out={'environment':{'python':platform.python_version(),'platform':platform.platform(),'numpy':np.__version__,'pandas':pd.__version__,'scipy':scipy.__version__}}
# 015: evaluate actual generated expressions, independently of the generator, for the exact minimum n of the application. Not a native-R run.
for design in ['two_t','anova']:
    spec=DesignSpec(design=design,effect=.5 if design=='two_t' else .25,ratio=2 if design=='two_t' else 1,k=3,attrition=.2,cluster_size=10,icc=.05)
    r=report(spec); edu=for_result(None,design=r); n=r['sample_size']['min_n']; arms=[n,math.ceil(spec.ratio*n)] if design=='two_t' else [n//spec.k]*spec.k
    recruited=[math.ceil(a/.8) for a in arms]; cl=[math.ceil(a*1.45/10) for a in recruited]
    out.setdefault('SX150-AUD-015',{})[design]={'application':r['sample_size'],'code':edu.code,'status':edu.status,'independent_recruit_per_arm':recruited,'independent_clusters_per_arm':cl,'generated_recruit_expression':math.ceil(n/.8),'generated_cluster_expression':math.ceil(n*1.45/10)}
# 016: GUI displays one_sample keys verbatim; for alpha=.10 interval level is .80, not .90.
for a in [.05,.1,.2]:
    s=simulate.run('SIM11',{'alpha':a,'reps':100},seed=7)
    out.setdefault('SX150-AUD-016',[]).append({'alpha':a,'expected_ci_level':1-2*a,'one_sample':s.one_sample,'notes':s.notes})
# 017: Under rho=0, Y independent of X; selection depending only on X cannot bias the mean of Y.
s=simulate.run('SIM10',{'rho':0.,'mechanism':'MAR','reps':200,'m':5},seed=7)
out['SX150-AUD-017']={'expected_complete_case_bias':0.,'empirical':s.empirical,'notes':s.notes,'parameters':s.params}
# 018: typed reporting format concatenates an equality with inequality.
out['SX150-AUD-018']={style:render.fact_line(Fact('t','effect',p=0.,log10_p=-400.),style,.95) for style in ['clinical','general','apa7']}
# 019: formatter validates non-power-of-ten floors but rounds the claimed bound down, below the real p.
pol=numfmt.Policy(p_floor=1.49e-10); numfmt.validate(pol)
out['SX150-AUD-019']={'p':1.4e-10,'floor':pol.p_floor,'actual':numfmt.fmt_p(1.4e-10,policy=pol),'expected':'bound >= actual p, e.g. < 1.49e-10'}
# 020: valid name row_id used by internal index. Synthetic verified-shaped chain input; no R execution. Build fails BEFORE Parquet.
def collision():
    d=ds(pd.DataFrame({'row_id':[1.,2.,3.,4.,5.,6.,7.,8.,9.,10.],'y':[1.,2.,3.,4.,5.,6.,7.,8.,9.,np.nan]})); v=missingness.freeze_view(d,['row_id','y']); p=plan.recommend(v,['y'],auxiliaries=['row_id']).plan.with_m(2)
    chains=[{'status':'ok','stream':i+1,'imputed':{'y':np.array([float(4+i)])}} for i in range(2)]
    try: store.build(plan=p,view=v,chains=chains,status='complete',status_reason='',engine_info={},inputs={},estimate={},elapsed_s=0.)
    except Exception as e: return {'accepted_names':list(v.names),'plan_variables':list(p.variables),'exception':type(e).__name__,'message':str(e)}
    return {'unexpected':'build succeeded'}
out['SX150-AUD-020']=capture(collision)
# 021: public export boundary. Construct a synthetic ImputationSet with correct completed-data hashes, without Parquet or R.
def sample_set(name):
    frame=pd.DataFrame({name:[11.,22.],'y':[1.,np.nan]},index=pd.Index([0,1],name='row_id'))
    s=store.ImputationSet({'set_id':'synthetic','status':'complete','m_completed':2,'m_planned':2,'m_failed':0,'variables':[{'name':name,'levels':None},{'name':'y','levels':None}],'imputations':[{},{}]},frame,np.zeros((2,2),dtype='int8'),{'y':np.array([1])},[{'y':np.array([2.])},{'y':np.array([3.])}])
    for i in [1,2]: s.manifest['imputations'][i-1]['completed_sha256']=store.frame_sha256(s.completed(i,verify=False))
    return s
with tempfile.TemporaryDirectory() as td:
    p=Path(td); c=store.ExportConsent(True)
    s=sample_set('.imp'); s.export_long(p/'long.csv',c); long=pd.read_csv(p/'long.csv'); s.export_individual(p/'individual',c)
    out['SX150-AUD-021']={'original':s.original.to_dict('list'),'long_export':long.to_dict('list'),'individual_export':pd.read_csv(p/'individual/imputation_1.csv').to_dict('list'),'dot_id_export':capture(lambda:sample_set('.id').export_long(p/'id.csv',c))}
# 022: ProjectSets.read accepts damaged archive, replay_status advertises availability, get refuses. SQLite table only, no project open.
con=sqlite3.connect(':memory:'); con.execute(store.PROJECT_TABLE_DDL); con.execute('INSERT INTO imputation_sets VALUES (?,?,?,?,?,?)',(0,'bad','0'*64,'complete',b'not a zip',None))
ps=store.ProjectSets.read(con)
out['SX150-AUD-022']={'replay_status_before_verification':ps.replay_status('bad'),'get':capture(lambda:ps.get('bad'))}
# 023: malformed zip member CRC fails at low-level exception, not typed MIRefusal.
buf=io.BytesIO()
with zipfile.ZipFile(buf,'w',compression=zipfile.ZIP_STORED) as z:z.writestr('manifest.json',b'known_payload')
bad=buf.getvalue().replace(b'known_payload',b'broken_payload'[:13],1)
out['SX150-AUD-023']=capture(lambda:store.from_bytes(bad))
# Positive controls: render each of 126 lessons in four levels, report all three styles; simulate replay, common-alpha label, correct storage export.
lib=load(); errors=[]; rendered=0; reports=0
for lid in lib.lessons:
    for level in ['beginner','intermediate','advanced','mathematical']:
        try:render.render_lesson(lid,level,lib); rendered+=1
        except Exception as e:errors.append([lid,level,str(e)])
    for style in ['apa7','clinical','general']:
        try:render.reporting_example(lid,style,lib); reports+=1
        except Exception as e:errors.append([lid,style,str(e)])
with tempfile.TemporaryDirectory() as td:
    p=Path(td)/'long.csv'; ss=sample_set('x'); ss.export_long(p,store.ExportConsent(True)); good=pd.read_csv(p).to_dict('list')
out['controls']={'lessons':len(lib.lessons),'rendered':rendered,'report_style_calls':reports,'errors':errors,'normal_export':good,'sim11_same_seed_replay':simulate.run('SIM11',{'reps':100},seed=7).one_sample==simulate.run('SIM11',{'reps':100},seed=7).one_sample}
def clean(x):
    if isinstance(x,dict): return {k:clean(v) for k,v in x.items()}
    if isinstance(x,(list,tuple)): return [clean(v) for v in x]
    if isinstance(x,float) and not math.isfinite(x): return str(x)
    return x
print(json.dumps(clean(out),indent=2,allow_nan=False,default=str))
