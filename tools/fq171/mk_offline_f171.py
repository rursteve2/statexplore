"""Generate the predeclared F171 offline contract tools/fq171/contracts/offline_f171.json (deterministic).

    python mk_offline_f171.py [--check]

Source: the committed predeclared F170 contract (tools/fq170/contracts/offline_f170.json) and the program list of the sealed
v1.7.0 binding (tests/fixtures/v171/bound_v1.7.0-3d2316f9/BINDING_F170.json) as reference_programs_v170. F171 changes only names
(SX171-OFFLINE-, SX_F171_OFFLINE_*, offline_f171.json, f171_offline.py, SX171_Offline_Firewall.ps1), the candidate placeholders
(1.7.1), the kit id (SX-ACC-1.7.1-1) and one kit topic: aud170_preflight = X171. Method, controls, monitor, state record, pass
rule and the A1 rehearsal bytes (official v1.6.3) unchanged. --check: exit 1 when the committed file differs.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / 'fq170' / 'contracts' / 'offline_f170.json'
OUT = HERE / 'contracts' / 'offline_f171.json'
sys.path.insert(0, str(HERE))
import f171_rules as R  # noqa: E402

BOUND = HERE.parents[1] / R.EVIDENCE_V170_BINDING
HISTORY = ('derived_from', 'reference_', 'decision', 'protocol', 'rehearsal')         # texts that name earlier versions on purpose


def _next(o):
    """every F170 / v1.7.0 name one version further (used only on the keys that describe this candidate)."""
    t = json.dumps(o, ensure_ascii=False)
    for a, b in (('SX170', 'SX171'), ('SX_F170', 'SX_F171'), ('f170_offline', 'f171_offline'), ('Run_Offline_F170', 'Run_Offline_F171'),
                 ('SX-ACC-1.7.0-1', 'SX-ACC-1.7.1-1'), ('StatExplore-1.7.0-', 'StatExplore-1.7.1-'), ('UNBOUND: 1.7.0', 'UNBOUND: 1.7.1'),
                 ('F170 summary', 'F171 summary')):
        t = t.replace(a, b)
    return json.loads(t)


def build() -> str:
    if hashlib.sha256(BOUND.read_bytes()).hexdigest() != R.V170_REFERENCE['binding_sha256']:
        raise SystemExit('REFUSED[ARCHIVE_HASH_MISMATCH] the committed v1.7.0 binding is not the sealed one')
    c = json.loads(SRC.read_text(encoding='utf-8'))
    programs = json.loads(BOUND.read_text(encoding='utf-8'))['offline']['programs']
    o = {}
    for k, v in c.items():
        o[k] = v if k.startswith(HISTORY) else _next(v)
        if k == 'reference_programs_v163_note':
            o['reference_programs_v170'] = list(programs)
            o['reference_programs_v170_note'] = (
                'The bound program list of the v1.7.0 candidate (sealed F170 binding a06dcd33...). v1.7.1 changes no R package and adds no '
                'executable, so the same programs are expected; the binding still takes the v1.7.1 list from disk (`f171_offline.py inventory`).')
    o['contract'], o['version'] = 'offline_f171', R.VERSION
    o['decision'] = c['decision'].rstrip(')') + '; for v1.7.1 on the final v1.7.1 Windows portable; the run itself is deferred by the owner, ' \
                                                'OWN-170-10: OWNER_DEFERRED, never a pass; no pass transferred from v1.7.0)'
    o['protocol'] = c['protocol'].rstrip(')') + '; v1.7.1: tools/fq171 runner 1.0.0-F171.0)'
    o['derived_from'] = ('F170 runner 1.0.0-F170.0: contracts/offline_f170.json (committed predeclared, tools/fq170; sealed for v1.7.0 as '
                         '01775589...), f170_offline.py and offline/SX170_Offline_Firewall.ps1, token-ported by tools/fq171/port_f171.py (rule '
                         'prefix SX171-OFFLINE-, evidence SX_F171_OFFLINE_*, contract offline_f171.json); method, controls, monitor, state '
                         'record and pass rule unchanged')
    k = o['kit']
    k['v160_cases']['aud170_preflight'] = 'X171'
    k['v160_cases_note'] += '. F171: + aud170_preflight = X171 (the v1.7.1 data-preflight corrections, Stop and the large diagram; fits through the bundled R; two windows)'
    o['workflow_coverage']['sem_preflight_aud170'] = ['kit:aud170_preflight']
    o['workflow_coverage_note'] += ' F171: + sem_preflight_aud170 (X171, the v1.7.1 corrections).'
    r = dict(c['rehearsal'])
    r['purpose'] = r['purpose'].replace('F170 tool', 'F171 tool').replace('v1.7.0 candidate', 'v1.7.1 candidate')
    r['contract'] = r['contract'].replace('tools/fq170/mk_offline_rehearsal_f170.py', 'tools/fq171/mk_offline_rehearsal_f171.py').replace(
        'SX170_Offline', 'SX171_Offline').replace('the sem_cfa topic removed (the v1.6.3 kit has no S170)',
                                                  'the sem_cfa and aud170_preflight topics removed (the v1.6.3 kit has neither S170 nor X171)')
    r['expected'] = r['expected'].replace('v1.7.0 G4', 'v1.7.1 G4')
    assert 'neither S170 nor X171' in r['contract'] and 'v1.7.1 G4' in r['expected'] and 'v1.7.1 candidate' in r['purpose']
    o['rehearsal'] = r
    blob = json.dumps({kk: vv for kk, vv in o.items() if not kk.startswith(HISTORY)})
    left = re.findall(r'.{20}(?:SX170|f170_offline|_F170).{10}', blob)
    assert not left, left
    return json.dumps(o, indent=2, ensure_ascii=False) + '\n'


def main(argv) -> int:
    txt = build()
    if '--check' in argv:
        same = OUT.is_file() and OUT.read_text(encoding='utf-8') == txt
        print('offline_f171.json equals its regeneration' if same else 'offline_f171.json STALE')
        return 0 if same else 1
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_bytes(txt.encode('utf-8'))
    print('written', OUT.name, hashlib.sha256(txt.encode('utf-8')).hexdigest())
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
