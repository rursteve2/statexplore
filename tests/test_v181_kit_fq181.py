"""v1.8.1 KIT: qualification runner 1.0.0-F181.0 (tools/fq181): rules over the unchanged F180 .. F160 rules, the generated tools, the
assembled runner (stage lists, acceptance rule, refusals, measured depth, manifest), review list, offline contract and timing protocol. The inherited stage loop, sealing and skip reconciliation are the F180 code and stay tested by
test_v180_kit_fq180.py. Synthetic data only; the published v1.5.1 runner ZIP (SX_F151_RUNNER_ZIP) is needed for the assembly."""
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
FQ, FQ180 = ROOT / "tools" / "fq181", ROOT / "tools" / "fq180"


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


_ISO = _load(Path(__file__).resolve().with_name("runner_isolation.py"), "_sx_runner_isolation")
_DIRS = [ROOT / "tools" / d for d in ("fq181", "fq180", "fq171", "fq170", "fq163", "fq162", "fq161", "fq160")]
_RESTORE = _ISO.prefer_source(ROOT / "tools", _DIRS)
import f181_rules as R  # noqa: E402
import port_f181 as P  # noqa: E402
import f180_rules as R180  # noqa: E402

_ISO.assert_source([R, P, R180], ROOT / "tools")


@pytest.fixture(scope="module", autouse=True)
def _put_back_preloaded_runner_modules():
    restore = _ISO.prefer_source(ROOT / "tools", _DIRS)
    yield
    restore()
    _RESTORE()


F151_ZIP = os.environ.get("SX_F151_RUNNER_ZIP", r"E:\sx_v160_work\in\References\StatExplore-1.5.1-Qualification-Runner.zip")
BINDING, MANIFEST = ROOT / R.EVIDENCE_V180_BINDING, ROOT / R.EVIDENCE_V180_MANIFEST
OLD_CONTRACT = ROOT / "tests/fixtures/v181/contract_SX-ACC-1.8.0-1.py"
V181_CONTRACT_COPY = ROOT / "tests/fixtures/v190/contract_SX-ACC-1.8.1-1.py"     # v1.9.0 successor: byte copy of d0d2b185
LATER_LOCKS = {"r/packages_v190_additions.lock.json"}                            # v1.9.0 successor: pscl, pinned by f190_rules (test_v190_kit_fq190.py)


def _sha(p) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def _inherited() -> dict:
    return json.loads((FQ / "inherited" / "acceptance_f180.json").read_text(encoding="utf-8"))


def _new(inh: dict) -> dict:
    n = {k: copy.deepcopy(v) for k, v in inh.items() if k != "status"}
    n["contract"], n["inventory"]["X181"], n["case_fixtures"]["X181"] = "SX-ACC-1.8.1-1", list(R.X181_IDS), []
    return n


# ---- rules -------------------------------------------------------------------------------------------------------------
def test_F181_stage_rules():
    assert R.suite_stage("tests/test_v181_audit.py") == "v181_audit" and R.suite_stage("tests/test_v181_kit_fq181.py") == "v181_kit"
    assert R.suite_stage("tests/test_v181_zzz.py") == "v181_other" and R.suite_stage("tests/test_v180_kit.py") == "v180_kit"
    files = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "tests").glob("test_*.py"))
    g = R.suite_groups(files)
    assert R.check_suite_files(g) == len(files) and not g["v181_other"] and not g["v180_other"], "a new test file needs its group in f181_rules.WS181"
    assert all(g[f"v181_{w}"] for w in R.WS181 if w not in R.PENDING_WS181), "a merged v181 stage is empty"
    assert {k: v for k, v in g.items() if not k.startswith("v181_")} == R180.suite_groups([f for f in files if not f.startswith("tests/test_v181_")])
    g["suite_g1"].append(g["v181_kit"][0])
    with pytest.raises(R.Refused, match="ROSTER_DUPLICATE_ROW"):
        R.check_suite_files(g)


def test_F181_identity_pins_and_the_sealed_v180_reference():
    assert (R.VERSION, R.PREDECESSOR, R.CANDIDATE_VERSION) == ("1.0.0-F181.0", R180.VERSION, "1.8.1")
    assert set(R180.ANCESTORS.items()) < set(R.ANCESTORS.items()) and R.ANCESTORS["v1.8.0"] == R.V180_REFERENCE["build_commit"]
    for rel, prefix in {**R.SOURCE_PINS, **R.SOURCE_PINS_NEW}.items():                 # worker.R and every R lock
        assert _sha(ROOT / rel).startswith(prefix), rel
    assert set(R180.SOURCE_PINS.items()) <= set(R.SOURCE_PINS.items()) and "src/statexplore/r/worker.R" in R.SOURCE_PINS
    assert {f"r/{p.name}" for p in (ROOT / "r").glob("packages*.lock.json")} - LATER_LOCKS == {k for k in R.SOURCE_PINS if k.startswith("r/")} and not R.SOURCE_PINS_NEW     # no new R package
    b, V = json.loads(BINDING.read_text(encoding="utf-8")), R.V180_REFERENCE
    listed = dict(ln.split("  ", 1)[::-1] for ln in MANIFEST.read_text(encoding="utf-8").splitlines() if ln.strip())
    assert _sha(BINDING) == V["binding_sha256"] == listed["BINDING_F180.json"]
    assert tuple(b["inputs"][k]["sha256"] for k in ("portable", "source", "acceptance_fixtures", "ata")) == \
        (V["portable_sha256"], V["source_sha256"], V["kit_sha256"], V["ata_kit_sha256"])
    assert b["candidate"]["build_commit"] == V["build_commit"] and b["offline"]["contract_sha256"] == V["offline_contract_sha256"]
    assert {k: b["ata"][k] for k in V["ata"]} == V["ata"] and {k: b["runtime_inventory"][k] for k in V["runtime_inventory"]} == V["runtime_inventory"]
    p = FQ / "inherited" / "acceptance_f180.json"
    assert _sha(p) == R.INHERITED_ACCEPTANCE_SHA256 == listed["contracts/acceptance_f180.json"]
    new = R.contract_from_module(_load(OLD_CONTRACT, "sx_contract_ce0"))                 # regenerated from the published contract.py
    cf = new.pop("case_fixtures"); new.pop("case_order", None)
    assert (json.dumps({"status": "BOUND", **new, "case_fixtures": cf}, indent=1, sort_keys=True) + "\n").encode() == p.read_bytes()


def test_F181_ata_reference_is_the_adapter_of_this_tree():
    A = R.ATA_REFERENCE
    assert (A["adapter"], A["contract"], A["runtime_rule"], A["packages"]) == ("0.13.1", "ATA-CONTRACT-1.11.0", "CANDIDATE_INVENTORY_1.8.0", 168)
    # v1.9.0 successor: 0.13.1 is a legacy adapter, its digest is pinned there
    n = len(re.findall(r"^    def test_", (ROOT / "qa/ata_adapter/tests/test_v0131.py").read_text(encoding="utf-8"), re.M))
    assert n == R.ATA_V0131_TESTCASES and A["configured_inventory_min"] == 508 + n
    code = "import sys; sys.path.insert(0, sys.argv[1]); from controller import adapter as A; from controller import review as V; L = V.LEGACY.get('0.13.1'); " \
           "print(*((L['controller_digest'], '0.13.1') if L else (A.controller_digest(), A.ADAPTER_VERSION)))"
    p = subprocess.run([sys.executable, "-B", "-c", code, str(ROOT / "qa/ata_adapter")], capture_output=True, text=True, timeout=120)
    assert p.stdout.split() == [A["controller_source_digest"], "0.13.1"], p.stdout + p.stderr[-500:]


def test_F181_acceptance_rule_positive_live_and_red():
    inh = _inherited()
    want = {"checks": 589, "measurements": 12, "inherited_checks": 581, "new": {"X181": 8}}
    assert R.check_acceptance_contract(_new(inh), inh) == want
    from statexplore.acceptance import cases_v181
    C = _load(V181_CONTRACT_COPY, "sx_contract_181")                                     # v1.9.0 successor: the live contract is SX-ACC-1.9.0-1
    assert cases_v181.CHECK_IDS["X181"] == R.X181_IDS and R.check_acceptance_contract(R.contract_from_module(C), inh) == want
    reds = [lambda n: n["inventory"]["X180"].__setitem__(0, "X180.changed"), lambda n: n["inventory"]["X181"].pop(),
            lambda n: n["measurements"].__setitem__("X181", ["X181.t_s"]), lambda n: n["inventory"].__setitem__("Y181", ["Y181.a"]),
            lambda n: n["fixtures"].__setitem__("StatExplore_Test48D_GEE.csv", "0" * 64), lambda n: n.__setitem__("contract", "SX-ACC-1.8.0-1")]
    for mut in reds:
        n = _new(inh); mut(n)
        with pytest.raises(R.Refused, match="CONTRACT_MISMATCH"):
            R.check_acceptance_contract(n, inh)


def test_F181_nothing_is_bound_while_work_is_pending(monkeypatch):
    monkeypatch.setattr(R, "PENDING_WS181", ("audit",))
    with pytest.raises(R.Refused, match="audit"):
        R.require_merged("roster freeze")
    monkeypatch.setattr(R, "PENDING_WS181", ())
    R.require_merged("roster freeze")


# ---- generated files -------------------------------------------------------------------------------------------------------
def test_F181_generated_files_equal_their_generators():
    import mk_offline_f181 as MO, mk_perf_protocol_f181 as MP
    assert P.check() == [], "run: python tools/fq181/port_f181.py --write, then review the diff"
    assert MO.main(["--check"]) == 0 and MP.main(["--check"]) == 0
    history = (r"F1(?:7[01]|80): |F170 \(LATER\.md INFRA\)|v180_other|'v180_'|PENDING_WS180|q2_v180_(meta|fix)|v1\.8\.0 additions|library_v180|"
               r"SX-ACC-1\.8\.0-1 contract file changed|OWN-180-\d\d|tests/test_v180_|mk_owner_bundle_f180\.py \(unchanged\)|X180|P180|tools/fq180/")
    for dst in [*P.TOOL_FILES.values(), *P.DEV_FILES.values()]:
        t = (FQ / dst).read_text(encoding="utf-8")
        assert sum("GENERATED by tools/fq181/port_f181.py" in ln for ln in t.splitlines()[:35]) == 1, dst
        t = re.sub(history, "", re.sub(r"(?m)^(#|rem) GENERATED by .*$", "", t))
        left = re.findall(r".{0,30}(?:f180|F180|fq180|SX180|sx180|v180|1\.8\.0).{0,20}", t)
        assert not left, (dst, left[:3])                                                  # no old runtime name
    c = json.loads((FQ / "contracts/offline_f181.json").read_text(encoding="utf-8"))
    old = json.loads((FQ180 / "contracts/offline_f180.json").read_text(encoding="utf-8"))
    for k in ("probe", "state_record", "monitor", "timeouts_s", "workload_steps", "elevation", "rule_scope", "programs_rule"):
        assert c[k] == old[k], k                                                          # the method is unchanged
    assert c["kit"]["v160_cases"] == {**old["kit"]["v160_cases"], "aud180_corrections": "X181"} and c["status"] == "PREDECLARED_UNBOUND"
    T = ROOT / "tools"
    rev, base = (json.loads((T / f"perf_protocol_v{v}_rev1.json").read_text(encoding="utf-8")) for v in (181, 180))
    same = lambda d: {k: v for k, v in d["matched"].items() if k not in ("artifacts", "candidate")}      # noqa: E731
    assert same(rev) == same(base) and rev["matched"]["candidate"] == "v181" and rev["baselines_verified"] == base["baselines_verified"]
    assert all("TO BE CONFIRMED BY THE OWNER" in x["status"] for x in rev["pending_owner_confirmations"]) and len(rev["pending_owner_confirmations"]) == 2
    e = json.loads((FQ / "contracts/review_expected_f181.json").read_text(encoding="utf-8"))
    old = (FQ180 / "contracts/review_expected_f180.json").read_text(encoding="utf-8")
    assert old.count('"NUM-7": 2') == 2                                                  # corrected in v1.8.1: no longer expected in Q1 and Q2
    old = re.sub(r'"NUM-3": 2,\s*"NUM-7": 2', '"NUM-3": 2', old).replace(
        "open deviations NUM-3 and NUM-7 (2 strict expected failures each), owner decisions OWN-171-11 and OWN-171-18 pending",
        "open deviation NUM-3 (2 strict expected failures), owner decision OWN-171-11 pending")
    e180 = json.loads(old)
    infra = e["Q1"].pop("v180_infra")                                                 # INT-180-09: a declared skip that the list of v1.8.0 did not name
    assert (infra["rule"], infra["not_pass"], infra["fields"]["undeclared_skips"]) == ("EXACT", {"NOT_RUN": 1}, [])
    assert {k: e[k] for k in ("Q1", "Q2", "skip_ids")} == {k: e180[k] for k in ("Q1", "Q2", "skip_ids")}     # v1.8.1 accepts nothing else


def test_F181_stage_lists_and_root_rule():
    import mk_runner_f180 as M180, mk_runner_f181 as M
    inv, old = M.stage_inventory(), M180.stage_inventory()
    assert inv["Q1"] == old["Q1"] + R.V181_STAGES and inv["Q2"] == old["Q2"] + ["q2_v181_audit"]
    assert (len(set(inv["Q1"])), len(set(inv["Q2"]))) == (103 + len(R.V181_STAGES), 51)
    assert all(v["status"] == "REQUIRED" for v in inv["separate_rounds"].values()) and "X181" in inv["stages"]["frozen_acceptance"]["change"]
    assert R.root_limit(inv["Q1"])[0] == 6 and R.root_problem(R.TARGET_ROOT, inv["Q1"]) is None and R.root_problem("E:\\abcd", ["v181_kit"]) and R.root_problem("E:\\s10", inv["Q1"]) is None
    nested = {R.suite_stage(p.relative_to(ROOT).as_posix()) for p in (ROOT / "tests").glob("test_*.py")
              if re.search(r"mk_runner|measure_assembly", p.read_text(encoding="utf-8", errors="replace"))}
    assert nested <= set(R.STAGE_DEPTH) | {None}, nested                                 # every test that assembles a runner has a depth


# ---- assembled runner --------------------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def runner(tmp_path_factory):
    if not Path(F151_ZIP).is_file():
        pytest.skip("declared skip: SX_F151_RUNNER_ZIP (published v1.5.1 runner) not available")
    folder, _info = _ISO.assemble(FQ, "mk_runner_f181", F151_ZIP, tmp_path_factory.mktemp("fq181"))
    return folder


def _bind(runner, *args):
    return subprocess.run([sys.executable, "-B", "bind_f181.py", *args], cwd=runner, capture_output=True, text=True, timeout=300)


def _merged(runner):
    """The runner as assembled after the integration: PENDING_WS181 is ()."""
    p = runner / "f181_rules.py"
    old = _sha(p)
    p.write_text(re.sub(r"(?m)^PENDING_WS181 = \(.*?\)", "PENDING_WS181 = ()", p.read_text(encoding="utf-8")), encoding="utf-8", newline="\n")
    m = runner / R.MANIFEST_ASSEMBLY
    m.write_text(m.read_text(encoding="utf-8").replace(f"{old}  f181_rules.py", f"{_sha(p)}  f181_rules.py"), encoding="utf-8", newline="\n")


def test_F181_assembled_runner_wiring_and_depth(runner):
    deepest = max(len(str(p.relative_to(runner.parent))) for p in runner.rglob("*"))
    assert deepest < 227
    code = ("import sys, json; sys.path.insert(0, '.'); import f181, f181_stages as s, combined as c, runner as rn\n"
            "inv = json.load(open('contracts/stage_inventory_f181.json'))\n"
            "out = [f181.VERSION, f181.PREDECESSOR, c.Q1 == inv['Q1'], c.Q2 == inv['Q2'], c.LABEL, sorted(f181.NEW_CASE_IDS), f181.STOP_FILE,\n"
            "       set(f181.V181_STAGES) <= set(s.SOURCE_SUITE_STAGES), 'q2_v181_audit' in s.Q2_SUITES, 'q2_v180_meta' in s.Q2_SUITES,\n"
            "       f181.check_acceptance_contract.__doc__.split(':')[0]]\n"
            "for rnd in ('Q1', 'Q2', 'PERF', 'OFFLINE'):\n"
            "    try: f181.require_bound(rnd); out.append('ran')\n"
            "    except f181.Refused as e: out.append(e.reason)\n"
            "out += [f181.root_problem('E:\\\\q10', c.Q1), rn.local_manifest()]\nprint(json.dumps(out))\n")
    p = subprocess.run([sys.executable, "-B", "-c", code], cwd=runner, capture_output=True, text=True, timeout=300)
    assert p.returncode == 0, p.stderr[-2000:]
    o = json.loads(p.stdout.strip().splitlines()[-1])
    assert o[:11] == ["1.0.0-F181.0", "1.0.0-F180.0", True, True, "SX_F181", ["X181"], "STOP_F181", True, True, True, "SX-ACC-1.8.1-1"]
    assert o[11:15] == ["UNBOUND_PLACEHOLDER"] * 4 and o[15] is None and o[16] >= 170
    combined = (runner / "combined.py").read_text(encoding="utf-8")
    assert "f181.stage_loop(" in combined and "v1.8.1 corrective-candidate" in combined and not re.search(r"(?<!\w)f180\.", combined)
    for f in ("f180_rules.py", "f171_rules.py", "f170_rules.py", "f170_proc.py", "f170_root.py"):
        src = next(ROOT / "tools" / d / f for d in ("fq180", "fq171", "fq170") if (ROOT / "tools" / d / f).is_file())
        assert (runner / f).read_bytes() == src.read_bytes(), f                          # inherited modules unchanged
    assert not (runner / "BINDING_F180.json").exists() and (runner / "f180.py").is_file()
    sums = [ln.split("  ", 1) for ln in (runner / R.MANIFEST_ASSEMBLY).read_text(encoding="utf-8").splitlines()]
    assert sums and all(_sha(runner / n) == h for h, n in sums)


def test_F181_binding_layout_and_acceptance(runner, tmp_path):
    r = tmp_path / "q10"
    shutil.copytree(runner, r, ignore=shutil.ignore_patterns("__pycache__"))
    b = json.loads((r / "BINDING_F181.json").read_text(encoding="utf-8"))
    c, K = b["candidate"], b["acceptance_kit"]
    assert (b["runner"], b["binding_status"], c["version"]) == (R.VERSION, "UNBOUND", "1.8.1") and c["baseline_build_commit"].startswith("e94dbf2e")
    assert [x[:7] for x in c["additional_ancestors"]] == ["ce06766", "3d2316f", "45b4b87", "dc386fb", "e23cff2", "3b4309b", "2d8f5fd", "241076d", "fa919a9"]
    assert set(R.SOURCE_PINS) == set(c["source_pins"]) and b["v180_reference"] == R.V180_REFERENCE
    assert (K["contract"], K["new_cases"], K["expected_checks"]) == ("SX-ACC-1.8.1-1", ["X181"], 589)
    assert (b["ata"]["adapter"], b["runtime_inventory"]["rule"]) == ("0.13.1", "CANDIDATE_INVENTORY_1.8.0") and b["host_path"]["q1_root_limit"] == 6
    assert b["runtime_inventory"]["packages"] == R.ATA_REFERENCE["packages"] == R.V180_REFERENCE["runtime_inventory"]["packages"] == 168
    left = [x for x in re.findall(r"[\w./]*(?:f180|F180)[\w./]*", json.dumps({k: v for k, v in b.items() if k not in ("v180_reference", "revision_note", "predecessor_runner")}))
            if x not in ("contracts/acceptance_f180.json", "RUNNER_SHA256SUMS_F180.txt", "F180")]
    assert not left, left
    p = _bind(r, "coverage")
    assert p.returncode == 0 and "0 without an owning subcommand" in p.stdout, p.stdout[-800:]
    live = str(V181_CONTRACT_COPY)
    if R.PENDING_WS181:
        p = _bind(r, "acceptance", "--contract", live)
        assert p.returncode == 1 and "not merged" in p.stdout
        _merged(r)
    p = _bind(r, "acceptance", "--contract", str(OLD_CONTRACT))
    assert p.returncode == 1 and "CONTRACT_MISMATCH" in p.stdout
    p = _bind(r, "acceptance", "--contract", live)
    assert p.returncode == 0, p.stdout + p.stderr
    assert json.loads((r / "contracts/acceptance_f181.json").read_text(encoding="utf-8"))["inventory"]["X181"] == R.X181_IDS
    p = _bind(r, "preflight")
    assert p.returncode == 1 and "RUNNER_SHA256SUMS_F181.txt missing" in p.stdout       # never clean before the final manifest
