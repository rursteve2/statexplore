r"""Independent v1.5.0 source audit. Run against unmodified release source:
  set PYTHONPATH=<extracted source>\src  (Windows cmd)
  python reproduce.py <extracted source root>
Requires NumPy, pandas, SciPy; no R, Qt, or user data. Output JSON to stdout.
"""
import json, math, sys, platform
from pathlib import Path
import numpy as np, pandas as pd, scipy
from scipy import stats
from statexplore.core.dataset import Dataset, SourceInfo
from statexplore.core.variables import Measure, Storage, VariableMeta, make_alias
from statexplore.mi.missingness import freeze_view, group_comparisons, MissingSpec
from statexplore.mi.mcar import little_mcar
from statexplore.mi.pooling import pool_scalar, pool_vector, check_covariance, d1
root=Path(sys.argv[1]); out={"environment":{"python":platform.python_version(),"platform":platform.platform(),"numpy":np.__version__,"pandas":pd.__version__,"scipy":scipy.__version__}}
def ds(raw, cat=()):
    return Dataset(raw,[VariableMeta(c,make_alias(i),Storage.STRING if c in cat else Storage.NUMERIC,Measure.NOMINAL if c in cat else Measure.CONTINUOUS) for i,c in enumerate(raw)],SourceInfo(path='synthetic.csv',format='csv'))
def mcar(raw):
    try:
        r=little_mcar(freeze_view(ds(raw),list(raw))); return {"status":r.status,"statistic":r.statistic,"p":r.p_value,"reason":r.capability_id}
    except Exception as e: return {"exception":type(e).__name__,"message":str(e)}
x=pd.read_csv(root/'tests/fixtures/v150/V15-PF02/pf02_mar.csv')
out['SX150-AUD-001']={'baseline':mcar(x),'offset_1e8':mcar(x+1e8),'expected':'same MCAR statistic and p under an additive shift, within numerical tolerance'}
out['SX150-AUD-002']={'actual':mcar(x.assign(x1=x.x1.where(x.x1.isna(),1.0))),'expected':'typed singular covariance refusal; no uncaught exception'}
try:
    r=pool_scalar([0.,1e-90],[1.,1.],math.inf); out['SX150-AUD-003']={'status':r.status,'df':str(r.df),'p':r.p}
except Exception as e: out['SX150-AUD-003']={'exception':type(e).__name__,'message':str(e),'expected':'normal-limit inference; p rounds to 1, finite SE and CI; df may be represented as infinity when mathematical value exceeds binary64'}
A=np.array([[1e-16,1e-16],[0.,1e-16]])
out['SX150-AUD-004']={'small':check_covariance(A),'scaled':check_covariance(A*1e16),'expected':'both asymmetric_covariance'}
raw=pd.DataFrame({'x':[np.nan,np.nan,1.,2.,3.,np.nan], 'category':['01','1','01','1','1','01']}); data=ds(raw,('category',));view=freeze_view(data,list(raw));cmp=group_comparisons(view,indicators=['x'],compared=['category']);v2=freeze_view(data,list(raw),MissingSpec.make(declared={'category':['01']}))
out['SX150-AUD-005']={'initial_levels':list(view.var('category').levels),'comparison':cmp[['level','estimate_missing_group','estimate_observed_group','difference']].to_dict('records'),'after_declaring_01':{'levels':list(v2.var('category').levels),'observed_values':v2.values['category'].tolist(),'states':v2.states[:,1].tolist()},'expected':{'01':[2/3,1/3,1/3],'1':[1/3,2/3,-1/3],'remaining_levels':['1']}}
try:
    r=d1(np.tile([1.,2.],(20,1)),np.tile(np.eye(2),(20,1,1)),3);out['SX150-AUD-006']={'status':r.status,'reason':r.reason,'df2':r.df2,'p':r.p}
except Exception as e: out['SX150-AUD-006']={'exception':type(e).__name__,'message':str(e),'expected':'validated finite-df limit or typed nonestimable/refusal for invalid Reiter domain; no exception'}
# Positive control: independent algebra using sample moments and scipy reference distributions.
rng=np.random.default_rng(150); errors=[]; maxerr={k:0. for k in ['estimate','variance','df','p','ci']}
for i in range(200):
    m=int(rng.integers(2,51));dfc=float(rng.integers(5,501)) if i%2 else math.inf
    q=rng.normal(rng.normal(),rng.uniform(.01,2),m);u=rng.uniform(.01,3,m);r=pool_scalar(q,u,dfc)
    qb=float(np.mean(q));ub=float(np.mean(u));b=float(np.var(q,ddof=1));t=ub+(1+1/m)*b; lam=(1+1/m)*b/t;old=(m-1)/lam**2
    df=old if math.isinf(dfc) else 1/(1/old+1/(((dfc+1)/(dfc+3))*dfc*(1-lam)))
    stat=qb/math.sqrt(t);p=2*stats.t.sf(abs(stat),df);crit=stats.t.ppf(.975,df);ci=[qb-crit*math.sqrt(t),qb+crit*math.sqrt(t)]
    diffs={'estimate':abs(r.qbar-qb),'variance':abs(r.t-t),'df':abs(r.df-df)/df,'p':abs(r.p-p),'ci':max(abs(r.ci_low-ci[0]),abs(r.ci_high-ci[1]))}
    for k,v in diffs.items(): maxerr[k]=max(maxerr[k],v)
    if not r.ok or max(diffs.values())>1e-8:errors.append(i)
out['randomized_scalar_positive_control']={'cases':200,'seed':150,'failed_indices':errors,'max_errors':maxerr,'threshold':1e-8,'note':'df relative error; other errors absolute; moderate random inputs only'}
print(json.dumps(out,indent=2,allow_nan=False))
