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


def reproducible_env() -> dict[str, str]:
    """v1.8.1 (MA-043): two builds of one commit differed in StatExplore.exe (link time) and base_library.zip (order of a Python set).
    With a fixed hash seed and the time of the commit PyInstaller writes the same bytes again."""
    when = subprocess.run(["git", "show", "-s", "--format=%ct", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    return {**os.environ, "PYTHONHASHSEED": "0", **({"SOURCE_DATE_EPOCH": when} if when.isdigit() else {})}


def main() -> None:
    sys.path.insert(0, str(ROOT / "src"))
    if DIST.exists():
        shutil.rmtree(DIST)
    from statexplore.rbridge.locate import ADDITION_LIBRARIES, DEFAULT_R_LIB, find_rscript

    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--distpath", str(OUT / "dist"),
                    "--workpath", str(OUT / "build"), str(ROOT / "packaging" / "statexplore.spec")], check=True, env=reproducible_env())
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
    # AUD22-06: unins000.* is the R installer's uninstall log (it records the installing user and computer); a
    # portable R does not need it
    shutil.copytree(r_home, DIST / "R", dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("doc", "tests", "*.html", "*.pdf", "unins000.*"))
    shutil.copytree(DEFAULT_R_LIB, DIST / "rlib", dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("doc", "tests", "help", "html"))
    # X04 / OWN-160-05: merge the approved additions library (r/library_v160) into rlib/; the frozen layout stays one
    # library. A package present in both libraries, or one the additions lock does not list, stops the build.
    # v1.7.0 / OWN-170-05: every additions library in ADDITION_LIBRARIES (v1.6.0, then v1.7.0 lavaan/semTools) is
    # merged the same way; each is checked against rlib/ as merged so far, so a v1.7.0 addition can replace neither a
    # baseline package nor a v1.6.0 addition.
    # v1.8.0 / OWN-180-05: the meta-analysis additions (metafor and its dependencies) follow in the same list.
    extra = []
    for extra_lib, extra_lock in ADDITION_LIBRARIES:
        extra += merge_extra_library(DIST / "rlib", extra_lib, extra_lock, DIST / "rlib")
    print("Merged approved additions:", ", ".join(extra) or "(none)")
    libs = ", ".join(f'"{p.as_posix()}"' for p in (DEFAULT_R_LIB, *(lib for lib, _ in ADDITION_LIBRARIES)) if p.is_dir())
    lock = subprocess.run([str(rscript), "--vanilla", "-e",
                           f'ip <- installed.packages(lib.loc = c({libs}, .Library));'
                           'cat(jsonlite::toJSON(list(R = R.version.string, packages = as.list(setNames(ip[, "Version"],'
                           ' ip[, "Package"]))), auto_unbox = TRUE))'],
                          capture_output=True, text=True, check=True,
                          env={**__import__("os").environ, "R_LIBS": str(DEFAULT_R_LIB)}).stdout
    (DIST / "rlib" / "packages.lock.json").write_text(json.dumps(json.loads(lock), indent=2))
    # F140-QUAL-02: r/packages.lock.json in the repository is the historical baseline lock that the ATA controller
    # pins (BASELINE_LOCK_PIN); the regenerated lock describes the bundle (baseline + approved additions) and goes
    # only into the bundle. r/packages.lock.json and r/packages_v160_additions.lock.json stay unchanged.
    for f in ("LICENSE", "THIRD-PARTY-NOTICES.md", "README.md"):
        shutil.copy2(ROOT / f, DIST / f)
    privacy_check(DIST)
    print("Done:", DIST)
    release_artifacts()


def _package_version(desc: Path) -> str:
    for line in desc.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("Version:"):
            return line.split(":", 1)[1].strip()
    raise SystemExit(f"{desc}: no Version field")


def merge_extra_library(base: Path, extra: Path, lock: Path, dest: Path) -> list[str]:
    """Copy the approved-additions library into the bundle library `dest` (X04). Refuses (SystemExit) when a package
    folder exists in both libraries (an addition must never replace a baseline package), when the on-disk set or a
    version differs from the additions lock, or when the lock exists but the library does not. Returns the merged
    package names."""
    want = json.loads(lock.read_text(encoding="utf-8"))["packages"] if lock.is_file() else {}
    if not extra.is_dir():
        if want:
            raise SystemExit(f"approved additions library {extra} is missing (lock lists {sorted(want)})")
        return []
    have = {d.name: _package_version(d / "DESCRIPTION") for d in sorted(extra.iterdir())
            if d.is_dir() and (d / "DESCRIPTION").is_file()}
    if have != want:
        raise SystemExit(f"additions library {have} does not match its lock {want}")
    clash = sorted(n for n in have if (base / n).exists())
    if clash:
        raise SystemExit(f"approved additions would replace baseline packages: {clash}")
    for name in have:
        shutil.copytree(extra / name, dest / name, ignore=shutil.ignore_patterns("doc", "tests", "help", "html"))
    return sorted(have)


def identity_patterns(env: dict[str, str] | None = None) -> list[tuple[str, bytes]]:
    """Byte patterns that identify the person / machine building (AUD22-06), read from the build environment, never
    hard-coded: the computer name anywhere, and the user name where it identifies the builder (home folder,
    `Users\\<name>`, `Users/<name>`, `<computer>\\<name>`). The bare user name is not a pattern: a common first name
    occurs legitimately in third-party R package authorship. AUD23-02: every path also in its ESCAPED forms (doubled
    backslashes as JSON / R / C write them, URL-encoded separators), each in UTF-8, UTF-16-LE and UTF-16-BE, compared
    case-insensitively."""
    env = dict(os.environ if env is None else env)
    user, host, home = env.get("USERNAME", ""), env.get("COMPUTERNAME", ""), env.get("USERPROFILE", "")
    texts = []
    if host:
        texts.append(("computer name", host))
    if user:
        texts += [("user folder", f"Users\\{user}"), ("user folder", f"Users/{user}")]
        if host:
            texts.append(("account", f"{host}\\{user}"))
    if home:
        texts += [("home folder", home), ("home folder", home.replace("\\", "/"))]
    variants = []
    for what, t in texts:
        variants.append((what, t))
        if "\\" in t:
            variants += [(what, t.replace("\\", "\\\\")),             # JSON / R / C string escape
                         (what, t.replace("\\", "\\\\\\\\")),     # escaped twice (JSON inside JSON)
                         (what, t.replace("\\", "%5C")), (what, t.replace("\\", "%5c"))]
        if "/" in t:
            variants += [(what, t.replace("/", "\\/")), (what, t.replace("/", "%2F"))]   # JSON "\/", URL
    out = []
    for what, t in dict.fromkeys(variants):
        for enc in ("utf-8", "utf-16-le", "utf-16-be"):
            out.append((what, t.lower().encode(enc)))
    return list(dict.fromkeys(out))


_MAX_DEPTH = 4                    # nested containers (zip in zip, gzip in zip, zlib stream in a PYZ in the exe ...)
_MAX_EXPANDED = 512 * 1024 * 1024  # bytes produced by one decompression (a bomb is reported, never trusted as clean)
_ZLIB_HEADS = (b"\x78\x01", b"\x78\x5e", b"\x78\x9c", b"\x78\xda")


def _streams(data: bytes):
    """Decompressed embedded streams of `data` (AUD23-02): zip members, gzip, bzip2, xz / lzma and raw zlib streams
    found at any offset (R .rds / .rdb lazy-load objects, PyInstaller PYZ / CArchive entries). Yields (label, bytes);
    a stream that cannot be fully decompressed within the limit yields its readable prefix."""
    import bz2
    import io
    import lzma
    import zipfile
    import zlib

    if data[:4] == b"PK\x03\x04" or (len(data) > 22 and b"PK\x05\x06" in data[-66000:]):
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                for info in z.infolist():
                    if not info.is_dir():
                        with z.open(info) as fh:
                            yield f"!{info.filename}", fh.read(_MAX_EXPANDED)
                return
        except (zipfile.BadZipFile, NotImplementedError, OSError, RuntimeError, EOFError, zlib.error):
            pass
    view = memoryview(data)        # offsets are tried without copying the rest of the file each time
    seen = 0
    for magic, label in ((b"\x1f\x8b\x08", "gzip"), (b"BZh", "bzip2"), (b"\xfd7zXZ\x00", "xz")):
        start = data.find(magic)
        while start >= 0 and seen < 100000:
            seen += 1
            try:
                if label == "gzip":
                    d = zlib.decompressobj(16 + zlib.MAX_WBITS)
                elif label == "bzip2":
                    d = bz2.BZ2Decompressor()
                else:
                    d = lzma.LZMADecompressor()
                out = d.decompress(view[start:], _MAX_EXPANDED)
                if out:
                    yield f"@{start}:{label}", out
            except (OSError, EOFError, ValueError, zlib.error, lzma.LZMAError):
                pass
            start = data.find(magic, start + 1)
    for head in _ZLIB_HEADS:
        start = data.find(head)
        while start >= 0 and seen < 2_000_000:
            seen += 1
            d = zlib.decompressobj()
            try:
                out = d.decompress(view[start:], _MAX_EXPANDED)
                if out and (d.eof or len(out) >= 64):
                    yield f"@{start}:zlib", out
            except zlib.error:
                pass
            start = data.find(head, start + 1)


def _scan(data: bytes, pats: list[tuple[str, bytes]], where: str, depth: int, hits: list[str]) -> None:
    low = data.lower()   # ASCII-only case folding is enough for names and paths
    found = sorted({what for what, b in pats if b in low})
    if found:
        hits.append(f"{where}: {', '.join(found)}")
    if depth >= _MAX_DEPTH:
        return
    for label, inner in _streams(data):
        _scan(inner, pats, where + label, depth + 1, hits)


def privacy_check(root: Path, env: dict[str, str] | None = None) -> None:
    """Fail the build when any bundled file - or anything compressed inside it - carries the builder's identity
    (AUD22-06; AUD23-02: escaped and UTF-16-BE forms, zip members, gzip / bzip2 / xz and zlib streams such as R .rds /
    .rdb objects and PyInstaller archives). `root` is the folder to ship or a single file (e.g. the portable zip)."""
    pats = identity_patterns(env)
    if not pats:
        sys.exit("privacy check: USERNAME / COMPUTERNAME are not set, so the bundle cannot be checked")
    root = Path(root)
    files = [root] if root.is_file() else sorted(p for p in root.rglob("*") if p.is_file())
    hits: list[str] = []
    for f in files:
        _scan(f.read_bytes(), pats, f.name if f == root else f.relative_to(root).as_posix(), 0, hits)
    if hits:
        sys.exit("privacy check FAILED - the bundle contains the builder's identity:\n  " + "\n  ".join(hits))
    print(f"privacy check: {len(files)} files (and their compressed contents), no builder identity")


def build_manifest(sha: str, dirty: str) -> dict:
    """Build and runtime manifest (since v1.4.0-alpha.2): full commit, clean flag, the digest of the program source tree
    that was compiled (tools/sx_provenance.py recomputes it from a source archive) and the Python runtime."""
    import importlib.metadata as md
    import platform

    sys.path.insert(0, str(ROOT / "tools"))
    from sx_provenance import tree_digest, working_tree_files
    from statexplore import __candidate__, __version__

    digest, n = tree_digest(working_tree_files(ROOT))
    pkgs = {}
    for name in ("pandas", "numpy", "pyarrow", "PySide6", "scipy", "pyreadstat", "openpyxl", "python-docx",
                 "pyinstaller"):
        try:
            pkgs[name] = md.version(name)
        except md.PackageNotFoundError:
            pkgs[name] = None
    return {"schema": 1, "version": __version__, "candidate": __candidate__, "commit": sha, "clean": not dirty,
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
    privacy_check(DIST)           # AUD23-02: also on --release-only (no path ships unchecked files)
    zip_base = out / f"StatExplore-{__version__}-portable"
    print("Zipping", f"{zip_base}.zip")
    shutil.make_archive(str(zip_base), "zip", root_dir=OUT / "dist", base_dir="StatExplore")
    privacy_check(Path(f"{zip_base}.zip"))    # the file that is actually shipped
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
