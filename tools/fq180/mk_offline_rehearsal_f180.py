"""Write the A1 REHEARSAL contract of the F180 offline round (method rehearsal on official released bytes).

    python mk_offline_rehearsal_f180.py <sealed v1.6.3 offline_f163.json> <out rehearsal contract JSON>

The F180 offline contract (contracts/offline_f180.json) with every candidate-specific value taken from the SEALED v1.6.3
offline contract (SHA-256 pinned below: candidate block = the official v1.6.3 portable / exe / kit, the 19 bound programs,
kit id / folder), ps1_sha256 = the F180 PowerShell stage (offline/SX180_Offline_Firewall.ps1), and the sem_cfa,
aud170_preflight, meta_analysis and meta_page topics removed (the v1.6.3 kit has none of S170, X171, X180, P180). status REHEARSAL: its result is evidence of the method only, never of the
v1.8.0 candidate (no pass is transferred across builds). Deterministic; refuses any other input.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SEALED_F163_OFFLINE_SHA256 = 'c28463abff4795843060b06a79b1a22dcbf4dd7aeae4f74c7e6accac8ccd4390'   # E:\q3\contracts\offline_f163.json (bound v1.6.3 runner)


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def build(sealed_path: Path) -> dict:
    if sha(sealed_path) != SEALED_F163_OFFLINE_SHA256:
        raise SystemExit(f'REFUSED[ARCHIVE_HASH_MISMATCH] {sealed_path} is not the sealed v1.6.3 offline contract')
    sealed = json.loads(sealed_path.read_text(encoding='utf-8'))
    c = json.loads((HERE / 'contracts' / 'offline_f180.json').read_text(encoding='utf-8'))
    c['status'] = 'REHEARSAL'
    c['candidate'] = dict(sealed['candidate'])
    c['programs'] = list(sealed['programs'])
    c['ps1_sha256'] = sha(HERE / 'offline' / 'SX180_Offline_Firewall.ps1')
    c['kit']['id'] = sealed['kit']['id']
    c['kit']['kit_dir'] = sealed['kit']['kit_dir']
    c['kit']['v160_cases'] = {k: v for k, v in c['kit']['v160_cases'].items() if k not in ('sem_cfa', 'aud170_preflight', 'meta_analysis', 'meta_page')}
    c['workflow_coverage'] = {k: v for k, v in c['workflow_coverage'].items() if k not in ('cfa_sem', 'sem_preflight_aud170', 'meta_analysis')}
    c['rehearsal_basis'] = {'sealed_v163_offline_contract_sha256': SEALED_F163_OFFLINE_SHA256,
                            'note': 'REHEARSAL on the official v1.6.3 bytes: method evidence only, never a v1.8.0 G4 result'}
    return c


def main(argv) -> int:
    if len(argv) != 2:
        print(__doc__); return 64
    c = build(Path(argv[0]))
    Path(argv[1]).parent.mkdir(parents=True, exist_ok=True)
    Path(argv[1]).write_bytes((json.dumps(c, indent=2, ensure_ascii=False) + '\n').encode('utf-8'))
    print(f'REHEARSAL CONTRACT: {argv[1]} (candidate {c["candidate"]["version"]} {c["candidate"]["portable_zip_sha256"][:12]}..., '
          f'{len(c["programs"])} programs, ps1 {c["ps1_sha256"][:12]}...)')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
