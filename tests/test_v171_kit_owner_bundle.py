"""v1.7.1 KIT: the owner bundle builder tools/fq171/mk_owner_bundle_f171.py (SX171OB) on SYNTHETIC inputs (no real artifact).
Port of tests/test_v170_kit_owner_bundle.py one version further (the timing target and the optional block v1.6.3 are marked
"to be confirmed by the owner"; the real-Excel
checklist §2.23 docs/v1.7.1/EXCEL_CHECKLIST_v1.7.1.md is required and copied; owner checks PENDING).

Builds a bundle from synthetic candidate / baseline / rehearsal / runner / performance inputs, RELOCATES it to a different
short root and runs the generated Windows preflight there (PowerShell; every input verified by SHA-256 relative to the
bundle root), greps every bundle file for developer paths, tampers / adds / lengthens to get the red results, stages it
(extraction, runner preflight, performance specs under the NEW root), collects the evidence, and checks the builder's
refusals (hash mismatch, a non-predeclared optional baseline, a runner bound to another candidate, a wrong rehearsal
contract, a developer path in a copied text input, an existing output)."""
from __future__ import annotations

import copy
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import uuid
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "fq171"))
import mk_owner_bundle_f171 as MB  # noqa: E402

BUILD = "c" * 40
DEV_PATTERNS = ("E:\\sx_", "E:/sx_", "C:\\Users", "C:/Users", "\\mnt\\e\\", "/mnt/e/")


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _zip(p: Path, members: dict) -> dict:
    p.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(p, "w") as z:
        for n, data in members.items():
            z.writestr(n, data)
    return {"path": str(p), "sha256": _sha(p)}


def _txt(p: Path, text: str) -> dict:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return {"path": str(p), "sha256": _sha(p)}


def _portable(p: Path, tag: str) -> dict:
    return _zip(p, {"StatExplore/StatExplore.exe": f"exe {tag}", "StatExplore/_internal/statexplore/_build.json": f'{{"v": "{tag}"}}'})


def _kit(p: Path, ver: str) -> dict:
    return _zip(p, {f"StatExplore-{ver}-Acceptance-Kit/expected_build.json": "{}", f"StatExplore-{ver}-Acceptance-Kit/fixtures/a.csv": "x,y\n1,2\n"})


BIND_STUB = "import sys\nprint('PREFLIGHT CLEAN: synthetic' if sys.argv[1:] == ['preflight'] else 'usage')\n"


def make_spec(d: Path, *, optional=True) -> Path:
    """Synthetic inputs + spec (developer paths below d; none of them may reach the bundle)."""
    i = d / "in"
    cand_port = _portable(i / "cand" / "StatExplore-1.7.1-portable.zip", "1.7.1")
    cand_kit = _kit(i / "cand" / "StatExplore-1.7.1-Acceptance-Kit.zip", "1.7.1")
    src = _zip(i / "cand" / "statexplore-1.7.1-source.zip", {f"statexplore-1.7.1/{h}": f"harness {h}" for h in MB.HARNESS})
    binding = {"runner": "1.0.0-F171.0", "binding_status": "PARTIAL", "candidate": {"version": "1.7.1", "build_commit": BUILD},
               "inputs": {"portable": {"sha256": cand_port["sha256"]}, "acceptance_fixtures": {"sha256": cand_kit["sha256"]}},
               "offline": {"contract_sha256": "d" * 64}}
    top = "StatExplore-1.7.1-Qualification-Runner"
    runner = _zip(i / "runner" / "StatExplore-1.7.1-Qualification-Runner.zip",
                  {f"{top}/BINDING_F171.json": json.dumps(binding), f"{top}/RUNNER_SHA256SUMS_F171.txt": "synthetic\n",
                   f"{top}/bind_f171.py": BIND_STUB, f"{top}/f171_offline.py": "# synthetic\n"})
    reh_port = _portable(i / "reh" / "StatExplore-1.6.3-portable.zip", "1.6.3")
    reh_kit = _kit(i / "reh" / "StatExplore-1.6.3-Acceptance-Kit.zip", "1.6.3")
    reh = _txt(i / "reh" / "rehearsal.json", json.dumps({"contract": "offline_f171", "status": "REHEARSAL",
                                                          "candidate": {"portable_zip_sha256": reh_port["sha256"], "acceptance_fixtures_zip_sha256": reh_kit["sha256"]}}))
    proto = json.loads((ROOT / "tools" / "perf_protocol_v171_rev1.json").read_text(encoding="utf-8"))
    popt = json.loads((ROOT / "tools" / "perf_protocol_v171_rev1_opt_v163.json").read_text(encoding="utf-8"))
    baselines = []
    for lab, ver in (("v140", "1.4.0"), ("v150", "1.5.0"), ("v151", "1.5.1")) + ((("v163", "1.6.3"),) if optional else ()):
        pz = _portable(i / "bl" / ver / f"StatExplore-{ver}-portable.zip", ver)
        kz = _kit(i / "bl" / ver / f"StatExplore-{ver}-Acceptance-Kit.zip", ver)
        sums = _txt(i / "bl" / ver / "SHA256SUMS.txt", f"{pz['sha256']}  StatExplore-{ver}-portable.zip\n")
        tgt = proto["baselines_verified"][lab] if lab != "v163" else proto["optional_historical_block"]["artifacts"][lab]
        tgt["portable_zip_sha256"], tgt["kit_zip_sha256"] = pz["sha256"], kz["sha256"]      # synthetic identities
        if lab == "v163":
            popt["artifacts"][lab].update(portable_zip_sha256=pz["sha256"], kit_zip_sha256=kz["sha256"])
        baselines.append({"label": lab, "portable_zip": pz, "kit_zip": kz, "official_sums": [sums]})
    spec = {"candidate": {"version": "1.7.1", "build_commit": BUILD, "exe_sha256": "e" * 64, "portable_zip": cand_port,
                          "kit_zip": cand_kit, "source_zip": src},
            "runner_zip": runner,
            "rehearsal": {"contract": reh, "portable_zip": reh_port, "kit_zip": reh_kit},
            "perf": {"protocol": _txt(i / "perf" / "p.json", json.dumps(proto, indent=1)), "protocol_optional": _txt(i / "perf" / "o.json", json.dumps(popt, indent=1)),
                     "sx001": _txt(i / "perf" / "SX001_Independent_Groups.csv", "g,y\na,1\nb,2\n"),
                     "f151_runner_zip": _zip(i / "perf" / "StatExplore-1.5.1-Qualification-Runner.zip", {"StatExplore-1.5.1-Qualification-Runner/f151.py": "#"}),
                     "extra_sums": [_txt(i / "perf" / "Baseline_Assets.csv", "asset,sha256\n")]},
            "baselines": baselines}
    xl = (ROOT / "docs" / "v1.7.1" / "EXCEL_CHECKLIST_v1.7.1.md").read_text(encoding="utf-8")
    spec["excel_checklist"] = _txt(i / "excel.md", xl)
    p = d / "spec.json"
    p.write_text(json.dumps(spec, indent=1), encoding="utf-8")
    return p


def _ps(bundle: Path, *args):
    return subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(bundle / "Preflight.ps1"),
                           "-PerfPython", sys.executable, "-AuditPython", sys.executable, *args],
                          capture_output=True, text=True, timeout=600)


def _owner(bundle: Path, *args):
    return subprocess.run([sys.executable, "-B", str(bundle / "tools" / "sx_owner_f171.py"), *args], capture_output=True, text=True, timeout=600)


def _short_runner_root() -> Path:
    """A runner root of at most 20 characters on the drive of the temp folder (created and removed by the test)."""
    r = Path(Path(tempfile.gettempdir()).anchor) / f"sx171t{uuid.uuid4().hex[:6]}"
    assert len(str(r)) <= MB.RUNNER_ROOT_MAX
    return r


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    d = tmp_path_factory.mktemp("ob")
    spec = make_spec(d)
    out = tmp_path_factory.mktemp("bA")
    root = MB.build(spec, out)
    return spec, root


def test_OB171_layout_readme_and_no_developer_paths(built):
    spec, root = built
    assert root.name == "SX171OB" and (root / "SHA256SUMS.txt").is_file()
    names = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
    for f in ("README.md", "BUNDLE.json", "Preflight.cmd", "Preflight.ps1", "SetEnv.cmd", "Stage.cmd", "Session_Init.cmd",
              "Session_Init_Optional_v163.cmd", "Collect_Evidence.cmd", "Status.cmd", "tools/sx_owner_f171.py",
              "inputs/candidate/StatExplore-1.7.1-portable.zip", "inputs/runner/StatExplore-1.7.1-Qualification-Runner.zip",
              "inputs/rehearsal/rehearsal_contract_v163_f171.json", "inputs/baselines/v1.4.0/SHA256SUMS.txt",
              "inputs/perf/perf_protocol_v171_rev1.json", "inputs/perf/SX001_Independent_Groups.csv"):
        assert f in names, f
    sums = dict(ln.split("  ", 1)[::-1] for ln in (root / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines())
    assert set(sums) == names - {"SHA256SUMS.txt"} and all(_sha(root / n) == h for n, h in sums.items())
    # grep EVERY file (zips included, as bytes) for developer paths; the spec's own input folder must not appear either
    src_dir = str(Path(spec).parent)
    for p in root.rglob("*"):
        if p.is_file():
            raw = p.read_bytes().decode("utf-8", errors="replace")
            assert not [x for x in DEV_PATTERNS if x.lower() in raw.lower()], p
            assert src_dir not in raw and src_dir.replace("\\", "/") not in raw and src_dir.replace("\\", "\\\\") not in raw, p
    assert MB.developer_path_hits(root) == []
    B = json.loads((root / "BUNDLE.json").read_text(encoding="utf-8"))
    assert B["candidate"]["build_commit"] == BUILD and B["runner"]["offline_contract_sha256"] == "d" * 64
    assert [b["label"] for b in B["baselines"]] == ["v140", "v150", "v151", "v163"] and [b["required"] for b in B["baselines"]] == [True] * 3 + [False]
    assert B["excel_checklist"] == "inputs/excel/EXCEL_CHECKLIST_v1.7.1.md" and B["g4"].startswith("PENDING_OWNER")
    # freeze successor (OWN-170-10): the owner deferred the offline checks; recorded as OWNER_DEFERRED, never as passed
    assert {k: v for k, v in B["owner_checks"].items() if k != "rule"} == {"G4_offline": "OWNER_DEFERRED", "G4_matched_timing": "PENDING", "excel_2_23": "PENDING"}
    assert "OWN-170-10" in B["owner_checks"]["rule"] and "never a pass" in B["owner_checks"]["rule"]
    assert (root / "inputs" / "excel" / "EXCEL_CHECKLIST_v1.7.1.md").read_text(encoding="utf-8").startswith("# StatExplore 1.7.1 — real Excel checklist §2.23")
    assert B["runner"]["root_max_chars"] == MB.RUNNER_ROOT_MAX == 20 and MB.OWNER_ROUNDS == ("PERF", "PERFNEW", "OFFLINE")
    assert {c["id"] for c in B["perf"]["pending_owner_confirmations"]} == {"PERF171-C1", "PERF171-C2"}
    readme = (root / "README.md").read_text(encoding="utf-8")
    for h in ("## 1. Prerequisites", "## 2. Session initialization", "## 3. Preflight", "### A1. Rehearsal contract", "### A2. Candidate contract",
              "Scoped offline controls", "restoration proof", "never disable it", "### Timing specification", "### B0. Session initialization",
              "### B1-B3.", "### B4. Calibration A", "## C. Real Excel checks §2.23", "## Interruption recovery",
              "## Evidence collection", "## Baseline hashes", "PERF171-C1", "PERF171-C2", "to be confirmed by the owner", "Do not start any timing run yet", "AUD161-001", "AUD163-001", "+01:60", "PENDING until you run it"):
        assert h in readme, h
    for b in B["baselines"]:
        assert b["portable_zip_sha256"] in readme and b["kit_zip_sha256"] in readme
    init = (root / "Session_Init.cmd").read_text(encoding="utf-8")
    assert "--candidate v171 --primary v151" in init and "--reps-per-block 7" in init and "%SXB%\\inputs\\perf\\perf_protocol_v171_rev1.json" in init
    assert init.count("--official-sums \"%SXB%\\inputs\\") == 4 and b"\r\n" in (root / "Session_Init.cmd").read_bytes()                 # 3 baseline sums + Baseline_Assets.csv
    assert "--primary v163" in (root / "Session_Init_Optional_v163.cmd").read_text(encoding="utf-8")


def test_OB171_preflight_relocated_to_another_short_root(built, tmp_path_factory):
    """The bundle moved unchanged to a DIFFERENT short root verifies there (relative SHA-256 paths); tampering, a stray file,
    a too-long root and a too-long / non-empty runner root are reported."""
    _spec, root = built
    new_root = tmp_path_factory.mktemp("rl") / "SX171OB"
    shutil.copytree(root, new_root)
    assert len(str(new_root)) <= MB.BUNDLE_ROOT_MAX, new_root
    rr = _short_runner_root()
    p = _ps(new_root, "-RunnerRoot", str(rr))
    assert p.returncode == 0 and "PREFLIGHT: READY" in p.stdout, p.stdout + p.stderr
    recs = sorted((new_root / "evidence" / "preflight").glob("PREFLIGHT_*.json"))
    rec = json.loads(recs[-1].read_text(encoding="utf-8-sig"))
    n = len((new_root / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines())
    assert rec["status"] == "READY" and rec["info"]["files_verified"] == rec["info"]["files_listed"] == n and rec["problems"] == []
    assert rec["info"]["bundle_root"] == str(new_root) and rec["info"]["sha256sums_sha256"] == _sha(new_root / "SHA256SUMS.txt")
    assert not (root / "evidence").exists()                                          # nothing written to the original root
    # red: a changed input, a stray file, a too-long runner root
    victim = new_root / "inputs" / "perf" / "SX001_Independent_Groups.csv"
    keep = victim.read_bytes(); victim.write_bytes(keep + b"x")
    (new_root / "inputs" / "stray.txt").write_text("x")
    p = _ps(new_root, "-RunnerRoot", str(rr) + "_far_too_long_root")
    assert p.returncode == 1 and "PREFLIGHT: NOT READY" in p.stdout
    assert "hash differs: inputs/perf/SX001_Independent_Groups.csv" in p.stdout and "present but unlisted: inputs/stray.txt" in p.stdout
    assert "runner root" in p.stdout and "characters (> 20)" in p.stdout
    victim.write_bytes(keep); (new_root / "inputs" / "stray.txt").unlink()
    # red: the same bundle under a root longer than the limit
    deep = tmp_path_factory.mktemp("d") / ("x" * 30) / "SX171OB"
    shutil.copytree(root, deep)
    p = _ps(deep, "-RunnerRoot", str(rr))
    assert p.returncode == 1 and "bundle root has" in p.stdout and "hash differs" not in p.stdout


def test_OB171_stage_status_collect_on_the_relocated_bundle(built, tmp_path_factory):
    _spec, root = built
    new_root = tmp_path_factory.mktemp("rs") / "SX171OB"
    shutil.copytree(root, new_root)
    rr = _short_runner_root()
    try:
        (new_root / "work").mkdir()                                                      # a partial earlier stage is refused
        p = _owner(new_root, "stage", "--bundle", str(new_root), "--runner-root", str(rr))
        assert p.returncode == 2 and "partial earlier stage" in p.stdout
        (new_root / "work").rmdir()
        p = _owner(new_root, "stage", "--bundle", str(new_root), "--runner-root", str(rr))
        assert p.returncode == 0 and "STAGE: DONE" in p.stdout and "PREFLIGHT CLEAN" in p.stdout, p.stdout + p.stderr
        assert (rr / "BINDING_F171.json").is_file() and (rr / "RUNNER_SHA256SUMS_F171.txt").is_file()
        spec = json.loads((new_root / "work" / "perf_spec_v171.json").read_text(encoding="utf-8"))
        assert [a["label"] for a in spec["artifacts"]] == ["v140", "v150", "v151", "v171"]
        for a in spec["artifacts"]:
            for k in ("portable", "kit", "zip", "kitzip"):
                assert Path(a[k]).is_relative_to(new_root) and Path(a[k]).exists(), (a["label"], k, a[k])
            assert (Path(a["portable"]) / "StatExplore.exe").is_file()
        assert spec["artifacts"][-1]["sha256"] == json.loads((new_root / "BUNDLE.json").read_text(encoding="utf-8"))["candidate"]["portable_zip_sha256"]
        opt = json.loads((new_root / "work" / "perf_spec_opt163.json").read_text(encoding="utf-8"))
        assert [a["label"] for a in opt["artifacts"]] == ["v163", "v171"]
        assert (new_root / "work" / "src" / "statexplore-1.7.1" / "tools" / "perf_block.bat").is_file()
        p = _owner(new_root, "stage", "--bundle", str(new_root), "--runner-root", str(rr))
        assert p.returncode == 0 and "already staged" in p.stdout
        p = _ps(new_root, "-RunnerRoot", str(rr))                                         # staged runner root + work\ are fine
        assert p.returncode == 0 and "PREFLIGHT: READY" in p.stdout, p.stdout
        (new_root / "evidence" / "excel").mkdir(parents=True); (new_root / "evidence" / "excel" / "C1.txt").write_text("observed")
        (rr / "Results").mkdir(); (rr / "Results" / "SX_F171_OFFLINE_x.zip").write_bytes(b"z")
        p = _owner(new_root, "status", "--bundle", str(new_root), "--runner-root", str(rr))
        assert p.returncode == 0 and "staged" in p.stdout
        p = _owner(new_root, "collect", "--bundle", str(new_root), "--runner-root", str(rr))
        assert p.returncode == 0 and "EVIDENCE:" in p.stdout, p.stdout + p.stderr
        z = sorted((new_root / "evidence" / "collected").glob("SX171_OWNER_EVIDENCE_*.zip"))[-1]
        with zipfile.ZipFile(z) as zf:
            names = zf.namelist()
            sums = dict(ln.split("  ", 1)[::-1] for ln in zf.read("SHA256SUMS.txt").decode("utf-8").splitlines())
            assert all(hashlib.sha256(zf.read(n)).hexdigest() == h for n, h in sums.items())
        assert "evidence/excel/C1.txt" in names and "runner/Results/SX_F171_OFFLINE_x.zip" in names and "runner/BINDING_F171.json" in names
        assert any(n.startswith("evidence/preflight/PREFLIGHT_") for n in names) and any(n.startswith("evidence/stage/STAGE_") for n in names)
        p = _owner(new_root, "verify", "--bundle", str(new_root))
        assert p.returncode == 0                                                         # work\ / evidence\ never break the bundle
    finally:
        shutil.rmtree(rr, ignore_errors=True)


def test_OB171_builder_refusals(tmp_path):
    spec_p = make_spec(tmp_path / "s", optional=False)
    root = MB.build(spec_p, tmp_path / "ok")
    B = json.loads((root / "BUNDLE.json").read_text(encoding="utf-8"))
    assert B["excel_checklist"] == "inputs/excel/EXCEL_CHECKLIST_v1.7.1.md" and B["perf"]["spec_optional"] is None
    assert "PLACEHOLDER" not in (root / "README.md").read_text(encoding="utf-8") and not (root / "Session_Init_Optional_v163.cmd").exists()
    with pytest.raises(MB.Refused, match="BUNDLE_EXISTS"):
        MB.build(spec_p, tmp_path / "ok")
    base = json.loads(spec_p.read_text(encoding="utf-8"))

    def red(mut, reason):
        s = copy.deepcopy(base); mut(s)
        p = tmp_path / f"spec_{reason}.json"; p.write_text(json.dumps(s), encoding="utf-8")
        out = tmp_path / f"out_{reason}"
        with pytest.raises(MB.Refused, match=reason):
            MB.build(p, out)
        assert not (out / MB.BUNDLE_DIR).exists()

    red(lambda s: s["candidate"]["kit_zip"].update(sha256="0" * 64), "ARCHIVE_HASH_MISMATCH")
    red(lambda s: s["baselines"].append({**copy.deepcopy(s["baselines"][0]), "label": "v161"}), "BASELINE_NOT_PREDECLARED")   # OWN-170-08: v1.6.1 replaced
    red(lambda s: s.pop("excel_checklist"), "SPEC_MALFORMED")                          # the real-Excel checklist is required
    red(lambda s: s.update(excel_checklist=_txt(tmp_path / "xl" / "x.md", "# other checklist\n")), "CONTRACT_MISMATCH")
    red(lambda s: s["baselines"].pop(1), "SPEC_MALFORMED")                             # a required baseline missing
    red(lambda s: s["candidate"].update(build_commit="b" * 40), "RUNNER_CANDIDATE_MISMATCH")
    red(lambda s: s["rehearsal"].update(portable_zip=s["candidate"]["portable_zip"]), "CONTRACT_MISMATCH")

    def proto163(s):
        j = json.loads(Path(s["perf"]["protocol"]["path"]).read_text(encoding="utf-8")); j["id"] = "PERF163-REV-1"
        s["perf"]["protocol"] = _txt(tmp_path / "p162" / "p.json", json.dumps(j))      # a new file: the shared inputs stay intact
    red(proto163, "PROTOCOL_REVISION")

    def bad_text(s):                                                                     # a copied text input carrying a developer path
        s["perf"]["extra_sums"] = [_txt(tmp_path / "dev" / "Baseline_Assets.csv", "asset,sha256\nC:\\Users\\someone\\x.zip,0\n")]
    red(bad_text, "DEVELOPER_PATH")
