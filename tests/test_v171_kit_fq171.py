"""v1.7.1 KIT: qualification runner 1.0.0-F171.0 (tools/fq171): F171 rules over the unchanged F170 .. F160 rules (v171_* stages,
SX-ACC-1.7.1-1 = the SEALED SX-ACC-1.7.0-1 + X171, ATA adapter 0.12.1 with the contract and runtime rule unchanged, PF records
unchanged, perf / offline REQUIRED), the generated F171 tools = the token port of tools/fq170, the assembled runner (stage lists,
per-stage root rule, contained stage loop, sealed attempts, final manifest and clean preflight), the measured assembly depth (no level
added), the offline contract and its rehearsal, and PERF171-REV-1 (target and optional block to be confirmed by the owner).
Synthetic data only; the published v1.5.1 runner ZIP (SX_F151_RUNNER_ZIP) and the sealed v1.6.3 offline contract
(SX_F163_OFFLINE_SEALED) are used when available (declared skips otherwise)."""
from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FQ = ROOT / "tools" / "fq171"
FQ170 = ROOT / "tools" / "fq170"


def _isolation_module():
    spec = importlib.util.spec_from_file_location("_sx_runner_isolation", Path(__file__).resolve().with_name("runner_isolation.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_ISO = _isolation_module()
_DIRS = [ROOT / "tools" / d for d in ("fq171", "fq170", "fq163", "fq162", "fq161", "fq160")]
_RESTORE = _ISO.prefer_source(ROOT / "tools", _DIRS)
import f171_rules as R  # noqa: E402
import port_f171 as P  # noqa: E402
import f170_root as FR  # noqa: E402
import f170_rules as R170  # noqa: E402  (the same module object f171_rules reads)

_ISO.assert_source([R, P, FR, R170], ROOT / "tools")


@pytest.fixture(scope="module", autouse=True)
def _put_back_preloaded_runner_modules():
    restore = _ISO.prefer_source(ROOT / "tools", _DIRS)
    yield
    restore()
    _RESTORE()


F151_ZIP = os.environ.get("SX_F151_RUNNER_ZIP", r"E:\sx_v160_work\in\References\StatExplore-1.5.1-Qualification-Runner.zip")
F163_OFFLINE = os.environ.get("SX_F163_OFFLINE_SEALED", r"E:\q3\contracts\offline_f163.json")
EVIDENCE_BINDING = ROOT / R.EVIDENCE_V170_BINDING
EVIDENCE_MANIFEST = ROOT / R.EVIDENCE_V170_MANIFEST
V171_CONTRACT_COPY = ROOT / "tests" / "fixtures" / "v180" / "contract_SX-ACC-1.7.1-1.py"     # v1.8.0 successor: byte copy of ce067660
V170_CONTRACT_COPY = ROOT / "tests" / "fixtures" / "v171" / "contract_SX-ACC-1.7.0-1.py"     # byte copy of 3d2316f9


def _sha(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def _inherited() -> dict:
    return json.loads((FQ / "inherited" / "acceptance_f170.json").read_text(encoding="utf-8"))


def _new(inh: dict) -> dict:
    """SX-ACC-1.7.1-1 in contract_from_module layout: the inherited contract + X171 (synthetic, independent of src)."""
    n = {k: copy.deepcopy(v) for k, v in inh.items() if k != "status"}
    n["contract"] = "SX-ACC-1.7.1-1"
    n["inventory"]["X171"] = list(R.X171_IDS)
    n["case_fixtures"]["X171"] = []
    return n


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


# ---- stage rules, identity ---------------------------------------------------------------------------------------------
def test_F171_stage_rules_new_and_inherited_unchanged():
    assert R.suite_stage("tests/test_v171_kit_fq171.py") == "v171_kit" and R.suite_stage("tests/test_v171_num_x.py") == "v171_num"
    assert R.suite_stage("tests/test_v171_zzz.py") == "v171_other" and R.suite_stage("tests/test_v170_kit.py") == "v170_kit"
    assert R.suite_stage("tests/test_gui.py") is None
    files = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "tests").glob("test_*.py"))
    g = R.suite_groups(files)
    assert R.check_suite_files(g) == len(files)
    assert not g["v171_other"] and not g["v170_other"] and not g["v164_other"], (g["v171_other"], g["v170_other"])
    assert all(g[f"v171_{w}"] for w in R.WS171 if w not in R.PENDING_WS171), "a merged v171 stage is empty"
    assert set(R.PENDING_WS171) <= {"num", "pre", "stop"}                               # integrator sets () after the merge
    old = [f for f in files if not f.startswith("tests/test_v171_")]                     # no inherited file moves
    assert {k: v for k, v in g.items() if not k.startswith("v171_")} == R170.suite_groups(old)
    bad = copy.deepcopy(g); bad["suite_g1"].append(g["v171_kit"][0])
    with pytest.raises(R.Refused, match="ROSTER_DUPLICATE_ROW"):
        R.check_suite_files(bad)


def test_F171_identity_ancestry_pins_and_dispositions():
    assert (R.VERSION, R.PREDECESSOR, R.CANDIDATE_VERSION, R.SOURCE_ROOT) == ("1.0.0-F171.0", "1.0.0-F170.0", "1.7.1", "statexplore-1.7.1")
    assert R.ANCESTORS["v1.7.0"] == "3d2316f9c3df75801374d7aa395372003e86a318" and set(R170.ANCESTORS.items()) <= set(R.ANCESTORS.items())
    assert R.SOURCE_PINS == {**R170.SOURCE_PINS, **R170.SOURCE_PINS_NEW}
    for rel, prefix in R.SOURCE_PINS.items():                                          # worker.R and every R lock unchanged
        assert _sha(ROOT / rel).startswith(prefix), rel
    assert all(v["status"] == "REQUIRED" and "never DEFERRED" in v["basis"] and "v1.7.1" in v["basis"] for v in R.DISPOSITIONS.values())
    assert "TO BE CONFIRMED BY THE OWNER" in R.DISPOSITIONS["perf"]["basis"] and "OWN-170-10" in R.DISPOSITIONS["offline"]["basis"]
    A = R.ATA_REFERENCE
    assert (A["adapter"], A["contract"], A["runtime_rule"], A["packages"]) == ("0.12.1", "ATA-CONTRACT-1.11.0", "CANDIDATE_INVENTORY_1.7.0", 163)
    assert (A["inherited_configured_inventory"], A["configured_inventory_min"], A["pilot_kit_dir"]) == (492, 500, "StatExplore-1.7.1-ATA-Pilot-Kit")
    n = len(re.findall(r"^    def test_", (ROOT / "qa/ata_adapter/tests/test_v0121.py").read_text(encoding="utf-8"), re.M))
    assert n == R.ATA_V0121_TESTCASES                                                    # the minimum counts exactly the new file
    code = ("import sys; sys.path.insert(0, sys.argv[1]); from controller import adapter as A; from controller import review as V; L = V.LEGACY.get('0.12.1'); "
            "print(*((L['controller_digest'], '0.12.1') if L else (A.controller_digest(), A.ADAPTER_VERSION)))")   # v1.8.0 successor: 0.12.1 is a legacy adapter, its digest is pinned there
    p = subprocess.run([sys.executable, "-B", "-c", code, str(ROOT / "qa/ata_adapter")], capture_output=True, text=True, timeout=120)
    assert p.stdout.split() == [A["controller_source_digest"], "0.12.1"], p.stdout + p.stderr[-500:]
    assert (R.PF0191_SHA256, R.PF130_V162_SHA256, R.PF0192_PENDING) == (R170.PF0191_SHA256, None, R170.PF0192_PENDING)
    assert R.ARCHIVES["portable"] == "StatExplore-1.7.1-portable.zip" and R.ARCHIVES["source"] == "statexplore-1.7.1-source.zip"
    assert R.Q2_SUITES == {**R170.Q2_SUITES, "q2_v171_pre": ("pre",), "q2_v171_num": ("num",), "q2_v171_stop": ("stop",)}
    assert R.S170_IDS == R170.S170_IDS and R.r_lib_extra is R170.r_lib_extra              # inherited names resolve through __getattr__


def test_F171_v170_reference_is_the_sealed_v170_binding():
    assert _sha(EVIDENCE_BINDING) == R.V170_REFERENCE["binding_sha256"]
    b, V = json.loads(EVIDENCE_BINDING.read_text(encoding="utf-8")), R.V170_REFERENCE
    assert b["runner"] == V["runner"] and b["candidate"]["build_commit"] == V["build_commit"] == R.ANCESTORS["v1.7.0"]
    assert tuple(b["inputs"][k]["sha256"] for k in ("portable", "source", "acceptance_fixtures", "ata")) == \
        (V["portable_sha256"], V["source_sha256"], V["kit_sha256"], V["ata_kit_sha256"])
    assert b["contract_files"]["contracts/acceptance_f170.json"] == V["acceptance_contract_sha256"] == R.INHERITED_ACCEPTANCE_SHA256
    assert b["offline"]["contract_sha256"] == V["offline_contract_sha256"]
    assert {k: b["ata"][k] for k in V["ata"]} == V["ata"] and {k: b["runtime_inventory"][k] for k in V["runtime_inventory"]} == V["runtime_inventory"]
    assert (b["acceptance_kit"]["checks"], b["acceptance_kit"]["measurements"]) == (532, 12)


# ---- acceptance rule ---------------------------------------------------------------------------------------------------
def test_F171_inherited_contract_is_the_sealed_v170_contract():
    p = FQ / "inherited" / "acceptance_f170.json"
    listed = dict(ln.split("  ", 1)[::-1] for ln in EVIDENCE_MANIFEST.read_text(encoding="utf-8").splitlines() if ln.strip())
    assert _sha(p) == R.INHERITED_ACCEPTANCE_SHA256 == listed["contracts/acceptance_f170.json"]
    assert listed["BINDING_F170.json"] == R.V170_REFERENCE["binding_sha256"]
    inh = _inherited()
    assert inh["status"] == "BOUND" and inh["contract"] == "SX-ACC-1.7.0-1" and inh["inventory"]["S170"] == R.S170_IDS
    f163 = json.loads((FQ170 / "inherited" / "acceptance_f163.json").read_text(encoding="utf-8"))   # the F170 rule accepts it: chain intact
    assert R170.check_acceptance_contract({k: v for k, v in inh.items() if k != "status"}, f163)["checks"] == 532
    new = R.contract_from_module(_load(V170_CONTRACT_COPY, "sx_contract_3d2"))                      # regeneration from the 3d2316f9 contract.py
    cf = new.pop("case_fixtures"); new.pop("case_order", None)
    assert (json.dumps({"status": "BOUND", **new, "case_fixtures": cf}, indent=1, sort_keys=True) + "\n").encode("utf-8") == p.read_bytes()


def test_F171_acceptance_rule_positive_and_red(monkeypatch):
    inh = _inherited()
    assert R.check_acceptance_contract(_new(inh), inh) == {"checks": 551, "measurements": 12, "inherited_checks": 532, "new": {"X171": 19}}
    X, reds = list(R.X171_IDS), []

    def red(mut):
        n = _new(inh); mut(n); reds.append(n)
    red(lambda n: n["inventory"]["S170"].__setitem__(0, "S170.changed"))                     # inherited id changed
    red(lambda n: n["inventory"].__setitem__("X171", X[:-1]))                                # an id missing
    red(lambda n: n["inventory"].__setitem__("X171", X[1:] + X[:1]))                         # order
    red(lambda n: n["measurements"].__setitem__("X171", ["X171.t_s"]))                       # a measurement
    red(lambda n: n["inventory"].__setitem__("Y171", ["Y171.a"]))                            # another new case
    red(lambda n: n["fixtures"].__setitem__("StatExplore_Test48D_GEE.csv", "0" * 64))         # inherited fixture pin
    red(lambda n: n["fixtures"].__setitem__("X171_extra.csv", "0" * 64))                     # undeclared fixture pin
    red(lambda n: n["case_fixtures"].__setitem__("X171", ["StatExplore_Test48D_GEE.csv"]))    # undeclared fixture use
    red(lambda n: n.__setitem__("contract", "SX-ACC-1.7.0-1"))
    red(lambda n: n["inventory"].pop("S170"))
    for bad in reds:
        with pytest.raises(R.Refused, match="CONTRACT_MISMATCH"):
            R.check_acceptance_contract(bad, inh)
    with pytest.raises(R.Refused, match="CONTRACT_MISMATCH"):
        R.check_acceptance_contract(_new(inh), {**inh, "contract": "SX-ACC-1.6.3-1"})
    monkeypatch.setitem(R.NEW_CASE_IDS, "X171", [])
    with pytest.raises(R.Refused, match="UNBOUND_PLACEHOLDER"):
        R.check_acceptance_contract(_new(inh), inh)


def test_F171_acceptance_rule_against_the_kit_case_and_contract():
    from statexplore.acceptance import cases_v171
    C = _load(V171_CONTRACT_COPY, "sx_contract_171")                                     # v1.8.0 successor: the live contract is SX-ACC-1.8.0-1
    assert list(cases_v171.CHECK_IDS["X171"]) == R.X171_IDS and C.CONTRACT_VERSION == "SX-ACC-1.7.1-1"
    res = R.check_acceptance_contract(R.contract_from_module(C), _inherited())
    assert (res["checks"], res["measurements"]) == (551, 12)


# ---- generated tools = port of tools/fq170 ---------------------------------------------------------------------------------
def test_F171_tools_are_exactly_the_port_of_fq170():
    assert P.check() == [], "run: python tools/fq171/port_f171.py --write, then review the diff"
    history = (r"F170: \+ q2_v164_aud163, q2_v170_oracle|F170 \(LATER\.md INFRA\)|F170: give it TWICE|F170: CANDIDATE_INVENTORY_1\.7\.0 -> 170|"
               r"'v170_'|v170_other|PENDING_WS170|r/library_v170|SX-ACC-1\.7\.0-1 contract file changed|OWN-170-\d\d|v1\.7\.0 additions|"
               r"tools/fq170/mk_owner_bundle_f170\.py \(unchanged\)|estimates carried from v1\.7\.0|f170_proc|f170_root")
    for dst in [*P.TOOL_FILES.values(), *P.DEV_FILES.values()]:
        t = (FQ / dst).read_text(encoding="utf-8")
        assert sum("GENERATED by tools/fq171/port_f171.py" in ln for ln in t.splitlines()[:35]) == 1 and "GENERATED by tools/fq170" not in t, dst
        t = re.sub(history, "", re.sub(r"(?m)^(#|rem) GENERATED by .*$", "", t))
        left = re.findall(r".{0,30}(?:f170|F170|fq170|SX170|sx170|v170|1\.7\.0(?!-)).{0,20}", t)
        assert not left, (dst, left[:3])                                                  # no old runtime name
    off = (FQ / "f171_offline.py").read_text(encoding="utf-8")
    assert "PREFIX = 'SX171-OFFLINE-'" in off and "offline_f171.json" in off and "SX171_Offline_Firewall.ps1" in off
    ps1 = (FQ / "offline" / "SX171_Offline_Firewall.ps1").read_text(encoding="utf-8")
    assert '$RulePrefixRoot = "SX171-OFFLINE-"' in ps1 and '$StageVersion = "1.0.0-F171.0"' in ps1
    rf = (FQ / "roster_freeze_f171.py").read_text(encoding="utf-8")
    assert "'v170_', 'v171_'" in rf and "R.PENDING_WS171" in rf and "'v171_other'" in rf
    import port_f170
    assert port_f170.check() == []                                                     # the sources are the checked F170 port


# ---- root rule -----------------------------------------------------------------------------------------------------------
def test_F171_root_rule_and_measured_depth(tmp_path_factory):
    assert {k: v for k, v in R.STAGE_DEPTH.items() if k != "v171_kit"} == R170.STAGE_DEPTH
    assert R.STAGE_DEPTH["v171_kit"] == FR.stage_depth_of("Q1", "v171_kit", "fq1710", 227) == 252
    nested = {R.suite_stage(p.relative_to(ROOT).as_posix()) for p in (ROOT / "tests").glob("test_*.py")
              if re.search(r"mk_runner|measure_assembly", p.read_text(encoding="utf-8", errors="replace"))}
    assert nested <= set(R.STAGE_DEPTH) | {None}, nested                              # every test that assembles a runner has a depth
    q1 = list(R.SOURCE_STAGES)
    assert R.root_limit(q1)[0] == 6 and R.root_limit(R.Q2_NEW_F171 + ["frozen_acceptance"]) == (20, None)
    assert R.root_limit(("PERF", "PERFNEW", "OFFLINE")) == (20, None)
    assert R.root_problem(R.TARGET_ROOT, q1) is None and len(R.TARGET_ROOT) <= 6
    assert "stage v171_kit creates paths of 260 characters" in R.root_problem("E:\\abcd", ["v171_kit"])
    assert "stage" in R.root_length_problem("E:\\sx171fq") and R.root_problem("E:\\" + "x" * 18, ["suite_g1"]) is not None
    if not Path(F151_ZIP).is_file():
        pytest.skip("declared skip: SX_F151_RUNNER_ZIP (published v1.5.1 runner) not available")
    m = FR.measure_assembly(FQ, "mk_runner_f171", F151_ZIP, tmp_path_factory.mktemp("fq171"))
    assert m["rc"] == 0 and m["rel_len"] == 227, m                                     # measured: no folder level added over F170


# ---- suite of record, binding helpers -------------------------------------------------------------------------------------
def test_F171_suite_of_record_passes_both_addition_libraries(tmp_path):
    import mk_suite_of_record_f171 as S171
    app, work, a, b = tmp_path / "StatExplore", tmp_path / "w", r"E:\lib\library_v160", r"E:\lib\library_v170"
    assert f'set "STATEXPLORE_R_LIB_EXTRA={a};{b}"' in S171.runtime_lines(app, work, [a, b])
    for bad in ([a], [a, a], [], None):
        with pytest.raises(R.Refused, match="BINDING_MALFORMED"):
            S171.runtime_lines(app, work, bad)
    bat = S171.render_bat(tmp_path / "src", work, "python.exe", {"suite_g1": []}, None, app, [a, b])
    assert "v1.7.1 suite of record (runner 1.0.0-F171.0)" in bat and "check_junit_f171.py" in bat


def test_F171_groups_contracts_q2_selections(tmp_path):
    import bind_f171 as BF
    src = tmp_path / "src"; (src / "tests").mkdir(parents=True)
    col = {st: {"exit": 0, "selected": [], "canonical": [], "excluded_real_data": [], "files": {}} for st in R.SOURCE_STAGES}
    for f, st in (("tests/test_alpha.py", "suite_g1"), ("tests/test_v170_oracle.py", "v170_oracle"), ("tests/test_v171_pre_cov.py", "v171_pre"),
                  ("tests/test_v171_num_ml.py", "v171_num"), ("tests/test_v171_num_ordinal.py", "v171_num"), ("tests/test_v171_rec_x.py", "v171_rec")):
        (src / f).write_text("def test_a():\n    pass\n")
        col[st]["files"][f] = R.sha(src / f); col[st]["canonical"].append(f + "::test_a"); col[st]["selected"].append(f + "::test_a")
    decl = tmp_path / "decl.json"; decl.write_text(json.dumps({"version": "F160-SKIPS/1", "skips": []}))
    _g, suites, total, skips = BF.groups_contracts(col, R.load_declared(decl), src)
    s = suites["suites"]
    assert (total, skips) == (6, 0) and s["q2_v171_pre"]["synthetic_canonical"] == ["tests/test_v171_pre_cov.py::test_a"]
    assert sorted(s["q2_v171_num"]["synthetic_canonical"]) == ["tests/test_v171_num_ml.py::test_a", "tests/test_v171_num_ordinal.py::test_a"]
    assert s["q2_v170_oracle"]["synthetic_canonical"] == ["tests/test_v170_oracle.py::test_a"] and s["v171_rec"]["tests"] == 1


def test_F171_stage_inventory_q1_q2():
    import mk_runner_f170 as MR170
    import mk_runner_f171 as MR
    inv, old = MR.stage_inventory(), MR170.stage_inventory()
    assert inv["Q1"] == old["Q1"] + R.V171_STAGES and inv["Q2"] == old["Q2"] + ["q2_v171_pre", "q2_v171_num", "q2_v171_stop"]
    assert (len(inv["Q1"]), len(set(inv["Q1"])), len(inv["Q2"]), len(set(inv["Q2"]))) == (97, 97, 48, 48)
    keep = {k: v for k, v in old["stages"].items() if k not in MR.REBOUND_F171}
    assert {k: v for k, v in inv["stages"].items() if k in keep} == keep
    assert all(v["status"] == "REQUIRED" for v in inv["separate_rounds"].values()) and "PERF171-REV-1" in inv["separate_rounds"]["PERF"]["protocol"]
    assert "X171" in inv["stages"]["frozen_acceptance"]["change"] and "500" in inv["stages"]["ata_configured"]["change"]
    assert inv["host_path"]["root_limit"] == 6 and "measured depth 252" in inv["stages"]["v171_kit"]["what"]


def test_F171_manifest_rules_on_a_synthetic_folder(tmp_path):
    d = tmp_path / "r"
    for rel, data in (("a.py", "1"), ("contracts/offline_f171.json", "{}"), ("BINDING_F171.json", "{}"), ("Q1/x/out.txt", "run"),
                      ("Results/SX.zip", "z"), ("OfflineRuns/Session_x/s.json", "o"), ("sub/__pycache__/a.pyc", "c"),
                      ("RUNNER_SHA256SUMS_F170.txt", "history")):
        (d / rel).parent.mkdir(parents=True, exist_ok=True); (d / rel).write_text(data)
    assert R.manifest_rows(d) == ["BINDING_F171.json", "RUNNER_SHA256SUMS_F170.txt", "a.py", "contracts/offline_f171.json"]
    assert R.manifest_problems(d) == [f"{R.MANIFEST_FINAL} missing (run bind_f171.py manifest after binding / sealing)"]
    (d / R.MANIFEST_FINAL).write_text(R.manifest_text(d), encoding="utf-8")
    assert R.manifest_problems(d) == []
    (d / "STOP_F171").write_text("x")                                                  # a leftover operator stop file is reported
    assert R.manifest_problems(d) == ["present but unlisted: STOP_F171"]


# ---- offline contract / rehearsal, performance protocol ------------------------------------------------------------------------
def test_F171_offline_contract_and_rehearsal(tmp_path):
    import f171_offline as O
    import mk_offline_f171 as MOF
    import mk_offline_rehearsal_f171 as MO
    assert MOF.main(["--check"]) == 0
    c = json.loads((FQ / "contracts" / "offline_f171.json").read_text(encoding="utf-8"))
    src = json.loads((FQ170 / "contracts" / "offline_f170.json").read_text(encoding="utf-8"))
    assert (c["contract"], c["version"], c["rule_prefix"], c["status"]) == ("offline_f171", R.VERSION, O.PREFIX, "PREDECLARED_UNBOUND")
    holes = O.unbound_paths({k: v for k, v in c.items() if not k.startswith("reference_")})
    assert sorted(holes) == sorted(O.unbound_paths({k: v for k, v in src.items() if not k.startswith("reference_")})) and len(holes) == 9
    assert O.kit_cases(c)[-2:] == ["S170", "X171"] and {k: v for k, v in c["kit"]["v160_cases"].items() if k != "aud170_preflight"} == src["kit"]["v160_cases"]
    for k in ("probe", "state_record", "monitor", "gui_launch_observe_s", "timeouts_s", "workload_steps", "elevation", "known_limitation", "rule_scope", "programs_rule"):
        assert c[k] == src[k], k                                                          # the method is unchanged
    assert c["pass_rule"] == src["pass_rule"].replace("f170_offline", "f171_offline").replace("SX170", "SX171")
    assert "OWNER_DEFERRED, never a pass" in c["decision"]
    assert c["reference_programs_v170"] == json.loads(EVIDENCE_BINDING.read_text(encoding="utf-8"))["offline"]["programs"]
    junk = tmp_path / "x.json"; junk.write_text("{}")
    with pytest.raises(SystemExit, match="ARCHIVE_HASH_MISMATCH"):
        MO.build(junk)
    if not Path(F163_OFFLINE).is_file():
        pytest.skip("declared skip: SX_F163_OFFLINE_SEALED (the sealed v1.6.3 offline contract, private runner) not available")
    h = MO.build(Path(F163_OFFLINE))
    O.require_bound(h)
    assert h["status"] == "REHEARSAL" and h["kit"]["id"] == "SX-ACC-1.6.3-1" and not {"S170", "X171"} & set(O.kit_cases(h))
    assert h["ps1_sha256"] == _sha(FQ / "offline" / "SX171_Offline_Firewall.ps1") and "never a v1.7.1 G4 result" in h["rehearsal_basis"]["note"]
    assert not O.workload_problems({"ok": True, "steps": {s: {"ok": True} for s in h["workload_steps"]} | {"kit_subset": {"ok": True, "requested": O.kit_cases(h)}}}, h)


def test_F171_perf_protocol_is_perf170_rev1_with_target_v171_to_be_confirmed():
    import mk_perf_protocol_f171 as MP
    assert MP.main(["--check"]) == 0
    T = ROOT / "tools"
    rev, old, opt = (json.loads((T / n).read_text(encoding="utf-8")) for n in ("perf_protocol_v171_rev1.json", "perf_protocol_v170_rev1.json",
                                                                               "perf_protocol_v171_rev1_opt_v163.json"))
    assert rev["id"] == "PERF171-REV-1" and rev["basis"]["PERF170-REV-1"]["sha256"] == _sha(T / "perf_protocol_v170_rev1.json")
    same = lambda d: {k: v for k, v in d["matched"].items() if k not in ("artifacts", "candidate")}      # noqa: E731
    assert same(rev) == same(old) and rev["matched"]["artifacts"] == ["v140", "v150", "v151", "v171"] and rev["matched"]["candidate"] == "v171"
    assert rev["baselines_verified"] == old["baselines_verified"] and rev["gate_rule"] == old["gate_rule"]
    assert rev["new_workloads"]["timed"]["ids"] == old["new_workloads"]["timed"]["ids"] and rev["new_workloads"]["smoke_only"] == old["new_workloads"]["smoke_only"]
    assert [w["estimate_h"] for w in rev["attended_timing_v171"]["windows"]] == [w["estimate_h"] for w in old["attended_timing_v170"]["windows"]]
    conf = {c["id"]: c["status"] for c in rev["pending_owner_confirmations"]}
    assert set(conf) == {"PERF171-C1", "PERF171-C2"} and all("TO BE CONFIRMED BY THE OWNER" in v for v in conf.values())
    assert "TO BE CONFIRMED BY THE OWNER" in rev["optional_historical_block"]["status"] and "TO BE CONFIRMED BY THE OWNER" in opt["decision"]
    assert opt["artifacts"] == rev["optional_historical_block"]["artifacts"] == old["optional_historical_block"]["artifacts"]
    sys.path.insert(0, str(T))
    import sx_bench_frozen as H
    for f, labels, prim, rpb in (("perf_protocol_v171_rev1.json", ["v140", "v150", "v151", "v171"], "v151", 7),
                                 ("perf_protocol_v171_rev1_opt_v163.json", ["v163", "v171"], "v163", 10)):
        a = argparse.Namespace(protocol_revision=str(T / f), candidate="v171", warmup=2, reps=20, reps_per_block=rpb, seed=20261214, max_attempts=30)
        assert H.check_protocol_revision(a, labels, prim)["id"].startswith("PERF171-REV-1")
        a.candidate = "v170"
        with pytest.raises(SystemExit, match="PROTOCOL_REVISION"):
            H.check_protocol_revision(a, labels, prim)


# ---- assembled runner --------------------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def runner(tmp_path_factory):
    """The assembled F171 runner, assembled in a fresh interpreter from the explicit source path (FREEZE162-05)."""
    if not Path(F151_ZIP).is_file():
        pytest.skip("declared skip: SX_F151_RUNNER_ZIP (published v1.5.1 runner) not available")
    folder, _info = _ISO.assemble(FQ, "mk_runner_f171", F151_ZIP, tmp_path_factory.mktemp("fq171"))
    return folder


def _py(runner, code, timeout=300):
    return subprocess.run([sys.executable, "-B", "-c", code], cwd=runner, capture_output=True, text=True, timeout=timeout)


def _merged(runner):
    """The runner as assembled after the integration: PENDING_WS171 is () (a no-op once that is true in the tree)."""
    p = runner / "f171_rules.py"
    old = _sha(p); t = re.sub(r"(?m)^PENDING_WS171 = \(.*?\)", "PENDING_WS171 = ()", p.read_text(encoding="utf-8"))
    p.write_text(t, encoding="utf-8", newline="\n")
    m = runner / R.MANIFEST_ASSEMBLY
    m.write_text(m.read_text(encoding="utf-8").replace(f"{old}  f171_rules.py", f"{_sha(p)}  f171_rules.py"), encoding="utf-8", newline="\n")


def _bind(runner, *args):
    return subprocess.run([sys.executable, "-B", "bind_f171.py", *args], cwd=runner, capture_output=True, text=True, timeout=300)


def test_F171_runner_modules_wiring_stage_lists_and_refusals(runner):
    code = ("import sys, json, copy; sys.path.insert(0, '.'); import f171, f171_stages as s, combined as c, runner as rn, f170_proc\n"
            "inv = json.load(open('contracts/stage_inventory_f171.json'))\n"
            "out = [f171.VERSION, f171.PREDECESSOR, c.Q1 == inv['Q1'], c.Q2 == inv['Q2'], c.LABEL, sorted(f171.NEW_CASE_IDS),\n"
            "       f171.INHERITED_CONTRACT_FILE, set(f171.V171_STAGES) <= set(s.SOURCE_SUITE_STAGES),\n"
            "       'q2_v171_pre' in s.Q2_SUITES, 'q2_v171_num' in s.Q2_SUITES, f171.STOP_FILE]\n"
            "for rnd in ('Q1', 'Q2', 'PERF', 'OFFLINE'):\n"
            "    try: f171.require_bound(rnd); out.append('ran')\n"
            "    except f171.Refused as e: out.append(e.reason)\n"
            "b = copy.deepcopy(f171.B); b['offline']['disposition'] = {'status': 'DEFERRED_OWNER_APPROVED'}\n"
            "try: f171.offline_deferred(b); out.append('deferred-accepted')\n"
            "except f171.Refused as e: out.append(e.reason)\n"
            "out += [f171.root_problem('E:\\\\q8', c.Q1), f171.root_problem('E:\\\\sx171fq', c.Q1), f171.root_problem('E:\\\\sx171fq', c.Q2)]\n"
            "out += [rn.local_manifest(), 'f170_proc.run_tree' in rn.command.__doc__, f171.check_acceptance_contract.__doc__.split(':')[0]]\n"
            "print(json.dumps(out))\n")
    p = _py(runner, code)
    assert p.returncode == 0, p.stderr[-2000:]
    o = json.loads(p.stdout.strip().splitlines()[-1])
    assert o[:11] == ["1.0.0-F171.0", "1.0.0-F170.0", True, True, "SX_F171", ["X171"], "contracts/acceptance_f170.json", True, True, True, "STOP_F171"]
    assert o[11:16] == ["UNBOUND_PLACEHOLDER"] * 4 + ["BINDING_MALFORMED"]
    assert o[16] is None and "creates paths of" in o[17] and o[18] is None
    assert o[19] >= 170 and o[20] is True and o[21] == "SX-ACC-1.7.1-1"
    combined = (runner / "combined.py").read_text(encoding="utf-8")
    assert "f171.stage_loop(selected,s,e,save,dispatch,a.retry_blocked,r.live_stat_processes)" in combined and "f171.seal_round(e,z)" in combined
    assert "v1.7.1 corrective-candidate" in combined and "f170." not in combined.replace("f170_proc", "")
    for f in ("f170_root.py", "f170_proc.py", "f170_rules.py"):
        assert (runner / f).read_bytes() == (FQ170 / f).read_bytes(), f                  # inherited modules unchanged
    for f in ("f170.py", "f163.py", "bind_f170.py", "binding_F170.diff", "binding_F171.diff", "RUNNER_SHA256SUMS_F170_ASSEMBLY.txt",
              "SHA256SUMS_F170.txt", "contracts/acceptance_f163.json", "contracts/acceptance_f170.json", "contracts/offline_f171.json"):
        assert (runner / f).is_file(), f
    assert not (runner / "BINDING_F170.json").exists() and _sha(runner / "contracts/acceptance_f170.json") == R.INHERITED_ACCEPTANCE_SHA256
    sums = [ln.split("  ", 1) for ln in (runner / R.MANIFEST_ASSEMBLY).read_text(encoding="utf-8").splitlines()]
    assert sums and all(_sha(runner / n) == h for h, n in sums)


_LOOP = r'''
import sys, json, os, threading, time, subprocess
sys.path.insert(0, '.')
import f171, runner as rn, f170_proc as P
from pathlib import Path
e = Path(sys.argv[1]) / 'Session'; e.mkdir(parents=True)
s = {'stages': {}}
save = lambda: (e / 'session.json').write_text(json.dumps(s, default=str))
child = ("import subprocess, sys, time\n"
         "kids = [subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)']) for _ in range(2)]\n"
         "open(sys.argv[1], 'w').write(' '.join(str(k.pid) for k in kids)); time.sleep(120)\n")
pidf = Path(sys.argv[1]) / 'pids.txt'
mode = {'n': 0}
def dispatch(name, d):
    mode['n'] += 1
    if name == 'boom':
        raise RuntimeError('stage error (synthetic)')
    if mode['n'] == 1:
        p = rn.command([sys.executable, '-c', child, pidf], d / 'execution.log', d, dict(os.environ), 300)
    else:
        p = rn.command([sys.executable, '-c', 'print(1)'], d / 'execution.log', d, dict(os.environ), 300)
    return {'status': 'PASS_WITHIN_SCOPE' if p['exit'] == 0 else 'REVIEW_REQUIRED', 'process': p}
stop = Path(f171.ROOT) / f171.STOP_FILE
def trigger():
    while not pidf.exists(): time.sleep(0.1)
    time.sleep(0.5); stop.write_text('x')
threading.Thread(target=trigger, daemon=True).start()
out = {}
f171.stage_loop(['st', 'later'], s, e, save, dispatch, False)
kids = [int(x) for x in pidf.read_text().split()]
time.sleep(0.5)
out['first'] = {k: s['stages']['st'].get(k) for k in ('status', 'interrupted', 'evidence', 'attempt_sums_sha256')}
out['later_started'] = 'later' in s['stages']; out['operator_stop'] = bool(s.get('operator_stop'))
out['kids_dead'] = not any(P.pid_alive(k) for k in kids)
try:
    f171.stage_loop(['st'], s, e, save, dispatch, True); out['refused_with_stop'] = False
except ValueError as x:
    out['refused_with_stop'] = 'STOP_F171' in str(x)
stop.unlink()
f171.stage_loop(['st', 'later', 'boom'], s, e, save, dispatch, True)
out['second'] = {k: s['stages']['st'].get(k) for k in ('status', 'evidence')}
out['prior'] = [x['evidence'] for x in s['stages']['st']['prior_attempts']]
out['boom'] = (s['stages']['boom']['status'], bool(s['stages']['boom'].get('attempt_sums_sha256')))
out['verify'] = f171.verify_attempts(e, s['stages'])
z = Path(sys.argv[1]) / 'R.zip'
seal = f171.seal_round(e, z)
out['seal'] = (seal['status'], P.verify_sealed(z) > 0)
print(json.dumps(out))
'''


def test_F171_runner_source_stage_counts_open_deviations_apart(runner, tmp_path):
    """The assembled runner's own skip reconciliation and source-suite stage (pytest replaced by a prepared JUnit file)."""
    code = r'''
import sys, json
sys.path.insert(0, '.')
import f171_stages as s, runner as rn
from pathlib import Path
work = Path(sys.argv[1]); out = {}
OPEN, SKIP = 'tests/test_v171_num_x.py::test_a[p1]', 'tests/test_v171_num_x.py::test_s'
spec = {'files': {}, 'synthetic_canonical': [OPEN, SKIP, 'tests/test_v171_num_x.py::test_ok'], 'excluded_real_data': [],
        'declared_skips': {OPEN: '[OPEN_DEVIATION] NUM-3 OWN-171-11: text', SKIP: '[RUNTIME_CONDITION] text'}}
s.suite_spec = lambda name: spec
why = 'OPEN DEVIATION NUM-3, owner decision OWN-171-11 (not a pass): x'
def command(args, log, cwd, env, timeout):
    d = Path(log).parent
    (d / 'collection.json').write_text(json.dumps({'canonical': spec['synthetic_canonical'], 'excluded_real_data': [],
                                                    'selected': spec['synthetic_canonical']}))
    (d / 'junit.xml').write_text('<testsuites><testsuite>' + ''.join(
        f'<testcase classname="tests.test_v171_num_x" name="{n}">{x}</testcase>' for n, x in
        (('test_a[p1]', kind), ('test_s', '<skipped type="pytest.skip" message="m"/>'), ('test_ok', ''))) + '</testsuite></testsuites>')
    return {'exit': 0, 'timeout': False, 'owned_descendants_remaining_before_cleanup': []}
rn.command = s.r.command = command
c = {'source': work, 'env': {'STATEXPLORE_HRS': str(work / 'none')}, 'rscript': 'r', 'rlib': 'l', 'exe': work / 'x.exe', 'work': work}
for label, kind in (('xfail', f'<skipped type="pytest.xfail" message="{why}"/>'), ('passed', ''), ('skip', f'<skipped type="pytest.skip" message="{why}"/>'),
                    ('other', '<skipped type="pytest.xfail" message="z"/>'), ('ordinary', '<skipped type="pytest.xfail" message="z"/>')):
    if label == 'ordinary':              # the same xfail declared as an ordinary skip (pytest.xfail() in the body)
        spec['declared_skips'][OPEN] = '[RUNTIME_CONDITION] text'
    d = work / label; d.mkdir(parents=True)
    r = s.v150_suite('v171_num', c, d)
    out[label] = [r['status'], r['counts'], r['declared_skips'], r['actual_skips'], r['skips_reconciled'], sorted(r['open_deviations'])]
print(json.dumps(out))
'''
    p = subprocess.run([sys.executable, "-B", "-c", code, str(tmp_path / "w")], cwd=runner, capture_output=True, text=True, timeout=300)
    assert p.returncode == 0, p.stderr[-2500:]
    o = json.loads(p.stdout.strip().splitlines()[-1])
    name = "tests.test_v171_num_x::test_a[p1]"
    assert o["xfail"] == ["REVIEW_REQUIRED", {"PASS": 1, "NOT_RUN": 1, "OPEN_DEVIATION": 1}, 1, 1, True, [name]]
    assert o["passed"][0] == "REVIEW_REQUIRED" and "OPEN_DEVIATION" not in o["passed"][1] and [o[k][4] for k in ("passed", "skip", "other", "ordinary")] == [False] * 4
    code = ("import sys, json; sys.path.insert(0, '.'); import f171_stages as s; from pathlib import Path; from f171_rules import HISTORY_XFAILS as H, junit_id\n"
            "f = Path(sys.argv[1]); c, n = junit_id(H[1]).split('::', 1)\n"
            "f.write_text(f'<testsuite><testcase classname=\"{c}\" name=\"{n}\"><skipped type=\"pytest.xfail\" message=\"h\"/></testcase></testsuite>')\n"
            "print(json.dumps([s.skip_reconcile(f, {H[1]: t})['reconciled'] for t in ('[SUPERSEDED] x', '[RUNTIME_CONDITION] x')]))")
    p = subprocess.run([sys.executable, "-B", "-c", code, str(tmp_path / "h.xml")], cwd=runner, capture_output=True, text=True, timeout=300)
    assert p.returncode == 0 and json.loads(p.stdout) == [True, False], p.stdout + p.stderr[-1500:]


def test_F171_runner_stage_loop_interrupt_resume_and_seal_in_the_assembled_runner(runner, tmp_path):
    """FREEZE163-03 wired: the assembled runner's own stage loop and runner.command (Job Object): an operator stop kills the
    whole stage tree (grandchildren included), seals the attempt, starts no further stage and refuses a resume while the stop
    file exists; the resume keeps the attempt append-only, a stage exception is sealed as adverse evidence, and the round is
    sealed with verify_attempts clean."""
    p = subprocess.run([sys.executable, "-B", "-c", _LOOP, str(tmp_path / "run")], cwd=runner, capture_output=True, text=True, timeout=600)
    assert p.returncode == 0, p.stdout[-2000:] + p.stderr[-3000:]
    o = json.loads(p.stdout.strip().splitlines()[-1])
    assert o["first"]["status"] == "BLOCKED_OR_INTERRUPTED" and o["first"]["interrupted"] == "OPERATOR_STOP" and o["first"]["attempt_sums_sha256"]
    assert not o["later_started"] and o["operator_stop"] and o["kids_dead"] and o["refused_with_stop"]
    assert o["second"]["status"] == "PASS_WITHIN_SCOPE" and o["second"]["evidence"].startswith("st/retry_") and o["prior"] == ["st"]
    assert o["boom"] == ["BLOCKED_OR_INTERRUPTED", True] and o["verify"] == [] and o["seal"] == ["SEALED", True]
    assert not (runner / "STOP_F171").exists()


def test_F171_runner_binding_layout_coverage_and_acceptance(runner):
    b = json.loads((runner / "BINDING_F171.json").read_text(encoding="utf-8"))
    assert (b["runner"], b["predecessor_runner"], b["binding_status"]) == (R.VERSION, R.PREDECESSOR, "UNBOUND")
    c = b["candidate"]
    assert c["version"] == "1.7.1" and c["source_root"] == "statexplore-1.7.1" and c["baseline_build_commit"].startswith("3d2316f9")
    assert [x[:7] for x in c["additional_ancestors"]] == ["45b4b87", "dc386fb", "e23cff2", "3b4309b", "2d8f5fd", "241076d", "fa919a9"]
    assert b["v170_reference"] == R.V170_REFERENCE and "v163_reference" in b and b["pf0192_pending"] == R.PF0192_PENDING
    K = b["acceptance_kit"]
    assert (K["contract"], K["inherited_contract"], K["new_cases"], K["expected_checks"]) == ("SX-ACC-1.7.1-1", "SX-ACC-1.7.0-1", ["X171"], 551)
    assert b["contract_files"]["contracts/acceptance_f170.json"] == R.INHERITED_ACCEPTANCE_SHA256
    sealed = json.loads(EVIDENCE_BINDING.read_text(encoding="utf-8"))
    assert (b["ata"]["adapter"], b["ata"]["contract"], b["ata"]["cases"]) == ("0.12.1", "ATA-CONTRACT-1.11.0", sealed["ata"]["cases"])
    assert b["runtime_inventory"]["rule"] == "CANDIDATE_INVENTORY_1.7.0" and b["host_path"]["q1_root_limit"] == 6
    left = [x for x in re.findall(r"[\w./]*(?:f170|F170)[\w./]*", json.dumps({k: v for k, v in b.items() if k not in ("v170_reference", "revision_note", "predecessor_runner")}))
            if x not in ("contracts/acceptance_f170.json", "RUNNER_SHA256SUMS_F170.txt", "F170")]
    assert not left, left                                                             # nothing still points at the F170 files
    p = _bind(runner, "coverage")
    assert p.returncode == 0 and "0 without an owning subcommand" in p.stdout, p.stdout[-800:]
    if R.PENDING_WS171:                                                                # nothing is bound before the integration
        p = _bind(runner, "acceptance", "--contract", str(V171_CONTRACT_COPY))
        assert p.returncode == 1 and "not merged" in p.stdout
        _merged(runner)
    p = _bind(runner, "acceptance", "--contract", str(V170_CONTRACT_COPY))              # the v1.7.0 contract is refused
    assert p.returncode == 1 and "CONTRACT_MISMATCH" in p.stdout
    p = _bind(runner, "acceptance", "--contract", str(V171_CONTRACT_COPY))
    assert p.returncode == 0, p.stdout + p.stderr
    b2 = json.loads((runner / "BINDING_F171.json").read_text(encoding="utf-8"))
    assert (b2["acceptance_kit"]["checks"], b2["acceptance_kit"]["measurements"]) == (551, 12)
    acc = json.loads((runner / "contracts/acceptance_f171.json").read_text(encoding="utf-8"))
    assert acc["status"] == "BOUND" and acc["contract"] == "SX-ACC-1.7.1-1" and acc["inventory"]["X171"] == R.X171_IDS


def _fill(o, path=""):
    if isinstance(o, dict):
        return {k: _fill(v, f"{path}{k}.") for k, v in o.items()}
    if isinstance(o, list):
        return [_fill(v, f"{path}{i}.") for i, v in enumerate(o)]
    if isinstance(o, str) and o.startswith("@@UNBOUND") and not path.startswith(("perf.", "evidence.", "contract_files.contracts/perf_f171.json")):
        return "SYNTHETIC-BOUND"
    return o


def test_F171_final_manifest_written_after_binding_and_clean_preflight(runner, tmp_path):
    r = tmp_path / "q7"
    shutil.copytree(runner, r, ignore=shutil.ignore_patterns("__pycache__"))
    _merged(r)
    p = _bind(r, "preflight")
    assert p.returncode == 1 and "RUNNER_SHA256SUMS_F171.txt missing" in p.stdout
    off = _fill(json.loads((r / "contracts/offline_f171.json").read_text(encoding="utf-8"))); off["programs"] = ["StatExplore.exe"]; off["status"] = "BOUND"
    (r / "contracts/offline_f171.json").write_text(json.dumps(off, indent=2) + "\n", encoding="utf-8")
    b = _fill(json.loads((r / "BINDING_F171.json").read_text(encoding="utf-8")))
    b["offline"]["contract_sha256"] = _sha(r / "contracts/offline_f171.json")
    for rel in b["contract_files"]:
        if rel != "contracts/perf_f171.json":
            if not (r / rel).is_file():
                (r / rel).write_text('{"status": "BOUND", "synthetic": true}\n', encoding="utf-8")
            b["contract_files"][rel] = _sha(r / rel)
    (r / "BINDING_F171.json").write_text(json.dumps(b, indent=1) + "\n", encoding="utf-8")
    p = _bind(r, "manifest")
    assert p.returncode == 0 and "written after binding" in p.stdout, p.stdout + p.stderr
    p = _bind(r, "preflight")
    assert p.returncode == 0 and "PREFLIGHT CLEAN" in p.stdout, p.stdout
    (r / "Results").mkdir(exist_ok=True); (r / "Results" / "SX_F171_Q1_x.zip.seal.json").write_text("{}")   # seal records are run output
    assert _bind(r, "preflight").returncode == 0
    (r / "STOP_F171").write_text("x")
    p = _bind(r, "preflight")
    assert p.returncode == 1 and "present but unlisted: STOP_F171" in p.stdout
    (r / "STOP_F171").unlink()
    (r / "f170_proc.py").write_bytes((r / "f170_proc.py").read_bytes() + b"\n# changed\n")
    p = _bind(r, "preflight")
    assert p.returncode == 1 and "hash differs: f170_proc.py" in p.stdout


def test_F171_bind_ata_requires_the_successor_minimum(tmp_path):
    """Roster unchanged (57 cases, GUI 32, refusals 2); the configured suite must run at least 492 + 8 testcases."""
    import zipfile
    import bind_f171 as BF
    inh = json.loads(EVIDENCE_BINDING.read_text(encoding="utf-8"))["ata"]
    ident = {"adapter": "0.12.1", "contract": "ATA-CONTRACT-1.11.0", "runtime_rule": "CANDIDATE_INVENTORY_1.7.0"}
    b = {"ata": {**ident, **{k: list(inh[k]) for k in ("cases", "refusal_cases", "gui_cases")}, "runtime_files_verified": "@@UNBOUND: ata",
                 "configured_testcases": "@@UNBOUND: ata", "configured_subtests": "@@UNBOUND: ata", "configured_env_bat_sha256": "@@UNBOUND: ata"},
         "runtime_inventory": {"files": 8957}}

    def pilot(adapter):
        z = tmp_path / f"ATA_Pilot_{adapter}.zip"
        with zipfile.ZipFile(z, "w") as zf:
            zf.writestr("run_manifest.json", json.dumps({**ident, "adapter": adapter, "mode": "FROZEN_QA_PILOT_UNACCEPTED_HOST", "runtime_files_verified": 8957}))
            zf.writestr("summary.json", json.dumps([{"case_id": c, "status": "REFUSAL_PASS" if c in inh["refusal_cases"] else "CONTRACT_PASS",
                                                     "gui": {"status": "GUI_PASS"} if c in inh["gui_cases"] else {}} for c in inh["cases"]]))
        return z
    env = tmp_path / "env.bat"; env.write_text("set ATA_REQUIRE_FROZEN=1\n")
    for adapter, n, ok in (("0.12.1", 492, False), ("0.12.1", 499, False), ("0.12.0", 500, False), ("0.12.1", 500, True)):
        rec = tmp_path / f"recon_{n}.json"; rec.write_text(json.dumps({"status": "ACCOUNTED", "testcases": n, "subtests": 15}))
        bb, a = copy.deepcopy(b), argparse.Namespace(pilot_run=pilot(adapter), configured_recon=rec, env_bat=env)
        if ok:
            BF.cmd_ata(bb, a)
            assert bb["ata"]["configured_testcases"] == 500 and bb["ata"]["runtime_files_verified"] == 8957
        else:
            with pytest.raises(R.Refused, match="CONTRACT_MISMATCH"):
                BF.cmd_ata(bb, a)
