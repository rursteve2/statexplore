"""OFFLINE round of the StatExplore v1.6.0 qualification runner FQ160 (OWN-160-02; protocol G4 Part B, binding
docs/v1.6.0/binding/PERF_OFFLINE_PROTOCOL.md). Derived from the F151 pair f151_offline.py / SX151_Offline_Firewall.ps1;
adds the disk inventory of every bundled executable, the three-step positive network control, the effective
(ActiveStore) rule record, the before / during / after firewall state record and a path-scoped socket monitor.

Self-contained (standard library only) so that the verifier and the synthetic tests run anywhere; Windows-only
actions are guarded.

  python f160_offline.py round --portable-zip P --kit-zip K   run the round (Run_Offline_F160.cmd); ONE elevation prompt
  python f160_offline.py round ... --no-elevate                never prompts: proves the BLOCKED path (no rule created)
  python f160_offline.py --cleanup <stamp>                     remove ONLY rules SX160-OFFLINE-<stamp>-* (killed run)
  python f160_offline.py inventory --portable DIR              print the disk inventory (contract format, for binding)
  python f160_offline.py preflight --portable DIR --out DIR    non-elevated dry run (inventory, state, -WhatIf, control 1)
  python f160_offline.py verify SESSION_DIR_OR_ZIP             independent re-check of a session's evidence
  python f160_offline.py probe|workload ...                    internal: called by the elevated PowerShell stage

Elevation design: the .cmd is started from a NORMAL prompt. All unprivileged work (input hashes, extraction,
inventory, packaging, verification) runs in this process; exactly ONE elevated PowerShell (offline/SX160_Offline_Firewall.ps1,
its SHA-256 pinned in the contract and checked before the prompt) is started with Start-Process -Verb RunAs -Wait.
That single elevated process owns every rule from creation to verified removal (try/finally), so no rule can outlive
it except through a kill, for which --cleanup <stamp> exists. If the console is already elevated the same script runs
directly (still one elevated process, no second prompt). Declined prompt / not elevated => BLOCKED, never PASS.
"""
from __future__ import annotations

import argparse
import base64
import csv
import datetime
import hashlib
import io
import json
import os
import re
import shutil
import socket
import stat
import subprocess
import sys
import time
import uuid
import zipfile
from pathlib import Path

VERSION = '1.0.0-F160.0'
ROOT = Path(__file__).resolve().parent
PS1 = ROOT / 'offline' / 'SX160_Offline_Firewall.ps1'
CONTRACT = ROOT / 'contracts' / 'offline_f160.json'
RUNS = ROOT / 'OfflineRuns'            # not 'offline' (NTFS is case-insensitive; that is the script folder)
RESULTS = ROOT / 'Results'
PREFIX = 'SX160-OFFLINE-'
STAMP = re.compile(r'^\d{8}_\d{6}_[0-9a-f]{8}$')
RULE_NAME = re.compile(r'^SX160-OFFLINE-(\d{8}_\d{6}_[0-9a-f]{8})-(\d+)$')
UNBOUND = '@@UNBOUND'
EXEC_EXT = ('.exe', '.com')

# Named reasons. BLOCKING ones mean "the round could not be executed" (status BLOCKED, never PASS) when no rule was
# created; every other reason (or any reason once a rule exists) makes the round FAIL.
REASONS = {
    'UNBOUND_PLACEHOLDER': 'the contract still holds @@UNBOUND placeholders (bind it for the candidate first)',
    'CONTRACT_MISMATCH': 'the PowerShell stage / inputs differ from the bound contract',
    'NOT_ELEVATED': 'no elevated session (prompt declined or not requested): no rule was created',
    'STALE_RULES': 'SX160-OFFLINE-* rules of an earlier run exist (run --cleanup <stamp>)',
    'INVENTORY_MISMATCH': 'the executables found on disk differ from the contract list (round refused)',
    'CONTROL1_HOST_OFFLINE': 'positive control 1: the bundled probe could not connect before any rule existed',
    'MONITOR_NOT_STARTED': 'the socket monitor did not start before the rules',
    'EVIDENCE_INVALID': 'a required record is missing, malformed or out of sequence',
    'RULE_MISSING': 'a contract program has no created rule',
    'RULE_DUPLICATE': 'a contract program has more than one rule',
    'RULE_EXTRA': 'a rule outside the contract programs exists with the SX160 prefix / appeared during the round',
    'RULE_NAME': 'a rule is not named SX160-OFFLINE-<stamp>-<n>',
    'RULE_NOT_VERIFIED': 'a rule is not present / not an enabled outbound block of the exact program in the ActiveStore',
    'RULE_NARROWED': 'a rule has a port / address / protocol / interface / service / user / profile filter',
    'GPO_OVERRIDE': 'the effective profile ignores local firewall rules (AllowLocalFirewallRules = False)',
    'CONTROL_FAILED': 'positive control 2 or 3 did not give the required outcome',
    'WORKLOAD_FAILED': 'a workload step failed, a workflow item is uncovered, or a process survived',
    'MONITOR_INVALID': 'the socket monitor record is missing, stalled or does not cover the blocked window',
    'MONITOR_CONNECTION': 'a process under the portable held an external connection while blocked',
    'RULE_NOT_REMOVED': 'a created rule was not removed / its absence was not verified',
    'UNRELATED_STATE_CHANGED': 'unrelated rules or firewall profile settings differ before vs after',
}
BLOCKING = {'UNBOUND_PLACEHOLDER', 'NOT_ELEVATED', 'STALE_RULES', 'INVENTORY_MISMATCH', 'CONTROL1_HOST_OFFLINE',
            'MONITOR_NOT_STARTED', 'CONTRACT_MISMATCH'}
# Exact values every created rule must show in the ActiveStore (program path is checked separately).
RULE_ANY = {k: 'Any' for k in ('profile', 'protocol', 'local_port', 'remote_port', 'icmp_type', 'dynamic_target',
                                'local_address', 'remote_address', 'interface_type', 'interface_alias', 'service',
                                'local_user', 'remote_user', 'remote_machine')}
RULE_ANY.update(authentication='NotRequired', encryption='NotRequired')
MONITOR_HEADER = ['time', 'phase', 'pid', 'image_rel', 'proto', 'local', 'remote', 'state', 'class']
SEQUENCE = ('monitor_started', 'probe1_end', 'rules_created', 'rules_verified', 'probe2_end', 'workload_start',
            'workload_end', 'rules_removed', 'probe3_end')


class Refused(ValueError):
    def __init__(self, reason: str, detail: str):
        assert reason in REASONS, reason
        self.reason = reason
        super().__init__(f'REFUSED[{reason}]: {detail}')


def refuse(reason: str, detail: str):
    raise Refused(reason, detail)


# --------------------------------------------------------------------------------------------------- small helpers
def sha256(p) -> str:
    h = hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def now() -> str:
    return datetime.datetime.now().astimezone().isoformat()


def parse_time(s) -> datetime.datetime:
    """ISO 8601 as written by PowerShell 'o' (7 fractional digits) or Python; aware datetimes only."""
    if not isinstance(s, str):
        raise ValueError(f'not a timestamp: {s!r}')
    m = re.match(r'^(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(\.\d+)?(Z|[+-]\d\d:\d\d)$', s.strip())
    if not m:
        raise ValueError(f'not an ISO timestamp with offset: {s!r}')
    frac = (m.group(2) or '.0')[1:7].ljust(6, '0')
    tz = '+00:00' if m.group(3) == 'Z' else m.group(3)
    return datetime.datetime.fromisoformat(f'{m.group(1)}.{frac}{tz}')


def dump(p, obj):
    Path(p).write_text(json.dumps(obj, indent=2, default=str, allow_nan=False) + '\n', encoding='utf-8')


def load_json(p):
    return json.loads(Path(p).read_text(encoding='utf-8-sig'))


def as_list(x) -> list:
    """PowerShell ConvertTo-Json writes an empty array as null and a 1-element pipeline result as the element."""
    if x is None:
        return []
    return list(x) if isinstance(x, list) else [x]


def is_elevated() -> bool:
    if os.name != 'nt':
        return False
    try:
        import ctypes
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:  # noqa: BLE001 - unknown elevation is NOT elevated
        return False


# ------------------------------------------------------------------------------------------------------- contract
def load_contract(path: Path = CONTRACT) -> dict:
    return load_json(path)


def unbound_paths(obj, path='') -> list[str]:
    """Every JSON path whose value (or list item) is an @@UNBOUND placeholder."""
    out = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            out += unbound_paths(v, f'{path}.{k}' if path else k)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            out += unbound_paths(v, f'{path}[{i}]')
    elif isinstance(obj, str) and obj.startswith(UNBOUND):
        out.append(path)
    return out


def require_bound(c: dict):
    u = unbound_paths({k: v for k, v in c.items() if not k.startswith('reference_')})
    if u:
        refuse('UNBOUND_PLACEHOLDER', f'{len(u)} placeholder(s): {u[:8]}')
    if not (isinstance(c.get('programs'), list) and c['programs'] and all(isinstance(x, str) for x in c['programs'])):
        refuse('UNBOUND_PLACEHOLDER', 'programs is not a bound list of relative paths')


def kit_cases(c: dict) -> list[str]:
    """Inherited subset + every bound v1.6 case id (a topic may name several ids, comma-separated), order kept."""
    out = []
    for x in c['kit']['inherited_subset'].split(',') + [i for v in c['kit']['v160_cases'].values() for i in str(v).split(',')]:
        x = x.strip()
        if x and x not in out:
            out.append(x)
    return out


# ------------------------------------------------------------------------------------------------------ inventory
def inventory(portable: Path) -> list[str]:
    """Every *.exe / *.com under the portable (case-insensitive extension), relative with '/', ordinal-sorted —
    the same list the PowerShell stage computes independently from disk."""
    root = Path(portable)
    if not (root / 'StatExplore.exe').is_file():
        refuse('INVENTORY_MISMATCH', f'{root} is not a portable folder (StatExplore.exe absent)')
    found = []
    for dirpath, _dirs, files in os.walk(root):
        for f in files:
            if f.lower().endswith(EXEC_EXT):
                found.append((Path(dirpath) / f).relative_to(root).as_posix())
    return sorted(found)


def inventory_check(found: list[str], programs: list[str]) -> dict:
    """Exact, case-sensitive list equality (the contract is frozen from the candidate's disk)."""
    missing = sorted(set(programs) - set(found))
    extra = sorted(set(found) - set(programs))
    if missing or extra or len(found) != len(set(found)) or sorted(found) != sorted(programs):
        refuse('INVENTORY_MISMATCH', f'missing on disk {missing}, not in contract {extra}')
    return {'programs': len(programs)}


# ---------------------------------------------------------------------------------------------- positive control
def probe_r_source(host: str, port: int, timeout_s: int) -> str:
    """The 5-line R probe run by the BUNDLED R/bin/x64/Rscript.exe. Holds the socket 2.5 s so the monitor can see it."""
    if not re.fullmatch(r'[A-Za-z0-9.-]+', host):
        raise ValueError('probe host must be a plain DNS name')
    return (f'h <- "{host}"; p <- {int(port)}L; t0 <- Sys.time()\n'
            f'r <- tryCatch({{ con <- socketConnection(h, p, open = "r+b", blocking = TRUE, timeout = {int(timeout_s)}); '
            f'Sys.sleep(2.5); close(con); "CONNECTED" }},\n'
            f'  error = function(e) paste("ERROR:", conditionMessage(e)), warning = function(w) paste("ERROR:", conditionMessage(w)))\n'
            f'cat(sprintf("SXPROBE|%s|%d|%s|%.3f\\n", h, p, gsub("[\\r\\n|]", " ", r), as.numeric(difftime(Sys.time(), t0, units = "secs"))))\n'
            f'quit(save = "no", status = if (identical(r, "CONNECTED")) 0L else 1L)\n')


PROBE_LINE = re.compile(r'^SXPROBE\|([^|]+)\|(\d+)\|([^|]*)\|([0-9.]+)\s*$', re.M)


def classify_probe(exit_code, stdout: str, host: str, port: int) -> dict:
    """CONNECTED / ERROR only when R itself ran the probe and printed its line with the matching exit status;
    anything else (R did not start, crashed, timed out, wrong host) is INVALID — never a 'failed connection'."""
    m = PROBE_LINE.findall(stdout or '')
    if len(m) != 1 or m[0][0] != host or int(m[0][1]) != int(port):
        return {'outcome': 'INVALID', 'message': f'no single SXPROBE line for {host}:{port}'}
    msg = m[0][2].strip()
    if msg == 'CONNECTED' and exit_code == 0:
        return {'outcome': 'CONNECTED', 'message': msg, 'elapsed_r_s': float(m[0][3])}
    if msg.startswith('ERROR:') and exit_code == 1:
        return {'outcome': 'ERROR', 'message': msg, 'elapsed_r_s': float(m[0][3])}
    return {'outcome': 'INVALID', 'message': f'inconsistent line / exit: {msg!r} exit {exit_code}'}


def control_connect(host: str, port: int, timeout_s: float) -> dict:
    """The unblocked control executable: this runner's own python.exe opening a TCP connection."""
    t0 = time.monotonic()
    try:
        with socket.create_connection((host, port), timeout=timeout_s):
            out = {'outcome': 'CONNECTED', 'message': 'CONNECTED'}
    except OSError as e:
        out = {'outcome': 'ERROR', 'message': f'{type(e).__name__}: {e}'}
    out.update(elapsed_s=round(time.monotonic() - t0, 3), executable='python.exe (runner, not blocked)',
               python=Path(sys.executable).name)
    return out


def clean_r_env() -> dict:
    env = dict(os.environ)
    for k in ('R_HOME', 'R_LIBS', 'R_LIBS_SITE', 'R_LIBS_USER', 'R_PROFILE', 'R_ENVIRON', 'R_PROFILE_USER',
              'R_ENVIRON_USER', 'PYTHONPATH'):
        env.pop(k, None)
    return env


def run_probe(step: int, portable: Path, c: dict, out: Path) -> dict:
    pr = c['probe']
    src = probe_r_source(pr['host'], pr['port'], pr['timeout_s'])
    rfile = out.with_name(f'probe_step{step}.R')
    rfile.write_text(src, encoding='utf-8')
    rscript = Path(portable) / pr['rscript_rel']
    rec = {'step': step, 'host': pr['host'], 'port': pr['port'], 'timeout_s': pr['timeout_s'],
           'rscript_rel': pr['rscript_rel'], 'probe_r_sha256': sha256(rfile), 'started': now()}
    t0 = time.monotonic()
    try:
        # Rscript.exe starts Rterm.exe: on a timeout the whole tree is killed (no orphaned R process)
        p = subprocess.Popen([str(rscript), '--vanilla', str(rfile)], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             text=True, env=clean_r_env(), cwd=str(out.parent))
        try:
            so, se = p.communicate(timeout=pr['timeout_s'] + 50)
            b = classify_probe(p.returncode, so, pr['host'], pr['port'])
            b.update(exit=p.returncode, stdout=so[-2000:], stderr=se[-2000:])
        except subprocess.TimeoutExpired:
            kill_tree(p.pid)
            p.communicate(timeout=30)
            b = {'outcome': 'INVALID', 'message': 'probe process timed out (tree killed)', 'exit': None}
    except OSError as e:
        b = {'outcome': 'INVALID', 'message': f'probe not started: {e}', 'exit': None}
    b['elapsed_s'] = round(time.monotonic() - t0, 3)
    rec['bundled'] = b
    rec['control'] = control_connect(pr['host'], pr['port'], pr['timeout_s'])
    rec['finished'] = now()
    dump(out, rec)
    return rec


# -------------------------------------------------------------------------------------------------- socket monitor
def parse_monitor_csv(text: str) -> list[dict]:
    rows = list(csv.reader(io.StringIO(text.lstrip('\ufeff'))))
    if not rows or rows[0] != MONITOR_HEADER:
        raise ValueError(f'monitor header {rows[0] if rows else None} != {MONITOR_HEADER}')
    out = []
    for r in rows[1:]:
        if not r:
            continue
        if len(r) != len(MONITOR_HEADER):
            raise ValueError(f'malformed monitor row {r}')
        out.append(dict(zip(MONITOR_HEADER, r)))
    return out


def monitor_findings(rows: list[dict], t_from, t_to, max_gap_s: float) -> dict:
    """Recomputed from the raw rows: samples in the BLOCKED phase must cover [t_from, t_to] without a gap above
    max_gap_s; any EXTERNAL_CONNECTED row in the BLOCKED phase is a successful connection by a blocked process."""
    samples = [r for r in rows if r['proto'] == 'SAMPLE']
    ends = [r for r in rows if r['proto'] == 'END']
    blocked = [parse_time(r['time']) for r in samples if r['phase'] == 'BLOCKED']
    problems = []
    if len(ends) != 1:
        problems.append('monitor END row missing (monitor did not stop cleanly)')
    elif ends[0]['class'] not in ('unreadable=', ''):
        problems.append(f'processes with a monitored name whose image path was unreadable: {ends[0]["class"]}')
    if not blocked:
        problems.append('no monitor sample in the BLOCKED phase')
    else:
        if t_from is not None and blocked[0] > t_from:
            problems.append('first BLOCKED sample after the workload start')
        if t_to is not None and blocked[-1] < t_to:
            problems.append('last BLOCKED sample before the workload end')
        gaps = [(b - a).total_seconds() for a, b in zip(blocked, blocked[1:])]
        if gaps and max(gaps) > max_gap_s:
            problems.append(f'monitor stalled: gap {max(gaps):.1f} s > {max_gap_s} s')
    conn = [r for r in rows if r['phase'] == 'BLOCKED' and r['class'] == 'EXTERNAL_CONNECTED']
    attempts = [r for r in rows if r['phase'] == 'BLOCKED' and r['class'] == 'EXTERNAL_ATTEMPT']
    pre_conn = [r for r in rows if r['phase'] in ('PRE', 'POST') and r['class'] == 'EXTERNAL_CONNECTED']
    return {'samples': len(samples), 'blocked_samples': len(blocked), 'problems': problems,
            'blocked_external_connected': conn, 'blocked_external_attempts': len(attempts),
            'probe_connections_seen_pre_post': len(pre_conn),
            'images_seen': sorted({i for r in samples for i in r['class'].split(';') if i})}


# ------------------------------------------------------------------------------------------------------- verifier
STATE_FILES = [f'{k}_{t}_{s}.json' for k in ('rules', 'profiles') for t in ('before', 'during', 'after')
               for s in ('PersistentStore', 'ActiveStore')] + [f'netsh_allprofiles_{t}.txt' for t in ('before', 'after')]


def load_bundle(src: Path) -> dict:
    """Read a session folder or its evidence ZIP into the dict verify_evidence() checks. Missing = None."""
    src = Path(src)
    if src.is_file() and src.suffix.lower() == '.zip':
        z = zipfile.ZipFile(src)
        verify_zip_manifest(z)
        names = {n for n in z.namelist()}
        read = (lambda n: z.read(n).decode('utf-8-sig') if n in names else None)
    else:
        read = (lambda n: (src / n).read_text(encoding='utf-8-sig') if (src / n).is_file() else None)

    def j(n):
        t = read(n)
        if t is None:
            return None
        try:
            return json.loads(t)
        except ValueError:
            return {'__malformed__': n}
    b = {'firewall': j('offline_firewall.json'), 'workload': j('offline_workload.json'), 'session': j('session.json'),
         'inventory': j('inventory.json'), 'monitor_csv': read('netmon.csv'),
         'probes': {k: j(f'probe_step{k}.json') for k in (1, 2, 3)}, 'state': {}}
    for n in STATE_FILES:
        b['state'][n] = j(n) if n.endswith('.json') else read(n)
    return b


def _names(snapshot) -> set:
    return {r.get('Name') for r in as_list(snapshot) if isinstance(r, dict)}


def verify_evidence(b: dict, c: dict) -> dict:
    """Fail-closed re-check of a whole OFFLINE session (protocol Part B pass rule). Collects EVERY failure with its
    named reason; status PASS only with no failure; BLOCKED when every failure is a blocking reason and no rule was
    created; FAIL otherwise. The PowerShell script's own booleans are never trusted where a raw record exists."""
    F: list[tuple[str, str]] = []

    def fail(reason, detail):
        assert reason in REASONS, reason
        F.append((reason, detail))

    programs = c.get('programs')
    ev = b.get('firewall')
    if not isinstance(ev, dict) or '__malformed__' in ev:
        sess = b.get('session') or {}
        if sess.get('elevation', {}).get('declined') or sess.get('elevation', {}).get('elevated') is False:
            fail('NOT_ELEVATED', 'elevation declined / not requested; the PowerShell stage wrote no record')
        else:
            fail('EVIDENCE_INVALID', 'offline_firewall.json missing or malformed')
        return _result(F, rules_created=0)
    rules = as_list(ev.get('rules_created'))
    if ev.get('elevated') is not True:
        fail('NOT_ELEVATED', ev.get('reason') or 'stage not elevated')
        if rules:
            fail('EVIDENCE_INVALID', 'rules recorded although the stage was not elevated')
        return _result(F, rules_created=len(rules))
    stamp = ev.get('stamp') or ''
    if not STAMP.match(stamp):
        fail('EVIDENCE_INVALID', f'stamp {stamp!r} malformed')
    # ---- inventory (disk, both the Python and the PowerShell reading) = contract
    for who, inv in (('powershell', ev.get('inventory_from_disk')), ('python', (b.get('inventory') or {}).get('found'))):
        if inv is None:
            fail('EVIDENCE_INVALID', f'{who} disk inventory not recorded')
            continue
        try:
            inventory_check(as_list(inv), list(programs or []))
        except Refused as e:
            fail('INVENTORY_MISMATCH', f'{who}: {e}')
    if list(as_list(ev.get('programs_contract'))) != list(programs or []):
        fail('CONTRACT_MISMATCH', 'the stage used a program list different from the contract')
    if as_list(ev.get('stale_rules')):
        fail('STALE_RULES', f'{as_list(ev.get("stale_rules"))}')
    if ev.get('monitor_started') is not True:
        fail('MONITOR_NOT_STARTED', 'socket monitor not started')
    # ---- positive control 1
    p1 = b['probes'].get(1) or ev.get('probe_step1')
    if not isinstance(p1, dict) or 'bundled' not in p1:
        fail('EVIDENCE_INVALID', 'positive control 1 not recorded')
    elif p1['bundled'].get('outcome') != 'CONNECTED' or p1.get('rscript_rel') != c['probe']['rscript_rel']:
        fail('CONTROL1_HOST_OFFLINE', f'step 1 bundled probe: {p1["bundled"].get("outcome")} {p1["bundled"].get("message")}')
    if any(r in BLOCKING for r, _ in F) and not rules:
        return _result(F, rules_created=0)
    # ---- rules: one per program, exact names, verified in the ActiveStore, not narrowed
    rels = [r.get('program_rel') for r in rules]
    for p in programs or []:
        k = rels.count(p)
        if k == 0:
            fail('RULE_MISSING', f'no rule for {p}')
        elif k > 1:
            fail('RULE_DUPLICATE', f'{k} rules for {p}')
    for p in sorted(set(rels) - set(programs or []), key=str):
        fail('RULE_EXTRA', f'rule for a program outside the contract: {p}')
    names = [r.get('name') for r in rules]
    if len(set(names)) != len(names):
        fail('RULE_DUPLICATE', f'rule names not unique: {names}')
    for k, r in enumerate(rules, 1):
        m = RULE_NAME.match(r.get('name') or '')
        if not m or m.group(1) != stamp or int(m.group(2)) != k:
            fail('RULE_NAME', f'{r.get("name")!r} is not {PREFIX}{stamp}-{k}')
    act = {s.get('name'): s for s in as_list(ev.get('rules_activestore')) if isinstance(s, dict)}
    for r in rules:
        s = act.get(r.get('name'))
        if not s or s.get('present') is not True or s.get('store') != 'ActiveStore':
            fail('RULE_NOT_VERIFIED', f'{r.get("name")}: not present in the ActiveStore record')
            continue
        prog = str(s.get('program', ''))
        if not (s.get('direction') == 'Outbound' and s.get('action') == 'Block' and s.get('enabled') == 'True'
                and prog.lower() == str(r.get('program', '')).lower()
                and prog.replace('\\', '/').lower().endswith('/' + str(r.get('program_rel', '')).lower())):
            fail('RULE_NOT_VERIFIED', f'{r.get("name")}: not an enabled outbound block of {r.get("program_rel")}')
        narrowed = [k for k, v in RULE_ANY.items() if s.get(k) != v]
        if s.get('package') not in ('', 'Any'):
            narrowed.append('package')
        if narrowed:
            fail('RULE_NARROWED', f'{r.get("name")}: narrowed by {narrowed}')
    if as_list(ev.get('rules_extra_activestore')):
        fail('RULE_EXTRA', f'other SX160 rules in the ActiveStore: {as_list(ev.get("rules_extra_activestore"))}')
    st = b.get('state') or {}
    before, during, after = (st.get(f'rules_{t}_PersistentStore.json') for t in ('before', 'during', 'after'))
    if before is None or during is None or after is None:
        fail('EVIDENCE_INVALID', 'persistent rule snapshot before / during / after missing')
    else:
        new = _names(during) - _names(before)
        if new != set(names):
            fail('RULE_EXTRA', f'rules added during the round other than the created ones: {sorted(new - set(names))[:6]}'
                 if new - set(names) else f'created rules absent from the DURING snapshot: {sorted(set(names) - new)[:6]}')
    for s_ in ('PersistentStore', 'ActiveStore'):
        for prof in as_list(st.get(f'profiles_before_{s_}.json')):
            if s_ == 'ActiveStore' and isinstance(prof, dict) and prof.get('AllowLocalFirewallRules') == 'False':
                fail('GPO_OVERRIDE', f'profile {prof.get("Name")}: AllowLocalFirewallRules = False')
    # ---- positive control 2, workload, monitor
    p2 = b['probes'].get(2) or ev.get('probe_step2')
    if not isinstance(p2, dict) or 'bundled' not in p2:
        fail('CONTROL_FAILED', 'positive control 2 not recorded')
    else:
        if p2['bundled'].get('outcome') != 'ERROR':
            fail('CONTROL_FAILED', f'step 2: bundled probe outcome {p2["bundled"].get("outcome")} (must fail with a connection error)')
        if (p2.get('control') or {}).get('outcome') != 'CONNECTED':
            fail('CONTROL_FAILED', 'step 2: the unblocked control did not connect (machine not online)')
    wl = b.get('workload')
    if ev.get('workload_started') is not True or ev.get('workload_exit') != 0:
        fail('WORKLOAD_FAILED', f'workload started={ev.get("workload_started")} exit={ev.get("workload_exit")}')
    if not isinstance(wl, dict) or '__malformed__' in wl:
        fail('WORKLOAD_FAILED', 'offline_workload.json missing or malformed')
    else:
        for reason in workload_problems(wl, c):
            fail('WORKLOAD_FAILED', reason)
    if as_list(ev.get('stray_after_workload')):
        fail('WORKLOAD_FAILED', f'processes survived the workload: {as_list(ev.get("stray_after_workload"))}')
    times = ev.get('times') or {}
    try:
        ts = [parse_time(times[k]) for k in SEQUENCE]
        if any(b_ < a for a, b_ in zip(ts, ts[1:])):
            fail('EVIDENCE_INVALID', f'events out of order: {[times[k] for k in SEQUENCE]}')
        for k, pk in ((1, 'probe1_end'), (2, 'probe2_end'), (3, 'probe3_end')):
            p = b['probes'].get(k)
            if isinstance(p, dict) and parse_time(p['finished']) > parse_time(times[pk]):
                fail('EVIDENCE_INVALID', f'probe {k} finished after its recorded stage time')
        t_from, t_to = parse_time(times['workload_start']), parse_time(times['workload_end'])
    except (KeyError, ValueError, TypeError) as e:
        fail('EVIDENCE_INVALID', f'event times missing / malformed: {e}')
        t_from = t_to = None
    mon = None
    if b.get('monitor_csv') is None:
        fail('MONITOR_INVALID', 'netmon.csv missing')
    else:
        try:
            mon = monitor_findings(parse_monitor_csv(b['monitor_csv']), t_from, t_to, float(c['monitor']['max_sample_gap_s']))
        except (ValueError, KeyError) as e:
            fail('MONITOR_INVALID', f'netmon.csv malformed: {e}')
        if mon:
            for pbl in mon['problems']:
                fail('MONITOR_INVALID', pbl)
            for r in mon['blocked_external_connected'][:20]:
                fail('MONITOR_CONNECTION', f'{r["image_rel"]} pid {r["pid"]} {r["remote"]} {r["state"]} at {r["time"]}')
    # ---- removal, unrelated state, positive control 3
    absent = {a.get('name'): a for a in as_list(ev.get('removed_names_absent')) if isinstance(a, dict)}
    left = [n for n in names if not (absent.get(n, {}).get('absent_persistent') is True and absent.get(n, {}).get('absent_active') is True)]
    if left or as_list(ev.get('removal_errors')) or ev.get('prefix_left_persistent') != 0 or ev.get('prefix_left_active') != 0:
        fail('RULE_NOT_REMOVED', f'not verified absent: {left} errors {as_list(ev.get("removal_errors"))[:3]}')
    if after is not None and {n for n in _names(after) if str(n).startswith(PREFIX)}:
        fail('RULE_NOT_REMOVED', 'an SX160 rule is in the AFTER persistent snapshot')
    act_after = st.get('rules_after_ActiveStore.json')
    if act_after is None:
        fail('EVIDENCE_INVALID', 'ActiveStore rule snapshot AFTER missing')
    elif {n for n in _names(act_after) if str(n).startswith(PREFIX)}:
        fail('RULE_NOT_REMOVED', 'an SX160 rule is in the AFTER ActiveStore snapshot')
    if before is not None and after is not None and before != after:
        fail('UNRELATED_STATE_CHANGED', f'persistent rules differ before vs after: '
             f'{sorted(_names(before) ^ _names(after))[:6] or "same names, changed properties"}')
    for n in ('profiles_{}_PersistentStore.json', 'profiles_{}_ActiveStore.json', 'netsh_allprofiles_{}.txt'):
        x, y = st.get(n.format('before')), st.get(n.format('after'))
        if x is None or y is None:
            fail('EVIDENCE_INVALID', f'{n.format("before/after")} missing')
        elif x != y:
            fail('UNRELATED_STATE_CHANGED', f'{n.format("before")} != {n.format("after")}')
    p3 = b['probes'].get(3) or ev.get('probe_step3')
    if not isinstance(p3, dict) or (p3.get('bundled') or {}).get('outcome') != 'CONNECTED':
        fail('CONTROL_FAILED', 'step 3: the bundled probe did not connect again after the rules were removed')
    return _result(F, rules_created=len(rules), monitor=mon and {k: v for k, v in mon.items() if k != 'blocked_external_connected'})


def _result(F, **kw) -> dict:
    created = kw.get('rules_created', 0)
    if not F:
        status = 'PASS'
    elif created == 0 and all(r in BLOCKING for r, _ in F):
        status = 'BLOCKED'
    else:
        status = 'FAIL'
    return {'status': status, 'reasons': sorted({r for r, _ in F}), 'failures': [{'reason': r, 'detail': d} for r, d in F], **kw}


def workload_problems(wl: dict, c: dict) -> list[str]:
    """Every predeclared step ran and passed, the kit ran exactly the contract cases, and every workflow item of
    11 §Offline is covered by a passed step (or a passed kit topic)."""
    out = []
    steps = wl.get('steps') or {}
    for k in c['workload_steps']:
        if (steps.get(k) or {}).get('ok') is not True:
            out.append(f'step {k} not passed')
    kit = steps.get('kit_subset') or {}
    if sorted(kit.get('requested') or []) != sorted(kit_cases(c)):
        out.append(f'kit ran {kit.get("requested")}, the contract requires {kit_cases(c)}')
    for item, refs in c['workflow_coverage'].items():
        for ref in refs:
            if ref.startswith('kit:'):
                topic = ref[4:]
                if topic not in c['kit']['v160_cases'] and topic not in c['kit']['inherited_subset'].split(','):
                    out.append(f'{item}: unknown kit topic {topic}')
                elif kit.get('ok') is not True:
                    out.append(f'{item}: kit not passed')
            elif (steps.get(ref) or {}).get('ok') is not True:
                out.append(f'{item}: step {ref} not passed')
    if wl.get('ok') is not True:
        out.append('workload record not ok')
    return out


# --------------------------------------------------------------------------------------------- evidence packaging
def verify_zip_manifest(z: zipfile.ZipFile, name='SHA256SUMS.txt') -> int:
    members = {i.filename for i in z.infolist() if not i.is_dir()}
    if z.testzip() is not None:
        raise ValueError('archive CRC failure')
    rows = {}
    for line in z.read(name).decode('utf-8-sig').splitlines():
        if not line.strip():
            continue
        h, sep, n = line.partition('  ')
        if not sep or len(h) != 64 or n in rows:
            raise ValueError('malformed or duplicate manifest row')
        rows[n] = h
    if set(rows) != members - {name}:
        raise ValueError('manifest / payload differ')
    for n, h in rows.items():
        if hashlib.sha256(z.read(n)).hexdigest() != h:
            raise ValueError(f'member changed: {n}')
    return len(rows)


def package_evidence(e: Path, dst: Path) -> int:
    files = sorted(p for p in e.rglob('*') if p.is_file() and p.name != 'SHA256SUMS.txt')
    (e / 'SHA256SUMS.txt').write_text(''.join(f'{sha256(p)}  {p.relative_to(e).as_posix()}\n' for p in files), encoding='utf-8')
    with zipfile.ZipFile(dst, 'x', zipfile.ZIP_DEFLATED, allowZip64=True) as z:
        for p in [*files, e / 'SHA256SUMS.txt']:
            z.write(p, p.relative_to(e).as_posix())
    with zipfile.ZipFile(dst) as z:
        return verify_zip_manifest(z)


def safe_extract(zpath: Path, dest: Path, pin: str):
    if sha256(zpath) != pin:
        refuse('CONTRACT_MISMATCH', f'{zpath.name}: SHA-256 differs from the contract')
    with zipfile.ZipFile(zpath) as z:
        for i in z.infolist():
            n = i.filename
            parts = n.rstrip('/').split('/')
            if not n or n.startswith('/') or any(x in ('', '.', '..') or ':' in x or '\\' in x for x in parts) \
                    or stat.S_ISLNK(i.external_attr >> 16):
                refuse('CONTRACT_MISMATCH', f'unsafe ZIP entry {n!r}')
        z.extractall(dest)


# ------------------------------------------------------------------------------------------------------- workload
def run_logged(args, log: Path, cwd, env, timeout) -> dict:
    t0 = time.monotonic()
    with log.open('wb') as f:
        p = subprocess.Popen([str(a) for a in args], cwd=str(cwd), env=env, stdout=f, stderr=subprocess.STDOUT,
                             stdin=subprocess.DEVNULL)
        try:
            rc, to = p.wait(timeout), False
        except subprocess.TimeoutExpired:
            kill_tree(p.pid)
            rc, to = p.wait(30), True
    return {'args': [Path(str(args[0])).name, *map(str, args[1:])], 'exit': rc, 'timeout': to,
            'wall_s': round(time.monotonic() - t0, 2)}


def kill_tree(pid: int):
    if os.name == 'nt':
        subprocess.run(['taskkill', '/PID', str(pid), '/T', '/F'], capture_output=True)
    else:
        try:
            os.kill(pid, 9)
        except OSError:
            pass


def app_env(work: Path) -> dict:
    env = clean_r_env()
    env.pop('PYTHONOPTIMIZE', None)
    env.pop('STATEXPLORE_RSCRIPT', None)
    env.pop('STATEXPLORE_R_LIB', None)
    env.pop('STATEXPLORE_HRS', None)
    for k, n in (('TEMP', 'tmp'), ('TMP', 'tmp'), ('TMPDIR', 'tmp'), ('STATEXPLORE_RECOVERY_DIR', 'recovery'),
                 ('STATEXPLORE_USER_LIB_ROOT', 'user_rlib'), ('MPLCONFIGDIR', 'mpl'), ('STATEXPLORE_PROFILE_DIR', 'profile')):
        d = work / n
        d.mkdir(parents=True, exist_ok=True)
        env[k] = str(d)
    env.update(PYTHONNOUSERSITE='1', PYTHONUTF8='1', R_LIBS_USER=str(work / 'user_rlib'), R_LIBS_SITE=str(work / 'user_rlib'))
    return env


def workload(work: Path, out: Path, c: dict, portable: Path) -> int:
    """Runs inside the elevated stage while the verified rules exist. Records; the verifier accepts or not."""
    exe = Path(portable) / 'StatExplore.exe'
    rec = {'started': now(), 'steps': {}, 'exe_sha256': sha256(exe)}
    steps = rec['steps']
    if rec['exe_sha256'] != c['candidate']['exe_sha256']:
        rec.update(ok=False, error='StatExplore.exe differs from the contract')
        dump(out / 'offline_workload.json', rec)
        return 1
    wl = work / 'wl'
    env = app_env(wl)
    T = c['timeouts_s']
    # 1. --selftest --full (launch, import, analyses incl. mixed / GLMM / NB2, plots, exports, project save / reopen)
    t = wl / 'tS'
    t.mkdir(parents=True, exist_ok=True)
    p = run_logged([exe, '--selftest', '--full'], out / 'selftest.log', portable,
                   dict(env, TEMP=str(t), TMP=str(t), TMPDIR=str(t), QT_QPA_PLATFORM='offscreen'), T['selftest_full'])
    st = t / 'statexplore_selftest.txt'
    text = st.read_text(encoding='utf-8', errors='replace') if st.exists() else ''
    (out / 'selftest.txt').write_text(text, encoding='utf-8')
    lines = text.strip().splitlines()
    steps['selftest_full'] = {'process': p, 'last_line': lines[-1] if lines else None,
                              'ok': p['exit'] == 0 and not p['timeout'] and bool(lines) and lines[-1] == 'OK'}
    # 2. real-display GUI launch smoke: alive after the observation window, then the tree is closed by the runner
    genv = dict(env)
    genv.pop('QT_QPA_PLATFORM', None)
    q = subprocess.Popen([str(exe)], cwd=str(portable), env=genv)
    time.sleep(c['gui_launch_observe_s'])
    alive = q.poll() is None
    kill_tree(q.pid)
    steps['gui_launch'] = {'alive_after_s': c['gui_launch_observe_s'], 'exit_before_window': None if alive else q.returncode,
                           'ok': alive}
    # 3. kit subset: inherited cases + the bound v1.6 cases (the kit labels a subset as NOT a release acceptance)
    cases = kit_cases(c)
    ko = out / 'kit'
    ko.mkdir(exist_ok=True)
    kit = work / c['kit']['kit_dir']
    fmt = {'kit': str(kit), 'out': str(ko), 'cases': ','.join(cases), 'build12': c['candidate']['build'][:12],
           'exe_sha256': c['candidate']['exe_sha256']}
    args = [exe] + [a.format(**fmt) for a in c['kit']['command']]
    kenv = dict(env)
    if c['kit']['qt_platform'] == 'offscreen':
        kenv['QT_QPA_PLATFORM'] = 'offscreen'
    else:
        kenv.pop('QT_QPA_PLATFORM', None)
    p = run_logged(args, out / 'kit.log', portable, kenv, T['kit_subset'])
    zs = sorted(ko.glob(c['kit']['results_glob']))
    verdict, err = None, None
    if len(zs) == 1:
        try:
            with zipfile.ZipFile(zs[0]) as z:
                verify_zip_manifest(z)
                verdict = json.loads(z.read('results.json'))['verdict']
        except (ValueError, KeyError, zipfile.BadZipFile) as e:
            err = str(e)
    else:
        err = f'{len(zs)} result archives'
    requested = sorted((verdict or {}).get('requested', []))
    steps['kit_subset'] = {'process': p, 'cases': cases, 'requested': requested, 'verdict': verdict, 'error': err,
                           'ok': p['exit'] == 0 and not p['timeout'] and bool(verdict) and verdict.get('overall') == 'PASS'
                           and requested == sorted(cases)}
    rec['finished'] = now()
    rec['ok'] = all(s['ok'] for s in steps.values())
    rec['coverage'] = {item: refs for item, refs in c['workflow_coverage'].items()}
    dump(out / 'offline_workload.json', rec)
    return 0 if rec['ok'] else 1


# ---------------------------------------------------------------------------------------------- PowerShell launch
def ps_args(mode: str, **kw) -> list[str]:
    a = ['-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File', str(PS1), '-Mode', mode]
    for k, v in kw.items():
        a += [f'-{k}', str(v)]
    return a


def win_cmdline(args: list[str]) -> str:
    """Quote for a Windows command line; refuses characters that would need escaping (paths here never have them)."""
    out = []
    for a in args:
        if '"' in a or a.endswith('\\'):
            raise ValueError(f'argument cannot be quoted safely: {a!r}')
        out.append(f'"{a}"' if (' ' in a or '\t' in a or not a) else a)
    return ' '.join(out)


def elevated_launcher(args: list[str]) -> list[str]:
    """A NON-elevated powershell.exe that starts exactly ONE elevated powershell.exe (UAC prompt) and waits for it.
    Exit 1223 = the prompt was declined (ERROR_CANCELLED)."""
    inner = win_cmdline(args).replace("'", "''")
    cmd = ("try { $p = Start-Process -FilePath 'powershell.exe' -Verb RunAs -Wait -PassThru "
           f"-ArgumentList '{inner}' -ErrorAction Stop; exit $p.ExitCode }} catch {{ exit 1223 }}")
    return ['powershell.exe', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-EncodedCommand',
            base64.b64encode(cmd.encode('utf-16-le')).decode('ascii')]


def live_app_processes() -> list[str]:
    if os.name != 'nt':
        return []
    p = subprocess.run(['tasklist', '/FO', 'CSV', '/NH'], capture_output=True, text=True)
    names = {'statexplore.exe', 'rscript.exe', 'rterm.exe', 'r.exe', 'rgui.exe'}
    return sorted({row[0] for row in csv.reader(io.StringIO(p.stdout)) if row and row[0].lower() in names})


def run_round(a) -> int:
    c_path = Path(a.contract) if a.contract else CONTRACT
    c = load_contract(c_path)
    try:
        require_bound(c)
        if sha256(PS1) != c['ps1_sha256']:
            refuse('CONTRACT_MISMATCH', f'{PS1.name} differs from the contract ps1_sha256')
    except Refused as e:
        print('BLOCKED:', e)
        return 2
    stamp = f'{datetime.datetime.now():%Y%m%d_%H%M%S}_{uuid.uuid4().hex[:8]}'
    runs = Path(a.runs_dir) if a.runs_dir else RUNS
    runs.mkdir(parents=True, exist_ok=True)
    e = runs / ('Session_' + stamp)
    e.mkdir()
    work = runs / ('W_' + stamp)
    s = {'runner': VERSION, 'round': 'OFFLINE', 'stamp': stamp, 'started': now(), 'decision': 'OWN-160-02',
         'contract_sha256': sha256(c_path), 'ps1_sha256': sha256(PS1), 'candidate': c['candidate'],
         'known_limitation': c['known_limitation']}
    rc = 2
    try:
        shutil.copyfile(c_path, e / 'contract_used.json')
        work.mkdir()
        safe_extract(Path(a.portable_zip), work, c['candidate']['portable_zip_sha256'])
        safe_extract(Path(a.kit_zip), work, c['candidate']['acceptance_fixtures_zip_sha256'])
        portable = work / 'StatExplore'
        found = inventory(portable)
        dump(e / 'inventory.json', {'found': found, 'contract': c['programs'], 'time': now()})
        inventory_check(found, c['programs'])
        if sha256(portable / 'StatExplore.exe') != c['candidate']['exe_sha256']:
            refuse('CONTRACT_MISMATCH', 'StatExplore.exe differs from the contract')
        args = ps_args('Round', Portable=portable, Out=e, Stamp=stamp, Contract=e / 'contract_used.json',
                       Python=sys.executable, Runner=Path(__file__).resolve(), Work=work)
        if is_elevated():
            mode, cmd = 'console already elevated (no prompt)', ['powershell.exe', *args]
        elif a.no_elevate:
            mode, cmd = 'not elevated, no prompt requested (--no-elevate)', ['powershell.exe', *args]
        else:
            live = live_app_processes()
            if live:
                print('BLOCKED: close StatExplore / R first:', live)
                s['elevation'] = {'mode': 'not attempted', 'live_processes': live}
                s.update(status='BLOCKED', reasons=['STALE_PROCESSES'])
                return 3
            mode, cmd = 'Start-Process -Verb RunAs (one UAC prompt)', elevated_launcher(args)
        print('OFFLINE round', stamp, '-', mode, flush=True)
        t0 = time.monotonic()
        p = subprocess.run(cmd, cwd=str(ROOT))
        declined = p.returncode == 1223 and not is_elevated() and not a.no_elevate
        # 'requested' records what was asked for; the stage's own record (offline_firewall.json) holds the real token
        s['elevation'] = {'mode': mode, 'exit': p.returncode, 'declined': declined,
                          'elevated': False if (declined or (a.no_elevate and not is_elevated())) else None,
                          'stage_wall_s': round(time.monotonic() - t0, 1)}
        v = verify_evidence(load_bundle(e) | {'session': s}, c)
        s.update(v)
        rc = 0 if v['status'] == 'PASS' else (3 if v['status'] == 'BLOCKED' else 1)
    except Refused as x:
        s.update(status='BLOCKED' if x.reason in BLOCKING else 'FAIL', reasons=[x.reason], error=str(x))
        rc = 3 if x.reason in BLOCKING else 1
    except Exception as x:  # noqa: BLE001 - recorded, never a PASS
        s.update(status='FAIL', reasons=['EVIDENCE_INVALID'], error=f'{type(x).__name__}: {x}')
        rc = 2
    finally:
        s['finished'] = now()
        dump(e / 'session.json', s)
        res = Path(a.results_dir) if a.results_dir else RESULTS
        res.mkdir(parents=True, exist_ok=True)
        z = res / f'SX_F160_OFFLINE_{stamp}.zip'
        n = package_evidence(e, z)
        print('Status:', s.get('status'), s.get('reasons'), f'- evidence ({n} files):', z)
        if work.exists():
            shutil.rmtree(work, ignore_errors=True)
    return rc


def run_cleanup(a) -> int:
    if not STAMP.match(a.cleanup):
        print('Invalid stamp (expected YYYYMMDD_HHMMSS_<8 hex>)')
        return 2
    out = (Path(a.runs_dir) if a.runs_dir else RUNS) / ('cleanup_' + a.cleanup)
    out.mkdir(parents=True, exist_ok=True)
    c_path = Path(a.contract) if a.contract else CONTRACT
    args = ps_args('Cleanup', Out=out, Stamp=a.cleanup, Contract=c_path)
    cmd = ['powershell.exe', *args] if (is_elevated() or a.no_elevate) else elevated_launcher(args)
    rc = subprocess.run(cmd, cwd=str(ROOT)).returncode
    print('cleanup exit', rc, '(1223 = prompt declined)', 'evidence', out)
    return rc


def cleanup_rule_names(stamp: str, existing: list[str]) -> list[str]:
    """The rules a --cleanup <stamp> removes: exactly the names with this stamp's prefix (mirrors the PS filter)."""
    if not STAMP.match(stamp):
        raise ValueError('invalid stamp')
    p = f'{PREFIX}{stamp}-'
    return [n for n in existing if n.startswith(p)]


def run_preflight(a) -> int:
    """Non-elevated dry run: PS DryRun mode (inventory, state capture, -WhatIf, monitor + positive control 1)."""
    c_path = Path(a.contract) if a.contract else CONTRACT
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    args = ps_args('DryRun', Portable=Path(a.portable).resolve(), Out=out, Contract=c_path, Python=sys.executable,
                   Runner=Path(__file__).resolve())
    t0 = time.monotonic()
    rc = subprocess.run(['powershell.exe', *args], cwd=str(ROOT)).returncode
    print('preflight exit', rc, f'{time.monotonic() - t0:.1f} s', 'evidence', out)
    return rc


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog='f160_offline.py')
    ap.add_argument('mode', nargs='?', default='round',
                    choices=['round', 'workload', 'probe', 'inventory', 'preflight', 'verify'])
    ap.add_argument('target', nargs='?')
    ap.add_argument('--portable-zip')
    ap.add_argument('--kit-zip')
    ap.add_argument('--portable')
    ap.add_argument('--contract')
    ap.add_argument('--work', type=Path)
    ap.add_argument('--out', type=Path)
    ap.add_argument('--step', type=int, choices=[1, 2, 3])
    ap.add_argument('--cleanup', metavar='STAMP')
    ap.add_argument('--no-elevate', action='store_true')
    ap.add_argument('--runs-dir')
    ap.add_argument('--results-dir')
    a = ap.parse_args(argv)
    if a.cleanup:
        return run_cleanup(a)
    c_path = Path(a.contract) if a.contract else CONTRACT
    if a.mode == 'inventory':
        found = inventory(Path(a.portable))
        print(json.dumps(found, indent=2))
        return 0
    if a.mode == 'probe':
        rec = run_probe(a.step, Path(a.portable), load_contract(c_path), a.out)
        print(json.dumps({'step': a.step, 'bundled': rec['bundled']['outcome'], 'control': rec['control']['outcome']}))
        return 0
    if a.mode == 'workload':
        return workload(a.work, a.out, load_contract(c_path), Path(a.portable))
    if a.mode == 'preflight':
        return run_preflight(a)
    if a.mode == 'verify':
        v = verify_evidence(load_bundle(Path(a.target)), load_contract(c_path))
        print(json.dumps(v, indent=2, default=str))
        return 0 if v['status'] == 'PASS' else 1
    if not (a.portable_zip and a.kit_zip):
        ap.error('round needs --portable-zip and --kit-zip')
    return run_round(a)


if __name__ == '__main__':
    raise SystemExit(main())
