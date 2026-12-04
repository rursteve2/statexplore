"""ATA-CONTRACT-1.5.0 synthetic fixtures (adapter 0.5.0). Deterministic: Python's own Mersenne Twister
(random.Random, seed 20261203), values written with fixed decimals, ASCII, LF line ends. The committed files are the
fixtures; their SHA-256 are pinned in X15_Case_Map.csv and in the worker (DATASET_HASHES). Re-running this script must
reproduce them byte for byte (tests/test_x15.py checks it).

    python reference/x15/make_fixtures.py [out_dir]      (default: reference/x15/fixtures)
"""
import json
import math
import random
import sys
from pathlib import Path

SEED = 20261203


def _f(v, d):
    return f'{v:.{d}f}'


def screening(r):
    """y continuous; x1, x2, x3 continuous (x2 / x3 with missing values: per-test n differs); g binary text (ctl / trt);
    const constant (refused by the plan)."""
    rows = ['id,y,x1,x2,x3,g,const']
    for i in range(1, 61):
        x1, x2, x3 = r.gauss(0, 1), r.gauss(0, 1), r.gauss(0, 1)
        g = 'trt' if r.random() < 0.5 else 'ctl'
        y = 0.45 * x1 + 0.15 * x2 + (0.5 if g == 'trt' else 0.0) + r.gauss(0, 1)
        rows.append(','.join([str(i), _f(y, 4), _f(x1, 4), '' if i % 9 == 0 else _f(x2, 4), '' if i % 7 == 0 else _f(x3, 4),
                              g, '5']))
    return rows


def studio(r):
    """code 1 / 2 / 3 (the worker gives codes 1 and 2 the same value label 'Same'), y continuous; v for a histogram with
    observations ON the inner bin edges 1, 2, 3 and on both ends 0 and 4 (bins = 4)."""
    codes = [1] * 5 + [2] * 6 + [3] * 4
    v = [0, 1, 1, 2, 3, 4, 0.5, 1.5, 2, 2.25, 3, 3.5, 1, 2.75, 4]
    rows = ['id,code,y,v']
    for i, c in enumerate(codes, 1):
        y = {1: 10.0, 2: 20.0, 3: 15.0}[c] + r.gauss(0, 2)
        rows.append(f'{i},{c},{_f(y, 3)},{v[i - 1]}')
    return rows


def lm(r):
    """x, y for a simple linear regression (n = 40)."""
    rows = ['id,x,y']
    for i in range(1, 41):
        x = round(r.uniform(0, 10), 2)
        rows.append(f'{i},{_f(x, 2)},{_f(2.0 + 0.7 * x + r.gauss(0, 1.5), 3)}')
    return rows


def _poisson(r, mu):
    # Knuth's multiplication method (exact for small mu); deterministic given the generator
    L, k, p = math.exp(-mu), 0, 1.0
    while True:
        p *= r.random()
        if p <= L:
            return k
        k += 1


def counts(r):
    """y Poisson count; x, z continuous, g 0 / 1 (n = 150)."""
    rows = ['id,y,x,z,g']
    for i in range(1, 151):
        x, z = round(r.gauss(0, 1), 3), round(r.gauss(0, 1), 3)
        g = 1 if r.random() < 0.5 else 0
        rows.append(f'{i},{_poisson(r, math.exp(0.3 + 0.4 * x + 0.3 * g + 0.4 * x * g))},{_f(x, 3)},{_f(z, 3)},{g}')
    return rows


PATHS = [   # path id, answers (Guided Analysis Assistant, ruleset c07-2)
    ('P01_survey_paired', {'objective': 'compare', 'survey': 'yes', 'outcome': 'continuous', 'groups': 'two', 'dependence': ['paired']}),
    ('P02_survey_one_sample', {'objective': 'compare', 'survey': 'yes', 'outcome': 'continuous', 'groups': 'one'}),
    ('P03_ordinal_paired_two', {'objective': 'compare', 'survey': 'no', 'outcome': 'ordinal', 'groups': 'two', 'dependence': ['paired'], 'clusters': 'no', 'missing': 'none'}),
    ('P04_skewed_paired_two', {'objective': 'compare', 'survey': 'no', 'outcome': 'skewed', 'groups': 'two', 'dependence': ['paired'], 'clusters': 'no', 'missing': 'none'}),
    ('P05_contradictory_dependence', {'objective': 'compare', 'survey': 'no', 'outcome': 'continuous', 'groups': 'two', 'dependence': ['independent', 'paired']}),
    ('P06_unknown_outcome', {'objective': 'compare', 'survey': 'no', 'outcome': 'unknown'}),
    ('P07_survey_unsure', {'objective': 'compare', 'survey': 'unsure'}),
    ('P08_ordinal_paired_three', {'objective': 'compare', 'survey': 'no', 'outcome': 'ordinal', 'groups': 'three_plus', 'dependence': ['paired'], 'clusters': 'no', 'missing': 'none'}),
]


def paths():
    return ['path_id,answers_json'] + [f'{p},"{json.dumps(a, sort_keys=True).replace(chr(34), chr(34) * 2)}"' for p, a in PATHS]


FILES = {'x15_screening.csv': screening, 'x15_studio.csv': studio, 'x15_lm.csv': lm, 'x15_counts.csv': counts,
         'x15_assistant_paths.csv': lambda r: paths()}


def build(out):
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    for name, fn in FILES.items():   # one generator per file (seed + file order), so files are independent
        r = random.Random(f'{SEED}:{name}')
        (out / name).write_bytes(('\n'.join(fn(r)) + '\n').encode('ascii'))
    return sorted(out.glob('*.csv'))


if __name__ == '__main__':
    for p in build(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parent / 'fixtures'):
        print(p.name)
