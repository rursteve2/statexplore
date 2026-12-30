"""Generate the predeclared F181 offline contract tools/fq181/contracts/offline_f181.json (deterministic).

    python mk_offline_f181.py [--check]

Source: the committed predeclared F180 contract (tools/fq180/contracts/offline_f180.json) and the program list of the sealed v1.8.0
binding as reference_programs_v180. F181 changes only names, the candidate placeholders (1.8.1), the kit id (SX-ACC-1.8.1-1) and one
kit topic: aud180_corrections = X181. Method, controls, monitor, state record, pass rule and the A1 rehearsal bytes (official v1.6.3)
are unchanged. --check: exit 1 when the committed file differs.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / 'fq180' / 'contracts' / 'offline_f180.json'
OUT = HERE / 'contracts' / 'offline_f181.json'
sys.path.insert(0, str(HERE))
import f181_rules as R  # noqa: E402

BOUND = HERE.parents[1] / R.EVIDENCE_V180_BINDING
HISTORY = ('derived_from', 'reference_', 'decision', 'protocol', 'rehearsal')         # texts that name earlier versions on purpose


def _next(o):
    """every F180 / v1.8.0 name one version further (used only on the keys that describe this candidate)."""
    t = json.dumps(o, ensure_ascii=False)
    for a, b in (('SX180', 'SX181'), ('SX_F180', 'SX_F181'), ('f180_offline', 'f181_offline'), ('Run_Offline_F180', 'Run_Offline_F181'),
                 ('SX-ACC-1.8.0-1', 'SX-ACC-1.8.1-1'), ('StatExplore-1.8.0-', 'StatExplore-1.8.1-'), ('UNBOUND: 1.8.0', 'UNBOUND: 1.8.1'),
                 ('F180 summary', 'F181 summary')):
        t = t.replace(a, b)
    return json.loads(t)


def build() -> str:
    if hashlib.sha256(BOUND.read_bytes()).hexdigest() != R.V180_REFERENCE['binding_sha256']:
        raise SystemExit('REFUSED[ARCHIVE_HASH_MISMATCH] the committed v1.8.0 binding is not the sealed one')
    c = json.loads(SRC.read_text(encoding='utf-8'))
    o = {}
    for k, v in c.items():
        o[k] = v if k.startswith(HISTORY) else _next(v)
        if k == 'reference_programs_v171_note':
            o['reference_programs_v180'] = list(json.loads(BOUND.read_text(encoding='utf-8'))['offline']['programs'])
            o['reference_programs_v180_note'] = (
                'The bound program list of the v1.8.0 candidate (sealed F180 binding 8e53e841...). v1.8.1 changes no R package and adds no '
                'executable, so the same programs are expected; the binding still takes the v1.8.1 list from disk (`f181_offline.py inventory`).')
    o['contract'], o['version'] = 'offline_f181', R.VERSION
    o['decision'] = c['decision'].rstrip(')') + '; for v1.8.1 on the final v1.8.1 Windows portable; whether and when the owner runs it is not decided; no ' \
                                                'pass transferred from v1.8.0)'
    o['protocol'] = c['protocol'].rstrip(')') + '; v1.8.1: tools/fq181 runner 1.0.0-F181.0)'
    o['derived_from'] = ('F180 runner 1.0.0-F180.0: contracts/offline_f180.json (committed predeclared, tools/fq180; sealed for v1.8.0 as 26d7f5dc...), '
                         'f180_offline.py and offline/SX180_Offline_Firewall.ps1, token-ported by tools/fq181/port_f181.py; method, controls, monitor, '
                         'state record and pass rule unchanged')
    k = o['kit']
    k['v160_cases']['aud180_corrections'] = 'X181'
    k['v160_cases_note'] += '. F181: + aud180_corrections = X181 (the corrections of the independent review of v1.8.0)'
    o['workflow_coverage']['meta_analysis'].append('kit:aud180_corrections')
    o['workflow_coverage_note'] += ' F181: + X181 in meta_analysis.'
    t = json.dumps(c['rehearsal'], ensure_ascii=False)
    for a, b in (('F180 tool', 'F181 tool'), ('v1.8.0 candidate', 'v1.8.1 candidate'), ('tools/fq180/mk_offline_rehearsal_f180.py', 'tools/fq181/mk_offline_rehearsal_f181.py'),
                 ('SX180_Offline', 'SX181_Offline'), ('v1.8.0 G4', 'v1.8.1 G4'), ('meta_analysis and meta_page topics removed (the v1.6.3 kit has none of S170, X171, X180, P180)',
                                                                                    'meta_analysis, meta_page and aud180_corrections topics removed (the v1.6.3 kit has none of S170, X171, X180, P180, X181)')):
        if a not in t:
            raise SystemExit(f'rehearsal text not found: {a}')
        t = t.replace(a, b)
    o['rehearsal'] = json.loads(t)
    blob = json.dumps({kk: vv for kk, vv in o.items() if not kk.startswith(HISTORY)})
    left = re.findall(r'.{20}(?:SX180|f180_offline|_F180).{10}', blob)
    if left:
        raise SystemExit(f'v1.8.0 names left: {left}')
    return json.dumps(o, indent=2, ensure_ascii=False) + '\n'


def main(argv) -> int:
    txt = build()
    if '--check' in argv:
        same = OUT.is_file() and OUT.read_text(encoding='utf-8') == txt
        print('offline_f181.json equals its regeneration' if same else 'offline_f181.json STALE')
        return 0 if same else 1
    OUT.write_bytes(txt.encode('utf-8'))
    print('written', OUT.name, hashlib.sha256(txt.encode('utf-8')).hexdigest())
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
