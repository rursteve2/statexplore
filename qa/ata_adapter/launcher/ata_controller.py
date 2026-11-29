"""Entry point of the self-contained controller (ATA_Controller.exe, frozen with its own Python runtime).

  ATA_Controller.exe run    <controller/adapter.py arguments>   fresh pilot (frozen QA mode only)
  ATA_Controller.exe review <controller/review.py arguments>    independent replay of a returned evidence ZIP
  ATA_Controller.exe find   <folder>                            print pinned archives found in a folder (JSON)

Same reviewed controller code as the source tree; no application or worker code is bundled in this runtime.
"""
import json, sys
from pathlib import Path


def find(folder):
    from controller.adapter import SRC_PIN, PORTABLE_PIN, PIN, sha
    want = {SRC_PIN: 'source', PORTABLE_PIN: 'portable', PIN: 'fixtures'}
    sizes = {19883560, 311324391, 12346449}  # byte sizes of the three pinned archives: hash only candidates
    found = {}
    for p in sorted(Path(folder).glob('*.zip')):
        if p.is_file() and p.stat().st_size in sizes:
            role = want.get(sha(p))
            if role and role not in found:
                found[role] = str(p.resolve())
    print(json.dumps(found))
    return 0


def main(argv):
    # Exit 2 means "run completed" to the launcher: an argparse usage error (SystemExit 2) must not alias it.
    try:
        return _main(argv)
    except SystemExit as e:
        return 64 if e.code == 2 else (e.code if isinstance(e.code, int) else 1)


def _main(argv):
    if not argv or argv[0] not in ('run', 'review', 'find'):
        print(__doc__)
        return 64
    cmd, rest = argv[0], argv[1:]
    if cmd == 'find':
        return find(rest[0] if rest else '.')
    if cmd == 'run':
        from controller import adapter
        sys.argv = ['adapter.py', *rest]
        return adapter.main()
    from controller import review
    import argparse
    a = argparse.ArgumentParser(prog='ATA_Controller.exe review')
    a.add_argument('archive', type=Path); a.add_argument('fixtures', type=Path); a.add_argument('--worker-sha'); a.add_argument('--worker-tree-sha')
    args = a.parse_args(rest)
    try:
        out = review.audit(args.archive, args.fixtures, args.worker_sha, args.worker_tree_sha)
    except Exception as e:  # a rejected archive is a verdict, not a crash
        print('REVIEW REJECTED THE ARCHIVE:', type(e).__name__, e)
        return 1
    print(json.dumps(out, indent=2))
    return 2 if out['consistent_with_claimed_summary'] else 3  # 2: never an acceptance verdict; 3: claims differ


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
