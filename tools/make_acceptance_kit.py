"""Assemble the acceptance kit ZIP for a built portable executable (v1.4.0-alpha.1).

    python tools/make_acceptance_kit.py <dist\\StatExplore folder> <fixture source folder> <output folder>

The kit holds the launcher (Run_Acceptance.cmd / .ps1), README, the residual manual checklist, the ten fixtures - each
verified against the release pin compiled into the application (`acceptance.contract.PINNED_FIXTURES`) before it is
copied - the manual-step fixtures (`acceptance.contract.MANUAL_FIXTURES`, SX-ACC-1.4.0-1: the genuine beta.2 project of
the owner's D03(2) step, written from the application's own SHA-256-verified embedded copy and checked against its
pin), `fixtures_SHA256SUMS.txt` (informative copy of the pin) and `expected_build.json` (version, build id and the
SHA-256 of THIS StatExplore.exe; the launcher refuses any other executable).
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main(app: Path, fixtures: Path, out: Path) -> Path:
    from statexplore import __version__
    from statexplore.acceptance import b3_data
    from statexplore.acceptance.contract import CONTRACT_VERSION, MANUAL_FIXTURES, PINNED_FIXTURES

    exe = app / "StatExplore.exe"
    bf = app / "_internal" / "statexplore" / "_build.txt"
    if not bf.is_file():
        raise SystemExit(f"no build identity file {bf}")
    text = bf.read_text(encoding="utf-8").strip()          # "commit <12 hex>" (+ " + local changes" if dirty)
    if "local changes" in text or not text.startswith("commit "):
        raise SystemExit(f"refusing a kit for a build with uncommitted changes or no commit: {text!r}")
    build = text.split()[1]
    kit = out / f"StatExplore-{__version__}-Acceptance-Kit"
    if kit.exists():
        shutil.rmtree(kit)
    (kit / "fixtures").mkdir(parents=True)
    for name, want in sorted(PINNED_FIXTURES.items()):
        got = sha(fixtures / name)
        if got != want:
            raise SystemExit(f"{name}: {got} is not the pinned {want}")
        shutil.copy2(fixtures / name, kit / "fixtures" / name)
        if sha(kit / "fixtures" / name) != want:
            raise SystemExit(f"{name}: copy differs")
    embedded = {"beta2_multinomial_ill_scaled.sxp": "D03_SXP"}     # manual-step fixture -> b3_data embedding
    for name, want in sorted(MANUAL_FIXTURES.items()):
        (kit / "fixtures" / name).write_bytes(b3_data.load(embedded[name]))     # load() re-verifies its own SHA-256
        if sha(kit / "fixtures" / name) != want:
            raise SystemExit(f"{name}: the shipped manual-step fixture is not the pinned {want}")
    src = ROOT / "packaging" / "acceptance_kit"
    for f in ("README.md", "Run_Acceptance.cmd", "Run_Acceptance.ps1", "fixtures_SHA256SUMS.txt"):
        shutil.copy2(src / f, kit / f)
    # the guide of THIS version: docs/v<version>/ (releases) or another docs folder (beta.1: docs/v1.4.0-beta.1/);
    # exactly one file of that name may exist
    found = sorted({p.resolve() for p in (ROOT / "docs").glob(f"*/manual_acceptance_v{__version__}.md")})
    # a qualification candidate (beta.2 onwards report the stable version) ships the guide of its own candidate folder
    # docs/v<version>-<candidate>/; earlier candidates' guides of the same name stay in place as history
    from statexplore import __candidate__
    if __candidate__:
        found = [p for p in found if p.parent.name == f"v{__version__}-{__candidate__}"]
    else:   # the stable build ships the guide of docs/v<version>/ (candidate folders stay as history)
        found = [p for p in found if p.parent.name == f"v{__version__}"]
    if len(found) != 1:
        raise SystemExit(f"manual_acceptance_v{__version__}.md: the manual acceptance guide of this version must exist "
                         f"exactly once under docs/ (found {[str(p) for p in found]})")
    man = found[0]
    shutil.copy2(man, kit / man.name)
    (kit / "expected_build.json").write_text(json.dumps({
        "version": __version__, "build": build, "build_text": f"{__version__} ({text})", "exe_sha256": sha(exe),
        "contract": CONTRACT_VERSION}, indent=1), encoding="utf-8")
    z = out / f"StatExplore-{__version__}-Acceptance-Kit.zip"
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(kit.rglob("*")):
            if p.is_file():
                zf.write(p, p.relative_to(kit.parent).as_posix())
    print(z, sha(z))
    return z


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]))
