"""v1.8.1 KIT: tools/release/mk_release_v181.py, the assembler of the PRIVATE v1.8.1 delivery, with the synthetic stand-ins of
test_v180_kit_release.py; the refusals of the inherited code stay tested there."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
import tests.test_v171_kit_release as T
import tests.test_v180_kit_release as T180
from tests.test_v180_kit_release import make  # noqa: F401  (fixture)

ROOT = Path(__file__).resolve().parents[1]
MK = T180._load(ROOT / "tools" / "release" / "mk_release_v181.py")


@pytest.fixture
def make181(monkeypatch, make):  # noqa: F811
    monkeypatch.setattr(T, "MK", MK)
    monkeypatch.setattr(T, "V", "1.8.1")

    def spec(tmp: Path) -> dict:
        s = make(tmp)
        old, new = tmp / "SX180OB.zip", tmp / "SX181OB.zip"
        old.rename(new)
        s["inputs"]["owner_bundle"]["path"] = str(new)
        q = Path(s["qualified_manifest"]["path"])
        q.write_text(q.read_text().replace("SX180OB.zip", "SX181OB.zip"))
        s["qualified_manifest"]["sha256"] = T.sha(q.read_bytes())
        return s
    return spec


def test_REL181_assembles_a_private_delivery(tmp_path, make181):
    rc, out = T.run(tmp_path, make181(tmp_path))
    assert rc == 0
    man = json.loads((out / "RELEASE_MANIFEST.json").read_text(encoding="utf-8"))
    assert man["published"] is False and man["delivery"] == "PRIVATE_CANDIDATE" and not [v for v in man["owner_checks"].values() if "PASS" in v]
    files = {p.name for p in out.rglob("*") if p.is_file()}
    assert {"PRIVACY_GATE_V181_REPORT.json", "NEW_FIXTURES_v1.8.1.csv", "PRIVATE_DELIVERY.txt", "SX181OB.zip"} <= files
    assert "1.8.1" in next(out.rglob("PRIVATE_DELIVERY.txt")).read_text()


def test_REL181_needs_the_private_statement_and_names_the_new_fixtures(tmp_path, make181, capsys):
    T.refused(tmp_path, {**make181(tmp_path), "delivery": "PUBLIC"}, capsys, "PRIVATE_CANDIDATE")
    assert [x["id"] for x in MK.B.PF_PENDING_DEFAULT["items"]][-2:] == ["PF192-P05", "PF192-P06"]
    ids = [x["id"] for x in MK.new_fixture_ids()]
    assert len(set(ids)) == len(ids) and all(any(i.startswith(f"FX{v}-") for i in ids) for v in (171, 180, 181))
