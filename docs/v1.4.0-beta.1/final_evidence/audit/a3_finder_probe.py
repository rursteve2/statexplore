import re,types
src=open('/mnt/e/sx_pb_work/final_evid/audit/src/src/statexplore/analysis/teaching_finder.py').read()
src=src.replace('from ..core.project import Project','Project=object')
import sys; m=types.ModuleType('tf'); sys.modules['tf']=m; exec(compile(src,'tf','exec'),m.__dict__)
cases=[("Levene's test p-value = 0.003",'assumption','positive'),
("Levene's test: p = 0.003",'assumption','positive'),
("Levene's test: F = 5.1, p = .43",'assumption','neutral'),
("Residuals are not normally distributed (Shapiro-Wilk p < .001)",'assumption','positive'),
("Normality not rejected (Shapiro-Wilk p = 0.30)",'assumption','neutral'),
("The proportional-odds assumption is not violated (p = 0.40)",'assumption','neutral'),
("No evidence that the proportional-odds assumption is violated",'assumption','neutral'),
("Proportional odds: p = 0.002 (Brant)",'assumption','positive'),
("Heteroscedasticity is unlikely (Breusch-Pagan p = 0.7)",'assumption','neutral'),
("Model failed to converge: max|grad| 0.01",'unstable','positive'),
("Convergence: no problems",'unstable','neutral'),
("No singular fit; separation detected",'unstable','positive'),
("Hessian is not positive definite",'unstable','positive'),
("Possible separation: the estimates did not stabilise",'unstable','positive'),
("Levene's test p = 0.012 (variances unequal)",'assumption','positive'),
("Sphericity violated (Mauchly p = 0.01); Greenhouse-Geisser correction applied",'assumption','positive'),
("Variances were not unequal",'assumption','neutral'),
("p = 0.5 for Levene's test, but Shapiro-Wilk p = 0.001",'assumption','positive'),
]
bad=0
for t,topic,exp in cases:
    got=m.classify(t,topic); ok=got==exp; bad+=not ok
    print('OK ' if ok else 'XX ',topic,repr(t),'->',got,'(expected',exp+')')
print('mismatches',bad)
