"""v1.6.1 KIT: qualification runner 1.0.0-F161.0 (tools/fq161): F161 rules over the unchanged F160 rules (v161_* stages,
SX-ACC-1.6.1-1 = the SEALED SX-ACC-1.6.0-1 + X161, ATA 0.11.1, PF v0.19.0 placeholder, perf / offline REQUIRED, short
runner root), the generated F161 developer tools = the token port of tools/fq160 (+ the v1.6.0 freeze runner fixes),
the assembled runner (published v1.5.1 body + F160 overlay + F161 port), the offline contract and its rehearsal, and the
performance protocol PERF161-REV-1 (+ the optional separate v1.6.0 session).
Synthetic data only; the published v1.5.1 runner ZIP (SX_F151_RUNNER_ZIP) and the sealed v1.6.0 offline contract
(SX_F160_OFFLINE_SEALED) are used when available (declared skips otherwise, as in tests/test_v160_kit_fq160.py)."""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FQ = ROOT / "tools" / "fq161"
FQ160 = ROOT / "tools" / "fq160"
# v1.6.3 REV1-P3-1 (FREEZE162-05): preloaded runner copies of the tool modules (the Q1 worker) are set aside while this
# module runs, so its module- and function-level imports resolve to the source tools (tests/runner_isolation.py)
def _isolation_module():
    import importlib.util as _u

    spec = _u.spec_from_file_location("_sx_runner_isolation", Path(__file__).resolve().with_name("runner_isolation.py"))
    mod = _u.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_ISO = _isolation_module()
_DIRS = [ROOT / "tools" / d for d in ('fq161', 'fq160')]
_RESTORE = _ISO.prefer_source(ROOT / "tools", _DIRS)
import f161_rules as R  # noqa: E402
import port_f161 as P  # noqa: E402

import f160_rules as R160  # noqa: E402  (the same module object f161_rules re-exports)

_ISO.assert_source([R, P, R160], ROOT / "tools")


@pytest.fixture(scope="module", autouse=True)
def _put_back_preloaded_runner_modules():
    # final audit: another test module's teardown may have put runner copies back; set them aside again
    restore = _ISO.prefer_source(ROOT / "tools", _DIRS)
    yield
    restore()
    _RESTORE()

F151_ZIP = os.environ.get("SX_F151_RUNNER_ZIP", r"E:\sx_v160_work\in\References\StatExplore-1.5.1-Qualification-Runner.zip")
F160_OFFLINE = os.environ.get("SX_F160_OFFLINE_SEALED", r"E:\sx160fq\contracts\offline_f160.json")
X161 = ["X161.inspect.aud001_example", "X161.inspect.aud002_nested_declared", "X161.inspect.duplicates_conflict",
        "X161.inspect.missing_and_outcomes", "X161.inspect.oracle_grid", "X161.inspect.ambiguous_key",
        "X161.time.nonfinite_refused", "X161.time.nonnumeric_refused", "X161.time.downstream_refused",
        "X161.time.valid_controls", "X161.visit.text_ordered", "X161.gui.inspector"]


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _inherited() -> dict:
    return json.loads((FQ / "inherited" / "acceptance_f160.json").read_text(encoding="utf-8"))


def _new(inh: dict) -> dict:
    """SX-ACC-1.6.1-1 in contract_from_module layout: the inherited contract + X161 (synthetic, independent of src)."""
    n = {k: copy.deepcopy(v) for k, v in inh.items() if k != "status"}
    n["contract"] = "SX-ACC-1.6.1-1"
    n["inventory"]["X161"] = list(X161)
    n["case_fixtures"]["X161"] = []
    return n


# ---- stage rules ---------------------------------------------------------------------------------------------------
def test_F161_stage_rules_new_and_inherited_unchanged():
    assert R.suite_stage("tests/test_v161_aud160.py") == "v161_aud160" and R.suite_stage("tests/test_v161_trace.py") == "v161_trace"
    assert R.suite_stage("tests/test_v161_kit_fq161.py") == "v161_kit" and R.suite_stage("tests/test_v161_pf019.py") == "v161_pf019"
    assert R.suite_stage("tests/test_v161_records_x.py") == "v161_records" and R.suite_stage("tests/test_v161_zzz.py") == "v161_other"
    assert R.suite_stage("tests/test_v160_kit.py") == "v160_kit" and R.suite_stage("tests/test_gui.py") is None
    files = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "tests").glob("test_*.py"))
    g = R.suite_groups(files)
    assert R.check_suite_files(g) == len(files)
    # every current v1.6.1 file has its workstream, except the post-freeze PF v0.19.1 test (a0d69ea4) that the F161 rule
    # cannot place (FREEZE162-01; F162 places it in v161_pf019, tests/test_v162_kit_fq162.py)
    assert g["v161_other"] == ["tests/test_v161_pf0191.py"], g["v161_other"]
    assert g["v161_aud160"] and g["v161_trace"] and g["v161_kit"]
    # F160 stages are exactly the F160 rule's lists for the same tree without the v1.6.1 files (no round-robin shift)
    g160 = R160.suite_groups([f for f in files if not f.startswith("tests/test_v161_")])
    assert {k: v for k, v in g.items() if not k.startswith("v161_")} == g160
    bad = copy.deepcopy(g); bad["suite_g1"].append(g["v161_aud160"][0])
    with pytest.raises(R.Refused, match="ROSTER_DUPLICATE_ROW"):
        R.check_suite_files(bad)
    bad = copy.deepcopy(g); bad["v161_trace"].append(bad["v161_aud160"].pop())
    with pytest.raises(R.Refused, match="CONTRACT_MISMATCH"):
        R.check_suite_files(bad)
    assert R.Refused is R160.Refused and R.load_declared is R160.load_declared      # inherited objects, not copies


def test_F161_identity_ancestry_pins_and_dispositions():
    assert (R.VERSION, R.PREDECESSOR, R.CANDIDATE_VERSION, R.SOURCE_ROOT) == ("1.0.0-F161.0", "1.0.0-F160.0", "1.6.1", "statexplore-1.6.1")
    assert R.ANCESTORS["v1.6.0"] == "3b4309b47641b6deb65977f7d58f5e85f158ab63" and set(R160.ANCESTORS.items()) <= set(R.ANCESTORS.items())
    assert R.SOURCE_PINS == R160.SOURCE_PINS
    for rel, prefix in R.SOURCE_PINS.items():                         # worker.R / packages.lock.json unchanged in this tree
        assert _sha(ROOT / rel).startswith(prefix), rel
    assert all(v["status"] == "REQUIRED" for v in R.DISPOSITIONS.values())
    assert all("never DEFERRED" in v["basis"] and "owner" in v["basis"] for v in R.DISPOSITIONS.values())
    assert R.ATA_REFERENCE["adapter"] == "0.11.1" and R.ATA_REFERENCE["contract"] == "ATA-CONTRACT-1.10.0"
    assert (R.ATA_REFERENCE["cases"], R.ATA_REFERENCE["gui_cases"], R.ATA_REFERENCE["anchors"], R.ATA_REFERENCE["packages"]) == (51, 32, 55, 159)
    assert R.ATA_REFERENCE["runtime_rule"] == "CANDIDATE_INVENTORY_1.6.0" and R.ATA_REFERENCE["inherited_configured_inventory"] == 447
    assert R.ATA_REFERENCE["pilot_kit_dir"] == "StatExplore-1.6.1-ATA-Pilot-Kit"
    assert len(R.PF019_SHA256) == len(R.PF019_PUBLIC_SHA256) == 64     # PF v0.19.0 merged (cd91a53): pinned before the build commit
    assert R.PF018_SHA256 == R160.PF018_SHA256
    assert R.root_length_problem("E:\\sx161fq") is None
    assert "PathTooLongError" in R.root_length_problem("E:\\sx_v160_work\\freeze\\fq\\FQ160\\StatExplore-1.6.0-Qualification-Runner")


# ---- acceptance rule ---------------------------------------------------------------------------------------------------
def test_F161_inherited_contract_is_the_sealed_v160_contract():
    p = FQ / "inherited" / "acceptance_f160.json"
    assert _sha(p) == R.INHERITED_ACCEPTANCE_SHA256 == "a95b7aa84f1fc7936fb7605c17dc76fb069000a3da82f4db1004d93c8c16ac61"
    inh = _inherited()
    assert inh["status"] == "BOUND" and inh["contract"] == "SX-ACC-1.6.0-1"
    assert sum(map(len, inh["inventory"].values())) == 483 and sum(map(len, inh["measurements"].values())) == 12
    assert {n: inh["fixtures"][n] for n in R.SANITIZED_PINS} == R.SANITIZED_PINS


def test_F161_acceptance_rule_positive_and_red():
    inh = _inherited()
    assert R.check_acceptance_contract(_new(inh), inh) == {"checks": 495, "measurements": 12, "inherited_checks": 483, "new": {"X161": 12}}
    reds = []
    n = _new(inh); n["inventory"]["V16"][0] = "V16.changed"; reds.append(n)                       # inherited id changed
    n = _new(inh); n["inventory"]["X161"] = X161[:-1]; reds.append(n)                              # X161 id missing
    n = _new(inh); n["inventory"]["X161"] = X161[1:] + X161[:1]; reds.append(n)                    # X161 order
    n = _new(inh); n["measurements"]["X161"] = ["X161.t_s"]; reds.append(n)                        # X161 measurement
    n = _new(inh); n["inventory"]["Y161"] = ["Y161.a"]; reds.append(n)                             # another new case
    n = _new(inh); n["fixtures"]["StatExplore_Test48D_GEE.csv"] = "0" * 64; reds.append(n)          # fixture pin changed
    n = _new(inh); n["case_fixtures"]["X161"] = ["StatExplore_Test48D_GEE.csv"]; reds.append(n)    # X161 consumes a fixture
    n = _new(inh); n["measurements"]["60"] = []; reds.append(n)                                    # inherited measurement gone
    n = _new(inh); n["contract"] = "SX-ACC-1.6.0-1"; reds.append(n)                                 # contract id
    for bad in reds:
        with pytest.raises(R.Refused, match="CONTRACT_MISMATCH"):
            R.check_acceptance_contract(bad, inh)


def _f161_contract_module() -> Path:
    """The SX-ACC-1.6.1-1 contract module the F161 rule binds. v1.6.2 successor rule: the live contract is SX-ACC-1.6.2-1
    (+ X162, tests/test_v162_kit.py); the F161 binding then uses the byte copy of the v1.6.1 build's contract.py
    (e23cff2) in tests/fixtures/v162, pinned by SHA-256."""
    live = ROOT / "src/statexplore/acceptance/contract.py"
    if 'CONTRACT_VERSION = "SX-ACC-1.6.1-1"' in live.read_text(encoding="utf-8"):
        return live
    old = ROOT / "tests/fixtures/v162/contract_SX-ACC-1.6.1-1.py"
    assert _sha(old) == "6e21f2cc2b206fee36b72819ad6849467dc22730082d6f9d3cbcbcc9c082f7f7"
    return old


def test_F161_acceptance_rule_against_the_live_kit_contract():
    """The candidate's own contract.py (bound at `bind_f161.py acceptance`) satisfies the rule (v1.6.2 successor: the
    v1.6.1 build's contract.py, see _f161_contract_module)."""
    import importlib.util

    spec = importlib.util.spec_from_file_location("sx_contract_live", _f161_contract_module())
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    assert m.CONTRACT_VERSION == "SX-ACC-1.6.1-1" and m.INVENTORY["X161"] == X161 == R.X161_IDS
    new = R.contract_from_module(m)
    assert R.check_acceptance_contract(new, _inherited())["checks"] == 495


# ---- generated tools = port of tools/fq160 (+ the v1.6.0 freeze runner fixes) -----------------------------------------
def test_F161_tools_are_exactly_the_port_of_fq160():
    assert P.check() == [], "run: python tools/fq161/port_f161.py --write, then review the diff"
    for dst in P.TOOL_FILES.values():                                                 # marked generated near the top
        assert any("GENERATED by tools/fq161/port_f161.py" in ln for ln in (FQ / dst).read_text(encoding="utf-8").splitlines()[:30]), dst
    bind = (FQ / "bind_f161.py").read_text(encoding="utf-8")
    assert "import f161_rules as R" in bind and "BINDING_F161.json" in bind and "'--pf019'" in bind and "import mk_runner_f161 as mk_runner" in bind
    for dst in P.TOOL_FILES.values():       # no F160 runtime name left in a generated tool (history mentions are allowed)
        t = (FQ / dst).read_text(encoding="utf-8")
        for allowed in ("acceptance_f160.json", "tools/fq160", "bind_f160.py", "f160_offline.py", "SX160_Offline_Firewall.ps1",
                        "Run_Offline_F160.cmd", "Run_Performance_F160.bat", "perf_round_f160.py", "port_f160"):
            t = t.replace(allowed, "")
        assert "f160" not in t and "_F160" not in t and "SX160" not in t, dst
    off = (FQ / "f161_offline.py").read_text(encoding="utf-8")
    assert "PREFIX = 'SX161-OFFLINE-'" in off and "offline_f161.json" in off and "SX161_Offline_Firewall.ps1" in off
    ps1 = (FQ / "offline" / "SX161_Offline_Firewall.ps1").read_text(encoding="utf-8")
    assert '$RulePrefixRoot = "SX161-OFFLINE-"' in ps1 and '$StageVersion = "1.0.0-F161.0"' in ps1 and "SX160" not in ps1.split("\n", 1)[1]
    # the v1.6.0 freeze runner fixes are in the fq160 sources the port reads (and therefore in FQ161)
    assert "if isinstance(sub, dict):" in (FQ160 / "bind_f160.py").read_text(encoding="utf-8")                 # defect 8
    assert "def reseal_local_manifest" in (FQ160 / "mk_runner.py").read_text(encoding="utf-8")                  # defect 9
    pf = (FQ160 / "port_f160.py").read_text(encoding="utf-8")
    assert "empty predeclared stage" in pf and "arc = c['found'].get('pf018')" in pf                           # defect 10
    rf = (FQ / "roster_freeze_f161.py").read_text(encoding="utf-8")
    assert "hit = n in allnodes" in rf and "'v161_'" in rf                                                      # defect 5 + v161


def test_F161_bind_pf019_accepts_only_the_pinned_bytes(tmp_path):
    """PF v0.19.0 merged (cd91a53): the pins are the workstream's expected_*.sha256; other bytes are refused."""
    import bind_f161 as BF

    exp = {ln.split()[1]: ln.split()[0] for f in ("expected_zip.sha256", "expected_public_zip.sha256")
           for ln in (ROOT / "tools/pf019" / f).read_text(encoding="utf-8").splitlines() if ln.strip()}
    assert (R.PF019_SHA256, R.PF019_PUBLIC_SHA256) == (exp[R.ARCHIVES["pf019"]], exp[R.ARCHIVES["pf019_public"]])
    arc = tmp_path / "StatExplore_Permanent_Fixtures_v0.19.0.zip"; arc.write_bytes(b"x")
    b = {"inputs": {"pf019": {"name": arc.name, "sha256": "@@UNBOUND: hashes --pf019"}}}
    a = argparse.Namespace(source=None, portable=None, kit=None, ata=None, pf018=None, pf019=arc)
    with pytest.raises(R.Refused, match="ARCHIVE_HASH_MISMATCH"):
        BF.cmd_hashes(b, a)
    assert b["inputs"]["pf019"]["sha256"].startswith("@@UNBOUND")
    assert R.REPLACED_STAGES == {"pf018": "pf019"} and "pf019" not in R.Q1_NEW_F161 + R.Q2_NEW_F161


def test_F161_groups_contracts_q2_aud160_selection(tmp_path):
    import bind_f161 as BF

    src = tmp_path / "src"; (src / "tests").mkdir(parents=True)
    col = {st: {"exit": 0, "selected": [], "canonical": [], "excluded_real_data": [], "files": {}} for st in R.SOURCE_STAGES}
    for f, st in (("tests/test_alpha.py", "suite_g1"), ("tests/test_v160_rel_refusals.py", "v160_rel"),
                  ("tests/test_v161_aud160.py", "v161_aud160"), ("tests/test_v161_trace.py", "v161_trace")):
        (src / f).write_text("def test_a():\n    pass\n")
        col[st]["files"][f] = R.sha(src / f); col[st]["canonical"].append(f + "::test_a"); col[st]["selected"].append(f + "::test_a")
    decl = tmp_path / "decl.json"
    decl.write_text(json.dumps({"version": "F160-SKIPS/1", "skips": []}))
    groups, suites, total, skips = BF.groups_contracts(col, R.load_declared(decl), src)
    assert total == 4 and skips == 0
    assert suites["suites"]["q2_v161_aud160"]["synthetic_canonical"] == ["tests/test_v161_aud160.py::test_a"]
    assert suites["suites"]["q2_v160_adversarial"]["synthetic_canonical"] == ["tests/test_v160_rel_refusals.py::test_a"]
    assert suites["suites"]["v161_trace"]["tests"] == 1


def test_F161_stage_inventory_q1_q2():
    import mk_runner_f161 as MR

    inv = MR.stage_inventory()
    assert set(R.V161_STAGES) | {"pf019"} <= set(inv["Q1"]) and {"pf019", "q2_v161_aud160"} <= set(inv["Q2"])
    assert set(R.V160_STAGES) | {"frozen_acceptance", "ata", "ata_configured", "identity_g0"} <= set(inv["Q1"])
    assert "pf018" not in inv["Q1"] + inv["Q2"] and inv["stages"]["pf018"]["kind"] == "replaced"      # pf019 replaces it
    assert len(inv["Q1"]) == len(set(inv["Q1"])) and len(inv["Q2"]) == len(set(inv["Q2"]))
    assert inv["summary"]["Q1_new_over_F160"] == len(R.V161_STAGES) and inv["summary"]["Q2_new_over_F160"] == 1
    assert all(v["status"] == "REQUIRED" for v in inv["separate_rounds"].values())
    assert "495" in inv["stages"]["frozen_acceptance"]["change"] and "0.11.1" in inv["stages"]["ata"]["change"]


# ---- offline contract / rehearsal --------------------------------------------------------------------------------------------
def test_F161_offline_contract_placeholders_and_kit_cases():
    import f161_offline as O

    c = json.loads((FQ / "contracts" / "offline_f161.json").read_text(encoding="utf-8"))
    assert c["contract"] == "offline_f161" and c["version"] == R.VERSION and c["rule_prefix"] == O.PREFIX == "SX161-OFFLINE-"
    holes = O.unbound_paths({k: v for k, v in c.items() if not k.startswith("reference_")})
    assert sorted(holes) == sorted(["candidate.version", "candidate.build", "candidate.exe_sha256", "candidate.portable_zip_sha256",
                                    "candidate.acceptance_fixtures_zip_sha256", "ps1_sha256", "programs", "kit.id", "kit.kit_dir"])
    with pytest.raises(O.Refused, match="UNBOUND_PLACEHOLDER"):
        O.require_bound(c)
    assert O.kit_cases(c)[-1] == "X161" and "longitudinal_inspector_aud160" in c["workflow_coverage"]
    assert c["reference_programs_v160"] == c["reference_programs_v151"] and len(c["reference_programs_v160"]) == 19
    src = json.loads((FQ160 / "contracts" / "offline_f160.json").read_text(encoding="utf-8"))
    for k in ("probe", "state_record", "monitor", "gui_launch_observe_s", "timeouts_s", "workload_steps", "elevation", "known_limitation"):
        assert c[k] == src[k], k                                                          # the method is unchanged


def test_F161_offline_rehearsal_contract(tmp_path):
    import f161_offline as O
    import mk_offline_rehearsal_f161 as MO

    junk = tmp_path / "x.json"; junk.write_text("{}")
    with pytest.raises(SystemExit, match="ARCHIVE_HASH_MISMATCH"):
        MO.build(junk)
    if not Path(F160_OFFLINE).is_file():
        pytest.skip("declared skip: SX_F160_OFFLINE_SEALED (the sealed v1.6.0 offline contract, private runner) not available")
    c = MO.build(Path(F160_OFFLINE))
    O.require_bound(c)
    assert c["status"] == "REHEARSAL" and c["candidate"]["portable_zip_sha256"] == R.V160_REFERENCE["portable_sha256"]
    assert c["ps1_sha256"] == _sha(FQ / "offline" / "SX161_Offline_Firewall.ps1") and "X161" not in O.kit_cases(c)
    assert not O.workload_problems({"ok": True, "steps": {s: {"ok": True} for s in c["workload_steps"]} | {"kit_subset": {"ok": True, "requested": O.kit_cases(c)}}}, c)


# ---- performance protocol ------------------------------------------------------------------------------------------------
def test_F161_perf_protocol_matches_rev1_rev2_with_the_candidate_replaced():
    rev = json.loads((ROOT / "tools" / "perf_protocol_v161_rev1.json").read_text(encoding="utf-8"))
    r1 = json.loads((ROOT / "tools" / "perf_protocol_v160_rev1.json").read_text(encoding="utf-8"))
    r2 = json.loads((ROOT / "tools" / "perf_protocol_v160_rev2.json").read_text(encoding="utf-8"))
    assert rev["basis"]["PERF-REV-1"]["sha256"] == _sha(ROOT / "tools" / "perf_protocol_v160_rev1.json")
    assert rev["basis"]["PERF-REV-2"]["sha256"] == _sha(ROOT / "tools" / "perf_protocol_v160_rev2.json")
    m, m1 = rev["matched"], r1["matched"]
    assert {k: v for k, v in m.items() if k not in ("artifacts", "candidate")} == {k: v for k, v in m1.items() if k not in ("artifacts", "candidate")}
    assert m["artifacts"] == ["v140", "v150", "v151", "v161"] and m["candidate"] == "v161" and m["primary"] == "v151"
    assert rev["new_workloads"]["timed"]["ids"] == r2["new_workloads"]["timed"]["ids"]
    assert rev["new_workloads"]["smoke_only"]["ids"] == r2["new_workloads"]["smoke_only"]["ids"]
    for k in ("calibration", "timing"):
        assert rev["new_workloads"]["timed"][k] == r2["new_workloads"]["timed"][k]
    for lab in ("v140", "v150", "v151"):
        b = rev["baselines_verified"][lab]
        assert len(b["portable_zip_sha256"]) == 64 and len(b["kit_zip_sha256"]) == 64 and b["official_sums"]
    opt = json.loads((ROOT / "tools" / "perf_protocol_v161_rev1_opt_v160.json").read_text(encoding="utf-8"))
    assert opt["matched"]["artifacts"] == ["v160", "v161"] and opt["matched"]["primary"] == "v160" and opt["matched"]["seed"] == 20261214
    assert opt["artifacts"]["v160"]["portable_zip_sha256"] == R.V160_REFERENCE["portable_sha256"]
    assert "never" in opt["rule"] and "OPTIONAL" in rev["optional_v160_baseline"]["status"]


def test_F161_perf_protocol_accepted_by_the_harness():
    sys.path.insert(0, str(ROOT / "tools"))
    import sx_bench_frozen as H

    for f, labels, cand, prim, rpb in (("perf_protocol_v161_rev1.json", ["v140", "v150", "v151", "v161"], "v161", "v151", 7),
                                       ("perf_protocol_v161_rev1_opt_v160.json", ["v160", "v161"], "v161", "v160", 10)):
        a = argparse.Namespace(protocol_revision=str(ROOT / "tools" / f), candidate=cand, warmup=2, reps=20, reps_per_block=rpb,
                               seed=20261214, max_attempts=30)
        assert H.check_protocol_revision(a, labels, prim)["id"].startswith("PERF161-REV-1")
        a.candidate = "v160"
        with pytest.raises(SystemExit, match="PROTOCOL_REVISION"):
            H.check_protocol_revision(a, labels, prim)


# ---- assembled runner --------------------------------------------------------------------------------------------------------
def _runner_isolation():
    """v1.6.3 FREEZE162-05: tests/runner_isolation.py loaded by its explicit path (never through sys.path)."""
    import importlib.util as _u

    spec = _u.spec_from_file_location("_sx_runner_isolation", Path(__file__).resolve().with_name("runner_isolation.py"))
    mod = _u.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def runner(tmp_path_factory):
    """The assembled F161 runner (published F151 ZIP + F160 overlay / port + F161 overlay / port)."""
    if not Path(F151_ZIP).is_file():
        pytest.skip("declared skip: SX_F151_RUNNER_ZIP (published v1.5.1 runner) not available")
    # v1.6.3 FREEZE162-05: assembled in a fresh interpreter from the explicit source path (tests/runner_isolation.py);
    # a runner module preloaded by the calling process (the Q1 session) can no longer be selected
    assemble = _runner_isolation().assemble

    out = tmp_path_factory.mktemp("fq161")
    folder, _info = assemble(FQ, "mk_runner_f161", F151_ZIP, out)                  # assembled once (0), then refused (1)
    return folder


def _py(runner, code):
    return subprocess.run([sys.executable, "-B", "-c", code], cwd=runner, capture_output=True, text=True, timeout=300)


def test_F161_runner_modules_stage_lists_and_refusals(runner):
    code = ("import sys, json, copy; sys.path.insert(0, '.'); import f161, f161_stages as s, combined as c, runner as rn\n"
            "inv = json.load(open('contracts/stage_inventory_f161.json'))\n"
            "out = [f161.VERSION, f161.PREDECESSOR, c.Q1 == inv['Q1'], c.Q2 == inv['Q2'], c.LABEL, sorted(f161.NEW_CASE_IDS),\n"
            "       f161.INHERITED_CONTRACT_FILE, set(f161.V161_STAGES) <= set(s.SOURCE_SUITE_STAGES), 'q2_v161_aud160' in s.Q2_SUITES]\n"
            "for rnd in ('Q1', 'Q2', 'PERF', 'OFFLINE'):\n"
            "    try: f161.require_bound(rnd); out.append('ran')\n"
            "    except f161.Refused as e: out.append(e.reason)\n"
            "b = copy.deepcopy(f161.B); b['offline']['disposition'] = {'status': 'DEFERRED_OWNER_APPROVED'}\n"
            "try: f161.offline_deferred(b); out.append('deferred-accepted')\n"
            "except f161.Refused as e: out.append(e.reason)\n"
            "out.append(s.pf019({'found': {}}, None)['status'])\n"
            "out.append(f161.root_length_problem('E:\\\\sx161fq'))\n"
            "out.append(rn.local_manifest())\n"
            "print(json.dumps(out))\n")
    p = _py(runner, code)
    assert p.returncode == 0, p.stderr[-2000:]
    o = json.loads(p.stdout.strip().splitlines()[-1])
    assert o[:9] == ["1.0.0-F161.0", "1.0.0-F160.0", True, True, "SX_F161", ["X161"], "contracts/acceptance_f160.json", True, True]
    assert o[9:13] == ["UNBOUND_PLACEHOLDER"] * 4 and o[13] == "BINDING_MALFORMED" and o[14] == "BLOCKED" and o[15] is None
    assert o[16] >= 170
    old = (runner / "SHA256SUMS_F160.txt").read_text(encoding="utf-8").split()
    new = (runner / "SHA256SUMS.txt").read_text(encoding="utf-8").split()
    assert old[1::2] == new[1::2] and old[0::2] != new[0::2]                          # defect 9: restated, same list
    combined = (runner / "combined.py").read_text(encoding="utf-8")
    assert "f161.root_length_problem(ROOT)" in combined and "v1.6.1 corrective-candidate" in combined
    st = (runner / "f161_stages.py").read_text(encoding="utf-8")
    assert "empty predeclared stage" in st and "arc = c['found'].get('pf018')" in st and "def pf019(c, d):" in st   # defect 10 kept
    for f in ("f151.py", "BINDING_F151.json", "f160.py", "f160_rules.py", "bind_f160.py", "binding_F160.diff", "binding_F161.diff"):
        assert (runner / f).is_file(), f                                              # history stays
    assert not (runner / "BINDING_F160.json").exists()                                # no unbound F160 skeleton in a v1.6.1 runner
    assert (runner / "f160_rules.py").read_bytes() == (FQ160 / "f160_rules.py").read_bytes()
    sums = [ln.split("  ", 1) for ln in (runner / "RUNNER_SHA256SUMS_F161.txt").read_text(encoding="utf-8").splitlines()]
    assert sums and all(_sha(runner / n) == h for h, n in sums)


def test_F161_runner_binding_layout_coverage_and_acceptance(runner):
    b = json.loads((runner / "BINDING_F161.json").read_text(encoding="utf-8"))
    assert b["runner"] == R.VERSION and b["predecessor_runner"] == R.PREDECESSOR and b["binding_status"] == "UNBOUND"
    c = b["candidate"]
    assert c["version"] == "1.6.1" and c["source_root"] == "statexplore-1.6.1" and c["baseline_build_commit"].startswith("3b4309b4")
    assert [x[:7] for x in c["additional_ancestors"]] == ["2d8f5fd", "241076d", "fa919a9"]
    assert b["inputs"]["pf019"]["sha256"].startswith("@@UNBOUND") and b["inputs"]["pf019"]["name"] == R.ARCHIVES["pf019"]
    assert b["inputs"]["portable"]["name"] == "StatExplore-1.6.1-portable.zip"
    K = b["acceptance_kit"]
    assert (K["contract"], K["inherited_contract"], K["expected_checks"], K["new_cases"]) == ("SX-ACC-1.6.1-1", "SX-ACC-1.6.0-1", 495, ["X161"])
    assert b["contract_files"]["contracts/acceptance_f160.json"] == R.INHERITED_ACCEPTANCE_SHA256
    assert _sha(runner / "contracts/acceptance_f160.json") == R.INHERITED_ACCEPTANCE_SHA256
    assert b["ata"]["adapter"] == "0.11.1" and b["v160_reference"]["build_commit"] == R.V160_REFERENCE["build_commit"]
    assert "disposition" not in b["perf"] and "disposition" not in b["offline"] and b["offline"]["contract"] == "contracts/offline_f161.json"
    bind = (runner / "bind_f161.py").read_text(encoding="utf-8")
    for key in ("b3_source_groups_f161_sha256", "source_suites_f161_sha256", "q2_recovery_f161_sha256"):   # seal binds these keys
        assert key in b["source_suites"] and f"'{key}'" in bind, key
    assert not [k for k in b["source_suites"] if "_f160_" in k]
    p = subprocess.run([sys.executable, "-B", "bind_f161.py", "coverage"], cwd=runner, capture_output=True, text=True)
    assert p.returncode == 0 and "0 without an owning subcommand" in p.stdout, p.stdout[-800:]
    p = subprocess.run([sys.executable, "-B", "bind_f161.py", "acceptance", "--contract", str(_f161_contract_module())],
                       cwd=runner, capture_output=True, text=True)
    assert p.returncode == 0, p.stdout + p.stderr
    b2 = json.loads((runner / "BINDING_F161.json").read_text(encoding="utf-8"))
    assert b2["acceptance_kit"]["checks"] == 495 and b2["acceptance_kit"]["measurements"] == 12 and b2["binding_status"] == "PARTIAL"
    acc = json.loads((runner / "contracts/acceptance_f161.json").read_text(encoding="utf-8"))
    assert acc["status"] == "BOUND" and acc["contract"] == "SX-ACC-1.6.1-1" and acc["inventory"]["X161"] == X161


PF019_ZIP = os.environ.get("SX_PF019_ZIP", r"E:\sx_v161_work\pf019\StatExplore_Permanent_Fixtures_v0.19.0.zip")


def _pf_zip(path: Path, root: str, members: dict, drop_from_manifest=(), inventory=None) -> Path:
    import zipfile
    inv = inventory or ("pf,folder,status,reference_rerun_status\nPF121,PF121_x,PRESENT_COMPLETE,REFERENCE_PASS\n"
                        "PF130,PF130_candidate,PENDING_CANDIDATE,NO_REFERENCE_SCRIPT\n")
    members = {**members, "PF105_130/CAMPAIGN_INVENTORY_v0190.csv": inv.encode()}
    parent = {k: v for k, v in members.items() if k.startswith("old")}
    members["SHA256SUMS_v0180.txt"] = "".join(f"{hashlib.sha256(v).hexdigest()}  {k}\n" for k, v in parent.items()).encode()
    full = "".join(f"{hashlib.sha256(v).hexdigest()}  {k}\n" for k, v in members.items() if k not in drop_from_manifest)
    with zipfile.ZipFile(path, "w") as z:
        for k, v in members.items():
            z.writestr(root + "/" + k, v)
        z.writestr(root + "/SHA256SUMS_v0190.txt", full)
    return path


def test_F161_pf019_stage_checks_manifest_parent_inventory(runner, tmp_path):
    """The pf019 stage (replacing pf018): REVIEW on a consistent archive; FAIL on an unlisted member, a changed parent
    member, a reference re-run status outside the accepted set, or PF130 not pending; never PASS."""
    root = R.PF019_ROOT
    base = {"old/a.csv": b"1\n", "new/b.csv": b"2\n"}
    cases = {"good": _pf_zip(tmp_path / "good.zip", root, base),
             "unlisted": _pf_zip(tmp_path / "unl.zip", root, base, drop_from_manifest=("new/b.csv",)),
             "rerun": _pf_zip(tmp_path / "rer.zip", root, base, inventory="pf,folder,status,reference_rerun_status\n"
                              "PF121,PF121_x,PRESENT_COMPLETE,REFERENCE_FAIL\nPF130,PF130_candidate,PENDING_CANDIDATE,NO_REFERENCE_SCRIPT\n"),
             "pf130": _pf_zip(tmp_path / "p130.zip", root, base, inventory="pf,folder,status,reference_rerun_status\n"
                              "PF130,PF130_candidate,PRESENT_COMPLETE,REFERENCE_PASS\n")}
    import zipfile
    src = cases["good"]; bad = tmp_path / "parent.zip"           # parent member changed after the v0.18.0 manifest
    with zipfile.ZipFile(src) as zi, zipfile.ZipFile(bad, "w") as zo:
        for n in zi.namelist():
            data = zi.read(n)
            if n.endswith("SHA256SUMS_v0180.txt"):
                data = data.replace(hashlib.sha256(b"1\n").hexdigest().encode(), b"0" * 64)
            zo.writestr(n, data)
    cases["parent"] = bad
    code = ("import sys, json, hashlib, tempfile; from pathlib import Path; sys.path.insert(0, '.'); import f161, f161_stages as s\n"
            "out = {}\n"
            f"for k, p in {json.dumps({k: str(v) for k, v in cases.items()})}.items():\n"
            "    h = hashlib.sha256(open(p, 'rb').read()).hexdigest(); f161._R.PF019_SHA256 = h\n"
            "    f161.B['inputs']['pf019'] = {'name': Path(p).name, 'sha256': h}\n"
            "    out[k] = s.pf019({'found': {'pf019': Path(p)}}, Path(tempfile.mkdtemp()))['status']\n"
            "print(json.dumps(out))\n")
    p = _py(runner, code)
    assert p.returncode == 0, p.stderr[-2000:]
    o = json.loads(p.stdout.strip().splitlines()[-1])
    assert o == {"good": "REVIEW_REQUIRED", "unlisted": "FAIL", "rerun": "FAIL", "pf130": "FAIL", "parent": "FAIL"}, o


def test_F161_pf019_stage_on_the_real_archive(runner):
    if not Path(PF019_ZIP).is_file():
        pytest.skip("declared skip: SX_PF019_ZIP (the private PF v0.19.0 archive) not available")
    code = ("import sys, json, tempfile; from pathlib import Path; sys.path.insert(0, '.'); import f161, f161_stages as s\n"
            f"p = Path({str(PF019_ZIP)!r})\n"
            "f161.B['inputs']['pf019'] = {'name': p.name, 'sha256': f161._R.PF019_SHA256}\n"
            "d = Path(tempfile.mkdtemp()); r = s.pf019({'found': {'pf019': p}}, d)\n"
            "print(json.dumps([r['status'], json.load(open(d / 'pf019.json'))]))\n")
    p = _py(runner, code)
    assert p.returncode == 0, p.stderr[-2000:]
    status, rec = json.loads(p.stdout.strip().splitlines()[-1])
    assert status == "REVIEW_REQUIRED" and rec["problems"] == [], rec
    assert rec["manifest_members"] == 4889 and rec["inventory_rows"] == 38 and rec["pending"] == {"PF130": "PENDING_CANDIDATE"}
