"""ATA-CONTRACT-1.9.0 worker (adapter 0.10.0): the v1.5.0 cases ATA-216 ... ATA-219 through the production code paths (Rubin
pooling algebra, the pooled MI routes MI-R01 ... MI-R05 on fixed completions, the educational R code run in a fresh Rscript,
the adaptive display precision). A NEW file next to worker/pilot_worker.py, which stays byte-identical to the application's
seam module src/statexplore/ata_pilot.py (inherited pin): the shared helpers are imported from it. Execution only, no oracle
imports, no expected value or predeclared outcome; one case per process, synthetic inputs only.

Frozen QA mode: the application has no seam for these cases yet. INTEGRATOR: copy this file to
src/statexplore/ata_pilot_x19.py and route `StatExplore.exe --ata-pilot-x19` to its main() in statexplore/__main__.py (next to
--ata-pilot); until then a frozen run reports ATA-216 ... ATA-219 BLOCKED (worker exit 2, never a pass).
"""
import argparse, hashlib, json, os, sys, traceback
from pathlib import Path

try:  # frozen QA build / candidate source with the seam module
    from statexplore.ata_pilot import sha, dump, _env
except ImportError:  # sibling worker file (source pilot)
    from pilot_worker import sha, dump, _env

# ATA-CONTRACT-1.9.0 (adapter 0.10.0): inputs derived from the v1.5.0 fixtures V15-PF06 / PF07 / PF15 (no expected value or
# predeclared outcome reaches this process; the controller re-derives each input from the pinned references)
X19 = ('ATA-216','ATA-217','ATA-218','ATA-219')
X19_HASHES = {'ATA-216': '99474536acbce4d73f01fda66900286e83d02db5e3281917c4abf2388ee96471',
              'ATA-217': '7e2572bb5b9f06a4bd6f343de1717f8fe7b88a48fad410421f8495b0f5cdf418',
              'ATA-218': 'f1b1796f112c09f1edc6b1256ef490a95ba5960fc56f21f701ecb1f5b5535160',
              'ATA-219': 'fc4143d670687c8921eea7199d1e6f500705072298cbb04e7f0d6522cddcec3e'}
X19_PF07_PARTS = {'data': '7f1c65daa213e3ad11ebf483e1ccb8d02d1a88e0da4c2e3dab98d6c7aa405a7f',          # imputation 0 = PF07_data.csv
                  'completions': '1aa4004f2ccb188382d0e5fc9e25b195cb771f175ecd6ff9f60ec2d9f887dad8'}   # PF07_completions.csv
X19_MI_LABELS = {'grp': {'1': 'A', '2': 'B'}, 'arm3': {'1': 'Control', '2': 'Low', '3': 'High'}, 'ybin': {'0': 'No', '1': 'Yes'}}
X19_MI_CONFIGS = {
    'C01': {'key': 't_one_sample', 'variables': {'dependent': ['y']}, 'options': {'mu': 0.0}},
    'C04': {'key': 't_paired', 'variables': {'first': ['post'], 'second': ['pre']}, 'options': {}},
    'C05': {'key': 'lm', 'variables': {'dependent': ['y'], 'predictors': ['x1', 'x2', 'grp', 'arm3']}, 'options': {},
            'contrasts': {'arm3High-arm3Low': {'arm3=High': 1, 'arm3=Low': -1}},
            'joint_tests': {'arm3': ['arm3=Low', 'arm3=High'], 'all': ['x1', 'x2', 'grp=B', 'arm3=Low', 'arm3=High']}},
    'C07': {'key': 'logistic', 'variables': {'dependent': ['ybin'], 'predictors': ['x1', 'grp']}, 'options': {},
            'joint_tests': {'all': ['x1', 'grp=B']}},
    'C08': {'key': 'glm_poisson', 'variables': {'dependent': ['count'], 'predictors': ['x1', 'grp'], 'exposure': ['time']},
            'options': {}}}
X19_MI_ADVERSE = {'AD1': {'config': 'C08', 'edit': {'imputation': 3, 'first_imputed': 'count', 'value': -1}},
                  'AD3': {'config': 'C07', 'edit': {'imputation': 4, 'first_imputed': 'ybin', 'value': 2}},
                  'AD6': {'config': 'C05', 'edit': {'imputation': 1, 'first_observed': 'y', 'add': 1e-9}},
                  'AD8': {'config': 'C05', 'edit': {'keep_imputations': [1]}}}
X19_EDU_MEASURES = {'rating': 'ordinal', 'falls': 'continuous', 'nb_count': 'continuous'}
X19_EDU_CASES = [{'case_id': 'V15-PF15-C01', 'kind': 'builder', 'key': 't_one_sample', 'data': 'basic', 'measures': {'rating': 'ordinal', 'falls': 'continuous', 'nb_count': 'continuous'}, 'vars': {'dependent': ['score (pre)']}, 'opts': {'mu': 50, 'alternative': 'greater', 'conf': 0.9}, 'compare': [['t', 'One-sample', 't', 0, 'test$statistic'], ['df', 'One-sample', 'df', 0, 'test$parameter'], ['p', 'One-sample', 'p', 0, 'test$p.value'], ['lo', 'One-sample', 'ci_low', 0, 'test$conf.int[1]'], ['d', 'Effect size', 'estimate', 0, 'cohens_d']], 'rel': 1e-09}, {'case_id': 'V15-PF15-C04', 'kind': 'builder', 'key': 't_paired', 'data': 'basic', 'measures': {'rating': 'ordinal', 'falls': 'continuous', 'nb_count': 'continuous'}, 'vars': {'first': ['score (pre)'], 'second': ['score_post']}, 'opts': {}, 'compare': [['t', 'Paired', 't', 0, 'test$statistic'], ['p', 'Paired', 'p', 0, 'test$p.value'], ['lo', 'Paired', 'ci_low', 0, 'test$conf.int[1]']], 'rel': 1e-09}, {'case_id': 'V15-PF15-C05', 'kind': 'builder', 'key': 'anova_oneway', 'data': 'basic', 'measures': {'rating': 'ordinal', 'falls': 'continuous', 'nb_count': 'continuous'}, 'vars': {'dependent': ['score (pre)'], 'factors': ['Größe']}, 'opts': {'adjust': 'holm'}, 'compare': [['F', 'ANOVA table', 'F', 0, 'fit$anova_table$F'], ['p', 'ANOVA table', 'p', 0, "fit$anova_table[['Pr(>F)']]"]], 'rel': 1e-09}, {'case_id': 'V15-PF15-C11', 'kind': 'builder', 'key': 'lm', 'data': 'basic', 'measures': {'rating': 'ordinal', 'falls': 'continuous', 'nb_count': 'continuous'}, 'vars': {'dependent': ['score (pre)'], 'predictors': ['grp:a', 'log(x)', 'back`tick']}, 'opts': {}, 'compare': [['b1', 'Coefficients', 'estimate', 1, 'coef(fit)[2]'], ['se3', 'Coefficients', 'se', 3, 'summary(fit)$coefficients[4, 2]'], ['lo2', 'Coefficients', 'ci_low', 2, 'confint(fit)[3, 1]'], ['r2', 'Model fit', 'R2', 0, 'summary(fit)$r.squared']], 'rel': 1e-09}, {'case_id': 'V15-PF15-C40', 'kind': 'builder', 'key': 'logistic', 'data': 'basic', 'measures': {'rating': 'ordinal', 'falls': 'continuous', 'nb_count': 'continuous'}, 'vars': {'dependent': ['event'], 'predictors': ['log(x)', 'grp:a']}, 'opts': {'event': 'event'}, 'compare': [['b1', 'Coefficients', 'B', 1, 'coef(fit)[2]'], ['se2', 'Coefficients', 'se', 2, 'summary(fit)$coefficients[3, 2]'], ['orlo', 'Coefficients', 'or_ci_low', 1, 'exp(ci[2, 1])']], 'rel': 1e-08}, {'case_id': 'V15-PF15-C43', 'kind': 'builder', 'key': 'glm_poisson', 'data': 'basic', 'measures': {'rating': 'ordinal', 'falls': 'continuous', 'nb_count': 'continuous'}, 'vars': {'dependent': ['falls'], 'predictors': ['log(x)', 'grp:a'], 'exposure': ['days']}, 'opts': {}, 'compare': [['b', 'Coefficients', 'B', 1, 'coef(fit)[2]'], ['se', 'Coefficients', 'se', 1, 'sqrt(diag(vcov(fit)))[2]'], ['lo', 'Coefficients', 'ci_low', 1, 'ci[2, 1]']], 'rel': 1e-08}]

def x19_split_pf07(data):
    """ATA-217 input (mice long format, imputation 0 = the original data) -> (PF07_data.csv bytes, PF07_completions.csv bytes),
    each verified against its pinned SHA-256."""
    lines=data.splitlines(keepends=True); hdr=lines[0]
    orig=b','.join(hdr.split(b',')[2:])+b''.join(ln.split(b',',2)[2] for ln in lines[1:] if ln.startswith(b'0,'))
    comp=hdr+b''.join(ln for ln in lines[1:] if not ln.startswith(b'0,'))
    if hashlib.sha256(orig).hexdigest()!=X19_PF07_PARTS['data'] or hashlib.sha256(comp).hexdigest()!=X19_PF07_PARTS['completions']:
        raise ValueError('PF07 input parts differ from their pinned SHA-256')
    return orig,comp

def _x19_attrs(o,names):
    return {k:getattr(o,k) for k in names}

_X19_SCALAR=('status','reason','m','qbar','ubar','b','t','riv','lambda_','df','fmi','se','stat','ci_low','ci_high','log_p','p')
_X19_WALD=('status','reason','F','F_untruncated','df1','df2','riv','log_p','p')

def x19_pooling(inputs):
    """ATA-216: statexplore.mi.pooling on every declared input case; what it returned, attribute by attribute."""
    from statexplore.mi import pooling as P
    num=lambda x: float(x)
    out={'pooling_version':P.POOLING_VERSION,'scalar':{},'vector':{},'d2':{}}
    for cs in inputs['scalar']:
        r=P.pool_scalar([num(x) for x in cs['Q']],[num(x) for x in cs['U']],num(cs['dfcom']),null=num(cs.get('null',0)),alternative=cs.get('alternative','two.sided'))
        out['scalar'][cs['id']]=_x19_attrs(r,_X19_SCALAR)
    for cs in inputs['vector']:
        terms=cs.get('terms_per_imp') or cs['terms']
        vp=P.pool_vector([[num(x) for x in q] for q in cs['Q']],[[[num(x) for x in r] for r in u] for u in cs['U']],num(cs['dfcom']),terms)
        rec={'status':vp.status,'reason':vp.reason,'terms':list(vp.terms) if vp.ok else None,
             'T':[[float(x) for x in row] for row in vp.T] if vp.T is not None else None,
             'scalars':{n:_x19_attrs(vp.scalars[j],_X19_SCALAR) for j,n in enumerate(vp.terms)} if vp.ok else {},'contrasts':{},'d1':{}}
        if vp.ok:
            for ct in cs.get('contrasts',[]):
                rec['contrasts'][ct['id']]=_x19_attrs(P.contrast(vp,[num(x) for x in ct['L']]),_X19_SCALAR)
            for sub in [list(vp.terms)]+cs.get('d1_subsets',[]):
                rec['d1'][f"{cs['id']}.D1[{','.join(sub)}]"]=_x19_attrs(P.joint(vp,names=sub),_X19_WALD)
        out['vector'][cs['id']]=rec
    for cs in inputs['d2']:
        out['d2'][cs['id']]=_x19_attrs(P.d2([num(x) for x in cs['d']],cs['k']),_X19_WALD)
    return out

def x19_mi_dataset(path):
    from statexplore.core.importers import import_file
    ds=import_file(path)
    for v in ds.variables:
        if v in X19_MI_LABELS:
            ds.set_variable_field(v,'measure','nominal'); ds.var(v).value_labels={int(k):lab for k,lab in X19_MI_LABELS[v].items()}
        elif ds.var(v).storage.value=='numeric':
            ds.set_variable_field(v,'measure','continuous')
    return ds

def x19_completed(ds,path):
    import pandas as pd
    long=pd.read_csv(path,keep_default_na=True); out=[]
    for i in sorted(long['.imp'].unique()):
        f=long[long['.imp']==i].drop(columns=['.imp','.id']).reset_index(drop=True); f.index=ds.raw.index; out.append(f)
    return out

def x19_adverse_frames(ds,frames,edit):
    """The declared adverse edit of the fixed completions (V15-PF07 gen_adverse.py rules)."""
    import pandas as pd
    if 'keep_imputations' in edit: return [frames[i-1] for i in edit['keep_imputations']]
    out=[f.copy() for f in frames]; f=out[edit['imputation']-1]
    var=edit.get('first_imputed') or edit.get('first_observed'); orig=ds.raw[var]
    rows=[ix for ix in f.index if (pd.isna(orig.loc[ix]) if 'first_imputed' in edit else not pd.isna(orig.loc[ix]))]
    ix=rows[0]
    f.loc[ix,var]=edit['value'] if 'value' in edit else float(orig.loc[ix])+edit['add']
    return out

def x19_mi_routes(path,out,rscript,rlib,ext):
    """ATA-217: the application's pooled-analysis route (statexplore.mi.routes.run) on the fixed completions."""
    from statexplore.mi import routes as R
    from statexplore.rbridge.worker import RWorker
    orig,comp=x19_split_pf07(Path(path).read_bytes())
    (out/'PF07_data.csv').write_bytes(orig); (out/'PF07_completions.csv').write_bytes(comp)
    ds=x19_mi_dataset(out/'PF07_data.csv'); frames=x19_completed(ds,out/'PF07_completions.csv')
    spec=lambda c: R.MIAnalysisSpec(c['key'],c['variables'],c.get('options') or {},contrasts=c.get('contrasts') or {},joint_tests=c.get('joint_tests') or {})
    ident=R.SetIdentity(set_id='PF07-fixed',plan_id='fixture',plan_hash='n/a',m_planned=5)
    rec={'configs':{},'adverse':{}}
    with RWorker(rscript,extra_env=ext) as w:
        for cid,c in X19_MI_CONFIGS.items():
            r=R.run(w,ds,spec(c),frames,ident,workdir=out/'mi'/cid)
            (out/f'executed_{cid}.R').write_bytes(str(r.pop('script','')).encode('utf-8'))
            rec['configs'][cid]=r
        for aid,a in X19_MI_ADVERSE.items():
            fr=x19_adverse_frames(ds,frames,a['edit'])
            r=R.run(w,ds,spec(X19_MI_CONFIGS[a['config']]),fr,R.SetIdentity(set_id='PF07-'+aid,plan_id='fixture',plan_hash='n/a',m_planned=len(fr)),workdir=out/'mi'/aid)
            r.pop('script',None); rec['adverse'][aid]=r
    return rec

def x19_run_fresh(folder,probes,rscript,rlib,timeout=300):
    """Run the exported analysis.R in a FRESH ordinary Rscript (--vanilla; only the runtime library on .libPaths; no R_*
    variable of this process), then evaluate the declared probes and write them with 17 significant digits."""
    import subprocess
    lines=['.libPaths(c(%s, .libPaths()))'%json.dumps(Path(rlib).as_posix()),'sx_probe_w <- character()',
           'withCallingHandlers(source("analysis.R", local = globalenv(), encoding = "UTF-8"),',
           '  warning = function(w) { sx_probe_w <<- c(sx_probe_w, conditionMessage(w)); invokeRestart("muffleWarning") })','sx_probe <- list()']
    for k,expr in probes.items():
        lines.append(f'sx_probe[[{json.dumps(k)}]] <- tryCatch(I(as.numeric(unname(unlist({expr})))), error = function(e) paste("ERROR", conditionMessage(e)))')
    lines.append("writeLines(jsonlite::toJSON(list(values = sx_probe, warnings = I(sx_probe_w)), digits = I(17), auto_unbox = TRUE, na = 'null'), 'probe.json', useBytes = TRUE)")
    (Path(folder)/'_run_probe.R').write_bytes(('\n'.join(lines)+'\n').encode('utf-8'))
    env={k:v for k,v in os.environ.items() if not k.upper().startswith('R_') and k.upper()!='STATEXPLORE_R_LIB'}
    p=subprocess.run([str(rscript),'--vanilla','_run_probe.R'],cwd=str(folder),capture_output=True,timeout=timeout,env=env)
    pj=Path(folder)/'probe.json'; d=json.loads(pj.read_text(encoding='utf-8')) if pj.is_file() else {}
    return {'returncode':p.returncode,'stderr_tail':p.stderr.decode('utf-8','replace')[-2000:],'probe_written':pj.is_file(),
            'values':d.get('values') or {},'warnings':list(d.get('warnings') or [])}

def x19_edu(path,out,rscript,rlib,ext):
    """ATA-218: production analysis -> 'Your analysis in R' -> consented export -> a fresh Rscript (not the app worker)."""
    from statexplore.core.importers import import_file
    from statexplore.rbridge.worker import RWorker
    from statexplore.analysis.session import RSession
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis
    from statexplore.export import edu_data
    from statexplore.export.edu_code import for_result
    (out/'basic.csv').write_bytes(Path(path).read_bytes())
    rec={'cases':{}}
    with RWorker(rscript,extra_env=ext) as w:
        sess=RSession(w,out/'session')
        for n,c in enumerate(X19_EDU_CASES,1):
            ds=import_file(out/'basic.csv')
            for v,m in c.get('measures',{}).items(): ds.set_variable_field(v,'measure',m)
            res,_=run_analysis(sess,ds,BY_KEY[c['key']],c['vars'],c.get('opts') or {})
            dump(out/f'edu_result_{n}.json',res.to_dict())
            edu=for_result(res)
            r={'result_file':f'edu_result_{n}.json','edu_status':str(getattr(edu.status,'value',edu.status)),'route_id':edu.route_id,
               'code_sha256':hashlib.sha256((edu.code or '').encode('utf-8')).hexdigest() if edu.code else None}
            if edu.code:
                (out/f'edu_code_{n}.R').write_bytes(edu.code.encode('utf-8')); r['code_file']=f'edu_code_{n}.R'
                folder=edu_data.export(edu,res,ds,out/'edu_export',include_data=True,name=f'case_{n}')
                r['exported_sha256']=sha(folder/'analysis.R')
                r['manifest']=json.loads((folder/'input_manifest.json').read_text(encoding='utf-8'))
                r.update(x19_run_fresh(folder,{k[0]:k[4] for k in c['compare']},rscript,rlib))
                (folder/'_run_probe.R').unlink(missing_ok=True)
            rec['cases'][c['case_id']]=r
    return rec

def x19_precision(path):
    """ATA-219: what the production result-page formatter shows (gui.result_view.fmt_cell over core.numfmt, default policy),
    the exact-value view and the stored / exported v1.4 text profile."""
    import csv, dataclasses
    from statexplore.core import numfmt as N
    from statexplore.gui import result_view as RV
    rows=list(csv.DictReader(Path(path).read_text(encoding='utf-8').splitlines()))
    rec={'policy':dataclasses.asdict(N.get_policy()),'exact_view_before':N.exact_view(),'shown':{},'exact':{},'v14':{}}
    groups={}
    for r in rows:
        v=float(r['value']); k=r['kind']
        if k=='cell': rec['shown'][r['id']]=RV.fmt_cell(v)
        elif k=='p': rec['shown'][r['id']]=RV.fmt_cell(v,True)
        elif k=='prob': rec['shown'][r['id']]=N.fmt_num(v,kind='probability')
        elif k=='plog': rec['shown'][r['id']]=N.fmt_p(v,log10_p=float(r['log10_p']))
        elif k.startswith('group:'): groups.setdefault(k,[]).append((r['id'],v))
        else: raise ValueError('unknown value kind '+k)
    for k,items in groups.items():
        for (i,_v),t in zip(items,N.fmt_many([v for _i,v in items])): rec['shown'][i]=t
    N.set_exact_view(True)
    try:
        for r in rows:
            if r['kind'] in ('cell','p'): rec['exact'][r['id']]=RV.fmt_cell(float(r['value']),r['kind']=='p')
    finally:
        N.set_exact_view(False)
    rec['exact_view_after']=N.exact_view()
    with N.v14_profile():
        for r in rows:
            if r['kind'] in ('cell','p'): rec['v14'][r['id']]=RV.fmt_cell(float(r['value']),r['kind']=='p')
    rec['specials']={'none':RV.fmt_cell(None),'nan':RV.fmt_cell(float('nan')),'inf':RV.fmt_cell(float('inf')),
                     'minus_inf':RV.fmt_cell(float('-inf')),'true':RV.fmt_cell(True),'false':RV.fmt_cell(False)}
    return rec

def run_x19(case,path,out,rscript,rlib):
    """ATA-CONTRACT-1.9.0: the v1.5.0 additions through the production code paths. Writes what the production code returned;
    no expected value or predeclared outcome enters this process."""
    if sha(path)!=X19_HASHES[case]: raise ValueError('fixture hash mismatch')
    dump(out/'environment.json',_env(rscript,rlib))
    cfg={'case':case,'dataset_sha256':sha(path)}
    ext={'STATEXPLORE_R_LIB':str(rlib),'R_LIBS_USER':str(rlib),'R_LIBS_SITE':str(rlib)}
    if case=='ATA-216':
        dump(out/'configuration.json',{**cfg,'kind':'mi_pooling_algebra','measures':{}})
        dump(out/'pooling.json',x19_pooling(json.loads(Path(path).read_text(encoding='utf-8'))))
    elif case=='ATA-217':
        dump(out/'configuration.json',{**cfg,'kind':'mi_pooled_routes','measures':{},'labels':X19_MI_LABELS,'configs':X19_MI_CONFIGS,'adverse':X19_MI_ADVERSE})
        dump(out/'mi_routes.json',x19_mi_routes(path,out,rscript,rlib,ext))
    elif case=='ATA-218':
        dump(out/'configuration.json',{**cfg,'kind':'edu_code_fresh_r','measures':X19_EDU_MEASURES,'cases':X19_EDU_CASES})
        dump(out/'edu_code.json',x19_edu(path,out,rscript,rlib,ext))
    elif case=='ATA-219':
        dump(out/'configuration.json',{**cfg,'kind':'display_precision','measures':{}})
        dump(out/'precision.json',x19_precision(path))
    else: raise ValueError('unknown case')
    dump(out/'worker_status.json',{'status':'COMPLETED'})

def main(argv=None):
    p=argparse.ArgumentParser(); p.add_argument('--case',choices=X19,required=True); p.add_argument('--dataset',type=Path,required=True); p.add_argument('--out',type=Path,required=True); p.add_argument('--rscript',type=Path,required=True); p.add_argument('--rlib',type=Path,required=True)
    if sys.stderr is None: sys.stderr=open(os.devnull,'w')   # windowed exe: argparse would write to None (see pilot_worker)
    try: a=p.parse_args(argv)
    except SystemExit as e: return e.code if isinstance(e.code,int) else 2
    try: a.out.mkdir(parents=True,exist_ok=False)
    except OSError: return 3
    try: run_x19(a.case,a.dataset.resolve(),a.out.resolve(),a.rscript.resolve(),a.rlib.resolve()); return 0
    except Exception as e:
        try: dump(a.out/'worker_status.json',{'status':'ERROR','type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()})
        except Exception: pass
        return 1
if __name__=='__main__': sys.exit(main())
