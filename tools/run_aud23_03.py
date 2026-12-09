"""Run the reviewer's ORIGINAL AUD23-03 component probe on a source archive, substituting only the expected archive
hash and the archive root prefix - exactly as the reviewer re-ran it on the Beta.2 source (beta.3 correction request,
"Evidence and performance").

    python tools/run_aud23_03.py <source.zip> <expected_sha256> <root_prefix> [--out results.json]

The probe is docs/v1.4.0-beta.3/evidence_inputs/aud23_03/original/Verify_AUD23_03.py (the reviewer's bytes, SHA-256
pinned below; never edited). The runner checks the probe's digest, replaces the two literals - the Beta.1 archive
SHA-256 and the root 'statexplore-1.4.0-beta.1/' - each of which must occur exactly once, writes the substituted
probe to a temporary folder and runs it in a fresh interpreter (`-I`, isolated) with the archive as argv[1]. The JSON
result records the probe / substituted-probe / archive digests, the exit code and the probe's own JSON output
(11 checks). Exit 0 only when the probe exited 0 and every check is PASS. Standard library only.

Control: substituting the Beta.2 values reproduces the reviewer's Verify_AUD23_03_Beta2.py byte for byte (checked
on every run before the probe starts, self_check(); exit 2 when it fails), so the runner provably changes nothing else.
The probe path is fixed (no option): only the pinned reviewer bytes are ever run.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INPUTS = ROOT / "docs" / "v1.4.0-beta.3" / "evidence_inputs" / "aud23_03"
PROBE = INPUTS / "original" / "Verify_AUD23_03.py"
PROBE_SHA256 = "4c467cf324384265740a641080ea87139ddc489f0754634b6053d200737bb5a3"
BETA2_PROBE = INPUTS / "beta2" / "Verify_AUD23_03_Beta2.py"
BETA2_PROBE_SHA256 = "e5182055bf6059d46029204ca911ac94468194204c30539cc5fc7b6b67db08d8"
ORIG_HASH = b"1603a0d6a48efb43e5f4f62a81d8df304f632d500587511efd3c3288e0210ce8"
ORIG_ROOT = b"'statexplore-1.4.0-beta.1/'"
BETA2_ZIP_SHA256 = "02a6558dfc614feefa61bc6515504f75a9daa2aa10b40328cbb9bec45edb4895"
BETA2_ROOT = "statexplore-1.4.0/"
N_CHECKS = 11


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def substituted(expected_sha256: str, root_prefix: str, probe: Path = PROBE) -> bytes:
    """The original probe with only the expected archive hash and the root prefix replaced."""
    src = probe.read_bytes()
    if sha256(src) != PROBE_SHA256:
        raise SystemExit(f"the original probe {probe} is not the reviewer's bytes (sha256 {sha256(src)})")
    exp = expected_sha256.strip().lower()
    if len(exp) != 64 or any(c not in "0123456789abcdef" for c in exp):
        raise SystemExit(f"expected_sha256 must be 64 hex digits, got {expected_sha256!r}")
    if not root_prefix.endswith("/") or "'" in root_prefix or "\\" in root_prefix:
        raise SystemExit(f"root_prefix must end with '/' and hold no quote or backslash, got {root_prefix!r}")
    for lit in (ORIG_HASH, ORIG_ROOT):
        if src.count(lit) != 1:
            raise SystemExit(f"the probe does not contain {lit!r} exactly once")
    return src.replace(ORIG_HASH, exp.encode()).replace(ORIG_ROOT, f"'{root_prefix}'".encode())


def self_check() -> bool:
    """Substituting the Beta.2 values must reproduce the reviewer's Beta.2 probe byte for byte."""
    b2 = BETA2_PROBE.read_bytes()
    return sha256(b2) == BETA2_PROBE_SHA256 and substituted(BETA2_ZIP_SHA256, BETA2_ROOT) == b2


def run(source: Path, expected_sha256: str, root_prefix: str, python: str = sys.executable) -> dict:
    code = substituted(expected_sha256, root_prefix)
    with tempfile.TemporaryDirectory() as td:
        script = Path(td) / "Verify_AUD23_03_substituted.py"
        script.write_bytes(code)
        p = subprocess.run([python, "-I", str(script), str(Path(source).resolve())], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", cwd=td, timeout=600)
    try:
        checks = json.loads(p.stdout)
    except ValueError:
        checks = None
    ok = (p.returncode == 0 and isinstance(checks, list) and len(checks) == N_CHECKS
          and all(isinstance(c, dict) and c.get("status") == "PASS" for c in checks))
    return {
        "control": "AUD23-03 original component probe (reviewer), hash and root prefix substituted only",
        "probe": PROBE.relative_to(ROOT).as_posix(), "probe_sha256": PROBE_SHA256,
        "substituted_probe_sha256": sha256(code), "self_check_beta2_bytes_reproduced": self_check(),
        "source_archive": Path(source).name, "source_sha256": expected_sha256.strip().lower(),
        "root_prefix": root_prefix, "python": f"{sys.version_info[0]}.{sys.version_info[1]}.{sys.version_info[2]}",
        "exit_code": p.returncode, "checks_total": len(checks) if isinstance(checks, list) else None,
        "checks_pass": sum(1 for c in checks if isinstance(c, dict) and c.get("status") == "PASS")
        if isinstance(checks, list) else None,
        "result": "PASS" if ok else "FAIL", "checks": checks,
        "stderr_tail": p.stderr[-2000:] if not ok else "",
    }


def main(argv=None) -> int:
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("source"); a.add_argument("expected_sha256"); a.add_argument("root_prefix")
    a.add_argument("--out", help="write the JSON result here")
    args = a.parse_args(argv)
    if not self_check():
        print("SELF-CHECK FAILED: the Beta.2 substitution does not reproduce the reviewer's Beta.2 probe")
        return 2
    r = run(Path(args.source), args.expected_sha256, args.root_prefix)
    text = json.dumps(r, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    print(text)
    print(f"AUD23-03: {r['checks_pass']}/{r['checks_total']} PASS -> {r['result']}")
    return 0 if r["result"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
