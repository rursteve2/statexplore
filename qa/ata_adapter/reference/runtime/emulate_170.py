"""Emulate the v1.7.0 candidate runtime (adapter 0.12.0, PROVISIONAL inventory of CANDIDATE_INVENTORY_1.7.0).

    <Windows venv python> reference/runtime/emulate_170.py <v1.6.3 portable StatExplore folder> <empty work folder>

No v1.7.0 portable exists when the rule is written. The v1.7.0 build (packaging/build.py) bundles R and r/library exactly
as v1.6.3 did (worker.R, r/packages.lock.json and r/packages_v160_additions.lock.json unchanged, no baseline or v1.6.0
package changed) and additionally merges the pinned additions library r/library_v170 (lavaan 0.7-4, pbivnorm 0.6.0,
quadprog 1.5-8, semTools 0.5-10) with `merge_extra_library` after r/library_v160, then regenerates rlib/packages.lock.json
with its own R command over [r/library, r/library_v160, r/library_v170, .Library]. This script reproduces that on a copy
of the v1.6.3 portable's R/ and rlib/ (verified by the bound 1.6.0 rule first), using build.py's own
`merge_extra_library` and the same R command, library order and JSON formatting (Rscript of the copied portable), then
writes Candidate_Runtime_Inventory_1.7.0.json via runtime.build and prints its SHA-256 (the provisional INVENTORY_PIN_170).
Run it with the same Windows Python as the build (text-mode write_text: the lock bytes depend on the platform's line
ending, as in the build).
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
    # the v1.6.3 portable runtime is exactly the bound 1.6.0 inventory (trust: its pinned file list and hashes)
    inv160 = runtime.inventory(runtime.RULE_CANDIDATE_160)
    if runtime.scan(src) != inv160['files']:
        sys.exit('the v1.6.3 portable runtime is not the bound 1.6.0 inventory')
    shutil.copytree(src / 'R', work / 'R'); shutil.copytree(src / 'rlib', work / 'rlib')
    import build as B                                   # packaging/build.py (its own merge rule)
    extra = REPO / 'r' / 'library_v170'; lock = REPO / 'r' / 'packages_v170_additions.lock.json'
    merged = B.merge_extra_library(work / 'rlib', extra, lock, work / 'rlib')
    print('merged', merged)
    rscript = work / 'R' / 'bin' / 'x64' / 'Rscript.exe'
    libs = ', '.join(f'"{p.as_posix()}"' for p in (REPO / 'r' / 'library', REPO / 'r' / 'library_v160', extra))
    out = subprocess.run([str(rscript), '--vanilla', '-e',
                          f'ip <- installed.packages(lib.loc = c({libs}, .Library));'
                          'cat(jsonlite::toJSON(list(R = R.version.string, packages = as.list(setNames(ip[, "Version"],'
                          ' ip[, "Package"]))), auto_unbox = TRUE))'],
                         capture_output=True, text=True, check=True,
                         env={**os.environ, 'R_LIBS': str(REPO / 'r' / 'library')}).stdout
    (work / 'rlib' / 'packages.lock.json').write_text(json.dumps(json.loads(out), indent=2))
    inv = runtime.build(work, runtime.RULE_CANDIDATE_170)
    exp = runtime.expected_packages(runtime.RULE_CANDIDATE_170)
    runtime.require(inv['R'] == exp['R'] and {k: v['version'] for k, v in inv['packages'].items()} == exp['packages'],
                    'the emulated runtime is not historical lock + approved additions 1.7.0')
    data = (json.dumps(inv, indent=1, sort_keys=True) + '\n').encode('utf-8')
    runtime.INVENTORY_170.write_bytes(data)
    print('rule', runtime.RULE_CANDIDATE_170, 'files', len(inv['files']), 'packages', len(inv['packages']),
          'inventory SHA-256', runtime.sha_bytes(data))


if __name__ == '__main__':
    main(sys.argv[1:])
