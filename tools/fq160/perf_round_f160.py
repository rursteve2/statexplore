"""PERF / PERFNEW rounds of runner 1.0.0-F160.0 (successor of perf_prepare_f151.py; OWN-160-03 / OWN-160-12: REQUIRED,
owner-attended idle blocks, never unattended).

    python perf_round_f160.py check --portable-zip <candidate portable ZIP> --source <extracted candidate source root>

Refuses unless the binding is complete for PERF (f160.require_bound('PERF')), the candidate portable ZIP is the bound one,
and the harness / new-workload driver of the bound candidate source are the bound SHA-256 (SX-BENCH-FROZEN 1.1.0 and
tools/perf_newwl_v160.py). It then prints the exact owner-attended commands (tools/perf_block.bat per block;
tools/perf_new_block.bat for calibration / timing). Measurements are made by the harness itself (its session ledger,
`verify`, `compare-session`); this round binds them to the candidate. Nothing is measured here.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import f160  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(); ap.add_argument('mode', choices=['check'])
    ap.add_argument('--portable-zip', type=Path, required=True); ap.add_argument('--source', type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        f160.require_bound('PERF')
        f160.verify_archive(a.portable_zip, f160.B['inputs']['portable']['sha256'], 'candidate portable')
        P = f160.B['perf']
        for rel, key in ((P['harness_file'], 'harness_sha256'), (P['new_workload_driver'], 'new_workload_driver_sha256')):
            h = f160.sha(a.source / rel)
            if h != P[key]:
                f160.refuse('RUNTIME_HASH_MISMATCH', f'{rel}: {h[:16]} is not the bound {str(P[key])[:16]}')
    except f160.Refused as e:
        print(e); return 1
    print('PERF bound: harness', P['harness'], '| seed', P['seed'], '| warm-ups', P['warmup'], '| repeats', P['reps'])
    print(r'Owner-attended blocks (idle machine, heavy apps closed): tools\perf_block.bat <session> <k>   (k = 1 .. n)')
    print(r'New workloads: tools\perf_new_block.bat calibrate ... then timing ...   (after the owner decision on sizing)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
