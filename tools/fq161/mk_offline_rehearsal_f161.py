"""Write the A1 REHEARSAL contract of the F161 offline round (method rehearsal on official released bytes).

    python mk_offline_rehearsal_f161.py <sealed v1.6.0 offline_f160.json> <out rehearsal contract JSON>

The F161 offline contract (contracts/offline_f161.json) with every candidate-specific value taken from the SEALED v1.6.0
offline contract (SHA-256 pinned below: candidate block = the official v1.6.0 portable / exe / kit, the 19 bound programs,
kit id / folder), ps1_sha256 = the F161 PowerShell stage (offline/SX161_Offline_Firewall.ps1), and the aud160_inspector
topic removed (the v1.6.0 kit has no X161). status REHEARSAL: its result is evidence of the method only, never of the
v1.6.1 candidate (no pass is transferred across builds). Deterministic; refuses any other input.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SEALED_F160_OFFLINE_SHA256 = '2451d0cfd57e33eaecbe4f5900d8f677e39d72384090242f163ec231927da6a4'   # E:\sx160fq\contracts\offline_f160.json


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def build(sealed_path: Path) -> dict:
    if sha(sealed_path) != SEALED_F160_OFFLINE_SHA256:
        raise SystemExit(f'REFUSED[ARCHIVE_HASH_MISMATCH] {sealed_path} is not the sealed v1.6.0 offline contract')
    sealed = json.loads(sealed_path.read_text(encoding='utf-8'))
    c = json.loads((HERE / 'contracts' / 'offline_f161.json').read_text(encoding='utf-8'))
    c['status'] = 'REHEARSAL'
    c['candidate'] = dict(sealed['candidate'])
    c['programs'] = list(sealed['programs'])
    c['ps1_sha256'] = sha(HERE / 'offline' / 'SX161_Offline_Firewall.ps1')
    c['kit']['id'] = sealed['kit']['id']
    c['kit']['kit_dir'] = sealed['kit']['kit_dir']
    c['kit']['v160_cases'] = {k: v for k, v in c['kit']['v160_cases'].items() if k != 'aud160_inspector'}
    c['workflow_coverage'] = {k: v for k, v in c['workflow_coverage'].items() if k != 'longitudinal_inspector_aud160'}
    c['rehearsal_basis'] = {'sealed_v160_offline_contract_sha256': SEALED_F160_OFFLINE_SHA256,
                            'note': 'REHEARSAL on the official v1.6.0 bytes: method evidence only, never a v1.6.1 G4 result'}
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
