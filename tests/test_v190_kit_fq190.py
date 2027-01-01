"""v1.9.0 KIT: qualification runner 1.0.0-F190.0 (tools/fq190): rules over the unchanged F181 .. F160 rules, the generated tools, the
assembled runner (stage lists, acceptance rule, refusals, measured depth, manifest), review list, offline contract and timing protocol. The inherited stage loop, sealing and skip reconciliation are the F181 code and stay tested by
test_v181_kit_fq181.py. Synthetic data only; the published v1.5.1 runner ZIP (SX_F151_RUNNER_ZIP) is needed for the assembly."""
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
FQ, FQ181 = ROOT / "tools" / "fq190", ROOT / "tools" / "fq181"


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


_ISO = _load(Path(__file__).resolve().with_name("runner_isolation.py"), "_sx_runner_isolation")
_DIRS = [ROOT / "tools" / d for d in ("fq190", "fq181", "fq180", "fq171", "fq170", "fq163", "fq162", "fq161", "fq160")]
_RESTORE = _ISO.prefer_source(ROOT / "tools", _DIRS)
import f190_rules as R  # noqa: E402
import port_f190 as P  # noqa: E402
import f181_rules as R181  # noqa: E402

_ISO.assert_source([R, P, R181], ROOT / "tools")


@pytest.fixture(scope="module", autouse=True)
def _put_back_preloaded_runner_modules():
    restore = _ISO.prefer_source(ROOT / "tools", _DIRS)
    yield
    restore()
    _RESTORE()


# the default place of the published ZIP is the one named in the F181 tests: this file names no folder of a computer
F151_ZIP = os.environ.get("SX_F151_RUNNER_ZIP") or re.search(r'(?m)^F151_ZIP = .*, r"(.+)"\)$', Path(__file__).with_name("test_v181_kit_fq181.py").read_text(encoding="utf-8")).group(1)
BINDING, MANIFEST = ROOT / R.EVIDENCE_V181_BINDING, ROOT / R.EVIDENCE_V181_MANIFEST
OLD_CONTRACT = ROOT / "tests/fixtures/v190/contract_SX-ACC-1.8.1-1.py"


def _sha(p) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def _inherited() -> dict:
    return json.loads((FQ / "inherited" / "acceptance_f181.json").read_text(encoding="utf-8"))


def _new(inh: dict) -> dict:
    n = {k: copy.deepcopy(v) for k, v in inh.items() if k != "status"}
    n["contract"], n["inventory"]["X190"], n["case_fixtures"]["X190"] = "SX-ACC-1.9.0-1", list(R.X190_IDS), []
    return n


# ---- rules -------------------------------------------------------------------------------------------------------------
def test_F190_stage_rules():
    assert R.suite_stage("tests/test_v190_counts_accuracy_review.py") == "v190_counts" and R.suite_stage("tests/test_v190_kit_fq190.py") == "v190_kit"
    assert R.suite_stage("tests/test_v190_zzz.py") == "v190_other" and R.suite_stage("tests/test_v181_kit.py") == "v181_kit"
    files = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "tests").glob("test_*.py"))
    g = R.suite_groups(files)
    assert R.check_suite_files(g) == len(files) and not g["v190_other"] and not g["v181_other"], "a new test file needs its group in f190_rules.WS190"
    assert all(g[f"v190_{w}"] for w in R.WS190 if w not in R.PENDING_WS190), "a merged v190 stage is empty"
    assert {k: v for k, v in g.items() if not k.startswith("v190_")} == R181.suite_groups([f for f in files if not f.startswith("tests/test_v190_")])
    g["suite_g1"].append(g["v190_kit"][0])
    with pytest.raises(R.Refused, match="ROSTER_DUPLICATE_ROW"):
        R.check_suite_files(g)


def test_F190_identity_pins_and_the_sealed_v181_reference():
    assert (R.VERSION, R.PREDECESSOR, R.CANDIDATE_VERSION) == ("1.0.0-F190.0", R181.VERSION, "1.9.0")
    assert set(R181.ANCESTORS.items()) < set(R.ANCESTORS.items()) and R.ANCESTORS["v1.8.1"] == R.V181_REFERENCE["build_commit"]
    for rel, prefix in {**R.SOURCE_PINS, **R.SOURCE_PINS_NEW}.items():                 # worker.R and every R lock
        assert _sha(ROOT / rel).startswith(prefix), rel
    assert set(R181.SOURCE_PINS.items()) <= set(R.SOURCE_PINS.items()) and "src/statexplore/r/worker.R" in R.SOURCE_PINS
    assert {f"r/{p.name}" for p in (ROOT / "r").glob("packages*.lock.json")} == {k for k in {**R.SOURCE_PINS, **R.SOURCE_PINS_NEW} if k.startswith("r/")}
    lock = json.loads((ROOT / "r/packages_v190_additions.lock.json").read_text(encoding="utf-8"))
    assert list(R.SOURCE_PINS_NEW) == ["r/packages_v190_additions.lock.json"] and R.RUNTIME_ADDITION_V190 == lock["packages"] == {"pscl": "1.5.9"}
    b, V = json.loads(BINDING.read_text(encoding="utf-8")), R.V181_REFERENCE
    listed = dict(ln.split("  ", 1)[::-1] for ln in MANIFEST.read_text(encoding="utf-8").splitlines() if ln.strip())
    assert _sha(BINDING) == V["binding_sha256"] == listed["BINDING_F181.json"]
    assert tuple(b["inputs"][k]["sha256"] for k in ("portable", "source", "acceptance_fixtures", "ata")) == \
        (V["portable_sha256"], V["source_sha256"], V["kit_sha256"], V["ata_kit_sha256"])
    assert b["candidate"]["build_commit"] == V["build_commit"] and b["offline"]["contract_sha256"] == V["offline_contract_sha256"]
    assert {k: b["ata"][k] for k in V["ata"]} == V["ata"] and {k: b["runtime_inventory"][k] for k in V["runtime_inventory"]} == V["runtime_inventory"]
    p = FQ / "inherited" / "acceptance_f181.json"
    assert _sha(p) == R.INHERITED_ACCEPTANCE_SHA256 == listed["contracts/acceptance_f181.json"]
    new = R.contract_from_module(_load(OLD_CONTRACT, "sx_contract_d0d"))                 # regenerated from the published contract.py
    cf = new.pop("case_fixtures"); new.pop("case_order", None)
    assert (json.dumps({"status": "BOUND", **new, "case_fixtures": cf}, indent=1, sort_keys=True) + "\n").encode() == p.read_bytes()


def test_F190_ata_reference_is_the_adapter_of_this_tree():
    A = R.ATA_REFERENCE
    assert (A["adapter"], A["contract"], A["runtime_rule"], A["packages"]) == ("0.14.0", "ATA-CONTRACT-1.11.0", "CANDIDATE_INVENTORY_1.9.0", 169)
    n = len(re.findall(r"^    def test_", (ROOT / "qa/ata_adapter/tests/test_v0140.py").read_text(encoding="utf-8"), re.M))
    assert n == R.ATA_V0140_TESTCASES and A["configured_inventory_min"] == 514 + n
    code = "import sys; sys.path.insert(0, sys.argv[1]); from controller import adapter as A; print(A.controller_digest(), A.ADAPTER_VERSION)"
    p = subprocess.run([sys.executable, "-B", "-c", code, str(ROOT / "qa/ata_adapter")], capture_output=True, text=True, timeout=120)
    assert p.stdout.split() == [A["controller_source_digest"], "0.14.0"], p.stdout + p.stderr[-500:]


def test_F190_acceptance_rule_positive_live_and_red():
    inh = _inherited()
    want = {"checks": 599, "measurements": 12, "inherited_checks": 589, "new": {"X190": 10}}
    assert R.check_acceptance_contract(_new(inh), inh) == want
    from statexplore.acceptance import cases_v190, contract as C
    assert cases_v190.CHECK_IDS["X190"] == R.X190_IDS and R.check_acceptance_contract(R.contract_from_module(C), inh) == want
    reds = [lambda n: n["inventory"]["X181"].__setitem__(0, "X181.changed"), lambda n: n["inventory"]["X190"].pop(),
            lambda n: n["measurements"].__setitem__("X190", ["X190.t_s"]), lambda n: n["inventory"].__setitem__("Y190", ["Y190.a"]),
            lambda n: n["fixtures"].__setitem__("StatExplore_Test48D_GEE.csv", "0" * 64), lambda n: n.__setitem__("contract", "SX-ACC-1.8.1-1")]
    for mut in reds:
        n = _new(inh); mut(n)
        with pytest.raises(R.Refused, match="CONTRACT_MISMATCH"):
            R.check_acceptance_contract(n, inh)


def test_F190_nothing_is_bound_while_work_is_pending(monkeypatch):
    monkeypatch.setattr(R, "PENDING_WS190", ("survival",))
    with pytest.raises(R.Refused, match="survival"):
        R.require_merged("roster freeze")
    monkeypatch.setattr(R, "PENDING_WS190", ())
    R.require_merged("roster freeze")


# ---- generated files -------------------------------------------------------------------------------------------------------
def test_F190_generated_files_equal_their_generators():
    import mk_offline_f190 as MO, mk_perf_protocol_f190 as MP
    assert P.check() == [], "run: python tools/fq190/port_f190.py --write, then review the diff"
    assert MO.main(["--check"]) == 0 and MP.main(["--check"]) == 0
    history = (r"F1(?:7[01]|8[01]): |F170 \(LATER\.md INFRA\)|v181_other|'v181_'|PENDING_WS181|q2_v181_audit|library_v181|"
               r"SX-ACC-1\.8\.1-1 contract file changed|OWN-181-\d\d|tests/test_v181_|mk_owner_bundle_f181\.py \(unchanged\)|X181|tools/fq181/")
    for dst in [*P.TOOL_FILES.values(), *P.DEV_FILES.values()]:
        t = (FQ / dst).read_text(encoding="utf-8")
        assert sum("GENERATED by tools/fq190/port_f190.py" in ln for ln in t.splitlines()[:35]) == 1, dst
        t = re.sub(history, "", re.sub(r"(?m)^(#|rem) GENERATED by .*$", "", t))
        left = re.findall(r".{0,30}(?:f181|F181|fq181|SX181|sx181|v181|1\.8\.1).{0,20}", t)
        assert not left, (dst, left[:3])                                                  # no old runtime name
    c = json.loads((FQ / "contracts/offline_f190.json").read_text(encoding="utf-8"))
    old = json.loads((FQ181 / "contracts/offline_f181.json").read_text(encoding="utf-8"))
    for k in ("probe", "state_record", "monitor", "timeouts_s", "workload_steps", "elevation", "rule_scope", "programs_rule"):
        assert c[k] == old[k], k                                                          # the method is unchanged
    assert c["kit"]["v160_cases"] == {**old["kit"]["v160_cases"], "time_counts_accuracy": "X190"} and c["status"] == "PREDECLARED_UNBOUND"
    T = ROOT / "tools"
    rev, base = (json.loads((T / f"perf_protocol_v{v}_rev1.json").read_text(encoding="utf-8")) for v in (190, 181))
    same = lambda d: {k: v for k, v in d["matched"].items() if k not in ("artifacts", "candidate")}      # noqa: E731
    assert same(rev) == same(base) and rev["matched"]["candidate"] == "v190" and rev["baselines_verified"] == base["baselines_verified"]
    assert all("TO BE CONFIRMED BY THE OWNER" in x["status"] for x in rev["pending_owner_confirmations"]) and len(rev["pending_owner_confirmations"]) == 2
    e = json.loads((FQ / "contracts/review_expected_f190.json").read_text(encoding="utf-8"))
    e181 = json.loads((FQ181 / "contracts/review_expected_f181.json").read_text(encoding="utf-8"))
    p = e181["Q2"]["path_long"]                                                       # INT-181-05: the length follows from the runner root; the list of F181 still had the value of F180
    p["fields"]["temp_length"] += len(R.TARGET_ROOT) - len(R181.F180.TARGET_ROOT)
    p["reason"] = p["reason"].replace("147-character", "148-character")
    assert p["fields"]["temp_length"] == 148 and e["Q1"]["v171_num"]["open_deviations"] == e["Q2"]["q2_v171_num"]["open_deviations"] == {"NUM-3": 2}
    assert {k: e[k] for k in ("Q1", "Q2", "skip_ids")} == {k: e181[k] for k in ("Q1", "Q2", "skip_ids")}     # v1.9.0 accepts nothing else


def test_F190_open_deviation_reads_the_published_decision():
    """NUM-3 stays an open deviation: two strict xfails, decided by OWN-171-11 in the published v1.8.0 register; v1.9.0 has no row of its own."""
    assert R.DECISION_REGISTER == R181.DECISION_REGISTER == "docs/v1.8.0/decision_register_v1.8.0.csv"
    row = {"node": "tests/test_v171_num_ml.py::test_x", "category": R.OPEN_DEVIATION, "justification": "OPEN DEVIATION NUM-3, owner decision OWN-171-11 (not a pass)",
           "max": 1, "finding": "NUM-3", "decision": "OWN-171-11"}
    assert R.open_decision_problems({"skips": [row]}, ROOT) == []
    assert R.open_decision_problems({"skips": [{**row, "finding": "NUM-4"}]}, ROOT) and R.open_decision_problems({"skips": [{**row, "decision": "OWN-190-01"}]}, ROOT)
    assert not [p.name for p in (ROOT / "tests").glob("test_v190_*.py") if p.name != Path(__file__).name and re.search(r"xfail|OPEN DEVIATION", p.read_text(encoding="utf-8"))]


def test_F190_suite_of_record_needs_all_four_libraries(tmp_path):
    import mk_suite_of_record_f190 as S
    libs = [rf"E:\lib\library_v{v}" for v in (160, 170, 180, 190)]
    assert f'set "STATEXPLORE_R_LIB_EXTRA={";".join(libs)}"' in S.runtime_lines(tmp_path / "app", tmp_path / "w", libs)
    for bad in (libs[:3], [*libs[:3], libs[0]], [], None):
        with pytest.raises(R.Refused, match="BINDING_MALFORMED"):
            S.runtime_lines(tmp_path / "app", tmp_path / "w", bad)
    from statexplore.rbridge.locate import ADDITION_LIBRARIES
    assert len(ADDITION_LIBRARIES) == len(R.R_LIB_EXTRA_LIBRARIES) == 4 and all(f"r/{lib.name} target" in t for (lib, _l), t in zip(ADDITION_LIBRARIES, R.R_LIB_EXTRA_LIBRARIES))


def test_F190_stage_lists_and_root_rule():
    import mk_runner_f181 as M181, mk_runner_f190 as M
    inv, old = M.stage_inventory(), M181.stage_inventory()
    assert inv["Q1"] == old["Q1"] + R.V190_STAGES and inv["Q2"] == old["Q2"] + ["q2_v190_reference"]
    assert (len(set(inv["Q1"])), len(set(inv["Q2"]))) == (110 + len(R.V190_STAGES), 52)
    assert all(v["status"] == "REQUIRED" for v in inv["separate_rounds"].values()) and "X190" in inv["stages"]["frozen_acceptance"]["change"]
    assert R.root_limit(inv["Q1"])[0] == 6 and R.root_problem(R.TARGET_ROOT, inv["Q1"]) is None and R.root_problem("E:\\abcd", ["v190_kit"]) and R.root_problem("E:\\s10", inv["Q1"]) is None
    nested = {R.suite_stage(p.relative_to(ROOT).as_posix()) for p in (ROOT / "tests").glob("test_*.py")
              if re.search(r"mk_runner|measure_assembly", p.read_text(encoding="utf-8", errors="replace"))}
    assert nested <= set(R.STAGE_DEPTH) | {None}, nested                                 # every test that assembles a runner has a depth
    q2 = {p.name for p in (ROOT / "tests").glob("test_v190_*.py") if any(x in f"tests/{p.name}" for x in R.Q2_SUITES["q2_v190_reference"])}
    assert q2 == {f"test_v190_{x}.py" for x in ("accuracy", "counts", "extensions", "counts_accuracy_review", "survival_reference", "survival_review")}


def test_F190_build_integrity_covers_both_locks(tmp_path):
    """build_integrity_f190.py: rows 3, 5, 7 and 8 ask for the five packages of v1.8.0 and for pscl. Run in its own process: it sets values of build_integrity.py."""
    code = r"""
import json, sys, types, zipfile
from pathlib import Path
import build_integrity_f190 as I
B, tmp = I.B, Path(sys.argv[1])
assert B.LOCKS[-2:] == ("r/packages_v180_additions.lock.json", "r/packages_v190_additions.lock.json") and B.R.CANDIDATE_VERSION == "1.9.0"
assert sorted(B.R.RUNTIME_ADDITION_V180) == ["digest", "mathjaxr", "metadat", "metafor", "pbapply", "pscl"]
app = {}
(tmp / "r").mkdir(); arc = tmp / "arc"; arc.mkdir()
for rel, pk in zip(B.LOCKS[-2:], ({"metafor": "5.2-1"}, {"pscl": "1.5.9"})):
    sums = {}
    for p, v in pk.items():
        with zipfile.ZipFile(arc / f"{p}_{v}.zip", "w") as z:
            z.writestr(f"{p}/DESCRIPTION", v); z.writestr(f"{p}/help/x", "left out")
        sums[p] = B.file_sha(arc / f"{p}_{v}.zip"); app[f"rlib/{p}/DESCRIPTION"] = B.sha(v.encode())
    (tmp / rel).write_text(json.dumps({"packages": pk, "sha256": sums}))
B.ROOT, a = tmp, types.SimpleNamespace(archive=arc)
out = [B.r_package_rows(a, app)]
for k in app:
    out.append(len(B.r_package_rows(a, {**app, k: "0" * 64})))
assert B.LOCKS == I.LOCKS
def results(text):
    with zipfile.ZipFile(tmp / "kit.zip", "w") as z:
        z.writestr("environment.json", '{"frozen": true}'); z.writestr("results.csv", "check_id,status\n" + text)
    return B.loaded_rows(tmp / "kit.zip")
both = "X180.packages.bundled,PASS\nX190.packages.bundled,PASS\n"
out += [results(both), len(results(both.replace("X190.packages.bundled,PASS\n", ""))), len(results(both.replace("X180.packages.bundled,PASS", "X180.packages.bundled,FAIL")))]
print(json.dumps(out))
"""
    p = subprocess.run([sys.executable, "-B", "-c", code, str(tmp_path)], cwd=FQ, capture_output=True, text=True, timeout=120, env={**os.environ, "PYTHONPATH": str(FQ)})
    assert p.returncode == 0 and json.loads(p.stdout) == [[], 1, 1, [], 1, 1], p.stdout + p.stderr[-1500:]


# ---- assembled runner --------------------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def runner(tmp_path_factory):
    if not Path(F151_ZIP).is_file():
        pytest.skip("declared skip: SX_F151_RUNNER_ZIP (published v1.5.1 runner) not available")
    folder, _info = _ISO.assemble(FQ, "mk_runner_f190", F151_ZIP, tmp_path_factory.mktemp("fq190"))
    return folder


def _bind(runner, *args):
    return subprocess.run([sys.executable, "-B", "bind_f190.py", *args], cwd=runner, capture_output=True, text=True, timeout=300)


def _merged(runner):
    """The runner as assembled after the integration: PENDING_WS190 is ()."""
    p = runner / "f190_rules.py"
    old = _sha(p)
    p.write_text(re.sub(r"(?m)^PENDING_WS190 = \(.*?\)", "PENDING_WS190 = ()", p.read_text(encoding="utf-8")), encoding="utf-8", newline="\n")
    m = runner / R.MANIFEST_ASSEMBLY
    m.write_text(m.read_text(encoding="utf-8").replace(f"{old}  f190_rules.py", f"{_sha(p)}  f190_rules.py"), encoding="utf-8", newline="\n")


def test_F190_assembled_runner_wiring_and_depth(runner):
    deepest = max(len(str(p.relative_to(runner.parent))) for p in runner.rglob("*"))
    assert deepest < 227
    code = ("import sys, json; sys.path.insert(0, '.'); import f190, f190_stages as s, combined as c, runner as rn\n"
            "inv = json.load(open('contracts/stage_inventory_f190.json'))\n"
            "out = [f190.VERSION, f190.PREDECESSOR, c.Q1 == inv['Q1'], c.Q2 == inv['Q2'], c.LABEL, sorted(f190.NEW_CASE_IDS), f190.STOP_FILE,\n"
            "       set(f190.V190_STAGES) <= set(s.SOURCE_SUITE_STAGES), 'q2_v190_reference' in s.Q2_SUITES, 'q2_v181_audit' in s.Q2_SUITES,\n"
            "       f190.check_acceptance_contract.__doc__.split(':')[0]]\n"
            "for rnd in ('Q1', 'Q2', 'PERF', 'OFFLINE'):\n"
            "    try: f190.require_bound(rnd); out.append('ran')\n"
            "    except f190.Refused as e: out.append(e.reason)\n"
            "out += [f190.root_problem('E:\\\\q11', c.Q1), rn.local_manifest()]\nprint(json.dumps(out))\n")
    p = subprocess.run([sys.executable, "-B", "-c", code], cwd=runner, capture_output=True, text=True, timeout=300)
    assert p.returncode == 0, p.stderr[-2000:]
    o = json.loads(p.stdout.strip().splitlines()[-1])
    assert o[:11] == ["1.0.0-F190.0", "1.0.0-F181.0", True, True, "SX_F190", ["X190"], "STOP_F190", True, True, True, "SX-ACC-1.9.0-1"]
    assert o[11:15] == ["UNBOUND_PLACEHOLDER"] * 4 and o[15] is None and o[16] >= 170
    combined = (runner / "combined.py").read_text(encoding="utf-8")
    assert "f190.stage_loop(" in combined and "v1.9.0 candidate" in combined and not re.search(r"(?<!\w)f181\.", combined)
    for f in ("f181_rules.py", "f180_rules.py", "f171_rules.py", "f170_rules.py", "f170_proc.py", "f170_root.py"):
        src = next(ROOT / "tools" / d / f for d in ("fq181", "fq180", "fq171", "fq170") if (ROOT / "tools" / d / f).is_file())
        assert (runner / f).read_bytes() == src.read_bytes(), f                          # inherited modules unchanged
    assert not (runner / "BINDING_F181.json").exists() and (runner / "f181.py").is_file()
    sums = [ln.split("  ", 1) for ln in (runner / R.MANIFEST_ASSEMBLY).read_text(encoding="utf-8").splitlines()]
    assert sums and all(_sha(runner / n) == h for h, n in sums)


def test_F190_binding_layout_and_acceptance(runner, tmp_path):
    r = tmp_path / "q11"
    shutil.copytree(runner, r, ignore=shutil.ignore_patterns("__pycache__"))
    b = json.loads((r / "BINDING_F190.json").read_text(encoding="utf-8"))
    c, K = b["candidate"], b["acceptance_kit"]
    assert (b["runner"], b["binding_status"], c["version"]) == (R.VERSION, "UNBOUND", "1.9.0") and c["baseline_build_commit"].startswith("d0d2b185")
    assert [x[:7] for x in c["additional_ancestors"]] == ["e94dbf2", "ce06766", "3d2316f", "45b4b87", "dc386fb", "e23cff2", "3b4309b", "2d8f5fd", "241076d", "fa919a9"]
    assert {*R.SOURCE_PINS, *R.SOURCE_PINS_NEW} == set(c["source_pins"]) and b["v181_reference"] == R.V181_REFERENCE
    assert (K["contract"], K["new_cases"], K["expected_checks"]) == ("SX-ACC-1.9.0-1", ["X190"], 599)
    assert (b["ata"]["adapter"], b["runtime_inventory"]["rule"]) == ("0.14.0", "CANDIDATE_INVENTORY_1.9.0") and b["host_path"]["q1_root_limit"] == 6
    assert b["runtime_inventory"]["packages"] == R.ATA_REFERENCE["packages"] == R.V181_REFERENCE["runtime_inventory"]["packages"] + 1 == 169
    left = [x for x in re.findall(r"[\w./]*(?:f181|F181)[\w./]*", json.dumps({k: v for k, v in b.items() if k not in ("v181_reference", "revision_note", "predecessor_runner")}))
            if x not in ("contracts/acceptance_f181.json", "RUNNER_SHA256SUMS_F181.txt", "F181")]
    assert not left, left
    p = _bind(r, "coverage")
    assert p.returncode == 0 and "0 without an owning subcommand" in p.stdout, p.stdout[-800:]
    live = str(ROOT / "src/statexplore/acceptance/contract.py")
    if R.PENDING_WS190:
        p = _bind(r, "acceptance", "--contract", live)
        assert p.returncode == 1 and "not merged" in p.stdout
        _merged(r)
    p = _bind(r, "acceptance", "--contract", str(OLD_CONTRACT))
    assert p.returncode == 1 and "CONTRACT_MISMATCH" in p.stdout
    p = _bind(r, "acceptance", "--contract", live)
    assert p.returncode == 0, p.stdout + p.stderr
    assert json.loads((r / "contracts/acceptance_f190.json").read_text(encoding="utf-8"))["inventory"]["X190"] == R.X190_IDS
    p = _bind(r, "preflight")
    assert p.returncode == 1 and "RUNNER_SHA256SUMS_F190.txt missing" in p.stdout       # never clean before the final manifest
