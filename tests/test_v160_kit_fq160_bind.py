"""Runner 1.0.0-F160.0 binding defects found at the v1.6.0 freeze (first real binding of bind_f160.py), red on 13857de.

1. `put()` split every dotted binding path on '.', so the file-name keys of `runtime` (StatExplore.exe,
   _internal/statexplore/_build.json, R/bin/x64/Rscript.exe) and `contract_files` (contracts/*.json) were written as nested
   garbage keys and the real keys stayed unbound (hashes "bound" but a rerun refused; seal would do the same).
2. The offline contract's own `binding_rule` sentence mentions the placeholder marker, so `offline` / `seal` refused a
   fully bound offline contract ("still has placeholders") and the rebind guard treated it as a skeleton.
3. Every round required `contracts/perf_f160.json` sealed, but that file is bound by `perf` from the owner-attended
   new-workload calibration + matched session: Q1 / Q2 (and the binding comment "'perf' only before the PERF round")
   could never run before the owner's performance blocks. Now only the PERF round requires it; `seal` leaves it a
   placeholder until it is bound and is run again afterwards.
4. mk_runner wrote contracts/stage_inventory_f160.json with Path.write_text, i.e. CRLF on Windows, so `seal` (which compares
   it byte for byte with the LF predeclared inventory) always refused.
5. (after the freeze commit; the frozen run used escaped patterns instead) roster_freeze treated every declaration
   containing '[' as an fnmatch pattern, so an exact parametrized node id such as `test_x[cow-off]` matched nothing.
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FQ = ROOT / "tools" / "fq160"
# v1.6.3 REV1-P3-1 (FREEZE162-05): preloaded runner copies of the tool modules (the Q1 worker) are set aside while this
# module runs, so its module- and function-level imports resolve to the source tools (tests/runner_isolation.py)
def _isolation_module():
    import importlib.util as _u

    spec = _u.spec_from_file_location("_sx_runner_isolation", Path(__file__).resolve().with_name("runner_isolation.py"))
    mod = _u.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_ISO = _isolation_module()
_DIRS = [ROOT / "tools" / d for d in ('fq160',)]
_RESTORE = _ISO.prefer_source(ROOT / "tools", _DIRS)

import bind_f160 as BF  # noqa: E402

_ISO.assert_source([BF], ROOT / "tools")


@pytest.fixture(scope="module", autouse=True)
def _put_back_preloaded_runner_modules():
    # final audit: another test module's teardown may have put runner copies back; set them aside again
    restore = _ISO.prefer_source(ROOT / "tools", _DIRS)
    yield
    restore()
    _RESTORE()

F151_ZIP = os.environ.get("SX_F151_RUNNER_ZIP", r"E:\sx_v160_work\in\References\StatExplore-1.5.1-Qualification-Runner.zip")


def test_F160_bind_put_keeps_file_name_keys():
    b = {"runtime": {"StatExplore.exe": "@@UNBOUND: hashes", "R/bin/x64/Rscript.exe": "@@UNBOUND: hashes",
                     "_internal/statexplore/_build.json": "@@UNBOUND: hashes", "_internal/statexplore/r/worker.R": "d7"},
         "contract_files": {"contracts/acceptance_f160.json": "@@UNBOUND: seal"},
         "inputs": {"pf018": {"sha256": "@@UNBOUND: hashes"}}, "perf": {"thresholds": {"abs_delay_s": 1.0}}}
    BF.put(b, "runtime.StatExplore.exe", "a" * 64)
    BF.put(b, "runtime._internal/statexplore/_build.json", "b" * 64)
    BF.put(b, "runtime.R/bin/x64/Rscript.exe", "c" * 64)
    BF.put(b, "contract_files.contracts/acceptance_f160.json", "d" * 64)
    BF.put(b, "inputs.pf018.sha256", "e" * 64)
    BF.put(b, "evidence.q1_zip_name", "SX_F160_Q1_x.zip")
    assert b["runtime"] == {"StatExplore.exe": "a" * 64, "R/bin/x64/Rscript.exe": "c" * 64,
                            "_internal/statexplore/_build.json": "b" * 64, "_internal/statexplore/r/worker.R": "d7"}
    assert b["contract_files"] == {"contracts/acceptance_f160.json": "d" * 64}
    assert b["inputs"]["pf018"]["sha256"] == "e" * 64 and b["evidence"] == {"q1_zip_name": "SX_F160_Q1_x.zip"}
    assert not BF.placeholders(b)
    with pytest.raises(BF.R.Refused, match="REBIND"):                      # adverse: a bound value is never replaced
        BF.put(b, "runtime.StatExplore.exe", "f" * 64)
    BF.put(b, "runtime.StatExplore.exe", "a" * 64)                          # the same value is idempotent


def test_F160_offline_contract_marker_text_is_not_a_placeholder(tmp_path):
    skel = json.loads((FQ / "contracts" / "offline_f160.json").read_text(encoding="utf-8"))
    open_ = BF.open_placeholders(skel)
    assert {"candidate.version", "candidate.build", "ps1_sha256", "programs", "kit.id", "kit.kit_dir"} <= set(open_)
    assert not any(p.startswith("reference_") for p in open_) and "binding_rule" not in open_
    bound = copy.deepcopy(skel)
    bound["candidate"] = {k: "x" for k in skel["candidate"]}
    bound.update(ps1_sha256="0" * 64, programs=["StatExplore.exe"])
    bound["kit"].update(id="SX-ACC-1.6.0-1", kit_dir="StatExplore-1.6.0-Acceptance-Kit")
    assert "@@UNBOUND" in json.dumps(bound) and BF.open_placeholders(bound) == []    # the rule text still names the marker
    p = tmp_path / "c.json"; p.write_text(json.dumps(bound), encoding="utf-8")
    assert BF.is_skeleton(p) is False
    p.write_text(json.dumps(skel), encoding="utf-8")
    assert BF.is_skeleton(p) is True


@pytest.fixture(scope="module")
def runner(tmp_path_factory):
    if not Path(F151_ZIP).is_file():
        pytest.skip("declared skip: SX_F151_RUNNER_ZIP (published v1.5.1 runner) not available")
    import mk_runner as MR
    out = tmp_path_factory.mktemp("fq160b")
    assert MR.main([F151_ZIP, str(out)]) == 0
    return out / MR.RUNNER_DIR


def test_F160_perf_contract_binds_only_before_the_PERF_round(runner, tmp_path):
    """A binding complete except perf (+ evidence): Q1 runs; PERF refuses until perf is bound and sealed; a changed
    sealed contract file still refuses every round (positive and adverse controls)."""
    code = r'''
import sys, json, copy, hashlib, pathlib
sys.path.insert(0, '.')
import f160
root = pathlib.Path(sys.argv[1])
def fill(o):
    if isinstance(o, dict):
        return {k: fill(v) for k, v in o.items()}
    if isinstance(o, list):
        return [fill(v) for v in o]
    return 'bound' if f160.is_unbound(o) else o
b = copy.deepcopy(f160.B)
cf = b.pop('contract_files'); perf, ev = b.pop('perf'), b.pop('evidence')
b = fill(b); b['perf'], b['evidence'] = perf, ev
b['contract_files'] = {}
for name in cf:
    p = root / name; p.parent.mkdir(parents=True, exist_ok=True)
    if name == f160.PERF_CONTRACT:
        b['contract_files'][name] = cf[name]; continue
    p.write_text(json.dumps({'status': 'BOUND', 'name': name}), encoding='utf-8')
    b['contract_files'][name] = hashlib.sha256(p.read_bytes()).hexdigest()
out = []
def tryround(rnd, bb):
    try:
        f160.require_bound(rnd, bb, root); out.append('ran')
    except f160.Refused as e:
        out.append(e.reason)
tryround('Q1', b); tryround('PERF', b)
b2 = copy.deepcopy(b); b2['perf'] = fill(b2['perf'])
tryround('PERF', b2)                                                         # perf values bound, contract not sealed
p = root / f160.PERF_CONTRACT; p.write_text('{"status": "BOUND"}', encoding='utf-8')
b2['contract_files'][f160.PERF_CONTRACT] = hashlib.sha256(p.read_bytes()).hexdigest()
tryround('PERF', b2); tryround('Q1', b2)
(root / 'contracts/acceptance_f160.json').write_text('{"changed": 1}', encoding='utf-8')
tryround('Q1', b2)
print(json.dumps(out))
'''
    p = subprocess.run([sys.executable, "-B", "-c", code, str(tmp_path)], cwd=runner, capture_output=True, text=True, timeout=300)
    assert p.returncode == 0, p.stderr[-3000:]
    assert json.loads(p.stdout.strip().splitlines()[-1]) == ["ran", "UNBOUND_PLACEHOLDER", "UNBOUND_PLACEHOLDER", "ran", "ran",
                                                             "CONTRACT_MISMATCH"]


def test_F160_seal_leaves_only_the_perf_contract_for_later(runner, tmp_path):
    """`seal` refuses a missing contract file except contracts/perf_f160.json, which stays a placeholder."""
    import shutil
    import mk_runner as MR
    # 4. the assembled stage inventory is written with LF (on Windows write_text wrote CRLF and seal refused it)
    assert (runner / "contracts/stage_inventory_f160.json").read_bytes() == BF.dump_bytes(MR.stage_inventory())
    r = tmp_path / "r"; shutil.copytree(runner, r)
    p = subprocess.run([sys.executable, "-B", "bind_f160.py", "seal"], cwd=r, capture_output=True, text=True, timeout=120)
    assert p.returncode != 0 and "acceptance_f160.json" in (p.stdout + p.stderr)        # the others are still required
    src = (FQ / "bind_f160.py").read_text(encoding="utf-8")
    assert "if rel == PERF_LATE and not q.is_file():" in src and "PERF_LATE = 'contracts/perf_f160.json'" in src


def test_F160_roster_freeze_accepts_exact_parametrized_ids():
    src = (FQ / "roster_freeze.py").read_text(encoding="utf-8")
    assert "hit = n in allnodes or (any(ch in n for ch in '*?[') and" in src
    import fnmatch
    node = "tests/test_v140a2.py::test_aud140a1_01_auditor_probe_numpy_alias[cow-off]"
    assert not fnmatch.fnmatchcase(node, node)                         # why the exact id must be tried first
    assert fnmatch.fnmatchcase(node, node.replace("[", "[[]"))         # the escaped pattern used by the frozen run


def test_F160_suite_of_record_uses_the_candidate_R_runtime_when_given():
    """6. the generated suite of record had no R runtime: the clean extract has no r/library, so the R worker could not
    start. The extra library is the approved-additions library only, never the whole portable library (red: the
    empty-library negative controls of qa/ata_adapter/tests/test_negative_controls.py completed instead of failing)."""
    import mk_suite_of_record as MS
    app, extra = str(Path("E:/app")), str(Path("E:/addl"))
    bat = MS.render_bat(Path("E:/s"), Path("E:/w"), "py", {"suite_g1": ["tests/test_a.py"]}, None, Path("E:/app"), Path("E:/addl"))
    for k in (f"STATEXPLORE_RSCRIPT={app}\\R\\bin\\x64\\Rscript.exe", f"STATEXPLORE_R_LIB={app}\\rlib",
              f"STATEXPLORE_R_LIB_EXTRA={extra}"):
        assert k in bat, k
    assert f"STATEXPLORE_R_LIB_EXTRA={app}" not in bat
    assert bat.index("STATEXPLORE_RSCRIPT") < bat.index("-m pytest")
    # fresh-Rscript replays of the source stages need the portable rlib on R_LIBS (red on 4c76cfd: 24 FAIL in suite_g1,
    # "there is no package called 'jsonlite'"); the ata_configured stage runs without it (its negative controls)
    assert f'R_LIBS_USER={app}\\rlib' in bat and f'R_LIBS_SITE={app}\\rlib' in bat
    two = MS.render_bat(Path("E:/s"), Path("E:/w"), "py", {"suite_g1": ["tests/test_a.py"], "ata_configured": ["qa/ata_adapter/tests/test_q.py"]},
                        None, Path("E:/app"), Path("E:/addl"))
    i_src, i_clear, i_ata = two.index("tests\\test_a.py"), two.index('set "R_LIBS_USER="'), two.index("qa\\ata_adapter")
    assert i_src < i_clear < i_ata and 'set "R_LIBS_SITE="' in two
    assert "STATEXPLORE_RSCRIPT" not in MS.render_bat(Path("E:/s"), Path("E:/w"), "py", {"a": ["tests/test_a.py"]}, None)


def test_F160_check_junit_counts_passed_subtests_from_the_stage_log(tmp_path):
    """7. pytest-subtests adds passed subtests to the JUnit header 'tests' without testcase elements; check_junit read
    that as a truncated file (ata_configured: 462 vs 447 with '15 subtests passed')."""
    import check_junit as CJ
    (tmp_path / "logs").mkdir()
    (tmp_path / "logs" / "st.log").write_text("...\n6 failed, 441 passed, 15 subtests passed in 2512.28s\n", encoding="utf-8")
    assert CJ.subtests_passed(tmp_path / "logs" / "st.log") == 15
    assert CJ.subtests_passed(tmp_path / "logs" / "none.log") == 0
    (tmp_path / "logs" / "st2.log").write_text("3 passed in 1s\n", encoding="utf-8")
    assert CJ.subtests_passed(tmp_path / "logs" / "st2.log") == 0


def test_F160_ata_binding_reads_the_configured_subtest_counts():
    """8. (after the freeze commit) run_configured_suite's recon.json states subtests as a dict of counts; `bind_f160.py
    ata` crashed with int(dict). Now the passed count is bound and failed / skipped subtests refuse."""
    src = (FQ / "bind_f160.py").read_text(encoding="utf-8")
    assert "if isinstance(sub, dict):" in src and "configured suite subtests not all passed" in src


def test_F160_assembled_runner_passes_its_own_file_manifest(runner):
    """9. (after the freeze commit) runner.local_manifest() checks SHA256SUMS.txt, the inherited F151 list, which names
    the modules the port rewrites: the first real Q1 was BLOCKED 'Runner file changed: Run_Combined_Qualification.bat'.
    mk_runner restates the hashes of the assembled files (history kept in SHA256SUMS_F151.txt)."""
    code = ("import sys, json; sys.path.insert(0, '.'); import runner; print(json.dumps(runner.local_manifest()))")
    p = subprocess.run([sys.executable, "-B", "-c", code], cwd=runner, capture_output=True, text=True, timeout=300)
    assert p.returncode == 0, (p.stdout + p.stderr)[-2000:]
    assert int(p.stdout.strip().splitlines()[-1]) >= 170
    assert (runner / "SHA256SUMS_F151.txt").is_file()
    old = (runner / "SHA256SUMS_F151.txt").read_text(encoding="utf-8").split()
    new = (runner / "SHA256SUMS.txt").read_text(encoding="utf-8").split()
    assert old[1::2] == new[1::2] and old[0::2] != new[0::2]                     # same list, restated hashes


def test_F160_q1_stage_bodies_empty_stage_and_pf018_input(runner):
    """10. (after the freeze commit; first complete Q1) v160_other, an empty predeclared stage, ran pytest without file
    arguments and collected the whole tree (ROSTER_EXTRA_ROW); the pf018 stage read c['inputs'] (KeyError) instead of the
    discovered input archive c['found']['pf018']."""
    st = (runner / "f160_stages.py").read_text(encoding="utf-8")
    assert "if not spec['files'] and not spec['synthetic_canonical']:" in st and "empty predeclared stage" in st
    assert "c['inputs']" not in st and "arc = c['found'].get('pf018')" in st
    p = subprocess.run([sys.executable, "-B", "-c", "import ast,sys; ast.parse(open('f160_stages.py',encoding='utf-8').read())"],
                       cwd=runner, capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
