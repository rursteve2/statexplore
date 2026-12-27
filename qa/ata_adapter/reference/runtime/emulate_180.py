"""Emulate the v1.8.0 candidate runtime (adapter 0.13.0, PROVISIONAL inventory of CANDIDATE_INVENTORY_1.8.0).

    <Windows venv python> reference/runtime/emulate_180.py <v1.7.1 portable StatExplore folder> <empty work folder>

The method of emulate_170.py, one version further: a copy of the v1.7.1 portable's R/ and rlib/ (verified as the bound 1.7.0 inventory
first), the pinned additions library r/library_v180 merged with packaging/build.py's own `merge_extra_library`, and
rlib/packages.lock.json regenerated with build.py's R command over [r/library, r/library_v160, r/library_v170, r/library_v180,
.Library]. Writes Candidate_Runtime_Inventory_1.8.0.json and prints its SHA-256 (the provisional INVENTORY_PIN_180).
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
    # the v1.7.1 portable runtime is exactly the bound 1.7.0 inventory (trust: its pinned file list and hashes)
    inv170 = runtime.inventory(runtime.RULE_CANDIDATE_170)
    if runtime.scan(src) != inv170['files']:
        sys.exit('the v1.7.1 portable runtime is not the bound 1.7.0 inventory')
    shutil.copytree(src / 'R', work / 'R'); shutil.copytree(src / 'rlib', work / 'rlib')
    import build as B                                   # packaging/build.py (its own merge rule)
    extra = REPO / 'r' / 'library_v180'; lock = REPO / 'r' / 'packages_v180_additions.lock.json'
    merged = B.merge_extra_library(work / 'rlib', extra, lock, work / 'rlib')
    print('merged', merged)
    rscript = work / 'R' / 'bin' / 'x64' / 'Rscript.exe'
    libs = ', '.join(f'"{p.as_posix()}"' for p in (REPO / 'r' / 'library', REPO / 'r' / 'library_v160', REPO / 'r' / 'library_v170', extra))
    out = subprocess.run([str(rscript), '--vanilla', '-e',
                          f'ip <- installed.packages(lib.loc = c({libs}, .Library));'
                          'cat(jsonlite::toJSON(list(R = R.version.string, packages = as.list(setNames(ip[, "Version"],'
                          ' ip[, "Package"]))), auto_unbox = TRUE))'],
                         capture_output=True, text=True, check=True,
                         env={**os.environ, 'R_LIBS': str(REPO / 'r' / 'library')}).stdout
    (work / 'rlib' / 'packages.lock.json').write_text(json.dumps(json.loads(out), indent=2))
    inv = runtime.build(work, runtime.RULE_CANDIDATE_180)
    exp = runtime.expected_packages(runtime.RULE_CANDIDATE_180)
    runtime.require(inv['R'] == exp['R'] and {k: v['version'] for k, v in inv['packages'].items()} == exp['packages'],
                    'the emulated runtime is not historical lock + approved additions 1.8.0')
    data = (json.dumps(inv, indent=1, sort_keys=True) + '\n').encode('utf-8')
    runtime.INVENTORY_180.write_bytes(data)
    print('rule', runtime.RULE_CANDIDATE_180, 'files', len(inv['files']), 'packages', len(inv['packages']),
          'inventory SHA-256', runtime.sha_bytes(data))


if __name__ == '__main__':
    main(sys.argv[1:])
