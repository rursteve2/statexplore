"""v1.8.0 KIT: qualification runner 1.0.0-F180.0 (tools/fq180): rules over the unchanged F171 .. F160 rules, the generated tools, the
assembled runner (stage lists, three R addition libraries, acceptance rule, refusals, measured depth, manifest), offline contract
and timing protocol. The inherited stage loop, sealing and skip reconciliation are the F171 code and stay tested by
test_v171_kit_fq171.py. Synthetic data only; the published v1.5.1 runner ZIP (SX_F151_RUNNER_ZIP) is needed for the assembly."""
from __future__ import annotations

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
FQ, FQ171 = ROOT / "tools" / "fq180", ROOT / "tools" / "fq171"


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


_ISO = _load(Path(__file__).resolve().with_name("runner_isolation.py"), "_sx_runner_isolation")
_DIRS = [ROOT / "tools" / d for d in ("fq180", "fq171", "fq170", "fq163", "fq162", "fq161", "fq160")]
_RESTORE = _ISO.prefer_source(ROOT / "tools", _DIRS)
import f180_rules as R  # noqa: E402
import port_f180 as P  # noqa: E402
import f171_rules as R171  # noqa: E402

_ISO.assert_source([R, P, R171], ROOT / "tools")


@pytest.fixture(scope="module", autouse=True)
def _put_back_preloaded_runner_modules():
    restore = _ISO.prefer_source(ROOT / "tools", _DIRS)
    yield
    restore()
    _RESTORE()


F151_ZIP = os.environ.get("SX_F151_RUNNER_ZIP", r"E:\sx_v160_work\in\References\StatExplore-1.5.1-Qualification-Runner.zip")
BINDING, MANIFEST = ROOT / R.EVIDENCE_V171_BINDING, ROOT / R.EVIDENCE_V171_MANIFEST
OLD_CONTRACT = ROOT / "tests/fixtures/v180/contract_SX-ACC-1.7.1-1.py"
V180_CONTRACT_COPY = ROOT / "tests/fixtures/v181/contract_SX-ACC-1.8.0-1.py"     # v1.8.1 successor: byte copy of e94dbf2e


def _sha(p) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def _inherited() -> dict:
    return json.loads((FQ / "inherited" / "acceptance_f171.json").read_text(encoding="utf-8"))


def _new(inh: dict) -> dict:
    n = {k: copy.deepcopy(v) for k, v in inh.items() if k != "status"}
    n["contract"], n["inventory"]["X180"], n["case_fixtures"]["X180"] = "SX-ACC-1.8.0-1", list(R.X180_IDS), []
    n["inventory"]["P180"], n["case_fixtures"]["P180"] = list(R.P180_IDS), []
    return n


# ---- rules -------------------------------------------------------------------------------------------------------------
def test_F180_stage_rules():
    assert R.suite_stage("tests/test_v180_infra.py") == "v180_infra" and R.suite_stage("tests/test_v180_meta_gui.py") == "v180_meta"
    assert R.suite_stage("tests/test_v180_zzz.py") == "v180_other" and R.suite_stage("tests/test_v171_kit.py") == "v171_kit"
    files = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "tests").glob("test_*.py"))
    g = R.suite_groups(files)
    assert R.check_suite_files(g) == len(files) and not g["v180_other"] and not g["v171_other"]
    assert all(g[f"v180_{w}"] for w in R.WS180 if w not in R.PENDING_WS180), "a merged v180 stage is empty"
    assert {k: v for k, v in g.items() if not k.startswith("v180_")} == R171.suite_groups([f for f in files if not f.startswith("tests/test_v180_")])
    g["suite_g1"].append(g["v180_kit"][0])
    with pytest.raises(R.Refused, match="ROSTER_DUPLICATE_ROW"):
        R.check_suite_files(g)


def test_F180_identity_pins_and_the_sealed_v171_reference():
    assert (R.VERSION, R.PREDECESSOR, R.CANDIDATE_VERSION) == ("1.0.0-F180.0", R171.VERSION, "1.8.0")
    assert set(R171.ANCESTORS.items()) < set(R.ANCESTORS.items()) and R.ANCESTORS["v1.7.1"] == R.V171_REFERENCE["build_commit"]
    for rel, prefix in {**R.SOURCE_PINS, **R.SOURCE_PINS_NEW}.items():                 # worker.R and every R lock
        assert _sha(ROOT / rel).startswith(prefix), rel
    assert set(R171.SOURCE_PINS.items()) <= set(R.SOURCE_PINS.items()) and "src/statexplore/r/worker.R" in R.SOURCE_PINS
    lock = json.loads((ROOT / "r/packages_v180_additions.lock.json").read_text(encoding="utf-8"))
    assert R.RUNTIME_ADDITION_V180 == lock["packages"]
    b, V = json.loads(BINDING.read_text(encoding="utf-8")), R.V171_REFERENCE
    listed = dict(ln.split("  ", 1)[::-1] for ln in MANIFEST.read_text(encoding="utf-8").splitlines() if ln.strip())
    assert _sha(BINDING) == V["binding_sha256"] == listed["BINDING_F171.json"]
    assert tuple(b["inputs"][k]["sha256"] for k in ("portable", "source", "acceptance_fixtures", "ata")) == \
        (V["portable_sha256"], V["source_sha256"], V["kit_sha256"], V["ata_kit_sha256"])
    assert b["candidate"]["build_commit"] == V["build_commit"] and b["offline"]["contract_sha256"] == V["offline_contract_sha256"]
    assert {k: b["ata"][k] for k in V["ata"]} == V["ata"] and {k: b["runtime_inventory"][k] for k in V["runtime_inventory"]} == V["runtime_inventory"]
    p = FQ / "inherited" / "acceptance_f171.json"
    assert _sha(p) == R.INHERITED_ACCEPTANCE_SHA256 == listed["contracts/acceptance_f171.json"]
    new = R.contract_from_module(_load(OLD_CONTRACT, "sx_contract_ce0"))                 # regenerated from the published contract.py
    cf = new.pop("case_fixtures"); new.pop("case_order", None)
    assert (json.dumps({"status": "BOUND", **new, "case_fixtures": cf}, indent=1, sort_keys=True) + "\n").encode() == p.read_bytes()


def test_F180_ata_reference_is_the_adapter_of_this_tree():
    A = R.ATA_REFERENCE
    assert (A["adapter"], A["contract"], A["runtime_rule"], A["packages"]) == ("0.13.0", "ATA-CONTRACT-1.11.0", "CANDIDATE_INVENTORY_1.8.0", 168)
    # v1.8.1 successor: 0.13.0 is a legacy adapter, its digest is pinned there
    n = len(re.findall(r"^    def test_", (ROOT / "qa/ata_adapter/tests/test_v0130.py").read_text(encoding="utf-8"), re.M))
    assert n == R.ATA_V0130_TESTCASES and A["configured_inventory_min"] == 500 + n
    code = "import sys; sys.path.insert(0, sys.argv[1]); from controller import adapter as A; from controller import review as V; L = V.LEGACY.get('0.13.0'); " \
           "print(*((L['controller_digest'], '0.13.0') if L else (A.controller_digest(), A.ADAPTER_VERSION)))"
    p = subprocess.run([sys.executable, "-B", "-c", code, str(ROOT / "qa/ata_adapter")], capture_output=True, text=True, timeout=120)
    assert p.stdout.split() == [A["controller_source_digest"], "0.13.0"], p.stdout + p.stderr[-500:]


def test_F180_acceptance_rule_positive_live_and_red():
    inh = _inherited()
    want = {"checks": 581, "measurements": 12, "inherited_checks": 551, "new": {"X180": 20, "P180": 10}}
    assert R.check_acceptance_contract(_new(inh), inh) == want
    from statexplore.acceptance import cases_v180, cases_v180_gui
    C = _load(V180_CONTRACT_COPY, "sx_contract_180")                                     # v1.8.1 successor: the live contract is SX-ACC-1.8.1-1
    assert cases_v180.CHECK_IDS["X180"] == R.X180_IDS and cases_v180_gui.CHECK_IDS["P180"] == R.P180_IDS and R.check_acceptance_contract(R.contract_from_module(C), inh) == want
    reds = [lambda n: n["inventory"]["X171"].__setitem__(0, "X171.changed"), lambda n: n["inventory"]["X180"].pop(),
            lambda n: n["measurements"].__setitem__("X180", ["X180.t_s"]), lambda n: n["inventory"].__setitem__("Y180", ["Y180.a"]),
            lambda n: n["fixtures"].__setitem__("StatExplore_Test48D_GEE.csv", "0" * 64), lambda n: n.__setitem__("contract", "SX-ACC-1.7.1-1")]
    for mut in reds:
        n = _new(inh); mut(n)
        with pytest.raises(R.Refused, match="CONTRACT_MISMATCH"):
            R.check_acceptance_contract(n, inh)


def test_F180_nothing_is_bound_while_work_is_pending(monkeypatch):
    assert set(R.PENDING_WS180) <= {"disp", "fix"}
    monkeypatch.setattr(R, "PENDING_WS180", ("disp",))
    with pytest.raises(R.Refused, match="disp"):
        R.require_merged("roster freeze")
    monkeypatch.setattr(R, "PENDING_WS180", ())
    R.require_merged("roster freeze")


def test_F180_open_deviations_are_carried_as_such(tmp_path):
    row = {"node": "tests/test_v171_num_ml.py::test_x[a]", "category": "OPEN_DEVIATION", "max": 1, "finding": "NUM-3", "decision": "OWN-171-11",
           "justification": "x"}
    f = tmp_path / "d.json"
    f.write_text(json.dumps({"version": "F160-SKIPS/1", "skips": [row]}))
    d = R.load_declared(f)
    assert list(R.open_rows(d)) == [row["node"]] and R.match_skips([row["node"]], d, {row["node"]})["declared"]
    assert R.open_problem("PASS", False, "", row) == "unexpected pass"
    assert R.open_problem("SKIP", True, "OPEN DEVIATION NUM-3, owner decision OWN-171-11 (not a pass)", row) is None
    assert R.open_decision_problems(d, ROOT) == []                                      # read from the v1.8.0 decision register
    row["decision"] = "OWN-171-99"
    f.write_text(json.dumps({"version": "F160-SKIPS/1", "skips": [row]}))
    assert R.open_decision_problems(R.load_declared(f), ROOT)
    f.write_text(json.dumps({"version": "F160-SKIPS/1", "skips": [{**row, "node": "tests/test_v170_x.py::t"}]}))
    with pytest.raises(R.Refused, match="BINDING_MALFORMED"):
        R.load_declared(f)


def test_F180_suite_of_record_needs_all_three_libraries(tmp_path):
    import mk_suite_of_record_f180 as S
    libs = [rf"E:\lib\library_v{v}" for v in (160, 170, 180)]
    assert f'set "STATEXPLORE_R_LIB_EXTRA={";".join(libs)}"' in S.runtime_lines(tmp_path / "app", tmp_path / "w", libs)
    for bad in (libs[:2], [libs[0]] * 3, [], None):
        with pytest.raises(R.Refused, match="BINDING_MALFORMED"):
            S.runtime_lines(tmp_path / "app", tmp_path / "w", bad)
    from statexplore.rbridge.locate import ADDITION_LIBRARIES
    assert [lib.name for lib, _lock in ADDITION_LIBRARIES[:len(R.R_LIB_EXTRA_LIBRARIES)]] == ["library_v160", "library_v170", "library_v180"]   # v1.9.0 successor: library_v190 follows (test_v190_kit_fq190.py)


# ---- generated files -------------------------------------------------------------------------------------------------------
def test_F180_generated_files_equal_their_generators():
    import mk_offline_f180 as MO, mk_perf_protocol_f180 as MP
    assert P.check() == [], "run: python tools/fq180/port_f180.py --write, then review the diff"
    assert MO.main(["--check"]) == 0 and MP.main(["--check"]) == 0
    history = (r"F17[01]: |F170 \(LATER\.md INFRA\)|CANDIDATE_INVENTORY_1\.7\.0 -> 170|v171_other|v170_other|'v17[01]_'|PENDING_WS17[01]|q2_v171_(pre|num|stop)|"
               r"SX-ACC-1\.7\.1-1 contract file changed|OWN-17[01]-\d\d|tests/test_v171_|mk_owner_bundle_f171\.py \(unchanged\)|a v171 xfail|"
               r"estimates carried from v1\.7\.0|f170_proc|f170_root|F170: \+|tools/fq171/")
    for dst in [*P.TOOL_FILES.values(), *P.DEV_FILES.values()]:
        t = (FQ / dst).read_text(encoding="utf-8")
        assert sum("GENERATED by tools/fq180/port_f180.py" in ln for ln in t.splitlines()[:35]) == 1, dst
        t = re.sub(history, "", re.sub(r"(?m)^(#|rem) GENERATED by .*$", "", t))
        left = re.findall(r".{0,30}(?:f171|F171|fq171|SX171|sx171|v171|1\.7\.1).{0,20}", t)
        assert not left, (dst, left[:3])                                                  # no old runtime name
    c = json.loads((FQ / "contracts/offline_f180.json").read_text(encoding="utf-8"))
    old = json.loads((FQ171 / "contracts/offline_f171.json").read_text(encoding="utf-8"))
    for k in ("probe", "state_record", "monitor", "timeouts_s", "workload_steps", "elevation", "rule_scope", "programs_rule"):
        assert c[k] == old[k], k                                                          # the method is unchanged
    assert c["kit"]["v160_cases"]["meta_analysis"] == "X180" and c["status"] == "PREDECLARED_UNBOUND"
    T = ROOT / "tools"
    rev, base = (json.loads((T / f"perf_protocol_v{v}_rev1.json").read_text(encoding="utf-8")) for v in (180, 171))
    same = lambda d: {k: v for k, v in d["matched"].items() if k not in ("artifacts", "candidate")}      # noqa: E731
    assert same(rev) == same(base) and rev["matched"]["candidate"] == "v180" and rev["baselines_verified"] == base["baselines_verified"]
    assert all("TO BE CONFIRMED BY THE OWNER" in x["status"] for x in rev["pending_owner_confirmations"]) and len(rev["pending_owner_confirmations"]) == 2
    e = json.loads((FQ / "contracts/review_expected_f180.json").read_text(encoding="utf-8"))
    e171 = json.loads((FQ171 / "contracts/review_expected_f171.json").read_text(encoding="utf-8"))
    assert {k: e[k] for k in ("Q1", "Q2", "skip_ids")} == {k: e171[k] for k in ("Q1", "Q2", "skip_ids")}     # v1.8.0 accepts nothing new


def test_F180_stage_lists_and_root_rule():
    import mk_runner_f171 as M171, mk_runner_f180 as M
    inv, old = M.stage_inventory(), M171.stage_inventory()
    assert inv["Q1"] == old["Q1"] + R.V180_STAGES and inv["Q2"] == old["Q2"] + ["q2_v180_meta", "q2_v180_fix"]
    assert (len(set(inv["Q1"])), len(set(inv["Q2"]))) == (103, 50)
    assert all(v["status"] == "REQUIRED" for v in inv["separate_rounds"].values()) and "X180" in inv["stages"]["frozen_acceptance"]["change"]
    assert R.root_limit(inv["Q1"])[0] == 6 and R.root_problem(R.TARGET_ROOT, inv["Q1"]) is None and R.root_problem("E:\\abcd", ["v180_kit"])
    nested = {R.suite_stage(p.relative_to(ROOT).as_posix()) for p in (ROOT / "tests").glob("test_*.py")
              if re.search(r"mk_runner|measure_assembly", p.read_text(encoding="utf-8", errors="replace"))}
    assert nested <= set(R.STAGE_DEPTH) | {None}, nested                                 # every test that assembles a runner has a depth


# ---- assembled runner --------------------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def runner(tmp_path_factory):
    if not Path(F151_ZIP).is_file():
        pytest.skip("declared skip: SX_F151_RUNNER_ZIP (published v1.5.1 runner) not available")
    folder, _info = _ISO.assemble(FQ, "mk_runner_f180", F151_ZIP, tmp_path_factory.mktemp("fq180"))
    return folder


def _bind(runner, *args):
    return subprocess.run([sys.executable, "-B", "bind_f180.py", *args], cwd=runner, capture_output=True, text=True, timeout=300)


def _merged(runner):
    """The runner as assembled after the integration: PENDING_WS180 is ()."""
    p = runner / "f180_rules.py"
    old = _sha(p)
    p.write_text(re.sub(r"(?m)^PENDING_WS180 = \(.*?\)", "PENDING_WS180 = ()", p.read_text(encoding="utf-8")), encoding="utf-8", newline="\n")
    m = runner / R.MANIFEST_ASSEMBLY
    m.write_text(m.read_text(encoding="utf-8").replace(f"{old}  f180_rules.py", f"{_sha(p)}  f180_rules.py"), encoding="utf-8", newline="\n")


def test_F180_assembled_runner_wiring_and_depth(runner):
    deepest = max(len(str(p.relative_to(runner.parent))) for p in runner.rglob("*"))
    assert len(R.V180_STAGES) == 6 and deepest < 227
    code = ("import sys, json; sys.path.insert(0, '.'); import f180, f180_stages as s, combined as c, runner as rn\n"
            "inv = json.load(open('contracts/stage_inventory_f180.json'))\n"
            "out = [f180.VERSION, f180.PREDECESSOR, c.Q1 == inv['Q1'], c.Q2 == inv['Q2'], c.LABEL, sorted(f180.NEW_CASE_IDS), f180.STOP_FILE,\n"
            "       set(f180.V180_STAGES) <= set(s.SOURCE_SUITE_STAGES), 'q2_v180_meta' in s.Q2_SUITES, 'q2_v171_stop' in s.Q2_SUITES,\n"
            "       f180.check_acceptance_contract.__doc__.split(':')[0]]\n"
            "for rnd in ('Q1', 'Q2', 'PERF', 'OFFLINE'):\n"
            "    try: f180.require_bound(rnd); out.append('ran')\n"
            "    except f180.Refused as e: out.append(e.reason)\n"
            "out += [f180.root_problem('E:\\\\q9', c.Q1), rn.local_manifest()]\nprint(json.dumps(out))\n")
    p = subprocess.run([sys.executable, "-B", "-c", code], cwd=runner, capture_output=True, text=True, timeout=300)
    assert p.returncode == 0, p.stderr[-2000:]
    o = json.loads(p.stdout.strip().splitlines()[-1])
    assert o[:11] == ["1.0.0-F180.0", "1.0.0-F171.0", True, True, "SX_F180", ["P180", "X180"], "STOP_F180", True, True, True, "SX-ACC-1.8.0-1"]
    assert o[11:15] == ["UNBOUND_PLACEHOLDER"] * 4 and o[15] is None and o[16] >= 170
    combined = (runner / "combined.py").read_text(encoding="utf-8")
    assert "f180.stage_loop(" in combined and "v1.8.0 candidate" in combined and not re.search(r"(?<!\w)f171\.", combined)
    for f in ("f171_rules.py", "f170_rules.py", "f170_proc.py", "f170_root.py"):
        src = next(ROOT / "tools" / d / f for d in ("fq171", "fq170") if (ROOT / "tools" / d / f).is_file())
        assert (runner / f).read_bytes() == src.read_bytes(), f                          # inherited modules unchanged
    assert not (runner / "BINDING_F171.json").exists() and (runner / "f171.py").is_file()
    sums = [ln.split("  ", 1) for ln in (runner / R.MANIFEST_ASSEMBLY).read_text(encoding="utf-8").splitlines()]
    assert sums and all(_sha(runner / n) == h for h, n in sums)


def test_F180_binding_layout_and_acceptance(runner, tmp_path):
    r = tmp_path / "q9"
    shutil.copytree(runner, r, ignore=shutil.ignore_patterns("__pycache__"))
    b = json.loads((r / "BINDING_F180.json").read_text(encoding="utf-8"))
    c, K = b["candidate"], b["acceptance_kit"]
    assert (b["runner"], b["binding_status"], c["version"]) == (R.VERSION, "UNBOUND", "1.8.0") and c["baseline_build_commit"].startswith("ce067660")
    assert [x[:7] for x in c["additional_ancestors"]] == ["3d2316f", "45b4b87", "dc386fb", "e23cff2", "3b4309b", "2d8f5fd", "241076d", "fa919a9"]
    assert set(R.SOURCE_PINS_NEW.items()) <= set(c["source_pins"].items()) and b["v171_reference"] == R.V171_REFERENCE
    assert (K["contract"], K["new_cases"], K["expected_checks"]) == ("SX-ACC-1.8.0-1", ["X180", "P180"], 581)
    assert (b["ata"]["adapter"], b["runtime_inventory"]["rule"]) == ("0.13.0", "CANDIDATE_INVENTORY_1.8.0") and b["host_path"]["q1_root_limit"] == 6
    assert b["runtime_inventory"]["packages"] == R.ATA_REFERENCE["packages"] == R.V171_REFERENCE["runtime_inventory"]["packages"] + len(R.RUNTIME_ADDITION_V180)
    left = [x for x in re.findall(r"[\w./]*(?:f171|F171)[\w./]*", json.dumps({k: v for k, v in b.items() if k not in ("v171_reference", "revision_note", "predecessor_runner")}))
            if x not in ("contracts/acceptance_f171.json", "RUNNER_SHA256SUMS_F171.txt", "F171")]
    assert not left, left
    p = _bind(r, "coverage")
    assert p.returncode == 0 and "0 without an owning subcommand" in p.stdout, p.stdout[-800:]
    live = str(V180_CONTRACT_COPY)
    if R.PENDING_WS180:
        p = _bind(r, "acceptance", "--contract", live)
        assert p.returncode == 1 and "not merged" in p.stdout
        _merged(r)
    p = _bind(r, "acceptance", "--contract", str(OLD_CONTRACT))
    assert p.returncode == 1 and "CONTRACT_MISMATCH" in p.stdout
    p = _bind(r, "acceptance", "--contract", live)
    assert p.returncode == 0, p.stdout + p.stderr
    assert json.loads((r / "contracts/acceptance_f180.json").read_text(encoding="utf-8"))["inventory"]["X180"] == R.X180_IDS
    p = _bind(r, "preflight")
    assert p.returncode == 1 and "RUNNER_SHA256SUMS_F180.txt missing" in p.stdout       # never clean before the final manifest
