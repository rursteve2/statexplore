"""v1.9.0 KIT: tools/release/mk_release_v190.py, the assembler of the PRIVATE v1.9.0 delivery, with the synthetic stand-ins of
test_v171_kit_release.py and test_v180_kit_release.py; the refusals of the inherited code stay tested there."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
import tests.test_v171_kit_release as T
import tests.test_v180_kit_release as T180

ROOT = Path(__file__).resolve().parents[1]
MK = T180._load(ROOT / "tools" / "release" / "mk_release_v190.py")
LOCK_FILE = ROOT / "r" / "packages_v190_additions.lock.json"
LOCK = json.loads(LOCK_FILE.read_text(encoding="utf-8"))


@pytest.fixture
def make(monkeypatch):
    monkeypatch.setattr(T, "MK", MK)
    monkeypatch.setattr(T, "V", "1.9.0")
    all_new = {k: {**T.V170_LOCK[k], **T180.LOCK[k], **LOCK[k]} for k in ("packages", "license")}

    def spec(tmp: Path, **port) -> dict:
        with monkeypatch.context() as m:
            m.setattr(T, "V170_LOCK", all_new)                                          # the synthetic portable holds the v1.8.0 and v1.9.0 packages too
            s = T.make(tmp, port=T.portable(**port))
        s["r_locks"] += [str(ROOT / "r" / "packages_v180_additions.lock.json"), str(LOCK_FILE)]
        old, new = tmp / "SX171OB.zip", tmp / "SX190OB.zip"
        old.replace(new)
        s["inputs"]["owner_bundle"]["path"] = str(new)
        q = Path(s["qualified_manifest"]["path"])
        q.write_text(q.read_text().replace("SX171OB.zip", "SX190OB.zip"))
        s["qualified_manifest"]["sha256"] = T.sha(q.read_bytes())
        return s
    return spec


def test_REL190_assembles_a_private_delivery_with_the_new_package(tmp_path, make):
    rc, out = T.run(tmp_path, make(tmp_path))
    assert rc == 0
    man = json.loads((out / "RELEASE_MANIFEST.json").read_text(encoding="utf-8"))
    assert man["published"] is False and man["delivery"] == "PRIVATE_CANDIDATE" and not [v for v in man["owner_checks"].values() if "PASS" in v]
    files = {p.name for p in out.rglob("*") if p.is_file()}
    assert {"PRIVACY_GATE_V190_REPORT.json", "NEW_FIXTURES_v1.9.0.csv", "PRIVATE_DELIVERY.txt", "SX190OB.zip"} <= files
    note = next(out.rglob("PRIVATE_DELIVERY.txt")).read_text()
    assert "1.9.0" in note and "OWN-190-07" in note
    deps = next(out.rglob("DEPENDENCIES_LICENSES.csv")).read_text(encoding="utf-8")
    assert all(p in deps and v in deps for p, v in {**T180.LOCK["packages"], **LOCK["packages"]}.items())


@pytest.mark.parametrize("port,text", [({"drop": "pscl"}, "pscl (packages_v190_additions.lock.json) is not in the portable rlib"),
                                       ({"lic": ("pscl", "MIT")}, "pscl license differs from packages_v190_additions.lock.json")])
def test_REL190_refuses_a_missing_or_relicensed_package(tmp_path, make, capsys, port, text):
    T.refused(tmp_path, make(tmp_path, **port), capsys, text)


def test_REL190_needs_the_private_statement_and_names_the_new_fixtures(tmp_path, make, capsys):
    T.refused(tmp_path, {**make(tmp_path), "delivery": "PUBLIC"}, capsys, "PRIVATE_CANDIDATE")
    assert [x["id"] for x in MK.B.PF_PENDING_DEFAULT["items"]][-2:] == ["PF192-P06", "PF192-P07"]
    ids = [x["id"] for x in MK.new_fixture_ids()]
    assert len(set(ids)) == len(ids) and all(any(i.startswith(f"FX{v}-") for i in ids) for v in (171, 180, 181, 190))
