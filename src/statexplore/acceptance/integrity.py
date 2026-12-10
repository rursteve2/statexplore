"""Fixture integrity preflight (v1.4.0-alpha.1, AUD136-04).

The trusted digests are the RELEASE PIN compiled into this package (`contract.PINNED_FIXTURES`), never a manifest read
from the folder that holds the data under test: an altered fixture next to an altered manifest is still rejected. A
manifest shipped with the kit (`fixtures_SHA256SUMS.txt`) is only compared with the pin and reported.

Before R starts or anything is fitted, every pinned fixture is read once, hashed WHILE it is copied into a new private
staging folder (opened exclusively, so nothing pre-existing is consumed), compared with its pinned digest, and the
staged copy is hashed again. A missing, changed (even same-size), substituted, duplicated or path-like entry is a
named failure with expected / observed SHA-256 and the source / copy paths; then no case runs (zero fits). Cases only
ever open the verified staged copies (`Ctx.fx` re-hashes the copy at each use, so a copy changed after the preflight is
rejected as well). Files in the fixture folder that are not pinned are listed and never consumed.
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any

NAME_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*")
SHA_RE = re.compile(r"[0-9a-f]{64}")
KIT_MANIFEST = "fixtures_SHA256SUMS.txt"


class FixtureError(RuntimeError):
    """A fixture failed (or bypassed) integrity verification."""


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def valid_name(name: str) -> bool:
    return bool(NAME_RE.fullmatch(name)) and ".." not in name


def validate_pins(pins: dict[str, str]) -> list[str]:
    errs = []
    if not pins:
        errs.append("the fixture contract is empty")
    for name, sha in pins.items():
        if not valid_name(name):
            errs.append(f"invalid fixture name in the contract: {name!r}")
        if not SHA_RE.fullmatch(str(sha)):
            errs.append(f"invalid pinned SHA-256 for {name!r}")
    if len({n.lower() for n in pins}) != len(pins):
        errs.append("fixture names in the contract differ only by case (one file on Windows)")
    return errs


def parse_manifest(text: str) -> tuple[dict[str, str], list[str]]:
    """`<sha256>  <name>` lines. Returns (entries, problems): duplicates, path-like names and malformed lines are
    problems, never silently merged."""
    out: dict[str, str] = {}
    probs: list[str] = []
    for i, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        m = re.fullmatch(r"([0-9a-fA-F]{64}) [ *]?(.+)", line.strip())
        if not m:
            probs.append(f"line {i}: not '<sha256>  <name>'")
            continue
        sha, name = m.group(1).lower(), m.group(2).strip()
        if not valid_name(name):
            probs.append(f"line {i}: invalid or path-like name {name!r}")
            continue
        if name in out:
            probs.append(f"line {i}: duplicate entry for {name}")
            continue
        out[name] = sha
    return out, probs


def _copy_hashing(src: Path, dst: Path) -> str:
    h = hashlib.sha256()
    with open(src, "rb") as fi, open(dst, "xb") as fo:
        for chunk in iter(lambda: fi.read(1 << 20), b""):
            h.update(chunk)
            fo.write(chunk)
    return h.hexdigest()


def preflight(src: Path, pins: dict[str, str], stage: Path, required: dict[str, str] | None = None,
              manual: dict[str, str] | None = None) -> dict[str, Any]:
    """Verify and stage the `required` fixtures (default: every pinned one); the kit manifest, if present, is compared
    with the COMPLETE pin. Returns {"ok", "errors", "files", "extra", "kit_manifest", "manual"}; `files` lists per
    fixture: name, expected, observed (source), staged (copy), source and copy paths, status. `manual` (SX-ACC-1.4.0-1,
    contract.MANUAL_FIXTURES): files shipped for the owner's physical steps only - never staged or consumed; each one
    present is hashed and recorded (a changed copy is an error), an absent one is recorded as absent (a run from a
    folder that is not the kit's)."""
    src, stage = Path(src), Path(stage)
    rep: dict[str, Any] = {"ok": False, "errors": [], "files": [], "extra": [], "kit_manifest": {},
                           "source": str(src), "stage": str(stage)}
    errs = rep["errors"]
    errs += validate_pins(pins)
    need = dict(pins if required is None else required)
    for n in need:
        if n not in pins or not need[n]:
            errs.append(f"required fixture {n!r} has no release pin (unknown fixture contract)")
    if not src.is_dir():
        errs.append(f"fixture folder not found: {src}")
    if errs:
        return rep
    # the kit's manifest is informative only: compared with the pin, never trusted
    km = next((p for p in (src / KIT_MANIFEST, src.parent / KIT_MANIFEST) if p.is_file()), None)
    if km is None:          # spec: a missing manifest is recorded as a failure, never PASS (the pin still governs)
        rep["kit_manifest"] = {"status": "MISSING"}
        errs.append(f"the kit's {KIT_MANIFEST} is missing (expected next to or inside {src})")
    else:
        entries, probs = parse_manifest(km.read_text(encoding="utf-8", errors="replace"))
        same = entries == pins
        rep["kit_manifest"] = {"path": str(km), "status": "matches the release pin" if same and not probs else
                               "DIFFERS from the release pin (not trusted)", "problems": probs,
                               "only_in_kit": sorted(set(entries) - set(pins)),
                               "different": sorted(n for n in set(entries) & set(pins) if entries[n] != pins[n]),
                               "only_in_pin": sorted(set(pins) - set(entries))}
        if probs or not same:
            errs.append("the kit's fixtures_SHA256SUMS.txt differs from the release pin: " +
                        "; ".join(probs + [f"{k}: {v}" for k, v in rep["kit_manifest"].items()
                                           if k in ("only_in_kit", "different", "only_in_pin") and v]))
    present = {p.name for p in src.iterdir()}
    manual = dict(manual or {})
    rep["extra"] = sorted(n for n in present - set(pins) - {KIT_MANIFEST} - set(manual))
    rep["manual"] = []
    for name, want in sorted(manual.items()):
        p = src / name
        got = sha256_file(p) if p.is_file() and not p.is_symlink() else ""
        status = "absent" if not p.exists() else "PASS" if got == want else "FAIL"
        seen = got or ("absent" if status == "absent" else "not a regular file")
        rep["manual"].append({"name": name, "expected": want, "observed": seen, "status": status})
        if status == "FAIL":
            errs.append(f"{name} (manual-step fixture): SHA-256 {got or 'not a regular file'} != pinned {want}")
    rep["not_required"] = sorted(set(pins) - set(need))
    try:
        stage.mkdir(parents=True, exist_ok=False)          # a new private folder: nothing pre-existing is consumed
    except FileExistsError:
        errs.append(f"staging folder already exists: {stage}")
        return rep
    for name, want in sorted(need.items()):
        p = src / name
        row = {"name": name, "expected": want, "observed": "", "staged": "", "source": str(p),
               "copy": str(stage / name), "status": "FAIL"}
        rep["files"].append(row)
        if p.is_symlink() or not p.is_file():
            row["observed"] = "missing" if not p.exists() else "not a regular file"
            errs.append(f"{name}: {row['observed']}")
            continue
        try:
            got = _copy_hashing(p, stage / name)
        except OSError as e:
            row["observed"] = f"unreadable: {e}"
            errs.append(f"{name}: {row['observed']}")
            continue
        row["observed"] = got
        if got != want:
            (stage / name).unlink(missing_ok=True)       # never leave a failed copy that could be consumed
            errs.append(f"{name}: SHA-256 {got} != pinned {want}")
            continue
        again = sha256_file(stage / name)
        row["staged"] = again
        if again != want:
            (stage / name).unlink(missing_ok=True)
            errs.append(f"{name}: staged copy changed while copying ({again})")
            continue
        row["status"] = "PASS"
    rep["ok"] = not errs
    return rep
