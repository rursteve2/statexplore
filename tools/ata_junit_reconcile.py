"""Reconcile a pytest JUnit XML with its console log, collection list and skip justifications (evidence accounting).

    python tools/ata_junit_reconcile.py --xml run.xml --console run.txt [--collect collect.txt] [--skips skips.csv]
        [--subtests subtests.csv] [--prefix qa/ata_adapter/tests/] [--nodes-csv nodes.csv] [--json recon.json]
        [--require-pass] [--require-verbose] [--mode source-only|qualification] [--subtest-record subtests.json]
        [--historical | --current] [--require-subtest-declaration]
    (declaration format: node_id,count,evidence[,ids])

Exit 0 = every count reconciled (ACCOUNTED; failures are reported, not hidden: --require-pass makes them a rejection);
exit 1 = REJECTED, with every named reason; exit 64 = usage. Standard library only; reads, never rewrites, the raw files.

Why (Beta.1 finding, directive 45C.2 section 5): the configured adapter XML said tests=393 over 378 <testcase> elements
(366 passed / 6 failed / 6 skipped on the console). Cause, established by inspection and a controlled re-execution: pytest
9 runs unittest subTest blocks as subtests; junitxml counts every passing subtest report as one more "passed" in the
suite header (LogXML.add_stats) but writes no element for it (one testcase per node id), and the non-verbose console
does not print them. The two nodes with subTest loops that ran in the configured run (test_negative_controls
EvidenceControls::test_nc18_unsafe_archive_entries, 11 subtests; test_x14 ArchiveControls::
test_claimed_check_files_are_compared, 4) account for exactly 15. The Beta.1 generator copied the header without
reconciling it. This validator requires every difference to be accounted for:

  integrity   well-formed XML ending in </testsuites>; every testcase has classname and name; console ends with the
              pytest summary line (no truncation); numeric header attributes
  nested      per-suite header totals; the sum over suites equals the <testsuites> totals when the root states them
  roster      unique node ids (no duplicate testcase); equal to the collection list when one is given
  outcomes    exactly one outcome per testcase (passed / failed / error / skipped); several outcome records on one
              testcase (e.g. a teardown error after a failed call) and rerun records (rerun / flaky elements) rejected
  header      tests = console passed + failed + skipped + errors + passing / skipped subtests; failures = console failed
              (a failing subtest counts there); skipped, errors likewise; passing subtests from the console ("N subtests
              passed", pytest -v) or, for an archived non-verbose run, from a declaration file (node_id,count,evidence)
              whose nodes must be passed testcases
  console     "collected N items" = testcases; skipped / errors equal per node; passed + failed exceed the elements
              only by failed subtests, each shown by a SUBFAILED line; EXIT= agrees
  skips       every skipped node has a non-empty individual justification; no justification for a node that did not skip

BETA2-AUD-05 (beta.2 internal audit) strictness:
  integrity   a <testsuites> root holds only <testsuite> elements (a <testcase> placed directly under the root is not
              counted by anything else); a testsuite holds only testcase / properties / system-out / system-err; a
              testcase holds only failure / error / skipped / system-out / system-err / properties (an unknown outcome
              tag such as <Failure> is never counted as a pass)
  console     exactly one pytest summary line and one "collected N items" line (two concatenated logs are rejected);
              per-node verbose lines (pytest -v "<node> PASSED") must agree with each testcase's outcome - required for
              every node with --require-verbose, compared wherever present otherwise
  declared subtests (archived non-verbose runs) stay an explicit declaration with stated evidence: the header is
              reconciled with them, their counts cannot be checked against a console that does not print them

BETA2-AUD-05 decision (beta.3 correction request, decision 5): parent / subtest accounting
  historical  an archive is HISTORICAL only when the content digests of its XML and console (sha256, CRLF read as LF)
              are in HISTORICAL_ARCHIVES below - never because of a flag, a label or the archive's self-description (a
              current run relabelled historical is rejected: lessons "process evidence must be validated"). For a
              registered NON-VERBOSE archive the subtest count is UNVERIFIABLE (subtest_status, P4): the header
              difference is reported as an unverifiable residual attributed to the declared subTest parents (count may
              be the word UNVERIFIABLE; a stated number must agree with the residual), never as a verified count; for a
              registered VERBOSE archive whose console printed only the subtest total, the total is verified by the
              summary and the per-parent split is UNVERIFIABLE. The raw files are never rewritten.
  current     every other run with subtests must carry a per-parent record: --subtest-record (JSON written by the pytest
              plugin tools/ata_configured/sx_subtest_record.py) or per-subtest console lines ("<node> SUBPASSED(...)").
              Every record names an existing testcase, (parent, subtest id) is unique, the recorded passed / failed
              subtests equal the console summary and the failed subtests implied by it, their sum equals the header
              excess over the testcases, a parent with a failed subtest is a failed testcase, and a declaration file
              (node_id,count,evidence) then states the EXPECTED subtests per parent and must equal the records exactly.
              A subtest summary without per-parent records, or a historical-only declaration, is REJECTED.

BETA3-AUD-03 / AUD-11 (beta.3 internal audit):
  split       the configured runner derives the expected per-parent split from the TESTED tree's source
              (tools/ata_configured/subtest_declaration.py) and passes --subtests ... --require-subtest-declaration: a
              record that re-attributes subtests (all under one parent, a swapped split) is REJECTED per parent. A
              passed parent must match exactly, a failed / error parent may have fewer (a failure may stop the loop), a
              skipped / xfailed parent none.
  roster      log, record and declaration node ids are matched to testcases by FULL path ('/'-bounded suffix), never by
              file name; folders below the prefix are kept in node ids (equal file names in two folders are two nodes);
              an XML without any testcase is REJECTED; a record with duplicate JSON keys is REJECTED.
  outcomes    an expected failure (<skipped type="pytest.xfail">, console "xfailed" / XFAIL) is its own outcome, justified
              by its reason or a skips.csv row; XPASS is a passed testcase; SUBFAILED descriptions may hold '[msg]', ')'
              or spaces; the plugin numbers repeated subTest descriptions ("#2") so a valid loop is not a duplicate.
  historical  a registered verbose archive reports subtest_status UNVERIFIABLE (the request's term) with
              subtest_unverifiable_scope = per-parent split; its total stays verified by the console summary.

BETA3-RA-09 / RA-11 / RA-12 (beta.3 re-audit):
  roster      the module part of a classname is resolved against the collection list ('tests.test_grp.test_b' is
              test_grp/test_b.py when that is the collected node), so a folder named test_* no longer breaks a valid run;
              a missing declaration / skips / collection file is a named reason, never a traceback
  ids         a declaration row with an `ids` cell (JSON list, written by subtest_declaration.py) states the expected
              subtest ids of its parent: a passed parent's recorded ids must equal them exactly, a failed parent's must be
              among them; with --require-subtest-declaration every row with subtests must state its ids
  shapes      an expected-failure or skipped parent that ran subtests, and a skipped / xfailed subtest, are reported
              inconsistently by pytest's XML and console: one named reason (not evidence), no contradictory count claims

BETA2-AUD-04 evidence mode (--mode): "source-only" labels the result SOURCE-ONLY (NON-QUALIFYING) and accepts the skip of
the qualification-evidence control; "qualification" requires that control to have PASSED (frozen controller and frozen
archives present, asserted by test_xver.QualificationEvidence).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

OUTCOME_TAGS = ('failure', 'error', 'skipped')
RERUN_TAGS = ('rerun', 'rerunFailure', 'rerunError', 'flakyFailure', 'flakyError')
CASE_CHILDREN = OUTCOME_TAGS + RERUN_TAGS + ('system-out', 'system-err', 'properties')   # reruns: rejected by name below
SUITE_CHILDREN = ('testcase', 'properties', 'system-out', 'system-err', 'testsuite')    # nested suites: rejected below
VERBOSE = re.compile(r'^(\S+?\.py::.+?) (PASSED|FAILED|SKIPPED|ERROR|XFAIL|XPASS)(?: |$)')
SUBFAILED_LINE = re.compile(r'^(\S+?\.py::\S+) SUBFAILED')
# beta.3: pytest 9 with captured output shows a failed unittest subTest only in the -r short summary
# ("SUBFAILED(n='b') <node> - message"); the inline form above appears when output is not captured.
# BETA3-AUD-11: the description is "[msg] (k=v)" (pytest SubtestReport._sub_test_description) and may contain ')' or
# spaces: everything up to the first " <file>.py::" is the description.
SUBFAILED_SUMMARY = re.compile(r'^SUBFAILED(.*?) (\S+?\.py::\S+?)(?: - |$)')
QUALIFICATION_NODE = 'test_xver.py::QualificationEvidence::test_qualification_run_has_frozen_evidence'
MODES = ('source-only', 'qualification')
SUB_LINE = re.compile(r'^(\S+?\.py::\S+) (SUBPASSED|SUBFAILED|SUBSKIPPED|SUBXFAIL)(.*?)\s*(?:\[\s*\d+%\])?$')
SUB_OUTCOMES = ('passed', 'failed', 'skipped', 'xfailed')
RECORD_SCHEMA = 'sx-subtest-record/1'
UNVERIFIABLE = 'UNVERIFIABLE'
# Registered historical archives (BETA2-AUD-05, beta.3): content digests = sha256 of the file with CRLF read as LF.
# kind "non-verbose": the console prints no subtest at all (count UNVERIFIABLE); kind "verbose summary-only": the
# console prints the subtest total but no per-subtest line (per-parent split UNVERIFIABLE). Closed list: new evidence
# is never added here (current runs carry a subtest record).
HISTORICAL_ARCHIVES = {
    ('da93ba7b2129387cd6905efcf93d8633f4d6d91c093007b6490b1c7fc843a52b',
     'c324e83a6b9ae3a5a4dc56cae7efe1ff20233a32d11c9b5ae197572b9eca3142'):
        ('beta.1 configured adapter run (docs/v1.4.0-beta.1/final_evidence/adapter/adapter_env.*)', 'non-verbose'),
    ('067ceeb6f4b1e624fc6b2b22c3c1fdbf681cf9cbaaae04df8be121666ff9d1cc',
     'd3bb197f88504b7b38ea871be0456029a5ccfb73ae5c3b99114c7c4c14446b56'):
        ('beta.2 configured adapter run2 (source-only, private raw files)', 'verbose summary-only'),
    ('09ae4cb58cdfaa8e02b3a8e55e022d6c4c760f6ba7874b4963946807ae4e3302',
     '87b946b325a7b9b4cf933724c9a2719152e63f8c9821f9f52a2c1217304f6a45'):
        ('beta.2 final configured adapter run, qualification mode (final_evidence/ata; private raw files)',
         'verbose summary-only'),
    ('cbf251fcc5de5016cfa0f1a7ed445cc7550e546e98843ac450a67a5f2724950a',
     '980893149d992d5d82f2a8b1f2f8895878d3f7ffd7b53d4115e7f42f3e2cfcda'):
        ('beta.2 final configured adapter run, qualification repeat (private raw files)', 'verbose summary-only'),
}
SUMMARY = re.compile(r'^=+ (.+) in [0-9.]+s(?: \([0-9:]+\))? =+\s*$')
WORDS = ('failed', 'passed', 'skipped', 'error', 'errors', 'xfailed', 'xpassed', 'deselected', 'warning', 'warnings',
         'rerun', 'subtests passed', 'subtests failed', 'subtests skipped')


def _node_id_at(parts: list[str], i: int, name: str, prefix: str) -> str:
    mod, klass, dirs = parts[i], '::'.join(parts[i + 1:]), parts[:i]
    pre = [x for x in prefix.replace('\\', '/').split('/') if x]
    k = max((k for k in range(min(len(dirs), len(pre)) + 1) if k == 0 or dirs[:k] == pre[-k:]), default=0)
    sub = ''.join(d + '/' for d in dirs[k:])
    return f'{prefix}{sub}{mod}.py::' + (klass + '::' if klass else '') + name


def node_id(tc: ET.Element, prefix: str, collected: list[str] | None = None) -> str:
    """pytest node id from classname + name (classname 'pkg.tests.test_x.Class' -> '<prefix>test_x.py::Class::name').
    BETA3-AUD-11: folders between the prefix's package and the module are kept ('qa.ata_adapter.tests.a.test_x.C' ->
    '<prefix>a/test_x.py::C::name'), so equal file names in two folders are two node ids.
    BETA3-RA-09: the classname does not say where the module ends ('tests.test_grp.test_b' is test_grp/test_b.py or
    test_grp.py::test_b): with the collection list the one split that is a collected node wins; without it (or when
    none / several match) the first 'test_' part is the module."""
    parts = (tc.get('classname') or '').split('.')
    name = tc.get('name') or ''
    if collected:
        cands = {_node_id_at(parts, i, name, prefix) for i in range(len(parts))}
        hit = [c for c in cands if any(c == x or c.endswith('/' + x) for x in collected)]
        if len(hit) == 1:
            return hit[0]
    i = next((j for j, p in enumerate(parts) if p.startswith('test_')), len(parts) - 1)
    return _node_id_at(parts, i, name, prefix) if parts and parts[0] else f'{prefix}.py::{name}'


def node_key(nid: str) -> str:
    """'<file name>::<rest>' of a node id, whatever folder prefix or separator the log used (index only: a log node id is
    matched to a testcase by its full path, see Roster.resolve)."""
    path, _, rest = nid.replace('\\', '/').partition('::')
    return path.rsplit('/', 1)[-1] + '::' + rest


class Roster:
    """BETA3-AUD-03: maps a node id written by a log, a subtest record or a declaration to exactly one testcase by its
    FULL path - the log's path must equal the testcase's node id or be a '/'-bounded suffix of it ('tests/test_x.py::C::t'
    and 'qa/ata_adapter/tests/test_x.py::C::t' are one node; 'evil/dir/test_x.py::C::t' is none). Never by file name."""

    def __init__(self, nodes: list[dict], prefix: str):
        self.prefix = prefix
        self.index: dict[str, list[str]] = {}
        for x in nodes:
            self.index.setdefault(node_key(x['node_id']), []).append(x['node_id'])

    def resolve(self, nid: str) -> str | None:
        full = nid.replace('\\', '/').lstrip('/')
        hits = [c for c in self.index.get(node_key(full), []) if c == full or c.endswith('/' + full)
                or full.endswith('/' + c)]
        return hits[0] if len(hits) == 1 else None

    def label(self, nid: str) -> str:
        """Short display id (the prefix removed): 'test_x.py::C::t', 'a/test_x.py::C::t'."""
        return nid[len(self.prefix):] if self.prefix and nid.startswith(self.prefix) else nid


def _no_duplicate_keys(pairs):
    keys = [k for k, _ in pairs]
    dup = sorted({k for k in keys if keys.count(k) > 1})
    if dup:
        raise ValueError(f'duplicate JSON keys {dup}')
    return dict(pairs)


def parse_console(text: str) -> dict:
    out = {'collected': None, 'summary': None, 'counts': {}, 'exit': None, 'summaries': 0, 'collected_lines': 0,
           'verbose': {}, 'subfailed': set(), 'sublines': [], 'subfailed_shown': set()}
    found = re.findall(r'collected (\d+) items?(?: / (\d+) deselected)?', text)
    out['collected_lines'] = len(found)
    if found:
        out['collected'] = int(found[0][0])
    for line in text.splitlines():
        s = SUMMARY.match(line.strip())
        if s and any(w in s.group(1) for w in ('passed', 'failed', 'skipped', 'error', 'no tests ran')):
            out['summary'] = s.group(1)
            out['summaries'] += 1
        v = VERBOSE.match(line.strip())
        if v:
            out['verbose'].setdefault(v.group(1).replace('\\', '/'), []).append(v.group(2))
        v = SUB_LINE.match(line.strip())
        if v:
            out['sublines'].append((v.group(1).replace('\\', '/'), v.group(3).strip(),
                                    {'SUBPASSED': 'passed', 'SUBFAILED': 'failed', 'SUBSKIPPED': 'skipped',
                                     'SUBXFAIL': 'xfailed'}[v.group(2)]))
            if v.group(2) == 'SUBFAILED':
                out['subfailed_shown'].add((v.group(1).replace('\\', '/'), v.group(3).strip()))
        v = SUBFAILED_SUMMARY.match(line.strip())
        if v:
            out['subfailed'].add(v.group(2).replace('\\', '/'))
            out['subfailed_shown'].add((v.group(2).replace('\\', '/'), v.group(1).strip()))
        elif SUBFAILED_LINE.match(line.strip()):
            out['subfailed'].add(SUBFAILED_LINE.match(line.strip()).group(1).replace('\\', '/'))
    out['subfailed'] = sorted(out['subfailed'])
    if out['summary']:
        for part in out['summary'].split(', '):
            m = re.match(r'(\d+) (.+)$', part.strip())
            if m and m.group(2) in WORDS:
                key = {'errors': 'error', 'warnings': 'warning'}.get(m.group(2), m.group(2))
                out['counts'][key] = int(m.group(1))
    m = re.findall(r'^EXIT=(-?\d+)', text, re.M)
    if m:
        out['exit'] = int(m[-1])
    return out


def read_csv(path: str | None, reasons: list[str] | None = None, what: str = 'file') -> list[dict]:
    """Rows of a CSV; a missing / unreadable file is a named reason (BETA3-RA-11: no traceback) when reasons is given."""
    if not path:
        return []
    try:
        with open(path, newline='', encoding='utf-8') as fh:
            return list(csv.DictReader(fh))
    except (OSError, UnicodeDecodeError, csv.Error) as e:
        if reasons is None:
            raise
        reasons.append(f'{what}: {Path(path).name} cannot be read ({type(e).__name__}); the run is not evidence without it')
        return []


def content_digest(data: bytes) -> str:
    """sha256 of a text evidence file with CRLF read as LF (a git checkout may convert line ends)."""
    return hashlib.sha256(data.replace(b'\r\n', b'\n')).hexdigest()


def historical_entry(xml_bytes: bytes, console_bytes: bytes):
    """(label, kind) of a registered historical archive, or None: identified by content only (lessons: a mode keyed on
    a self-declared label is a bypass)."""
    return HISTORICAL_ARCHIVES.get((content_digest(xml_bytes), content_digest(console_bytes)))


def read_subtest_record(path: str, reasons: list[str]) -> list[tuple[str, str, str]]:
    """Per-subtest records [(parent node key, subtest id, outcome)] from the plugin's JSON; malformed = named reason."""
    try:
        doc = json.loads(Path(path).read_text(encoding='utf-8'), object_pairs_hook=_no_duplicate_keys)
    except (OSError, ValueError) as e:
        reasons.append(f'subtests: the subtest record is unreadable, not JSON or has duplicate keys '
                       f'({type(e).__name__}: {str(e)[:120]})')
        return []
    if not isinstance(doc, dict) or doc.get('schema') != RECORD_SCHEMA or not isinstance(doc.get('subtests'), list) \
            or set(doc) != {'schema', 'pytest', 'count', 'subtests'}:
        reasons.append(f'subtests: the subtest record is not a {RECORD_SCHEMA} document (exact fields schema, pytest, '
                       'count, subtests)')
        return []
    out = []
    for i, x in enumerate(doc['subtests']):
        if not (isinstance(x, dict) and set(x) == {'parent', 'subtest', 'outcome'}
                and all(isinstance(x[k], str) for k in x) and x['parent']):
            reasons.append(f'subtests: subtest record entry {i} is malformed')
            continue
        out.append((x['parent'].replace('\\', '/'), x['subtest'], x['outcome']))
    if not isinstance(doc.get('count'), int) or isinstance(doc.get('count'), bool) or doc['count'] != len(doc['subtests']):
        reasons.append(f'subtests: the subtest record states count={doc.get("count")!r} but lists '
                       f'{len(doc["subtests"])} subtests (truncated or edited)')
    return out


def reconcile(xml_path: str, console_path: str, collect_path: str | None = None, skips_path: str | None = None,
              subtests_path: str | None = None, prefix: str = 'qa/ata_adapter/tests/', require_pass: bool = False,
              require_verbose: bool = False, mode: str | None = None, subtest_record: str | None = None,
              historical: bool | None = None, require_declaration: bool = False) -> dict:
    """historical: None = decided by the registry (content digests); True = the caller asserts a historical archive
    (rejected unless registered); False = treat as a current run even if registered (strictest).
    require_declaration (BETA3-AUD-03; the configured runner sets it): a current run with subtests must state the
    expected per-parent split (subtests_path) and the records must match it per parent."""
    reasons: list[str] = []
    if mode is not None and mode not in MODES:
        reasons.append(f'mode: unknown evidence mode {mode!r} (one of {MODES})')
    raw = Path(xml_path).read_bytes()
    raw_console = Path(console_path).read_bytes()
    text = raw_console.decode('utf-8', errors='replace')
    entry = historical_entry(raw, raw_console)
    if historical is True and entry is None:
        reasons.append('historical: not a registered historical archive (content digests of the XML and console are '
                       'not in HISTORICAL_ARCHIVES); a current run cannot be relabelled historical to avoid the '
                       'parent / subtest accounting')
    is_hist = entry is not None and historical is not False
    if is_hist and (mode == 'qualification' and entry[1] == 'non-verbose'):
        reasons.append('historical: a non-verbose historical archive cannot be a qualification run')
    if is_hist and subtest_record:
        reasons.append('historical: a subtest record given for a registered historical archive (it had none)')
    if not raw.rstrip().endswith(b'</testsuites>'):
        reasons.append('integrity: XML truncated (does not end with </testsuites>)')
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as e:
        return {'status': 'REJECTED', 'reasons': reasons + [f'integrity: XML not well-formed ({e})'], 'nodes': []}
    suites = [root] if root.tag == 'testsuite' else root.findall('testsuite')
    if root.tag not in ('testsuites', 'testsuite') or not suites:
        reasons.append('integrity: no <testsuite>')
    if root.tag == 'testsuites':
        stray = sorted({c.tag for c in root if c.tag != 'testsuite'})
        if stray:
            reasons.append(f'integrity: <testsuites> holds elements other than <testsuite>: {stray} (not counted)')
    for s in suites:
        odd = sorted({c.tag for c in s if c.tag not in SUITE_CHILDREN})
        if odd:
            reasons.append(f'integrity: suite {s.get("name")!r} holds unknown elements {odd}')
    # ---- nested totals
    keys = ('tests', 'failures', 'errors', 'skipped')
    head = Counter()
    for s in suites:
        for k in keys:
            v = s.get(k)
            if v is None or not v.isdigit():
                reasons.append(f'integrity: suite {s.get("name")!r} attribute {k}={v!r} is not a count')
            else:
                head[k] += int(v)
        if s.findall('testsuite'):
            reasons.append('nested: suites inside suites are not supported by this run layout')
    if root.tag == 'testsuites':
        for k in keys:
            if root.get(k) is not None and (not root.get(k).isdigit() or int(root.get(k)) != head[k]):
                reasons.append(f'nested: <testsuites> {k}={root.get(k)} differs from the sum over suites {head[k]}')
    # ---- roster and outcomes
    collected = None
    if collect_path:
        try:
            collected = [ln.strip().replace('\\', '/') for ln in Path(collect_path).read_text(
                encoding='utf-8', errors='replace').splitlines() if '::' in ln]
        except OSError as e:
            reasons.append(f'roster: the collection list cannot be read ({type(e).__name__})')
            collected, collect_path = [], None
    nodes, seen, reruns = [], Counter(), []
    for s in suites:
        for tc in s.findall('testcase'):
            if not tc.get('classname') or not tc.get('name'):
                reasons.append('integrity: a testcase without classname / name')
            nid = node_id(tc, prefix, collected)
            seen[nid] += 1
            tags = [c.tag for c in tc]
            outs = [t for t in tags if t in OUTCOME_TAGS]
            unknown = sorted({t for t in tags if t not in CASE_CHILDREN})
            if unknown:     # e.g. <Failure>: never read as "no outcome record" = passed
                reasons.append(f'outcomes: {nid} has unknown child elements {unknown}')
            for t in tags:
                if t in RERUN_TAGS:
                    reruns.append(nid)
            if len(outs) > 1:   # e.g. failure + error (teardown error after a failed call): not modelled, named
                reasons.append(f'outcomes: {nid} has several outcome records {outs}'); outcome = 'invalid'
            elif unknown:
                outcome = 'invalid'
            else:
                outcome = {'failure': 'failed', 'error': 'error', 'skipped': 'skipped'}.get(outs[0] if outs else '', 'passed')
                # BETA3-AUD-11: pytest writes an expected failure as <skipped type="pytest.xfail"> (console "xfailed")
                if outcome == 'skipped' and 'xfail' in (tc.find('skipped').get('type') or ''):
                    outcome = 'xfailed'
            msg = ''
            if outs:
                e = tc.find(outs[0])
                msg = ' '.join((e.get('message') or '').split())[:300]
            nodes.append({'node_id': nid, 'file': nid.split('::')[0], 'outcome': outcome, 'seconds': tc.get('time', ''), 'message': msg})
    dups = sorted(n for n, k in seen.items() if k > 1)
    if dups:
        reasons.append(f'roster: duplicate testcase {dups[:5]} ({len(dups)} node ids)')
    if not nodes:       # BETA3-AUD-11: "no tests ran" is not evidence of a run
        reasons.append('roster: the XML has no testcase (no test ran); an empty run is not evidence')
    if reruns:
        reasons.append(f'outcomes: rerun records present for {sorted(set(reruns))[:5]} (a rerun hides the first outcome)')
    n = Counter(x['outcome'] for x in nodes)
    con = parse_console(text)
    roster = Roster(nodes, prefix)
    by = {x['node_id']: x for x in nodes}
    # ---- subtests and the header. pytest 9 runs unittest subTest blocks as subtests: junitxml counts every subtest
    # report in the suite header but writes no element for it; the console counts a failing subtest as "failed", an
    # expected-failure subtest as "xfailed" and the passing ones as "N subtests passed" (verbose runs only); a node whose
    # call passed but whose subtest failed is a "passed" node report AND a <failure> element. An archived non-verbose run
    # states its passing subtests in a declaration file (node_id,count,evidence) instead.
    c = {k: con['counts'].get(k, 0) for k in ('passed', 'failed', 'skipped', 'error', 'xfailed', 'xpassed')}
    cp = c['passed'] + c['xpassed']             # a non-strict XPASS is a passed testcase in the XML
    sub = {k: con['counts'].get(f'subtests {k}', 0) for k in ('passed', 'failed', 'skipped')}
    sub_xfail = max(c['xfailed'] - n['xfailed'], 0)      # "xfailed" counts expected-failure testcases AND subtests
    n_reasons = len(reasons)
    declared = read_csv(subtests_path, reasons, 'subtests: the expected per-parent declaration')
    decl_unreadable = len(reasons) > n_reasons
    status, residual, records, per_parent = 'NONE', None, [], {}
    # BETA3-RB-09: parents with an outcome shape this accounting does not model get ONE named reason; the count
    # comparisons below (record vs console, header, per-node verbose words) are not made for them (they would contradict)
    unmodelled: set = set()
    unverifiable_scope = None
    node_reports = cp + c['failed'] + c['skipped'] + c['error'] + c['xfailed']
    if is_hist:
        label, kind = entry
        for d in declared:
            if by.get(d['node_id'], {}).get('outcome') != 'passed':
                reasons.append(f'header: declared subtests of {d["node_id"]} but that node is not a passed testcase')
            cnt = (d.get('count') or '').strip()
            if not ((cnt.isdigit() or cnt == UNVERIFIABLE) and (d.get('evidence') or '').strip()):
                reasons.append(f'header: subtest declaration of {d["node_id"]} lacks a count (a number or '
                               f'{UNVERIFIABLE}) or its evidence')
        if kind == 'non-verbose':
            if any(sub.values()) or con['sublines']:
                reasons.append('historical: archive registered as non-verbose but its console reports subtests')
            residual = head['tests'] - node_reports if con['summary'] is not None else None
            if declared and residual is not None:
                stated = [(d.get('count') or '').strip() for d in declared]
                if all(x.isdigit() for x in stated) and sum(map(int, stated)) != residual:
                    reasons.append(f'header: declared subtests total {sum(map(int, stated))} but the header residual '
                                   f'of this historical archive is {residual}')
                if residual < 0:
                    reasons.append(f'header: negative header residual {residual}')
                sub['passed'] = max(residual, 0)    # only to close the header equation; reported as UNVERIFIABLE
            if residual and not declared:
                reasons.append(f'historical: {residual} unaccounted header entries; a historical archive needs a '
                               'declaration naming its subTest parents (count UNVERIFIABLE or the stated number)')
            status = 'UNVERIFIABLE' if residual else 'NONE'
            unverifiable_scope = 'subtest count (non-verbose console)' if residual else None
        else:   # verbose summary-only: total verified by the summary, per-parent split UNVERIFIABLE (BETA3-AUD-11)
            if declared and any(sub.values()):
                reasons.append('header: subtests both in the console and in a declaration file')
            status = 'UNVERIFIABLE' if any(sub.values()) else 'NONE'
            unverifiable_scope = ('per-parent split (the subtest total is verified by the console summary; no '
                                  'per-subtest line was printed)') if any(sub.values()) else None
    else:
        raw_records = read_subtest_record(subtest_record, reasons) if subtest_record else list(con['sublines'])
        source = 'record' if subtest_record else 'console lines'
        excess = head['tests'] - len(nodes)
        failed_impl = node_reports - len(nodes) - sub_xfail
        # BETA3-AUD-03: the expected per-parent split (declaration: node_id,count,evidence; tools/ata_configured/
        # subtest_declaration.py derives it from the tested tree's source) - resolved to testcases by full path
        want_p, want_ids, decl_bad = {}, {}, False
        for d in declared:
            cnt = (d.get('count') or '').strip()
            if not cnt.isdigit():
                reasons.append(f'subtests: declaration of {d["node_id"]} has count {cnt!r}; a current run '
                               f'needs an exact expected count ({UNVERIFIABLE} only for registered historical '
                               'archives)')
                decl_bad = True
                continue
            tgt = roster.resolve(d['node_id'])
            if tgt is None:
                reasons.append(f'subtests: the declaration names {d["node_id"]}, which is not (exactly one) testcase')
                decl_bad = True
                continue
            want_p[tgt] = want_p.get(tgt, 0) + int(cnt)
            if (d.get('ids') or '').strip():        # BETA3-RA-12: the expected subtest ids (derived from the source)
                try:
                    got_ids = json.loads(d['ids'])
                    assert isinstance(got_ids, list) and all(isinstance(x, str) for x in got_ids)
                    assert len(got_ids) == int(cnt)
                except (ValueError, AssertionError):
                    reasons.append(f'subtests: declaration of {d["node_id"]} has an ids cell that is not a JSON list of '
                                   f'{cnt} strings')
                    decl_bad = True
                    continue
                want_ids.setdefault(tgt, Counter()).update(got_ids)
            elif require_declaration and int(cnt):
                reasons.append(f'subtests: declaration of {d["node_id"]} states no subtest ids; a current run is '
                               'verified id by id (tools/ata_configured/subtest_declaration.py writes them)')
                decl_bad = True
        expect_any = any(k and by[p]['outcome'] in ('passed', 'failed') for p, k in want_p.items())
        has_sub = bool(raw_records) or any(sub.values()) or excess > 0 or failed_impl > 0 or sub_xfail > 0 \
            or expect_any or decl_bad
        if has_sub:
            status = 'RECONCILED'
            if not raw_records:
                status = 'REJECTED'
                reasons.append(f'subtests: the run reports subtests (header excess {excess} over {len(nodes)} '
                               f'testcases, console {sub}) but has no per-parent subtest record; a current run must '
                               'record each subtest (--subtest-record from tools/ata_configured/sx_subtest_record.py)')
            if require_declaration and not declared and not decl_unreadable:
                reasons.append('subtests: no expected per-parent declaration (--subtests); the per-parent split of a '
                               'current run is verified against the declaration derived from the tested source '
                               '(tools/ata_configured/subtest_declaration.py)')
            ids = Counter((p, i) for p, i, _ in raw_records)
            dup = sorted(f'{p} [{i}]' for (p, i), k in ids.items() if k > 1)
            if dup:
                reasons.append(f'subtests: duplicate subtest ids {dup[:5]} ({len(dup)})')
            for p, i, o in raw_records:
                tgt = roster.resolve(p)
                if tgt is None:
                    reasons.append(f'subtests: {p} [{i}] names a parent that is not a testcase')
                records.append((tgt or p, i, o))
                per_parent.setdefault(tgt or p, Counter())[o] += 1
                if o not in SUB_OUTCOMES:
                    reasons.append(f'subtests: {p} [{i}] has unknown outcome {o!r}')
            for p, k in per_parent.items():
                po = by.get(p, {}).get('outcome')
                if po is not None and po not in ('passed', 'failed') or k['skipped'] or k['xfailed']:
                    # BETA3-RA-12: an expected-failure / skipped parent that ran subtests, or a subtest that skipped or
                    # xfailed, is reported inconsistently by pytest's XML and console: one named reason, no count claims
                    unmodelled.add(p)
                    reasons.append(f'subtests: parent {roster.label(p)} ({po} testcase, subtests {dict(k)}) is an '
                                   'outcome shape this accounting does not model (expected-failure or skipped parent '
                                   'with subtests, or a skipped / xfailed subtest): not evidence')
                    continue
                if k['failed'] and po not in (None, 'failed'):
                    reasons.append(f'subtests: parent {roster.label(p)} has {k["failed"]} failed subtest(s) but its '
                                   f'testcase is {po}')
            rec = Counter(o for _, _, o in records)
            if records and not unmodelled and (rec['passed'] != sub['passed'] or rec['failed'] != max(failed_impl, 0)
                            or rec['skipped'] != sub['skipped'] or rec['xfailed'] != sub_xfail):
                reasons.append(f'subtests: per-parent {source} give {dict(rec)} but the console summary gives '
                               f'{sub["passed"]} passed / {max(failed_impl, 0)} failed (implied) / {sub["skipped"]} '
                               f'skipped / {sub_xfail} xfailed subtests')
            if records and not unmodelled and len(records) != excess:
                reasons.append(f'subtests: {len(records)} recorded subtests but the JUnit header counts {excess} '
                               f'beyond its {len(nodes)} testcases')
            shown_p = {roster.resolve(x) or x for x in con['subfailed']}
            if subtest_record and shown_p and shown_p != {p for p, k in per_parent.items() if k['failed']}:
                reasons.append('subtests: SUBFAILED console lines and the record name different parents')
            if declared:
                got_p = {p: sum(k.values()) for p, k in per_parent.items()}
                rec_ids: dict[str, Counter] = {}
                for p, i, _ in records:
                    rec_ids.setdefault(p, Counter())[i] += 1
                for p in sorted((set(want_p) | set(got_p)) - unmodelled):
                    po = by.get(p, {}).get('outcome')
                    want, got = want_p.get(p, 0), got_p.get(p, 0)
                    if po in ('skipped', 'xfailed'):        # the parent did not run its loop
                        want = 0
                    ok = got <= want if po in ('failed', 'error') else got == want   # a failure may stop a loop
                    if not ok:
                        reasons.append(f'subtests: parent {roster.label(p)} declares {want_p.get(p, 0)} subtests but '
                                       f'{got} are recorded ({po or "no such"} testcase; per-parent split does not '
                                       'match the declaration)')
                    if p in want_ids and po not in ('skipped', 'xfailed'):  # BETA3-RA-12: ids, not only counts
                        have = rec_ids.get(p, Counter())
                        extra, miss = have - want_ids[p], want_ids[p] - have
                        if extra or (miss and po not in ('failed', 'error')):
                            reasons.append(f'subtests: parent {roster.label(p)}: recorded subtest ids differ from the '
                                           f'source declaration (not declared {sorted(extra)[:3]}, not recorded '
                                           f'{sorted(miss)[:3]})')
    want, failed_sub = None, None
    if con['summary'] is None:
        reasons.append('console: no pytest summary line (truncated or not a pytest log)')
    elif unmodelled:
        pass        # BETA3-RB-09: the counts of an unmodelled shape are inconsistent by construction (named above)
    else:
        want = {'tests': node_reports + sum(sub.values()),
                'failures': c['failed'] + sub['failed'], 'errors': c['error'],
                'skipped': c['skipped'] + c['xfailed'] + sub['skipped']}
        for k in keys:
            if head[k] != want[k]:
                reasons.append(f'header: {k}={head[k]} but the console outcomes and the accounted subtests give {want[k]}'
                               + (f' (unaccounted difference {head[k] - want[k]})' if k == 'tests' else ''))
        # elements vs console: failed subtests = node reports beyond the elements; each needs a SUBFAILED line
        failed_sub = node_reports - len(nodes) - sub_xfail
        shown = len(con['subfailed_shown'])
        k_sub = cp - n['passed']      # nodes whose call passed but a subtest failed (<failure> element)
        if (c['skipped'], c['error']) != (n['skipped'], n['error']) or c['xfailed'] < n['xfailed'] or failed_sub < 0 \
                or failed_sub > shown or not (0 <= k_sub <= min(failed_sub, n['failed'])):
            reasons.append(f'console: summary {c} differs from the per-node outcomes {dict(n)}'
                           f' (failed subtests implied {failed_sub}, SUBFAILED lines {shown})')
        if con['counts'].get('rerun'):
            reasons.append(f'console: {con["counts"]["rerun"]} reruns')
    if con['summaries'] > 1:
        reasons.append(f'console: {con["summaries"]} pytest summary lines (one run, one summary)')
    if con['collected_lines'] > 1:
        reasons.append(f'console: {con["collected_lines"]} "collected N items" lines (one run, one collection)')
    # per-node verbose lines (pytest -v) against each testcase's outcome
    if con['verbose'] or require_verbose:
        verbose, extra_v = {}, []
        for k, words in con['verbose'].items():
            tgt = roster.resolve(k)
            if tgt is None:
                extra_v.append(k)
            else:
                verbose.setdefault(tgt, []).extend(words)
        subfailed = {roster.resolve(x) for x in con['subfailed']}
        missing_v = sorted(roster.label(k) for k in by if k not in verbose)
        if missing_v:
            reasons.append(f'console: no verbose line for {len(missing_v)} testcase(s) {missing_v[:5]}')
        if extra_v:
            reasons.append(f'console: verbose lines for nodes that are not testcases {sorted(extra_v)[:5]}')
        word = {'passed': ('PASSED', 'XPASS'), 'failed': ('FAILED',), 'skipped': ('SKIPPED',), 'error': ('ERROR',),
                'xfailed': ('XFAIL',)}
        bad = []
        for k, x in by.items():
            words = verbose.get(k)
            if not words or k in unmodelled:
                continue
            if x['outcome'] == 'error':         # a teardown error follows the call's own line
                ok = words[-1] == 'ERROR' and len(words) <= 2
            elif x['outcome'] == 'failed' and words == ['PASSED']:      # the call passed, a subtest failed
                ok = k in subfailed
            else:
                ok = len(words) == 1 and words[0] in word.get(x['outcome'], ())
            if not ok:
                bad.append(f'{roster.label(k)} XML {x["outcome"]} / console {words}')
        if bad:
            reasons.append(f'console: per-node outcomes differ between the XML and the verbose lines: {bad[:5]}')
    if con['collected'] is None:
        reasons.append('console: no "collected N items" line')
    elif con['collected'] - con['counts'].get('deselected', 0) != len(nodes):
        reasons.append(f'console: collected {con["collected"]} items but the XML has {len(nodes)} testcases')
    if con['exit'] is not None and (con['exit'] == 0) != (n['failed'] + n['error'] + n['invalid'] == 0):
        reasons.append(f'console: EXIT={con["exit"]} contradicts {n["failed"]} failed / {n["error"]} errors')
    # ---- collection list (pytest --collect-only -q)
    if collect_path:
        col = [roster.resolve(c) or (c[c.index(prefix):] if prefix and prefix in c else c) for c in collected]
        if len(col) != len(set(col)):
            reasons.append('roster: the collection list has duplicate node ids')
        miss, extra = sorted(set(col) - set(seen)), sorted(set(seen) - set(col))
        if miss or extra:
            reasons.append(f'roster: collection and XML differ (collected not in XML {miss[:5]}, XML not collected {extra[:5]})')
    # ---- skips (an expected failure is justified by its xfail reason or by a skips.csv row)
    just = {r['node_id']: (r.get('justification') or '').strip() for r in read_csv(skips_path, reasons, 'skips')}
    qnode = next((x for x in nodes if node_key(x['node_id']) == QUALIFICATION_NODE), None)
    if mode == 'source-only' and qnode is not None and qnode['outcome'] == 'skipped':
        just.setdefault(qnode['node_id'], 'SOURCE-ONLY run (ATA_REQUIRE_FROZEN not 1): frozen evidence not required; '
                                          'this run is not qualification evidence')
    if mode == 'qualification' and (qnode is None or qnode['outcome'] != 'passed'):
        reasons.append(f'mode: a qualification run requires {QUALIFICATION_NODE} PASSED, found '
                       f'{qnode["outcome"] if qnode else "no such testcase"}')
    for x in nodes:
        if x['outcome'] == 'skipped':
            x['skip_justification'] = just.get(x['node_id'], '')
            if not x['skip_justification']:
                reasons.append(f'skips: {x["node_id"]} skipped without an individual justification')
        elif x['outcome'] == 'xfailed':
            x['skip_justification'] = just.get(x['node_id'], '') or (f'xfail: {x["message"]}' if x['message'] else '')
            if not x['skip_justification']:
                reasons.append(f'skips: {x["node_id"]} is an expected failure without a reason or justification')
    for nid in just:
        if not any(x['node_id'] == nid and x['outcome'] in ('skipped', 'xfailed') for x in nodes):
            reasons.append(f'skips: justification for {nid}, which did not skip')
    if require_pass and (n['failed'] or n['error'] or n['invalid']):
        reasons.append(f'outcomes: {n["failed"]} failed / {n["error"]} errors (--require-pass)')
    return {'status': 'REJECTED' if reasons else 'ACCOUNTED', 'reasons': reasons, 'evidence_mode': mode,
            'qualifying': mode == 'qualification' and not reasons,
            'header': dict(head), 'expected_header': want, 'testcases': len(nodes), 'outcomes': dict(n),
            'subtests': None if status == 'UNVERIFIABLE' and residual is not None else sub, 'failed_subtests': failed_sub,
            'subtest_source': ('historical declaration (unverifiable)' if is_hist and declared else
                               'historical console summary' if is_hist else
                               'record' if subtest_record else 'console'),
            'subtest_status': status, 'subtest_unverifiable_scope': unverifiable_scope,
            'historical_archive': entry[0] if is_hist else None,
            'unverifiable_subtest_residual': residual if status == 'UNVERIFIABLE' else None,
            'declared_subtests': declared if is_hist else None,
            'expected_subtests_per_parent': None if is_hist or not declared else
            {roster.label(p): k for p, k in sorted(want_p.items())},
            'subtests_per_parent': {roster.label(p): dict(k) for p, k in sorted(per_parent.items())},
            'console': {k: (sorted(v) if isinstance(v, set) else v) for k, v in con.items()}, 'nodes': nodes}


def main(argv=None) -> int:
    a = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    a.add_argument('--xml', required=True); a.add_argument('--console', required=True); a.add_argument('--collect')
    a.add_argument('--skips'); a.add_argument('--subtests'); a.add_argument('--prefix', default='qa/ata_adapter/tests/')
    a.add_argument('--nodes-csv'); a.add_argument('--json'); a.add_argument('--require-pass', action='store_true')
    a.add_argument('--require-verbose', action='store_true'); a.add_argument('--mode', choices=MODES)
    a.add_argument('--subtest-record', help='per-parent subtest record (JSON, tools/ata_configured/sx_subtest_record.py)')
    a.add_argument('--require-subtest-declaration', action='store_true',
                   help='a current run with subtests must match the --subtests per-parent declaration (BETA3-AUD-03)')
    h = a.add_mutually_exclusive_group()
    h.add_argument('--historical', dest='historical', action='store_const', const=True,
                   help='assert a registered historical archive (rejected otherwise)')
    h.add_argument('--current', dest='historical', action='store_const', const=False,
                   help='treat as a current run even when registered (strictest)')
    try:
        args = a.parse_args(argv)
    except SystemExit as e:
        return 0 if e.code == 0 else 64
    r = reconcile(args.xml, args.console, args.collect, args.skips, args.subtests, args.prefix, args.require_pass,
                  args.require_verbose, args.mode, args.subtest_record, args.historical,
                  args.require_subtest_declaration)
    if args.nodes_csv:
        with open(args.nodes_csv, 'w', newline='', encoding='utf-8') as fh:
            w = csv.DictWriter(fh, ['node_id', 'file', 'outcome', 'seconds', 'message', 'skip_justification'], extrasaction='ignore')
            w.writeheader()
            for x in sorted(r['nodes'], key=lambda x: x['node_id']):
                w.writerow(x)
    if args.json:
        Path(args.json).write_text(json.dumps({k: v for k, v in r.items() if k != 'nodes'}, indent=2), encoding='utf-8')
    label = {'source-only': ' (SOURCE-ONLY, NON-QUALIFYING)', 'qualification': ' (QUALIFICATION RUN)'}.get(args.mode, '')
    print(f"{r['status']}{label}: {r.get('testcases')} testcases {r.get('outcomes')}, header {r.get('header')}, subtests {r.get('subtests')} ({r.get('subtest_source')}; {r.get('subtest_status')})"
          + (f", unverifiable residual {r['unverifiable_subtest_residual']} [{r['historical_archive']}]"
             if r.get('unverifiable_subtest_residual') is not None else ''))
    for x in r['reasons']:
        print('  -', x)
    return 0 if r['status'] == 'ACCOUNTED' else 1


if __name__ == '__main__':
    sys.exit(main())
