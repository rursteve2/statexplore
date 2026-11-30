"""Entry point of the self-contained controller (ATA_Controller.exe, frozen with its own Python runtime).

  ATA_Controller.exe run    <controller/adapter.py arguments>   fresh pilot (frozen QA mode only)
  ATA_Controller.exe review <controller/review.py arguments>    independent replay of a returned evidence ZIP
  ATA_Controller.exe find   <folder>                            print pinned archives found in a folder (JSON)
  ATA_Controller.exe check  <role> <file>                       is <file> the pinned archive for <role>? (JSON)

Same reviewed controller code as the source tree; no application or worker code is bundled in this runtime.
"""
import json, os, sys
from pathlib import Path


EXPECTED = {  # role -> file name the owner received with the accepted alpha.2 release / fixture library
    'source': 'statexplore-1.4.0-alpha.2-source.zip',
    'portable': 'StatExplore-1.4.0-alpha.2-portable.zip',
    'fixtures': 'StatExplore_Permanent_Fixtures_v0.16.0.zip',
}
# Archives that are often picked by mistake: named so the message can say what was selected. Identification only;
# nothing here is ever accepted in place of a pin.
KNOWN_OTHER = {
    'b9ea5216bb65cbc330192432af475b8581f624a02a289a402ca16a2130121acd': 'the QA-ATA source archive (statexplore-1.4.0-alpha.2-QA-ATA-source.zip), not the accepted alpha.2 source',
    '4c23c6f272957bc549c0d8442ce2db27f3b7e62319209cb97b3a1e11696efc06': 'the QA-ATA portable (StatExplore-1.4.0-alpha.2-QA-ATA-portable.zip), not the accepted alpha.2 portable',
    'a42c10453a351208f1678e5e2e10655d2c621dc09e0242455c3b1f8cb9a848c9': 'the QA-ATA pilot kit ZIP',
    'f3bdbc8b5127ee730a267cd4752353e31cbaabcd24ba2694fd0f6a5c2d85000c': 'the QA-ATA evidence archive',
    '5784ec52ef840e5433eec6285fc1290a56628cca53ab39fbc6d425e5f4b590c6': 'the alpha.2 Acceptance-Kit ZIP',
    '3a34d6ce88887d859cf818e5adbdb405036e4b39f22006f2690f69ab9bba0aa0': 'the alpha.2 Evidence ZIP',
}
SIZES = {19883560, 311324391, 12346449}  # byte sizes of the three pinned archives: hash only candidates


def pins():
    from controller.adapter import SRC_PIN, PORTABLE_PIN, PIN
    return {'source': SRC_PIN, 'portable': PORTABLE_PIN, 'fixtures': PIN}


def find(folder):
    """Pinned archives in one folder. An unreadable folder or file is reported in 'skipped', never fatal: the
    launcher goes on with the other folders and asks for anything still missing."""
    from controller.adapter import sha
    want = {v: k for k, v in pins().items()}
    found, skipped = {}, []
    try:  # os.scandir raises on an unreadable folder (pathlib's glob silently yields nothing on Python 3.11)
        with os.scandir(folder) as it:
            entries = sorted(Path(e.path) for e in it if e.name.lower().endswith('.zip'))
    except OSError as e:
        entries = []
        skipped.append({'path': str(folder), 'error': type(e).__name__})
    for p in entries:
        try:
            if p.is_file() and p.stat().st_size in SIZES:
                role = want.get(sha(p))
                if role and role not in found:
                    found[role] = str(p.resolve())
        except OSError as e:
            skipped.append({'path': str(p), 'error': type(e).__name__})
    print(json.dumps({'found': found, 'skipped': skipped}))
    return 0


def check(role, file):
    """One selected file against the pin of its role. Always prints one JSON object; exit 0 = matches, 1 = not
    (wrong file, unreadable, missing) with a message naming what was selected and what is expected."""
    from controller.adapter import sha
    pin = pins()
    if role not in pin:
        print(json.dumps({'ok': False, 'role': role, 'message': 'unknown role'}))
        return 64
    p = Path(file)
    out = {'ok': False, 'role': role, 'path': str(p), 'expected_name': EXPECTED[role], 'expected_sha256': pin[role]}
    try:
        if not p.is_file():
            out['message'] = 'not a file (missing, a folder, or not accessible)'
        else:
            actual = sha(p)
            out['sha256'] = actual
            if actual == pin[role]:
                out['ok'] = True
                out['message'] = 'matches the pinned archive'
            else:
                other = next((r for r, h in pin.items() if h == actual), None)
                if other:
                    out['message'] = 'this is the pinned %s archive (%s), not the %s archive' % (other, EXPECTED[other], role)
                elif actual in KNOWN_OTHER:
                    out['message'] = 'this is ' + KNOWN_OTHER[actual]
                else:
                    out['message'] = 'SHA-256 does not match the pinned archive (different or modified file)'
    except OSError as e:
        out['message'] = 'cannot be read (%s): close programs using it or copy it to a readable folder' % type(e).__name__
    print(json.dumps(out))
    return 0 if out['ok'] else 1


def main(argv):
    # Exit 2 means "run completed" to the launcher: an argparse usage error (SystemExit 2) must not alias it.
    try:
        return _main(argv)
    except SystemExit as e:
        return 64 if e.code == 2 else (e.code if isinstance(e.code, int) else 1)


def _main(argv):
    if not argv or argv[0] not in ('run', 'review', 'find', 'check'):
        print(__doc__)
        return 64
    cmd, rest = argv[0], argv[1:]
    if cmd == 'find':
        return find(rest[0] if rest else '.')
    if cmd == 'check':
        if len(rest) != 2:
            print(__doc__)
            return 64
        return check(rest[0], rest[1])
    if cmd == 'run':
        from controller import adapter
        sys.argv = ['adapter.py', *rest]
        return adapter.main()
    from controller import review
    import argparse
    a = argparse.ArgumentParser(prog='ATA_Controller.exe review')
    a.add_argument('archive', type=Path); a.add_argument('fixtures', type=Path); a.add_argument('--worker-sha'); a.add_argument('--worker-tree-sha'); a.add_argument('--rescore', action='store_true')
    args = a.parse_args(rest)
    try:
        out = review.audit(args.archive, args.fixtures, args.worker_sha, args.worker_tree_sha, args.rescore)
    except Exception as e:  # a rejected archive is a verdict, not a crash
        print('REVIEW REJECTED THE ARCHIVE:', type(e).__name__, e)
        return 1
    print(json.dumps(out, indent=2))
    return 2 if out['consistent_with_claimed_summary'] is not False else 3  # 2: never an acceptance verdict; 3: claims differ (None: rescore)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
