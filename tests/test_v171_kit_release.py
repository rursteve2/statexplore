"""v1.7.1 KIT: tools/release/mk_release_v171.py, the assembler of the PRIVATE v1.7.1 delivery (the unchanged mk_release_v170.py
code with the v1.7.1 data). Synthetic stand-ins only, as in tests/test_v170_kit_release.py, whose cases are repeated here on the new
tool; new: the private-delivery statement is required and written, no publication code, four pending PF bindings."""
from __future__ import annotations

import csv
import hashlib
import importlib.util
import io
import json
import re
import sqlite3
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
REL = ROOT / "tools" / "release"


def _load(name: str):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, REL / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


MK = _load("mk_release_v171")
sha = lambda b: hashlib.sha256(b).hexdigest()  # noqa: E731
COMMIT = "0123456789abcdef0123456789abcdef01234567"
V = "1.7.1"
TOKEN = "Qxzvw7k"
EMAIL = "synth.person@example.invalid"
NAME = "Synthia Fixtureperson"
FIXED = (2026, 1, 1, 0, 0, 0)
V170_LOCK = json.loads((ROOT / "r" / "packages_v170_additions.lock.json").read_text(encoding="utf-8"))


def zbytes(members: dict, comment: bytes = b"") -> bytes:
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for n, d in members.items():
            zi = zipfile.ZipInfo(n, date_time=FIXED)
            zi.create_system, zi.external_attr = 3, 0o100644 << 16
            z.writestr(zi, d, compress_type=zipfile.ZIP_DEFLATED)
        z.comment = comment
    return b.getvalue()


def sqlite_bytes(tmp: Path, blob: bytes) -> bytes:
    p = tmp / "proj.sxp"
    con = sqlite3.connect(p)
    con.execute("create table project (k text, v blob)")
    con.execute("insert into project values (?, ?)", ("dataset", blob))
    con.commit(); con.close()
    data = p.read_bytes(); p.unlink()
    return data


def portable(build=None, drop=None, lic=None, base_in_r_library=False) -> bytes:
    pk = {"MASS": ("7.3-65", "GPL-2 | GPL-3"), "GLMMadaptive": ("0.9-9", "GPL (>= 3)")}
    for p, ver in V170_LOCK["packages"].items():
        pk[p] = (ver, V170_LOCK["license"][p])
    if lic:
        pk[lic[0]] = (pk[lic[0]][0], lic[1])
    if drop:
        pk.pop(drop)
    b = {"schema": 1, "version": V, "candidate": None, "commit": COMMIT, "clean": True, "python": "3.11.1",
         "packages": {"pandas": "3.1.1", "numpy": "2.4.6", "PySide6": "6.12.0"}}
    b.update(build or {})
    m = {"StatExplore/StatExplore.exe": b"MZ synthetic exe", "StatExplore/_internal/python311.dll": b"MZ dll",
         "StatExplore/_internal/statexplore/_build.json": json.dumps(b).encode(),
         "StatExplore/THIRD-PARTY-NOTICES.md": (ROOT / "THIRD-PARTY-NOTICES.md").read_bytes(),
         "StatExplore/rlib/packages.lock.json": json.dumps({"R": "R version 4.6.2", "packages": {k: v[0] for k, v in pk.items()}}).encode()}
    for p, (ver, li) in pk.items():
        lib = "R/library" if base_in_r_library and p == "MASS" else "rlib"      # freeze successor: R's own library
        m[f"StatExplore/{lib}/{p}/DESCRIPTION"] = f"Package: {p}\nVersion: {ver}\nLicense: {li}\n".encode()
    return zbytes(m)


def make(tmp: Path, plant_kit: bytes | None = None, port: bytes | None = None, src_comment: bytes = COMMIT.encode()) -> dict:
    tmp.mkdir(parents=True, exist_ok=True)
    files = {
        "portable": (f"StatExplore-{V}-portable.zip", port or portable()),
        "source": (f"statexplore-{V}-source.zip", zbytes({f"statexplore-{V}/README.md": b"synthetic"}, src_comment)),
        "kit": (f"StatExplore-{V}-Acceptance-Kit.zip", zbytes({"kit/README.md": b"kit", **({"kit/nested.zip": plant_kit} if plant_kit else {})})),
        "ata_kit": (f"StatExplore-{V}-ATA-Pilot-Kit.zip", zbytes({"ata/README.txt": b"ata"})),
        "runner": (f"StatExplore-{V}-Qualification-Runner.zip", zbytes({"runner/README.md": b"runner"})),
        "owner_bundle": ("SX171OB.zip", zbytes({"SX171OB/README.md": b"owner bundle"})),
    }
    inputs = {}
    for k, (n, d) in files.items():
        (tmp / n).write_bytes(d)
        inputs[k] = {"path": str(tmp / n), "sha256": sha(d)}
    qm = tmp / "QUALIFIED_SHA256SUMS.txt"
    qm.write_text("".join(f"{sha(d)}  {n}\n" for n, d in files.values()), encoding="utf-8")
    ev = tmp / "evidence"; (ev / "q1").mkdir(parents=True, exist_ok=True)
    (ev / "q1" / "summary.json").write_text('{"ok": true}', encoding="utf-8")
    rec = tmp / "record.md"; rec.write_text("see evidence/q1/summary.json\n", encoding="utf-8")
    ident = tmp / "identity.json"
    ident.write_text(json.dumps({"allowed_folders": [TOKEN], "emails": [EMAIL], "names": [NAME], "computers": ["SYNTH-PC42"]}), encoding="utf-8")
    base = tmp / "base.lock.json"; base.write_text(json.dumps({"packages": {"MASS": "7.3-65"}}), encoding="utf-8")
    v160 = tmp / "v160.lock.json"; v160.write_text(json.dumps({"packages": {"GLMMadaptive": "0.9-9"}}), encoding="utf-8")
    spec = {"version": V, "delivery": "PRIVATE_CANDIDATE", "commit": COMMIT, "epoch": "2026-01-01", "qualified_manifest": {"path": str(qm), "sha256": sha(qm.read_bytes())},
            "inputs": inputs, "evidence_dir": str(ev), "records": [str(rec)], "identity_file": str(ident),
            "r_locks": [str(base), str(v160), str(ROOT / "r" / "packages_v170_additions.lock.json")]}
    return spec


def write_spec(tmp: Path, spec: dict) -> Path:
    p = tmp / "spec.json"
    p.write_text(json.dumps(spec), encoding="utf-8")
    return p


def run(tmp: Path, spec: dict, out="out", check=False):
    sp = write_spec(tmp, spec)
    o = tmp / out
    args = ["--spec", str(sp)] + (["--check"] if check else ["--out", str(o)])
    return MK.main(args), o


def refused(tmp, spec, capsys, text):
    rc, o = run(tmp, spec)
    msg = capsys.readouterr().out
    assert rc == 1 and "REFUSED" in msg and text in msg, msg
    assert not o.exists()
    return msg


def tree(o: Path) -> dict:
    return {p.relative_to(o).as_posix(): p.read_bytes() for p in sorted(o.rglob("*")) if p.is_file()}


# ---- green path --------------------------------------------------------------------------------------------------
def test_REL171_assemble_manifests_dependencies_pf_and_determinism(tmp_path):
    spec = make(tmp_path / "in")
    rc, o = run(tmp_path, spec, "o1")
    assert rc == 0
    assets = o / "assets"
    names = {p.name for p in assets.iterdir()}
    assert names == {f"StatExplore-{V}-portable.zip", f"statexplore-{V}-source.zip", f"StatExplore-{V}-Acceptance-Kit.zip",
                     f"StatExplore-{V}-ATA-Pilot-Kit.zip", f"StatExplore-{V}-Qualification-Runner.zip", "SX171OB.zip",
                     f"StatExplore-{V}-Evidence.zip", "SHA256SUMS.txt"}
    sums = dict(ln.split("  ")[::-1] for ln in (assets / "SHA256SUMS.txt").read_text().splitlines())
    for k, e in spec["inputs"].items():                                  # byte-for-byte copies
        n = Path(e["path"]).name
        assert sha((assets / n).read_bytes()) == e["sha256"] == sums[n]
    for n, h in sums.items():
        assert sha((assets / n).read_bytes()) == h
    with zipfile.ZipFile(assets / f"StatExplore-{V}-Evidence.zip") as z:
        assert f"StatExplore-{V}-Evidence/q1/summary.json" in z.namelist()
    led = o / "ledgers"
    dep = list(csv.DictReader((led / "DEPENDENCIES_LICENSES.csv").open(encoding="utf-8")))
    got = {r["package"]: (r["version"], r["license"]) for r in dep if r["ecosystem"] == "R"}
    for p in ("lavaan", "semTools", "pbivnorm", "quadprog"):
        assert got[p] == (V170_LOCK["packages"][p], V170_LOCK["license"][p])
    assert got["lavaan"][0] == "0.7-4"
    assert {r["package"] for r in dep if r["ecosystem"] == "Python"} >= {"python", "pandas", "PySide6"}
    exe = list(csv.DictReader((led / "EXECUTABLE_MANIFEST.csv").open(encoding="utf-8")))
    assert {r["member"] for r in exe} == {"StatExplore/StatExplore.exe", "StatExplore/_internal/python311.dll"}
    assert json.loads((led / "RUNTIME_MANIFEST.json").read_text())["build_json"]["commit"] == COMMIT
    pf = json.loads((led / "PF_PRESERVED.json").read_text())
    assert {n: r["sha256"] for n, r in pf.items()} == MK.B.PF_PRESERVED
    pend = json.loads((led / "PF_v0.19.2_PENDING.json").read_text())
    assert pend["status"] == "PENDING" and pend["archive"] is None and all(i["status"] == "PENDING" for i in pend["items"])
    fx = [r["id"] for r in csv.DictReader((led / "NEW_FIXTURES_v1.7.1.csv").open(encoding="utf-8"))]
    assert fx and "FX170-continuous" in fx and not set(fx) & {i["id"] for i in pend["items"]}
    assert json.loads((led / "PRIVACY_GATE_V171_REPORT.json").read_text())["verdict"] == "PASS"
    assert {i["id"] for i in pend["items"]} == {"PF192-P01", "PF192-P02", "PF192-P03", "PF192-P04"}
    assert all(re.fullmatch(r"FX17[01]-[a-z0-9_]+", i) for i in fx)
    for ln in (o / "LEDGERS_SHA256SUMS.txt").read_text().splitlines():
        h, n = ln.split("  ")
        assert sha((o / n).read_bytes()) == h
    man = (o / "RELEASE_MANIFEST.json").read_text()
    m = json.loads(man)
    assert m["delivery"] == "PRIVATE_CANDIDATE" and m["published"] is False and m["owner_checks"]["G4_offline"] == "OWNER_DEFERRED"
    note = (o / "PRIVATE_DELIVERY.txt").read_text()
    assert "Not published" in note and "separate owner authorization" in note
    assert str(tmp_path) not in man and TOKEN not in man and EMAIL not in man   # no input path / identity written
    rc2, o2 = run(tmp_path, spec, "o2")
    assert rc2 == 0 and tree(o) == tree(o2)                              # deterministic


def test_REL171_check_mode_writes_nothing_and_existing_output_refused(tmp_path, capsys):
    spec = make(tmp_path / "in")
    before = set(tmp_path.rglob("*"))
    rc, o = run(tmp_path, spec, check=True)
    assert rc == 0 and "CHECK OK" in capsys.readouterr().out
    assert set(tmp_path.rglob("*")) - before == {tmp_path / "spec.json"}
    (tmp_path / "out").mkdir()
    (tmp_path / "out" / "keep.txt").write_text("previous")
    rc, o = run(tmp_path, spec)
    assert rc == 1 and "output folder exists" in capsys.readouterr().out
    assert (o / "keep.txt").read_text() == "previous"                    # never written over


def test_REL171_input_and_manifest_refusals(tmp_path, capsys):
    spec = make(tmp_path / "in")
    s = json.loads(json.dumps(spec)); s["inputs"]["kit"]["sha256"] = "0" * 64
    refused(tmp_path, s, capsys, "SHA-256 differs from the spec")
    s = json.loads(json.dumps(spec)); s["qualified_manifest"]["sha256"] = "1" * 64
    refused(tmp_path, s, capsys, "qualified manifest")
    s = json.loads(json.dumps(spec)); s["version"] = "1.7.0"
    refused(tmp_path, s, capsys, "assembles 1.7.1 only")
    s = json.loads(json.dumps(spec)); s["inputs"]["owner_bundle"]["name"] = "bundle.zip"
    refused(tmp_path, s, capsys, "SX171OB")
    s = json.loads(json.dumps(spec)); s["inputs"]["pf0192"] = s["inputs"]["kit"]
    refused(tmp_path, s, capsys, "not allowed")


@pytest.mark.parametrize("kw,text", [
    ({"port": "drop_lavaan"}, "lavaan (packages_v170_additions.lock.json) is not in the portable rlib"),
    ({"port": "drop_lavaan", "no_v170_lock": True}, "required v1.7.0 package lavaan"),   # required even without the lock
    ({"port": "lic_semTools"}, "semTools license differs from packages_v170_additions.lock.json"),
    ({"port": "lic_semTools", "no_v170_lock": True}, "semTools version / license"),
    ({"port": "wrong_version"}, "_build.json is not the clean build"),
    ({"src_comment": b"other"}, "archive comment"),
])
def test_REL171_portable_dependency_and_source_refusals(tmp_path, capsys, kw, text):
    p = kw.get("port")
    port = {"drop_lavaan": lambda: portable(drop="lavaan"), "lic_semTools": lambda: portable(lic=("semTools", "MIT")),
            "wrong_version": lambda: portable(build={"version": "1.7.0"}), None: lambda: None}[p]()
    spec = make(tmp_path / "in", port=port, src_comment=kw.get("src_comment", COMMIT.encode()))
    if kw.get("no_v170_lock"):
        spec["r_locks"] = spec["r_locks"][:2]
    refused(tmp_path, spec, capsys, text)


def test_REL171_pf_preserved_and_pending_ids(tmp_path, capsys):
    assert MK.B.pf_pins_committed() == MK.B.PF_PRESERVED                    # both pin sources agree
    spec = make(tmp_path / "in")
    fake = tmp_path / "in" / "StatExplore_Permanent_Fixtures_v0.19.1.public-1.zip"
    fake.write_bytes(zbytes({"PF/x.txt": b"rebuilt"}))
    s = json.loads(json.dumps(spec)); s["pf"] = {"v0.19.1": {"public": {"path": str(fake), "sha256": sha(fake.read_bytes())}}}
    refused(tmp_path, s, capsys, "replacement is refused")
    s = json.loads(json.dumps(spec)); s["pf"] = {"v0.19.2": {"public": {"path": str(fake), "sha256": sha(fake.read_bytes())}}}
    refused(tmp_path, s, capsys, "PENDING")
    for items, text in (([{"id": "PF192-P01"}, {"id": "PF192-P01"}], "id collision"),
                        ([{"id": "FX170-continuous"}], "not PF192-P##"),
                        ([{"id": "PF130"}], "not PF192-P##"), ([], "no tracked item")):
        s = json.loads(json.dumps(spec)); s["pf_pending"] = {"version": "0.19.2", "items": items}
        refused(tmp_path, s, capsys, text)
    with pytest.raises(MK.Refusal, match="id collision"):                # a fixture id reused as a fixture id
        MK.B.check_ids({"version": "0.19.2", "items": [{"id": "PF192-P01"}]}, [{"id": "FX170-a"}, {"id": "FX170-a"}], set())


# ---- privacy gate descends -----------------------------------------------------------------------------------------
def _cats():
    c = MK.B.HG.categories("Synth-Host9", "Synthuser", "C:\\Users\\Synthuser", {"emails": [EMAIL]})
    c["NAME"] = [MK.B.HG._forms(MK.B.HG._ci(NAME))]
    return c


def test_REL171_gate_descends_nested_zip_and_sxp_red_control_without_descent(tmp_path):
    deep = zbytes({"lvl2.zip": zbytes({"notes/log.txt": b"opened C:\\Users\\plantedperson\\Desktop\\x.csv"})})
    proj = sqlite_bytes(tmp_path, zbytes({"data.txt": NAME.encode() + b" " + EMAIL.encode()}))
    for label, data, want in (("kit.zip", zbytes({"a/lvl1.zip": deep}), {"USER_PATH_ANY"}),
                              ("proj.zip", zbytes({"p/Test.sxp": proj}), {"NAME", "EMAIL"})):
        on = MK.B.descending_gate([(label, data)], _cats(), [])
        assert on["verdict"] == "FAIL" and {h["category"] for h in on["hits"]} == want, on["hits"]
        off = MK.B.descending_gate([(label, data)], _cats(), [], descend=False)
        assert off["verdict"] == "PASS", off["hits"]                     # red control: no descent -> missed
    assert MK.B.descending_gate([("ok", b"C:\\Users\\Public\\x and /home/<user>/y")], _cats(), [])["verdict"] == "PASS"
    allow = [("USER_PATH_ANY", "kit.zip!a/lvl1.zip!lvl2.zip!notes/log.txt", "plantedperson")]   # freeze: exact member + value
    assert MK.B.descending_gate([("kit.zip", zbytes({"a/lvl1.zip": deep}))], _cats(), allow)["verdict"] == "PASS"
    assert MK.B.descending_gate([("x", b"clean")], _cats(), allow)["verdict"] == "FAIL"     # unused allow line fails
    MK.B.self_test()


def test_REL171_assembly_refused_on_planted_identifier_in_nested_kit_zip(tmp_path, capsys):
    plant = zbytes({"inner/deeper.zip": zbytes({"r.txt": b"maintainer " + EMAIL.encode()})})
    msg = refused(tmp_path, make(tmp_path / "in", plant_kit=plant), capsys, "privacy gate")
    assert "EMAIL" in msg and EMAIL not in msg and "Acceptance-Kit" in msg
    plant = zbytes({"w.txt": b"x C:\\Users\\someowner\\Documents"})
    msg = refused(tmp_path, make(tmp_path / "in2", plant_kit=plant), capsys, "USER_PATH_ANY")


def test_REL171_base_packages_in_the_bundled_r_library_are_found(tmp_path, capsys):
    """Freeze fix (first real portable, build 3d2316f9): base / recommended packages of the historical lock (MASS here)
    live in R/library, not rlib; the assembler reads both. Red on the pre-fix tool ('MASS ... is not in the portable rlib')."""
    rc, _o = run(tmp_path / "a", make(tmp_path / "a", port=portable(base_in_r_library=True)), check=True)
    assert rc == 0, capsys.readouterr().out
    refused(tmp_path / "b", make(tmp_path / "b", port=portable(base_in_r_library=True, drop="MASS")), capsys, "MASS")



# ---- private delivery --------------------------------------------------------------------------------------------------
def test_REL171_needs_the_private_delivery_statement(tmp_path, capsys):
    for bad in (None, "PUBLIC", "RELEASE"):
        s = make(tmp_path / "in"); s["delivery"] = bad
        refused(tmp_path, s, capsys, "no publication authorization")


def test_REL171_tool_has_no_publication_code_and_leaves_the_v170_tool_unchanged():
    src = (REL / "mk_release_v171.py").read_text(encoding="utf-8")
    code = src.split('"""', 2)[2]
    for word in ("subprocess", "urllib", "requests", "socket", "http", "os.system", '"gh"', "git push", "git tag"):
        assert word not in code, word
    old = _load("mk_release_v170")
    assert old is not MK.B and (old.VERSION, MK.B.VERSION) == ("1.7.0", "1.7.1")
    assert old.OWNER_BUNDLE_NAME.fullmatch("SX170OB.zip") and not old.OWNER_BUNDLE_NAME.fullmatch("SX171OB.zip")
    assert MK.B.REQUIRED_R_V170 == old.REQUIRED_R_V170 and MK.B.PF_PRESERVED == old.PF_PRESERVED and MK.B.ALLOWABLE == old.ALLOWABLE
