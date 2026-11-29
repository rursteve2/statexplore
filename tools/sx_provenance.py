"""Source-to-build provenance check (v1.4.0-alpha.2).

Answers, from the delivered files alone (plus the git repository when given): which commit the source archive is,
which commit and which source tree the portable build embeds, and whether they are the same program source.

    python tools/sx_provenance.py --source-zip statexplore-<v>-source.zip --portable StatExplore-<v>-portable.zip
                                  [--repo .] [--json out.json]

Checks
  1. source archive: its zip comment (git archive writes the commit) and, with --repo, every archive entry against the
     blob of that commit (byte-identical; missing / extra entries listed).
  2. portable build: `_internal/statexplore/_build.json` (alpha.2 and later: full commit, clean flag, source digest,
     runtime versions) or the older `_build.txt` (commit prefix only).
  3. source digest: SHA-256 over the program source `src/statexplore/**` (sorted paths, each file's SHA-256, CRLF
     normalised to LF; caches and the build files excluded). Computed for the source archive and compared with the
     digest the build recorded from the tree it compiled. Without a recorded digest (alpha.1) and with --repo, the
     digest of the build commit's tree is compared instead, plus `git diff --name-only <build> <archive>` for the
     build inputs (src, packaging, pyproject.toml).
Exit status 0 only when every applicable check passed.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path
from typing import Iterable

SRC_PREFIX = "src/statexplore/"
BUILD_INPUTS = ("src", "packaging", "pyproject.toml")
_EXCLUDED_NAMES = {"_build.txt", "_build.json"}
_TEXT_SUFFIXES = (".py", ".R", ".r", ".txt", ".md", ".json", ".csv", ".toml", ".cfg", ".ini", ".spec", ".iss")
_TOP_DIRS = {"src", "packaging", "tests", "tools", "docs", "r", "tasks"}
_HEX40, _HEX_PREFIX = re.compile(r"[0-9a-f]{40}"), re.compile(r"[0-9a-f]{7,40}")


def _included(rel: str) -> bool:
    parts = rel.split("/")
    return (rel.startswith(SRC_PREFIX) and "__pycache__" not in parts and not rel.endswith((".pyc", ".pyo"))
            and parts[-1] not in _EXCLUDED_NAMES)


def tree_digest(files: Iterable[tuple[str, bytes]]) -> tuple[str, int]:
    """(digest, file count) of the program source among `files` = (repo-relative posix path, bytes)."""
    rows = sorted((rel, hashlib.sha256(data.replace(b"\r\n", b"\n") if rel.endswith(_TEXT_SUFFIXES)
                                       else data).hexdigest())
                  for rel, data in files if _included(rel))
    h = hashlib.sha256()
    for rel, sha in rows:
        h.update(f"{rel}\t{sha}\n".encode("utf-8"))
    return h.hexdigest(), len(rows)


def working_tree_files(root: Path) -> list[tuple[str, bytes]]:
    """The files a build compiles from: tracked + untracked-not-ignored under src/statexplore (git), so an ignored
    stray file cannot make a clean build's digest differ from its archive; without git every file on disk."""
    try:
        names = _git(root, "ls-files", "-co", "--exclude-standard", "-z", "--", "src/statexplore").split("\0")
        paths = [root / n for n in names if n]
    except (OSError, subprocess.CalledProcessError):
        paths = list((root / "src" / "statexplore").rglob("*"))
    return [(p.relative_to(root).as_posix(), p.read_bytes()) for p in paths if p.is_file()]


def _zip_files(z: zipfile.ZipFile) -> tuple[str, list[tuple[str, bytes]]]:
    """Entries relative to the archive's release folder (`statexplore-<v>/`, as git archive --prefix writes it); an
    archive whose entries start at the repository root (`src/...`) is taken as is. Reads every entry into memory:
    meant for this project's own release archives, not for arbitrary untrusted ZIPs."""
    names = [n for n in z.namelist() if not n.endswith("/")]
    first = names[0].split("/", 1)[0] if names else ""
    strip = bool(first) and first not in _TOP_DIRS and all(n.startswith(first + "/") for n in names)
    prefix = first + "/" if strip else ""
    return prefix, [(n[len(prefix):], z.read(n)) for n in names]


def _git(repo: Path, *args: str, binary: bool = False):
    r = subprocess.run(["git", *args], cwd=repo, capture_output=True, check=True)
    return r.stdout if binary else r.stdout.decode("utf-8").strip()


def _commit_files(repo: Path, commit: str) -> dict[str, bytes]:
    if not _HEX40.fullmatch(commit):
        raise ValueError(f"not a full commit id: {commit[:60]!r}")
    raw = _git(repo, "-c", "core.autocrlf=false", "archive", "--format=tar", commit, binary=True)
    out = {}
    with tarfile.open(fileobj=io.BytesIO(raw)) as t:
        for m in t.getmembers():
            if m.isfile():
                out[m.name] = t.extractfile(m).read()
    return out


def _build_record(portable: Path) -> dict:
    def read(name: str) -> bytes | None:
        if portable.is_dir():
            p = portable / "_internal" / "statexplore" / name
            return p.read_bytes() if p.is_file() else None
        with zipfile.ZipFile(portable) as z:
            hit = [n for n in z.namelist() if n.endswith("_internal/statexplore/" + name)]
            return z.read(hit[0]) if hit else None

    js, txt = read("_build.json"), read("_build.txt")
    rec = json.loads(js.decode("utf-8")) if js else {}
    rec["build_txt"] = txt.decode("utf-8").strip() if txt else None
    if "commit" not in rec and rec["build_txt"]:
        rec["commit_prefix"] = rec["build_txt"].split()[1]
        rec["clean"] = "local changes" not in rec["build_txt"]
    return rec


def verify(source_zip: Path, portable: Path, repo: Path | None) -> dict:
    checks: list[dict] = []

    def check(name: str, ok: bool, detail: str) -> None:
        checks.append({"check": name, "result": "PASS" if ok else "FAIL", "detail": detail})

    with zipfile.ZipFile(source_zip) as z:
        archive_commit = z.comment.decode("ascii", "replace").strip()
        prefix, files = _zip_files(z)
    archive_ok = bool(_HEX40.fullmatch(archive_commit))
    check("archive.commit", archive_ok, f"zip comment = {archive_commit[:60] or '(none)'}")
    if not archive_ok:
        archive_commit = ""                    # never passed to git
    src_digest, n_src = tree_digest(files)
    check("source.nonempty", n_src > 0, f"{n_src} program source files (src/statexplore/**) in the archive")
    rec = _build_record(portable)
    build_commit = str(rec.get("commit") or rec.get("commit_prefix") or "")
    if not _HEX_PREFIX.fullmatch(build_commit):
        build_commit = ""
    check("build.record", bool(build_commit) and (not rec.get("src_digest") or (rec.get("src_files") or 0) > 0), f"embedded build = {rec.get('build_txt')!r}"
          + (f", _build.json schema {rec.get('schema')}" if "schema" in rec else ", no _build.json (pre-alpha.2)"))
    check("build.clean", rec.get("clean") is True, f"clean = {rec.get('clean')}"
          + (f", dirty paths {rec['dirty_paths']}" if rec.get("dirty_paths") else ""))
    if repo is not None and archive_commit:
        want = _commit_files(repo, archive_commit)
        got = {f"{rel}": data for rel, data in files}
        missing, extra = sorted(set(want) - set(got)), sorted(set(got) - set(want))
        differ = sorted(k for k in set(want) & set(got) if want[k] != got[k])
        check("archive.equals_commit", not (missing or extra or differ),
              f"{len(got)} files vs {archive_commit[:12]}: missing {missing[:5]}, extra {extra[:5]}, differ {differ[:5]}")
    if rec.get("src_digest"):
        check("source.digest_equals_build", rec["src_digest"] == src_digest,
              f"archive src digest {src_digest[:16]}… ({n_src} files) vs build {rec['src_digest'][:16]}… "
              f"({rec.get('src_files')} files)")
        if archive_commit:
            check("source.commit_equals_build", archive_commit == rec.get("commit"),
                  f"archive {archive_commit[:12]} vs build {str(rec.get('commit'))[:12]}")
    elif repo is not None and build_commit:
        full = _git(repo, "rev-parse", "--verify", "--end-of-options", build_commit + "^{commit}")
        bd, bn = tree_digest(_commit_files(repo, full).items())
        check("source.digest_equals_build_commit", bd == src_digest,
              f"archive src digest {src_digest[:16]}… ({n_src}) vs build commit {full[:12]} tree {bd[:16]}… ({bn})")
        changed = _git(repo, "diff", "--name-only", full, archive_commit, "--", *BUILD_INPUTS).splitlines()
        check("source.build_inputs_unchanged", not changed,
              f"build inputs changed between {full[:12]} and {archive_commit[:12]}: {changed or 'none'}")
    else:
        check("source.digest_equals_build", False, "no recorded digest and no --repo: cannot relate source to build")
    return {"source_zip": str(source_zip), "sha256_source_zip": hashlib.sha256(source_zip.read_bytes()).hexdigest(),
            "portable": str(portable), "archive_commit": archive_commit, "build": rec, "src_digest": src_digest,
            "src_files": n_src, "checks": checks, "ok": all(c["result"] == "PASS" for c in checks)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--source-zip", required=True, type=Path)
    ap.add_argument("--portable", required=True, type=Path, help="portable zip or extracted StatExplore folder")
    ap.add_argument("--repo", type=Path)
    ap.add_argument("--json", type=Path)
    a = ap.parse_args(argv)
    out = verify(a.source_zip, a.portable, a.repo)
    for c in out["checks"]:
        print(f"{c['result']:4}  {c['check']:36} {c['detail']}")
    print("OVERALL", "PASS" if out["ok"] else "FAIL")
    if a.json:
        a.json.write_text(json.dumps(out, indent=2), encoding="utf-8")
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
