"""ATA-CONTRACT-1.10.0 worker (adapter 0.11.0): the v1.6.0 typed route families (reliability, agreement, factor analysis,
structured mixed models incl. the GLMMadaptive AGHQ route, longitudinal growth) through the PRODUCTION code paths.

Data-driven: the case configuration (reference/x20/X20_Case_Map.csv, re-sent by the controller) lists sub-configurations
`{sub, dataset, entry, key, variables, options, measures}`; this worker imports each dataset of the case bundle with the
production importer, runs the declared entry and records what the production code returned (status, refusal id and
visible messages, every table, n_used, route / capability ids, the typed record of a typed kind and its stored-record
verification). No expected value, reference or predeclared outcome enters this process. One case per process, synthetic
inputs only. A later workstream's case (G mediation, I multiple imputation, V AMD) is added by data rows (case map +
X20_Checks.csv); an entry not listed in ENTRIES refuses (worker ERROR, never a pass).

Frozen QA mode: copy this file to src/statexplore/ata_pilot_x20.py (kept byte-identical; test_v0110 pins the equality) and
route `StatExplore.exe --ata-pilot-x20` to its main() in statexplore/__main__.py; until then a frozen run reports the 1.10.0
cases BLOCKED (worker exit 2).
"""
import argparse, json, os, sys, traceback
from pathlib import Path

try:  # frozen QA build / candidate source with the seam module
    from statexplore.ata_pilot import sha, dump, _env
except ImportError:  # sibling worker file (source pilot)
    from pilot_worker import sha, dump, _env

X20 = ('ATA-220', 'ATA-221', 'ATA-222', 'ATA-223', 'ATA-224')
X20_HASHES = {'ATA-220': '9a6e08e9bd2a29c22a76140831971a7e10e201859240e0d75b09ef09f2992e99', 'ATA-221': '71cb44a9d47129c66e45c017326fb46e4b95f7bb21f52f2b09e1f7b13282ec41', 'ATA-222': 'aca6cf45765a41be89a0fea151dc4918fefae15ddb8df3ba2c03845e4e68318f',
              'ATA-223': 'a21ceb04f4a4c6f909b238a0601a4d4d7f768bd1ef6dafd803535e0478ba2004', 'ATA-224': '9d6ea86f9bcb25bdab0db00b15689ebe6872e13d55d0afb16c419d76fb6b3d13'}
ENTRIES = ('framework', 'agreement')   # analysis.framework.run_analysis (Analysis Builder) | analysis.agreement.run (Agreement page)


def _import(path, measures):
    from statexplore.core.importers import import_file
    ds = import_file(path)
    for v, m in measures.items():
        if ds.var(v).measure.value != m:
            ds.set_variable_field(v, 'measure', m)
    return ds


def _table(t):
    return {'name': t.name, 'columns': list(t.columns), 'rows': [list(r) for r in t.rows]}


def _refusal_of(exc=None, res=None):
    """The refusal the production code raised (RouteRefusal / AnalysisInputError) or returned (result values)."""
    if exc is not None:
        rid = getattr(exc, 'refusal_id', None) or getattr(exc, 'rid', None)
        return {'raised': type(exc).__name__, 'id': rid, 'message': str(exc)[:2000]}
    v = (res.values or {}).get('refusal') if res is not None else None
    if isinstance(v, dict):
        return {'raised': None, 'id': v.get('id'), 'reason': v.get('reason'), 'alternative': v.get('alternative'),
                'messages': list(res.messages)[:20]}
    return None


def _typed(res):
    from statexplore.core import typed_result as tr
    try:
        rec = tr.typed_record(res, origin='at_fit')
    except Exception as e:   # a typed kind that cannot be typed is evidence (the controller decides)
        return {'error': type(e).__name__ + ': ' + str(e)[:400]}
    stored = json.loads(json.dumps(rec, default=str))
    try:
        ok = bool(tr.verify_stored(stored, res))
    except Exception as e:
        ok = type(e).__name__ + ': ' + str(e)[:200]
    return {'schema': rec.get('schema'), 'kind': rec.get('kind'), 'capability_id': rec.get('capability_id'),
            'effects': len(rec.get('effects') or []), 'verify_stored': ok}


def run_sub(sess_factory, ds, sub, out):
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis
    entry = sub['entry']
    if entry not in ENTRIES:
        raise ValueError('undeclared entry ' + repr(entry))
    rec = {'sub': sub['sub'], 'status': None, 'refusal': None, 'tables': [], 'n_used': None, 'route': None,
           'messages': [], 'typed': None, 'script_sha256': None}
    sess = sess_factory(sub['sub'])
    try:
        if entry == 'framework':
            res, _a = run_analysis(sess, ds, BY_KEY[sub['key']], sub['variables'], sub['options'])
        else:
            from statexplore.analysis import agreement as AG
            res, _a = AG.run(sess, ds, sub['key'], sub['variables'], sub['options'])
    except Exception as e:   # refused before any result (RouteRefusal / AnalysisInputError) or a crash: both recorded
        rec['status'] = 'RAISED'; rec['refusal'] = _refusal_of(exc=e)
        rec['traceback'] = traceback.format_exc()[-3000:]
        return rec
    rec['status'] = getattr(res.status, 'value', str(res.status))
    rec['refusal'] = _refusal_of(res=res)
    rec['tables'] = [_table(t) for t in res.tables]
    rec['n_used'] = res.n_used
    rec['messages'] = [str(m)[:1000] for m in res.messages][:40]
    vals = res.values or {}
    rec['route'] = next((vals[k].get('route') for k in ('agreement', 'reliability', 'factor', 'long') if isinstance(vals.get(k), dict)
                         and vals[k].get('route')), None)
    rec['engine_choice'] = vals.get('engine_choice')
    if rec['refusal'] is None:
        rec['typed'] = _typed(res)
    script = getattr(res, 'script', None) or ''
    if script:
        (out / f'executed_{sub["sub"]}.R').write_bytes(str(script).encode('utf-8'))
        rec['script_sha256'] = sha(out / f'executed_{sub["sub"]}.R')
    return rec


def run_x20(case, path, out, rscript, rlib, config):
    if sha(path) != X20_HASHES[case]:
        raise ValueError('fixture hash mismatch')
    from statexplore.analysis.session import RSession
    from statexplore.rbridge.worker import RWorker
    dump(out / 'environment.json', _env(rscript, rlib))
    bundle = json.loads(Path(path).read_text(encoding='utf-8'))
    data = out / 'data'; data.mkdir()
    for name, text in sorted(bundle['datasets'].items()):
        if '/' in name or '\\' in name or name.startswith('.'):
            raise ValueError('dataset name ' + repr(name))
        (data / name).write_bytes(text.encode('utf-8'))
    subs = config['fields']['subs']
    dump(out / 'configuration.json', {'case': case, 'dataset_sha256': sha(path), 'kind': config['kind'],
                                      'measures': config['measures'], 'subs': subs})
    ext = {'STATEXPLORE_R_LIB': str(rlib), 'R_LIBS_USER': str(rlib), 'R_LIBS_SITE': str(rlib)}
    recs = []
    with RWorker(rscript, extra_env=ext) as w:
        for sub in subs:
            ds = _import(data / sub['dataset'], sub.get('measures') or {})
            recs.append(run_sub(lambda s: RSession(w, out / 'session' / s), ds, sub, out))
    dump(out / 'routes.json', {'subs': recs})
    dump(out / 'worker_status.json', {'status': 'COMPLETED'})


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument('--case', choices=X20, required=True); p.add_argument('--dataset', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True); p.add_argument('--rscript', type=Path, required=True)
    p.add_argument('--rlib', type=Path, required=True); p.add_argument('--config', type=Path, required=True)
    if sys.stderr is None:
        sys.stderr = open(os.devnull, 'w')   # windowed exe: argparse would write to None (see pilot_worker)
    try:
        a = p.parse_args(argv)
    except SystemExit as e:
        return e.code if isinstance(e.code, int) else 2
    try:
        a.out.mkdir(parents=True, exist_ok=False)
    except OSError:
        return 3
    try:
        cfg = json.loads(a.config.read_text(encoding='utf-8'))
        run_x20(a.case, a.dataset.resolve(), a.out.resolve(), a.rscript.resolve(), a.rlib.resolve(), cfg)
        return 0
    except Exception as e:
        try:
            dump(a.out / 'worker_status.json', {'status': 'ERROR', 'type': type(e).__name__, 'message': str(e),
                                                'traceback': traceback.format_exc()})
        except Exception:
            pass
        return 1


if __name__ == '__main__':
    sys.exit(main())
