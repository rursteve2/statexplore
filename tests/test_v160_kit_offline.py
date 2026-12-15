"""FQ160 OFFLINE round (OWN-160-02, protocol G4 Part B): pure tests on synthetic evidence. No firewall change, no
elevation, no network. tools/fq160/f160_offline.py is imported from its folder."""
from __future__ import annotations

import base64
import copy
import datetime
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

FQ = Path(__file__).resolve().parents[1] / 'tools' / 'fq160'
sys.path.insert(0, str(FQ))
import f160_offline as off  # noqa: E402

STAMP = '20991231_235959_0123abcd'
PROGS = ['R/bin/x64/Rscript.exe', 'R/bin/x64/Rterm.exe', 'StatExplore.exe']
BASE = 'E:\\SX\\OfflineRuns\\W_' + STAMP + '\\StatExplore\\'
T0 = datetime.datetime(2099, 12, 31, 10, 0, 0, tzinfo=datetime.timezone(datetime.timedelta(hours=-5)))


def ts(sec: float) -> str:
    return (T0 + datetime.timedelta(seconds=sec)).isoformat()


def contract() -> dict:
    c = off.load_contract(off.CONTRACT)
    c = copy.deepcopy(c)
    c['programs'] = list(PROGS)
    c['kit']['v160_cases'] = {k: f'V{i}' for i, k in enumerate(c['kit']['v160_cases'])}
    c['candidate'] = {'version': '9.9.9', 'build': 'a' * 40, 'exe_sha256': 'b' * 64, 'portable_zip_sha256': 'c' * 64,
                      'acceptance_fixtures_zip_sha256': 'd' * 64}
    c['ps1_sha256'] = 'e' * 64
    c['kit']['id'] = 'SX-ACC-SYNTH'
    c['kit']['kit_dir'] = 'Kit'
    return c


def rule_state(name, rel, **over):
    s = {'name': name, 'store': 'ActiveStore', 'present': True, 'direction': 'Outbound', 'action': 'Block',
         'enabled': 'True', 'program': BASE + rel.replace('/', '\\'), 'package': '', **off.RULE_ANY,
         'program_matches': True, 'scope_program_only': True, 'verified': True}
    s.update(over)
    return s


def probe(step, bundled, control='CONNECTED', finished=None):
    return {'step': step, 'host': 'cloud.r-project.org', 'port': 443, 'rscript_rel': 'R/bin/x64/Rscript.exe',
            'bundled': {'outcome': bundled, 'message': bundled}, 'control': {'outcome': control},
            'started': ts(0), 'finished': finished or ts({1: 4, 2: 14, 3: 64}[step])}


def monitor_csv(rows_extra=(), start=1, stop=70, gap=1.0, end=True, unreadable=''):
    lines = [','.join(off.MONITOR_HEADER)]
    t = start
    while t <= stop:
        ph = 'PRE' if t < 10 else ('BLOCKED' if t < 60 else 'POST')
        lines.append(f'{ts(t)},{ph},,,SAMPLE,,,1,StatExplore.exe')
        t += gap
    lines += list(rows_extra)
    if end:
        lines.append(f'{ts(stop + 1)},END,,,END,,,70,unreadable={unreadable}')
    return '\ufeff' + '\n'.join(lines) + '\n'


def snapshot(names):
    return [{'Name': n, 'DisplayName': n, 'Group': '', 'Direction': 'Outbound', 'Action': 'Allow', 'Enabled': 'True',
             'Profile': 'Any', 'EdgeTraversalPolicy': 'Block'} for n in names]


def profiles():
    return [{'Name': n, 'Enabled': 'True', 'DefaultOutboundAction': 'Allow', 'AllowLocalFirewallRules': 'NotConfigured'}
            for n in ('Domain', 'Private', 'Public')]


def good_bundle() -> dict:
    names = [f'SX160-OFFLINE-{STAMP}-{i}' for i in range(1, len(PROGS) + 1)]
    unrelated = ['Core Networking - DNS (UDP-Out)', 'Some App (TCP-Out)']
    fw = {
        'elevated': True, 'stamp': STAMP, 'programs_contract': list(PROGS), 'inventory_from_disk': list(PROGS),
        'inventory_equal': True, 'stale_rules': [], 'monitor_started': True, 'monitor_stopped': True,
        'rules_created': [{'name': n, 'program_rel': r, 'program': BASE + r.replace('/', '\\')} for n, r in zip(names, PROGS)],
        'rules_activestore': [rule_state(n, r) for n, r in zip(names, PROGS)], 'rules_extra_activestore': None,
        'rules_verified': True, 'workload_started': True, 'workload_exit': 0, 'stray_after_workload': None,
        'removal_errors': None, 'prefix_left_persistent': 0, 'prefix_left_active': 0,
        'removed_names_absent': [{'name': n, 'absent_persistent': True, 'absent_active': True} for n in names],
        'times': {'monitor_started': ts(1), 'probe1_end': ts(5), 'rules_created': ts(8), 'rules_verified': ts(9),
                  'probe2_end': ts(15), 'workload_start': ts(16), 'workload_end': ts(55), 'rules_removed': ts(60),
                  'probe3_end': ts(65)},
    }
    c = contract()
    wl = {'ok': True, 'steps': {'selftest_full': {'ok': True}, 'gui_launch': {'ok': True},
                                'kit_subset': {'ok': True, 'requested': sorted(off.kit_cases(c))}}}
    st = {}
    for t in ('before', 'during', 'after'):
        for s in ('PersistentStore', 'ActiveStore'):
            st[f'rules_{t}_{s}.json'] = snapshot(unrelated + (names if t == 'during' else []))
            st[f'profiles_{t}_{s}.json'] = profiles()
    for t in ('before', 'after'):
        st[f'netsh_allprofiles_{t}.txt'] = 'Domain Profile Settings:\nState ON\n'
    return {'firewall': fw, 'workload': wl, 'session': {}, 'inventory': {'found': list(PROGS)},
            'monitor_csv': monitor_csv(), 'probes': {1: probe(1, 'CONNECTED'), 2: probe(2, 'ERROR'), 3: probe(3, 'CONNECTED')},
            'state': st}


def check(b, c=None):
    return off.verify_evidence(b, c or contract())


def reasons(b, c=None):
    return set(check(b, c)['reasons'])


# --------------------------------------------------------------------------------------------- pass rule
def test_B_pass_rule_good_synthetic_round_passes():
    v = check(good_bundle())
    assert v['status'] == 'PASS', v['failures']
    assert v['rules_created'] == 3 and v['monitor']['blocked_samples'] > 0


def test_B_pass_rule_requires_every_named_record():
    for k in ('workload', 'monitor_csv'):
        b = good_bundle()
        b[k] = None
        assert check(b)['status'] == 'FAIL'
    b = good_bundle()
    b['state']['netsh_allprofiles_after.txt'] = None
    assert 'EVIDENCE_INVALID' in reasons(b)


# ---------------------------------------------------------------------------------------------- inventory
def make_portable(tmp_path, files):
    root = tmp_path / 'StatExplore'
    for f in files:
        p = root / f
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b'MZ')
    return root


def test_B_inventory_from_disk_equals_contract(tmp_path):
    root = make_portable(tmp_path, PROGS + ['R/library/base/DESCRIPTION', '_internal/python311.dll', 'R/x.COM'])
    found = off.inventory(root)
    assert found == sorted(PROGS + ['R/x.COM'])
    assert off.inventory_check(found, sorted(PROGS + ['R/x.COM']))['programs'] == 4


@pytest.mark.parametrize('extra,drop,case', [(['_internal/helper.exe'], [], False), ([], ['R/bin/x64/Rterm.exe'], False),
                                             ([], [], True)])
def test_B_inventory_difference_refuses_round(tmp_path, extra, drop, case):
    files = [p for p in PROGS if p not in drop] + extra
    if case:
        files = [p.replace('Rterm.exe', 'RTERM.EXE') for p in files]
    found = off.inventory(make_portable(tmp_path, files))
    with pytest.raises(off.Refused) as e:
        off.inventory_check(found, PROGS)
    assert e.value.reason == 'INVENTORY_MISMATCH'


def test_B_inventory_refuses_non_portable(tmp_path):
    with pytest.raises(off.Refused) as e:
        off.inventory(tmp_path)
    assert e.value.reason == 'INVENTORY_MISMATCH'


@pytest.mark.parametrize('who', ['powershell', 'python'])
def test_B_verifier_inventory_mismatch_blocks(who):
    b = good_bundle()
    if who == 'powershell':
        b['firewall']['inventory_from_disk'] = PROGS + ['rlib/ps/bin/x64/px.exe']
    else:
        b['inventory'] = {'found': PROGS[:-1]}
    assert 'INVENTORY_MISMATCH' in reasons(b)
    b['firewall']['rules_created'] = []
    b['firewall']['rules_activestore'] = []
    v = check(b)
    assert v['status'] == 'BLOCKED' and v['reasons'] == ['INVENTORY_MISMATCH']


def test_B_real_contract_is_unbound_and_refused():
    c = off.load_contract(off.CONTRACT)
    with pytest.raises(off.Refused) as e:
        off.require_bound(c)
    assert e.value.reason == 'UNBOUND_PLACEHOLDER'
    assert c['rule_prefix'] == off.PREFIX
    ref = c['reference_programs_v151']
    assert ref == sorted(ref) and len(ref) == 19 and 'R/Tcl/bin/wish86.exe' in ref and 'StatExplore.exe' in ref
    off.require_bound(contract())  # synthetic bound copy accepted


def test_B_contract_workflow_coverage_refs_resolve():
    c = contract()
    items = set(c['workflow_coverage'])
    assert {'start', 'import', 'model', 'multiple_imputation', 'education_copy_export', 'plotting', 'save_reopen',
            'cancellation', 'replay', 'new_dependency_glmmadaptive_fit'} == items
    for refs in c['workflow_coverage'].values():
        for r in refs:
            if r.startswith('kit:'):
                assert r[4:] in c['kit']['v160_cases'] or r[4:] in c['kit']['inherited_subset'].split(',')
            else:
                assert r in c['workload_steps']
    cases = off.kit_cases(c)
    assert cases[:11] == 'D,I,A5,B1,F1,C15,P15,R15,T15,M15,G15'.split(',')
    assert len(cases) == 11 + len(c['kit']['v160_cases'])                          # synthetic ids: one per topic
    # kit round 2: in the committed contract the v1.6 topics are pre-bound to SX-ACC-1.6.0-1 cases (several topics share
    # a case; order kept, no duplicate)
    real = off.load_contract(off.CONTRACT)
    assert off.kit_cases(real)[11:] == ['V16', 'I16', 'G16', 'A16']
    assert not any(str(v).startswith('@@UNBOUND') for v in real['kit']['v160_cases'].values())


# ------------------------------------------------------------------------------------------------- rules
def test_B_missing_rule():
    b = good_bundle()
    del b['firewall']['rules_created'][1]
    assert {'RULE_MISSING'} <= reasons(b)


def test_B_duplicate_rule():
    b = good_bundle()
    b['firewall']['rules_created'][2]['program_rel'] = PROGS[0]
    assert {'RULE_DUPLICATE', 'RULE_MISSING'} <= reasons(b)


def test_B_extra_rule_for_program_outside_contract():
    b = good_bundle()
    b['firewall']['rules_created'].append({'name': f'SX160-OFFLINE-{STAMP}-4', 'program_rel': 'other.exe', 'program': 'E:\\other.exe'})
    assert 'RULE_EXTRA' in reasons(b)


def test_B_extra_sx160_rule_in_activestore_or_snapshot():
    b = good_bundle()
    b['firewall']['rules_extra_activestore'] = 'SX160-OFFLINE-20990101_000000_ffffffff-1'
    assert 'RULE_EXTRA' in reasons(b)
    b = good_bundle()
    b['state']['rules_during_PersistentStore.json'].append(snapshot(['Unexpected rule'])[0])
    assert 'RULE_EXTRA' in reasons(b)


@pytest.mark.parametrize('field', sorted(off.RULE_ANY) + ['package'])
def test_B_narrowed_rule(field):
    b = good_bundle()
    b['firewall']['rules_activestore'][0][field] = 'Microsoft.App_123' if field == 'package' else '443'
    assert reasons(b) == {'RULE_NARROWED'}


@pytest.mark.parametrize('over', [{'present': False}, {'store': 'PersistentStore'}, {'action': 'Allow'},
                                  {'direction': 'Inbound'}, {'enabled': 'False'}, {'program': 'E:\\elsewhere\\Rterm.exe'}])
def test_B_rule_not_verified_in_activestore(over):
    b = good_bundle()
    b['firewall']['rules_activestore'][1].update(over)
    assert 'RULE_NOT_VERIFIED' in reasons(b)


def test_B_rule_name_must_carry_stamp_and_index():
    b = good_bundle()
    b['firewall']['rules_created'][0]['name'] = 'SX160-OFFLINE-20990101_000000_ffffffff-1'
    assert 'RULE_NAME' in reasons(b)
    b = good_bundle()
    b['firewall']['rules_created'][0]['name'] = f'SX151-OFFLINE-{STAMP}-1'
    assert 'RULE_NAME' in reasons(b)


@pytest.mark.parametrize('mut', ['absent_active', 'absent_persistent', 'prefix_left', 'errors', 'after_snapshot', 'after_active'])
def test_B_rule_not_removed(mut):
    b = good_bundle()
    fw = b['firewall']
    if mut in ('absent_active', 'absent_persistent'):
        fw['removed_names_absent'][2][mut] = False
    elif mut == 'prefix_left':
        fw['prefix_left_active'] = 1
    elif mut == 'errors':
        fw['removal_errors'] = ['SX160-OFFLINE-x: access denied']
    elif mut == 'after_snapshot':
        b['state']['rules_after_PersistentStore.json'] += snapshot([f'SX160-OFFLINE-{STAMP}-3'])
    else:
        b['state']['rules_after_ActiveStore.json'] += snapshot([f'SX160-OFFLINE-{STAMP}-3'])
    assert 'RULE_NOT_REMOVED' in reasons(b)


def test_B_gpo_override_detected():
    b = good_bundle()
    b['state']['profiles_before_ActiveStore.json'][2]['AllowLocalFirewallRules'] = 'False'
    b['state']['profiles_after_ActiveStore.json'][2]['AllowLocalFirewallRules'] = 'False'
    assert reasons(b) == {'GPO_OVERRIDE'}


# ------------------------------------------------------------------------------------------ positive controls
def test_B_control1_failure_blocks_round_before_rules():
    b = good_bundle()
    b['probes'][1] = probe(1, 'ERROR')
    b['firewall'].update(rules_created=[], rules_activestore=[])
    v = check(b)
    assert v['status'] == 'BLOCKED' and v['reasons'] == ['CONTROL1_HOST_OFFLINE']


def test_B_control1_failure_with_rules_is_fail():
    b = good_bundle()
    b['probes'][1] = probe(1, 'INVALID')
    v = check(b)
    assert v['status'] == 'FAIL' and 'CONTROL1_HOST_OFFLINE' in v['reasons']


@pytest.mark.parametrize('step,bundled,control', [(2, 'CONNECTED', 'CONNECTED'), (2, 'INVALID', 'CONNECTED'),
                                                  (2, 'ERROR', 'ERROR'), (3, 'ERROR', 'CONNECTED'), (3, 'INVALID', 'CONNECTED')])
def test_B_control_failed(step, bundled, control):
    b = good_bundle()
    b['probes'][step] = probe(step, bundled, control)
    assert reasons(b) == {'CONTROL_FAILED'}


def test_B_control_missing_is_failed():
    b = good_bundle()
    b['probes'][2] = None
    assert 'CONTROL_FAILED' in reasons(b)


def test_B_probe_classification_requires_R_output():
    assert off.classify_probe(0, 'SXPROBE|h.org|443|CONNECTED|2.6\n', 'h.org', 443)['outcome'] == 'CONNECTED'
    e = off.classify_probe(1, 'SXPROBE|h.org|443|ERROR: cannot open the connection|0.01\n', 'h.org', 443)
    assert e['outcome'] == 'ERROR'
    for code, out in [(1, ''), (1, 'Error: R not started'), (0, 'SXPROBE|h.org|443|ERROR: x|0.1\n'),
                      (1, 'SXPROBE|other.org|443|ERROR: x|0.1\n'), (None, 'SXPROBE|h.org|443|CONNECTED|1\n'),
                      (0, 'SXPROBE|h.org|443|CONNECTED|1\nSXPROBE|h.org|443|CONNECTED|1\n')]:
        assert off.classify_probe(code, out, 'h.org', 443)['outcome'] == 'INVALID'


def test_B_probe_script_is_five_lines_and_parses_in_R(tmp_path):
    src = off.probe_r_source('cloud.r-project.org', 443, 10)
    assert len(src.strip().splitlines()) == 5 and 'socketConnection' in src and 'timeout = 10' in src
    with pytest.raises(ValueError):
        off.probe_r_source('evil"; system("x")', 443, 10)
    rs = Path('C:/Program Files/R/R-4.6.2/bin/x64/Rscript.exe')
    if not rs.exists():
        pytest.skip('native R not installed here (the bundled R ran this script in the dry run)')
    f = tmp_path / 'p.R'
    f.write_text(src, encoding='utf-8')
    r = subprocess.run([str(rs), '--vanilla', '-e', f'invisible(parse(file = "{f.as_posix()}")); cat("PARSED")'],
                       capture_output=True, text=True, timeout=120)
    assert 'PARSED' in r.stdout, r.stderr


# --------------------------------------------------------------------------------------- unrelated state
@pytest.mark.parametrize('what', ['rule_props', 'rule_removed', 'profile_persistent', 'profile_active', 'netsh'])
def test_B_unrelated_state_changed(what):
    b = good_bundle()
    st = b['state']
    if what == 'rule_props':
        st['rules_after_PersistentStore.json'][0]['Enabled'] = 'False'
    elif what == 'rule_removed':
        st['rules_after_PersistentStore.json'].pop(1)
    elif what == 'profile_persistent':
        st['profiles_after_PersistentStore.json'][1]['DefaultOutboundAction'] = 'Block'
    elif what == 'profile_active':
        st['profiles_after_ActiveStore.json'][0]['Enabled'] = 'False'
    else:
        st['netsh_allprofiles_after.txt'] = 'Domain Profile Settings:\nState OFF\n'
    assert 'UNRELATED_STATE_CHANGED' in reasons(b)


# ---------------------------------------------------------------------------------------------- monitor
def test_B_monitor_successful_connection_while_blocked_fails():
    row = f'{ts(30)},BLOCKED,4242,R/bin/x64/Rterm.exe,TCP,10.0.0.2:50000,203.0.113.7:443,Established,EXTERNAL_CONNECTED'
    b = good_bundle()
    b['monitor_csv'] = monitor_csv([row])
    assert reasons(b) == {'MONITOR_CONNECTION'}


def test_B_monitor_pre_post_probe_connection_and_blocked_attempt_are_not_failures():
    rows = [f'{ts(3)},PRE,1,R/bin/x64/Rscript.exe,TCP,10.0.0.2:5,203.0.113.7:443,Established,EXTERNAL_CONNECTED',
            f'{ts(12)},BLOCKED,1,R/bin/x64/Rscript.exe,TCP,10.0.0.2:6,203.0.113.7:443,SynSent,EXTERNAL_ATTEMPT',
            f'{ts(20)},BLOCKED,2,StatExplore.exe,TCP,127.0.0.1:7,127.0.0.1:8,Established,loopback']
    b = good_bundle()
    b['monitor_csv'] = monitor_csv(rows)
    v = check(b)
    assert v['status'] == 'PASS', v['failures']
    assert v['monitor']['blocked_external_attempts'] == 1 and v['monitor']['probe_connections_seen_pre_post'] == 1


@pytest.mark.parametrize('kw', [{'end': False}, {'gap': 40.0}, {'start': 20}, {'stop': 50}, {'unreadable': 'Rterm:99'}])
def test_B_monitor_invalid(kw):
    b = good_bundle()
    b['monitor_csv'] = monitor_csv(**kw)
    assert 'MONITOR_INVALID' in reasons(b)


def test_B_monitor_malformed_or_missing():
    b = good_bundle()
    b['monitor_csv'] = 'time,process\n'
    assert 'MONITOR_INVALID' in reasons(b)
    b['monitor_csv'] = None
    assert 'MONITOR_INVALID' in reasons(b)


# ---------------------------------------------------------------------------------------------- workload
@pytest.mark.parametrize('mut', ['exit', 'not_started', 'step', 'kit_cases', 'record_not_ok', 'stray', 'missing_step'])
def test_B_workload_failed(mut):
    b = good_bundle()
    if mut == 'exit':
        b['firewall']['workload_exit'] = 1
    elif mut == 'not_started':
        b['firewall']['workload_started'] = False
    elif mut == 'step':
        b['workload']['steps']['gui_launch']['ok'] = False
    elif mut == 'kit_cases':
        b['workload']['steps']['kit_subset']['requested'] = b['workload']['steps']['kit_subset']['requested'][:-1]
    elif mut == 'record_not_ok':
        b['workload']['ok'] = False
    elif mut == 'stray':
        b['firewall']['stray_after_workload'] = {'pid': 7, 'image_rel': 'R/bin/x64/Rterm.exe'}
    else:
        del b['workload']['steps']['selftest_full']
    assert 'WORKLOAD_FAILED' in reasons(b)


def test_B_workflow_item_reached_only_by_kit_fails_with_kit():
    b = good_bundle()
    b['workload']['steps']['kit_subset']['ok'] = False
    fails = [f['detail'] for f in check(b)['failures'] if f['reason'] == 'WORKLOAD_FAILED']
    for item in ('multiple_imputation', 'education_copy_export', 'cancellation', 'replay', 'new_dependency_glmmadaptive_fit'):
        assert any(d.startswith(item + ':') for d in fails), item


# --------------------------------------------------------------------------------------- sequence / records
def test_B_events_out_of_order_invalid():
    b = good_bundle()
    b['firewall']['times']['workload_start'] = ts(7)   # before the rules were verified
    assert 'EVIDENCE_INVALID' in reasons(b)
    b = good_bundle()
    b['probes'][2] = probe(2, 'ERROR', finished=ts(20))  # probe 2 after the workload had started
    assert 'EVIDENCE_INVALID' in reasons(b)


def test_B_time_parser_accepts_powershell_o_format():
    a = off.parse_time('2099-12-31T10:00:01.1234567-05:00')
    assert a == T0 + datetime.timedelta(seconds=1, microseconds=123456)
    for bad in ('2099-12-31T10:00:01', 'yesterday', None):
        with pytest.raises((ValueError, TypeError)):
            off.parse_time(bad)


def test_B_firewall_record_missing_or_malformed_invalid():
    b = good_bundle()
    b['firewall'] = None
    v = check(b)
    assert v['reasons'] == ['EVIDENCE_INVALID'] and v['status'] == 'FAIL'
    b['firewall'] = {'__malformed__': 'offline_firewall.json'}
    assert check(b)['reasons'] == ['EVIDENCE_INVALID']


def test_B_powershell_scalar_and_null_lists_normalised():
    assert off.as_list(None) == [] and off.as_list({'a': 1}) == [{'a': 1}] and off.as_list([1]) == [1]


# ---------------------------------------------------------------------------------- BLOCKED without elevation
def test_B_not_elevated_is_blocked_never_pass():
    v = check({'firewall': {'elevated': False, 'reason': 'REFUSED[NOT_ELEVATED]', 'rules_created': []}, 'probes': {}, 'state': {}})
    assert v['status'] == 'BLOCKED' and v['reasons'] == ['NOT_ELEVATED']


def test_B_not_elevated_with_rules_recorded_is_fail():
    b = good_bundle()
    b['firewall']['elevated'] = False
    v = check(b)
    assert v['status'] == 'FAIL' and {'NOT_ELEVATED', 'EVIDENCE_INVALID'} == set(v['reasons'])


def test_B_declined_prompt_without_stage_record_is_blocked():
    v = check({'firewall': None, 'session': {'elevation': {'declined': True, 'elevated': False}}, 'probes': {}, 'state': {}})
    assert v['status'] == 'BLOCKED' and v['reasons'] == ['NOT_ELEVATED']


def test_B_stale_rules_block():
    b = good_bundle()
    b['firewall'].update(stale_rules='SX160-OFFLINE-20990101_000000_ffffffff-2', rules_created=[], rules_activestore=[])
    v = check(b)
    assert v['status'] == 'BLOCKED' and 'STALE_RULES' in v['reasons']


def test_B_round_with_unbound_contract_refuses_before_anything(tmp_path, capsys):
    rc = off.main(['round', '--portable-zip', str(tmp_path / 'p.zip'), '--kit-zip', str(tmp_path / 'k.zip'),
                   '--runs-dir', str(tmp_path / 'runs'), '--results-dir', str(tmp_path / 'res')])
    assert rc == 2 and 'UNBOUND_PLACEHOLDER' in capsys.readouterr().out
    assert not (tmp_path / 'runs').exists() and not (tmp_path / 'res').exists()


def test_B_one_elevation_launcher_is_single_runas():
    args = off.ps_args('Round', Portable='E:\\x y\\StatExplore', Out='E:\\o', Stamp=STAMP)
    cmd = off.elevated_launcher(args)
    assert cmd[0] == 'powershell.exe' and cmd[-2] == '-EncodedCommand'
    script = base64.b64decode(cmd[-1]).decode('utf-16-le')
    assert script.count('Start-Process') == 1 and '-Verb RunAs -Wait -PassThru' in script and 'exit 1223' in script
    assert '"E:\\x y\\StatExplore"' in script
    with pytest.raises(ValueError):
        off.win_cmdline(['a"b'])
    with pytest.raises(ValueError):
        off.win_cmdline(['E:\\dir\\'])


# --------------------------------------------------------------------------------------------- cleanup naming
def test_B_cleanup_naming_only_this_stamp():
    existing = [f'SX160-OFFLINE-{STAMP}-1', f'SX160-OFFLINE-{STAMP}-12', 'SX160-OFFLINE-20990101_000000_ffffffff-1',
                f'SX151-OFFLINE-{STAMP}-1', 'Core Networking - DNS (UDP-Out)', f'X-SX160-OFFLINE-{STAMP}-1']
    assert off.cleanup_rule_names(STAMP, existing) == existing[:2]
    with pytest.raises(ValueError):
        off.cleanup_rule_names('2099*', existing)


def test_B_cleanup_cli_rejects_bad_stamp_without_launching(capsys):
    assert off.main(['--cleanup', '20991231_235959_*']) == 2
    assert 'Invalid stamp' in capsys.readouterr().out


# ----------------------------------------------------------------------------------------- PowerShell stage
def test_B_powershell_stage_static_shape():
    s = off.PS1.read_text(encoding='utf-8')
    new = [ln for ln in s.splitlines() if 'New-NetFirewallRule' in ln and not ln.lstrip().startswith('#')]
    creating = [ln for ln in new if '-WhatIf' not in ln]
    assert len(creating) == 1 and '-Direction Outbound -Action Block -Program $e.path -Profile Any -Enabled True' in \
        s[s.index(creating[0]):s.index(creating[0]) + 400]
    for narrow in ('-LocalPort', '-RemotePort', '-RemoteAddress', '-LocalAddress', '-Protocol', '-InterfaceType',
                   '-InterfaceAlias', '-Service', '-Package', '-LocalUser'):
        assert narrow not in s[s.index(creating[0]):s.index(creating[0]) + 400]
    assert s.index('if (-not $result.elevated)') < s.index(creating[0])
    assert s.index('Get-Inventory') < s.index(creating[0]) and s.index('Invoke-Probe 1') < s.index(creating[0])
    fin = s.index('} finally {')
    assert s.index('Remove-NetFirewallRule -Name $name', fin) > fin and '-PolicyStore ActiveStore' in s[fin:]
    assert '$RulePrefixRoot = "SX160-OFFLINE-"' in s and "'^\\d{8}_\\d{6}_[0-9a-f]{8}$'" in s


# ----------------------------------------------------------------------------------------- evidence ZIP
def test_B_evidence_zip_roundtrip_and_tamper(tmp_path):
    b = good_bundle()
    e = tmp_path / 'Session'
    e.mkdir()
    off.dump(e / 'offline_firewall.json', b['firewall'])
    off.dump(e / 'offline_workload.json', b['workload'])
    off.dump(e / 'inventory.json', b['inventory'])
    (e / 'netmon.csv').write_text(b['monitor_csv'], encoding='utf-8')
    for k, p in b['probes'].items():
        off.dump(e / f'probe_step{k}.json', p)
    for n, v in b['state'].items():
        if n.endswith('.json'):
            off.dump(e / n, v)
        else:
            (e / n).write_text(v, encoding='utf-8')
    z = tmp_path / 'ev.zip'
    assert off.package_evidence(e, z) == len(list(e.iterdir())) - 1
    assert check(off.load_bundle(z))['status'] == 'PASS'
    assert check(off.load_bundle(e))['status'] == 'PASS'
    t = tmp_path / 'tampered.zip'
    with zipfile.ZipFile(z) as a, zipfile.ZipFile(t, 'w') as w:
        for i in a.infolist():
            data = a.read(i)
            w.writestr(i.filename, data.replace(b'"workload_exit": 0', b'"workload_exit": 1') if i.filename == 'offline_firewall.json' else data)
    with pytest.raises(ValueError):
        off.load_bundle(t)
    shutil.rmtree(e)
