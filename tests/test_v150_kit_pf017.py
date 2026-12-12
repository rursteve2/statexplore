"""Permanent Fixtures v0.17.0 builder (tools/make_permanent_fixtures.py): id map, pinned sources, byte-identical carry
of v0.16.0, complete manifests, deterministic ZIP, runner unit tests. Light: no Qt, no application R.

The v0.16.0 parent is looked up in SX_PF016 (folder or ZIP) or the kit scratch folder; without it the parent-bound
checks are skipped with that reason (the synthetic determinism and pin checks still run)."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
TOOLS = REPO / "tools"
DATA = TOOLS / "pf017"
FIXTURES = REPO / "tests" / "fixtures" / "v150"
PARENT_CANDIDATES = [os.environ.get("SX_PF016", ""), "E:/sx_v150_work/pf/StatExplore_Permanent_Fixtures_v0.16.0"]


def _load_builder():
    spec = importlib.util.spec_from_file_location("make_permanent_fixtures", TOOLS / "make_permanent_fixtures.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


mpf = _load_builder()
SPEC = json.loads((DATA / "cases.json").read_text(encoding="utf-8"))


def _parent():
    for c in PARENT_CANDIDATES:
        if c and Path(c).exists():
            return Path(c)
    return None


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    parent = _parent()
    if parent is None:
        pytest.skip("v0.16.0 parent library not available (set SX_PF016 to its folder or ZIP)")
    out = tmp_path_factory.mktemp("pf017")
    info = mpf.build(parent, FIXTURES, out)
    return parent, out, info


def test_PF017_id_map_unique_contiguous_and_after_v016():
    ids = [c["pf"] for c in SPEC["cases"]]
    assert len(ids) == len(set(ids))
    main = [c for c in SPEC["cases"] if not c.get("subcase_of")]
    assert [c["num"] for c in main] == list(range(86, 105))
    assert all(c["pf"] == f"PF{c['num']:03d}" for c in main)
    for c in SPEC["cases"]:
        if c.get("subcase_of"):                         # lower-case letter: never a B / C correction suffix
            assert re.fullmatch(r"PF\d{3}-[a-z]", c["pf"]) and c["pf"].startswith(c["subcase_of"])
        assert c["folder"].startswith(SPEC["family"] + "/" + c["pf"] + "_")
        assert c["steps"] or c.get("not_run_reason")
        assert set(c["steps"]) <= set(SPEC["steps"])
    provisional = [c["provisional"] for c in SPEC["cases"]]
    assert len(provisional) == len(set(provisional))


def test_PF017_ids_do_not_collide_with_v016():
    parent = _parent()
    if parent is None:
        pytest.skip("v0.16.0 parent library not available (set SX_PF016 to its folder or ZIP)")
    files = mpf.load_parent(parent, SPEC["parent_zip_sha256"])
    pat = re.compile(rb"PF[-_ ]?0?(8[6-9]|9\d|10[0-4])(?!\d)")
    hits = []
    for name, data in files.items():
        if pat.search(name.encode()):
            hits.append(name)
        if not name.endswith((".zip", ".rds", ".png", ".pdf", ".xlsx")) and pat.search(data):
            hits.append(name)
    assert hits == []
    assert not any(n.startswith(SPEC["family"] + "/") for n in files)


def test_PF017_sources_match_pin_and_every_file_is_mapped():
    src = mpf.load_sources(FIXTURES, REPO, SPEC)
    mpf.check_pins(src, DATA / "source_inputs.sha256")      # raises when tests/fixtures/v150 changed since the pin
    placed = mpf.place_sources(src, SPEC)
    assert len(placed) == len(src)
    assert all(k.startswith(SPEC["family"] + "/") for k in placed)


def test_PF017_consuming_test_nodes_exist():
    nodes = json.loads((DATA / "test_nodes.json").read_text(encoding="utf-8"))
    assert set(nodes) == {c["pf"] for c in SPEC["cases"]}
    for pf, ids in nodes.items():
        for node in ids:
            fname, func = node.split("::", 1)
            text = (REPO / fname).read_text(encoding="utf-8")
            assert f"def {func.split('::')[-1]}(" in text, node


def test_PF017_v016_carried_byte_identical_and_manifest_complete(built):
    parent, out, info = built
    tree = out / mpf.ROOT_NAME
    pfiles = mpf.load_parent(parent, SPEC["parent_zip_sha256"])
    for rel, data in pfiles.items():
        assert (tree / rel).read_bytes() == data, rel
    rows = [ln.split("  ", 1) for ln in (tree / mpf.MANIFEST).read_text(encoding="utf-8").splitlines() if ln.strip()]
    listed = {n for _, n in rows}
    present = {p.relative_to(tree).as_posix() for p in tree.rglob("*") if p.is_file()}
    assert listed == present - {mpf.MANIFEST}
    assert [n for _, n in rows] == sorted(listed)
    for digest, n in rows:
        assert hashlib.sha256((tree / n).read_bytes()).hexdigest() == digest
    assert info["parent"] == len(pfiles) and info["new"] == len(present) - len(pfiles)
    r = subprocess.run([sys.executable, "-I", str(tree / mpf.VERIFY)], capture_output=True, text=True, check=False)
    assert r.returncode == 0 and r.stdout.startswith("PASS"), r.stdout + r.stderr
    fam = tree / SPEC["family"]
    frows = [ln.split("  ", 1) for ln in (fam / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert {n for _, n in frows} == {p.relative_to(fam).as_posix() for p in fam.rglob("*") if p.is_file()} - {"SHA256SUMS.txt"}


def test_PF017_zip_matches_tree_sidecar_and_pinned_sha(built):
    _, out, info = built
    z = out / f"{mpf.ROOT_NAME}.zip"
    raw = z.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == info["sha256"]
    side = (out / f"{mpf.ROOT_NAME}.zip.sha256").read_text(encoding="utf-8")
    assert side == f"{info['sha256']}  {z.name}\n"
    with zipfile.ZipFile(z) as zz:
        names = zz.namelist()
        assert names == sorted(names) and all(n.startswith(mpf.ROOT_NAME + "/") for n in names)
        assert {i.date_time for i in zz.infolist()} == {mpf.ZIP_TIME}
    pinned = DATA / "expected_zip.sha256"
    if pinned.is_file():                                  # reproduction of the published v0.17.0 ZIP
        assert pinned.read_text(encoding="utf-8").split()[0] == info["sha256"]


def test_PF017_new_files_have_no_private_paths(built):
    parent, out, _ = built
    pfiles = mpf.load_parent(parent, SPEC["parent_zip_sha256"])
    tree = out / mpf.ROOT_NAME
    pats = [rb"(?i)[a-z]:[\\/]+users[\\/]", rb"/home/[a-z]", rb"(?i)/mnt/c/users"]
    for var in ("USERNAME", "USER", "COMPUTERNAME"):
        v = os.environ.get(var, "")
        if len(v) >= 4:
            pats.append(re.escape(v.encode()))
    for p in tree.rglob("*"):
        rel = p.relative_to(tree).as_posix()
        if p.is_file() and rel not in pfiles:
            data = p.read_bytes()
            for pat in pats:
                assert not re.search(pat, data), (rel, pat)


def _synthetic(tmp: Path, extra: bytes = b"") -> tuple[Path, Path, Path, Path]:
    parent = tmp / "parent"
    (parent / "A").mkdir(parents=True)
    (parent / "A" / "a.csv").write_bytes(b"x\n1\n")
    (parent / "README.md").write_bytes(b"parent\n")
    (parent / "SHA256SUMS_v0160.txt").write_bytes(mpf.manifest_text({"A/a.csv": b"x\n1\n", "README.md": b"parent\n"}))
    repo = tmp / "repo"
    fx = repo / "tests" / "fixtures" / "v150"
    (fx / "V15-PF01").mkdir(parents=True)
    (fx / "V15-PF01" / "expected.json").write_bytes(b'{"k": 1}\n' + extra)
    (repo / "tests" / "helper.py").write_bytes(b"x = 1\n")
    data = tmp / "data"
    (data / "runner").mkdir(parents=True)
    for name in ("run_fixtures_v0170.py", "test_runner_v0170.py", "README.md"):
        (data / "runner" / name).write_bytes((DATA / "runner" / name).read_bytes())
    case = dict(SPEC["cases"][0], steps=[], not_run_reason="synthetic")
    spec = {"family": "PF086_104", "release_date": "2026-12-12", "parent_zip_sha256": None,
            "layout": [["V15-PF01", "PF086_104/PF086_V15-PF01"]],
            "supplements": [["tests/helper.py", "PF086_104/supplement/tests/helper.py"]],
            "parent_reuse": [], "cases": [case], "steps": {}}
    (data / "cases.json").write_bytes(json.dumps(spec).encode())
    (data / "test_nodes.json").write_bytes(b'{"PF086": []}')
    src = mpf.load_sources(fx, repo, spec)
    (data / "source_inputs.sha256").write_bytes("".join(f"{mpf.sha(src[k])}  {k}\n" for k in sorted(src)).encode())
    return parent, fx, data, repo


def test_PF017_builder_deterministic_on_synthetic_input(tmp_path):
    parent, fx, data, repo = _synthetic(tmp_path)
    a = mpf.build(parent, fx, tmp_path / "out1", data, repo)
    b = mpf.build(parent, fx, tmp_path / "out2", data, repo)
    assert a["sha256"] == b["sha256"] and a["files"] == b["files"] == 3 + 13 + 4     # parent + family + root additions
    with pytest.raises(SystemExit):                       # an existing output is never silently overwritten
        mpf.build(parent, fx, tmp_path / "out1", data, repo)
    (fx / "V15-PF01" / "expected.json").write_bytes(b'{"k": 2}\n')
    with pytest.raises(SystemExit, match="changed since"):  # a changed source needs a new library version
        mpf.build(parent, fx, tmp_path / "out3", data, repo)


def test_PF017_builder_rejects_tampered_parent_and_unmapped_source(tmp_path):
    parent, fx, data, repo = _synthetic(tmp_path)
    (parent / "A" / "a.csv").write_bytes(b"x\n2\n")
    with pytest.raises(SystemExit, match="checksum"):
        mpf.build(parent, fx, tmp_path / "o1", data, repo)
    parent, fx, data, repo = _synthetic(tmp_path / "second")
    (fx / "stray.txt").write_bytes(b"stray")
    with pytest.raises(SystemExit):
        mpf.build(parent, fx, tmp_path / "o2", data, repo, check_pin=False)


def test_PF017_runner_unit_tests():
    r = subprocess.run([sys.executable, "-B", str(DATA / "runner" / "test_runner_v0170.py")], capture_output=True,
                       text=True, check=False, cwd=str(DATA / "runner"))
    assert r.returncode == 0, r.stdout + r.stderr
    assert re.search(r"Ran \d+ tests", r.stderr) and "OK" in r.stderr
