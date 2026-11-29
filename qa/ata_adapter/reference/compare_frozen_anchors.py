"""Independent controller-side anchor comparison PREPARATION ONLY.
Not an app worker, extractor, evidence validator, or case acceptance gate.
Caller must provide independent normalized observations as JSON array with
case_id, reference_key, value (finite decimal string). Never give expected
keys/values to the application worker. This helper checks numbers only.
"""
from decimal import Decimal, InvalidOperation, localcontext
from pathlib import Path
import csv, json, re, sys
from verify_design import verify

HERE = Path(__file__).resolve().parent
NUMBER = re.compile(r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?\Z')


def dec(value):
    if type(value) is not str or not NUMBER.fullmatch(value) or len(value)>128:
        raise ValueError('expected finite decimal string')
    try:
        n = Decimal(value)
    except InvalidOperation as exc:
        raise ValueError('invalid decimal') from exc
    if not n.is_finite() or abs(n.adjusted())>100000:
        raise ValueError('non-finite or out of bounded exponent range')
    return n


def compare(expected_rows, observations):
    # Exact set comparison; a duplicate must never silently overwrite a row.
    expected = {}
    for r in expected_rows:
        if not r['expected']:
            continue  # dynamic oracle never scored here
        k = (r['case_id'],r['reference_key'])
        if k in expected:
            raise ValueError('duplicate expected key')
        expected[k] = r
    actual = {}
    if type(observations) is not list:
        raise ValueError('observations must be a list')
    for r in observations:
        if type(r) is not dict or set(r) != {'case_id','reference_key','value'} or any(type(r[k]) is not str for k in ('case_id','reference_key')):
            raise ValueError('invalid observation record')
        k=(r['case_id'],r['reference_key'])
        if k in actual:
            raise ValueError(f'duplicate observed key {k}')
        actual[k]=r['value']
    if set(actual)!=set(expected):
        raise ValueError(f'key inventory mismatch: missing={sorted(set(expected)-set(actual))}; extra={sorted(set(actual)-set(expected))}')
    checks=[]
    for k,r in expected.items():
        policy=r['comparison_policy']
        if policy not in ('numeric','positive_probability','log10_probability','use archived contract'):
            raise ValueError('unsupported comparator policy')
        e,a,at,rt=map(dec,(r['expected'],actual[k],r['atol'],r['rtol']))
        if at<0 or rt<0:
            raise ValueError('negative tolerance')
        # PF019_031 archived contract uses atol+rtol*abs(expected); probability
        # anchors have zero absolute tolerance. Explicitly reject zero/negative p.
        is_p = policy=='positive_probability' or k==('ATA-004','pearson.2')
        with localcontext() as ctx:
            ctx.prec=80
            error=abs(a-e); limit=at+rt*abs(e)
            ok=error<=limit and (not is_p or 0<a<=1)
        checks.append({'case_id':k[0],'reference_key':k[1],'expected':r['expected'],'observed':actual[k],'abs_error':str(error),'allowed_error':str(limit),'anchor_verdict':'PASS' if ok else 'FAIL'})
    return checks


def main(argv):
    if len(argv)!=3:
        raise SystemExit('usage: compare_frozen_anchors.py PINNED_FIXTURE_ZIP OBSERVATIONS.json')
    verify(Path(argv[1])) # verifies original case/key/value/tolerance against pinned archive
    with (HERE/'Pilot_Reference_Keys.csv').open(newline='',encoding='utf-8') as f:
        keys=list(csv.DictReader(f))
    observations=json.loads(Path(argv[2]).read_text(encoding='utf-8'))
    checks=compare(keys,observations)
    print(json.dumps({'scope':'frozen numerical anchors only; NOT an application or release verdict','dynamic_keys_not_run':30,'checks':checks},indent=2))
    return 0 if len(checks)==25 and all(x['anchor_verdict']=='PASS' for x in checks) else 1

if __name__=='__main__':
    try:
        sys.exit(main(sys.argv))
    except (ValueError,KeyError,TypeError,InvalidOperation) as exc:
        print(f'REJECTED: {exc}',file=sys.stderr)
        sys.exit(1)
