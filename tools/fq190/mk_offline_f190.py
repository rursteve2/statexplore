"""Generate the predeclared F190 offline contract tools/fq190/contracts/offline_f190.json (deterministic).

    python mk_offline_f190.py [--check]

Source: the committed predeclared F181 contract (tools/fq181/contracts/offline_f181.json) and the program list of the sealed v1.8.1
binding as reference_programs_v181. F190 changes only names, the candidate placeholders (1.9.0), the kit id (SX-ACC-1.9.0-1) and one
kit topic: time_counts_accuracy = X190. Method, controls, monitor, state record, pass rule and the A1 rehearsal bytes (official v1.6.3)
are unchanged. --check: exit 1 when the committed file differs.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / 'fq181' / 'contracts' / 'offline_f181.json'
OUT = HERE / 'contracts' / 'offline_f190.json'
sys.path.insert(0, str(HERE))
import f190_rules as R  # noqa: E402

BOUND = HERE.parents[1] / R.EVIDENCE_V181_BINDING
HISTORY = ('derived_from', 'reference_', 'decision', 'protocol', 'rehearsal')         # texts that name earlier versions on purpose


def _next(o):
    """every F181 / v1.8.1 name one version further (used only on the keys that describe this candidate)."""
    t = json.dumps(o, ensure_ascii=False)
    for a, b in (('SX181', 'SX190'), ('SX_F181', 'SX_F190'), ('f181_offline', 'f190_offline'), ('Run_Offline_F181', 'Run_Offline_F190'),
                 ('SX-ACC-1.8.1-1', 'SX-ACC-1.9.0-1'), ('StatExplore-1.8.1-', 'StatExplore-1.9.0-'), ('UNBOUND: 1.8.1', 'UNBOUND: 1.9.0'),
                 ('F181 summary', 'F190 summary')):
        t = t.replace(a, b)
    return json.loads(t)


def build() -> str:
    if hashlib.sha256(BOUND.read_bytes()).hexdigest() != R.V181_REFERENCE['binding_sha256']:
        raise SystemExit('REFUSED[ARCHIVE_HASH_MISMATCH] the committed v1.8.1 binding is not the sealed one')
    c = json.loads(SRC.read_text(encoding='utf-8'))
    o = {}
    for k, v in c.items():
        o[k] = v if k.startswith(HISTORY) else _next(v)
        if k == 'reference_programs_v180_note':
            o['reference_programs_v181'] = list(json.loads(BOUND.read_text(encoding='utf-8'))['offline']['programs'])
            o['reference_programs_v181_note'] = (
                'The bound program list of the v1.8.1 candidate (sealed F181 binding 8e865ab8...). The R package added in v1.9.0 (pscl) brings no '
                'executable, so the same programs are expected; the binding still takes the v1.9.0 list from disk (`f190_offline.py inventory`).')
    o['contract'], o['version'] = 'offline_f190', R.VERSION
    o['decision'] = c['decision'].rstrip(')') + '; for v1.9.0 on the final v1.9.0 Windows portable; whether and when the owner runs it is not decided; no ' \
                                                'pass transferred from v1.8.1)'
    o['protocol'] = c['protocol'].rstrip(')') + '; v1.9.0: tools/fq190 runner 1.0.0-F190.0)'
    o['derived_from'] = ('F181 runner 1.0.0-F181.0: contracts/offline_f181.json (committed predeclared, tools/fq181; sealed for v1.8.1 as f9fd8f2b...), '
                         'f181_offline.py and offline/SX181_Offline_Firewall.ps1, token-ported by tools/fq190/port_f190.py; method, controls, monitor, '
                         'state record and pass rule unchanged')
    k = o['kit']
    k['v160_cases']['time_counts_accuracy'] = 'X190'
    k['v160_cases_note'] += '. F190: + time_counts_accuracy = X190 (time to an event, counts with many zeros, diagnostic accuracy)'
    o['workflow_coverage']['time_counts_accuracy'] = ['kit:time_counts_accuracy']
    o['workflow_coverage_note'] += ' F190: + time_counts_accuracy = X190.'
    t = json.dumps(c['rehearsal'], ensure_ascii=False)
    for a, b in (('F181 tool', 'F190 tool'), ('v1.8.1 candidate', 'v1.9.0 candidate'), ('tools/fq181/mk_offline_rehearsal_f181.py', 'tools/fq190/mk_offline_rehearsal_f190.py'),
                 ('SX181_Offline', 'SX190_Offline'), ('v1.8.1 G4', 'v1.9.0 G4'), ('meta_analysis, meta_page and aud180_corrections topics removed (the v1.6.3 kit has none of S170, X171, X180, P180, X181)',
                                                                                    'meta_analysis, meta_page, aud180_corrections and time_counts_accuracy topics removed (the v1.6.3 kit has none of S170, X171, X180, P180, X181, X190)')):
        if a not in t:
            raise SystemExit(f'rehearsal text not found: {a}')
        t = t.replace(a, b)
    o['rehearsal'] = json.loads(t)
    blob = json.dumps({kk: vv for kk, vv in o.items() if not kk.startswith(HISTORY)})
    left = re.findall(r'.{20}(?:SX181|f181_offline|_F181).{10}', blob)
    if left:
        raise SystemExit(f'v1.8.1 names left: {left}')
    return json.dumps(o, indent=2, ensure_ascii=False) + '\n'


def main(argv) -> int:
    txt = build()
    if '--check' in argv:
        same = OUT.is_file() and OUT.read_text(encoding='utf-8') == txt
        print('offline_f190.json equals its regeneration' if same else 'offline_f190.json STALE')
        return 0 if same else 1
    OUT.write_bytes(txt.encode('utf-8'))
    print('written', OUT.name, hashlib.sha256(txt.encode('utf-8')).hexdigest())
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
