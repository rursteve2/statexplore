"""v1.8.0 KIT: tools/release/mk_release_v180.py, the assembler of the PRIVATE v1.8.0 delivery, with the synthetic stand-ins of
test_v171_kit_release.py; the owner bundle builder and the interruption demonstration of runner F180 as far as they differ."""
from __future__ import annotations

import importlib.util
import json
import shutil
import sys
from pathlib import Path

import pytest
import tests.test_v171_kit_release as T

ROOT = Path(__file__).resolve().parents[1]


def _load(path: Path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[path.stem] = m
    spec.loader.exec_module(m)
    return m


MK = _load(ROOT / "tools" / "release" / "mk_release_v180.py")
LOCK = json.loads((ROOT / "r" / "packages_v180_additions.lock.json").read_text(encoding="utf-8"))


@pytest.fixture
def make(monkeypatch):
    monkeypatch.setattr(T, "MK", MK)
    monkeypatch.setattr(T, "V", "1.8.0")
    all_new = {"packages": {**T.V170_LOCK["packages"], **LOCK["packages"]}, "license": {**T.V170_LOCK["license"], **LOCK["license"]}}

    def spec(tmp: Path, **port) -> dict:
        with monkeypatch.context() as m:
            m.setattr(T, "V170_LOCK", all_new)                                          # the synthetic portable holds the v1.8.0 packages too
            s = T.make(tmp, port=T.portable(**port))
        s["r_locks"].append(str(ROOT / "r" / "packages_v180_additions.lock.json"))
        old, new = tmp / "SX171OB.zip", tmp / "SX180OB.zip"
        shutil.move(old, new)
        s["inputs"]["owner_bundle"]["path"] = str(new)
        q = Path(s["qualified_manifest"]["path"])
        q.write_text(q.read_text().replace("SX171OB.zip", "SX180OB.zip"))
        s["qualified_manifest"]["sha256"] = T.sha(q.read_bytes())
        return s
    return spec


def test_REL180_assembles_a_private_delivery_with_the_new_packages(tmp_path, make):
    rc, out = T.run(tmp_path, make(tmp_path))
    assert rc == 0
    man = json.loads((out / "RELEASE_MANIFEST.json").read_text(encoding="utf-8"))
    assert man["published"] is False and man["delivery"] == "PRIVATE_CANDIDATE" and man["owner_checks"]["clean_computer"] == "UNRESOLVED SCOPE"
    assert not [v for v in man["owner_checks"].values() if "PASS" in v]
    files = {p.name for p in out.rglob("*") if p.is_file()}
    assert {"PRIVACY_GATE_V180_REPORT.json", "NEW_FIXTURES_v1.8.0.csv", "PRIVATE_DELIVERY.txt", "SX180OB.zip"} <= files
    deps = next(out.rglob("DEPENDENCIES_LICENSES.csv")).read_text(encoding="utf-8")
    assert all(f'{p}' in deps and v in deps for p, v in LOCK["packages"].items())


@pytest.mark.parametrize("port,text", [({"drop": "metafor"}, "metafor (packages_v180_additions.lock.json) is not in the portable rlib"),
                                       ({"lic": ("metafor", "MIT")}, "metafor license differs from packages_v180_additions.lock.json")])
def test_REL180_refuses_a_missing_or_relicensed_package(tmp_path, make, capsys, port, text):
    T.refused(tmp_path, make(tmp_path, **port), capsys, text)


def test_REL180_needs_the_private_statement_and_the_new_bundle_name(tmp_path, make, capsys):
    s = make(tmp_path)
    T.refused(tmp_path, {**s, "delivery": "PUBLIC"}, capsys, "PRIVATE_CANDIDATE")
    shutil.copy2(tmp_path / "SX180OB.zip", tmp_path / "SX171OB.zip")
    s["inputs"]["owner_bundle"]["path"] = str(tmp_path / "SX171OB.zip")
    T.refused(tmp_path, s, capsys, "SX180OB")
    assert [x["id"] for x in MK.B.PF_PENDING_DEFAULT["items"]][-2:] == ["PF192-P04", "PF192-P05"]
    ids = [x["id"] for x in MK.new_fixture_ids()]
    assert len(set(ids)) == len(ids) and any(i.startswith("FX180-") for i in ids) and any(i.startswith("FX171-") for i in ids)


def test_REL180_fixture_history_takes_the_new_root():
    H = _load(ROOT / "tools" / "provenance171" / "fixture_history.py")
    c = [{"commit": "a" * 40, "date": "d", "subject": "s", "changes": [("A", "tests/fixtures/v180/inputs/restraints.csv")]}]
    assert H.history(c, ROOT)["verdict"] == "REVIEW" and H.history(c, ROOT, ("tests/fixtures/v180/",))["verdict"] == "PASS"
