"""v1.7.0 KIT: qualification runner 1.0.0-F170.0 (tools/fq170): F170 rules over the unchanged F163 .. F160 rules (v164_* /
v170_* stages, SX-ACC-1.7.0-1 = the SEALED SX-ACC-1.6.3-1 + S170, the successor ATA reference, PF pins unchanged and PF
v0.19.2 pending separately, perf / offline REQUIRED), the generated F170 developer tools = the token port of tools/fq163,
the WIRING of the v1.6.4 runner corrections into the assembled runner (FREEZE163-02 per-stage measured root rule in
combined.py; FREEZE163-03 runner.command = f170_proc.run_tree, f170.stage_loop with sealed attempts, seal_evidence), the
measured depth of the F170 assembly (flatter scratch level), both R addition libraries in the suite of record, the final
runner manifest and its clean preflight, the offline contract and its rehearsal, and PERF170-REV-1 (+ the optional v1.6.3
block, OWN-170-08).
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
FQ = ROOT / "tools" / "fq170"
FQ163 = ROOT / "tools" / "fq163"


def _isolation_module():
    spec = importlib.util.spec_from_file_location("_sx_runner_isolation", Path(__file__).resolve().with_name("runner_isolation.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_ISO = _isolation_module()
_DIRS = [ROOT / "tools" / d for d in ("fq170", "fq163", "fq162", "fq161", "fq160")]
_RESTORE = _ISO.prefer_source(ROOT / "tools", _DIRS)
import f170_rules as R  # noqa: E402
import port_f170 as P  # noqa: E402
import f170_root as FR  # noqa: E402

import f163_rules as R163  # noqa: E402  (the same module objects f170_rules re-exports)
import f162_rules as R162  # noqa: E402

_ISO.assert_source([R, P, FR, R163, R162], ROOT / "tools")


@pytest.fixture(scope="module", autouse=True)
def _put_back_preloaded_runner_modules():
    restore = _ISO.prefer_source(ROOT / "tools", _DIRS)
    yield
    restore()
    _RESTORE()


F151_ZIP = os.environ.get("SX_F151_RUNNER_ZIP", r"E:\sx_v160_work\in\References\StatExplore-1.5.1-Qualification-Runner.zip")
F163_OFFLINE = os.environ.get("SX_F163_OFFLINE_SEALED", r"E:\q3\contracts\offline_f163.json")
EVIDENCE_BINDING = ROOT / R.EVIDENCE_V163_BINDING
EVIDENCE_MANIFEST = ROOT / R.EVIDENCE_V163_MANIFEST
V163_CONTRACT_COPY = ROOT / "tests" / "fixtures" / "v170" / "contract_SX-ACC-1.6.3-1.py"     # byte copy of 45b4b87 (kit workstream)


def _sha(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def _inherited() -> dict:
    return json.loads((FQ / "inherited" / "acceptance_f163.json").read_text(encoding="utf-8"))


def _new(inh: dict) -> dict:
    """SX-ACC-1.7.0-1 in contract_from_module layout: the inherited contract + S170 (synthetic, independent of src)."""
    n = {k: copy.deepcopy(v) for k, v in inh.items() if k != "status"}
    n["contract"] = "SX-ACC-1.7.0-1"
    n["inventory"]["S170"] = list(R.S170_IDS)
    n["case_fixtures"]["S170"] = list(R.NEW_CASE_FIXTURES["S170"])
    n["fixtures"].update(R.NEW_FIXTURE_PINS)
    return n


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


# ---- stage rules ---------------------------------------------------------------------------------------------------
def test_F170_stage_rules_new_and_inherited_unchanged():
    assert R.suite_stage("tests/test_v164_aud163.py") == "v164_aud163" and R.suite_stage("tests/test_v164_runner.py") == "v164_runner"
    assert R.suite_stage("tests/test_v170_kit_fq170.py") == "v170_kit" and R.suite_stage("tests/test_v170_register.py") == "v170_register"
    assert R.suite_stage("tests/test_v170_cfa_oracle.py") == "v170_cfa" and R.suite_stage("tests/test_v170_oracle.py") == "v170_oracle"
    assert R.suite_stage("tests/test_v170_zzz.py") == "v170_other" and R.suite_stage("tests/test_v164_zzz.py") == "v164_other"
    assert R.suite_stage("tests/test_v163_kit_fq163.py") == "v163_kit" and R.suite_stage("tests/test_gui.py") is None
    files = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "tests").glob("test_*.py"))
    g = R.suite_groups(files)
    assert R.check_suite_files(g) == len(files)
    assert not g["v170_other"] and not g["v164_other"] and not g["v163_other"], (g["v170_other"], g["v164_other"])
    assert all(g[f"v164_{w}"] for w in R.WS164) and "tests/test_v164_runner.py" in g["v164_runner"]
    assert all(g[f"v170_{w}"] for w in R.WS170 if w not in R.PENDING_WS170), "a merged v170 stage is empty"
    assert set(R.PENDING_WS170) <= {"integ"}                                            # integrator sets () after the merge
    assert "tests/test_v170_kit_fq170.py" in g["v170_kit"] and "tests/test_v170_kit_owner_bundle.py" in g["v170_kit"]
    # F163 stages = the F163 rule's lists for the same tree without the v1.6.4 / v1.7.0 files (no inherited file moves; under
    # the F163 rule those files would have been round-robin suite_g files)
    old = [f for f in files if not f.startswith(("tests/test_v164_", "tests/test_v170_"))]
    assert {k: v for k, v in g.items() if not k.startswith(("v164_", "v170_"))} == R163.suite_groups(old)
    assert any(f.startswith("tests/test_v170_") for s in R163.SUITE_GROUPS for f in R163.suite_groups(files)[s])
    bad = copy.deepcopy(g); bad["suite_g1"].append(g["v170_kit"][0])
    with pytest.raises(R.Refused, match="ROSTER_DUPLICATE_ROW"):
        R.check_suite_files(bad)


def test_F170_identity_ancestry_pins_and_dispositions():
    assert (R.VERSION, R.PREDECESSOR, R.CANDIDATE_VERSION, R.SOURCE_ROOT) == ("1.0.0-F170.0", "1.0.0-F163.0", "1.7.0", "statexplore-1.7.0")
    assert R.ANCESTORS["v1.6.3"] == "45b4b87102fc18c200d890619e0be84f9ed775e1" and set(R163.ANCESTORS.items()) <= set(R.ANCESTORS.items())
    assert R.SOURCE_PINS == R163.SOURCE_PINS
    for rel, prefix in {**R.SOURCE_PINS, **R.SOURCE_PINS_NEW}.items():               # worker.R / locks pinned in this tree
        assert _sha(ROOT / rel).startswith(prefix), rel
    lock = json.loads((ROOT / "r/packages_v170_additions.lock.json").read_text(encoding="utf-8"))
    assert lock["packages"] == R.RUNTIME_ADDITION_V170
    assert all(v["status"] == "REQUIRED" for v in R.DISPOSITIONS.values())
    assert all("never DEFERRED" in v["basis"] and "owner" in v["basis"] and "v1.7.0" in v["basis"] for v in R.DISPOSITIONS.values())
    assert "OWN-170-08" in R.DISPOSITIONS["perf"]["basis"] and "perf_protocol_v170_rev1.json" in R.DISPOSITIONS["perf"]["basis"]
    A = R.ATA_REFERENCE
    assert (A["contract"], A["inherited_contract"], A["runtime_rule"]) == ("ATA-CONTRACT-1.11.0", "ATA-CONTRACT-1.10.0", "CANDIDATE_INVENTORY_1.7.0")
    assert A["inherited_configured_inventory"] == 471 and A["configured_inventory_min"] == 492 and A["packages"] == 163 and A["pilot_kit_dir"] == "StatExplore-1.7.0-ATA-Pilot-Kit"
    assert (R.PF0191_SHA256, R.PF130_V162_SHA256, R.PF130_V162_STATUS) == (R163.PF0191_SHA256, None, R163.PF130_V162_STATUS)
    assert R.PF019_SHA256 == R163.PF019_SHA256 and R.PF0192_PENDING["status"].startswith("PENDING")
    ids = R.PF0192_PENDING["item_ids"]
    assert len(ids) == len(set(ids)) and all(re.fullmatch(r"PF192-P\d\d", x) for x in ids)
    assert not set(ids) & set(R.NEW_FIXTURE_PINS) and not [s for s in R.Q1_NEW_F170 + R.Q2_NEW_F170 if "pf" in s]
    assert R.ARCHIVES["portable"] == "StatExplore-1.7.0-portable.zip" and R.ARCHIVES["source"] == "statexplore-1.7.0-source.zip"
    assert R.Q2_SUITES == {**R163.Q2_SUITES, "q2_v164_aud163": ("aud163",), "q2_v170_oracle": ("oracle", "cfa_oracle")}
    assert R.Q1_NEW_F170 == R.V164_STAGES + R.V170_STAGES and R.Q2_NEW_F170 == ["q2_v164_aud163", "q2_v170_oracle"]


def test_F170_v163_reference_is_the_sealed_v163_binding():
    assert _sha(EVIDENCE_BINDING) == R.V163_REFERENCE["binding_sha256"]
    b = json.loads(EVIDENCE_BINDING.read_text(encoding="utf-8"))
    V = R.V163_REFERENCE
    assert b["runner"] == V["runner"] and b["candidate"]["build_commit"] == V["build_commit"] == R.ANCESTORS["v1.6.3"]
    assert (b["inputs"]["portable"]["sha256"], b["inputs"]["source"]["sha256"], b["inputs"]["acceptance_fixtures"]["sha256"],
            b["inputs"]["ata"]["sha256"]) == (V["portable_sha256"], V["source_sha256"], V["kit_sha256"], V["ata_kit_sha256"])
    assert b["contract_files"]["contracts/acceptance_f163.json"] == V["acceptance_contract_sha256"] == R.INHERITED_ACCEPTANCE_SHA256
    assert b["offline"]["contract_sha256"] == b["contract_files"]["contracts/offline_f163.json"] == V["offline_contract_sha256"]
    assert {k: b["ata"][k] for k in ("adapter", "contract", "runtime_rule", "configured_testcases", "configured_subtests")} == V["ata"]
    assert {k: b["runtime_inventory"][k] for k in ("rule", "files", "packages")} == V["runtime_inventory"]
    assert b["acceptance_kit"]["checks"] == 509 and b["acceptance_kit"]["measurements"] == 12


# ---- acceptance rule ---------------------------------------------------------------------------------------------------
def test_F170_inherited_contract_is_the_sealed_v163_contract():
    p = FQ / "inherited" / "acceptance_f163.json"
    assert _sha(p) == R.INHERITED_ACCEPTANCE_SHA256 == "542fddbe28a6365246f0f48d0269ac92d892df010c9abafd32ea07fe4db8d719"
    listed = dict(ln.split("  ", 1)[::-1] for ln in EVIDENCE_MANIFEST.read_text(encoding="utf-8").splitlines() if ln.strip())
    assert listed["contracts/acceptance_f163.json"] == _sha(p)                          # in the committed v1.6.3 evidence manifest
    inh = _inherited()
    assert inh["status"] == "BOUND" and inh["contract"] == "SX-ACC-1.6.3-1"
    assert sum(map(len, inh["inventory"].values())) == 509 and sum(map(len, inh["measurements"].values())) == 12
    assert inh["inventory"]["X163"] == R.X163_IDS and inh["inventory"]["X162"] == R.X162_IDS
    assert {n: inh["fixtures"][n] for n in R.SANITIZED_PINS} == R.SANITIZED_PINS
    # the inherited F163 rule accepts the sealed contract over its own inherited one (the chain is intact)
    f162 = json.loads((FQ163 / "inherited" / "acceptance_f162.json").read_text(encoding="utf-8"))
    assert R163.check_acceptance_contract({k: v for k, v in inh.items() if k != "status"}, f162)["checks"] == 509
    if V163_CONTRACT_COPY.is_file():                                                   # regeneration from the 45b4b87 contract.py copy
        new = R.contract_from_module(_load(V163_CONTRACT_COPY, "sx_contract_45b"))
        cf = new.pop("case_fixtures"); new.pop("case_order", None)
        regen = (json.dumps({"status": "BOUND", **new, "case_fixtures": cf}, indent=1, sort_keys=True) + "\n").encode("utf-8")
        assert regen == p.read_bytes()


def test_F170_acceptance_rule_positive_and_red(monkeypatch):
    inh = _inherited()
    n_new = len(R.S170_IDS)
    assert n_new > 0, "f170_rules.S170_IDS must be predeclared (the kit case ids)"
    assert R.check_acceptance_contract(_new(inh), inh) == {"checks": 509 + n_new, "measurements": 12, "inherited_checks": 509, "new": {"S170": n_new}}
    S = list(R.S170_IDS)
    reds = []
    n = _new(inh); n["inventory"]["X163"][0] = "X163.changed"; reds.append(n)                     # inherited id changed
    n = _new(inh); n["inventory"]["S170"] = S[:-1]; reds.append(n)                                 # S170 id missing
    if len(S) > 1:
        n = _new(inh); n["inventory"]["S170"] = S[1:] + S[:1]; reds.append(n)                      # S170 order
    n = _new(inh); n["measurements"]["S170"] = ["S170.t_s"]; reds.append(n)                        # S170 measurement
    n = _new(inh); n["inventory"]["Y170"] = ["Y170.a"]; reds.append(n)                             # another new case
    n = _new(inh); n["fixtures"]["StatExplore_Test48D_GEE.csv"] = "0" * 64; reds.append(n)          # inherited fixture pin changed
    n = _new(inh); n["fixtures"]["S170_extra.csv"] = "0" * 64; reds.append(n)                      # an undeclared new fixture pin
    n = _new(inh); n["case_fixtures"]["S170"] = list(n["case_fixtures"]["S170"]) + ["StatExplore_Test48D_GEE.csv"]; reds.append(n)
    n = _new(inh); n["measurements"]["60"] = []; reds.append(n)                                    # inherited measurement gone
    n = _new(inh); n["contract"] = "SX-ACC-1.6.3-1"; reds.append(n)                                 # contract id
    n = _new(inh); del n["inventory"]["X163"]; reds.append(n)                                      # inherited X163 dropped
    for bad in reds:
        with pytest.raises(R.Refused, match="CONTRACT_MISMATCH"):
            R.check_acceptance_contract(bad, inh)
    with pytest.raises(R.Refused, match="CONTRACT_MISMATCH"):
        R.check_acceptance_contract(_new(inh), {**inh, "contract": "SX-ACC-1.6.2-1"})
    monkeypatch.setitem(R.NEW_CASE_IDS, "S170", [])                                    # ids not predeclared: refused
    with pytest.raises(R.Refused, match="UNBOUND_PLACEHOLDER"):
        R.check_acceptance_contract(_new(inh), inh)


def test_F170_acceptance_rule_against_the_kit_case_and_contract():
    """S170_IDS = the kit case's own ids (cases_v170.CHECK_IDS) and the live SX-ACC-1.7.0-1 contract.py satisfies the rule."""
    from statexplore.acceptance import cases_v170
    C = _load(ROOT / "tests" / "fixtures" / "v171" / "contract_SX-ACC-1.7.0-1.py", "sx_contract_170")   # v1.7.1 successor: the live contract is SX-ACC-1.7.1-1
    assert {"S170": list(cases_v170.CHECK_IDS["S170"])} == {"S170": R.S170_IDS} == {k: list(v) for k, v in R.NEW_CASE_IDS.items()}
    assert C.CONTRACT_VERSION == "SX-ACC-1.7.0-1"
    res = R.check_acceptance_contract(R.contract_from_module(C), _inherited())
    assert (res["checks"], res["measurements"]) == (509 + len(R.S170_IDS), 12)


# ---- generated tools = port of tools/fq163 ---------------------------------------------------------------------------------
def test_F170_tools_are_exactly_the_port_of_fq163():
    assert P.check() == [], "run: python tools/fq170/port_f170.py --write, then review the diff"
    for dst in P.TOOL_FILES.values():
        head = (FQ / dst).read_text(encoding="utf-8").splitlines()[:30]
        assert sum("GENERATED by tools/fq170/port_f170.py" in ln for ln in head) == 1, dst
        assert not any("GENERATED by tools/fq163/port_f163.py from tools/fq162" in ln for ln in head), dst
    bind = (FQ / "bind_f170.py").read_text(encoding="utf-8")
    assert "import f170_rules as R" in bind and "BINDING_F170.json" in bind and "RUNNER_SHA256SUMS_F170.txt" in bind
    assert "'the inherited sealed SX-ACC-1.6.3-1 contract file changed'" in bind and "is not an F170 binding'" in bind
    assert "getattr(RT, 'INVENTORY_BOUND_' + tag, None) is True" in bind and "INVENTORY_BOUND_160" not in bind
    for dst in P.TOOL_FILES.values():       # no F163 runtime name left in a generated tool (history mentions are allowed)
        t = re.sub(r"(?m)^(#|rem) GENERATED by tools/fq170/port_f170\.py .*$", "", (FQ / dst).read_text(encoding="utf-8"))
        for allowed in ("F163: + q2_v163_aud162", "'v163_'", "v163_other", "PENDING_WS163"):
            t = t.replace(allowed, "")
        assert "f163" not in t and "_F163" not in t and "SX163" not in t and "1.0.0-F163" not in t, (dst, re.findall(r".{30}(?:f163|_F163|SX163).{20}", t)[:3])
    off = (FQ / "f170_offline.py").read_text(encoding="utf-8")
    assert "PREFIX = 'SX170-OFFLINE-'" in off and "offline_f170.json" in off and "SX170_Offline_Firewall.ps1" in off
    ps1 = (FQ / "offline" / "SX170_Offline_Firewall.ps1").read_text(encoding="utf-8")
    assert '$RulePrefixRoot = "SX170-OFFLINE-"' in ps1 and '$StageVersion = "1.0.0-F170.0"' in ps1
    rf = (FQ / "roster_freeze_f170.py").read_text(encoding="utf-8")
    assert "'v164_', 'v170_'" in rf and "R.PENDING_WS170" in rf and "'v170_other'" in rf
    import port_f163
    assert port_f163.check() == []                                                     # the inherited sources are the checked F163 port


# ---- FREEZE163-02 successor: the per-stage measured root rule -----------------------------------------------------------
def test_F170_root_rule_per_stage_measured_depths_and_boundaries():
    assert R.STAGE_DEPTH["v163_kit"] == FR.STAGE_DEPTH["v163_kit"] == 249
    # every nested-runner stage, measured (ev/kit/depth/measure_assembly.json): F160 179, F161 194, F162 209, F163 224, F170 227
    assert {s: R.STAGE_DEPTH[s] for s in ("v160_kit", "v161_kit", "v162_kit")} == {
        "v160_kit": FR.stage_depth_of("Q1", "v160_kit", "fq160b0", 179), "v161_kit": FR.stage_depth_of("Q1", "v161_kit", "fq1610", 194),
        "v162_kit": FR.stage_depth_of("Q1", "v162_kit", "fq1620", 209)}
    assert set(R.STAGE_DEPTH) == {"v160_kit", "v161_kit", "v162_kit", "v163_kit", "v164_runner", "v170_kit"}
    nested = sorted(R.suite_stage(p.relative_to(ROOT).as_posix()) for p in (ROOT / "tests").glob("test_*.py")
                    if not p.name.startswith(("test_v171_", "test_v180_", "test_v181_", "test_v190_"))      # v1.7.1 / v1.8.0 / v1.8.1 / v1.9.0 successors: those files are F171 / F180 / F181 / F190 stages
                    if re.search(r"mk_runner|measure_assembly", p.read_text(encoding="utf-8", errors="replace")))
    assert set(nested) <= set(R.STAGE_DEPTH) | {None}, nested                         # every test that assembles a runner has a depth
    assert R.STAGE_DEPTH["v164_runner"] == FR.stage_depth_of("Q1", "v164_runner", "m0", 224) == 248
    assert R.STAGE_DEPTH["v170_kit"] == FR.stage_depth_of("Q1", "v170_kit", "fq1700", 227) == 252
    q1 = list(R.SOURCE_STAGES)
    assert R.root_limit(q1) == (6, "v170_kit") and R.root_limit(R.Q2_NEW_F170 + ["frozen_acceptance"]) == (20, None)
    assert R.root_limit(("PERF", "PERFNEW", "OFFLINE")) == (20, None)                  # the owner rounds keep the general rule
    assert R.root_problem("E:\\abc", q1) is None and len(R.TARGET_ROOT) <= 6 and R.root_problem(R.TARGET_ROOT, q1) is None
    p = R.root_problem("E:\\abcd", q1)                                                  # 7 characters: 1 too many
    assert "stage v170_kit creates paths of 260 characters" in p and "at most 6 characters" in p
    assert R.root_problem("E:\\" + "x" * 17, ["q2_v170_oracle", "suite_g1"]) is None    # 20 characters, no deep stage
    assert "general rule" in R.root_problem("E:\\" + "x" * 18, ["suite_g1"])
    # red control (the v1.6.3 defect class): the inherited F163 rule accepts a 10-character root whose v170_kit stage would
    # reach 263 characters; the F170 rule refuses it
    assert R163.root_length_problem("E:\\sx170fq") is None
    assert "stage v163_kit creates paths of 260 characters" in R.root_length_problem("E:\\sx170fq")
    assert "stage v170_kit creates paths of 263 characters" in R.root_problem("E:\\sx170fq", ["v170_kit", "suite_g1"])


def test_F170_measured_assembly_depth_is_the_declared_depth(tmp_path_factory):
    """measure, don't project: the F170 assembly (scratch level `_a`) measured with f170_root.measure_assembly in a fixture
    folder of the v170_kit stage's shape; the declared STAGE_DEPTH['v170_kit'] equals the stage prefix + the measured depth."""
    if not Path(F151_ZIP).is_file():
        pytest.skip("declared skip: SX_F151_RUNNER_ZIP (published v1.5.1 runner) not available")
    out = tmp_path_factory.mktemp("fq170")
    m = FR.measure_assembly(FQ, "mk_runner_f170", F151_ZIP, out)
    assert m["rc"] == 0 and m["rel"].startswith("_a\\_f162_assembly\\"), m
    assert FR.stage_depth_of("Q1", "v170_kit", "fq1700", m["rel_len"]) == R.STAGE_DEPTH["v170_kit"], m
    assert m["rel_len"] == 227 and m["rel_len"] + 15 - 3 == 239                         # vs the projected `_f163_assembly` level


# ---- suite of record: both R addition libraries ---------------------------------------------------------------------------
def test_F170_suite_of_record_passes_both_addition_libraries(tmp_path):
    import mk_suite_of_record_f170 as S170
    import mk_suite_of_record_f163 as S163
    app, work = tmp_path / "StatExplore", tmp_path / "w"
    a, b = r"E:\lib\library_v160", r"E:\lib\library_v170"
    lines = S170.runtime_lines(app, work, [a, b])
    assert f'set "STATEXPLORE_R_LIB_EXTRA={a};{b}"' in lines and sum("STATEXPLORE_R_LIB_EXTRA" in x for x in lines) == 1
    for bad in ([a], [a, a], [], None, [a, b, r"E:\lib\third"], [a + ";" + b]):
        with pytest.raises(R.Refused, match="BINDING_MALFORMED"):
            S170.runtime_lines(app, work, bad)
    # red control: the F163 script takes one --extra-lib, and STATEXPLORE_R_LIB_EXTRA then REPLACES both addition libraries
    old = [x for x in S163.runtime_lines(app, work, Path(a)) if "STATEXPLORE_R_LIB_EXTRA" in x]
    assert old == [f'set "STATEXPLORE_R_LIB_EXTRA={a}"'] and b not in old[0]
    from statexplore.rbridge import locate
    os.environ["STATEXPLORE_R_LIB_EXTRA"] = f"{a}{os.pathsep}{b}"
    try:
        assert [str(p) for p in locate.r_library_extras()] == [a, b]                     # the application reads both, in order
    finally:
        os.environ.pop("STATEXPLORE_R_LIB_EXTRA")
    bat = S170.render_bat(tmp_path / "src", work, "python.exe", {"suite_g1": []}, None, app, [a, b])
    assert f'set "STATEXPLORE_R_LIB_EXTRA={a};{b}"' in bat and "v1.7.0 suite of record (runner 1.0.0-F170.0)" in bat


def test_F170_bind_pf0191_pinned_and_pf130_placeholder_blocked(tmp_path):
    import bind_f170 as BF

    junk = tmp_path / "StatExplore_Permanent_Fixtures_v0.19.1.zip"; junk.write_bytes(b"x")
    b = {"inputs": {"pf0191": {"name": junk.name, "sha256": "@@UNBOUND: hashes --pf0191"},
                    "pf130_v162": {"name": None, "sha256": None, "status": R.PF130_V162_STATUS}}}
    none = dict(source=None, portable=None, kit=None, ata=None, pf018=None, pf019=None, pf0191=None, pf130_v162=None)
    with pytest.raises(R.Refused, match="ARCHIVE_HASH_MISMATCH"):
        BF.cmd_hashes(b, argparse.Namespace(**{**none, "pf0191": junk}))
    with pytest.raises(R.Refused, match="UNBOUND_PLACEHOLDER"):
        BF.cmd_hashes(b, argparse.Namespace(**{**none, "pf130_v162": junk}))
    assert b["inputs"]["pf130_v162"]["sha256"] is None and b["inputs"]["pf0191"]["sha256"].startswith("@@UNBOUND")


def test_F170_groups_contracts_q2_selections(tmp_path):
    import bind_f170 as BF

    src = tmp_path / "src"; (src / "tests").mkdir(parents=True)
    col = {st: {"exit": 0, "selected": [], "canonical": [], "excluded_real_data": [], "files": {}} for st in R.SOURCE_STAGES}
    for f, st in (("tests/test_alpha.py", "suite_g1"), ("tests/test_v163_aud162.py", "v163_aud162"), ("tests/test_v164_aud163.py", "v164_aud163"),
                  ("tests/test_v164_runner.py", "v164_runner"), ("tests/test_v170_oracle.py", "v170_oracle"),
                  ("tests/test_v170_cfa_oracle.py", "v170_cfa"), ("tests/test_v170_cfa_routes.py", "v170_cfa"), ("tests/test_v170_kit.py", "v170_kit")):
        (src / f).write_text("def test_a():\n    pass\n")
        col[st]["files"][f] = R.sha(src / f); col[st]["canonical"].append(f + "::test_a"); col[st]["selected"].append(f + "::test_a")
    decl = tmp_path / "decl.json"
    decl.write_text(json.dumps({"version": "F160-SKIPS/1", "skips": []}))
    groups, suites, total, skips = BF.groups_contracts(col, R.load_declared(decl), src)
    assert total == 8 and skips == 0
    assert suites["suites"]["q2_v164_aud163"]["synthetic_canonical"] == ["tests/test_v164_aud163.py::test_a"]
    assert sorted(suites["suites"]["q2_v170_oracle"]["synthetic_canonical"]) == ["tests/test_v170_cfa_oracle.py::test_a", "tests/test_v170_oracle.py::test_a"]
    assert suites["suites"]["q2_v163_aud162"]["synthetic_canonical"] == ["tests/test_v163_aud162.py::test_a"]
    assert suites["suites"]["v170_cfa"]["tests"] == 2 and suites["suites"]["v164_runner"]["tests"] == 1


def test_F170_stage_inventory_q1_q2():
    import mk_runner_f163 as MR163
    import mk_runner_f170 as MR

    inv, inv163 = MR.stage_inventory(), MR163.stage_inventory()
    assert inv["Q1"] == inv163["Q1"] + R.V164_STAGES + R.V170_STAGES and inv["Q2"] == inv163["Q2"] + ["q2_v164_aud163", "q2_v170_oracle"]
    assert {k: v for k, v in inv["stages"].items() if k in inv163["stages"] and k not in MR.REBOUND_F170} == \
           {k: v for k, v in inv163["stages"].items() if k not in MR.REBOUND_F170}
    assert inv["summary"]["Q1_new_over_F163"] == 14 and inv["summary"]["Q2_new_over_F163"] == 2
    assert len(inv["Q1"]) == len(set(inv["Q1"])) == 91 and len(inv["Q2"]) == len(set(inv["Q2"])) == 45
    assert all(v["status"] == "REQUIRED" for v in inv["separate_rounds"].values())
    assert "S170" in inv["stages"]["frozen_acceptance"]["change"] and "ATA-CONTRACT-1.11.0" in inv["stages"]["ata"]["change"]
    assert "492" in inv["stages"]["ata_configured"]["change"] and "471" in inv["stages"]["ata_configured"]["change"] and "PERF170-REV-1" in inv["separate_rounds"]["PERF"]["protocol"]
    assert inv["host_path"]["root_limit"] == 6 and inv["host_path"]["set_by"] == "v170_kit"
    assert "measured depth 252" in inv["stages"]["v170_kit"]["what"] and "measured depth 248" in inv["stages"]["v164_runner"]["what"]


def test_F170_manifest_rules_on_a_synthetic_folder(tmp_path):
    d = tmp_path / "r"
    for rel, data in (("a.py", "1"), ("contracts/offline_f170.json", "{}"), ("BINDING_F170.json", "{}"), ("Q1/x/out.txt", "run"),
                      ("Results/SX.zip", "z"), ("OfflineRuns/Session_x/s.json", "o"), ("sub/__pycache__/a.pyc", "c"),
                      ("RUNNER_SHA256SUMS_F163.txt", "history")):
        (d / rel).parent.mkdir(parents=True, exist_ok=True); (d / rel).write_text(data)
    assert R.manifest_rows(d) == ["BINDING_F170.json", "RUNNER_SHA256SUMS_F163.txt", "a.py", "contracts/offline_f170.json"]
    assert R.manifest_problems(d) == [f"{R.MANIFEST_FINAL} missing (run bind_f170.py manifest after binding / sealing)"]
    (d / R.MANIFEST_FINAL).write_text(R.manifest_text(d), encoding="utf-8")
    assert R.manifest_problems(d) == []
    (d / "STOP_F170").write_text("x")                                                  # a leftover operator stop file is reported
    assert R.manifest_problems(d) == ["present but unlisted: STOP_F170"]


# ---- offline contract / rehearsal --------------------------------------------------------------------------------------------
def test_F170_offline_contract_generated_placeholders_and_kit_cases():
    import f170_offline as O
    import mk_offline_f170 as MOF

    c = json.loads((FQ / "contracts" / "offline_f170.json").read_text(encoding="utf-8"))
    assert c["contract"] == "offline_f170" and c["version"] == R.VERSION and c["rule_prefix"] == O.PREFIX == "SX170-OFFLINE-"
    assert c["status"] == "PREDECLARED_UNBOUND"
    holes = O.unbound_paths({k: v for k, v in c.items() if not k.startswith("reference_")})
    assert sorted(holes) == sorted(["candidate.version", "candidate.build", "candidate.exe_sha256", "candidate.portable_zip_sha256",
                                    "candidate.acceptance_fixtures_zip_sha256", "ps1_sha256", "programs", "kit.id", "kit.kit_dir"])
    assert O.kit_cases(c)[-4:] == ["X161", "X162", "X163", "S170"] and c["kit"]["v160_cases"]["sem_cfa"] == "S170"
    src = json.loads((FQ163 / "contracts" / "offline_f163.json").read_text(encoding="utf-8"))
    assert {k: v for k, v in c["kit"]["v160_cases"].items() if k != "sem_cfa"} == src["kit"]["v160_cases"]
    for k in ("probe", "state_record", "monitor", "gui_launch_observe_s", "timeouts_s", "workload_steps", "elevation", "known_limitation",
              "rule_scope", "programs_rule"):
        assert c[k] == src[k], k                                                          # the method is unchanged
    assert {k for k in c} - {k for k in src} == {"reference_programs_v163", "reference_programs_v163_note"}
    assert c["pass_rule"] == src["pass_rule"].replace("f163_offline", "f170_offline").replace("SX163", "SX170")
    if Path(F163_OFFLINE).is_file():
        assert MOF.main(["--check", F163_OFFLINE]) == 0                                    # = its regeneration from the sealed v1.6.3 contract
        assert c["reference_programs_v163"] == json.loads(Path(F163_OFFLINE).read_text(encoding="utf-8"))["programs"]


def test_F170_offline_rehearsal_contract(tmp_path):
    import f170_offline as O
    import mk_offline_rehearsal_f170 as MO

    junk = tmp_path / "x.json"; junk.write_text("{}")
    with pytest.raises(SystemExit, match="ARCHIVE_HASH_MISMATCH"):
        MO.build(junk)
    assert MO.SEALED_F163_OFFLINE_SHA256 == R.V163_REFERENCE["offline_contract_sha256"]
    if not Path(F163_OFFLINE).is_file():
        pytest.skip("declared skip: SX_F163_OFFLINE_SEALED (the sealed v1.6.3 offline contract, private runner) not available")
    c = MO.build(Path(F163_OFFLINE))
    O.require_bound(c)
    assert c["status"] == "REHEARSAL" and c["candidate"]["portable_zip_sha256"] == R.V163_REFERENCE["portable_sha256"]
    assert c["ps1_sha256"] == _sha(FQ / "offline" / "SX170_Offline_Firewall.ps1") and "S170" not in O.kit_cases(c) and "X163" in O.kit_cases(c)
    assert c["kit"]["id"] == "SX-ACC-1.6.3-1"
    assert not O.workload_problems({"ok": True, "steps": {s: {"ok": True} for s in c["workload_steps"]} | {"kit_subset": {"ok": True, "requested": O.kit_cases(c)}}}, c)


# ---- performance protocol (OWN-170-08) ------------------------------------------------------------------------------------
def test_F170_perf_protocol_is_perf163_rev1_with_target_v170_and_optional_v163():
    import mk_perf_protocol_f170 as MP
    assert MP.main(["--check"]) == 0
    rev = json.loads((ROOT / "tools" / "perf_protocol_v170_rev1.json").read_text(encoding="utf-8"))
    r163 = json.loads((ROOT / "tools" / "perf_protocol_v163_rev1.json").read_text(encoding="utf-8"))
    assert rev["id"] == "PERF170-REV-1" and rev["committed_before_any_candidate_measurement"] is True and "OWN-170-08" in rev["decision"]
    assert rev["basis"]["PERF163-REV-1"]["sha256"] == _sha(ROOT / "tools" / "perf_protocol_v163_rev1.json")
    m, m2 = rev["matched"], r163["matched"]
    assert {k: v for k, v in m.items() if k not in ("artifacts", "candidate")} == {k: v for k, v in m2.items() if k not in ("artifacts", "candidate")}
    assert m["artifacts"] == ["v140", "v150", "v151", "v170"] and m["candidate"] == "v170" and m["primary"] == "v151"
    for lab in ("v140", "v150", "v151"):                     # required baselines RETAINED (identities unchanged)
        assert rev["baselines_verified"][lab] == r163["baselines_verified"][lab]
    assert not re.search(r"[A-Za-z]:[\\/]", json.dumps(rev).replace("\\\\", "\\"))
    nw, nw2 = rev["new_workloads"], r163["new_workloads"]
    assert nw["timed"]["ids"] == nw2["timed"]["ids"] and nw["smoke_only"] == nw2["smoke_only"]
    assert rev["gate_rule"] == r163["gate_rule"] and "@@BUILD" in rev["candidate_artifact"]["portable_zip_sha256"]
    for rel, pre in (("tools/sx_bench_frozen.py", "c9e78a78"), ("tools/perf_newwl_v160.py", "2c68f9b7"), ("tools/perf_block.bat", "ff1e8a77"),
                     ("tools/perf_new_block.bat", "7e2c107a")):                        # harness unchanged
        assert _sha(ROOT / rel).startswith(pre), rel
    conf = {c["id"]: c for c in rev["pending_owner_confirmations"]}
    assert set(conf) == {"PERF170-C1", "PERF170-C2"} and all("PENDING OWNER CONFIRMATION" in c["status"] for c in conf.values())
    o = rev["optional_historical_block"]
    assert o["baseline"].startswith("v1.6.3") and "owner confirmation" in o["switch_rule"] and "OPTIONAL" in o["status"]
    assert o["artifacts"]["v163"]["portable_zip_sha256"] == R.V163_REFERENCE["portable_sha256"]
    assert o["artifacts"]["v163"]["kit_zip_sha256"] == R.V163_REFERENCE["kit_sha256"]
    opt = json.loads((ROOT / "tools" / "perf_protocol_v170_rev1_opt_v163.json").read_text(encoding="utf-8"))
    assert opt["matched"]["artifacts"] == ["v163", "v170"] and opt["matched"]["primary"] == "v163" and opt["matched"]["candidate"] == "v170"
    assert o["artifacts"] == opt["artifacts"] and "never" in opt["rule"]
    t = rev["attended_timing_v170"]
    lo, hi = (round(sum(w["estimate_h"][i] for w in t["windows"]), 1) for i in (0, 1))
    assert [lo, hi] == t["required_total_h"] and t["required_windows"] == 6


def test_F170_perf_protocol_accepted_by_the_harness():
    sys.path.insert(0, str(ROOT / "tools"))
    import sx_bench_frozen as H

    for f, labels, cand, prim, rpb in (("perf_protocol_v170_rev1.json", ["v140", "v150", "v151", "v170"], "v170", "v151", 7),
                                       ("perf_protocol_v170_rev1_opt_v163.json", ["v163", "v170"], "v170", "v163", 10)):
        a = argparse.Namespace(protocol_revision=str(ROOT / "tools" / f), candidate=cand, warmup=2, reps=20, reps_per_block=rpb,
                               seed=20261214, max_attempts=30)
        assert H.check_protocol_revision(a, labels, prim)["id"].startswith("PERF170-REV-1")
        a.candidate = "v163"
        with pytest.raises(SystemExit, match="PROTOCOL_REVISION"):
            H.check_protocol_revision(a, labels, prim)


# ---- assembled runner --------------------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def runner(tmp_path_factory):
    """The assembled F170 runner, assembled in a fresh interpreter from the explicit source path (FREEZE162-05)."""
    if not Path(F151_ZIP).is_file():
        pytest.skip("declared skip: SX_F151_RUNNER_ZIP (published v1.5.1 runner) not available")
    out = tmp_path_factory.mktemp("fq170")
    folder, _info = _ISO.assemble(FQ, "mk_runner_f170", F151_ZIP, out)
    return folder


def _py(runner, code, timeout=300):
    return subprocess.run([sys.executable, "-B", "-c", code], cwd=runner, capture_output=True, text=True, timeout=timeout)


def _bind(runner, *args):
    return subprocess.run([sys.executable, "-B", "bind_f170.py", *args], cwd=runner, capture_output=True, text=True, timeout=300)


def test_F170_runner_assembly_modules_are_the_source_tools(runner):
    info = json.loads((runner.parent / "assembly_modules.json").read_text(encoding="utf-8"))
    # tests/runner_isolation.py (unchanged) records the modules with its F15x / F16x prefixes; mk_runner_f170 / port_f170 are
    # covered by its mk_runner_f1 / port_f1 prefixes, and every recorded module must resolve under tools/
    for name, folder in (("mk_runner_f170", FQ), ("port_f170", FQ), ("f163_rules", FQ163), ("mk_runner_f163", FQ163),
                         ("port_f163", FQ163), ("f162_rules", ROOT / "tools" / "fq162")):
        assert Path(info["modules"][name]) == (folder / f"{name}.py").resolve(), (name, info["modules"].get(name))


def test_F170_runner_modules_wiring_stage_lists_and_refusals(runner):
    code = ("import sys, json, copy; sys.path.insert(0, '.'); import f170, f170_stages as s, combined as c, runner as rn, f170_proc\n"
            "inv = json.load(open('contracts/stage_inventory_f170.json'))\n"
            "out = [f170.VERSION, f170.PREDECESSOR, c.Q1 == inv['Q1'], c.Q2 == inv['Q2'], c.LABEL, sorted(f170.NEW_CASE_IDS),\n"
            "       f170.INHERITED_CONTRACT_FILE, set(f170.V170_STAGES) <= set(s.SOURCE_SUITE_STAGES),\n"
            "       set(f170.V164_STAGES) <= set(s.SOURCE_SUITE_STAGES), 'q2_v164_aud163' in s.Q2_SUITES, 'q2_v170_oracle' in s.Q2_SUITES]\n"
            "for rnd in ('Q1', 'Q2', 'PERF', 'OFFLINE'):\n"
            "    try: f170.require_bound(rnd); out.append('ran')\n"
            "    except f170.Refused as e: out.append(e.reason)\n"
            "b = copy.deepcopy(f170.B); b['offline']['disposition'] = {'status': 'DEFERRED_OWNER_APPROVED'}\n"
            "try: f170.offline_deferred(b); out.append('deferred-accepted')\n"
            "except f170.Refused as e: out.append(e.reason)\n"
            "out.append(f170.root_problem('E:\\\\q7', c.Q1)); out.append(f170.root_problem('E:\\\\sx170fq', c.Q1))\n"
            "out.append(f170.root_problem('E:\\\\sx170fq', c.Q2))\n"
            "out.append(rn.local_manifest())\n"
            "out.append('f170_proc.run_tree' in rn.command.__doc__ and rn._command_f151.__doc__.startswith('Track only'))\n"
            "out.append(f170.check_acceptance_contract.__doc__.split(':')[0])\n"
            "out.append(sorted(f170.pins()['inputs']))\n"
            "print(json.dumps(out))\n")
    p = _py(runner, code)
    assert p.returncode == 0, p.stderr[-2000:]
    o = json.loads(p.stdout.strip().splitlines()[-1])
    assert o[:11] == ["1.0.0-F170.0", "1.0.0-F163.0", True, True, "SX_F170", ["S170"], "contracts/acceptance_f163.json", True, True, True, True]
    assert o[11:15] == ["UNBOUND_PLACEHOLDER"] * 4 and o[15] == "BINDING_MALFORMED"
    assert o[16] is None and "stage v163_kit" in o[17] and o[18] is None                # Q1 root rule per stage; Q2 keeps 20
    assert o[19] >= 170 and o[20] is True and o[21] == "SX-ACC-1.7.0-1"
    assert "pf130_v162" not in o[22] and "pf0191" in o[22]
    combined = (runner / "combined.py").read_text(encoding="utf-8")
    assert "f170.root_problem(ROOT,a.only or planned)" in combined and "root_length_problem(ROOT)" not in combined
    assert "f170.stage_loop(selected,s,e,save,dispatch,a.retry_blocked,r.live_stat_processes)" in combined
    assert "f170.seal_round(e,z)" in combined and "r.package_evidence(e,z)" not in combined and "v1.7.0 CFA/SEM candidate" in combined
    assert "retry_'+uuid.uuid4()" not in combined                                         # the overwriting resume loop is gone
    for f in ("f170_root.py", "f170_proc.py", "f170_rules.py"):
        assert (runner / f).read_bytes() == (FQ / f).read_bytes(), f                    # the successor modules unchanged
    for f in ("f163.py", "f162.py", "f163_rules.py", "bind_f163.py", "binding_F163.diff", "binding_F170.diff",
              "RUNNER_SHA256SUMS_F163_ASSEMBLY.txt", "SHA256SUMS_F163.txt", "contracts/acceptance_f163.json", "contracts/offline_f170.json"):
        assert (runner / f).is_file(), f
    assert not (runner / "BINDING_F163.json").exists() and _sha(runner / "contracts/acceptance_f163.json") == R.INHERITED_ACCEPTANCE_SHA256
    sums = [ln.split("  ", 1) for ln in (runner / R.MANIFEST_ASSEMBLY).read_text(encoding="utf-8").splitlines()]
    assert sums and all(_sha(runner / n) == h for h, n in sums)


_LOOP = r'''
import sys, json, os, threading, time, subprocess
sys.path.insert(0, '.')
import f170, runner as rn, f170_proc as P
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
stop = Path(f170.ROOT) / f170.STOP_FILE
def trigger():
    while not pidf.exists(): time.sleep(0.1)
    time.sleep(0.5); stop.write_text('x')
threading.Thread(target=trigger, daemon=True).start()
out = {}
f170.stage_loop(['st', 'later'], s, e, save, dispatch, False)
kids = [int(x) for x in pidf.read_text().split()]
time.sleep(0.5)
out['first'] = {k: s['stages']['st'].get(k) for k in ('status', 'interrupted', 'evidence', 'attempt_sums_sha256')}
out['later_started'] = 'later' in s['stages']; out['operator_stop'] = bool(s.get('operator_stop'))
out['kids_dead'] = not any(P.pid_alive(k) for k in kids)
try:
    f170.stage_loop(['st'], s, e, save, dispatch, True); out['refused_with_stop'] = False
except ValueError as x:
    out['refused_with_stop'] = 'STOP_F170' in str(x)
stop.unlink()
f170.stage_loop(['st', 'later', 'boom'], s, e, save, dispatch, True)
out['second'] = {k: s['stages']['st'].get(k) for k in ('status', 'evidence')}
out['prior'] = [x['evidence'] for x in s['stages']['st']['prior_attempts']]
out['boom'] = (s['stages']['boom']['status'], bool(s['stages']['boom'].get('attempt_sums_sha256')))
out['verify'] = f170.verify_attempts(e, s['stages'])
z = Path(sys.argv[1]) / 'R.zip'
seal = f170.seal_round(e, z)
out['seal'] = (seal['status'], P.verify_sealed(z) > 0)
print(json.dumps(out))
'''


def test_F170_runner_stage_loop_interrupt_resume_and_seal_in_the_assembled_runner(runner, tmp_path):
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
    assert not (runner / "STOP_F170").exists()


def test_F170_runner_binding_layout_coverage_and_acceptance(runner, tmp_path):
    b = json.loads((runner / "BINDING_F170.json").read_text(encoding="utf-8"))
    assert b["runner"] == R.VERSION and b["predecessor_runner"] == R.PREDECESSOR and b["binding_status"] == "UNBOUND"
    c = b["candidate"]
    assert c["version"] == "1.7.0" and c["source_root"] == "statexplore-1.7.0" and c["baseline_build_commit"].startswith("45b4b87")
    assert [x[:7] for x in c["additional_ancestors"]] == ["dc386fb", "e23cff2", "3b4309b", "2d8f5fd", "241076d", "fa919a9"]
    assert c["source_pins"]["r/packages_v170_additions.lock.json"] == R.SOURCE_PINS_NEW["r/packages_v170_additions.lock.json"]
    assert b["inputs"]["pf0191"]["sha256"].startswith("@@UNBOUND") and b["inputs"]["pf130_v162"]["sha256"] is None
    assert b["v163_reference"] == R.V163_REFERENCE and b["pf0192_pending"] == R.PF0192_PENDING
    K = b["acceptance_kit"]
    assert (K["contract"], K["inherited_contract"], K["new_cases"]) == ("SX-ACC-1.7.0-1", "SX-ACC-1.6.3-1", ["S170"])
    assert K["expected_checks"] == 509 + len(R.S170_IDS)
    assert b["contract_files"]["contracts/acceptance_f163.json"] == R.INHERITED_ACCEPTANCE_SHA256
    assert b["ata"]["adapter"] == R.ATA_REFERENCE["adapter"] and b["ata"]["contract"] == "ATA-CONTRACT-1.11.0"
    assert b["ata"]["cases"][:51] == json.loads(EVIDENCE_BINDING.read_text(encoding="utf-8"))["ata"]["cases"]   # inherited roster kept
    assert b["ata"]["cases"][51:] == R.ATA_NEW_CASES and b["runtime_inventory"]["rule"] == "CANDIDATE_INVENTORY_1.7.0"
    assert b["host_path"]["q1_root_limit"] == 6 and b["host_path"]["stage_depth"] == R.STAGE_DEPTH
    assert "perf_protocol_v170_rev1.json" in b["perf"]["protocol_revision"] and b["offline"]["contract"] == "contracts/offline_f170.json"
    p = _bind(runner, "coverage")
    assert p.returncode == 0 and "0 without an owning subcommand" in p.stdout, p.stdout[-800:]
    live = ROOT / "tests" / "fixtures" / "v171" / "contract_SX-ACC-1.7.0-1.py"     # v1.7.1 successor: the v1.7.0 build's contract
    p = _bind(runner, "acceptance", "--contract", str(live))
    assert p.returncode == 0, p.stdout + p.stderr
    b2 = json.loads((runner / "BINDING_F170.json").read_text(encoding="utf-8"))
    assert b2["acceptance_kit"]["checks"] == 509 + len(R.S170_IDS) and b2["acceptance_kit"]["measurements"] == 12
    acc = json.loads((runner / "contracts/acceptance_f170.json").read_text(encoding="utf-8"))
    assert acc["status"] == "BOUND" and acc["contract"] == "SX-ACC-1.7.0-1" and acc["inventory"]["S170"] == R.S170_IDS
    if V163_CONTRACT_COPY.is_file():
        p = _bind(runner, "acceptance", "--contract", str(V163_CONTRACT_COPY))            # the v1.6.3 contract is refused
        assert p.returncode == 1 and "CONTRACT_MISMATCH" in p.stdout


def _fill(o, path=""):
    if isinstance(o, dict):
        return {k: _fill(v, f"{path}{k}.") for k, v in o.items()}
    if isinstance(o, list):
        return [_fill(v, f"{path}{i}.") for i, v in enumerate(o)]
    if isinstance(o, str) and o.startswith("@@UNBOUND") and not path.startswith(("perf.", "evidence.", "contract_files.contracts/perf_f170.json")):
        return "SYNTHETIC-BOUND"
    return o


def test_F170_final_manifest_written_after_binding_and_clean_preflight(runner, tmp_path):
    r = tmp_path / "q7"
    shutil.copytree(runner, r, ignore=shutil.ignore_patterns("__pycache__"))
    p = _bind(r, "preflight")
    assert p.returncode == 1 and "RUNNER_SHA256SUMS_F170.txt missing" in p.stdout
    off = _fill(json.loads((r / "contracts/offline_f170.json").read_text(encoding="utf-8"))); off["programs"] = ["StatExplore.exe"]; off["status"] = "BOUND"
    (r / "contracts/offline_f170.json").write_text(json.dumps(off, indent=2) + "\n", encoding="utf-8")
    b = _fill(json.loads((r / "BINDING_F170.json").read_text(encoding="utf-8")))
    b["offline"]["contract_sha256"] = _sha(r / "contracts/offline_f170.json")
    for rel in b["contract_files"]:
        if rel != "contracts/perf_f170.json":
            if not (r / rel).is_file():
                (r / rel).write_text('{"status": "BOUND", "synthetic": true}\n', encoding="utf-8")
            b["contract_files"][rel] = _sha(r / rel)
    (r / "BINDING_F170.json").write_text(json.dumps(b, indent=1) + "\n", encoding="utf-8")
    p = _bind(r, "manifest")
    assert p.returncode == 0 and "written after binding" in p.stdout, p.stdout + p.stderr
    p = _bind(r, "preflight")
    assert p.returncode == 0 and "PREFLIGHT CLEAN" in p.stdout, p.stdout
    (r / "Results").mkdir(exist_ok=True); (r / "Results" / "SX_F170_Q1_x.zip.seal.json").write_text("{}")   # seal records are run output
    assert _bind(r, "preflight").returncode == 0
    (r / "STOP_F170").write_text("x")
    p = _bind(r, "preflight")
    assert p.returncode == 1 and "present but unlisted: STOP_F170" in p.stdout
    (r / "STOP_F170").unlink()
    (r / "f170_proc.py").write_bytes((r / "f170_proc.py").read_bytes() + b"\n# changed\n")
    p = _bind(r, "preflight")
    assert p.returncode == 1 and "hash differs: f170_proc.py" in p.stdout


def test_F170_bind_ata_requires_the_successor_roster_and_configured_minimum(tmp_path):
    """The bound ATA roster = the inherited 51 + ATA-228..233 (A1 only; GUI 32; refusals R01 / R02); the configured suite must
    run at least 471 + 21 testcases: the accounted v1.6.3 count alone (the successor tests missing) is refused."""
    import zipfile
    import bind_f170 as BF

    inh = json.loads(EVIDENCE_BINDING.read_text(encoding="utf-8"))["ata"]
    cases = list(inh["cases"]) + R.ATA_NEW_CASES
    b = {"ata": {"adapter": "0.12.0", "contract": "ATA-CONTRACT-1.11.0", "runtime_rule": "CANDIDATE_INVENTORY_1.7.0", "cases": cases,
                 "refusal_cases": list(inh["refusal_cases"]), "gui_cases": list(inh["gui_cases"]), "runtime_files_verified": "@@UNBOUND: ata",
                 "configured_testcases": "@@UNBOUND: ata", "configured_subtests": "@@UNBOUND: ata", "configured_env_bat_sha256": "@@UNBOUND: ata"},
         "runtime_inventory": {"files": 8957}}
    z = tmp_path / "ATA_Pilot_x.zip"
    with zipfile.ZipFile(z, "w") as zf:
        zf.writestr("run_manifest.json", json.dumps({"adapter": "0.12.0", "contract": "ATA-CONTRACT-1.11.0", "runtime_rule": "CANDIDATE_INVENTORY_1.7.0",
                                                     "mode": "FROZEN_QA_PILOT_UNACCEPTED_HOST", "runtime_files_verified": 8957}))
        zf.writestr("summary.json", json.dumps([{"case_id": c, "status": "REFUSAL_PASS" if c in inh["refusal_cases"] else "CONTRACT_PASS",
                                                 "gui": {"status": "GUI_PASS"} if c in inh["gui_cases"] else {}} for c in cases]))
    env = tmp_path / "env.bat"; env.write_text("set ATA_REQUIRE_FROZEN=1\n")
    for n, ok in ((471, False), (491, False), (492, True)):
        rec = tmp_path / f"recon_{n}.json"; rec.write_text(json.dumps({"status": "ACCOUNTED", "testcases": n, "subtests": 15}))
        bb = copy.deepcopy(b)
        a = argparse.Namespace(pilot_run=z, configured_recon=rec, env_bat=env)
        if ok:
            BF.cmd_ata(bb, a)
            assert bb["ata"]["configured_testcases"] == 492 and bb["ata"]["runtime_files_verified"] == 8957
        else:
            with pytest.raises(R.Refused, match="CONTRACT_MISMATCH"):
                BF.cmd_ata(bb, a)
    bb = copy.deepcopy(b); bb["ata"]["cases"] = list(inh["cases"])                     # a pilot of the successor roster vs the old roster
    with pytest.raises(R.Refused, match="CONTRACT_MISMATCH"):
        BF.cmd_ata(bb, argparse.Namespace(pilot_run=z, configured_recon=tmp_path / "recon_492.json", env_bat=env))
