"""Assembler of the PRIVATE StatExplore v1.9.0 candidate delivery (successor of mk_release_v181.py, same method).

    python -I tools/release/mk_release_v190.py --spec <spec.json> --out <new folder>     assemble (out must NOT exist)
    python -I tools/release/mk_release_v190.py --spec <spec.json> --check               verify every input and gate, write nothing

The code of mk_release_v170.py runs unchanged; what differs is data: the version, the owner bundle name SX190OB*, the fixture ids FX171-*,
FX180-*, FX181-* and FX190-*, two output file names, the locks of the v1.8.0 and v1.9.0 R additions and the pending PF bindings. PRIVATE delivery only
(the publication is a separate step, OWN-190-07): the spec must say `"delivery": "PRIVATE_CANDIDATE"`. No network code; git and gh are never called. The privacy gates run although the delivery is private.
"""
from __future__ import annotations

import json
import re
import sys
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
VERSION = "1.9.0"
DELIVERY = "PRIVATE_CANDIDATE"
NOTE = ("StatExplore 1.9.0: PRIVATE candidate.\n"
        "Not published: no tag and no public release (at most an unpublished draft), Latest unchanged. Publication is a separate step and\n"
        "needs every check green (OWN-190-07).\n"
        "Owner checks of this version: real Excel, installer in a separate account, scaling and accessibility NOT RUN; offline test and timing not\n"
        "authorized. No clean computer was available: unresolved scope, not a pass.\n")


OUTPUT_NAMES = [("PRIVACY_GATE_V170_REPORT.json", "PRIVACY_GATE_V190_REPORT.json", 1), ("NEW_FIXTURES_v1.7.0.csv", "NEW_FIXTURES_v1.9.0.csv", 2)]


def _base():
    """a private instance of mk_release_v170 (its own module name: the v1.7.0 tool and its tests are not affected). Two output
    files carry the version in their name, written in the code of that module: they get the v1.9.0 name here."""
    path = HERE / "mk_release_v170.py"
    m = types.ModuleType("mk_release_v170_for_v190")
    m.__file__ = str(path)
    sys.modules[m.__name__] = m
    text = path.read_text(encoding="utf-8")
    for old, new, n in OUTPUT_NAMES:
        if text.count(old) != n:
            raise SystemExit(f"mk_release_v190: {old} found {text.count(old)} times in {path.name}, expected {n}")
        text = text.replace(old, new)
    exec(compile(text, str(path), "exec"), m.__dict__)
    return m


B = _base()
Refusal = B.Refusal
B.VERSION, B.BUILDER_VERSION = VERSION, "1.9.0-1"
B.OWNER_BUNDLE_NAME = re.compile(r"SX190OB[A-Za-z0-9._-]*\.zip")
B.FX170_ID = re.compile(r"FX1(?:70|71|80|81|90)-[a-z0-9_]+")
B.R_LOCKS = [*B.R_LOCKS, B.ROOT / "r" / "packages_v180_additions.lock.json", B.ROOT / "r" / "packages_v190_additions.lock.json"]
B.PF_PENDING_DEFAULT = {**B.PF_PENDING_DEFAULT, "items": [
    *B.PF_PENDING_DEFAULT["items"][:2],
    {"id": "PF192-P03", "what": "PF130 successor binding of the released v1.7.0 build 3d2316f9"},
    {"id": "PF192-P04", "what": "PF130 successor binding of the released v1.7.1 build ce067660"},
    {"id": "PF192-P05", "what": "PF130 successor binding of the released v1.8.0 build e94dbf2e"},
    {"id": "PF192-P06", "what": "PF130 successor binding of the released v1.8.1 build d0d2b185"},
    {"id": "PF192-P07", "what": "PF130 successor binding of the frozen v1.9.0 candidate (after the freeze; not a round input)"}]}
_load_spec, _fixtures, _build, _asset_name = B.load_spec, B.new_fixture_ids, B.build, B.asset_name


def load_spec(p: Path) -> dict:
    s = _load_spec(p)
    if s.get("delivery") != DELIVERY:
        raise Refusal(f'spec delivery must be "{DELIVERY}": this tool assembles the private delivery, the publication is a separate step')
    return s


def asset_name(key: str, entry: dict, nm: dict) -> str:
    if key == "owner_bundle" and not B.OWNER_BUNDLE_NAME.fullmatch(entry.get("name") or Path(entry["path"]).name):
        raise Refusal("owner_bundle: the asset name must be SX190OB*.zip")
    return _asset_name(key, entry, nm)


def new_fixture_ids() -> list[dict]:
    out = []
    for v in ("171", "180", "181", "190"):
        root = B.ROOT / "tests" / "fixtures" / f"v{v}"
        for p in sorted(root.rglob("*.csv")):
            rel = p.relative_to(root).as_posix()
            out.append({"id": f"FX{v}-" + re.sub(r"[^a-z0-9]+", "_", rel[:-4].lower()), "file": f"tests/fixtures/v{v}/{rel}", "sha256": B.sha_file(p)})
    return _fixtures() + out


def build(spec_path: Path, out: Path | None, check: bool = False) -> dict:
    r = _build(spec_path, out, check)
    if not check:
        man = Path(out) / "RELEASE_MANIFEST.json"
        meta = {**json.loads(man.read_text(encoding="utf-8")), "delivery": DELIVERY, "published": False,
                "owner_checks": {"excel": "NOT RUN", "installer_attended": "NOT RUN", "scaling_accessibility": "NOT RUN", "offline": "NOT AUTHORIZED",
                                 "timing": "NOT AUTHORIZED", "clean_computer": "UNRESOLVED SCOPE"}}
        man.write_bytes((json.dumps(meta, indent=1, sort_keys=True) + "\n").encode())
        (Path(out) / "PRIVATE_DELIVERY.txt").write_bytes(NOTE.encode("ascii"))
    return r


B.load_spec, B.asset_name, B.new_fixture_ids, B.build = load_spec, asset_name, new_fixture_ids, build
main = B.main

if __name__ == "__main__":
    sys.exit(main())
