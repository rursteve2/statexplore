"""Source-only counterexamples against StatExplore 1.5.0. PYTHONPATH=<release>/src python reproduce.py. No R or GUI; raw fit payloads are explicitly synthetic boundary inputs, not native fits."""
import json, math, platform, tempfile
from pathlib import Path
import numpy as np, pandas as pd, scipy
from scipy import stats
from statexplore.core.dataset import Dataset, SourceInfo
from statexplore.core.variables import VariableMeta, Storage, Measure, make_alias
from statexplore.mi import routes as R, pooling as P, sensitivity as S, plan as PL, missingness as M, engine as E

def ds(raw, cat=()):
    return Dataset(raw,[VariableMeta(c,make_alias(i),Storage.STRING if c in cat else Storage.NUMERIC,Measure.NOMINAL if c in cat else Measure.CONTINUOUS) for i,c in enumerate(raw)],SourceInfo(path='synthetic.csv',format='csv'))
def capture(fn):
    try: return fn()
    except Exception as e: return {'exception':type(e).__name__, 'message':str(e)}
out={'environment':{'python':platform.python_version(),'platform':platform.platform(),'numpy':np.__version__,'pandas':pd.__version__,'scipy':scipy.__version__}}
# 007 actual prepare and assemble with analytical one-sample t summaries of two completed frames.
d=ds(pd.DataFrame({'y':[1.,2.,3.,4.,5.,6.,7.,8.,9.,np.nan]}))
frames=[d.raw.fillna({'y':v}) for v in [4.,6.]]
q=[float(f.y.mean()) for f in frames]; u=[float(f.y.var(ddof=1)/len(f)) for f in frames]
fits=[{'status':'ok','rows':list(map(str,f.index)),'n':len(f),'est':[a],'V':[[b]],'df_com':len(f)-1,'levels':{}} for f,a,b in zip(frames,q,u)]
def alt(a):
    spec=R.MIAnalysisSpec('t_one_sample',{'dependent':['y']},{'mu':3.3,'alternative':a,'conf':.95})
    prepared=R.prepare(d,spec,frames)
    r=R.assemble(d,spec,prepared['route'],{'fits':fits},R.SetIdentity(),2)
    t=r['terms'][0]; ref=P.pool_scalar(q,u,9,null=3.3,alternative=a)
    # independent directional p from scipy at same pooled df; one-sided bound uses t_0.95
    st=(ref.qbar-3.3)/ref.se; p=stats.t.sf(st,ref.df) if a=='greater' else stats.t.cdf(st,ref.df) if a=='less' else 2*stats.t.sf(abs(st),ref.df)
    crit=stats.t.ppf(.95,ref.df)
    return {'requested':a,'status':r['status'],'actual_alternative':t['alternative'],'actual_p':t['p'],'expected_p':float(p),'actual_ci':[t['ci_low'],t['ci_high']],'one_sided_bound':ref.qbar-crit*ref.se if a=='greater' else ref.qbar+crit*ref.se if a=='less' else None,'prepare_body_has_alternative':a in prepared['body']}
out['SX150-AUD-007']={'Q':q,'U':u,'cases':[alt(a) for a in ['greater','less','two.sided']]}
# 008 group imputation contradicts MI-R01 explicit contract.
g=ds(pd.DataFrame({'y':[1.,2.,3.,4.,5.,6.,7.,8.], 'g':['A','A','A','B','B','B','A',None]}),('g',))
gframes=[g.raw.fillna({'g':v}) for v in ['A','B']]
def group(key):
    p=R.prepare(g,R.MIAnalysisSpec(key,{'dependent':['y'],'group':['g']},{}),gframes)
    return {'accepted':True,'groups':[f.g.value_counts().to_dict() for f in p['frames']], 'contract':p['route'].imputation_requirements}
out['SX150-AUD-008']={k:capture(lambda:group(k)) for k in ['t_independent','t_welch']}
# 009 null estimate from R extraction: documented boundary nonestimable, instead float(None).
def nullprop():
    sp=R.MIAnalysisSpec('prop_one',{'outcome':['g']},{'p0':.5})
    f={'status':'ok','rows':['0','1','2'],'n':3,'est':[None],'V':[[None]],'df_com':'Inf','levels':{}}
    r=R.assemble(g,sp,R.route_for('prop_one'),{'fits':[f,f]},R.SetIdentity(),2)
    return {'status':r['status'],'reason':r['reason']}
out['SX150-AUD-009']=capture(nullprop)
# 010 D2 near zero between-imputation variability: ordinary chi-square values very small, but well representable.
def d2tiny():
    r=P.d2([1e-160,2e-160],1); return r.to_dict()
out['SX150-AUD-010']=capture(d2tiny)
# 011 comparison differing confidence levels: same options but distinct spec level; must not attribute to plans.
def term(level,lo,hi): return {'term':'mean','term_r':'mean','status':'ok','qbar':1.,'ci_low':lo,'ci_high':hi,'null':0.,'fmi':.1,'level':level}
a={'status':'ok','spec':R.MIAnalysisSpec('t_one_sample',{'dependent':['y']},level=.90).to_dict(),'terms':[term(.90,.1,1.9)]}
b={'status':'ok','spec':R.MIAnalysisSpec('t_one_sample',{'dependent':['y']},level=.99).to_dict(),'terms':[term(.99,-.4,2.4)]}
out['SX150-AUD-011']=S.compare_plans(a,b)
# 012 impossible transformed probability upper bound if pooled confidence interval unbounded.
# Choose finite, positive within variance and tiny complete-data df -> quantile overflow if supported.
# Source boundary only: exact exp(709.5) is representable, but _transform returns Inf.
s=P.ScalarPool(status='ok',qbar=709.5,ci_low=709.1,ci_high=709.7)
out['SX150-AUD-012']={'actual':R._transform('log','ratio',s),'expected':{k:math.exp(v) for k,v in [('estimate',709.5),('ci_low',709.1),('ci_high',709.7)]}}
# Positive control: predictions inherit confidence level from vector pool (no defect).
vp=P.pool_vector([[1.,2.],[1.2,2.3]],[[[.1,0.],[0.,.2]],[[.1,0.],[0.,.2]]],30,['(Intercept)','v001'],level=.90)
sp=R.MIAnalysisSpec('lm',{},prediction_grid=[{'x':2.}],level=.90)
pred={'pred':{'coef':['(Intercept)','v001'],'X':[[1.,2.]],'offset':None}}
pr=R.predictions(d,sp,[pred,pred],vp)[0]
out['prediction_level_positive_control']={'requested':.90,'actual':pr['level'],'expected':.90}
# 013 input identity m planned does not get checked against number of frames in run. Not run native R; static issue only.
# 014 sign changes across statistically significant opposite directions: tipping checks bool significance alone.
rows=[{'delta':0.,'estimate':2.,'null':0.,'ci_low':1.,'ci_high':3.,'significant':True},{'delta':1.,'estimate':-2.,'null':0.,'ci_low':-3.,'ci_high':-1.,'significant':True}]
out['tipping_direction_observation']={'actual':S.tipping(rows,0.),'note':'Sign-reversal flag is separately provided by delta_sensitivity; distinguish direction from binary significance in UI. Not classified as defect here.'}
# 013 successful equivalence record does not render equivalence test; zero-null estimate alone is shown.
from statexplore.mi import records, results
msp=R.MIAnalysisSpec('equivalence_tost',{'dependent':['y'],'group':['g']},{'design':'welch','lower':-1.,'upper':1.,'alpha':.05})
mfit={'status':'ok','rows':list(map(str,range(8))),'n':8,'est':[.05],'V':[[.01]],'df_com':6,'levels':{}}
mr=R.assemble(g,msp,R.route_for('equivalence_tost'),{'fits':[mfit,mfit]},R.SetIdentity(),2,df_rule='min')
md=records.display(records.seal(mr)); tables=results._tables(md)
out['SX150-AUD-013']={'record_status':mr['status'],'margin_test':mr['margin_test'],'display_keys':list(md),'standard_table_titles':[t.name for t in tables],'pooled_rows':md['pooled']['rows']}
# 014 Tukey option accepted despite explicit refusal and fixed Holm in marginal means. Prepare is real; fake fit summaries for post-fit boundary.
agd=ds(pd.DataFrame({'y':[1.,2.,3.,4.,5.,6.,7.,8.,9.],'g':['A','A','A','B','B','B','C','C','C']}),('g',))
asp=R.MIAnalysisSpec('anova_oneway',{'dependent':['y'],'factors':['g']},{'adjust':'tukey'})
out['SX150-AUD-014']={'tukey':capture(lambda:R.prepare(agd,asp,[agd.raw.copy(),agd.raw.copy()]))}
avp=P.pool_vector([[2.,1.,2.],[2.1,1.1,2.1]],[np.eye(3).tolist()]*2,6,['(Intercept)','v0021','v0022'])
af={'emm':{'v002':{'coef':avp.terms,'levels':['A','B','C'],'L':[[1,1,0],[1,0,1],[1,-1,-1]]}}}
for adjust in ['holm','bonferroni','none']:
    sp=R.MIAnalysisSpec('anova_oneway',{'dependent':['y'],'factors':['g']},{'adjust':adjust})
    R.prepare(agd,sp,[agd.raw.copy(),agd.raw.copy()]); ams=R.marginal_means(agd,[af,af],avp,.95,adjust=adjust)
    out['SX150-AUD-014'][adjust]=ams[0]
print(json.dumps(out,indent=2,allow_nan=False))
