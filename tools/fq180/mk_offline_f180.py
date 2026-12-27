"""Generate the predeclared F180 offline contract tools/fq180/contracts/offline_f180.json (deterministic).

    python mk_offline_f180.py [--check]

Source: the committed predeclared F171 contract (tools/fq171/contracts/offline_f171.json) and the program list of the sealed v1.7.1
binding as reference_programs_v171. F180 changes only names, the candidate placeholders (1.8.0), the kit id (SX-ACC-1.8.0-1) and one
kit topics: meta_analysis = X180, meta_page = P180. Method, controls, monitor, state record, pass rule and the A1 rehearsal bytes (official v1.6.3)
are unchanged. --check: exit 1 when the committed file differs.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / 'fq171' / 'contracts' / 'offline_f171.json'
OUT = HERE / 'contracts' / 'offline_f180.json'
sys.path.insert(0, str(HERE))
import f180_rules as R  # noqa: E402

BOUND = HERE.parents[1] / R.EVIDENCE_V171_BINDING
HISTORY = ('derived_from', 'reference_', 'decision', 'protocol', 'rehearsal')         # texts that name earlier versions on purpose


def _next(o):
    """every F171 / v1.7.1 name one version further (used only on the keys that describe this candidate)."""
    t = json.dumps(o, ensure_ascii=False)
    for a, b in (('SX171', 'SX180'), ('SX_F171', 'SX_F180'), ('f171_offline', 'f180_offline'), ('Run_Offline_F171', 'Run_Offline_F180'),
                 ('SX-ACC-1.7.1-1', 'SX-ACC-1.8.0-1'), ('StatExplore-1.7.1-', 'StatExplore-1.8.0-'), ('UNBOUND: 1.7.1', 'UNBOUND: 1.8.0'),
                 ('F171 summary', 'F180 summary')):
        t = t.replace(a, b)
    return json.loads(t)


def build() -> str:
    if hashlib.sha256(BOUND.read_bytes()).hexdigest() != R.V171_REFERENCE['binding_sha256']:
        raise SystemExit('REFUSED[ARCHIVE_HASH_MISMATCH] the committed v1.7.1 binding is not the sealed one')
    c = json.loads(SRC.read_text(encoding='utf-8'))
    o = {}
    for k, v in c.items():
        o[k] = v if k.startswith(HISTORY) else _next(v)
        if k == 'reference_programs_v170_note':
            o['reference_programs_v171'] = list(json.loads(BOUND.read_text(encoding='utf-8'))['offline']['programs'])
            o['reference_programs_v171_note'] = (
                'The bound program list of the v1.7.1 candidate (sealed F171 binding 84ad66dc...). The five R packages added in v1.8.0 bring '
                'no executable, so the same programs are expected; the binding still takes the v1.8.0 list from disk (`f180_offline.py inventory`).')
    o['contract'], o['version'] = 'offline_f180', R.VERSION
    o['decision'] = c['decision'].rstrip(')') + '; for v1.8.0 on the final v1.8.0 Windows portable; whether and when the owner runs it is not decided; no ' \
                                                'pass transferred from v1.7.1)'
    o['protocol'] = c['protocol'].rstrip(')') + '; v1.8.0: tools/fq180 runner 1.0.0-F180.0)'
    o['derived_from'] = ('F171 runner 1.0.0-F171.0: contracts/offline_f171.json (committed predeclared, tools/fq171; sealed for v1.7.1 as 7d3a48ca...), '
                         'f171_offline.py and offline/SX171_Offline_Firewall.ps1, token-ported by tools/fq180/port_f180.py; method, controls, monitor, '
                         'state record and pass rule unchanged')
    k = o['kit']
    k['v160_cases']['meta_analysis'] = 'X180'
    k['v160_cases']['meta_page'] = 'P180'
    k['v160_cases_note'] += '. F180: + meta_analysis = X180 (the v1.8.0 meta-analysis; fits through the bundled R and metafor) and meta_page = P180 (its page, two windows)'
    o['workflow_coverage']['meta_analysis'] = ['kit:meta_analysis', 'kit:meta_page']
    o['workflow_coverage_note'] += ' F180: + meta_analysis (X180, P180).'
    t = json.dumps(c['rehearsal'], ensure_ascii=False)
    for a, b in (('F171 tool', 'F180 tool'), ('v1.7.1 candidate', 'v1.8.0 candidate'), ('tools/fq171/mk_offline_rehearsal_f171.py', 'tools/fq180/mk_offline_rehearsal_f180.py'),
                 ('SX171_Offline', 'SX180_Offline'), ('v1.7.1 G4', 'v1.8.0 G4'), ('the sem_cfa and aud170_preflight topics removed (the v1.6.3 kit has neither S170 nor X171)',
                                                                                    'the sem_cfa, aud170_preflight, meta_analysis and meta_page topics removed (the v1.6.3 kit has none of S170, X171, X180, P180)')):
        if a not in t:
            raise SystemExit(f'rehearsal text not found: {a}')
        t = t.replace(a, b)
    o['rehearsal'] = json.loads(t)
    blob = json.dumps({kk: vv for kk, vv in o.items() if not kk.startswith(HISTORY)})
    left = re.findall(r'.{20}(?:SX171|f171_offline|_F171).{10}', blob)
    if left:
        raise SystemExit(f'v1.7.1 names left: {left}')
    return json.dumps(o, indent=2, ensure_ascii=False) + '\n'


def main(argv) -> int:
    txt = build()
    if '--check' in argv:
        same = OUT.is_file() and OUT.read_text(encoding='utf-8') == txt
        print('offline_f180.json equals its regeneration' if same else 'offline_f180.json STALE')
        return 0 if same else 1
    OUT.write_bytes(txt.encode('utf-8'))
    print('written', OUT.name, hashlib.sha256(txt.encode('utf-8')).hexdigest())
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
