"""pytest plugin of roster_freeze_f171.py (`-p xfail_roster_f171`, collection only): writes every collected xfail mark
{node id: [{strict, run, conditional, reason}]} to the file named by SX_XFAIL_ROSTER. The strict default of an ini file is not
applied: an open deviation must say strict=True itself."""
from __future__ import annotations

import json
import os
from pathlib import Path


def pytest_collection_finish(session):
    out = {}
    for it in session.items:
        for m in it.iter_markers('xfail'):
            out.setdefault(it.nodeid, []).append({'strict': m.kwargs.get('strict'), 'run': m.kwargs.get('run', True),
                                                  'conditional': bool(m.args) or 'condition' in m.kwargs,
                                                  'reason': str(m.kwargs.get('reason', ''))})
    Path(os.environ['SX_XFAIL_ROSTER']).write_text(json.dumps(out, indent=1, sort_keys=True), encoding='utf-8')
