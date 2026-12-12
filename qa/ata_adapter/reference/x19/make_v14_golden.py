"""Write reference/x19/fixtures/x19_prec_v14_golden.json: the v1.4.0 result-cell text of every ATA-219 cell / p value, produced
by the v1.4.0 build tree's OWN code (statexplore.gui.result_view.fmt_cell of the published v1.4.0 source), the independent
oracle of "stored / exported text keeps the v1.4 profile" (A11, the V15-PREC01 rule). Run with the v1.4.0 tree first:

    set PYTHONPATH=<v1.4.0 build tree>\\src
    python reference/x19/make_v14_golden.py

The script refuses any statexplore other than 1.4.0 and any tree that already has the A11 formatter (core.numfmt).
"""
import json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from controller import x19  # noqa: E402

import statexplore  # noqa: E402
from statexplore.gui import result_view as RV  # noqa: E402

import importlib.util  # noqa: E402
if statexplore.__version__ != '1.4.0' or importlib.util.find_spec('statexplore.core.numfmt') is not None:
    sys.exit('run with the v1.4.0 build tree first on PYTHONPATH (found %s at %s)' % (statexplore.__version__, statexplore.__file__))
cells = {i: RV.fmt_cell(float(v), k == 'p') for i, k, v in x19.PREC_VALUES if k in ('cell', 'p')}
out = {'oracle': 'statexplore 1.4.0 gui.result_view.fmt_cell (v1.4.0 build tree, its own code)', 'version': statexplore.__version__,
       'cells': cells}
data = (json.dumps(out, indent=1, sort_keys=True, ensure_ascii=False) + '\n').encode('utf-8')
(ROOT / 'reference/x19/fixtures/x19_prec_v14_golden.json').write_bytes(data)
import hashlib  # noqa: E402
print(len(cells), hashlib.sha256(data).hexdigest())
