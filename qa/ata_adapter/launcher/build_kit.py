"""Build the self-contained owner kit: frozen controller (own Python runtime) + launcher + reviewed source.

  python launcher/build_kit.py --qa-dir E:\\...\\dist\\StatExplore --out E:\\...\\kitbuild

The QA build is only hashed: QA_EXE_SHA256.txt (the exe) and QA_BUILD_SHA256SUMS.txt (every file of the QA build
except R/ and rlib/, which the controller verifies against the pinned candidate runtime inventory and the accepted
Alpha.2 portable, adapter 0.6.0 - 0.14.0). It ships in the separate QA
portable zip, never inside the kit. Output: <out>/StatExplore-1.9.0-ATA-Pilot-Kit(.zip).
Adapter 0.14.0: refused while the 1.9.0 candidate runtime inventory is only provisional (controller/runtime.py
INVENTORY_BOUND_190; 0.13.x: INVENTORY_BOUND_180; 0.12.x: INVENTORY_BOUND_170; 0.11.x: INVENTORY_BOUND_160; 0.10.x: INVENTORY_BOUND_150): bind it to the real build first (reference/runtime/build_inventory.py, see runtime.py). As since Alpha.3:
the QA build IS the candidate portable (the --ata-pilot / --ata-gui seams are part of the application since W0).
"""
import argparse, hashlib, os, shutil, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KIT = 'StatExplore-1.9.0-ATA-Pilot-Kit'   # v1.9.0 kit (controller 0.14.0, ATA-CONTRACT-1.11.0 unchanged); v1.8.1 kit: ...-1.8.1-ATA-Pilot-Kit (controller 0.13.1, ATA-CONTRACT-1.11.0 unchanged); v1.8.0 kit: ...-1.8.0-ATA-Pilot-Kit (controller 0.13.0, ATA-CONTRACT-1.11.0 unchanged); v1.7.1 kit: ...-1.7.1-ATA-Pilot-Kit (controller 0.12.1, ATA-CONTRACT-1.11.0 unchanged); v1.7.0 kit: ...-1.7.0-ATA-Pilot-Kit (controller 0.12.0, ATA-CONTRACT-1.11.0 = 1.10.0 + ATA-228 ... ATA-233); v1.6.3 kit: ...-1.6.3-ATA-Pilot-Kit (controller 0.11.3, ATA-CONTRACT-1.10.0 unchanged); v1.6.2 kit: ...-1.6.2-ATA-Pilot-Kit (controller 0.11.2, ATA-CONTRACT-1.10.0 unchanged); v1.6.1 kit: ...-1.6.1-ATA-Pilot-Kit (controller 0.11.1, ATA-CONTRACT-1.10.0 unchanged); v1.6.0 kit: ...-1.6.0-ATA-Pilot-Kit (controller 0.11.0, ATA-CONTRACT-1.10.0); v1.5.1 kit: ...-1.5.1-ATA-Pilot-Kit (controller 0.10.1, ATA-CONTRACT-1.9.0 unchanged); v1.5.0 kit: ...-1.5.0-ATA-Pilot-Kit (controller 0.10.0, ATA-CONTRACT-1.9.0); v1.4.0 / Beta.3 kit: ...-1.4.0-ATA-Pilot-Kit = Beta.2 kit (controller 0.9.0, ATA-CONTRACT-1.8.0); Beta.1: ...-1.4.0-beta.1-ATA-Pilot-Kit (0.8.0); Alpha.7: (0.7.0); Alpha.6: (0.6.0); Alpha.3: ...-alpha.3-ATA-Pilot-Kit (0.4.5)


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--qa-dir', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True)
    a = ap.parse_args()
    out = a.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    # FABLE-W0C-01: the frozen controller has only compiled modules; bundle the digest of the reviewed source
    sys.path.insert(0, str(ROOT))
    from controller.adapter import controller_digest
    from controller import runtime
    if not runtime.INVENTORY_BOUND_190:
        sys.exit('refused: the candidate runtime inventory %s is PROVISIONAL (controller/runtime.py INVENTORY_BOUND_190 = False); '
                 'run reference/runtime/build_inventory.py on the built portable and bind it first' % runtime.RULE_CURRENT)
    digest = out / 'controller_digest.txt'
    digest.write_text(controller_digest() + '\n', encoding='ascii')
    print('Controller digest:', digest.read_text().strip())
    subprocess.run([sys.executable, '-m', 'PyInstaller', '--noconfirm', '--distpath', str(out / 'dist'),
                    '--workpath', str(out / 'work'), str(ROOT / 'launcher' / 'ata_controller.spec')], check=True,
                   env=dict(os.environ, ATA_CONTROLLER_DIGEST_FILE=str(digest)))
    kit = out / KIT
    if kit.exists():
        shutil.rmtree(kit)
    kit.mkdir(parents=True)
    shutil.copytree(out / 'dist' / 'ATA_Controller', kit / 'controller' / 'ATA_Controller')
    for f in ('Run_ATA_Pilot.cmd', 'Run_ATA_Pilot.ps1'):
        shutil.copy2(ROOT / 'launcher' / f, kit / f)
    shutil.copy2(ROOT / 'launcher' / 'README_KIT.txt', kit / 'README.txt')
    qa = a.qa_dir.resolve()
    (kit / 'QA_EXE_SHA256.txt').write_bytes(f'{sha(qa / "StatExplore.exe")}  StatExplore.exe\n'.encode())
    tree = sorted(p for p in qa.rglob('*') if p.is_file() and p.relative_to(qa).parts[0].casefold() not in ('r', 'rlib'))
    (kit / 'QA_BUILD_SHA256SUMS.txt').write_bytes(''.join(
        f'{sha(p)}  {p.relative_to(qa).as_posix()}\n' for p in tree).encode())
    ign = shutil.ignore_patterns('__pycache__', '*.pyc', 'results')   # FABLE-W0-G01R-01: never ship local transcripts
    for d in ('controller', 'reference', 'worker', 'tests', 'launcher', 'developer'):
        shutil.copytree(ROOT / d, kit / 'adapter_source' / d, ignore=ign)
    shutil.copy2(ROOT / 'README.md', kit / 'adapter_source' / 'README.md')
    files = sorted(p for p in kit.rglob('*') if p.is_file())
    (kit / 'KIT_SHA256SUMS.txt').write_bytes(''.join(
        f'{sha(p)}  {p.relative_to(kit).as_posix()}\n' for p in files).encode())
    z = shutil.make_archive(str(out / KIT), 'zip', root_dir=out, base_dir=KIT)
    # Trust anchors for the release notes, written OUTSIDE the kit (values inside the kit cannot vouch for the kit).
    rows = [(Path(z).name, sha(z)), ('QA StatExplore.exe', sha(qa / 'StatExplore.exe')),
            ('QA_BUILD_SHA256SUMS.txt (in the kit)', sha(kit / 'QA_BUILD_SHA256SUMS.txt'))]
    (out / 'RELEASE_HASHES.txt').write_bytes(''.join(f'{h}  {n}\n' for n, h in rows).encode())
    print('Kit:', z, sha(z))


if __name__ == '__main__':
    main()
