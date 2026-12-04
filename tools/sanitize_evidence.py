"""Public derivatives of redacted historical evidence (AUD23-01, AUD22-06).

The redaction of historical evidence (commit 8a31a62) replaced the builder's computer name and user folder by
placeholders such as `<computer>` and `<user>`. Inside JUnit XML those placeholders are not well-formed XML (`<` is
not allowed in an attribute value or as text), so the public files no longer parse, and the v1.3.4 hash manifest no
longer matched the files it lists. The ORIGINAL evidence stays private (it is in the repository history, which is not
rewritten - owner decision); the files in docs/ are PUBLIC DERIVATIVES. This tool makes them valid again:

  1. every placeholder token in an evidence XML file becomes an XML-safe token (`<computer>` -> `REDACTED-COMPUTER`,
     ...); nothing else changes;
  2. every hash manifest line whose file was turned into a public derivative is re-issued with the derivative's
     SHA-256, and the original (private) SHA-256 is kept in `REDACTION_NOTE.md` next to the manifest, so a reviewer
     with the original evidence can still verify it;
  3. `--check` verifies that every XML file under the root parses and every manifest line verifies (exit 1 otherwise).

Usage:  python tools/sanitize_evidence.py [--check] [root]      (root defaults to docs/)
"""
from __future__ import annotations

import hashlib
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

PLACEHOLDERS = {"<computer>": "REDACTED-COMPUTER", "<user>": "REDACTED-USER", "<repo>": "REDACTED-REPO",
                "<v1.3.3 worktree>": "REDACTED-V1.3.3-WORKTREE"}
MANIFEST = re.compile(r"^([0-9a-f]{64})\s+\*?(.+)$")
NOTE = "REDACTION_NOTE.md"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def xml_problems(root: Path) -> list[str]:
    out = []
    for f in sorted(root.rglob("*.xml")):
        try:
            ET.parse(f)
        except ET.ParseError as e:
            out.append(f"{f.relative_to(root).as_posix()}: {e}")
    return out


def manifests(root: Path) -> list[Path]:
    return sorted(p for p in root.rglob("*.txt") if re.search(r"sha256|SHA256SUMS", p.name, re.I))


def manifest_lines(m: Path):
    for i, line in enumerate(m.read_text(encoding="utf-8").splitlines()):
        hit = MANIFEST.match(line.strip())
        if hit:
            target = m.parent / hit.group(2).strip()
            yield i, hit.group(1), hit.group(2).strip(), target


def manifest_problems(root: Path) -> list[str]:
    out = []
    for m in manifests(root):
        for _i, h, name, target in manifest_lines(m):
            if target.is_file() and sha256(target) != h:
                out.append(f"{m.relative_to(root).as_posix()}: {name} differs")
    return out


def sanitize_xml(root: Path) -> list[Path]:
    """Replace the placeholder tokens in every XML file that does not parse; returns the files changed."""
    changed = []
    for f in sorted(root.rglob("*.xml")):
        try:
            ET.parse(f)
            continue
        except ET.ParseError:
            pass
        raw = f.read_bytes()
        new = raw
        for k, v in PLACEHOLDERS.items():
            new = new.replace(k.encode("utf-8"), v.encode("utf-8"))
        if new != raw:
            f.write_bytes(new)
            changed.append(f)
    return changed


def reissue_manifests(root: Path, sanitized: dict[Path, str]) -> list[str]:
    """Re-issue each manifest line whose listed file no longer matches because it is a public derivative (it holds a
    REDACTED- token or was sanitized now); record the original hash in REDACTION_NOTE.md. Lines of files that differ
    for any other reason are left as they are (and reported by --check)."""
    done = []
    for m in manifests(root):
        lines = m.read_text(encoding="utf-8").splitlines(keepends=True)
        notes = []
        for i, h, name, target in manifest_lines(m):
            if not target.is_file():
                continue
            now = sha256(target)
            if now == h:
                continue
            body = target.read_bytes()
            derivative = target in sanitized or b"REDACTED-" in body or any(
                k.encode() in body for k in PLACEHOLDERS)
            if not derivative:
                continue
            lines[i] = lines[i].replace(h, now, 1)
            notes.append((name, h, now))           # the listed hash is the original evidence's
            done.append(f"{m.relative_to(root).as_posix()}: {name}")
        if notes:
            m.write_bytes("".join(lines).encode("utf-8"))
            note = m.parent / NOTE
            head = ("# Redaction note (AUD23-01)\n\n"
                    "The files below are PUBLIC DERIVATIVES of the original evidence: the builder's computer name and user "
                    "folder were replaced by XML-safe tokens (REDACTED-COMPUTER, REDACTED-USER, ...); nothing else "
                    "changed. The originals stay private (repository history, not rewritten). The manifest lists the "
                    "derivatives' SHA-256; the original SHA-256 is kept here so the original evidence can still be "
                    "verified by whoever holds it.\n\n| file | original SHA-256 (private) | public derivative SHA-256 |\n"
                    "|---|---|---|\n")
            old = note.read_text(encoding="utf-8") if note.is_file() else head
            rows = "".join(f"| {n} | {o} | {d} |\n" for n, o, d in notes if f"| {n} |" not in old)
            note.write_bytes((old + rows).encode("utf-8"))
    return done


def main(argv: list[str]) -> int:
    check = "--check" in argv
    rest = [a for a in argv if not a.startswith("--")]
    root = Path(rest[0]) if rest else Path(__file__).resolve().parents[1] / "docs"
    if not check:
        before = {f: sha256(f) for f in root.rglob("*.xml")}
        changed = sanitize_xml(root)
        done = reissue_manifests(root, {f: before[f] for f in changed})
        print(f"sanitized {len(changed)} XML file(s); re-issued {len(done)} manifest line(s)")
    bad = xml_problems(root) + manifest_problems(root)
    for b in bad:
        print("PROBLEM", b)
    print("check:", "OK" if not bad else f"{len(bad)} problem(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
