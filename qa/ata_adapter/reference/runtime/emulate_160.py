"""Emulate the v1.6.0 candidate runtime (adapter 0.11.0, PROVISIONAL inventory of CANDIDATE_INVENTORY_1.6.0).

    <Windows venv python> reference/runtime/emulate_160.py <v1.5.1 portable StatExplore folder> <empty work folder>

No v1.6.0 portable exists when the rule is written. The v1.6.0 build (packaging/build.py) bundles R and r/library exactly
as v1.5.1 did (worker.R and r/packages.lock.json unchanged, no baseline package changed) and additionally merges the
pinned additions library r/library_v160 (GLMMadaptive 0.9-9) with `merge_extra_library`, then regenerates
rlib/packages.lock.json with its own R command over [r/library, r/library_v160, .Library]. This script reproduces that
on a copy of the PUBLISHED v1.5.1 portable's R/ and rlib/ (verified by the 1.5.0 rule first), using build.py's own
`merge_extra_library` and the same R command / JSON formatting, then writes Candidate_Runtime_Inventory_1.6.0.json via
runtime.build and prints its SHA-256 (the provisional INVENTORY_PIN_160). Run it with the same Windows Python as the build
(text-mode write_text: the lock bytes depend on the platform's line ending, as in the build).
"""
import json, os, shutil, subprocess, sys
from pathlib import Path

QA = Path(__file__).resolve().parents[2]
REPO = QA.parents[1]
sys.path.insert(0, str(QA)); sys.path.insert(0, str(REPO / 'packaging')); sys.path.insert(0, str(REPO / 'src'))
from controller import runtime   # noqa: E402


def main(argv):
    src, work = Path(argv[0]), Path(argv[1])
    if work.exists() and any(work.iterdir()):
        sys.exit('work folder must be empty: %s' % work)
    work.mkdir(parents=True, exist_ok=True)
    # the published v1.5.1 runtime is exactly the bound 1.5.0 inventory (trust: its pinned file list and hashes)
    inv150 = runtime.inventory(runtime.RULE_CANDIDATE_150)
    disk = runtime.scan(src)
    if disk != inv150['files']:
        sys.exit('the v1.5.1 portable runtime is not the bound 1.5.0 inventory')
    shutil.copytree(src / 'R', work / 'R'); shutil.copytree(src / 'rlib', work / 'rlib')
    import build as B                                   # packaging/build.py (its own merge rule)
    extra = REPO / 'r' / 'library_v160'; lock = REPO / 'r' / 'packages_v160_additions.lock.json'
    merged = B.merge_extra_library(src / 'rlib', extra, lock, work / 'rlib')
    print('merged', merged)
    rscript = work / 'R' / 'bin' / 'x64' / 'Rscript.exe'
    libs = ', '.join(f'"{p.as_posix()}"' for p in (src / 'rlib', extra))
    out = subprocess.run([str(rscript), '--vanilla', '-e',
                          f'ip <- installed.packages(lib.loc = c({libs}, .Library));'
                          'cat(jsonlite::toJSON(list(R = R.version.string, packages = as.list(setNames(ip[, "Version"],'
                          ' ip[, "Package"]))), auto_unbox = TRUE))'],
                         capture_output=True, text=True, check=True, env={**os.environ, 'R_LIBS': str(src / 'rlib')}).stdout
    (work / 'rlib' / 'packages.lock.json').write_text(json.dumps(json.loads(out), indent=2))
    inv = runtime.build(work, runtime.RULE_CANDIDATE_160)
    exp = runtime.expected_packages(runtime.RULE_CANDIDATE_160)
    runtime.require(inv['R'] == exp['R'] and {k: v['version'] for k, v in inv['packages'].items()} == exp['packages'],
                    'the emulated runtime is not historical lock + approved additions 1.6.0')
    data = (json.dumps(inv, indent=1, sort_keys=True) + '\n').encode('utf-8')
    runtime.INVENTORY_160.write_bytes(data)
    print('rule', runtime.RULE_CANDIDATE_160, 'files', len(inv['files']), 'packages', len(inv['packages']),
          'inventory SHA-256', runtime.sha_bytes(data))


if __name__ == '__main__':
    main(sys.argv[1:])
