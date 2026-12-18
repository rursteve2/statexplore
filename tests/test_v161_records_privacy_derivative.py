"""v1.6.1 freeze (asset staging): tools/v160_closeout/privacy_derivative.py crashed (ValueError 'subsection not found')
on the F161 runner, whose manifests form a chain (a manifest listing a manifest that lists a manifest that lists the
redacted member). When a manifest line was re-issued in one pass and its member changed again in a later pass, the
line no longer contained the parent hash. Synthetic token only."""
from __future__ import annotations

import hashlib
import io
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "v160_closeout"))
import privacy_derivative as PD  # noqa: E402

TOKEN = "Zqxw9Synthetic"


def _sums(files: dict[str, bytes], names) -> bytes:
    return "".join(f"{hashlib.sha256(files[n]).hexdigest()}  {n}\n" for n in names).encode()


def _parent(tmp: Path) -> Path:
    """The F161 runner's layout: RUNNER_SHA256SUMS_F161 lists RUNNER_SHA256SUMS_F160, which lists SHA256SUMS.txt and the
    redacted member; SHA256SUMS.txt lists the redacted member too (names sorted as in the runner)."""
    f = {"R/a.txt": f"path C:/x/{TOKEN}/y\n".encode(), "R/b.txt": b"plain\n"}
    f["R/SHA256SUMS.txt"] = _sums({k[2:]: v for k, v in f.items()}, ["a.txt", "b.txt"])
    f["R/RUNNER_SHA256SUMS_F160.txt"] = _sums({k[2:]: v for k, v in f.items()}, ["SHA256SUMS.txt", "a.txt", "b.txt"])
    f["R/RUNNER_SHA256SUMS_F161.txt"] = _sums({k[2:]: v for k, v in f.items()},
                                              ["RUNNER_SHA256SUMS_F160.txt", "SHA256SUMS.txt", "a.txt"])
    p = tmp / "parent.zip"
    with zipfile.ZipFile(p, "w") as z:
        for n, b in f.items():
            z.writestr(n, b)
    return p


def test_REL161_privacy_derivative_reissues_a_manifest_chain(tmp_path):
    p = _parent(tmp_path)
    rep = PD.derive(p, tmp_path / "out.zip", "R", TOKEN, tmp_path / "l.csv", tmp_path / "r.json")
    with zipfile.ZipFile(tmp_path / "out.zip") as z:
        files = {n: z.read(n) for n in z.namelist()}
    assert all(TOKEN.encode() not in b for b in files.values())
    for man, base in (("R/SHA256SUMS.txt", "R/"), ("R/RUNNER_SHA256SUMS_F160.txt", "R/"), ("R/RUNNER_SHA256SUMS_F161.txt", "R/")):
        for ln in files[man].decode().splitlines():
            h, _s, n = ln.partition("  ")
            assert hashlib.sha256(files[base + n]).hexdigest() == h, (man, n)       # every line verifies
    assert rep is not None


RUNNER_S1 = Path(__import__("os").environ.get("SX_V161_RUNNER_S1", r"E:\sx_v161_work\fixtures_private\runner_s1_f161_33d9509.zip"))
IDENTITY = __import__("os").environ.get("SX_PRIVACY_IDENTITY_FILE", r"E:\sx_v151_work\evid\private\identity.json")


def test_REL161_privacy_derivative_on_the_f161_runner(tmp_path):
    """Red before the fix (ValueError on RUNNER_SHA256SUMS_F161.txt: its line for RUNNER_SHA256SUMS_F160.txt carried an
    intermediate hash); green after: every manifest line of the derivative verifies and the token is gone."""
    import json
    import pytest

    if not (RUNNER_S1.is_file() and Path(IDENTITY).is_file()):
        pytest.skip("declared skip: private F161 runner archive / identity file not available")
    token = json.loads(Path(IDENTITY).read_text(encoding="utf-8"))["allowed_folders"][0]
    PD.derive(RUNNER_S1, tmp_path / "o.zip", "StatExplore-1.6.1-Qualification-Runner", token, tmp_path / "l.csv",
              tmp_path / "r.json")
    with zipfile.ZipFile(tmp_path / "o.zip") as z:
        files = {n: z.read(n) for n in z.namelist() if not n.endswith("/")}
    with zipfile.ZipFile(RUNNER_S1) as z:
        parent = {n: z.read(n) for n in z.namelist() if not n.endswith("/")}
    root = "StatExplore-1.6.1-Qualification-Runner/"
    checked = 0
    for man in ("SHA256SUMS.txt", "RUNNER_SHA256SUMS_F160.txt", "RUNNER_SHA256SUMS_F161.txt"):
        pl = {ln.partition("  ")[2]: ln.partition("  ")[0] for ln in parent[root + man].decode().splitlines()}
        for ln in files[root + man].decode().splitlines():
            h, _s, n = ln.partition("  ")
            ok_in_parent = root + n in parent and hashlib.sha256(parent[root + n]).hexdigest() == pl.get(n)
            if ok_in_parent and root + n in files:       # a line that verified in the parent verifies in the derivative
                assert hashlib.sha256(files[root + n]).hexdigest() == h, (man, n)
                checked += 1
    assert checked > 100
    assert all(token.encode() not in b for b in files.values())
