"""v1.6.3 KIT: qualification runner 1.0.0-F163.0 (tools/fq163): F163 rules over the unchanged F162 / F161 / F160 rules
(v163_* stages, SX-ACC-1.6.3-1 = the SEALED SX-ACC-1.6.2-1 + X163, ATA 0.11.3, PF pins / PF130 placeholder of F162
unchanged, perf / offline REQUIRED, short runner root, OfflineRuns = run output), the generated F163 developer tools =
the token port of tools/fq162, the assembled runner (published v1.5.1 body + F160 / F161 / F162 overlays and ports + F163
port; FREEZE162-04 carried), the runner fixture assembled in a fresh interpreter from explicit source paths
(FREEZE162-05, tests/runner_isolation.py) with the preloaded-modules control, the FINAL runner manifest written after
binding and its clean preflight, the offline contract and its rehearsal, and the performance protocol PERF163-REV-1 (+ the
optional separate v1.6.1 block, unchanged in substance).
Synthetic data only; the published v1.5.1 runner ZIP (SX_F151_RUNNER_ZIP) and the sealed v1.6.2 offline contract
(SX_F162_OFFLINE_SEALED) are used when available (declared skips otherwise, as in tests/test_v162_kit_fq162.py)."""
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
FQ = ROOT / "tools" / "fq163"
FQ162 = ROOT / "tools" / "fq162"
# v1.6.3 REV1-P3-1 (FREEZE162-05): preloaded runner copies of the tool modules (the Q1 worker) are set aside while this
# module runs, so its module- and function-level imports resolve to the source tools (tests/runner_isolation.py)
def _isolation_module():
    import importlib.util as _u

    spec = _u.spec_from_file_location("_sx_runner_isolation", Path(__file__).resolve().with_name("runner_isolation.py"))
    mod = _u.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_ISO = _isolation_module()
_DIRS = [ROOT / "tools" / d for d in ('fq163', 'fq162', 'fq161', 'fq160')]
_RESTORE = _ISO.prefer_source(ROOT / "tools", _DIRS)
import f163_rules as R  # noqa: E402
import port_f163 as P  # noqa: E402

import f162_rules as R162  # noqa: E402  (the same module objects f163_rules re-exports)
import f161_rules as R161  # noqa: E402
import f160_rules as R160  # noqa: E402

_ISO.assert_source([R, P, R162, R161, R160], ROOT / "tools")


@pytest.fixture(scope="module", autouse=True)
def _put_back_preloaded_runner_modules():
    # final audit: another test module's teardown may have put runner copies back; set them aside again
    restore = _ISO.prefer_source(ROOT / "tools", _DIRS)
    yield
    restore()
    _RESTORE()

F151_ZIP = os.environ.get("SX_F151_RUNNER_ZIP", r"E:\sx_v160_work\in\References\StatExplore-1.5.1-Qualification-Runner.zip")
F162_OFFLINE = os.environ.get("SX_F162_OFFLINE_SEALED", r"E:\sx162fq\contracts\offline_f162.json")
X163 = ["X163.date.relative_text_refused", "X163.date.origin_fixed", "X163.date.fixed_duplicate_control",
        "X163.date.excel_blank_control", "X163.reshape.numeric_schedule_refused", "X163.reshape.iso_replay",
        "X163.preflight.ar1_date_note"]
DC3_CONTRACT = ROOT / "tests" / "fixtures" / "v163" / "contract_SX-ACC-1.6.2-1.py"      # byte copy of dc386fb:.../contract.py
DC3_CONTRACT_SHA256 = "88830892972c8757ef6806cfee3df31492c079148edcfcc95fba04597293bc8f"
F162_EVIDENCE_BINDING = ROOT / "tests/fixtures/v162/PF130_candidate/bound_v1.6.2-dc386fb/runner/BINDING_F162.json"


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _inherited() -> dict:
    return json.loads((FQ / "inherited" / "acceptance_f162.json").read_text(encoding="utf-8"))


def _new(inh: dict) -> dict:
    """SX-ACC-1.6.3-1 in contract_from_module layout: the inherited contract + X163 (synthetic, independent of src)."""
    n = {k: copy.deepcopy(v) for k, v in inh.items() if k != "status"}
    n["contract"] = "SX-ACC-1.6.3-1"
    n["inventory"]["X163"] = list(X163)
    n["case_fixtures"]["X163"] = []
    return n


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def _kit_case_ids():
    """cases_v163.CHECK_IDS once the kit workstream has merged it (built in parallel), else None."""
    try:
        from statexplore.acceptance import cases_v163
    except ImportError:
        return None
    return cases_v163.CHECK_IDS


def _contract_163_module(tmp: Path) -> Path:
    """The SX-ACC-1.6.3-1 contract module: the live contract.py once the kit workstream has added X163 to it; until then
    the pinned dc386fb contract (SX-ACC-1.6.2-1) + X163 (the kit case's ids when merged, else the predeclared ids)."""
    live = ROOT / "src/statexplore/acceptance/contract.py"
    if 'CONTRACT_VERSION = "SX-ACC-1.6.3-1"' in live.read_text(encoding="utf-8"):
        return live
    assert _sha(DC3_CONTRACT) == DC3_CONTRACT_SHA256
    ids = (_kit_case_ids() or {"X163": R.X163_IDS})["X163"]
    p = tmp / "contract_sx_acc_163_synthetic.py"
    p.write_text(DC3_CONTRACT.read_text(encoding="utf-8") + "\n# synthetic SX-ACC-1.6.3-1 (tests/test_v163_kit_fq163.py)\n"
                 f'CONTRACT_VERSION = "SX-ACC-1.6.3-1"\nINVENTORY["X163"] = {ids!r}\nCASE_FIXTURES["X163"] = []\nCASE_ORDER.append("X163")\n',
                 encoding="utf-8")
    return p


# ---- stage rules ---------------------------------------------------------------------------------------------------
def test_F163_stage_rules_new_and_inherited_unchanged():
    assert R.suite_stage("tests/test_v163_aud162.py") == "v163_aud162" and R.suite_stage("tests/test_v163_kit_fq163.py") == "v163_kit"
    assert R.suite_stage("tests/test_v163_time_audit.py") == "v163_time" and R.suite_stage("tests/test_v163_kit_cases.py") == "v163_kit"
    assert R.suite_stage("tests/test_v163_kit.py") == "v163_kit" and R.suite_stage("tests/test_v163_records.py") == "v163_records"
    assert R.suite_stage("tests/test_v163_kit_owner_bundle.py") == "v163_kit" and R.suite_stage("tests/test_v163_zzz.py") == "v163_other"
    assert R.suite_stage("tests/test_v162_aud161.py") == "v162_aud161" and R.suite_stage("tests/test_v161_pf0191.py") == "v161_pf019"
    assert R.suite_stage("tests/test_v162_zzz.py") == "v162_other" and R.suite_stage("tests/test_gui.py") is None
    files = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "tests").glob("test_*.py"))
    g = R.suite_groups(files)
    assert R.check_suite_files(g) == len(files)
    assert not g["v163_other"] and not g["v162_other"] and not g["v161_other"], (g["v163_other"], g["v162_other"], g["v161_other"])
    v163 = [f for f in files if f.startswith("tests/test_v163_")]
    assert v163 and all(any(f in g[s] for s in R.V163_STAGES[:-1]) for f in v163)          # every tests/test_v163*.py has its stage
    assert g["v163_aud162"] and "tests/test_v163_kit_fq163.py" in g["v163_kit"] and "tests/test_v163_kit_owner_bundle.py" in g["v163_kit"]
    assert set(R.PENDING_WS163) <= {"time", "records"}                                  # integrator sets () after the merges
    assert all(g[f"v163_{w}"] for w in R.WS163 if w not in R.PENDING_WS163), "a merged v163 stage is empty"
    # F162 stages = the F162 rule's lists for the same tree without the v1.6.3 files (no inherited file moves)
    g162 = R162.suite_groups([f for f in files if not f.startswith("tests/test_v163_")])
    assert {k: v for k, v in g.items() if not k.startswith("v163_")} == g162
    bad = copy.deepcopy(g); bad["suite_g1"].append(g["v163_aud162"][0])
    with pytest.raises(R.Refused, match="ROSTER_DUPLICATE_ROW"):
        R.check_suite_files(bad)
    bad = copy.deepcopy(g); bad["v163_other"].append(bad["v163_aud162"].pop())
    with pytest.raises(R.Refused, match="CONTRACT_MISMATCH"):
        R.check_suite_files(bad)
    assert R.Refused is R162.Refused is R161.Refused is R160.Refused and R.load_declared is R160.load_declared   # inherited objects
    assert R.SOURCE_STAGES[:len(R162.SOURCE_STAGES)] == R162.SOURCE_STAGES and R.SOURCE_STAGES[len(R162.SOURCE_STAGES):] == R.V163_STAGES
    assert R.V161_FILE_STAGES is R162.V161_FILE_STAGES and R.PENDING_WS162 == () and R.Q1_NEW_F162 is R162.Q1_NEW_F162
    assert R.PF019_SHA256 is R162.PF019_SHA256 and R.REPLACED_STAGES is R162.REPLACED_STAGES   # module __getattr__ / re-export


def test_F163_identity_ancestry_pins_and_dispositions():
    assert (R.VERSION, R.PREDECESSOR, R.CANDIDATE_VERSION, R.SOURCE_ROOT) == ("1.0.0-F163.0", "1.0.0-F162.0", "1.6.3", "statexplore-1.6.3")
    assert R.ANCESTORS["v1.6.2"] == "dc386fb082df73dd2606428cc3751da6a4de9b12" and set(R162.ANCESTORS.items()) <= set(R.ANCESTORS.items())
    assert [R.ANCESTORS[k][:7] for k in ("v1.6.2", "v1.6.1", "v1.6.0", "v1.5.1", "v1.5.0", "v1.4.0")] == \
           ["dc386fb", "e23cff2", "3b4309b", "2d8f5fd", "241076d", "fa919a9"]
    assert R.SOURCE_PINS == R162.SOURCE_PINS == R160.SOURCE_PINS
    for rel, prefix in R.SOURCE_PINS.items():                         # worker.R / packages.lock.json unchanged in this tree
        assert _sha(ROOT / rel).startswith(prefix), rel
    assert all(v["status"] == "REQUIRED" for v in R.DISPOSITIONS.values())
    assert all("never DEFERRED" in v["basis"] and "owner" in v["basis"] and "v1.6.3" in v["basis"] for v in R.DISPOSITIONS.values())
    assert "general firewall stays enabled" in R.DISPOSITIONS["offline"]["basis"] and "perf_protocol_v163_rev1.json" in R.DISPOSITIONS["perf"]["basis"]
    A = R.ATA_REFERENCE
    assert A["adapter"] == "0.11.3" and A["contract"] == "ATA-CONTRACT-1.10.0" and A["runtime_rule"] == "CANDIDATE_INVENTORY_1.6.0"
    assert A["inherited_configured_inventory"] == 463 and A["pilot_kit_dir"] == "StatExplore-1.6.3-ATA-Pilot-Kit"
    assert {k: v for k, v in A.items() if k not in ("adapter", "pilot_kit_dir", "inherited_configured_inventory")} == \
           {k: v for k, v in R162.ATA_REFERENCE.items() if k not in ("adapter", "pilot_kit_dir", "inherited_configured_inventory")}
    assert (R.PF0191_SHA256, R.PF130_V162_SHA256, R.PF130_V162_STATUS) == (R162.PF0191_SHA256, None, R162.PF130_V162_STATUS)
    assert {k: v for k, v in R.ARCHIVES.items() if k not in ("source", "portable", "kit", "ata")} == \
           {k: v for k, v in R162.ARCHIVES.items() if k not in ("source", "portable", "kit", "ata")}
    assert R.ARCHIVES["portable"] == "StatExplore-1.6.3-portable.zip" and R.ARCHIVES["source"] == "statexplore-1.6.3-source.zip"
    assert R.ROOT_MAX_CHARS == 20 and R.root_length_problem("E:\\sx163fq") is None
    p = R.root_length_problem("E:\\sx_v163_work\\freeze\\fq\\FQ163\\StatExplore-1.6.3-Qualification-Runner")
    assert "PathTooLongError" in p and "E:\\sx163fq" in p
    assert R.Q2_SUITES == {**R162.Q2_SUITES, "q2_v163_aud162": ("aud162",)} and R.Q2_SUITE_STAGES["q2_v163_aud162"] == R.V163_STAGES
    assert R.Q1_NEW_F163 == R.V163_STAGES and R.Q2_NEW_F163 == ["q2_v163_aud162"]


def test_F163_v162_reference_is_the_sealed_v162_binding():
    """V162_REFERENCE = the sealed F162 binding (evidence copy committed with the v1.6.2 PF130 binding)."""
    assert _sha(F162_EVIDENCE_BINDING) == R.V162_REFERENCE["binding_sha256"]
    b = json.loads(F162_EVIDENCE_BINDING.read_text(encoding="utf-8"))
    V = R.V162_REFERENCE
    assert b["runner"] == V["runner"] and b["candidate"]["build_commit"] == V["build_commit"] == R.ANCESTORS["v1.6.2"]
    assert (b["inputs"]["portable"]["sha256"], b["inputs"]["source"]["sha256"], b["inputs"]["acceptance_fixtures"]["sha256"],
            b["inputs"]["ata"]["sha256"]) == (V["portable_sha256"], V["source_sha256"], V["kit_sha256"], V["ata_kit_sha256"])
    assert b["contract_files"]["contracts/acceptance_f162.json"] == V["acceptance_contract_sha256"] == R.INHERITED_ACCEPTANCE_SHA256
    assert b["offline"]["contract_sha256"] == b["contract_files"]["contracts/offline_f162.json"] == V["offline_contract_sha256"]
    assert {k: b["ata"][k] for k in ("adapter", "contract", "runtime_rule", "configured_testcases", "configured_subtests")} == V["ata"]
    assert b["acceptance_kit"]["checks"] == 502 and b["acceptance_kit"]["measurements"] == 12


# ---- acceptance rule ---------------------------------------------------------------------------------------------------
def test_F163_inherited_contract_is_the_sealed_v162_contract_and_its_regeneration():
    p = FQ / "inherited" / "acceptance_f162.json"
    assert _sha(p) == R.INHERITED_ACCEPTANCE_SHA256 == "1bd97e9b87b9e94967633b5a24dae48299e9aa51682c30821f75cef29cff4848"
    inh = _inherited()
    assert inh["status"] == "BOUND" and inh["contract"] == "SX-ACC-1.6.2-1"
    assert sum(map(len, inh["inventory"].values())) == 502 and sum(map(len, inh["measurements"].values())) == 12
    assert inh["inventory"]["X162"] == R.X162_IDS and inh["inventory"]["X161"] == R.X161_IDS
    assert {n: inh["fixtures"][n] for n in R.SANITIZED_PINS} == R.SANITIZED_PINS
    # regeneration from dc386fb:src/statexplore/acceptance/contract.py (byte copy, pinned) with the bind rule's layout
    assert _sha(DC3_CONTRACT) == DC3_CONTRACT_SHA256
    new = R.contract_from_module(_load(DC3_CONTRACT, "sx_contract_dc3"))
    cf = new.pop("case_fixtures"); new.pop("case_order", None)
    regen = (json.dumps({"status": "BOUND", **new, "case_fixtures": cf}, indent=1, sort_keys=True) + "\n").encode("utf-8")
    assert regen == p.read_bytes()
    # the inherited F162 rule accepts the sealed contract over its own inherited one (the chain is intact)
    f161 = json.loads((FQ162 / "inherited" / "acceptance_f161.json").read_text(encoding="utf-8"))
    assert R162.check_acceptance_contract({k: v for k, v in inh.items() if k != "status"}, f161)["checks"] == 502


def test_F163_acceptance_rule_positive_and_red():
    inh = _inherited()
    assert R.check_acceptance_contract(_new(inh), inh) == {"checks": 509, "measurements": 12, "inherited_checks": 502, "new": {"X163": 7}}
    reds = []
    n = _new(inh); n["inventory"]["X162"][0] = "X162.changed"; reds.append(n)                     # inherited id changed
    n = _new(inh); n["inventory"]["X163"] = X163[:-1]; reds.append(n)                              # X163 id missing
    n = _new(inh); n["inventory"]["X163"] = X163[1:] + X163[:1]; reds.append(n)                    # X163 order
    n = _new(inh); n["measurements"]["X163"] = ["X163.t_s"]; reds.append(n)                        # X163 measurement
    n = _new(inh); n["inventory"]["Y163"] = ["Y163.a"]; reds.append(n)                             # another new case
    n = _new(inh); n["fixtures"]["StatExplore_Test48D_GEE.csv"] = "0" * 64; reds.append(n)          # fixture pin changed
    n = _new(inh); n["case_fixtures"]["X163"] = ["StatExplore_Test48D_GEE.csv"]; reds.append(n)    # X163 consumes a fixture
    n = _new(inh); n["measurements"]["60"] = []; reds.append(n)                                    # inherited measurement gone
    n = _new(inh); n["contract"] = "SX-ACC-1.6.2-1"; reds.append(n)                                 # contract id
    n = _new(inh); del n["inventory"]["X162"]; reds.append(n)                                      # inherited X162 dropped
    for bad in reds:
        with pytest.raises(R.Refused, match="CONTRACT_MISMATCH"):
            R.check_acceptance_contract(bad, inh)
    old = {**inh, "contract": "SX-ACC-1.6.1-1"}                                                    # wrong inherited contract
    with pytest.raises(R.Refused, match="CONTRACT_MISMATCH"):
        R.check_acceptance_contract(_new(inh), old)


def test_F163_acceptance_rule_against_the_kit_case_and_contract(tmp_path):
    """X163_IDS = the predeclared ids (= the kit case's own ids once cases_v163 is merged); the SX-ACC-1.6.3-1 contract module
    (live once the kit workstream adds X163 to contract.py, else the pinned dc386fb contract + X163) satisfies the rule: 509 / 12."""
    assert R.X163_IDS == X163 and R.NEW_CASE_IDS == {"X163": X163}
    ids = _kit_case_ids()
    if ids is not None:
        assert ids == {"X163": X163}
    m = _load(_contract_163_module(tmp_path), "sx_contract_163")
    assert m.CONTRACT_VERSION == "SX-ACC-1.6.3-1" and m.INVENTORY["X163"] == X163
    res = R.check_acceptance_contract(R.contract_from_module(m), _inherited())
    assert (res["checks"], res["measurements"]) == (509, 12)


# ---- generated tools = port of tools/fq162 --------------------------------------------------------------------------------
def test_F163_tools_are_exactly_the_port_of_fq162():
    assert P.check() == [], "run: python tools/fq163/port_f163.py --write, then review the diff"
    for dst in P.TOOL_FILES.values():                                                 # marked generated near the top
        head = (FQ / dst).read_text(encoding="utf-8").splitlines()[:30]
        assert sum("GENERATED by tools/fq163/port_f163.py" in ln for ln in head) == 1, dst
        assert not any("GENERATED by tools/fq162/port_f162.py from tools/fq161" in ln for ln in head), dst   # old header replaced
    bind = (FQ / "bind_f163.py").read_text(encoding="utf-8")
    assert "import f163_rules as R" in bind and "BINDING_F163.json" in bind and "import mk_runner_f163 as mk_runner" in bind
    assert "def cmd_manifest(b)" in bind and "def cmd_preflight(b)" in bind and "RUNNER_SHA256SUMS_F163.txt" in bind
    assert "'the inherited sealed SX-ACC-1.6.2-1 contract file changed'" in bind and "is not an F163 binding'" in bind
    for dst in P.TOOL_FILES.values():       # no F162 runtime name left in a generated tool (history mentions are allowed)
        t = re.sub(r"(?m)^(#|rem) GENERATED by tools/fq163/port_f163\.py .*$", "", (FQ / dst).read_text(encoding="utf-8"))
        for allowed in ("tools/fq162", "tools/fq161", "port_f162", "port_f161", "RUNNER_SHA256SUMS_F161.txt", "BINDING_F161.json",
                        "contracts/offline_f161.json", "F162: ", "F162 (audit", "F162 clean", "F162 -> F163", "(F161 -> F162",
                        "q2_v162_aud161", "'v162_'", "v162_other", "PENDING_WS162", "pf130_v162", "pf130-v162", "PF130_V162",
                        "the v1.6.2 candidate", "PF130 v1.6.2"):
            t = t.replace(allowed, "")
        assert "f162" not in t and "_F162" not in t and "SX162" not in t and "1.0.0-F162" not in t, (dst, re.findall(r".{30}(?:f162|_F162|SX162).{20}", t)[:3])
    off = (FQ / "f163_offline.py").read_text(encoding="utf-8")
    assert "PREFIX = 'SX163-OFFLINE-'" in off and "offline_f163.json" in off and "SX163_Offline_Firewall.ps1" in off
    ps1 = (FQ / "offline" / "SX163_Offline_Firewall.ps1").read_text(encoding="utf-8")
    assert '$RulePrefixRoot = "SX163-OFFLINE-"' in ps1 and '$StageVersion = "1.0.0-F163.0"' in ps1 and "SX162" not in ps1.split("\n", 1)[1]
    rf = (FQ / "roster_freeze_f163.py").read_text(encoding="utf-8")
    assert "hit = n in allnodes" in rf and "'v163_'" in rf and "R.PENDING_WS163" in rf and "'v163_other'" in rf
    assert "v1.6.3 suite of record (runner 1.0.0-F163.0)" in (FQ / "mk_suite_of_record_f163.py").read_text(encoding="utf-8")
    # the inherited sources the port reads are the committed F162 tools (themselves the checked port of tools/fq161)
    import port_f162
    assert port_f162.check() == []


def test_F163_bind_pf0191_pinned_and_pf130_placeholder_blocked(tmp_path):
    import bind_f163 as BF

    junk = tmp_path / "StatExplore_Permanent_Fixtures_v0.19.1.zip"; junk.write_bytes(b"x")
    b = {"inputs": {"pf0191": {"name": junk.name, "sha256": "@@UNBOUND: hashes --pf0191"},
                    "pf130_v162": {"name": None, "sha256": None, "status": R.PF130_V162_STATUS}}}
    none = dict(source=None, portable=None, kit=None, ata=None, pf018=None, pf019=None, pf0191=None, pf130_v162=None)
    with pytest.raises(R.Refused, match="ARCHIVE_HASH_MISMATCH"):
        BF.cmd_hashes(b, argparse.Namespace(**{**none, "pf0191": junk}))
    assert b["inputs"]["pf0191"]["sha256"].startswith("@@UNBOUND")
    with pytest.raises(R.Refused, match="UNBOUND_PLACEHOLDER"):                       # BLOCKED (inherited F162 placeholder)
        BF.cmd_hashes(b, argparse.Namespace(**{**none, "pf130_v162": junk}))
    assert b["inputs"]["pf130_v162"]["sha256"] is None
    assert not [s for s in R.Q1_NEW_F163 + R.Q2_NEW_F163 if "pf" in s]                # no new PF stage


def test_F163_groups_contracts_q2_aud162_selection(tmp_path):
    import bind_f163 as BF

    src = tmp_path / "src"; (src / "tests").mkdir(parents=True)
    col = {st: {"exit": 0, "selected": [], "canonical": [], "excluded_real_data": [], "files": {}} for st in R.SOURCE_STAGES}
    for f, st in (("tests/test_alpha.py", "suite_g1"), ("tests/test_v161_aud160.py", "v161_aud160"), ("tests/test_v162_aud161.py", "v162_aud161"),
                  ("tests/test_v163_aud162.py", "v163_aud162"), ("tests/test_v163_time_audit.py", "v163_time"), ("tests/test_v163_kit.py", "v163_kit")):
        (src / f).write_text("def test_a():\n    pass\n")
        col[st]["files"][f] = R.sha(src / f); col[st]["canonical"].append(f + "::test_a"); col[st]["selected"].append(f + "::test_a")
    decl = tmp_path / "decl.json"
    decl.write_text(json.dumps({"version": "F160-SKIPS/1", "skips": []}))
    groups, suites, total, skips = BF.groups_contracts(col, R.load_declared(decl), src)
    assert total == 6 and skips == 0
    assert suites["suites"]["q2_v163_aud162"]["synthetic_canonical"] == ["tests/test_v163_aud162.py::test_a"]
    assert suites["suites"]["q2_v163_aud162"]["file_rule"].startswith("tests/test_v163_*{aud162}")
    assert suites["suites"]["q2_v162_aud161"]["synthetic_canonical"] == ["tests/test_v162_aud161.py::test_a"]
    assert suites["suites"]["v163_time"]["tests"] == 1 and suites["suites"]["v163_kit"]["tests"] == 1


def test_F163_stage_inventory_q1_q2():
    import mk_runner_f162 as MR162
    import mk_runner_f163 as MR

    inv, inv162 = MR.stage_inventory(), MR162.stage_inventory()
    assert inv["Q1"] == inv162["Q1"] + R.V163_STAGES and inv["Q2"] == inv162["Q2"] + ["q2_v163_aud162"]   # every F162 stage unchanged
    assert {k: v for k, v in inv["stages"].items() if k in inv162["stages"] and k not in MR.REBOUND_F163} == \
           {k: v for k, v in inv162["stages"].items() if k not in MR.REBOUND_F163}
    assert inv["summary"]["Q1_new_over_F162"] == len(R.V163_STAGES) == 5 and inv["summary"]["Q2_new_over_F162"] == 1
    assert len(inv["Q1"]) == len(set(inv["Q1"])) == 77 and len(inv["Q2"]) == len(set(inv["Q2"])) == 43
    assert all(v["status"] == "REQUIRED" for v in inv["separate_rounds"].values())
    assert "509" in inv["stages"]["frozen_acceptance"]["change"] and "0.11.3" in inv["stages"]["ata"]["change"]
    assert "463" in inv["stages"]["ata_configured"]["change"]
    assert all(("may be empty until merged" in inv["stages"][f"v163_{w}"]["what"]) == (w in R.PENDING_WS163) for w in R.WS163)


# ---- runner manifest ------------------------------------------------------------------------------------------------------
def test_F163_manifest_rules_on_a_synthetic_folder(tmp_path):
    d = tmp_path / "r"
    for rel, data in (("a.py", "1"), ("contracts/offline_f163.json", "{}"), ("BINDING_F163.json", "{}"), ("Q1/x/out.txt", "run"),
                      ("Results/SX.zip", "z"), ("OfflineRuns/Session_x/s.json", "o"), ("sub/__pycache__/a.pyc", "c"),
                      ("historical_docs/Results/keep.txt", "k"), ("RUNNER_SHA256SUMS_F162.txt", "history")):
        (d / rel).parent.mkdir(parents=True, exist_ok=True); (d / rel).write_text(data)
    assert R.manifest_rows(d) == ["BINDING_F163.json", "RUNNER_SHA256SUMS_F162.txt", "a.py", "contracts/offline_f163.json",
                                  "historical_docs/Results/keep.txt"]
    assert "OfflineRuns/Session_x/s.json" in R162.manifest_rows(d)                     # the F162 rule listed offline run output
    assert R.manifest_problems(d) == [f"{R.MANIFEST_FINAL} missing (run bind_f163.py manifest after binding / sealing)"]
    (d / R.MANIFEST_FINAL).write_text(R.manifest_text(d), encoding="utf-8")
    assert R.manifest_problems(d) == []
    (d / "OfflineRuns" / "W_y").mkdir(); (d / "OfflineRuns" / "W_y" / "f.txt").write_text("w")      # an offline round's output
    assert R.manifest_problems(d) == []
    (d / "BINDING_F163.json").write_text('{"bound": 1}')
    assert R.manifest_problems(d) == ["hash differs: BINDING_F163.json"]
    (d / R.MANIFEST_FINAL).write_text(R.manifest_text(d), encoding="utf-8"); (d / "new.py").write_text("x")
    assert R.manifest_problems(d) == ["present but unlisted: new.py"]
    (d / "new.py").unlink(); (d / "a.py").unlink()
    assert R.manifest_problems(d) == ["listed but absent: a.py"]


# ---- offline contract / rehearsal --------------------------------------------------------------------------------------------
def test_F163_offline_contract_placeholders_and_kit_cases():
    import f163_offline as O

    c = json.loads((FQ / "contracts" / "offline_f163.json").read_text(encoding="utf-8"))
    assert c["contract"] == "offline_f163" and c["version"] == R.VERSION and c["rule_prefix"] == O.PREFIX == "SX163-OFFLINE-"
    assert c["status"] == "PREDECLARED_UNBOUND"
    holes = O.unbound_paths({k: v for k, v in c.items() if not k.startswith("reference_")})
    assert sorted(holes) == sorted(["candidate.version", "candidate.build", "candidate.exe_sha256", "candidate.portable_zip_sha256",
                                    "candidate.acceptance_fixtures_zip_sha256", "ps1_sha256", "programs", "kit.id", "kit.kit_dir"])
    with pytest.raises(O.Refused, match="UNBOUND_PLACEHOLDER"):
        O.require_bound(c)
    assert O.kit_cases(c)[-3:] == ["X161", "X162", "X163"] and c["kit"]["v160_cases"]["aud162_dates"] == "X163"
    assert c["workflow_coverage"]["longitudinal_dates_aud162"] == ["kit:aud162_dates"]
    src = json.loads((FQ162 / "contracts" / "offline_f162.json").read_text(encoding="utf-8"))
    assert {k: v for k, v in c["kit"]["v160_cases"].items() if k != "aud162_dates"} == src["kit"]["v160_cases"]
    assert {k: v for k, v in c["workflow_coverage"].items() if k != "longitudinal_dates_aud162"} == src["workflow_coverage"]
    assert c["reference_programs_v162"] == c["reference_programs_v161"] == c["reference_programs_v151"] and len(c["reference_programs_v162"]) == 19
    for k in ("probe", "state_record", "monitor", "gui_launch_observe_s", "timeouts_s", "workload_steps", "elevation", "known_limitation",
              "rule_scope", "programs_rule"):
        assert c[k] == src[k], k                                                          # the method is unchanged
    assert {k for k in c} - {k for k in src} == {"reference_programs_v162", "reference_programs_v162_note", "controls_summary"}
    assert c["pass_rule"] == src["pass_rule"].replace("f162_offline", "f163_offline").replace("SX162", "SX163")
    assert "SX162" not in json.dumps({k: c[k] for k in ("rule_name", "pass_rule", "evidence", "binding_rule", "ps1_sha256")})
    assert all(w in c["controls_summary"] for w in ("scoped", "positive network control", "restoration proof", "never disabled", "-cleanup"))


def test_F163_offline_rehearsal_contract(tmp_path):
    import f163_offline as O
    import mk_offline_rehearsal_f163 as MO

    junk = tmp_path / "x.json"; junk.write_text("{}")
    with pytest.raises(SystemExit, match="ARCHIVE_HASH_MISMATCH"):
        MO.build(junk)
    assert MO.SEALED_F162_OFFLINE_SHA256 == R.V162_REFERENCE["offline_contract_sha256"]
    if not Path(F162_OFFLINE).is_file():
        pytest.skip("declared skip: SX_F162_OFFLINE_SEALED (the sealed v1.6.2 offline contract, private runner) not available")
    c = MO.build(Path(F162_OFFLINE))
    O.require_bound(c)
    assert c["status"] == "REHEARSAL" and c["candidate"]["portable_zip_sha256"] == R.V162_REFERENCE["portable_sha256"]
    assert c["ps1_sha256"] == _sha(FQ / "offline" / "SX163_Offline_Firewall.ps1") and "X163" not in O.kit_cases(c) and "X162" in O.kit_cases(c)
    assert c["kit"]["id"] == "SX-ACC-1.6.2-1" and len(c["programs"]) == 19
    assert not O.workload_problems({"ok": True, "steps": {s: {"ok": True} for s in c["workload_steps"]} | {"kit_subset": {"ok": True, "requested": O.kit_cases(c)}}}, c)


# ---- performance protocol ------------------------------------------------------------------------------------------------
def test_F163_perf_protocol_is_perf162_rev1_with_the_candidate_replaced():
    rev = json.loads((ROOT / "tools" / "perf_protocol_v163_rev1.json").read_text(encoding="utf-8"))
    r162 = json.loads((ROOT / "tools" / "perf_protocol_v162_rev1.json").read_text(encoding="utf-8"))
    r2 = json.loads((ROOT / "tools" / "perf_protocol_v160_rev2.json").read_text(encoding="utf-8"))
    assert rev["id"] == "PERF163-REV-1" and rev["committed_before_any_candidate_measurement"] is True
    for k in ("PERF-REV-1", "PERF-REV-2", "PERF161-REV-1"):
        assert rev["basis"][k] == r162["basis"][k] and rev["basis"][k]["sha256"] == _sha(ROOT / rev["basis"][k]["file"])
    assert rev["basis"]["PERF162-REV-1"]["sha256"] == _sha(ROOT / "tools" / "perf_protocol_v162_rev1.json")
    m, m2 = rev["matched"], r162["matched"]
    assert {k: v for k, v in m.items() if k not in ("artifacts", "candidate")} == {k: v for k, v in m2.items() if k not in ("artifacts", "candidate")}
    assert m["artifacts"] == ["v140", "v150", "v151", "v163"] and m["candidate"] == "v163" and m["primary"] == "v151"
    for lab in ("v140", "v150", "v151"):                     # required baselines unchanged: same identities, names without staging paths
        a, a2 = rev["baselines_verified"][lab], r162["baselines_verified"][lab]
        assert (a["portable_zip_sha256"], a["kit_zip_sha256"]) == (a2["portable_zip_sha256"], a2["kit_zip_sha256"])
        assert (a["portable_zip"], a["kit_zip"]) == (Path(a2["portable_zip"]).name, Path(a2["kit_zip"]).name)
        assert [re.findall(r"[0-9a-f]{64}", s) for s in a["official_sums"]] == [re.findall(r"[0-9a-f]{64}", s) for s in a2["official_sums"]]
    assert not re.search(r"[A-Za-z]:[\\/]", json.dumps(rev).replace("\\\\", "\\"))       # travels in the owner bundle unchanged
    nw, nw2 = rev["new_workloads"], r162["new_workloads"]
    for k in ("unchanged_from", "smoke_only"):
        assert nw[k] == nw2[k]
    assert {k: v for k, v in nw["timed"].items() if k != "artifact"} == {k: v for k, v in nw2["timed"].items() if k != "artifact"}
    assert nw["timed"]["ids"] == r2["new_workloads"]["timed"]["ids"] and nw["smoke_only"]["ids"] == r2["new_workloads"]["smoke_only"]["ids"]
    assert rev["gate_rule"] == r162["gate_rule"] and "@@BUILD" in rev["candidate_artifact"]["portable_zip_sha256"]
    for rel, pre in (("tools/sx_bench_frozen.py", "c9e78a78"), ("tools/perf_newwl_v160.py", "2c68f9b7"), ("tools/perf_block.bat", "ff1e8a77"),
                     ("tools/perf_new_block.bat", "7e2c107a")):                        # harness unchanged since e23cff2 / dc386fb
        assert _sha(ROOT / rel).startswith(pre), rel
    # owner decisions 5 / 8: candidate PROPOSED, optional block stays v1.6.1, both PENDING OWNER CONFIRMATION (not decisions)
    assert "PROPOSED" in rev["decision"] and "PENDING OWNER CONFIRMATION" in rev["decision"]
    conf = {c["id"]: c for c in rev["pending_owner_confirmations"]}
    assert set(conf) == {"PERF163-C1", "PERF163-C2"} and all("PENDING OWNER CONFIRMATION" in c["status"] for c in conf.values())
    o = rev["optional_historical_block"]
    assert o["baseline"].startswith("v1.6.1") and "owner confirmation" in o["switch_rule"] and "OPTIONAL" in o["status"]
    opt = json.loads((ROOT / "tools" / "perf_protocol_v163_rev1_opt_v161.json").read_text(encoding="utf-8"))
    o162 = json.loads((ROOT / "tools" / "perf_protocol_v162_rev1_opt_v161.json").read_text(encoding="utf-8"))
    assert opt["matched"]["artifacts"] == ["v161", "v163"] and opt["matched"]["primary"] == "v161" and opt["matched"]["candidate"] == "v163"
    assert {k: v for k, v in opt["matched"].items() if k not in ("artifacts", "candidate")} == \
           {k: v for k, v in o162["matched"].items() if k not in ("artifacts", "candidate")}
    a = opt["artifacts"]["v161"]
    assert (a["portable_zip_sha256"], a["kit_zip_sha256"]) == (o162["artifacts"]["v161"]["portable_zip_sha256"], o162["artifacts"]["v161"]["kit_zip_sha256"])
    assert o["artifacts"] == opt["artifacts"] and "never" in opt["rule"] and "PENDING OWNER CONFIRMATION" in opt["decision"]
    assert not re.search(r"[A-Za-z]:[\\/]", json.dumps(opt).replace("\\\\", "\\"))
    # attended timing re-estimated for v1.6.3 from the v1.6.2 estimates
    t = rev["attended_timing_v163"]
    assert "v1.6.2 B0 harness estimate" in t["basis"] and t["required_windows"] == 6
    lo, hi = (round(sum(w["estimate_h"][i] for w in t["windows"]), 1) for i in (0, 1))
    assert [lo, hi] == t["required_total_h"]


def test_F163_perf_protocol_accepted_by_the_harness():
    sys.path.insert(0, str(ROOT / "tools"))
    import sx_bench_frozen as H

    for f, labels, cand, prim, rpb in (("perf_protocol_v163_rev1.json", ["v140", "v150", "v151", "v163"], "v163", "v151", 7),
                                       ("perf_protocol_v163_rev1_opt_v161.json", ["v161", "v163"], "v163", "v161", 10)):
        a = argparse.Namespace(protocol_revision=str(ROOT / "tools" / f), candidate=cand, warmup=2, reps=20, reps_per_block=rpb,
                               seed=20261214, max_attempts=30)
        assert H.check_protocol_revision(a, labels, prim)["id"].startswith("PERF163-REV-1")
        a.candidate = "v162"
        with pytest.raises(SystemExit, match="PROTOCOL_REVISION"):
            H.check_protocol_revision(a, labels, prim)


# ---- assembled runner --------------------------------------------------------------------------------------------------------
def _runner_isolation():
    """FREEZE162-05: tests/runner_isolation.py loaded by its explicit path (never through sys.path)."""
    spec = importlib.util.spec_from_file_location("_sx_runner_isolation", Path(__file__).resolve().with_name("runner_isolation.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def runner(tmp_path_factory):
    """The assembled F163 runner (published F151 ZIP + F160 / F161 / F162 overlays and ports + F163 overlay / port),
    assembled in a fresh interpreter from the explicit source path (FREEZE162-05): a runner module preloaded by the
    calling process (a Q1 session) can never be selected."""
    if not Path(F151_ZIP).is_file():
        pytest.skip("declared skip: SX_F151_RUNNER_ZIP (published v1.5.1 runner) not available")
    assemble = _runner_isolation().assemble
    out = tmp_path_factory.mktemp("fq163")
    folder, _info = assemble(FQ, "mk_runner_f163", F151_ZIP, out)                  # assembled once (0), then refused (1)
    return folder


def _py(runner, code):
    return subprocess.run([sys.executable, "-B", "-c", code], cwd=runner, capture_output=True, text=True, timeout=300)


def _bind(runner, *args):
    return subprocess.run([sys.executable, "-B", "bind_f163.py", *args], cwd=runner, capture_output=True, text=True, timeout=300)


def test_F163_runner_assembly_isolated_from_preloaded_runner_modules(runner, tmp_path_factory):
    """FREEZE162-05 for F163: the resolved module paths of the fixture's assembly are the source tools; with the runner's
    own modules loaded first (a Q1 session), an in-process fixture import selects the runner copies and fails at setup
    (red control) while the isolated assembly still selects only source modules and assembles."""
    info = json.loads((runner.parent / "assembly_modules.json").read_text(encoding="utf-8"))
    for name, folder in (("mk_runner_f163", FQ), ("f163_rules", FQ), ("port_f163", FQ), ("f162_rules", FQ162), ("mk_runner_f162", FQ162),
                         ("f161_rules", ROOT / "tools" / "fq161")):
        assert Path(info["modules"][name]) == (folder / f"{name}.py").resolve(), (name, info["modules"].get(name))
    code = ("import sys, json\nfrom pathlib import Path\n"
            "runner, root, fq, f151, legacy_out, iso_out = sys.argv[1:7]\n"
            "sys.path.insert(0, runner)\n"
            "import f160_rules, f161_rules, f162_rules, f163_rules, f163, mk_runner_f163\n"
            "out = {'pre': {m: sys.modules[m].__file__ for m in ('f160_rules', 'f161_rules', 'f162_rules', 'f163_rules', 'f163', 'mk_runner_f163')}}\n"
            "sys.path.insert(0, root); sys.path.insert(0, fq)\n"
            "import mk_runner_f163 as MR\n"
            "out['legacy_module'] = MR.__file__\n"
            "try:\n    out['legacy'] = MR.main([f151, legacy_out])\n"
            "except FileNotFoundError as e:\n    out['legacy'] = 'FileNotFoundError ' + Path(e.filename).name\n"
            "import importlib.util as u\n"
            "spec = u.spec_from_file_location('_iso', Path(root) / 'tests' / 'runner_isolation.py')\n"
            "I = u.module_from_spec(spec); spec.loader.exec_module(I)\n"
            "ts = u.spec_from_file_location('_tmod', Path(root) / 'tests' / 'test_v163_kit_fq163.py')\n"
            "T = u.module_from_spec(ts); ts.loader.exec_module(T)\n"
            "out['test_module'] = {n: getattr(T, n).__file__ for n in ('R', 'P', 'R162', 'R161', 'R160')}; out['stashed'] = T._RESTORE.stashed\n"
            "T._RESTORE()\n"
            "folder, iso = I.assemble(Path(fq), 'mk_runner_f163', f151, Path(iso_out))\n"
            "out['isolated'] = iso['modules']; out['folder_ok'] = (folder / 'f163.py').is_file()\n"
            "print(json.dumps(out))\n")
    legacy, iso = tmp_path_factory.mktemp("l"), tmp_path_factory.mktemp("i")        # short roots (Windows path limit)
    p = subprocess.run([sys.executable, "-B", "-c", code, str(runner), str(ROOT), str(FQ), F151_ZIP, str(legacy), str(iso)],
                       cwd=legacy, capture_output=True, text=True, timeout=1800)
    assert p.returncode == 0, p.stderr[-3000:]
    o = json.loads(p.stdout.strip().splitlines()[-1])
    assert all(Path(f).resolve().parent == runner.resolve() for f in o["pre"].values()), o["pre"]
    assert Path(o["legacy_module"]).resolve().parent == runner.resolve()               # the shadowing (red control)
    assert o["legacy"] == "FileNotFoundError acceptance_f162.json"                    # the setup error class of the v1.6.2 Q1
    assert o["test_module"] and all(Path(f).resolve().is_relative_to(ROOT / "tools") for f in o["test_module"].values())
    assert {"f160_rules", "f161_rules"} <= set(o["stashed"])                         # REV1-P3-1: the runner copies were set aside
    assert o["folder_ok"] and all(Path(f).resolve().is_relative_to(ROOT / "tools") for f in o["isolated"].values())
    assert Path(o["isolated"]["mk_runner_f163"]) == (FQ / "mk_runner_f163.py").resolve()


def test_F163_runner_modules_stage_lists_and_refusals(runner):
    code = ("import sys, json, copy; sys.path.insert(0, '.'); import f163, f163_stages as s, combined as c, runner as rn\n"
            "inv = json.load(open('contracts/stage_inventory_f163.json'))\n"
            "out = [f163.VERSION, f163.PREDECESSOR, c.Q1 == inv['Q1'], c.Q2 == inv['Q2'], c.LABEL, sorted(f163.NEW_CASE_IDS),\n"
            "       f163.INHERITED_CONTRACT_FILE, set(f163.V163_STAGES) <= set(s.SOURCE_SUITE_STAGES),\n"
            "       set(f163.V162_STAGES) <= set(s.SOURCE_SUITE_STAGES), 'q2_v163_aud162' in s.Q2_SUITES, 'q2_v162_aud161' in s.Q2_SUITES]\n"
            "for rnd in ('Q1', 'Q2', 'PERF', 'OFFLINE'):\n"
            "    try: f163.require_bound(rnd); out.append('ran')\n"
            "    except f163.Refused as e: out.append(e.reason)\n"
            "b = copy.deepcopy(f163.B); b['offline']['disposition'] = {'status': 'DEFERRED_OWNER_APPROVED'}\n"
            "try: f163.offline_deferred(b); out.append('deferred-accepted')\n"
            "except f163.Refused as e: out.append(e.reason)\n"
            "out.append(s.pf019({'found': {}}, None)['status'])\n"
            "out.append(f163.root_length_problem('E:\\\\sx163fq'))\n"
            "out.append(rn.local_manifest())\n"
            "out.append(f163.check_acceptance_contract.__doc__.split(':')[0])\n"
            "out.append(sorted(f163.pins()['inputs']))\n"
            "print(json.dumps(out))\n")
    p = _py(runner, code)
    assert p.returncode == 0, p.stderr[-2000:]
    o = json.loads(p.stdout.strip().splitlines()[-1])
    assert o[:11] == ["1.0.0-F163.0", "1.0.0-F162.0", True, True, "SX_F163", ["X163"], "contracts/acceptance_f162.json", True, True, True, True]
    assert o[11:15] == ["UNBOUND_PLACEHOLDER"] * 4 and o[15] == "BINDING_MALFORMED" and o[16] == "BLOCKED" and o[17] is None
    assert o[18] >= 170 and o[19] == "SX-ACC-1.6.3-1"
    assert "pf130_v162" not in o[20] and "portable" in o[20] and "pf0191" in o[20]      # FREEZE162-04: the placeholder is no round input
    f163 = (runner / "f163.py").read_text(encoding="utf-8")
    assert f163.startswith('"""StatExplore v1.6.3 Final Qualification runner 1.0.0-F163.0')
    assert f163.count("F162 (FREEZE162-04): an unbound placeholder input is not a round input") == 1
    old = (runner / "SHA256SUMS_F162.txt").read_text(encoding="utf-8").split()
    new = (runner / "SHA256SUMS.txt").read_text(encoding="utf-8").split()
    assert old[1::2] == new[1::2] and old[0::2] != new[0::2]                          # restated, same list
    combined = (runner / "combined.py").read_text(encoding="utf-8")
    assert "f163.root_length_problem(ROOT)" in combined and "v1.6.3 corrective-candidate" in combined
    st = (runner / "f163_stages.py").read_text(encoding="utf-8")
    assert "empty predeclared stage" in st and "def pf019(c, d):" in st and "f163._R.Q1_NEW_F163" in st and "f163._R.Q1_NEW_F162" in st
    for f in ("f151.py", "BINDING_F151.json", "f160.py", "f161.py", "f162.py", "f162_rules.py", "bind_f162.py", "binding_F162.diff",
              "binding_F163.diff", "RUNNER_SHA256SUMS_F161.txt", "RUNNER_SHA256SUMS_F162_ASSEMBLY.txt", "contracts/acceptance_f161.json"):
        assert (runner / f).is_file(), f                                              # history stays
    assert not (runner / "BINDING_F162.json").exists()                                # no unbound F162 skeleton in a v1.6.3 runner
    assert (runner / "f162_rules.py").read_bytes() == (FQ162 / "f162_rules.py").read_bytes()
    assert not (runner / R.MANIFEST_FINAL).exists()                                   # the final manifest exists only after binding
    sums = [ln.split("  ", 1) for ln in (runner / R.MANIFEST_ASSEMBLY).read_text(encoding="utf-8").splitlines()]
    assert sums and all(_sha(runner / n) == h for h, n in sums)
    assert {n for _h, n in sums} == set(R.manifest_rows(runner)) - {R.MANIFEST_ASSEMBLY}


def test_F163_runner_binding_layout_coverage_and_acceptance(runner, tmp_path):
    b = json.loads((runner / "BINDING_F163.json").read_text(encoding="utf-8"))
    assert b["runner"] == R.VERSION and b["predecessor_runner"] == R.PREDECESSOR and b["binding_status"] == "UNBOUND"
    c = b["candidate"]
    assert c["version"] == "1.6.3" and c["source_root"] == "statexplore-1.6.3" and c["baseline_build_commit"].startswith("dc386fb")
    assert [x[:7] for x in c["additional_ancestors"]] == ["e23cff2", "3b4309b", "2d8f5fd", "241076d", "fa919a9"]
    assert b["inputs"]["pf0191"]["sha256"].startswith("@@UNBOUND") and b["inputs"]["pf130_v162"]["sha256"] is None
    assert b["inputs"]["portable"]["name"] == "StatExplore-1.6.3-portable.zip" and b["v162_reference"] == R.V162_REFERENCE
    assert b["v161_reference"] == R.V161_REFERENCE and b["v160_reference"]["build_commit"].startswith("3b4309b")
    K = b["acceptance_kit"]
    assert (K["contract"], K["inherited_contract"], K["expected_checks"], K["new_cases"]) == ("SX-ACC-1.6.3-1", "SX-ACC-1.6.2-1", 509, ["X163"])
    assert b["contract_files"]["contracts/acceptance_f162.json"] == R.INHERITED_ACCEPTANCE_SHA256
    assert b["contract_files"]["contracts/acceptance_f161.json"] == R.V161_REFERENCE["acceptance_contract_sha256"]
    assert _sha(runner / "contracts/acceptance_f162.json") == R.INHERITED_ACCEPTANCE_SHA256
    assert b["ata"]["adapter"] == "0.11.3" and b["ata"]["pilot_kit_dir"] == "StatExplore-1.6.3-ATA-Pilot-Kit"
    assert "disposition" not in b["perf"] and "disposition" not in b["offline"] and b["offline"]["contract"] == "contracts/offline_f163.json"
    assert "perf_protocol_v163_rev1.json" in b["perf"]["protocol_revision"] and "f163_offline.py" in b["offline"]["method"]
    bind = (runner / "bind_f163.py").read_text(encoding="utf-8")
    for key in ("b3_source_groups_f163_sha256", "source_suites_f163_sha256", "q2_recovery_f163_sha256"):   # seal binds these keys
        assert key in b["source_suites"] and f"'{key}'" in bind, key
    assert not [k for k in b["source_suites"] if "_f162_" in k or "_f161_" in k or "_f160_" in k]
    p = _bind(runner, "coverage")
    assert p.returncode == 0 and "0 without an owning subcommand" in p.stdout, p.stdout[-800:]
    p = _bind(runner, "acceptance", "--contract", str(_contract_163_module(tmp_path)))
    assert p.returncode == 0, p.stdout + p.stderr
    b2 = json.loads((runner / "BINDING_F163.json").read_text(encoding="utf-8"))
    assert b2["acceptance_kit"]["checks"] == 509 and b2["acceptance_kit"]["measurements"] == 12 and b2["binding_status"] == "PARTIAL"
    acc = json.loads((runner / "contracts/acceptance_f163.json").read_text(encoding="utf-8"))
    assert acc["status"] == "BOUND" and acc["contract"] == "SX-ACC-1.6.3-1" and acc["inventory"]["X163"] == X163
    p = _bind(runner, "acceptance", "--contract", str(DC3_CONTRACT))                  # the v1.6.2 contract is refused
    assert p.returncode == 1 and "CONTRACT_MISMATCH" in p.stdout


def _fill(o, path=""):
    """Synthetic stand-ins for every placeholder outside perf / evidence (simulates a completed bind + seal)."""
    if isinstance(o, dict):
        return {k: _fill(v, f"{path}{k}.") for k, v in o.items()}
    if isinstance(o, list):
        return [_fill(v, f"{path}{i}.") for i, v in enumerate(o)]
    if isinstance(o, str) and o.startswith("@@UNBOUND") and not path.startswith(("perf.", "evidence.", "contract_files.contracts/perf_f163.json")):
        return "SYNTHETIC-BOUND"
    return o


def test_F163_final_manifest_written_after_binding_and_clean_preflight(runner, tmp_path):
    """The F162 method with F163 names: the assembly manifest no longer matches BINDING_F163.json / offline_f163.json after
    binding; `manifest` (refused while unsealed) writes the final manifest after binding; `preflight` is clean on it, stays
    clean after an offline round's OfflineRuns output, and is NOT clean after a later unmanifested binding change, a code
    change or a stray file."""
    r = tmp_path / "sx163fq"
    shutil.copytree(runner, r, ignore=shutil.ignore_patterns("__pycache__"))
    p = _bind(r, "preflight")
    assert p.returncode == 1 and "RUNNER_SHA256SUMS_F163.txt missing" in p.stdout and "PREFLIGHT NOT CLEAN" in p.stdout
    p = _bind(r, "manifest")
    assert p.returncode == 1 and "UNBOUND_PLACEHOLDER" in p.stdout and not (r / R.MANIFEST_FINAL).exists()
    off = json.loads((r / "contracts/offline_f163.json").read_text(encoding="utf-8"))
    off = _fill(off); off["programs"] = ["StatExplore.exe"]; off["status"] = "BOUND"
    (r / "contracts/offline_f163.json").write_text(json.dumps(off, indent=2) + "\n", encoding="utf-8")
    b = _fill(json.loads((r / "BINDING_F163.json").read_text(encoding="utf-8")))
    b["offline"]["contract_sha256"] = _sha(r / "contracts/offline_f163.json")
    for rel in b["contract_files"]:
        if rel != "contracts/perf_f163.json":
            if not (r / rel).is_file():
                (r / rel).write_text('{"status": "BOUND", "synthetic": true}\n', encoding="utf-8")
            b["contract_files"][rel] = _sha(r / rel)
    (r / "BINDING_F163.json").write_text(json.dumps(b, indent=1) + "\n", encoding="utf-8")
    hist_before = (r / R.MANIFEST_ASSEMBLY).read_bytes()
    assembly = dict(ln.split("  ", 1)[::-1] for ln in hist_before.decode("utf-8").splitlines())
    assert assembly["BINDING_F163.json"] != _sha(r / "BINDING_F163.json")
    assert assembly["contracts/offline_f163.json"] != _sha(r / "contracts/offline_f163.json")
    p = _bind(r, "manifest")
    assert p.returncode == 0 and "written after binding" in p.stdout, p.stdout + p.stderr
    final = dict(ln.split("  ", 1)[::-1] for ln in (r / R.MANIFEST_FINAL).read_text(encoding="utf-8").splitlines())
    assert final["BINDING_F163.json"] == _sha(r / "BINDING_F163.json") and final["contracts/offline_f163.json"] == b["offline"]["contract_sha256"]
    assert final[R.MANIFEST_ASSEMBLY] == hashlib.sha256(hist_before).hexdigest() and (r / R.MANIFEST_ASSEMBLY).read_bytes() == hist_before
    assert set(final) == set(R.manifest_rows(r))
    p = _bind(r, "preflight")
    assert p.returncode == 0 and "PREFLIGHT CLEAN" in p.stdout, p.stdout
    assert json.loads((r / "BINDING_F163.json").read_text(encoding="utf-8")) == b      # manifest / preflight never rewrite the binding
    (r / "OfflineRuns" / "Session_x").mkdir(parents=True); (r / "OfflineRuns" / "Session_x" / "session.json").write_text("{}")
    assert _bind(r, "preflight").returncode == 0                                       # F163: an offline round's output is run output
    b["evidence"] = {"q1_zip_name": "SX_F163_Q1_x.zip", "q1_zip_sha256": "0" * 64}
    (r / "BINDING_F163.json").write_text(json.dumps(b, indent=1) + "\n", encoding="utf-8")
    p = _bind(r, "preflight")
    assert p.returncode == 1 and "hash differs: BINDING_F163.json" in p.stdout
    assert _bind(r, "manifest").returncode == 0 and _bind(r, "preflight").returncode == 0
    (r / "runner.py").write_bytes((r / "runner.py").read_bytes() + b"\n# changed\n")
    p = _bind(r, "preflight")
    assert p.returncode == 1 and "changed since assembly: runner.py" in p.stdout and "hash differs: runner.py" in p.stdout
    assert _bind(r, "manifest").returncode == 1
    (r / "runner.py").write_bytes((runner / "runner.py").read_bytes()); (r / "stray.txt").write_text("x")
    p = _bind(r, "preflight")
    assert p.returncode == 1 and "present but unlisted: stray.txt" in p.stdout
    (r / "stray.txt").unlink()
    assert _bind(r, "preflight").returncode == 0
