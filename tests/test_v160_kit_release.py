"""v1.6.0 workstream K deliverable 6: release asset builder with the identifier gate (OWN-160-01 / -13 / -14, protocol 11).

Synthetic stand-ins only (tools/release/release_synth.py): a synthetic third-party folder token and a synthetic e-mail
address in a synthetic identity file under tmp_path. Independent oracles: zipfile / hashlib re-reads of the outputs,
never the builder's own ledgers alone.
"""
from __future__ import annotations

import hashlib
import importlib.util
import io
import json
import re
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
REL = ROOT / "tools" / "release"


def _load(name: str):
    if str(REL) not in sys.path:
        sys.path.insert(0, str(REL))
    spec = importlib.util.spec_from_file_location(name, REL / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


MK = _load("mk_release_v160")
RS = _load("release_synth")
sha = lambda b: hashlib.sha256(b).hexdigest()  # noqa: E731


def _run(tmp_path, out="out", *extra, plant=None, inputs=None):
    p = inputs or RS.make_inputs(tmp_path / "in", plant=plant)
    rc = MK.main(RS.argv(p, tmp_path / out, *extra))
    return rc, p, tmp_path / out


def _refused(out: Path):
    assert not (out / "assets").exists() and not (out / "RELEASE_MANIFEST.json").exists()
    assert not (out / ".staging").exists()
    assert not list(out.rglob("SHA256SUMS.txt"))


def _walk(data: bytes, where: str = ""):
    yield where, data
    if data[:4] == b"PK\x03\x04":
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            for i in z.infolist():
                if not i.is_dir():
                    yield from _walk(z.read(i), f"{where}!{i.filename}")


# ---- determinism ------------------------------------------------------------------------------------------------------
def test_K06_determinism_byte_identical_rebuild(tmp_path):
    p = RS.make_inputs(tmp_path / "in")
    assert MK.main(RS.argv(p, tmp_path / "a")) == 0
    assert MK.main(RS.argv(p, tmp_path / "b")) == 0
    a, b = RS.tree_bytes(tmp_path / "a"), RS.tree_bytes(tmp_path / "b")
    assert a == b and len([k for k in a if k.startswith("assets/")]) == 16      # 15 assets + SHA256SUMS
    assert not any("mkrel_" in k or k.startswith(".staging") for k in a)


def test_K06_fixed_timestamps_attributes_and_inner_manifest(tmp_path):
    p = RS.make_inputs(tmp_path / "in")
    runner_dir = tmp_path / "in" / "runner_folder"
    (runner_dir / "Results").mkdir(parents=True)
    (runner_dir / "Results" / "skip.txt").write_bytes(b"x")
    (runner_dir / "run.py").write_bytes(b"print(1)\n")
    (runner_dir / "lib" / "b.py").parent.mkdir()
    (runner_dir / "lib" / "b.py").write_bytes(b"y = 2\n")
    p["runner"] = runner_dir
    # the qualified manifest pins the runner ZIP: a rebuilt folder with other bytes is refused
    assert MK.main(RS.argv(p, tmp_path / "pinned", "--epoch", "2026-03-04T05:06:08")) == 1
    _refused(tmp_path / "pinned")
    p["qualified"].write_text("".join(ln + "\n" for ln in p["qualified"].read_text().splitlines()
                                      if "Qualification-Runner" not in ln))
    assert MK.main(RS.argv(p, tmp_path / "o", "--epoch", "2026-03-04T05:06:08")) == 0
    A = tmp_path / "o" / "assets"
    for n in ("StatExplore-1.6.0-Evidence.zip", "StatExplore-1.6.0-Qualification-Runner.zip"):
        with zipfile.ZipFile(A / n) as z:
            infos = z.infolist()
            assert [i.filename for i in infos] == sorted(i.filename for i in infos)
            for i in infos:
                assert i.date_time == (2026, 3, 4, 5, 6, 8)
                assert (i.create_system, i.external_attr, i.extra, i.comment) == (3, 0o100644 << 16, b"", b"")
                assert i.compress_type == (zipfile.ZIP_STORED if i.filename.endswith(".zip") else zipfile.ZIP_DEFLATED)
            assert z.comment == b""
    with zipfile.ZipFile(A / "StatExplore-1.6.0-Qualification-Runner.zip") as z:
        assert z.namelist() == ["StatExplore-1.6.0-Qualification-Runner/lib/b.py",
                                "StatExplore-1.6.0-Qualification-Runner/run.py"]
    with zipfile.ZipFile(A / "StatExplore-1.6.0-Evidence.zip") as z:
        root = "StatExplore-1.6.0-Evidence/"
        inner = z.read(root + "SHA256SUMS_EVIDENCE.txt").decode()
        want = {f.relative_to(p["evidence"]).as_posix(): sha(f.read_bytes())
                for f in p["evidence"].rglob("*") if f.is_file()}
        got = dict(reversed(ln.split("  ", 1)) for ln in inner.splitlines())
        assert got == want
        for rel, h in want.items():
            assert sha(z.read(root + rel)) == h
    man = json.loads((tmp_path / "o" / "RELEASE_MANIFEST.json").read_text())
    src = {r["asset"]: r["source"] for r in man["assets"]}
    assert src["StatExplore-1.6.0-Qualification-Runner.zip"] == "built-deterministic"


# ---- copied bytes, ZIP comment, hash mismatch ------------------------------------------------------------------------
def test_K06_copied_assets_byte_identical_zip_comment_kept(tmp_path):
    rc, p, out = _run(tmp_path)
    assert rc == 0
    A = out / "assets"
    for k in ("portable", "source", "kit", "ata_kit", "runner"):
        assert (A / p[k].name).read_bytes() == p[k].read_bytes()
    with zipfile.ZipFile(A / "statexplore-1.6.0-source.zip") as z:
        assert z.comment == RS.COMMIT.encode()
    for n in RS.DERIVATIVES:
        assert (A / n).read_bytes() == (p["derivatives"] / n).read_bytes()
    man = json.loads((out / "RELEASE_MANIFEST.json").read_text())
    classes = {r["asset"]: r["source"] for r in man["assets"]}
    assert sorted(set(classes.values())) == ["built-deterministic", "copied-qualified", "derivative"]
    assert sorted(n for n, c in classes.items() if c == "copied-qualified") == sorted(
        p[k].name for k in ("portable", "source", "kit", "ata_kit", "runner"))
    assert sorted(n for n, c in classes.items() if c == "derivative") == sorted(RS.DERIVATIVES)


def test_K06_refuses_hash_mismatch_of_a_qualified_asset(tmp_path, capsys):
    p = RS.make_inputs(tmp_path / "in")
    data = bytearray(p["kit"].read_bytes())
    data[-30] ^= 1                                  # one bit changed after qualification
    p["kit"].write_bytes(bytes(data))
    rc = MK.main(RS.argv(p, tmp_path / "o"))
    assert rc == 1 and "Acceptance-Kit.zip: SHA-256 differs" in capsys.readouterr().out
    _refused(tmp_path / "o")


def test_K06_refuses_source_zip_without_commit_comment_and_unlisted_input(tmp_path, capsys):
    p = RS.make_inputs(tmp_path / "in")
    p["source"].write_bytes(RS.zbytes({"statexplore-1.6.0/a.py": b"x"}, comment=b"other"))
    sums = p["qualified"].read_text().splitlines()
    sums = [ln for ln in sums if not ln.endswith(p["source"].name)] + [f"{sha(p['source'].read_bytes())}  {p['source'].name}"]
    p["qualified"].write_text("\n".join(sums) + "\n")
    assert MK.main(RS.argv(p, tmp_path / "o")) == 1
    assert "comment is not the build commit" in capsys.readouterr().out
    _refused(tmp_path / "o")
    p["qualified"].write_text("\n".join(ln for ln in sums if "ATA-Pilot" not in ln) + "\n")
    assert MK.main(RS.argv(p, tmp_path / "o2")) == 1
    assert "not in the qualified manifest" in capsys.readouterr().out


def test_K06_refuses_derivative_pin_mismatch(tmp_path, capsys):
    p = RS.make_inputs(tmp_path / "in")
    doc = p["doc"].read_text()
    first = re.search(r"`([0-9a-f]{64})`", doc).group(1)
    p["doc"].write_text(doc.replace(first, "0" * 64))             # the md table disagrees with the pins
    assert MK.main(RS.argv(p, tmp_path / "o")) == 1
    assert "table and the committed SUMS differ" in capsys.readouterr().out
    p = RS.make_inputs(tmp_path / "in2")
    f = p["derivatives"] / RS.DERIVATIVES[3]
    f.write_bytes(f.read_bytes() + b"\0")
    assert MK.main(RS.argv(p, tmp_path / "o2")) == 1
    assert "differs from the pinned hash" in capsys.readouterr().out
    _refused(tmp_path / "o2")


# ---- identifier gate -------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("plant", ["nested_zip", "sqlite"])
def test_K06_gate_refuses_planted_synthetic_identifier(tmp_path, capsys, plant):
    rc, p, out = _run(tmp_path, plant=plant)
    text = capsys.readouterr().out
    assert rc == 1 and "identifier gate exit 1" in text and "verdict FAIL" in text
    assert RS.TOKEN.lower() not in text.lower()
    _refused(out)
    rep = (out / "ledgers" / "IDENTIFIER_GATE_REPORT.json").read_text()
    assert RS.TOKEN.lower() not in rep.lower()                      # masked report
    hit_assets = {h["asset"] for h in json.loads(rep)["hits"]}
    assert hit_assets == {"StatExplore-1.6.0-ATA-Pilot-Kit.zip" if plant == "nested_zip"
                          else "StatExplore-1.6.0-Evidence.zip"}


def test_K06_gate_self_test_failure_refuses(tmp_path, capsys, monkeypatch):
    fake = tmp_path / "fake_gate.py"
    fake.write_text("import sys\nprint('self-test FAILED: x')\nsys.exit(1)\n")
    monkeypatch.setattr(MK, "GATE", fake)
    rc, _p, out = _run(tmp_path)
    assert rc == 1 and "self-test (positive control) failed" in capsys.readouterr().out
    _refused(out)


def test_K06_gate_clean_run_covers_exactly_the_published_set_without_residual(tmp_path):
    rc, p, out = _run(tmp_path)
    assert rc == 0
    rep = json.loads((out / "ledgers" / "IDENTIFIER_GATE_REPORT.json").read_text())
    published = sorted(x.name for x in (out / "assets").iterdir() if x.name != "SHA256SUMS.txt")
    assert rep["verdict"] == "PASS" and rep["declared_residual"] == [] and rep["hits"] == []
    assert sorted(a["asset"] for a in rep["per_asset"]) == published
    for a in rep["per_asset"]:
        assert a["sha256"] == sha((out / "assets" / a["asset"]).read_bytes())
    assert "StatExplore_Permanent_Fixtures_v0.18.0.zip" not in published           # private parent never published
    ident = p["identity"].read_bytes()
    for k, b in RS.tree_bytes(out).items():
        assert RS.TOKEN.encode() not in b and RS.EMAIL.encode() not in b and str(p["identity"]).encode() not in b
        assert ident not in b


def test_K06_opaque_parquet_decoded_and_scanned(tmp_path, capsys):
    pytest.importorskip("pyarrow")
    rc, p, out = _run(tmp_path, plant="parquet_token")
    text = capsys.readouterr().out
    assert all(RS.TOKEN.lower().encode() not in b.lower() for _w, b in _walk(p["portable"].read_bytes()))
    assert rc == 1 and "decoded opaque member" in text, text          # the byte-level gate alone does not see it
    _refused(out)
    rc, _p, out = _run(tmp_path / "c", plant="parquet_clean")
    assert rc == 0
    op = json.loads((out / "RELEASE_MANIFEST.json").read_text())["identifier_gate"]["opaque"]
    assert op == {"opaque_candidates": 1, "decoded": 1, "undecoded": 0, "hits": 0}


def test_K06_undecodable_opaque_member_needs_exact_declaration(tmp_path, capsys):
    p = RS.make_inputs(tmp_path / "in", plant="zstd")
    assert MK.main(RS.argv(p, tmp_path / "o")) == 1
    assert "could not be decoded" in capsys.readouterr().out
    _refused(tmp_path / "o")
    assert MK.main(RS.argv(p, tmp_path / "o2", "--opaque-declared", "1")) == 0


# ---- evidence citations ----------------------------------------------------------------------------------------------
def test_K06_refuses_when_a_cited_evidence_path_is_not_a_member(tmp_path, capsys):
    p = RS.make_inputs(tmp_path / "in")
    p["records"].write_text(p["records"].read_text() + "Red/green: evidence/redgreen/mixed/ and "
                            "evidence/qualification/Q2.zip.\n")
    assert MK.main(RS.argv(p, tmp_path / "o")) == 1
    text = capsys.readouterr().out
    assert "2 cited evidence path(s)" in text and "evidence/redgreen/mixed/" in text
    assert "evidence/qualification/Q2.zip" in text
    _refused(tmp_path / "o")
    assert MK.check_cited(["redgreen/kit/", "redgreen/kit", "qualification/Q1.zip!q1/log.txt", "redgreen"],
                          {"redgreen/kit/red.txt", "qualification/Q1.zip"}) == []
    assert MK.check_cited(["redgreen/ki", "redgreen/kit/red"], {"redgreen/kit/red.txt"}) == ["redgreen/ki",
                                                                                              "redgreen/kit/red"]


def test_K06_refuses_records_without_citations_unless_allowed(tmp_path, capsys):
    p = RS.make_inputs(tmp_path / "in")
    p["records"].write_text("no citations\n")
    assert MK.main(RS.argv(p, tmp_path / "o")) == 1
    assert "no cited evidence paths" in capsys.readouterr().out
    assert MK.main(RS.argv(p, tmp_path / "o2", "--allow-no-citations")) == 0


# ---- PF public derivative --------------------------------------------------------------------------------------------
def test_K06_pf_public_derivative_ledger_exact(tmp_path):
    rc, p, out = _run(tmp_path)
    assert rc == 0
    priv = p["pf_private"].read_bytes()
    pub = (out / "assets" / "StatExplore_Permanent_Fixtures_v0.18.0.public-1.zip").read_bytes()
    zp, zq = zipfile.ZipFile(io.BytesIO(priv)), zipfile.ZipFile(io.BytesIO(pub))
    root = "StatExplore_Permanent_Fixtures_v0.18.0/"
    pm = {n: zp.read(n) for n in zp.namelist()}
    qm = {n: zq.read(n) for n in zq.namelist()}
    note = root + "PUBLIC_DERIVATIVE_NOTE.md"
    assert set(qm) == set(pm) | {note}
    differing = {n for n in pm if pm[n] != qm[n]}
    assert differing == {root + "PF105/README.md", root + "PF129/raw.zip", root + "SHA256SUMS_v0180.txt"}
    rows = (out / "ledgers" / "PF_v0.18.0_public-1_LEDGER.csv").read_text().splitlines()[1:]
    top = {r.split(",")[0] for r in rows if "!" not in r.split(",")[0]}
    assert top == differing | {note}                                  # exact: no more, no less
    for r in rows:
        m, *_x, o, d = r.split(",")
        if "!" not in m and m != note:
            assert (o, d) == (sha(pm[m]), sha(qm[m]))
    for n in set(pm) - differing:                                     # every unchanged member byte-identical
        assert pm[n] == qm[n]
    for n in differing - {root + "PF129/raw.zip"}:
        assert len(pm[n]) == len(qm[n]) or n.endswith("SHA256SUMS_v0180.txt")
    for where, b in _walk(pub):                                       # no address left, nested ZIPs included
        assert RS.EMAIL.encode() not in b and b"fixture.owner" not in b, where
    sums = qm[root + "SHA256SUMS_v0180.txt"].decode()
    for ln in sums.splitlines():
        h, rel = ln.split("  ", 1)
        assert sha(qm[root + rel]) == h


def test_K06_pf_private_must_be_qualified(tmp_path, capsys):
    p = RS.make_inputs(tmp_path / "in")
    p["qualified"].write_text("\n".join(ln for ln in p["qualified"].read_text().splitlines()
                                        if "Permanent_Fixtures" not in ln) + "\n")
    assert MK.main(RS.argv(p, tmp_path / "o")) == 1
    assert "PF private parent" in capsys.readouterr().out


# ---- SHA256SUMS / manifest / body / dry run --------------------------------------------------------------------------
def test_K06_sha256sums_exact_and_manifest(tmp_path):
    rc, _p, out = _run(tmp_path)
    assert rc == 0
    A = out / "assets"
    raw = (A / "SHA256SUMS.txt").read_bytes()
    assert b"\r" not in raw and raw.endswith(b"\n")
    lines = raw.decode("ascii").splitlines()
    files = sorted(x.name for x in A.iterdir() if x.name != "SHA256SUMS.txt")
    assert [ln.split("  ", 1)[1] for ln in lines] == files and len(files) == 15
    for ln in lines:
        h, n = ln.split("  ", 1)
        assert re.fullmatch(r"[0-9a-f]{64}", h) and h == sha((A / n).read_bytes())
    man = json.loads((out / "RELEASE_MANIFEST.json").read_text())
    assert [(r["asset"], r["sha256"], r["size"]) for r in man["assets"]] == [
        (n, sha((A / n).read_bytes()), (A / n).stat().st_size) for n in files]
    assert man["identifier_gate"]["verdict"] == "PASS" and man["identifier_gate"]["expect_residual"] == []
    body = (out / "RELEASE_BODY_DRAFT.md").read_text()
    for ln in lines:
        h, n = ln.split("  ", 1)
        assert f"| `{n}` |" in body and h in body


def test_K06_dry_run_writes_no_assets_and_out_must_be_empty(tmp_path, capsys):
    rc, p, out = _run(tmp_path, "o", "--dry-run")
    assert rc == 0 and "DRY RUN OK" in capsys.readouterr().out
    _refused(out)
    (tmp_path / "busy").mkdir()
    (tmp_path / "busy" / "x").write_text("x")
    assert MK.main(RS.argv(p, tmp_path / "busy")) == 1
    assert "not empty" in capsys.readouterr().out
