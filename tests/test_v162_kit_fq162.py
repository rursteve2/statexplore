"""v1.6.2 KIT: qualification runner 1.0.0-F162.0 (tools/fq162): F162 rules over the unchanged F161 / F160 rules (v162_*
stages, tests/test_v161_pf0191.py placed in v161_pf019 (FREEZE162-01), SX-ACC-1.6.2-1 = the SEALED SX-ACC-1.6.1-1 + X162,
ATA 0.11.2, PF v0.19.1 pinned + PF130 v1.6.2 re-bind placeholder, perf / offline REQUIRED, short runner root), the
generated F162 developer tools = the token port of tools/fq161, the assembled runner (published v1.5.1 body + F160 / F161
overlays and ports + F162 port), the FINAL runner manifest written after binding (`bind_f162.py manifest`) and its clean
preflight, the offline contract and its rehearsal, and the performance protocol PERF162-REV-1 (+ the optional separate
v1.6.1 session).
Synthetic data only; the published v1.5.1 runner ZIP (SX_F151_RUNNER_ZIP) and the sealed v1.6.1 offline contract
(SX_F161_OFFLINE_SEALED) are used when available (declared skips otherwise, as in tests/test_v161_kit_fq161.py)."""
from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FQ = ROOT / "tools" / "fq162"
FQ161 = ROOT / "tools" / "fq161"
# v1.6.3 REV1-P3-1 (FREEZE162-05): preloaded runner copies of the tool modules (the Q1 worker) are set aside while this
# module runs, so its module- and function-level imports resolve to the source tools (tests/runner_isolation.py)
def _isolation_module():
    import importlib.util as _u

    spec = _u.spec_from_file_location("_sx_runner_isolation", Path(__file__).resolve().with_name("runner_isolation.py"))
    mod = _u.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_ISO = _isolation_module()
_DIRS = [ROOT / "tools" / d for d in ('fq162', 'fq161', 'fq160')]
_RESTORE = _ISO.prefer_source(ROOT / "tools", _DIRS)
import f162_rules as R  # noqa: E402
import port_f162 as P  # noqa: E402

import f161_rules as R161  # noqa: E402  (the same module objects f162_rules re-exports)
import f160_rules as R160  # noqa: E402

_ISO.assert_source([R, P, R161, R160], ROOT / "tools")


@pytest.fixture(scope="module", autouse=True)
def _put_back_preloaded_runner_modules():
    # final audit: another test module's teardown may have put runner copies back; set them aside again
    restore = _ISO.prefer_source(ROOT / "tools", _DIRS)
    yield
    restore()
    _RESTORE()

F151_ZIP = os.environ.get("SX_F151_RUNNER_ZIP", r"E:\sx_v160_work\in\References\StatExplore-1.5.1-Qualification-Runner.zip")
F161_OFFLINE = os.environ.get("SX_F161_OFFLINE_SEALED", r"E:\sx161fq\contracts\offline_f161.json")
X162 = ["X162.date.excel_blank_refused", "X162.date.positive_control", "X162.date.oracle_grid", "X162.date.type_safety",
        "X162.reshape.declared_coding", "X162.inspect.decimal_spacing", "X162.gui.inspector_dates"]
E23_CONTRACT = ROOT / "tests" / "fixtures" / "v162" / "contract_SX-ACC-1.6.1-1.py"      # byte copy of e23cff2:.../contract.py
E23_CONTRACT_SHA256 = "6e21f2cc2b206fee36b72819ad6849467dc22730082d6f9d3cbcbcc9c082f7f7"
F161_EVIDENCE_BINDING = ROOT / "tests/fixtures/v161/PF130_candidate/bound_v1.6.1-e23cff2/runner/BINDING_F161.json"


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _inherited() -> dict:
    return json.loads((FQ / "inherited" / "acceptance_f161.json").read_text(encoding="utf-8"))


def _new(inh: dict) -> dict:
    """SX-ACC-1.6.2-1 in contract_from_module layout: the inherited contract + X162 (synthetic, independent of src)."""
    n = {k: copy.deepcopy(v) for k, v in inh.items() if k != "status"}
    n["contract"] = "SX-ACC-1.6.2-1"
    n["inventory"]["X162"] = list(X162)
    n["case_fixtures"]["X162"] = []
    return n


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def _contract_162_module(tmp: Path) -> Path:
    """The SX-ACC-1.6.2-1 contract module: the live contract.py once the kit workstream has added X162 to it; until then
    the pinned e23cff2 contract (SX-ACC-1.6.1-1) + X162 from src/statexplore/acceptance/cases_v162.py (CHECK_IDS)."""
    live = ROOT / "src/statexplore/acceptance/contract.py"
    if 'CONTRACT_VERSION = "SX-ACC-1.6.2-1"' in live.read_text(encoding="utf-8"):
        return live
    assert _sha(E23_CONTRACT) == E23_CONTRACT_SHA256
    from statexplore.acceptance import cases_v162

    ids = cases_v162.CHECK_IDS["X162"]
    p = tmp / "contract_sx_acc_162_synthetic.py"
    p.write_text(E23_CONTRACT.read_text(encoding="utf-8") + "\n# synthetic SX-ACC-1.6.2-1 (tests/test_v162_kit_fq162.py)\n"
                 f'CONTRACT_VERSION = "SX-ACC-1.6.2-1"\nINVENTORY["X162"] = {ids!r}\nCASE_FIXTURES["X162"] = []\nCASE_ORDER.append("X162")\n',
                 encoding="utf-8")
    return p


# ---- stage rules ---------------------------------------------------------------------------------------------------
def test_F162_stage_rules_new_and_inherited_unchanged():
    assert R.suite_stage("tests/test_v162_aud161.py") == "v162_aud161" and R.suite_stage("tests/test_v162_kit_fq162.py") == "v162_kit"
    assert R.suite_stage("tests/test_v162_kit.py") == "v162_kit" and R.suite_stage("tests/test_v162_records.py") == "v162_records"
    assert R.suite_stage("tests/test_v162_records_x.py") == "v162_records" and R.suite_stage("tests/test_v162_zzz.py") == "v162_other"
    assert R.suite_stage("tests/test_v161_aud160.py") == "v161_aud160" and R.suite_stage("tests/test_v161_pf019.py") == "v161_pf019"
    assert R.suite_stage("tests/test_v161_zzz.py") == "v161_other" and R.suite_stage("tests/test_gui.py") is None
    # FREEZE162-01: the post-freeze PF v0.19.1 test is named explicitly in its family stage (F161 put it in v161_other)
    assert R.suite_stage("tests/test_v161_pf0191.py") == "v161_pf019" and R161.suite_stage("tests/test_v161_pf0191.py") == "v161_other"
    assert R.V161_FILE_STAGES == {"tests/test_v161_pf0191.py": "v161_pf019"}
    files = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "tests").glob("test_*.py"))
    g = R.suite_groups(files)
    assert R.check_suite_files(g) == len(files)
    assert not g["v162_other"] and not g["v161_other"], (g["v162_other"], g["v161_other"])
    assert g["v162_aud161"] and g["v162_kit"] and "tests/test_v161_pf0191.py" in g["v161_pf019"]
    # F161 stages = the F161 rule's lists for the same tree without the v1.6.2 files, except the named FREEZE162-01 move
    g161 = R161.suite_groups([f for f in files if not f.startswith("tests/test_v162_")])
    g161["v161_other"].remove("tests/test_v161_pf0191.py"); g161["v161_pf019"] = sorted(g161["v161_pf019"] + ["tests/test_v161_pf0191.py"])
    assert {k: v for k, v in g.items() if not k.startswith("v162_")} == g161
    bad = copy.deepcopy(g); bad["suite_g1"].append(g["v162_aud161"][0])
    with pytest.raises(R.Refused, match="ROSTER_DUPLICATE_ROW"):
        R.check_suite_files(bad)
    bad = copy.deepcopy(g); bad["v162_kit"].append(bad["v162_aud161"].pop())
    with pytest.raises(R.Refused, match="CONTRACT_MISMATCH"):
        R.check_suite_files(bad)
    bad = copy.deepcopy(g); bad["v161_pf019"].remove("tests/test_v161_pf0191.py"); bad["v161_other"].append("tests/test_v161_pf0191.py")
    with pytest.raises(R.Refused, match="CONTRACT_MISMATCH"):                         # the F161 placement is refused by F162
        R.check_suite_files(bad)
    assert R.Refused is R161.Refused is R160.Refused and R.load_declared is R160.load_declared   # inherited objects, not copies
    assert R.SOURCE_STAGES[:len(R161.SOURCE_STAGES)] == R161.SOURCE_STAGES and R.PENDING_WS162 == ()


def test_F162_identity_ancestry_pins_and_dispositions():
    assert (R.VERSION, R.PREDECESSOR, R.CANDIDATE_VERSION, R.SOURCE_ROOT) == ("1.0.0-F162.0", "1.0.0-F161.0", "1.6.2", "statexplore-1.6.2")
    assert R.ANCESTORS["v1.6.1"] == "e23cff25a7e8afa05b87ae0aad8d3f8ae00e6e69" and set(R161.ANCESTORS.items()) <= set(R.ANCESTORS.items())
    assert R.SOURCE_PINS == R161.SOURCE_PINS == R160.SOURCE_PINS
    for rel, prefix in R.SOURCE_PINS.items():                         # worker.R / packages.lock.json unchanged in this tree
        assert _sha(ROOT / rel).startswith(prefix), rel
    assert all(v["status"] == "REQUIRED" for v in R.DISPOSITIONS.values())
    assert all("never DEFERRED" in v["basis"] and "owner" in v["basis"] and ("v1.6.2" in v["basis"] or "v162" in v["basis"])
               for v in R.DISPOSITIONS.values())
    A = R.ATA_REFERENCE
    assert A["adapter"] == "0.11.2" and A["contract"] == "ATA-CONTRACT-1.10.0" and A["runtime_rule"] == "CANDIDATE_INVENTORY_1.6.0"
    assert (A["cases"], A["gui_cases"], A["anchors"], A["packages"]) == (51, 32, 55, 159)
    assert A["inherited_configured_inventory"] == 455 and A["pilot_kit_dir"] == "StatExplore-1.6.2-ATA-Pilot-Kit"
    assert {k: v for k, v in A.items() if k not in ("adapter", "pilot_kit_dir", "inherited_configured_inventory")} == \
           {k: v for k, v in R161.ATA_REFERENCE.items() if k not in ("adapter", "pilot_kit_dir", "inherited_configured_inventory")}
    assert R.PF019_SHA256 == R161.PF019_SHA256 and R.PF018_SHA256 == R160.PF018_SHA256 and R.REPLACED_STAGES == {"pf018": "pf019"}
    exp = {ln.split()[1]: ln.split()[0] for f in ("expected_zip_v0191.sha256", "expected_public_zip_v0191.sha256")
           for ln in (ROOT / "tools/pf019" / f).read_text(encoding="utf-8").splitlines() if ln.strip()}
    assert (R.PF0191_SHA256, R.PF0191_PUBLIC_SHA256) == (exp[R.ARCHIVES["pf0191"]], exp[R.ARCHIVES["pf0191_public"]])
    assert R.PF130_V162_SHA256 is None and R.PF130_V162_ARCHIVE is None and R.PF130_V162_STATUS.startswith("BLOCKED: PLACEHOLDER")
    assert R.ROOT_MAX_CHARS == 20 and R.root_length_problem("E:\\sx162fq") is None
    p = R.root_length_problem("E:\\sx_v162_work\\freeze\\fq\\FQ162\\StatExplore-1.6.2-Qualification-Runner")
    assert "PathTooLongError" in p and "E:\\sx162fq" in p


def test_F162_v161_reference_is_the_sealed_v161_binding():
    """V161_REFERENCE = the sealed F161 binding (evidence copy committed with PF130, a0d69ea4)."""
    assert _sha(F161_EVIDENCE_BINDING) == R.V161_REFERENCE["binding_sha256"]
    b = json.loads(F161_EVIDENCE_BINDING.read_text(encoding="utf-8"))
    V = R.V161_REFERENCE
    assert b["runner"] == V["runner"] and b["candidate"]["build_commit"] == V["build_commit"]
    assert (b["inputs"]["portable"]["sha256"], b["inputs"]["source"]["sha256"], b["inputs"]["acceptance_fixtures"]["sha256"],
            b["inputs"]["ata"]["sha256"]) == (V["portable_sha256"], V["source_sha256"], V["kit_sha256"], V["ata_kit_sha256"])
    assert b["contract_files"]["contracts/acceptance_f161.json"] == V["acceptance_contract_sha256"] == R.INHERITED_ACCEPTANCE_SHA256
    assert b["offline"]["contract_sha256"] == b["contract_files"]["contracts/offline_f161.json"] == V["offline_contract_sha256"]
    assert {k: b["ata"][k] for k in ("adapter", "contract", "runtime_rule", "configured_testcases", "configured_subtests")} == V["ata"]


# ---- acceptance rule ---------------------------------------------------------------------------------------------------
def test_F162_inherited_contract_is_the_sealed_v161_contract_and_its_regeneration():
    p = FQ / "inherited" / "acceptance_f161.json"
    assert _sha(p) == R.INHERITED_ACCEPTANCE_SHA256 == "7ae91df5ab21a574094cda5e46cf93e7cf89299a04ab36c02323f1940772fb71"
    inh = _inherited()
    assert inh["status"] == "BOUND" and inh["contract"] == "SX-ACC-1.6.1-1"
    assert sum(map(len, inh["inventory"].values())) == 495 and sum(map(len, inh["measurements"].values())) == 12
    assert inh["inventory"]["X161"] == R.X161_IDS and {n: inh["fixtures"][n] for n in R.SANITIZED_PINS} == R.SANITIZED_PINS
    # regeneration from e23cff2:src/statexplore/acceptance/contract.py (byte copy, pinned) with the bind rule's layout
    assert _sha(E23_CONTRACT) == E23_CONTRACT_SHA256
    new = R.contract_from_module(_load(E23_CONTRACT, "sx_contract_e23"))
    cf = new.pop("case_fixtures"); new.pop("case_order", None)
    regen = (json.dumps({"status": "BOUND", **new, "case_fixtures": cf}, indent=1, sort_keys=True) + "\n").encode("utf-8")
    assert regen == p.read_bytes()


def test_F162_acceptance_rule_positive_and_red():
    inh = _inherited()
    assert R.check_acceptance_contract(_new(inh), inh) == {"checks": 502, "measurements": 12, "inherited_checks": 495, "new": {"X162": 7}}
    reds = []
    n = _new(inh); n["inventory"]["X161"][0] = "X161.changed"; reds.append(n)                     # inherited id changed
    n = _new(inh); n["inventory"]["X162"] = X162[:-1]; reds.append(n)                              # X162 id missing
    n = _new(inh); n["inventory"]["X162"] = X162[1:] + X162[:1]; reds.append(n)                    # X162 order
    n = _new(inh); n["measurements"]["X162"] = ["X162.t_s"]; reds.append(n)                        # X162 measurement
    n = _new(inh); n["inventory"]["Y162"] = ["Y162.a"]; reds.append(n)                             # another new case
    n = _new(inh); n["fixtures"]["StatExplore_Test48D_GEE.csv"] = "0" * 64; reds.append(n)          # fixture pin changed
    n = _new(inh); n["case_fixtures"]["X162"] = ["StatExplore_Test48D_GEE.csv"]; reds.append(n)    # X162 consumes a fixture
    n = _new(inh); n["measurements"]["60"] = []; reds.append(n)                                    # inherited measurement gone
    n = _new(inh); n["contract"] = "SX-ACC-1.6.1-1"; reds.append(n)                                 # contract id
    n = _new(inh); del n["inventory"]["X161"]; reds.append(n)                                      # inherited X161 dropped
    for bad in reds:
        with pytest.raises(R.Refused, match="CONTRACT_MISMATCH"):
            R.check_acceptance_contract(bad, inh)
    old = {**inh, "contract": "SX-ACC-1.6.0-1"}                                                    # wrong inherited contract
    with pytest.raises(R.Refused, match="CONTRACT_MISMATCH"):
        R.check_acceptance_contract(_new(inh), old)


def test_F162_acceptance_rule_against_the_kit_case_and_contract(tmp_path):
    """X162_IDS = the kit case's own ids (cases_v162.CHECK_IDS); the SX-ACC-1.6.2-1 contract module (live once the kit
    workstream adds X162 to contract.py, else the pinned e23cff2 contract + X162) satisfies the rule: 502 / 12."""
    from statexplore.acceptance import cases_v162

    assert cases_v162.CHECK_IDS == {"X162": X162} and R.X162_IDS == X162 and R.NEW_CASE_IDS == {"X162": X162}
    m = _load(_contract_162_module(tmp_path), "sx_contract_162")
    assert m.CONTRACT_VERSION == "SX-ACC-1.6.2-1" and m.INVENTORY["X162"] == X162
    res = R.check_acceptance_contract(R.contract_from_module(m), _inherited())
    assert (res["checks"], res["measurements"]) == (502, 12)


# ---- generated tools = port of tools/fq161 --------------------------------------------------------------------------------
def test_F162_tools_are_exactly_the_port_of_fq161():
    assert P.check() == [], "run: python tools/fq162/port_f162.py --write, then review the diff"
    for dst in P.TOOL_FILES.values():                                                 # marked generated near the top
        head = (FQ / dst).read_text(encoding="utf-8").splitlines()[:30]
        assert sum("GENERATED by tools/fq162/port_f162.py" in ln for ln in head) == 1, dst
        assert not any("GENERATED by tools/fq161/port_f161.py from tools/fq160" in ln for ln in head), dst   # old header replaced
    bind = (FQ / "bind_f162.py").read_text(encoding="utf-8")
    assert "import f162_rules as R" in bind and "BINDING_F162.json" in bind and "import mk_runner_f162 as mk_runner" in bind
    assert "'--pf0191'" in bind and "'--pf130-v162'" in bind and "def cmd_manifest(b)" in bind and "def cmd_preflight(b)" in bind
    for dst in P.TOOL_FILES.values():       # no F161 runtime name left in a generated tool (history mentions are allowed)
        t = (FQ / dst).read_text(encoding="utf-8")
        for allowed in ("RUNNER_SHA256SUMS_F161.txt", "BINDING_F161.json", "contracts/offline_f161.json", "tools/fq161", "port_f161",
                        "bind_f161.py", "f161_offline.py", "SX161_Offline_Firewall.ps1", "Run_Offline_F161.cmd", "Run_Performance_F161.bat",
                        "perf_round_f161.py", "roster_freeze_f161.py", "mk_suite_of_record_f161.py", "check_junit_f161.py",
                        "mk_declared_skips_f161.py", "F161: ", "F161 -> F162", "(F160 -> F161", "q2_v161_aud160", "'v161_'", "v161_other"):
            t = t.replace(allowed, "")
        assert "f161" not in t and "_F161" not in t and "SX161" not in t, dst
    off = (FQ / "f162_offline.py").read_text(encoding="utf-8")
    assert "PREFIX = 'SX162-OFFLINE-'" in off and "offline_f162.json" in off and "SX162_Offline_Firewall.ps1" in off
    ps1 = (FQ / "offline" / "SX162_Offline_Firewall.ps1").read_text(encoding="utf-8")
    assert '$RulePrefixRoot = "SX162-OFFLINE-"' in ps1 and '$StageVersion = "1.0.0-F162.0"' in ps1 and "SX161" not in ps1.split("\n", 1)[1]
    rf = (FQ / "roster_freeze_f162.py").read_text(encoding="utf-8")
    assert "hit = n in allnodes" in rf and "'v162_'" in rf and "R.PENDING_WS162" in rf                        # defect 5 + v162
    # the inherited sources the port reads are the committed F161 tools (themselves the checked port of tools/fq160)
    import port_f161
    assert port_f161.check() == []


def test_F162_bind_pf0191_pinned_and_pf130_placeholder_blocked(tmp_path):
    import bind_f162 as BF

    junk = tmp_path / "StatExplore_Permanent_Fixtures_v0.19.1.zip"; junk.write_bytes(b"x")
    b = {"inputs": {"pf0191": {"name": junk.name, "sha256": "@@UNBOUND: hashes --pf0191"},
                    "pf130_v162": {"name": None, "sha256": None, "status": R.PF130_V162_STATUS}}}
    none = dict(source=None, portable=None, kit=None, ata=None, pf018=None, pf019=None, pf0191=None, pf130_v162=None)
    with pytest.raises(R.Refused, match="ARCHIVE_HASH_MISMATCH"):
        BF.cmd_hashes(b, argparse.Namespace(**{**none, "pf0191": junk}))
    assert b["inputs"]["pf0191"]["sha256"].startswith("@@UNBOUND")
    with pytest.raises(R.Refused, match="UNBOUND_PLACEHOLDER"):                       # BLOCKED until f162_rules.PF130_V162_* are set
        BF.cmd_hashes(b, argparse.Namespace(**{**none, "pf130_v162": junk}))
    assert b["inputs"]["pf130_v162"]["sha256"] is None
    assert "pf0191" not in R.Q1_NEW_F162 + R.Q2_NEW_F162 and "pf130_v162" not in R.Q1_NEW_F162 + R.Q2_NEW_F162   # no new PF stage


def test_F162_groups_contracts_q2_aud161_selection(tmp_path):
    import bind_f162 as BF

    src = tmp_path / "src"; (src / "tests").mkdir(parents=True)
    col = {st: {"exit": 0, "selected": [], "canonical": [], "excluded_real_data": [], "files": {}} for st in R.SOURCE_STAGES}
    for f, st in (("tests/test_alpha.py", "suite_g1"), ("tests/test_v160_rel_refusals.py", "v160_rel"),
                  ("tests/test_v161_aud160.py", "v161_aud160"), ("tests/test_v161_pf0191.py", "v161_pf019"),
                  ("tests/test_v162_aud161.py", "v162_aud161"), ("tests/test_v162_kit.py", "v162_kit")):
        (src / f).write_text("def test_a():\n    pass\n")
        col[st]["files"][f] = R.sha(src / f); col[st]["canonical"].append(f + "::test_a"); col[st]["selected"].append(f + "::test_a")
    decl = tmp_path / "decl.json"
    decl.write_text(json.dumps({"version": "F160-SKIPS/1", "skips": []}))
    groups, suites, total, skips = BF.groups_contracts(col, R.load_declared(decl), src)
    assert total == 6 and skips == 0
    assert suites["suites"]["q2_v162_aud161"]["synthetic_canonical"] == ["tests/test_v162_aud161.py::test_a"]
    assert suites["suites"]["q2_v162_aud161"]["file_rule"].startswith("tests/test_v162_*{aud161}")
    assert suites["suites"]["q2_v161_aud160"]["synthetic_canonical"] == ["tests/test_v161_aud160.py::test_a"]
    assert suites["suites"]["v161_pf019"]["tests"] == 1 and suites["suites"]["v162_kit"]["tests"] == 1


def test_F162_stage_inventory_q1_q2():
    import mk_runner_f161 as MR161
    import mk_runner_f162 as MR

    inv, inv161 = MR.stage_inventory(), MR161.stage_inventory()
    assert inv["Q1"] == inv161["Q1"] + R.V162_STAGES and inv["Q2"] == inv161["Q2"] + ["q2_v162_aud161"]   # every F161 stage unchanged
    assert {k: v for k, v in inv["stages"].items() if k in inv161["stages"] and k not in MR.REBOUND_F162 and k != "v161_pf019"} == \
           {k: v for k, v in inv161["stages"].items() if k not in MR.REBOUND_F162 and k != "v161_pf019"}
    assert "FREEZE162-01" in inv["stages"]["v161_pf019"]["f162_note"]
    assert inv["summary"]["Q1_new_over_F161"] == len(R.V162_STAGES) == 4 and inv["summary"]["Q2_new_over_F161"] == 1
    assert len(inv["Q1"]) == len(set(inv["Q1"])) and len(inv["Q2"]) == len(set(inv["Q2"]))
    assert all(v["status"] == "REQUIRED" for v in inv["separate_rounds"].values())
    assert "502" in inv["stages"]["frozen_acceptance"]["change"] and "0.11.2" in inv["stages"]["ata"]["change"]
    assert "455" in inv["stages"]["ata_configured"]["change"] and "may be empty until merged" not in inv["stages"]["v162_records"]["what"]   # records merged


# ---- runner manifest (audit finding on RUNNER_SHA256SUMS_F161.txt) ----------------------------------------------------
def test_F162_manifest_rules_on_a_synthetic_folder(tmp_path):
    d = tmp_path / "r"
    for rel, data in (("a.py", "1"), ("contracts/offline_f162.json", "{}"), ("BINDING_F162.json", "{}"), ("Q1/x/out.txt", "run"),
                      ("Results/SX.zip", "z"), ("sub/__pycache__/a.pyc", "c"), ("historical_docs/Results/keep.txt", "k")):
        (d / rel).parent.mkdir(parents=True, exist_ok=True); (d / rel).write_text(data)
    assert R.manifest_rows(d) == ["BINDING_F162.json", "a.py", "contracts/offline_f162.json", "historical_docs/Results/keep.txt"]
    assert R.manifest_problems(d) == [f"{R.MANIFEST_FINAL} missing (run bind_f162.py manifest after binding / sealing)"]
    (d / R.MANIFEST_FINAL).write_text(R.manifest_text(d), encoding="utf-8")
    assert R.manifest_problems(d) == []
    (d / "BINDING_F162.json").write_text('{"bound": 1}')                             # the v1.6.1 situation: rewritten after the sums
    assert R.manifest_problems(d) == ["hash differs: BINDING_F162.json"]
    (d / R.MANIFEST_FINAL).write_text(R.manifest_text(d), encoding="utf-8"); (d / "new.py").write_text("x")
    assert R.manifest_problems(d) == ["present but unlisted: new.py"]
    (d / "new.py").unlink(); (d / "a.py").unlink()
    assert R.manifest_problems(d) == ["listed but absent: a.py"]


# ---- offline contract / rehearsal --------------------------------------------------------------------------------------------
def test_F162_offline_contract_placeholders_and_kit_cases():
    import f162_offline as O

    c = json.loads((FQ / "contracts" / "offline_f162.json").read_text(encoding="utf-8"))
    assert c["contract"] == "offline_f162" and c["version"] == R.VERSION and c["rule_prefix"] == O.PREFIX == "SX162-OFFLINE-"
    assert c["status"] == "PREDECLARED_UNBOUND"
    holes = O.unbound_paths({k: v for k, v in c.items() if not k.startswith("reference_")})
    assert sorted(holes) == sorted(["candidate.version", "candidate.build", "candidate.exe_sha256", "candidate.portable_zip_sha256",
                                    "candidate.acceptance_fixtures_zip_sha256", "ps1_sha256", "programs", "kit.id", "kit.kit_dir"])
    with pytest.raises(O.Refused, match="UNBOUND_PLACEHOLDER"):
        O.require_bound(c)
    assert O.kit_cases(c)[-2:] == ["X161", "X162"] and c["kit"]["v160_cases"]["aud161_dates"] == "X162"
    assert c["workflow_coverage"]["longitudinal_dates_aud161"] == ["kit:aud161_dates"]
    src = json.loads((FQ161 / "contracts" / "offline_f161.json").read_text(encoding="utf-8"))
    assert {k: v for k, v in c["kit"]["v160_cases"].items() if k != "aud161_dates"} == src["kit"]["v160_cases"]
    assert {k: v for k, v in c["workflow_coverage"].items() if k != "longitudinal_dates_aud161"} == src["workflow_coverage"]
    assert c["reference_programs_v161"] == c["reference_programs_v160"] == c["reference_programs_v151"] and len(c["reference_programs_v161"]) == 19
    for k in ("probe", "state_record", "monitor", "gui_launch_observe_s", "timeouts_s", "workload_steps", "elevation", "known_limitation",
              "rule_scope", "programs_rule"):
        assert c[k] == src[k], k                                                          # the method is unchanged
    assert {k for k in c} - {k for k in src} == {"reference_programs_v161", "reference_programs_v161_note"}
    assert "SX161" not in json.dumps({k: c[k] for k in ("rule_name", "pass_rule", "evidence", "binding_rule", "ps1_sha256")})


def test_F162_offline_rehearsal_contract(tmp_path):
    import f162_offline as O
    import mk_offline_rehearsal_f162 as MO

    junk = tmp_path / "x.json"; junk.write_text("{}")
    with pytest.raises(SystemExit, match="ARCHIVE_HASH_MISMATCH"):
        MO.build(junk)
    assert MO.SEALED_F161_OFFLINE_SHA256 == R.V161_REFERENCE["offline_contract_sha256"]
    if not Path(F161_OFFLINE).is_file():
        pytest.skip("declared skip: SX_F161_OFFLINE_SEALED (the sealed v1.6.1 offline contract, private runner) not available")
    c = MO.build(Path(F161_OFFLINE))
    O.require_bound(c)
    assert c["status"] == "REHEARSAL" and c["candidate"]["portable_zip_sha256"] == R.V161_REFERENCE["portable_sha256"]
    assert c["ps1_sha256"] == _sha(FQ / "offline" / "SX162_Offline_Firewall.ps1") and "X162" not in O.kit_cases(c) and "X161" in O.kit_cases(c)
    assert c["kit"]["id"] == "SX-ACC-1.6.1-1"
    assert not O.workload_problems({"ok": True, "steps": {s: {"ok": True} for s in c["workload_steps"]} | {"kit_subset": {"ok": True, "requested": O.kit_cases(c)}}}, c)


# ---- performance protocol ------------------------------------------------------------------------------------------------
def test_F162_perf_protocol_is_perf161_rev1_with_the_candidate_replaced():
    rev = json.loads((ROOT / "tools" / "perf_protocol_v162_rev1.json").read_text(encoding="utf-8"))
    r161 = json.loads((ROOT / "tools" / "perf_protocol_v161_rev1.json").read_text(encoding="utf-8"))
    r2 = json.loads((ROOT / "tools" / "perf_protocol_v160_rev2.json").read_text(encoding="utf-8"))
    assert rev["id"] == "PERF162-REV-1" and rev["committed_before_any_candidate_measurement"] is True
    for k in ("PERF-REV-1", "PERF-REV-2"):
        assert rev["basis"][k] == r161["basis"][k] and rev["basis"][k]["sha256"] == _sha(ROOT / rev["basis"][k]["file"])
    assert rev["basis"]["PERF161-REV-1"]["sha256"] == _sha(ROOT / "tools" / "perf_protocol_v161_rev1.json")
    m, m1 = rev["matched"], r161["matched"]
    assert {k: v for k, v in m.items() if k not in ("artifacts", "candidate")} == {k: v for k, v in m1.items() if k not in ("artifacts", "candidate")}
    assert m["artifacts"] == ["v140", "v150", "v151", "v162"] and m["candidate"] == "v162" and m["primary"] == "v151"
    for lab in ("v140", "v150", "v151"):                                               # baselines unchanged, re-verified
        assert {k: v for k, v in rev["baselines_verified"][lab].items()} == r161["baselines_verified"][lab]
    nw, nw1 = rev["new_workloads"], r161["new_workloads"]
    for k in ("unchanged_from", "smoke_only"):
        assert nw[k] == nw1[k]
    assert {k: v for k, v in nw["timed"].items() if k != "artifact"} == {k: v for k, v in nw1["timed"].items() if k != "artifact"}
    assert nw["timed"]["ids"] == r2["new_workloads"]["timed"]["ids"] and nw["smoke_only"]["ids"] == r2["new_workloads"]["smoke_only"]["ids"]
    assert rev["gate_rule"] == r161["gate_rule"] and "@@BUILD" in rev["candidate_artifact"]["portable_zip_sha256"]
    # the harness / driver / launchers are those named (by prefix) in PERF161-REV-1 (unchanged since the v1.6.1 build)
    for rel, pre in (("tools/sx_bench_frozen.py", "c9e78a78"), ("tools/perf_newwl_v160.py", "2c68f9b7"), ("tools/perf_block.bat", "ff1e8a77"),
                     ("tools/perf_new_block.bat", "7e2c107a")):
        assert _sha(ROOT / rel).startswith(pre) and pre in r161["change_from_basis"], rel
    opt = json.loads((ROOT / "tools" / "perf_protocol_v162_rev1_opt_v161.json").read_text(encoding="utf-8"))
    o161 = json.loads((ROOT / "tools" / "perf_protocol_v161_rev1_opt_v160.json").read_text(encoding="utf-8"))
    assert opt["matched"]["artifacts"] == ["v161", "v162"] and opt["matched"]["primary"] == "v161" and opt["matched"]["candidate"] == "v162"
    assert {k: v for k, v in opt["matched"].items() if k not in ("artifacts", "primary", "candidate")} == \
           {k: v for k, v in o161["matched"].items() if k not in ("artifacts", "primary", "candidate")}
    a = opt["artifacts"]["v161"]
    assert (a["portable_zip_sha256"], a["kit_zip_sha256"]) == (R.V161_REFERENCE["portable_sha256"], R.V161_REFERENCE["kit_sha256"])
    assert rev["optional_v161_baseline"]["artifacts"] == opt["artifacts"] and "PROPOSED" in rev["optional_v161_baseline"]["substitution"]
    assert "never" in opt["rule"] and "OPTIONAL" in rev["optional_v161_baseline"]["status"] and "PROPOSED" in rev["decision"]


def test_F162_perf_protocol_accepted_by_the_harness():
    sys.path.insert(0, str(ROOT / "tools"))
    import sx_bench_frozen as H

    for f, labels, cand, prim, rpb in (("perf_protocol_v162_rev1.json", ["v140", "v150", "v151", "v162"], "v162", "v151", 7),
                                       ("perf_protocol_v162_rev1_opt_v161.json", ["v161", "v162"], "v162", "v161", 10)):
        a = argparse.Namespace(protocol_revision=str(ROOT / "tools" / f), candidate=cand, warmup=2, reps=20, reps_per_block=rpb,
                               seed=20261214, max_attempts=30)
        assert H.check_protocol_revision(a, labels, prim)["id"].startswith("PERF162-REV-1")
        a.candidate = "v161"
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
    """The assembled F162 runner (published F151 ZIP + F160 / F161 overlays and ports + F162 overlay / port)."""
    if not Path(F151_ZIP).is_file():
        pytest.skip("declared skip: SX_F151_RUNNER_ZIP (published v1.5.1 runner) not available")
    # v1.6.3 FREEZE162-05: assembled in a fresh interpreter from the explicit source path (tests/runner_isolation.py);
    # a runner module preloaded by the calling process (the Q1 session) can no longer be selected
    assemble = _runner_isolation().assemble

    out = tmp_path_factory.mktemp("fq162")
    folder, _info = assemble(FQ, "mk_runner_f162", F151_ZIP, out)                  # assembled once (0), then refused (1)
    return folder


def _py(runner, code):
    return subprocess.run([sys.executable, "-B", "-c", code], cwd=runner, capture_output=True, text=True, timeout=300)


def _bind(runner, *args):
    return subprocess.run([sys.executable, "-B", "bind_f162.py", *args], cwd=runner, capture_output=True, text=True, timeout=300)


def test_F162_runner_assembly_isolated_from_preloaded_runner_modules(runner, tmp_path_factory):
    """v1.6.3 FREEZE162-05: the resolved module paths of the fixture's assembly are the source tools; with the runner's
    own modules loaded first (the v1.6.2 Q1 session), the v1.6.2 in-process fixture import reproduces the setup error
    (red control) while the isolated assembly still selects only source modules and assembles."""
    info = json.loads((runner.parent / "assembly_modules.json").read_text(encoding="utf-8"))
    for name, folder in (("mk_runner_f162", FQ), ("f162_rules", FQ), ("port_f162", FQ), ("f161_rules", FQ161)):
        assert Path(info["modules"][name]) == (folder / f"{name}.py").resolve(), (name, info["modules"].get(name))
    code = ("import sys, json\nfrom pathlib import Path\n"
            "runner, root, fq, f151, legacy_out, iso_out = sys.argv[1:7]\n"
            "sys.path.insert(0, runner)\n"
            "import f160_rules, f161_rules, f162_rules, f162, mk_runner_f162\n"
            "out = {'pre': {m: sys.modules[m].__file__ for m in ('f160_rules', 'f161_rules', 'f162_rules', 'f162', 'mk_runner_f162')}}\n"
            "sys.path.insert(0, root); sys.path.insert(0, fq)\n"
            "import mk_runner_f162 as MR\n"
            "out['legacy_module'] = MR.__file__\n"
            "try:\n    out['legacy'] = MR.main([f151, legacy_out])\n"
            "except FileNotFoundError as e:\n    out['legacy'] = 'FileNotFoundError ' + Path(e.filename).name\n"
            "import importlib.util as u\n"
            "spec = u.spec_from_file_location('_iso', Path(root) / 'tests' / 'runner_isolation.py')\n"
            "I = u.module_from_spec(spec); spec.loader.exec_module(I)\n"
            "ts = u.spec_from_file_location('_tmod', Path(root) / 'tests' / 'test_v162_kit_fq162.py')\n"
            "T = u.module_from_spec(ts); ts.loader.exec_module(T)\n"
            "out['test_module'] = {n: getattr(T, n).__file__ for n in ('R', 'P', 'R161', 'R160')}; out['stashed'] = T._RESTORE.stashed\n"
            "T._RESTORE()\n"
            "folder, iso = I.assemble(Path(fq), 'mk_runner_f162', f151, Path(iso_out))\n"
            "out['isolated'] = iso['modules']; out['folder_ok'] = (folder / 'f162.py').is_file()\n"
            "print(json.dumps(out))\n")
    legacy, iso = tmp_path_factory.mktemp("l"), tmp_path_factory.mktemp("i")        # short roots (Windows path limit)
    p = subprocess.run([sys.executable, "-B", "-c", code, str(runner), str(ROOT), str(FQ), F151_ZIP, str(legacy), str(iso)],
                       cwd=legacy, capture_output=True, text=True, timeout=1800)
    assert p.returncode == 0, p.stderr[-3000:]
    o = json.loads(p.stdout.strip().splitlines()[-1])
    assert all(Path(f).resolve().parent == runner.resolve() for f in o["pre"].values()), o["pre"]
    assert Path(o["legacy_module"]).resolve().parent == runner.resolve()               # the shadowing (red control)
    assert o["legacy"] == "FileNotFoundError acceptance_f161.json"                    # the v1.6.2 Q1 setup error
    assert o["test_module"] and all(Path(f).resolve().is_relative_to(ROOT / "tools") for f in o["test_module"].values())
    assert {"f160_rules", "f161_rules"} <= set(o["stashed"])                         # REV1-P3-1: the runner copies were set aside
    assert o["folder_ok"] and all(Path(f).resolve().is_relative_to(ROOT / "tools") for f in o["isolated"].values())
    assert Path(o["isolated"]["mk_runner_f162"]) == (FQ / "mk_runner_f162.py").resolve()


def test_F162_runner_modules_stage_lists_and_refusals(runner):
    code = ("import sys, json, copy; sys.path.insert(0, '.'); import f162, f162_stages as s, combined as c, runner as rn\n"
            "inv = json.load(open('contracts/stage_inventory_f162.json'))\n"
            "out = [f162.VERSION, f162.PREDECESSOR, c.Q1 == inv['Q1'], c.Q2 == inv['Q2'], c.LABEL, sorted(f162.NEW_CASE_IDS),\n"
            "       f162.INHERITED_CONTRACT_FILE, set(f162.V162_STAGES) <= set(s.SOURCE_SUITE_STAGES),\n"
            "       set(f162.V161_STAGES) <= set(s.SOURCE_SUITE_STAGES), 'q2_v162_aud161' in s.Q2_SUITES, 'q2_v161_aud160' in s.Q2_SUITES]\n"
            "for rnd in ('Q1', 'Q2', 'PERF', 'OFFLINE'):\n"
            "    try: f162.require_bound(rnd); out.append('ran')\n"
            "    except f162.Refused as e: out.append(e.reason)\n"
            "b = copy.deepcopy(f162.B); b['offline']['disposition'] = {'status': 'DEFERRED_OWNER_APPROVED'}\n"
            "try: f162.offline_deferred(b); out.append('deferred-accepted')\n"
            "except f162.Refused as e: out.append(e.reason)\n"
            "out.append(s.pf019({'found': {}}, None)['status'])\n"
            "out.append(f162.root_length_problem('E:\\\\sx162fq'))\n"
            "out.append(rn.local_manifest())\n"
            "out.append(f162.check_acceptance_contract.__doc__.split(':')[0])\n"
            "print(json.dumps(out))\n")
    p = _py(runner, code)
    assert p.returncode == 0, p.stderr[-2000:]
    o = json.loads(p.stdout.strip().splitlines()[-1])
    assert o[:11] == ["1.0.0-F162.0", "1.0.0-F161.0", True, True, "SX_F162", ["X162"], "contracts/acceptance_f161.json", True, True, True, True]
    assert o[11:15] == ["UNBOUND_PLACEHOLDER"] * 4 and o[15] == "BINDING_MALFORMED" and o[16] == "BLOCKED" and o[17] is None
    assert o[18] >= 170 and o[19] == "SX-ACC-1.6.2-1"
    old = (runner / "SHA256SUMS_F161.txt").read_text(encoding="utf-8").split()
    new = (runner / "SHA256SUMS.txt").read_text(encoding="utf-8").split()
    assert old[1::2] == new[1::2] and old[0::2] != new[0::2]                          # restated, same list
    combined = (runner / "combined.py").read_text(encoding="utf-8")
    assert "f162.root_length_problem(ROOT)" in combined and "v1.6.2 corrective-candidate" in combined
    st = (runner / "f162_stages.py").read_text(encoding="utf-8")
    assert "empty predeclared stage" in st and "def pf019(c, d):" in st and "f162._R.Q1_NEW_F162" in st
    assert (runner / "f162.py").read_text(encoding="utf-8").startswith('"""StatExplore v1.6.2 Final Qualification runner 1.0.0-F162.0')
    for f in ("f151.py", "BINDING_F151.json", "f160.py", "f160_rules.py", "f161.py", "f161_rules.py", "bind_f161.py", "binding_F161.diff",
              "binding_F162.diff", "RUNNER_SHA256SUMS_F161.txt", "contracts/acceptance_f160.json"):
        assert (runner / f).is_file(), f                                              # history stays
    assert not (runner / "BINDING_F161.json").exists()                                # no unbound F161 skeleton in a v1.6.2 runner
    assert (runner / "f161_rules.py").read_bytes() == (FQ161 / "f161_rules.py").read_bytes()
    assert not (runner / R.MANIFEST_FINAL).exists()                                   # the final manifest exists only after binding
    sums = [ln.split("  ", 1) for ln in (runner / R.MANIFEST_ASSEMBLY).read_text(encoding="utf-8").splitlines()]
    assert sums and all(_sha(runner / n) == h for h, n in sums)
    assert {n for _h, n in sums} == set(R.manifest_rows(runner)) - {R.MANIFEST_ASSEMBLY}


def test_F162_runner_binding_layout_coverage_and_acceptance(runner, tmp_path):
    b = json.loads((runner / "BINDING_F162.json").read_text(encoding="utf-8"))
    assert b["runner"] == R.VERSION and b["predecessor_runner"] == R.PREDECESSOR and b["binding_status"] == "UNBOUND"
    c = b["candidate"]
    assert c["version"] == "1.6.2" and c["source_root"] == "statexplore-1.6.2" and c["baseline_build_commit"].startswith("e23cff25")
    assert [x[:7] for x in c["additional_ancestors"]] == ["3b4309b", "2d8f5fd", "241076d", "fa919a9"]
    assert b["inputs"]["pf019"]["sha256"].startswith("@@UNBOUND") and b["inputs"]["pf0191"]["sha256"].startswith("@@UNBOUND")
    assert b["inputs"]["pf130_v162"]["sha256"] is None and b["inputs"]["pf130_v162"]["status"].startswith("BLOCKED: PLACEHOLDER")
    assert b["inputs"]["portable"]["name"] == "StatExplore-1.6.2-portable.zip" and b["v161_reference"] == R.V161_REFERENCE
    K = b["acceptance_kit"]
    assert (K["contract"], K["inherited_contract"], K["expected_checks"], K["new_cases"]) == ("SX-ACC-1.6.2-1", "SX-ACC-1.6.1-1", 502, ["X162"])
    assert b["contract_files"]["contracts/acceptance_f161.json"] == R.INHERITED_ACCEPTANCE_SHA256
    assert _sha(runner / "contracts/acceptance_f161.json") == R.INHERITED_ACCEPTANCE_SHA256
    assert b["ata"]["adapter"] == "0.11.2" and b["v160_reference"]["build_commit"].startswith("3b4309b")
    assert "disposition" not in b["perf"] and "disposition" not in b["offline"] and b["offline"]["contract"] == "contracts/offline_f162.json"
    assert "perf_protocol_v162_rev1.json" in b["perf"]["protocol_revision"]
    bind = (runner / "bind_f162.py").read_text(encoding="utf-8")
    for key in ("b3_source_groups_f162_sha256", "source_suites_f162_sha256", "q2_recovery_f162_sha256"):   # seal binds these keys
        assert key in b["source_suites"] and f"'{key}'" in bind, key
    assert not [k for k in b["source_suites"] if "_f161_" in k or "_f160_" in k]
    p = _bind(runner, "coverage")
    assert p.returncode == 0 and "0 without an owning subcommand" in p.stdout, p.stdout[-800:]
    p = _bind(runner, "acceptance", "--contract", str(_contract_162_module(tmp_path)))
    assert p.returncode == 0, p.stdout + p.stderr
    b2 = json.loads((runner / "BINDING_F162.json").read_text(encoding="utf-8"))
    assert b2["acceptance_kit"]["checks"] == 502 and b2["acceptance_kit"]["measurements"] == 12 and b2["binding_status"] == "PARTIAL"
    acc = json.loads((runner / "contracts/acceptance_f162.json").read_text(encoding="utf-8"))
    assert acc["status"] == "BOUND" and acc["contract"] == "SX-ACC-1.6.2-1" and acc["inventory"]["X162"] == X162
    p = _bind(runner, "acceptance", "--contract", str(E23_CONTRACT))                  # the v1.6.1 contract is refused
    assert p.returncode == 1 and "CONTRACT_MISMATCH" in p.stdout


def _fill(o, path=""):
    """Synthetic stand-ins for every placeholder outside perf / evidence (simulates a completed bind + seal)."""
    if isinstance(o, dict):
        return {k: _fill(v, f"{path}{k}.") for k, v in o.items()}
    if isinstance(o, list):
        return [_fill(v, f"{path}{i}.") for i, v in enumerate(o)]
    if isinstance(o, str) and o.startswith("@@UNBOUND") and not path.startswith(("perf.", "evidence.", "contract_files.contracts/perf_f162.json")):
        return "SYNTHETIC-BOUND"
    return o


def test_F162_final_manifest_written_after_binding_and_clean_preflight(runner, tmp_path):
    """The v1.6.1 defect reproduced and fixed: the assembly manifest no longer matches BINDING_F162.json / offline_f162.json
    after binding; `manifest` (refused while unsealed) writes the final manifest after binding; `preflight` is clean on it
    and NOT clean after a later unmanifested binding change, a code change or a stray file."""
    r = tmp_path / "sx162fq"
    shutil.copytree(runner, r, ignore=shutil.ignore_patterns("__pycache__"))
    p = _bind(r, "preflight")
    assert p.returncode == 1 and "RUNNER_SHA256SUMS_F162.txt missing" in p.stdout and "PREFLIGHT NOT CLEAN" in p.stdout
    p = _bind(r, "manifest")
    assert p.returncode == 1 and "UNBOUND_PLACEHOLDER" in p.stdout and not (r / R.MANIFEST_FINAL).exists()
    # synthetic bind + seal: offline contract bound, every contract file present and sealed, binding without open placeholders
    off = json.loads((r / "contracts/offline_f162.json").read_text(encoding="utf-8"))
    off = _fill(off); off["programs"] = ["StatExplore.exe"]; off["status"] = "BOUND"
    (r / "contracts/offline_f162.json").write_text(json.dumps(off, indent=2) + "\n", encoding="utf-8")
    b = _fill(json.loads((r / "BINDING_F162.json").read_text(encoding="utf-8")))
    b["offline"]["contract_sha256"] = _sha(r / "contracts/offline_f162.json")
    for rel in b["contract_files"]:
        if rel != "contracts/perf_f162.json":
            if not (r / rel).is_file():
                (r / rel).write_text('{"status": "BOUND", "synthetic": true}\n', encoding="utf-8")
            b["contract_files"][rel] = _sha(r / rel)
    (r / "BINDING_F162.json").write_text(json.dumps(b, indent=1) + "\n", encoding="utf-8")
    hist_before = (r / R.MANIFEST_ASSEMBLY).read_bytes()
    assembly = dict(ln.split("  ", 1)[::-1] for ln in hist_before.decode("utf-8").splitlines())
    assert assembly["BINDING_F162.json"] != _sha(r / "BINDING_F162.json")            # exactly the RUNNER_SHA256SUMS_F161 situation
    assert assembly["contracts/offline_f162.json"] != _sha(r / "contracts/offline_f162.json")
    p = _bind(r, "manifest")
    assert p.returncode == 0 and "written after binding" in p.stdout, p.stdout + p.stderr
    final = dict(ln.split("  ", 1)[::-1] for ln in (r / R.MANIFEST_FINAL).read_text(encoding="utf-8").splitlines())
    assert final["BINDING_F162.json"] == _sha(r / "BINDING_F162.json") and final["contracts/offline_f162.json"] == b["offline"]["contract_sha256"]
    assert final[R.MANIFEST_ASSEMBLY] == hashlib.sha256(hist_before).hexdigest() and (r / R.MANIFEST_ASSEMBLY).read_bytes() == hist_before
    assert set(final) == set(R.manifest_rows(r))
    p = _bind(r, "preflight")
    assert p.returncode == 0 and "PREFLIGHT CLEAN" in p.stdout, p.stdout
    assert json.loads((r / "BINDING_F162.json").read_text(encoding="utf-8")) == b      # manifest / preflight never rewrite the binding
    # a later binding change without a new manifest (the v1.6.1 timing) -> not clean; re-running manifest -> clean again
    b["evidence"] = {"q1_zip_name": "SX_F162_Q1_x.zip", "q1_zip_sha256": "0" * 64}
    (r / "BINDING_F162.json").write_text(json.dumps(b, indent=1) + "\n", encoding="utf-8")
    p = _bind(r, "preflight")
    assert p.returncode == 1 and "hash differs: BINDING_F162.json" in p.stdout
    assert _bind(r, "manifest").returncode == 0 and _bind(r, "preflight").returncode == 0
    # code changed after assembly -> manifest refused, preflight not clean; a stray file -> not clean
    (r / "runner.py").write_bytes((r / "runner.py").read_bytes() + b"\n# changed\n")
    p = _bind(r, "preflight")
    assert p.returncode == 1 and "changed since assembly: runner.py" in p.stdout and "hash differs: runner.py" in p.stdout
    assert _bind(r, "manifest").returncode == 1
    (r / "runner.py").write_bytes((runner / "runner.py").read_bytes()); (r / "stray.txt").write_text("x")
    p = _bind(r, "preflight")
    assert p.returncode == 1 and "present but unlisted: stray.txt" in p.stdout
    (r / "stray.txt").unlink()
    assert _bind(r, "preflight").returncode == 0
