"""Generate the predeclared F170 offline contract tools/fq170/contracts/offline_f170.json (deterministic).

    python mk_offline_f170.py [--check] [<sealed v1.6.3 offline_f163.json>]

Source: the committed predeclared F163 contract tools/fq163/contracts/offline_f163.json (method unchanged) + the program
list of the SEALED v1.6.3 offline contract (c28463ab..., E:\\q3\\contracts\\offline_f163.json of the bound v1.6.3 runner)
as reference_programs_v163. F170 changes only names (SX170-OFFLINE-, SX_F170_OFFLINE_*, offline_f170.json,
f170_offline.py, SX170_Offline_Firewall.ps1), the candidate placeholders (1.7.0), the kit id (SX-ACC-1.7.0-1) and one kit
topic: sem_cfa = S170 (the CFA/SEM acceptance case). Method, controls, monitor, state record and pass rule unchanged.
--check: exit 1 when the committed file differs from the regeneration.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / 'fq163' / 'contracts' / 'offline_f163.json'
OUT = HERE / 'contracts' / 'offline_f170.json'
SEALED_F163_OFFLINE_SHA256 = 'c28463abff4795843060b06a79b1a22dcbf4dd7aeae4f74c7e6accac8ccd4390'
DEFAULT_SEALED = Path('E:/q3/contracts/offline_f163.json')


def build(sealed_path: Path) -> str:
    if hashlib.sha256(sealed_path.read_bytes()).hexdigest() != SEALED_F163_OFFLINE_SHA256:
        raise SystemExit(f'REFUSED[ARCHIVE_HASH_MISMATCH] {sealed_path} is not the sealed v1.6.3 offline contract')
    c = json.loads(SRC.read_text(encoding='utf-8'))
    sealed = json.loads(sealed_path.read_text(encoding='utf-8'))
    o = {}
    for k, v in c.items():
        o[k] = v
        if k == 'reference_programs_v162_note':
            o['reference_programs_v163'] = list(sealed['programs'])
            o['reference_programs_v163_note'] = (
                'The bound program list of the v1.6.3 candidate (sealed offline_f163.json c28463ab...). v1.7.0 adds the R packages '
                'lavaan, semTools, pbivnorm and quadprog (OWN-170-05; package DLLs, no executable), so the same programs are expected; '
                'the binding still takes the v1.7.0 list from disk (`f170_offline.py inventory`).')
    o['contract'] = 'offline_f170'
    o['version'] = '1.0.0-F170.0'
    o['decision'] = c['decision'].replace(
        'postponed to the final v1.6.3 Windows portable by owner decision 6; no pass transferred from v1.6.2, v1.6.1 or v1.6.0)',
        'postponed to the final v1.6.3 Windows portable by owner decision 6; for v1.7.0 run on the final v1.7.0 Windows portable '
        '(integrated candidate item 4); no pass transferred from v1.6.3, v1.6.2, v1.6.1 or v1.6.0)')
    assert o['decision'] != c['decision']
    o['protocol'] = c['protocol'].replace('v1.6.1 / v1.6.2 / v1.6.3: unchanged method (tools/fq161 runner 1.0.0-F161.0, tools/fq162 runner 1.0.0-F162.0, tools/fq163 runner 1.0.0-F163.0)',
                                          'v1.6.1 / v1.6.2 / v1.6.3 / v1.7.0: unchanged method (tools/fq161 runner 1.0.0-F161.0, tools/fq162 runner 1.0.0-F162.0, '
                                          'tools/fq163 runner 1.0.0-F163.0, tools/fq170 runner 1.0.0-F170.0)')
    assert o['protocol'] != c['protocol']
    o['derived_from'] = ('F163 runner 1.0.0-F163.0: contracts/offline_f163.json (committed predeclared, tools/fq163; sealed for v1.6.3 as c28463ab...), '
                         'f163_offline.py and offline/SX163_Offline_Firewall.ps1, token-ported by tools/fq170/port_f170.py (rule prefix SX170-OFFLINE-, '
                         'evidence SX_F170_OFFLINE_*, contract offline_f170.json); method, controls, monitor, state record and pass rule unchanged '
                         '(F163 = the F162 / F161 / F160 method)')
    o['binding_rule'] = c['binding_rule'].replace('f163_offline.py', 'f170_offline.py').replace('SX163_Offline_Firewall.ps1', 'SX170_Offline_Firewall.ps1')
    assert o['binding_rule'].count('f170_offline.py') == 2 and 'SX170_Offline' in o['binding_rule']
    o['candidate'] = {k: (v.replace('1.6.3', '1.7.0') if isinstance(v, str) else v) for k, v in c['candidate'].items()}
    o['ps1_sha256'] = c['ps1_sha256'].replace('SX163', 'SX170')
    o['rule_prefix'] = 'SX170-OFFLINE-'
    o['rule_name'] = c['rule_name'].replace('SX163', 'SX170')
    k = json.loads(json.dumps(c['kit']))
    k['id'] = k['id'].replace('SX-ACC-1.6.3-1', 'SX-ACC-1.7.0-1')
    k['kit_dir'] = k['kit_dir'].replace('1.6.3', '1.7.0')
    k['v160_cases']['sem_cfa'] = 'S170'
    k['command_note'] = k['command_note'].replace('re-check against the SX-ACC-1.6.3-1 kit CLI at binding', 're-check against the SX-ACC-1.7.0-1 kit CLI at binding')
    k['v160_cases_note'] = k['v160_cases_note'] + ('. F170: + sem_cfa = S170 (the v1.7.0 CFA/SEM case, tracker rows A01..E03: lavaan fits through '
                                                   'the bundled R library, offline by construction; no GUI)')
    assert k['command_note'] != c['kit']['command_note']
    o['kit'] = k
    wc = dict(c['workflow_coverage']); wc['cfa_sem'] = ['kit:sem_cfa']
    o['workflow_coverage'] = wc
    o['workflow_coverage_note'] = c['workflow_coverage_note'] + ' F170: + cfa_sem (S170, the v1.7.0 CFA/SEM routes).'
    o['evidence'] = [e.replace('SX_F163_OFFLINE', 'SX_F170_OFFLINE') for e in c['evidence']]
    o['pass_rule'] = c['pass_rule'].replace('f163_offline', 'f170_offline').replace('SX163', 'SX170')
    r = dict(c['rehearsal'])
    r['purpose'] = r['purpose'].replace('F163 tool', 'F170 tool').replace('v1.6.3 candidate', 'v1.7.0 candidate')
    r['artifact'] = ('official v1.6.3 portable StatExplore-1.6.3-portable.zip e0b382e568d531517899e1ae7b2aa8af4d3f278d9701a5a33585d7c097c17c1f + '
                     'StatExplore-1.6.3-Acceptance-Kit.zip 2e569348ac122ce1c82813def6af8f672363c63ccb7b616aa9af21acf098863c')
    r['contract'] = ('generated by tools/fq170/mk_offline_rehearsal_f170.py: this contract with the candidate / programs / kit values of the SEALED '
                     'v1.6.3 offline contract (c28463ab...), ps1_sha256 of offline/SX170_Offline_Firewall.ps1, kit id SX-ACC-1.6.3-1, the '
                     'sem_cfa topic removed (the v1.6.3 kit has no S170); status REHEARSAL')
    r['expected'] = r['expected'].replace('v1.6.2 bytes', 'v1.6.3 bytes').replace('v1.6.3 G4 result', 'v1.7.0 G4 result')
    assert 'v1.7.0 G4' in r['expected'] and 'v1.7.0 candidate' in r['purpose']
    o['rehearsal'] = r
    o['controls_summary'] = c['controls_summary'].replace('F163 summary', 'F170 summary').replace('Run_Offline_F163.cmd', 'Run_Offline_F170.cmd')
    assert 'Run_Offline_F170.cmd' in o['controls_summary']
    blob = json.dumps({kk: o[kk] for kk in ('rule_name', 'pass_rule', 'evidence', 'binding_rule', 'ps1_sha256', 'rule_prefix')})
    assert 'SX163' not in blob and 'f163' not in blob
    return json.dumps(o, indent=2, ensure_ascii=False) + '\n'


def main(argv) -> int:
    check = '--check' in argv
    rest = [x for x in argv if x != '--check']
    txt = build(Path(rest[0]) if rest else DEFAULT_SEALED)
    if check:
        same = OUT.is_file() and OUT.read_text(encoding='utf-8') == txt
        print('offline_f170.json equals its regeneration' if same else 'offline_f170.json STALE')
        return 0 if same else 1
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_bytes(txt.encode('utf-8'))
    print('written', OUT, hashlib.sha256(txt.encode('utf-8')).hexdigest())
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
