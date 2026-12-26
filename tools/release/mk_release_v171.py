"""Assembler of the PRIVATE StatExplore v1.7.1 candidate delivery (successor of mk_release_v170.py).

    python -I tools/release/mk_release_v171.py --spec <spec.json> --out <new folder>     assemble (out must NOT exist)
    python -I tools/release/mk_release_v171.py --spec <spec.json> --check               verify every input and gate, write nothing

The same steps, refusals and gates as mk_release_v170.py, whose code runs unchanged (inputs copied byte for byte after two
SHA-256 checks, executable / runtime / dependency ledgers, preserved Permanent Fixtures, deterministic evidence ZIP, both
privacy gates with positive controls). What differs is data: the version, the owner bundle name SX171OB*, the v1.7.1 fixture
ids (FX171-*), two output file names and one more tracked pending PF binding.

PRIVATE delivery only. The v1.7.1 handoff authorizes no tag, release (draft included) or change of Latest. The spec must say
`"delivery": "PRIVATE_CANDIDATE"`; the output says so in RELEASE_MANIFEST.json and in PRIVATE_DELIVERY.txt. This tool has no
network code and never calls git or gh. The privacy gates run although the delivery is private: the same bytes would be
promoted unchanged if the owner later authorizes a release.
"""
from __future__ import annotations

import json
import re
import sys
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
VERSION = "1.7.1"
DELIVERY = "PRIVATE_CANDIDATE"
NOTE = ("StatExplore 1.7.1: PRIVATE candidate for independent review.\n"
        "Not published: no tag, no release, no draft, Latest unchanged. Publication needs a separate owner authorization.\n"
        "Owner checks: offline G4 OWNER_DEFERRED (OWN-170-10); real Excel section 2.23 and matched timing PENDING.\n")


OUTPUT_NAMES = [("PRIVACY_GATE_V170_REPORT.json", "PRIVACY_GATE_V171_REPORT.json", 1), ("NEW_FIXTURES_v1.7.0.csv", "NEW_FIXTURES_v1.7.1.csv", 2)]


def _base():
    """a private instance of mk_release_v170 (its own module name: the v1.7.0 tool and its tests are not affected). Two output
    files carry the version in their name, written in the code of that module: they get the v1.7.1 name here."""
    path = HERE / "mk_release_v170.py"
    m = types.ModuleType("mk_release_v170_for_v171")
    m.__file__ = str(path)
    sys.modules[m.__name__] = m
    text = path.read_text(encoding="utf-8")
    for old, new, n in OUTPUT_NAMES:
        if text.count(old) != n:
            raise SystemExit(f"mk_release_v171: {old} found {text.count(old)} times in {path.name}, expected {n}")
        text = text.replace(old, new)
    exec(compile(text, str(path), "exec"), m.__dict__)
    return m


B = _base()
Refusal = B.Refusal
B.VERSION, B.BUILDER_VERSION = VERSION, "1.7.1-1"
B.OWNER_BUNDLE_NAME = re.compile(r"SX171OB[A-Za-z0-9._-]*\.zip")
B.FX170_ID = re.compile(r"FX17[01]-[a-z0-9_]+")
B.PF_PENDING_DEFAULT = {**B.PF_PENDING_DEFAULT, "items": [
    *B.PF_PENDING_DEFAULT["items"][:2],
    {"id": "PF192-P03", "what": "PF130 successor binding of the released v1.7.0 build 3d2316f9"},
    {"id": "PF192-P04", "what": "PF130 successor binding of the frozen v1.7.1 candidate (after the freeze; not a round input)"}]}
_load_spec, _fixtures, _build, _asset_name = B.load_spec, B.new_fixture_ids, B.build, B.asset_name


def load_spec(p: Path) -> dict:
    s = _load_spec(p)
    if s.get("delivery") != DELIVERY:
        raise Refusal(f'spec delivery must be "{DELIVERY}": this version has no publication authorization')
    return s


def asset_name(key: str, entry: dict, nm: dict) -> str:
    if key == "owner_bundle" and not B.OWNER_BUNDLE_NAME.fullmatch(entry.get("name") or Path(entry["path"]).name):
        raise Refusal("owner_bundle: the asset name must be SX171OB*.zip")
    return _asset_name(key, entry, nm)


def new_fixture_ids() -> list[dict]:
    root = B.ROOT / "tests" / "fixtures" / "v171"
    out = []
    for p in sorted(root.rglob("*.csv")):
        rel = p.relative_to(root).as_posix()
        out.append({"id": "FX171-" + re.sub(r"[^a-z0-9]+", "_", rel[:-4].lower()), "file": f"tests/fixtures/v171/{rel}", "sha256": B.sha_file(p)})
    return _fixtures() + out


def build(spec_path: Path, out: Path | None, check: bool = False) -> dict:
    r = _build(spec_path, out, check)
    if not check:
        man = Path(out) / "RELEASE_MANIFEST.json"
        meta = {**json.loads(man.read_text(encoding="utf-8")), "delivery": DELIVERY, "published": False,
                "owner_checks": {"G4_offline": "OWNER_DEFERRED", "excel_2_23": "PENDING", "G4_matched_timing": "PENDING"}}
        man.write_bytes((json.dumps(meta, indent=1, sort_keys=True) + "\n").encode())
        (Path(out) / "PRIVATE_DELIVERY.txt").write_bytes(NOTE.encode("ascii"))
    return r


B.load_spec, B.asset_name, B.new_fixture_ids, B.build = load_spec, asset_name, new_fixture_ids, build
main = B.main

if __name__ == "__main__":
    sys.exit(main())
