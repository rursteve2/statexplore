import pandas, numpy; print('pandas', pandas.__version__, 'numpy', numpy.__version__)
import tempfile
import pathlib
import pandas as pd
from types import SimpleNamespace
from statexplore.core.importers import import_file
from statexplore.core.identity import content_id, view_id, values_digest
from statexplore.analysis.session import RSession

class W:
    alive = True
    generation = 1
    def __init__(self):
        self.calls = []
    def run(self, body, **kw):
        self.calls.append(body)
        return SimpleNamespace(versions={'r_version':'CONTROL','packages':{}},
            warnings=[], elapsed=0.0,
            result={'n_used':3,'n_excluded':0,'tables':[]})

for cow in [False, True]:
    pd.options.mode.copy_on_write = cow
    f = pathlib.Path(tempfile.mkdtemp()) / 'mix.csv'
    f.write_bytes(b'num,txt\n1.5,a\n2.5,b\n3.5,c\n')
    d = import_file(f)
    a, v = content_id(d), view_id(d)
    w = W()
    s = RSession(w, f.parent / 'session')
    s.ensure_data(d)
    csv = f.parent / 'session' / 'data.csv'
    first, n = csv.read_text(), len(w.calls)
    try:
        d.raw.iloc[0, d.raw.columns.get_loc('num')] = 9.
    except ValueError:
        pass
    ar = d.raw['num'].to_numpy()
    print('CoW', cow, 'array writeable', ar.flags.writeable)
    try:
        ar[0] = 9.
        print('write succeeded')
    except ValueError:
        print('write refused')
    print('raw', d.raw.iloc[0,0], 'content unchanged', content_id(d)==a,
          'view unchanged', view_id(d)==v,
          'digest matches copy', values_digest(d.raw)==values_digest(d.raw.copy()))
    s.ensure_data(d)
    print('worker calls', n, len(w.calls), 'csv changed', first != csv.read_text())
