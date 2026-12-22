"""v1.6.1 OWN-161-01 (PF "practical fill"): Permanent Fixtures v0.19.0 builder, campaign inventory, shared reference
verifier (with negative controls), PF121 frozen native replay vs the application engine, PF130 binder.

The private parents (PF v0.18.0) are needed for the build tests: SX_PF018_PRIVATE (default the v1.6.0 work folder);
the public derivative also needs the private identity file (SX_PRIVACY_IDENTITY_FILE). Without them: declared skips."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import re
import sys
import zipfile
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools" / "pf019"))
import build_pf019 as B  # noqa: E402
import verify_campaign as V  # noqa: E402

PARENT = Path(os.environ.get("SX_PF018_PRIVATE", r"E:\sx_v160_work\pf018\StatExplore_Permanent_Fixtures_v0.18.0.zip"))
IDENTITY = os.environ.get("SX_PRIVACY_IDENTITY_FILE", "")
SPECS = json.loads((REPO / "tools" / "pf019" / "campaign_specs_v0190.json").read_text(encoding="utf-8"))["campaigns"]
RERUN = REPO / B.RERUN
PASSING = set(V.PASS_STATES)
USER_PATH = re.compile(r"[A-Za-z]:[\\/]+Users[\\/]+(?!<user>)[^\\/\s\"']+", re.I)


def _pin(name: str) -> str:
    return (REPO / "tools" / "pf019" / name).read_text(encoding="utf-8").split()[0]


# ------------------------------------------------------------------------------------------------ specs / records
def test_PF019_specs_cover_every_campaign_folder():
    v160 = {d.name for d in (REPO / "tests" / "fixtures" / "v160").iterdir() if d.is_dir()}
    v161 = set(B.NEW_CAMPAIGNS)
    assert set(SPECS) == v160 | v161
    for name, s in SPECS.items():
        assert (REPO / s["path"]).is_dir() and s["path"].endswith(name)
        assert s["steps"] or s["deferred"] or s["not_reference"], name          # nothing silently unverified
        t = s["tolerance"]
        assert t["declared"] is False or (t["rules"] and t["source"]), name        # declared = cited numeric rules
        for st in s["steps"]:
            assert st["lang"] in ("R", "python") and (st.get("outputs") or st.get("outputs_glob")), (name, st["id"])
    defer = [d for s in SPECS.values() for d in s["deferred"]]
    assert all(d["status"] == "RERUN_DEFERRED_COST" and "min" in d["estimate"] for d in defer)
    assert all(float(d["estimate"].split()[0]) > 45 for d in defer)                # only runs over ~45 min deferred


def test_PF019_rerun_records_complete_and_consistent():
    for name, s in SPECS.items():
        d = RERUN / name
        for f in ("summary.json", "acceptance_addendum.md", "raw_warnings_failures.txt", "comparison_values.csv"):
            assert (d / f).is_file(), (name, f)
        summ = json.loads((d / "summary.json").read_text(encoding="utf-8"))
        assert set(summ["steps"]) == {st["id"] for st in s["steps"]}, name
        assert summ["manifest_ok"], name
        bad = [k for k, v in summ["steps"].items() if v in ("RERUN_FAILED", "DIFFERS")]
        assert (summ["status"] == "REFERENCE_FAIL") == bool(bad), name             # a failure is never hidden
        add = (d / "acceptance_addendum.md").read_text(encoding="utf-8")
        assert f"Campaign rerun status: {summ['status']}" in add and "NOT an application acceptance" in add
        assert summ["values"] == summ["exact"] + summ["within_tolerance"] + summ["diff"]
        if summ["tolerance"] == "NO_TOLERANCE_DECLARED":
            assert summ["within_tolerance"] == 0, name
        for st in summ["steps"]:
            run = json.loads((d / "native_results" / st / "run.json").read_text(encoding="utf-8"))
            assert run["verdict"] == summ["steps"][st]
        for f in d.rglob("*"):
            if f.is_file() and f.suffix in (".txt", ".json", ".md", ".csv", ".R"):
                t = f.read_text(encoding="utf-8", errors="replace")
                assert not USER_PATH.search(t), f                                  # sanitized: no user-profile path


# ------------------------------------------------------------------------------------------------ verifier controls
ORACLE = """import json, sys
from pathlib import Path
d = Path(sys.argv[1])
x = [float(v) for v in (d / "data.csv").read_text().split()[1:]]
(d / "expected.json").write_text(json.dumps({"n": len(x), "mean": sum(x) / len(x), "label": "ok"}))
"""


def _campaign(tmp: Path, script: str = ORACLE, expected: str | None = None, tol=None, lang="python"):
    repo = tmp / "repo"
    d = repo / "tests" / "fixtures" / "v160" / "PF199_fake"
    d.mkdir(parents=True)
    (d / "data.csv").write_text("x\n1\n2\n4\n")
    (d / ("oracle.py" if lang == "python" else "oracle.R")).write_text(script)
    (d / "expected.json").write_text(expected or json.dumps({"n": 3, "mean": 7 / 3, "label": "ok"}))
    files = sorted(p for p in d.iterdir())
    (d / "SHA256SUMS.txt").write_text("".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n" for p in files))
    spec = {"pf": "PF199", "title": "fake", "path": "tests/fixtures/v160/PF199_fake",
            "tolerance": tol or {"declared": False}, "deferred": [], "not_reference": [], "notes": [],
            "steps": [{"id": "oracle", "lang": lang, "kind": "oracle", "script": "oracle.py" if lang == "python" else
                       "oracle.R", "args": ["{dir}"], "outputs": [{"produced": "{dir}/expected.json",
                                                                   "committed": "expected.json"}]}]}
    return repo, d, spec


def _app_libs() -> list[str]:
    """The application's pinned R libraries: the developer checkout's r/library (+ r/library_v160) junctions, or - in an
    environment without them, e.g. the suite of record's clean source extract - the libraries that environment
    declares for the application (STATEXPLORE_R_LIB / STATEXPLORE_R_LIB_EXTRA: the frozen portable's rlib and the
    approved-additions library). v1.6.1 freeze: the clean extract has no r/library, so jsonlite was not found."""
    dev = [REPO / "r" / "library", REPO / "r" / "library_v160"]
    if dev[0].is_dir():
        return [str(x) for x in dev]
    env = [os.environ.get(k) for k in ("STATEXPLORE_R_LIB", "STATEXPLORE_R_LIB_EXTRA")]
    return [x for x in env if x] or [str(x) for x in dev]


def _verify(tmp: Path, repo: Path, spec: dict) -> tuple[dict, Path]:
    a = type("A", (), {"rscript": V.DEFAULT_RSCRIPT, "oracle_lib": V.DEFAULT_ORACLE_LIB, "app_lib": _app_libs(),
                       "sandbox": str(tmp / "sb"), "keep_sandbox": False})()
    env = V.Env(a, repo)
    out = tmp / "rec"
    return V.verify_folder(env, spec["path"], spec, out, repo, {"python": "test"}), out


def test_PF019_verifier_positive_control_passes_exact(tmp_path):
    repo, d, spec = _campaign(tmp_path)
    s, out = _verify(tmp_path, repo, spec)
    assert s["status"] == "REFERENCE_PASS" and s["diff"] == 0 and s["exact"] == s["values"] == 3
    assert (out / "native_results" / "oracle" / "outputs" / "expected.json").is_file()
    assert json.loads((d / "expected.json").read_text())["n"] == 3                 # the committed file is untouched


def test_PF019_verifier_detects_tampered_expected_value(tmp_path):
    repo, d, spec = _campaign(tmp_path, expected=json.dumps({"n": 3, "mean": 7 / 3 + 1e-9, "label": "ok"}))
    s, out = _verify(tmp_path, repo, spec)
    assert s["status"] == "REFERENCE_FAIL" and s["steps"] == {"oracle": "DIFFERS"} and s["diff"] == 1
    rows = list(csv.DictReader(io.StringIO((out / "comparison_values.csv").read_text(encoding="utf-8"))))
    assert [r["key"] for r in rows if r["verdict"].startswith("DIFF")] == ["$.mean"]
    assert "**DIFFERS**" in (out / "acceptance_addendum.md").read_text(encoding="utf-8")


def test_PF019_verifier_applies_only_the_declared_tolerance(tmp_path):
    exp = json.dumps({"n": 3, "mean": 7 / 3 + 1e-12, "label": "ok"})
    tol = {"declared": True, "text": "CF", "source": "contract.json", "rules": [{"rel_max1": 1e-10}]}
    repo, d, spec = _campaign(tmp_path / "a", expected=exp, tol=tol)
    s, _ = _verify(tmp_path / "a", repo, spec)
    assert s["status"] == "REFERENCE_PASS" and s["within_tolerance"] == 1 and s["tolerance"] == "DECLARED"
    tight = dict(tol, rules=[{"rel_max1": 1e-10}, {"abs": 1e-14}])               # tightest rule wins
    repo, d, spec = _campaign(tmp_path / "b", expected=exp, tol=tight)
    assert _verify(tmp_path / "b", repo, spec)[0]["status"] == "REFERENCE_FAIL"
    repo, d, spec = _campaign(tmp_path / "c", expected=exp)                          # nothing declared: exact
    s, out = _verify(tmp_path / "c", repo, spec)
    assert s["status"] == "REFERENCE_FAIL" and s["tolerance"] == "NO_TOLERANCE_DECLARED"
    assert "NO_TOLERANCE_DECLARED" in (out / "acceptance_addendum.md").read_text(encoding="utf-8")


def test_PF019_verifier_detects_failing_rerun_and_missing_output(tmp_path):
    repo, d, spec = _campaign(tmp_path / "a", script="import sys\nsys.exit(3)\n")
    s, out = _verify(tmp_path / "a", repo, spec)
    assert s["status"] == "REFERENCE_FAIL" and s["steps"] == {"oracle": "RERUN_FAILED"}
    assert "returncode 3" in (out / "raw_warnings_failures.txt").read_text(encoding="utf-8")
    repo, d, spec = _campaign(tmp_path / "b", script="print('did nothing')\n")      # the stale copy must not count
    s, _ = _verify(tmp_path / "b", repo, spec)
    assert s["steps"] == {"oracle": "RERUN_FAILED"}


def test_PF019_verifier_detects_manifest_mismatch(tmp_path):
    repo, d, spec = _campaign(tmp_path)
    (d / "data.csv").write_text("x\n1\n2\n5\n")
    s, _ = _verify(tmp_path, repo, spec)
    assert s["status"] == "MANIFEST_FAIL" and not s["manifest_ok"]


def test_PF019_keyed_external_comparison_ignores_only_declared_columns(tmp_path):
    """MC replicate files: committed = archived main + pilot (header once), keyed rows (order-free, first occurrence of a
    duplicated key kept), the declared wall-clock column excluded; any other changed cell is a DIFF."""
    main = tmp_path / "c_main.csv"
    pilot = tmp_path / "c_pilot.csv"
    main.write_text('"cell","r","est","secs"\n"A",3,0.5,1.2\n"A",2,0.25,1.1\n')
    pilot.write_text('"cell","r","est","secs"\n"A",1,0.125,9\n"A",2,0.99,9\n')
    committed, rec = V.external_committed([str(main), str(pilot)])
    assert committed.count(b'"cell"') == 1 and len(rec) == 2 and all(len(r["sha256"]) == 64 for r in rec)
    o = {"produced": "{out}/raw/c_main.csv", "csv_key": ["cell", "r"], "ignore_columns": ["secs"]}
    rerun = b'"cell","r","est","secs"\n"A",1,0.125,0.4\n"A",2,0.25,0.5\n"A",3,0.5,0.6\n'
    r = V.compare_file("raw/c (archived pilot + main)", committed, rerun, None, o)
    assert r["diff"] == 0 and r["exact"] == r["values"] and r["ignored_columns"] == ["secs"]
    r = V.compare_file("raw/c (archived pilot + main)", committed, rerun.replace(b"0.25", b"0.26"), None, o)
    assert r["diff"] == 1
    r = V.compare_file("raw/c (archived pilot + main)", committed, rerun, None, {"produced": o["produced"]})
    assert r["diff"] > 0                                                            # undeclared: secs / order count


@pytest.mark.r
def test_PF019_verifier_R_step_pinned_libs_and_failure(tmp_path):
    ok = ('.libPaths("C:/nowhere")\nx <- read.csv(file.path(commandArgs(TRUE)[1], "data.csv"))$x\n'
          'writeLines(jsonlite::toJSON(list(n = length(x), mean = mean(x), label = "ok"), auto_unbox = TRUE, '
          'digits = I(17)), file.path(commandArgs(TRUE)[1], "expected.json"))\n')
    repo, d, spec = _campaign(tmp_path / "a", script=ok, lang="R")
    s, out = _verify(tmp_path / "a", repo, spec)
    assert s["status"] == "REFERENCE_PASS", s
    st = (out / "native_results" / "oracle" / "stderr.txt").read_text(encoding="utf-8")
    assert "neutralised" in st                                                        # the script's .libPaths ignored
    sess = json.loads((out / "native_results" / "oracle" / "session.json").read_text(encoding="utf-8"))
    assert sess["r_version"].startswith("R version") and any(p["package"] == "jsonlite" for p in sess["loaded_namespaces"])
    repo, d, spec = _campaign(tmp_path / "b", script='stop("deliberate failure")\n', lang="R")
    s, out = _verify(tmp_path / "b", repo, spec)
    assert s["steps"] == {"oracle": "RERUN_FAILED"}
    assert "deliberate failure" in (out / "raw_warnings_failures.txt").read_text(encoding="utf-8")


# ------------------------------------------------------------------------------------------------ inventory / build
def test_PF019_inventory_complete_and_never_fills_gaps():
    new, rerun, tools, specs = B.sources(REPO)
    parent_inv = [{"pf": "PF105", "folder": "PF105_scale_scoring", "files": 1, "bytes": 1,
                   **{c: ("GAP" if c == "verifier" else "present: x") for c in B.COMPONENTS}},
                  {"pf": "PF118", "folder": "PF118_pred_vpc", "files": 1, "bytes": 1,
                   **{c: ("present: x" if c == "readme" else "GAP") for c in B.COMPONENTS}}]
    rows = B.inventory(parent_inv, new, rerun, specs)
    assert {r["pf"] for r in rows} == {f"PF{i}" for i in B18_range()}
    r105 = next(r for r in rows if r["pf"] == "PF105")
    assert r105["verifier"].startswith("present") and r105["reference_rerun_status"]
    r118 = next(r for r in rows if r["pf"] == "PF118")
    assert r118["expected"] == "GAP" and r118["status"] == "PRESENT_WITH_GAPS"     # gaps stay gaps
    assert next(r for r in rows if r["pf"] == "PF130")["status"] == "PENDING_CANDIDATE"
    assert next(r for r in rows if r["pf"] == "PF121")["status"] != "ABSENT"
    assert next(r for r in rows if r["pf"] == "PF106")["status"] == "ABSENT"       # not in this parent stub
    head = B.inventory_csv(rows).decode().splitlines()[0].split(",")
    assert head[:6] == ["pf", "title", "folder", "status", "files", "bytes"] and set(B.INV_EXTRA) <= set(head)


def B18_range():
    return B.B18.PF_RANGE


def _v0190_inputs(tmp_path) -> Path:
    """FREEZE162-02: the PF v0.19.0 inputs as they were at the v0.19.0 cut. PF v0.19.0 is immutable; the repository grew
    append-only afterwards: a0d69ea4 (after the v1.6.1 build e23cff2) added the PF130 binding folder
    tests/fixtures/v161/PF130_candidate/bound_<label>/, which belongs to PF v0.19.1 (tools/pf019/build_pf0191.py carries
    it). A rebuild of v0.19.0 from the live repository therefore picked it up and could no longer reproduce the pin. This
    view holds every input build_pf019.sources() reads (the three new campaign folders, the rerun records, the tools),
    byte for byte, without the bound_* folders; nothing else is left out (asserted)."""
    import shutil

    view = tmp_path / "v0190_inputs"
    later = []
    for f in B.NEW_CAMPAIGNS:
        src = REPO / B.V161 / f
        later += sorted(d.name for d in src.glob("bound_*") if d.is_dir() and f == "PF130_candidate")
        shutil.copytree(src, view / B.V161 / f, ignore=lambda d, names: [n for n in names if n.startswith("bound_")
                                                                         and Path(d).name == "PF130_candidate"])
    shutil.copytree(REPO / B.RERUN, view / B.RERUN)
    for t in B.TOOLS:
        (view / t).parent.mkdir(parents=True, exist_ok=True)
        (view / t).write_bytes((REPO / t).read_bytes())
    assert all(n.startswith("bound_v") for n in later)                                 # only the PF130 bindings left out
    live = B.sources(REPO)[0]
    cut = B.sources(view)[0]
    assert {f: {k: v for k, v in fs.items() if not k.startswith("bound_")} for f, fs in live.items()} == cut
    return view


@pytest.mark.skipif(not PARENT.is_file(), reason="declared skip: private PF v0.18.0 parent not available (SX_PF018_PRIVATE)")
def test_PF019_private_build_is_append_only_reproducible_and_pinned(tmp_path):
    o1, o2 = tmp_path / "a", tmp_path / "b"
    view = _v0190_inputs(tmp_path)                                                       # FREEZE162-02
    assert B.main(["--parent", str(PARENT), "--out", str(o1), "--repo", str(view)]) == 0
    assert B.main(["--parent", str(PARENT), "--out", str(o2), "--repo", str(view)]) == 0
    a, b = (o1 / B.PRIVATE_NAME).read_bytes(), (o2 / B.PRIVATE_NAME).read_bytes()
    assert a == b and hashlib.sha256(a).hexdigest() == _pin("expected_zip.sha256")
    with zipfile.ZipFile(PARENT) as z:
        parent = {i.filename[len(B.PARENT_ROOT) + 1:]: z.read(i) for i in z.infolist() if not i.is_dir()}
    with zipfile.ZipFile(io.BytesIO(a)) as z:
        infos = z.infolist()
        new = {i.filename[len(B.ROOT) + 1:]: z.read(i) for i in infos}
        assert all(i.date_time == (2026, 12, 17, 0, 0, 0) for i in infos)
    assert all(new.get(n) == bb for n, bb in parent.items())                        # every v0.18.0 member identical
    added = set(new) - set(parent)
    assert {n.split("/")[1] for n in added if n.startswith("PF105_130/")} >= {"PF121", "PF128", "PF130", "RERUN_v0190",
                                                                               "tools_v0190"}
    rows = [ln.split("  ", 1) for ln in new[B.MANIFEST].decode().splitlines()]
    assert {n for _, n in rows} == set(new) - {B.MANIFEST}
    assert all(hashlib.sha256(new[n]).hexdigest() == h for h, n in rows)
    inv = list(csv.DictReader(io.StringIO(new["PF105_130/CAMPAIGN_INVENTORY_v0190.csv"].decode())))
    assert {r["pf"] for r in inv} == {f"PF{i}" for i in range(105, 131)}
    assert not [r for r in inv if r["status"] == "ABSENT"]
    assert B.main(["--parent", str(PARENT), "--out", str(o1), "--repo", str(view)]) == 1   # refuses a non-empty output folder


def test_PF019_refuses_a_parent_that_is_not_the_accepted_v0180(tmp_path):
    bad = tmp_path / "p.zip"
    with zipfile.ZipFile(bad, "w") as z:
        z.writestr("StatExplore_Permanent_Fixtures_v0.18.0/a.txt", b"x")
    with pytest.raises(B.Refusal, match="accepted private"):
        B.read_parent(bad)


@pytest.mark.skipif(not (PARENT.is_file() and IDENTITY and Path(IDENTITY).is_file()),
                    reason="declared skip: private parent / identity file (SX_PRIVACY_IDENTITY_FILE) not available")
def test_PF019_public_derivative_rebuild_pinned(tmp_path):
    out = tmp_path / "p"
    view = _v0190_inputs(tmp_path)                                                       # FREEZE162-02
    assert B.main(["--parent", str(PARENT), "--out", str(out), "--identity-file", IDENTITY, "--repo", str(view)]) == 0
    assert hashlib.sha256((out / B.PUBLIC_NAME).read_bytes()).hexdigest() == _pin("expected_public_zip.sha256")
    assert json.loads((out / "IDENTIFIER_GATE_REPORT.json").read_text(encoding="utf-8"))["verdict"] == "PASS"


# ------------------------------------------------------------------------------------------------ PF121 / PF130
@pytest.mark.r
def test_PF121_app_engine_reproduces_frozen_native_replay(tmp_path):
    """Application evidence kept OUTSIDE the library: the app's MI engine, given the PF121 plans, writes the campaign's
    native input bytes and reproduces the frozen native draws bit-identically (REPLAY)."""
    from statexplore.core.scoring import ScaleDefinition
    from statexplore.mi import engine, items as IT, pmm_guidance as PG
    from statexplore.mi.missingness import freeze_view
    from statexplore.mi.plan import recommend
    from tests import test_v160_mi_items as I, test_v160_mi_multilevel as M, test_v160_mi_pmm as P

    F = REPO / "tests" / "fixtures" / "v161" / "PF121_mi_plans"
    nat = json.loads((F / "expected_native.json").read_text(encoding="utf-8"))
    hexs = lambda v: [float.fromhex(x) for x in v]

    def same_inputs(plan, view, part):
        d, w = engine.data_files(plan, view)
        assert d == (F / f"native_{part}" / "data.csv").read_bytes() and w == (F / f"native_{part}" / "where.csv").read_bytes()

    df = P._frame("tail")
    ds = P._ds(df)
    view = freeze_view(ds, ["x", "z", "y"])
    plan = PG.norm_alternative(recommend(view, ["y"], auxiliaries=["x", "z"], seed=121007, maxit=4).plan)
    plan = plan.with_m(3, recommended=plan.m)
    same_inputs(plan, view, "i01")
    s = engine.run(plan, view, tmp_path / "a", ds=ds)
    assert [hexs(nat["i01"]["imputations"][i]["y"]) for i in range(3)] == [s.imputed[i]["y"].tolist() for i in range(3)]

    df = M.frame()
    ds = M.make_ds(df)
    view = freeze_view(ds, ["clinic", "x", "w", "y", "b"])
    plan = M._rec(view).plan
    plan = plan.with_m(2, recommended=plan.m)
    same_inputs(plan, view, "i03")
    assert list(plan.visit_sequence()) == ["y", "b", "w"]
    s = engine.run(plan, view, tmp_path / "b", ds=ds)
    for i in range(2):
        n = nat["i03"]["imputations"][i]
        assert hexs(n["w"]) == s.imputed[i]["w"].tolist() and hexs(n["y"]) == s.imputed[i]["y"].tolist()
        assert [x - 1 for x in n["b"]] == s.imputed[i]["b"].tolist()

    df = I._data()
    ds = I._ds(df)
    view = freeze_view(ds, I.ITEMS + ["age", "total"])
    defn = ScaleDefinition.from_simple("wellbeing", I.DEF, confirmed=True)
    plan = IT.recommend(view, defn, auxiliaries=["age"], score_var="total", seed=121202, maxit=4).plan
    plan = plan.with_m(3, recommended=plan.m)
    same_inputs(plan, view, "i02")
    s = engine.run(plan, view, tmp_path / "c", ds=ds)
    for i in range(3):
        for k in ("i1", "i2", "i4"):
            assert [x - 1 for x in nat["i02"]["imputations"][i][k]] == s.imputed[i][k].tolist(), (i, k)


def _binder():
    import importlib.util

    spec = importlib.util.spec_from_file_location("bind_pf130", REPO / "tests" / "fixtures" / "v161" /
                                                  "PF130_candidate" / "bind_pf130.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_PF130_status_pending_and_binder_append_only(tmp_path):
    st = json.loads((REPO / "tests" / "fixtures" / "v161" / "PF130_candidate" / "STATUS.json").read_text(encoding="utf-8"))
    assert st["status"] == "PENDING_CANDIDATE"
    m = _binder()
    port = tmp_path / "portable.zip"
    port.write_bytes(b"PK fake portable")
    h = hashlib.sha256(port.read_bytes()).hexdigest()
    ata = tmp_path / "ata"
    ata.mkdir()
    (ata / "result.json").write_text('{"verdict": "PASS"}')
    dest = tmp_path / "pf130"
    dest.mkdir()
    assert m.main(["--label", "rc1", "--portable", str(port), "--expect-portable-sha256", "0" * 64, "--gate",
                   f"ata={ata}", "--dest", str(dest)]) == 1                         # wrong pinned hash refused
    bad = tmp_path / "bad"
    bad.mkdir()
    (bad / "log.txt").write_text("C:\\Users\\someone\\AppData\\x")
    assert m.main(["--label", "rc1", "--portable", str(port), "--expect-portable-sha256", h, "--gate", f"ata={bad}",
                   "--dest", str(dest)]) == 1                                       # user-profile path refused
    assert not list(dest.iterdir())
    assert m.main(["--label", "rc1", "--portable", str(port), "--expect-portable-sha256", h, "--gate", f"ata={ata}",
                   "--dest", str(dest)]) == 0
    rec = json.loads((dest / "bound_rc1" / "BINDING.json").read_text(encoding="utf-8"))
    assert rec["gates"]["ata"]["status"] == "EVIDENCE_PRESENT" and rec["gates"]["timing"]["status"] == "ABSENT"
    assert rec["gates"]["offline"]["status"] == "ABSENT" and rec["portable"]["sha256"] == h
    assert (dest / "bound_rc1" / "ata" / "result.json").read_text() == '{"verdict": "PASS"}'
    assert m.main(["--label", "rc1", "--portable", str(port), "--expect-portable-sha256", h, "--dest", str(dest)]) == 1
