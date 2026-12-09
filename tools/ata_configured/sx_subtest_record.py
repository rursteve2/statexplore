"""pytest plugin: per-parent subtest record for evidence accounting (BETA2-AUD-05, beta.3 correction request decision 5).

    python -m pytest ... -p sx_subtest_record --sx-subtest-record OUT/subtests.json     (this folder on sys.path)

pytest 9 runs unittest subTest blocks (and the `subtests` fixture) as subtests: the JUnit XML counts every subtest
report in its header but writes no element for it, and a -v console prints only the total for passing subtests. This
plugin writes one record per subtest call report (parent node id, subtest description, outcome) so that
tools/ata_junit_reconcile.py --subtest-record can reconcile every parent's subtests with the header and the summary.
Standard library only; it observes reports and never changes an outcome.

BETA3-AUD-11: a loop may repeat one description (`self.subTest()` without arguments, or the same parameters twice); the
second and later occurrences under the same parent are recorded as "<description> #2", "#3", ... so every subtest id is
unique per parent (the reconciler rejects duplicate ids, which is how a duplicated record row is caught).
"""
from __future__ import annotations

import json
from pathlib import Path

SCHEMA = 'sx-subtest-record/1'


def pytest_addoption(parser):
    parser.addoption('--sx-subtest-record', default=None, metavar='PATH',
                     help='write the per-parent subtest record (JSON, ' + SCHEMA + ') to PATH')


class _Recorder:
    def __init__(self, path: str):
        self.path = Path(path)
        self.rows: list[dict] = []
        self.seen: dict[tuple[str, str], int] = {}

    def pytest_runtest_logreport(self, report):
        if type(report).__name__ != 'SubtestReport' or report.when != 'call':
            return
        try:
            desc = report._sub_test_description()
        except Exception:                       # a pytest without the helper: the context is still identifying
            desc = repr(getattr(report, 'context', ''))
        outcome = 'xfailed' if hasattr(report, 'wasxfail') else report.outcome
        desc = desc.strip()
        k = self.seen.get((report.nodeid, desc), 0) + 1
        self.seen[(report.nodeid, desc)] = k
        self.rows.append({'parent': report.nodeid, 'subtest': desc if k == 1 else f'{desc} #{k}', 'outcome': outcome})

    def pytest_sessionfinish(self, session):
        import pytest
        self.path.parent.mkdir(parents=True, exist_ok=True)
        doc = {'schema': SCHEMA, 'pytest': pytest.__version__, 'count': len(self.rows), 'subtests': self.rows}
        self.path.write_text(json.dumps(doc, indent=1), encoding='utf-8')


def pytest_configure(config):
    path = config.getoption('--sx-subtest-record')
    if path:
        config.pluginmanager.register(_Recorder(path), 'sx_subtest_recorder')
