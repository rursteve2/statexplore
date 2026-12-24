"""ATA-CONTRACT-1.11.0 worker (adapter 0.12.0): the v1.7.0 CFA / SEM capture cases (ATA-228 ... ATA-233) through the
PRODUCTION code paths of statexplore.analysis.sem.

Data-driven, exactly like the 1.10.0 worker (pilot_worker_x20.py): the case configuration (reference/x21/X21_Case_Map.csv,
re-sent by the controller as x21_config.json) lists sub-configurations `{sub, dataset, entry, measures, ...}`; this worker
imports each dataset of the case bundle with the production importer, runs the declared entry and records what the
production code returned. No expected value, reference or predeclared outcome enters this process. One case per process,
synthetic inputs only.

Entries (ENTRIES; anything else refuses = worker ERROR, never a pass):
  sem_fit        sem.parse(syntax, SemOptions(**options)) -> sem.engine.fit  (the syntax / builder route)
  sem_mediation  sem.mediation.build(MediationSpec(**spec)) -> sem.engine.fit (the guided mediation route)
  sem_import     SemModel.from_dict(model) (an imported / stored model, NOT validated here) -> sem.engine.fit
                 (the engine's own validation is what is captured)
Every R request of a sub goes through a counting session wrapper: `r_requests` is evidence that a refused model started
no R at all (no reduced model was fitted).

Frozen QA mode: copy this file to src/statexplore/ata_pilot_x21.py (kept byte-identical; test_v0120 pins the equality)
and route `StatExplore.exe --ata-pilot-x21` to its main() in statexplore/__main__.py.
"""
import argparse, json, os, sys, traceback
from pathlib import Path

try:  # frozen QA build / candidate source with the seam module
    from statexplore.ata_pilot import sha, dump, _env
except ImportError:  # sibling worker file (source pilot)
    from pilot_worker import sha, dump, _env

X21 = ('ATA-228', 'ATA-229', 'ATA-230', 'ATA-231', 'ATA-232', 'ATA-233')
X21_HASHES = {'ATA-228': 'f8d71b38ef26755a5f182fc2cf328490758709974845b9a4f06954762fb1d5b5', 'ATA-229': 'f8d71b38ef26755a5f182fc2cf328490758709974845b9a4f06954762fb1d5b5', 'ATA-230': '31c88e73c57c29bf7d862a0acdf1468ccd73d01468fc96a6c7d4c6a49b898912', 'ATA-231': '24681c72d61b649893d3a2798ab2ec857ae11d9cb687282fce58310147070924',
              'ATA-232': 'f8d71b38ef26755a5f182fc2cf328490758709974845b9a4f06954762fb1d5b5', 'ATA-233': 'f8d71b38ef26755a5f182fc2cf328490758709974845b9a4f06954762fb1d5b5'}
ENTRIES = ('sem_fit', 'sem_mediation', 'sem_import')
OPN = {'|': '/'}        # parameter keys must not contain the controller's path separator '|' (thresholds: a1/t1)


def _import(path, measures):
    from statexplore.core.importers import import_file
    ds = import_file(path)
    for v, m in measures.items():
        if ds.var(v).measure.value != m:
            ds.set_variable_field(v, 'measure', m)
    return ds


def _jsonable(x):
    """JSON-safe copy: non-finite floats as {'exceptional_number': ...} (the pilot_worker convention), others via str."""
    import math
    def f(v):
        if isinstance(v, float) and not math.isfinite(v):
            return {'exceptional_number': 'nan' if v != v else 'positive_infinity' if v > 0 else 'negative_infinity'}
        if isinstance(v, dict):
            return {str(k): f(w) for k, w in v.items()}
        if isinstance(v, (list, tuple)):
            return [f(w) for w in v]
        if hasattr(v, 'item') and not isinstance(v, (str, bytes)):
            try:
                return f(v.item())
            except Exception:
                return str(v)
        return v if isinstance(v, (str, int, float, bool)) or v is None else str(v)
    return f(x)


class _Counting:
    """The production RSession with every request counted (evidence that a refused model never reached R)."""

    def __init__(self, sess):
        self._s, self.requests = sess, 0

    def run(self, *a, **k):
        self.requests += 1
        return self._s.run(*a, **k)

    def __getattr__(self, n):
        return getattr(self._s, n)


def _refusal_of(exc=None, res=None):
    if exc is not None:
        rid = getattr(exc, 'rid', None) or getattr(exc, 'refusal_id', None)
        return {'raised': type(exc).__name__, 'id': rid, 'message': str(exc)[:2000],
                'reason': getattr(exc, 'reason', None), 'alternative': getattr(exc, 'alternative', None)}
    v = (res.values or {}).get('refusal') if res is not None else None
    if isinstance(v, dict):
        return {'raised': None, 'id': v.get('id'), 'reason': v.get('reason'), 'alternative': v.get('alternative'),
                'message': str(v.get('detail') or '')[:2000]}
    return None


def _pkey(p):
    """'lhs op rhs @ group'; '~~' is symmetric, so its two names are in sorted order (one key per covariance)."""
    lhs, op, rhs = p.get('lhs'), p.get('op'), p.get('rhs') or ''
    if op == '~~':
        lhs, rhs = sorted((str(lhs), str(rhs)))
    return '%s%s%s@%s' % (lhs, OPN.get(op, op), rhs, p.get('group'))


def _implied(blocks):
    out = []
    for g in blocks.get('implied') or []:
        cov = (g or {}).get('cov') or {}
        names = cov.get('rnames') or []
        out.append({f'{a},{b}': cov['rows'][i][j] for i, a in enumerate(names) for j, b in enumerate(names)})
    return out


def _record(res, sess):
    vals = res.values or {}
    c = vals.get('sem') or {}
    blocks = c.get('blocks') or {}
    ff = blocks.get('fit_full') if isinstance(blocks.get('fit_full'), dict) else {}
    de = blocks.get('defined_effects') if isinstance(blocks.get('defined_effects'), dict) else {}
    od = c.get('ordinal') or {}
    return {
        'state': c.get('state'), 'schema': c.get('schema'), 'model_hash': c.get('model_hash'),
        'n_used': res.n_used, 'analysis_n': (c.get('sample') or {}).get('analysis_n'), 'nobs': (c.get('sample') or {}).get('nobs'),
        'r_requests': sess.requests,
        'converged': (c.get('convergence') or {}).get('converged'),
        'lavaan_options': c.get('lavaan_options'),
        'engine_lavaan': (c.get('engine') or {}).get('lavaan'),
        'parameters': None if 'parameters' not in c else
        [{'key': _pkey(p), **{k: p.get(k) for k in ('lhs', 'op', 'rhs', 'group', 'label', 'free', 'est', 'se', 'ci_lower',
                                                     'ci_upper', 'std_all')}} for p in c.get('parameters') or []],
        'fit': ff.get('measures'),
        'tests': ff.get('tests'),
        'implied': _implied(blocks),
        'ordinal': None if not od else {'link': od.get('link'), 'parameterization': od.get('parameterization'),
                                        'thresholds_increasing': od.get('thresholds_increasing'),
                                        'items': [{'variable': it.get('variable'), 'levels': it.get('levels'),
                                                   'n_thresholds': it.get('n_thresholds'), 'binary': it.get('binary')}
                                                  for it in od.get('items') or []]},
        'defined_effects': None if not de else {'verified': de.get('verified'),
                                                'effects': [{k: e.get(k) for k in ('name', 'kind', 'est', 'se', 'abs_diff', 'verified')}
                                                            for e in de.get('effects') or []]},
        'model_params': len((c.get('model') or {}).get('params') or []),
    }


def _options(o):
    from statexplore.analysis.sem import SemOptions
    return SemOptions(**{k: tuple(v) if isinstance(v, list) else v for k, v in (o or {}).items()})


def run_sub(base_sess, ds, sub, out):
    entry = sub['entry']
    if entry not in ENTRIES:
        raise ValueError('undeclared entry ' + repr(entry))
    from statexplore.analysis.sem import SemModel, parse
    from statexplore.analysis.sem import engine as E
    sess = _Counting(base_sess)
    rec = {'sub': sub['sub'], 'status': None, 'refusal': None, 'messages': [], 'record': None, 'script_sha256': None}
    try:
        if entry == 'sem_fit':
            model = parse(sub['syntax'], _options(sub.get('options')))
        elif entry == 'sem_mediation':
            from statexplore.analysis.sem import mediation as MED
            sp = dict(sub['spec'])
            sp['mediators'] = tuple(sp['mediators'])
            sp['measurement'] = {k: tuple(v) for k, v in (sp.get('measurement') or {}).items()}
            for k in ('covariates',):
                if k in sp:
                    sp[k] = tuple(sp[k])
            model = MED.build(MED.MediationSpec(**sp))
        else:
            model = SemModel.from_dict(json.loads(json.dumps(sub['model'])))
        res, _a = E.fit(sess, ds, model)
    except Exception as e:   # refused before any result (SemRefused) or a crash: both recorded
        rec['status'] = 'RAISED'; rec['refusal'] = _refusal_of(exc=e)
        rec['record'] = {'r_requests': sess.requests, 'parameters': None, 'state': None}
        rec['traceback'] = traceback.format_exc()[-3000:]
        return rec
    rec['status'] = getattr(res.status, 'value', str(res.status))
    rec['refusal'] = _refusal_of(res=res)
    rec['messages'] = [str(m)[:1000] for m in res.messages][:40]
    rec['record'] = _jsonable(_record(res, sess))
    script = getattr(res, 'script', None) or ''
    if script:
        (out / f'executed_{sub["sub"]}.R').write_bytes(str(script).encode('utf-8'))
        rec['script_sha256'] = sha(out / f'executed_{sub["sub"]}.R')
    return rec


def run_x21(case, path, out, rscript, rlib, config):
    if sha(path) != X21_HASHES[case]:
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
            recs.append(run_sub(RSession(w, out / 'session' / sub['sub']), ds, sub, out))
    dump(out / 'routes.json', {'subs': recs})
    dump(out / 'worker_status.json', {'status': 'COMPLETED'})


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument('--case', choices=X21, required=True); p.add_argument('--dataset', type=Path, required=True)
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
        run_x21(a.case, a.dataset.resolve(), a.out.resolve(), a.rscript.resolve(), a.rlib.resolve(), cfg)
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
