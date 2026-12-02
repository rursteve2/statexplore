"""Build an offline Windows distribution:  dist/StatExplore/
  StatExplore.exe (+ _internal/)   PyInstaller one-folder build
  R/                               copy of the R installation used in development
  rlib/                            StatExplore's R package library (not "r/library": Windows paths
                                   are case-insensitive and would merge it into R's own R/library)
  rlib/packages.lock.json          exact R and package versions
Then compile packaging/statexplore.iss with Inno Setup to produce the installer.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Build output (~3 GB) can live on another drive: set STATEXPLORE_BUILD_DIR (contains dist/ and build/).
OUT = Path(os.environ.get("STATEXPLORE_BUILD_DIR", str(ROOT)))
DIST = OUT / "dist" / "StatExplore"


def main() -> None:
    sys.path.insert(0, str(ROOT / "src"))
    if DIST.exists():
        shutil.rmtree(DIST)
    from statexplore.rbridge.locate import DEFAULT_R_LIB, find_rscript

    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--distpath", str(OUT / "dist"),
                    "--workpath", str(OUT / "build"), str(ROOT / "packaging" / "statexplore.spec")], check=True)
    # build identity for export manifests (V133-EXP-02): the source commit, read by export.exporters.build_id()
    sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    # dirty = any modified, staged OR untracked (not ignored) build input: an untracked src file is compiled too
    dirty = subprocess.run(["git", "status", "--porcelain", "--untracked-files=all", "--", "src", "packaging",
                            "pyproject.toml"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    (DIST / "_internal" / "statexplore").mkdir(parents=True, exist_ok=True)
    (DIST / "_internal" / "statexplore" / "_build.txt").write_text(
        f"commit {sha[:12]}" + (" + local changes" if dirty else ""), encoding="utf-8")
    (DIST / "_internal" / "statexplore" / "_build.json").write_text(
        json.dumps(build_manifest(sha, dirty), indent=2), encoding="utf-8")
    rscript = find_rscript()
    if rscript is None:
        sys.exit("R not found: install R or set STATEXPLORE_RSCRIPT")
    r_home = rscript.parents[2] if rscript.parent.name == "x64" else rscript.parents[1]
    print("Bundling R from", r_home)
    shutil.copytree(r_home, DIST / "R", dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("doc", "tests", "*.html", "*.pdf"))
    shutil.copytree(DEFAULT_R_LIB, DIST / "rlib", dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("doc", "tests", "help", "html"))
    lock = subprocess.run([str(rscript), "--vanilla", "-e",
                           f'ip <- installed.packages(lib.loc = c("{DEFAULT_R_LIB.as_posix()}", .Library));'
                           'cat(jsonlite::toJSON(list(R = R.version.string, packages = as.list(setNames(ip[, "Version"],'
                           ' ip[, "Package"]))), auto_unbox = TRUE))'],
                          capture_output=True, text=True, check=True,
                          env={**__import__("os").environ, "R_LIBS": str(DEFAULT_R_LIB)}).stdout
    (DIST / "rlib" / "packages.lock.json").write_text(json.dumps(json.loads(lock), indent=2))
    shutil.copy2(DIST / "rlib" / "packages.lock.json", ROOT / "r" / "packages.lock.json")
    for f in ("LICENSE", "THIRD-PARTY-NOTICES.md", "README.md"):
        shutil.copy2(ROOT / f, DIST / f)
    print("Done:", DIST)
    release_artifacts()


def build_manifest(sha: str, dirty: str) -> dict:
    """Build and runtime manifest (since v1.4.0-alpha.2): full commit, clean flag, the digest of the program source tree
    that was compiled (tools/sx_provenance.py recomputes it from a source archive) and the Python runtime."""
    import importlib.metadata as md
    import platform

    sys.path.insert(0, str(ROOT / "tools"))
    from sx_provenance import tree_digest, working_tree_files
    from statexplore import __version__

    digest, n = tree_digest(working_tree_files(ROOT))
    pkgs = {}
    for name in ("pandas", "numpy", "pyarrow", "PySide6", "scipy", "pyreadstat", "openpyxl", "python-docx",
                 "pyinstaller"):
        try:
            pkgs[name] = md.version(name)
        except md.PackageNotFoundError:
            pkgs[name] = None
    return {"schema": 1, "version": __version__, "commit": sha, "clean": not dirty,
            "dirty_paths": dirty.splitlines(), "src_digest": digest, "src_files": n,
            "src_digest_rule": "tools/sx_provenance.py tree_digest: src/statexplore/** sorted, SHA-256 per file "
                               "(CRLF->LF), caches and _build.* excluded",
            "python": platform.python_version(), "platform": platform.platform(), "packages": pkgs}


def release_artifacts() -> None:  # also: python packaging/build.py --release-only
    """Portable zip of dist/StatExplore and, if Inno Setup is installed, the installer."""
    import os

    sys.path.insert(0, str(ROOT / "src"))
    from statexplore import __version__

    out = OUT / "dist" / "release"
    out.mkdir(parents=True, exist_ok=True)
    zip_base = out / f"StatExplore-{__version__}-portable"
    print("Zipping", f"{zip_base}.zip")
    shutil.make_archive(str(zip_base), "zip", root_dir=OUT / "dist", base_dir="StatExplore")
    candidates = [Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Inno Setup 6" / "ISCC.exe",
                  Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Inno Setup 6" / "ISCC.exe"]
    iscc = next((c for c in candidates if c.is_file()), None)
    if iscc is None:
        print("Inno Setup not found: installer not built (portable zip only).")
        return
    subprocess.run([str(iscc), f"/O{out}", f"/DDistDir={OUT / 'dist'}", str(ROOT / "packaging" / "statexplore.iss")],
                   check=True)
    print("Release files:", *sorted(p.name for p in out.iterdir()))


if __name__ == "__main__":
    if "--release-only" in sys.argv:
        for f in ("LICENSE", "THIRD-PARTY-NOTICES.md", "README.md"):
            shutil.copy2(ROOT / f, DIST / f)
        release_artifacts()
    else:
        main()
