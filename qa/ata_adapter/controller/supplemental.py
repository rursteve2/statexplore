"""Draft independent mathematical checks; not replacement PF anchors.
Requires NumPy/SciPy in controller. Fresh computation from canonical CSV only.
No application data used to compute expected values except explicitly conditional GEE scale.
"""
import numpy as np
from scipy import stats

def expected(case, data):
    x=lambda k:np.array([float(r[k]) for r in data],dtype=float)
    if case=='ATA-001':
        a=np.array([float(r['Score']) for r in data if r['Group']=='Control']); b=np.array([float(r['Score']) for r in data if r['Group']=='Simulation']);v1=a.var(ddof=1)/len(a);v2=b.var(ddof=1)/len(b);se=np.sqrt(v1+v2);df=(v1+v2)**2/(v1**2/(len(a)-1)+v2**2/(len(b)-1));diff=a.mean()-b.mean();q=stats.t.ppf(.975,df)
        return {'difference':diff,'df':df,'ci_low':diff-q*se,'ci_high':diff+q*se,'d':diff/np.sqrt((a.var(ddof=1)+b.var(ddof=1))/2)}
    if case=='ATA-002':
        d=x('Post')-x('Pre');df=len(d)-1;q=stats.t.ppf(.975,df);se=d.std(ddof=1)/np.sqrt(len(d));return {'mean_difference':d.mean(),'sd_difference':d.std(ddof=1),'df':df,'ci_low':d.mean()-q*se,'ci_high':d.mean()+q*se,'dz':d.mean()/d.std(ddof=1)}
    if case=='ATA-003':
        y=x('Score');groups=[y[[r['Group']==g for r in data]] for g in ('Control','Education','Simulation')];within=sum(((g-g.mean())**2).sum() for g in groups);between=sum(len(g)*(g.mean()-y.mean())**2 for g in groups);return {'df1':len(groups)-1,'df2':len(y)-len(groups),'MSE':within/(len(y)-len(groups)),'partial_eta2':between/(between+within)}
    if case=='ATA-004':return {'df':len(data)-2,'n':len(data)}
    if case=='ATA-005':return {'events':x('Event').sum(),'non_events':len(data)-x('Event').sum()}
    if case=='ATA-006':return {'observations':len(data),'participants':len({r['ParticipantID'] for r in data})}
    if case=='ATA-007':
        # survey mean reported CI is normal Wald; independent Taylor linearization by strata/PSU.
        y=x('y');w=x('weight');mean=(w*y).sum()/w.sum();z=w*(y-mean)/w.sum();var=0.
        for s in {r['stratum'] for r in data}:
            psus={r['psu'] for r in data if r['stratum']==s};u=np.array([sum(z[i] for i,r in enumerate(data) if r['stratum']==s and r['psu']==p) for p in sorted(psus)]);var+=len(u)*u.var(ddof=1)
        se=np.sqrt(var);q=stats.norm.ppf(.975);return {'n':len(data),'ci_low':mean-q*se,'ci_high':mean+q*se}
    return {}

def gee_independence(data, native=None):
    """Proposed default-scale reference (draft PF034C-R1); not the PF034C fixed-scale checks.
    v0.2.1: the scale is computed independently (geepack Gaussian moment estimator sum(e^2)/N,
    no degrees-of-freedom correction) instead of being taken from the application fit. The
    native argument is accepted for call compatibility and is not read."""
    d=sorted(data,key=lambda r:(int(r['ParticipantID']),float(r['Time'])))
    X=np.array([[1,float(r['Time']),float(r['Stress'])] for r in d]);y=np.array([float(r['Outcome']) for r in d]);beta=np.linalg.lstsq(X,y,rcond=None)[0];e=y-X@beta;B=X.T@X;inv=np.linalg.inv(B);phi=float(e@e)/len(e)
    if not np.isfinite(phi) or phi<=0:raise ValueError('invalid GEE scale')
    U=np.array([X[ids==p].T@e[ids==p] for ids in [np.array([r['ParticipantID'] for r in d])] for p in sorted(set(ids))]);V=inv@(U.T@U)@inv;naive=phi*inv;ql=-(e@e)/2;CIC=np.trace((B/phi)@V)
    return {'coef':beta,'covariance':V,'naive':naive,'scale':phi,'QIC':-2*ql+2*CIC,'QICu':-2*ql+2*X.shape[1],'Quasi Lik':ql,'CIC':CIC,'score':X.T@e}

def logistic_newton(data):
    """Independent maximum-likelihood logistic fit (Event=1 ~ Stress + age10, age10=(Age-50)/10),
    Newton-Raphson to a gradient-norm limit far tighter than glm's default deviance criterion."""
    X=np.array([[1.0,float(r['Stress']),(float(r['Age'])-50)/10] for r in data]);y=np.array([float(r['Event']) for r in data])
    b=np.zeros(3)
    for _ in range(200):
        p=1/(1+np.exp(-(X@b)));g=X.T@(y-p);H=X.T@(X*(p*(1-p))[:,None]);step=np.linalg.solve(H,g);b=b+step
        if np.max(np.abs(step))<=1e-13*(1+np.max(np.abs(b))):break  # relative: far below glm's 1e-8 deviance criterion
    else:raise ValueError('independent logistic fit did not converge')
    p=1/(1+np.exp(-(X@b)));H=X.T@(X*(p*(1-p))[:,None])
    return {'coef':b,'se':np.sqrt(np.diag(np.linalg.inv(H)))}
