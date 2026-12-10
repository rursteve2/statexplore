"""Beta.3 workstream FXD: corrections for the beta.3 re-audit (docs/v1.4.0-beta.3/WS_FXD_NOTES.md).

- BETA3-RA-03 / -04 / -05 / -06 / -13: docs/v1.4.0-beta.3/make_registers.py - a crosswalk row is COVERED only when the
  COMPLETE final evidence (suite, kit and configured ATA run, imported and bound to FINAL_COMMIT) shows every cited item
  PASSED; carried kit cells are re-checked; adapter nodes come from the imported ATA run; the gate counts every row.
  Exercised on a scratch copy of the generator inputs with SYNTHETIC evidence through the generator's own import
  commands (the audited generator has no import for the ATA run: its evidence files are written in place instead).
- BETA3-RA-08 / -09 / -10 / -11 / -12: tools/ata_configured/subtest_declaration.py, tools/ata_junit_reconcile.py,
  tools/sanitize_junit.py, tools/ata_configured/run_configured_suite.bat.

Red runs against the audited tree: FXD_TREE=<tree> selects whose generator / tools are tested (default: this checkout).
"""
from __future__ import annotations

import ast
import csv
import collections
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path
from xml.sax.saxutils import quoteattr

import pytest

HERE = Path(__file__).resolve().parents[1]
ROOT = Path(os.environ.get("FXD_TREE") or HERE)
TOOLS = ROOT / "tools"
B2 = HERE / "docs" / "v1.4.0-beta.2"
COMMIT = "ab12cd34" * 5
C23 = "tests/test_b3_c23.py::test_c23_adjusted_residuals_vs_native_r_and_formula"
XW_RX = re.compile(r"([A-Za-z0-9_.\-*]+) \((\d+)/(\d+) PASS\)")
win_only = pytest.mark.skipif(os.name != "nt", reason="the configured runner is a Windows batch file")


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _rd(p: Path) -> list[dict]:
    with open(p, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


# ======================================================================= registers: simulated final evidence
class Sim:
    """A scratch tree with the generator's inputs (beta.2 registers / crosswalks, README, tests/test_*.py names, the kit
    contract) and synthetic final evidence."""

    def __init__(self, base: Path):
        self.t = base / "tree"
        shutil.copytree(B2, self.t / "docs" / "v1.4.0-beta.2")
        b3 = self.t / "docs" / "v1.4.0-beta.3"
        b3.mkdir(parents=True)
        shutil.copy2(ROOT / "docs/v1.4.0-beta.3/STALE_PLACEHOLDER_REVIEW.csv", b3)
        shutil.copy2(HERE / "README.md", self.t / "README.md")
        (self.t / "tests").mkdir()
        for f in (HERE / "tests").glob("test_*.py"):
            shutil.copy2(f, self.t / "tests" / f.name)
        (self.t / "src/statexplore/acceptance").mkdir(parents=True)
        shutil.copy2(HERE / "src/statexplore/acceptance/contract.py", self.t / "src/statexplore/acceptance")
        self.src = (ROOT / "docs/v1.4.0-beta.3/make_registers.py").read_text(encoding="utf-8")
        self.has_import = "def import_ata" in self.src
        self.contract = _load(HERE / "src/statexplore/acceptance/contract.py", "fxd_contract")
        self.kit_ids = [c for k, v in self.contract.INVENTORY.items() if k not in ("F1",) for c in v]   # b3-1 only (F1 = v1.4.0)
        self.ata_rows = _rd(B2 / "final_evidence/ata/nodes.csv")
        self.suite = self._base_suite()
        self.work = base / "work"
        self.n = 0

    def _base_suite(self) -> dict:
        files = {f"tests/{f.name}" for f in (self.t / "tests").glob("test_*.py")}
        skips = {r["node_id"]: r["reason"] for r in _rd(B2 / "final_evidence/suite/suite_skips_8f8621a.csv")}
        gen = _load(ROOT / "docs/v1.4.0-beta.3/make_registers.py", "fxd_gen_skips")
        # an honest final run: the beta.2 skips that are declared by-design skips stay skipped with their reason; the
        # others (environment not set at beta.2, the resolved D03 xfail / skip) run and pass
        decl = getattr(gen, "_declared_skip", lambda n, w: False)
        nodes = {r["node_id"]: (("skipped", skips[r["node_id"]]) if r["outcome"] == "skipped"
                                and decl(r["node_id"], skips[r["node_id"]]) else ("passed", ""))
                 for r in _rd(B2 / "evidence_inputs/suite_nodes_8f8621a.csv") if r["node_id"].split("::")[0] in files}
        have = {n.split("[")[0] for n in nodes}
        for f in sorted((self.t / "tests").glob("test_*.py")):
            for n in ast.parse(f.read_bytes()).body:
                items = [(n.name, None)] if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) else [
                    (m.name, n.name) for m in n.body if isinstance(m, ast.FunctionDef)] \
                    if isinstance(n, ast.ClassDef) and n.name.startswith("Test") else []
                for name, cls in items:
                    nid = f"tests/{f.name}::" + (cls + "::" if cls else "") + name
                    if name.startswith("test") and nid not in have:
                        nodes[nid] = ("passed", "")
        d03 = "tests/test_b3_d03.py::test_b2_stat_d03_ordinary_fit_is_the_mle_across_scale_ratios"
        nodes.pop(d03, None)
        for p in ("ratio1e+06-centred", "ratio1e+06-offset50sd"):
            nodes[f"{d03}[{p}]"] = ("passed", "")
        return nodes

    def _gen(self, *args) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, "-B", str(self.t / "docs/v1.4.0-beta.3/make_registers.py"), *args],
                              capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=self.t)

    def patched(self, consts: dict) -> str:
        """BETA3-RB-04: the generator source with the constants injected right after the integrator block, whatever
        values the live constants hold (PENDING before the integrator procedure, the real ones after it)."""
        marker = "\nHERE = pathlib.Path(__file__).resolve().parent\n"
        assert self.src.count(marker) == 1
        return self.src.replace(marker, "\n" + "".join(f"{k} = {v!r}\n" for k, v in consts.items()) + marker)

    def run(self, consts=None, suite=None, kit=None, ata=None, imports=("junit", "kit", "ata"), expect_rc=0,
            collected=None, kit_overall=None):
        """consts: generator constants (tuples for G25 / G27); suite / kit / ata: changes to the all-pass evidence (a
        suite node set to None is left out of the JUnit but stays collected); collected: the collect-only node list
        (default: every node of the base suite and of the changes)."""
        self.n += 1
        w = self.work / f"r{self.n}"
        b3 = self.t / "docs/v1.4.0-beta.3"
        for d in (b3 / "evidence_inputs", b3 / "final_evidence"):
            shutil.rmtree(d, ignore_errors=True)
        nodes = dict(self.suite)
        col = list(collected) if collected is not None else list(dict.fromkeys(list(self.suite) + list(suite or {})))
        for k, v in (suite or {}).items():
            if v is None:
                nodes.pop(k, None)
            else:
                nodes[k] = v
        c = collections.Counter(o for o, _ in nodes.values())
        kmut, amut = kit or {}, ata or {}
        cs = dict(FINAL_COMMIT=COMMIT,
                  SUITE_COUNTS=f"{len(nodes)} unique nodes: {c['passed']} passed, {c['skipped']} declared skips, "
                               f"{c['xfailed']} xfailed, {c['failed'] + c['error']} failed",
                  KIT_RESULT=(f"Overall FAIL {len(self.kit_ids) - len(kmut)}/{len(self.kit_ids)}" if kmut else
                              f"Overall PASS {len(self.kit_ids)}/{len(self.kit_ids)}"),
                  ATA_RESULT=f"{len(self.ata_rows) - len(amut)}/{len(self.ata_rows)} passed",
                  AUD23_05_STATUS="CLOSED", G25_DISPOSITION=("COVERED", ""),
                  G27_DISPOSITION=("ACCEPTED_DECISION", "owner-approved (synthetic)"))
        cs.update(consts or {})
        (b3 / "make_registers.py").write_text(self.patched(cs), encoding="utf-8")
        if not self.has_import:          # the audited generator reads its evidence files in place
            self._in_place(b3, nodes, kmut, amut, imports)
        else:
            if "junit" in imports:
                groups = self._junit(w / "logs", nodes)
                (w / "collect.txt").write_text("".join(n + "\n" for n in col) + f"\n{len(col)} tests collected in "
                                               "1.00s\n", encoding="utf-8")
                self._ok(self._gen("--import-junit", str(w / "logs"), str(w / "collect.txt"), *groups))
            if "kit" in imports:
                self._kit(w / "kit.zip", kmut, overall=kit_overall)
                self._ok(self._gen("--import-kit", str(w / "kit.zip")))
            if "ata" in imports:
                self._ata(w / "ata", amut)
                self._ok(self._gen("--import-ata", str(w / "ata")))
        p = self._gen("--out", str(w / "regs"))
        assert p.returncode == expect_rc, p.stdout + p.stderr
        if expect_rc:
            return p
        xw = {f"{f.name}:{r['rev4_id']}": r for f in sorted((w / "regs/rev4").glob("*.csv")) for r in _rd(f)}
        trace = {r["id"]: r for r in _rd(w / "regs/requirements_traceability_v1.4.0-beta.3.csv")}
        return xw, trace

    @staticmethod
    def _ok(p):
        assert p.returncode == 0, p.stdout + p.stderr

    def _in_place(self, b3, nodes, kmut, amut, imports):
        def wr(p, fields, rows):
            p.parent.mkdir(parents=True, exist_ok=True)
            with open(p, "w", encoding="utf-8", newline="") as fh:
                w = csv.writer(fh)
                w.writerow(fields)
                w.writerows(rows)
        if "junit" in imports:
            wr(b3 / f"evidence_inputs/suite_nodes_{COMMIT[:7]}.csv", ["node_id", "group", "outcome"],
               [(k, "g", o) for k, (o, _) in nodes.items()])
        if "kit" in imports:
            wr(b3 / f"evidence_inputs/kit_results_{COMMIT[:7]}.csv", ["case", "check_id", "status"],
               [(k.split(".")[0], k, kmut.get(k, "PASS")) for k in self.kit_ids])
        if "ata" in imports:
            wr(b3 / "final_evidence/ata/nodes.csv", ["node_id", "file", "outcome"],
               [(r["node_id"], r["file"], amut.get(r["node_id"], r["outcome"])) for r in self.ata_rows])

    @staticmethod
    def _junit(d: Path, nodes: dict) -> list[str]:
        d.mkdir(parents=True, exist_ok=True)
        groups = collections.defaultdict(list)
        for i, (nid, (o, why)) in enumerate(sorted(nodes.items())):
            groups[f"g{i % 4}"].append((nid, o, why))
        for g, items in groups.items():
            cases = []
            for nid, o, why in items:
                path, _, tail = nid.partition("::")         # pytest's JUnit names: parameters are one opaque bracket
                i = tail.find("[")
                rest = (tail if i < 0 else tail[:i]).split("::")
                rest[-1] += "" if i < 0 else tail[i:]
                cls = ".".join([path[:-3].replace("/", ".")] + rest[:-1])
                body = {"passed": "", "failed": '<failure message="boom">x</failure>',
                        "error": '<error message="e">x</error>',
                        "skipped": f'<skipped type="pytest.skip" message={quoteattr(why)}>s</skipped>',
                        "xfailed": f'<skipped type="pytest.xfail" message={quoteattr(why or "x")}>s</skipped>'}[o]
                cases.append(f'<testcase classname={quoteattr(cls)} name={quoteattr(rest[-1])} time="0.01">{body}'
                             '</testcase>')
            (d / f"{g}.xml").write_text('<?xml version="1.0" encoding="utf-8"?><testsuites><testsuite name="pytest" '
                                        f'tests="{len(items)}">' + "".join(cases) + "</testsuite></testsuites>",
                                        encoding="utf-8")
        return sorted(groups)

    def _kit(self, p: Path, status: dict, build=None, contract="SX-ACC-1.4.0b3-1", overall=None):
        p.parent.mkdir(parents=True, exist_ok=True)
        buf = io.StringIO()
        w = csv.writer(buf, lineterminator="\n")
        w.writerow(["case", "check_id", "check", "expected", "actual", "tolerance", "kind", "status", "evidence"])
        for case, ids in ((c, i) for c, i in self.contract.INVENTORY.items() if c != "F1"):   # a b3-1 kit run
            for k in ids:
                w.writerow([case, k, "synthetic", "", "", "", "app", status.get(k, "PASS"), ""])
        env = {"build": build or f"1.4.0 (commit {COMMIT[:12]})", "frozen": True, "contract": contract}
        with zipfile.ZipFile(p, "w") as z:
            z.writestr("results.csv", buf.getvalue())
            z.writestr("environment.json", json.dumps(env))
            ov = overall or ("FAIL" if any(v != "PASS" for v in status.values()) else "PASS")
            z.writestr("summary.md", f"# synthetic\n\n**Overall: {ov}** - synthetic\n")

    def _ata(self, d: Path, outcome: dict, recon_extra=None, mode="MODE=QUALIFICATION: synthetic"):
        shutil.rmtree(d, ignore_errors=True)
        d.mkdir(parents=True)
        rows = [dict(r, outcome=outcome.get(r["node_id"], r["outcome"])) for r in self.ata_rows]
        with open(d / "nodes.csv", "w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        c = collections.Counter(r["outcome"] for r in rows)
        reasons = [f"outcomes: {c['failed']} failed / 0 errors (--require-pass)"] if c.get("failed") else []
        recon = {"status": "REJECTED" if reasons else "ACCOUNTED", "reasons": reasons, "evidence_mode": "qualification",
                 "qualifying": not reasons, "testcases": len(rows), "outcomes": dict(c), "subtest_status": "RECONCILED"}
        recon.update(recon_extra or {})
        (d / "recon.json").write_text(json.dumps(recon), encoding="utf-8")
        (d / "recon.txt").write_text(recon["status"] + " (QUALIFICATION RUN): synthetic\n", encoding="utf-8")
        (d / "run_mode.txt").write_text(mode + "\n", encoding="utf-8")
        for f in ("collect.txt", "py313_unittest.txt", "archives_sha256.txt"):
            shutil.copy2(B2 / "final_evidence/ata" / f, d / f)
        (d / "subtests.json").write_text('{"schema": "sx-subtest-record/1", "count": 0, "subtests": []}', encoding="utf-8")
        (d / "subtests_expected.csv").write_text("node_id,count,evidence,ids\n", encoding="utf-8")


@pytest.fixture(scope="module")
def sim(tmp_path_factory):
    s = Sim(tmp_path_factory.mktemp("fxd_sim"))
    s.all = s.run()
    return s


def _covered(xw) -> set:
    return {k for k, r in xw.items() if r["b3_disposition"] == "COVERED"}


def _rows_citing(sim, xw, nodes=(), kit=(), ata=()) -> set:
    """Rows whose cells cite the given items, found here from the raw cells with the frozen beta.2 matchers (never from
    the generator's verdicts)."""
    b2 = _load(B2 / "make_registers.py", "fxd_b2_registers")
    e = b2.Evidence.__new__(b2.Evidence)
    e.nodes, e.ata = dict.fromkeys(sim.suite), {r["node_id"]: "" for r in sim.ata_rows}
    out = set()
    for key, r in xw.items():
        pats = b2.split(r["b3_new_tests"]) + [p for p in b2.split(r["exact_tests"]) + b2.split(r["b2_new_tests"])
                                              if p.startswith(("tests/", "qa/"))]
        src = {n for p in pats if p.startswith("tests/") for q in e.expand(p) for n in e.match(q)}
        qa = {n for p in pats if p.startswith("qa/") for n in e.ata_match(p)}
        kids = {x.split(" [")[0] for x in b2.split(r["b3_kit_checks"])}
        for c in (r["kit_checks"], r["b2_kit_checks"]):
            for m in XW_RX.finditer(c):
                rx = re.compile("^" + ".*".join(map(re.escape, m.group(1).split("*"))) + "$")
                kids |= {k for k in sim.kit_ids if rx.match(k)}
        if src & set(nodes) or qa & set(ata) or kids & set(kit):
            out.add(key)
    return out


def _lost(sim, xw) -> set:
    return {k for k in _covered(sim.all[0]) if xw[k]["b3_disposition"] != "COVERED"}


def test_beta3_ra_03_skipped_or_xfailed_source_evidence_is_not_a_pass(sim):
    """All-pass synthetic evidence: every row COVERED, verification 'executed and passed'. One cited source node skipped
    or xfailed (red at f5d1337: C23 stayed COVERED, 'executed and passed') - or failed - makes exactly the rows citing it
    PARTIAL. A declared skip (X07's by-design parametrizations) is accepted only with its exact reason."""
    xw0, tr0 = sim.all
    assert xw0["rev4_capability_crosswalk.csv:C23"]["b3_disposition"] == "COVERED"
    assert xw0["rev4_capability_crosswalk.csv:C23"]["b3_verification"].startswith("executed and passed")
    want = _rows_citing(sim, xw0, nodes=[C23])
    assert want == {"rev4_capability_crosswalk.csv:C23", "rev4_acceptance_groups_crosswalk.csv:A-02",
                    "rev4_decision_execution_crosswalk.csv:A-02"}
    for o in ("skipped", "xfailed", "failed"):
        xw, _ = sim.run(suite={C23: (o, "synthetic")})
        assert _lost(sim, xw) == want, o
        assert all(xw[k]["b3_disposition"] == "PARTIAL" and "executed and passed" not in xw[k]["b3_verification"]
                   for k in want), o
    ds = "tests/test_w1_01_contracts.py::test_option_perturbation_refused_by_builder_and_registry_alike[bad6-t_welch]"
    assert sim.suite[ds][0] == "skipped" and xw0["rev4_capability_crosswalk.csv:X07"]["b3_disposition"] == "COVERED"
    xw, _ = sim.run(suite={ds: ("skipped", "another reason")})
    assert _lost(sim, xw) == _rows_citing(sim, xw0, nodes=[ds]) == {"rev4_capability_crosswalk.csv:X07"}


def test_beta3_ra_04_carried_kit_checks_are_rechecked_on_the_beta3_kit_run(sim):
    """One carried (non-B3) kit check FAIL: exactly the COVERED rows whose kit_checks / b2_kit_checks cells cover it
    become PARTIAL (red at f5d1337: all stayed COVERED); the G27 parameter row keeps its owner disposition and names it."""
    kid = next(k for k in sim.kit_ids if k.startswith("55.L.partial."))
    xw, tr = sim.run(kit={kid: "FAIL"})
    want = _rows_citing(sim, sim.all[0], kit=[kid])
    cov = _covered(sim.all[0])
    assert len(want & cov) >= 4 and _lost(sim, xw) == want & cov
    assert all("kit not PASS" in xw[k]["b3_missing"] for k in want)
    assert tr["B3-REQ-G1"]["status"] == "OPEN"


def test_beta3_ra_05_configured_ata_run_is_imported_and_checked(sim, tmp_path):
    """The 21 rows that cite only adapter nodes are COVERED with an honest all-pass import (red at f5d1337: PARTIAL,
    'tests not passed'); one failed adapter node makes exactly the rows citing it PARTIAL; a run that is not an accounted
    qualification run, or whose nodes.csv differs from the reconciliation, is refused at import."""
    xw0, _ = sim.all
    assert all(r["b3_disposition"] in ("COVERED", "NOT_IN_V1_4_SCOPE") for k, r in xw0.items()
               if not k.endswith(":G27")), collections.Counter(r["b3_disposition"] for r in xw0.values())
    nc = [k for k in xw0 if k.startswith("nc_ata_w_crosswalk.csv:NC")]
    assert len([k for k in nc if xw0[k]["b3_disposition"] == "COVERED"]) >= 21
    an = next(r["node_id"] for r in sim.ata_rows if "test_nc01_" in r["node_id"])
    xw, tr = sim.run(ata={an: "failed"})
    want = _rows_citing(sim, xw0, ata=[an])
    assert want and _lost(sim, xw) == want and tr["B3-REQ-G1"]["status"] == "OPEN"
    if not sim.has_import:
        pytest.fail("the generator has no import for the configured ATA run (BETA3-RA-05)")
    for name, kw in [("source-only run", dict(mode="MODE=SOURCE-ONLY (NON-QUALIFYING)")),
                     ("other rejection", dict(recon_extra={"status": "REJECTED", "qualifying": False,
                                                           "reasons": ["subtests: per-parent split does not match"]})),
                     ("unverifiable subtests", dict(recon_extra={"subtest_status": "UNVERIFIABLE"}))]:
        d = tmp_path / name.replace(" ", "_")
        sim._ata(d, {}, **kw)
        p = sim._gen("--import-ata", str(d))
        assert p.returncode != 0 and "import refused" in p.stdout + p.stderr, name
    d = tmp_path / "edited"
    sim._ata(d, {})
    (d / "nodes.csv").write_text((d / "nodes.csv").read_text(encoding="utf-8").replace(",passed,", ",skipped,", 1),
                                 encoding="utf-8")
    p = sim._gen("--import-ata", str(d))
    assert p.returncode != 0 and "is not the reconciled run" in p.stdout + p.stderr


def test_beta3_ra_06_gate_counts_g25_g27_and_aud23_05(sim):
    """All-pass evidence with G25 COVERED, G27 owner-approved and AUD23-05 CLOSED: the gate is reachable. G25 or G27
    PENDING / PARTIAL / blank, or AUD23-05 still OPEN, keeps it OPEN and names the row (red at f5d1337: G25 / G27 were
    excluded)."""
    assert sim.all[1]["B3-REQ-G1"]["status"] == "CORRECTED_PENDING_VERIFICATION", sim.all[1]["B3-REQ-G1"]["disposition"]
    for k, v in (("G25_DISPOSITION", ("PENDING", "x")), ("G27_DISPOSITION", ("PARTIAL", "x")),
                 ("G25_DISPOSITION", ("", ""))):
        _, tr = sim.run(consts={k: v})
        g = tr["B3-REQ-G1"]
        assert g["status"] == "OPEN" and f"{k[:3]} ({v[0]})" in g["disposition"], (k, v, g["disposition"][-300:])
    _, tr = sim.run(consts={"AUD23_05_STATUS": "PENDING"})
    assert tr["B3-REQ-G1"]["status"] == "OPEN" and "AUD23-05" in tr["B3-REQ-G1"]["disposition"]


def test_beta3_ra_13_partial_or_unbound_evidence_never_gives_covered(sim):
    """A partial import (suite only, suite + kit, kit + ATA, one test file missing from the suite), result lines that
    do not state the import, and a suite file edited after its import give no COVERED row (red at f5d1337: 180 COVERED
    from the suite alone); FINAL_COMMIT 'TBD' is refused."""
    for imports in (("junit",), ("junit", "kit"), ("kit", "ata")):
        xw, tr = sim.run(imports=imports)
        assert not _covered(xw) and tr["B3-REQ-G1"]["status"] == "OPEN", imports
    drop = {n: None for n in sim.suite if n.startswith("tests/test_b3_kit.py")}
    assert not _covered(sim.run(suite=drop)[0])
    assert not _covered(sim.run(consts={"SUITE_COUNTS": "1 unique nodes: 1 passed, 0 declared skips, 0 xfailed, "
                                                        "0 failed"})[0])
    assert not _covered(sim.run(consts={"ATA_RESULT": "PENDING"})[0])
    if sim.has_import:
        sim.run()
        f = sim.t / f"docs/v1.4.0-beta.3/evidence_inputs/suite_nodes_{COMMIT[:7]}.csv"
        f.write_text(f.read_text(encoding="utf-8") + '"tests/test_zz.py::test_x","g0","passed",""\n', encoding="utf-8")
        p = sim._gen("--out", str(sim.work / "edited"))
        rows = [r for x in (sim.work / "edited/rev4").glob("*.csv") for r in _rd(x)]
        assert not [r for r in rows if r["b3_disposition"] == "COVERED"]
    p = sim.run(consts={"FINAL_COMMIT": "TBD"}, imports=(), expect_rc=1)
    assert "40-hex" in p.stdout + p.stderr


def test_beta3_ra_13_gate_is_fail_closed_and_readme_markers_in_comments_do_not_count(monkeypatch, tmp_path):
    """gate_state: an open defect whose status is not exactly CLOSED / ACCEPTED_DECISION / CORRECTED_PENDING_VERIFICATION
    ('open', 'REOPENED', blank) or whose severity is not a P grade ('HIGH (systemic audit class)', blank) blocks;
    'p3' is P3. readme_state: markers inside an HTML comment are not shown, so not 'done'."""
    g = _load(ROOT / "docs/v1.4.0-beta.3/make_registers.py", "fxd_gen_gate")
    ok_xw = {"x.csv": [{"rev4_id": "C01", "b3_disposition": "COVERED"}]}
    assert g.gate_state([{"id": "D1", "status": "CLOSED", "severity": "P1"}], ok_xw, [])[0]
    for st, sev in (("open", "P2"), ("REOPENED", "P3"), ("", "P1"), ("OPEN", "p3"), ("OPEN", "HIGH (systemic audit "
                    "class)"), ("OPEN", "")):
        ok, text = g.gate_state([{"id": "D1", "status": st, "severity": sev}], ok_xw, [])
        assert not ok and "D1" in text, (st, sev)
    assert g.gate_state([{"id": "D1", "status": "OPEN", "severity": "P4"}], ok_xw, [])[0]
    assert not g.gate_state([], ok_xw, ["suite: 1 node failed"])[0]        # BETA3-RB-03
    assert not g.gate_state([], {"x.csv": [{"rev4_id": "G25", "b3_disposition": "PENDING"}]}, [])[0]
    assert g.gate_state([], {"x.csv": [{"rev4_id": "G27", "b3_disposition": "ACCEPTED_DECISION"}]}, [])[0]
    readme = tmp_path / "README.md"
    readme.write_text("<!-- " + " ".join(g.README_MARKERS) + " -->\n", encoding="utf-8")
    monkeypatch.setattr(g, "DOCS", tmp_path / "docs")
    monkeypatch.setattr(g, "README_STATUS", "done")
    assert g.readme_state().startswith("PENDING")
    readme.write_text(" ".join(g.README_MARKERS) + "\n", encoding="utf-8")
    assert g.readme_state() == "done"


# ======================================================================= EVID tools
def _decl():
    return _load(TOOLS / "ata_configured" / "subtest_declaration.py", "fxd_decl")


def _tool():
    return _load(TOOLS / "ata_junit_reconcile.py", "fxd_reconcile")


H = "import unittest\nimport pytest\nVALUES = (1, 2)\n"


def _c(body: str) -> str:
    return H + "class T(unittest.TestCase):\n" + "".join("    " + x + "\n" for x in body.strip("\n").split("\n"))


REFUSE = {
    "conditional subTest": _c("def test_x(self):\n    for a in (1, 2, 3):\n        if a != 2:\n"
                              "            with self.subTest(a=a):\n                pass"),
    "continue": _c("def test_x(self):\n    for a in (1, 2, 3):\n        if a == 2:\n            continue\n"
                   "        with self.subTest(a=a):\n            pass"),
    "break": _c("def test_x(self):\n    for a in (1, 2, 3):\n        with self.subTest(a=a):\n            break"),
    "for-else": _c("def test_x(self):\n    for a in VALUES:\n        pass\n    else:\n"
                   "        with self.subTest():\n            pass"),
    "set literal": _c("def test_x(self):\n    for a in {1, 1, 2}:\n        with self.subTest(a=a):\n            pass"),
    "helper method": _c("def _check(self, v):\n    with self.subTest(v=v):\n        pass\n"
                        "def test_x(self):\n    for v in (1, 2):\n        self._check(v)"),
    "alias": _c("def test_x(self):\n    st = self.subTest\n    for v in (1, 2):\n        with st(v=v):\n"
                "            pass"),
    "receiver not self": _c("def test_x(me):\n    for v in (1, 2):\n        with me.subTest(v=v):\n            pass"),
    "inherited": H + "class Base(unittest.TestCase):\n    def test_x(self):\n        for v in (1, 2):\n"
                     "            with self.subTest(v=v):\n                pass\nclass D(Base):\n    pass\n",
    "mixin": H + "class Mixin:\n    def test_x(self):\n        for v in (1, 2):\n            with self.subTest(v=v):\n"
                 "                pass\nclass TestReal(Mixin, unittest.TestCase):\n    pass\n",
    "parametrize": H + '@pytest.mark.parametrize("x", [1, 2])\ndef test_p(subtests, x):\n    for i in range(2):\n'
                       "        with subtests.test(i=i):\n            pass\n",
    "expectedFailure": _c("@unittest.expectedFailure\ndef test_x(self):\n    for v in (1, 2):\n"
                          "        with self.subTest(v=v):\n            pass"),
    "skipTest in subTest": _c("def test_x(self):\n    for v in (1, 2):\n        with self.subTest(v=v):\n"
                              "            self.skipTest('no')"),
    "non-literal value": _c("def test_x(self):\n    for v in (len, 2):\n        with self.subTest(v=v):\n"
                            "            pass"),
    "syntax error": "def test_x(:\n",
}


def test_beta3_ra_08_declaration_deriver_refuses_what_it_cannot_count(tmp_path):
    """Every shape the re-audit found counted wrongly at exit 0 (if / continue / break, for-else, set literals, helpers,
    aliases, inheritance, mixins, parametrize) and the unmodelled outcome shapes are refused with a named file:line - no
    traceback for a syntax error; valid shapes (nested subTest, two-item with, negative range step, BOM, latin-1 cookie)
    give exact counts; the real adapter tree gives nc18 = 11, x14 = 4."""
    m = _decl()
    for i, (name, text) in enumerate(REFUSE.items()):
        d = tmp_path / f"r{i}"
        d.mkdir()
        (d / "test_z.py").write_text(text, encoding="utf-8")
        with pytest.raises(m.NotDerivable, match="test_z.py"):
            m.derive(d)
        assert m.main([str(d), str(d / "out.csv")]) == 2 and not (d / "out.csv").exists(), name
    ok = {"nested": (_c("def test_x(self):\n    for a in (1, 2):\n        with self.subTest(a=a):\n"
                        "            for b in range(2):\n                with self.subTest(b=b):\n"
                        "                    pass"), 6),
          "two-item with": (_c("def test_x(self):\n    for a in (1, 2):\n        with self.subTest(a=a), "
                               "self.assertRaises(ValueError):\n            raise ValueError"), 2),
          "negative step": (_c("def test_x(self):\n    for i in range(5, 0, -1):\n        with self.subTest(i=i):\n"
                               "            pass"), 5)}
    for i, (name, (text, n)) in enumerate(ok.items()):
        d = tmp_path / f"o{i}"
        d.mkdir()
        (d / "test_z.py").write_text(text, encoding="utf-8")
        assert [r["count"] for r in m.derive(d)] == [str(n)], name
    d = tmp_path / "bom"
    d.mkdir()
    (d / "test_z.py").write_bytes(b"\xef\xbb\xbf" + ok["negative step"][0].encode())
    (d / "test_y.py").write_bytes(b"# -*- coding: latin-1 -*-\n# caf\xe9\n")
    assert [r["count"] for r in m.derive(d)] == ["5"]
    with pytest.raises(m.NotDerivable, match="does not exist"):
        m.derive(tmp_path / "nope")
    rows = m.derive(HERE / "qa" / "ata_adapter" / "tests")
    assert {r["node_id"].rsplit("::", 1)[-1]: r["count"] for r in rows} == {
        "test_nc18_unsafe_archive_entries": "11", "test_claimed_check_files_are_compared": "4"}


def _pytest(tmp_path: Path, files: dict[str, str]) -> tuple[Path, Path, Path, Path]:
    for rel, text in files.items():
        f = tmp_path / "qa" / "ata_adapter" / "tests" / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text, encoding="utf-8")
    (tmp_path / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    env = dict(os.environ, PYTHONPATH=str(TOOLS / "ata_configured"))
    base = [sys.executable, "-m", "pytest", "qa/ata_adapter/tests", "-p", "no:cacheprovider"]
    col = subprocess.run(base + ["--collect-only", "-q"], cwd=tmp_path, env=env, capture_output=True, text=True,
                         encoding="utf-8", errors="replace", timeout=300)
    (tmp_path / "collect.txt").write_text(col.stdout, encoding="utf-8")
    p = subprocess.run(base + ["-p", "sx_subtest_record", "--sx-subtest-record", str(tmp_path / "subtests.json"), "-v",
                               "-rfEs", f"--junitxml={tmp_path / 'r.xml'}"], cwd=tmp_path, env=env, capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=300)
    (tmp_path / "c.txt").write_text(p.stdout + p.stderr + f"\nEXIT={p.returncode}\n", encoding="utf-8")
    return tmp_path / "r.xml", tmp_path / "c.txt", tmp_path / "subtests.json", tmp_path / "collect.txt"


def test_beta3_ra_09_test_prefixed_folder_is_resolved_with_the_collection_list(tmp_path):
    """A valid run with tests/test_grp/test_b.py (classname 'qa.ata_adapter.tests.test_grp.test_b') is ACCOUNTED with
    the node id qa/ata_adapter/tests/test_grp/test_b.py::test_ok (red at f5d1337: refused, 'no verbose line')."""
    one = "def test_ok():\n    assert True\n"
    xml, con, rec, col = _pytest(tmp_path, {"test_grp/__init__.py": "", "test_grp/test_b.py": one, "test_a.py": one})
    r = _tool().reconcile(str(xml), str(con), str(col), subtest_record=str(rec), require_verbose=True, historical=False)
    assert r["status"] == "ACCOUNTED", r["reasons"]
    assert sorted(x["node_id"] for x in r["nodes"]) == ["qa/ata_adapter/tests/test_a.py::test_ok",
                                                        "qa/ata_adapter/tests/test_grp/test_b.py::test_ok"]


SAN_ENV = dict(COMPUTERNAME="BOX-QX7731", TEMP=r"E:\tmp_qx", TMP=r"E:\tmp_qx")


def _san(tmp_path: Path, monkeypatch, user: str, text: str, tag: str):
    for k, v in dict(SAN_ENV, USERNAME=user, USERPROFILE="C:\\Users\\" + user).items():
        monkeypatch.setenv(k, v)
    sj = _load(TOOLS / "sanitize_junit.py", "fxd_sanitize")
    d = tmp_path / tag
    (d / "in").mkdir(parents=True)
    esc = text.replace("&", "&amp;").replace("<", "&lt;").replace('"', "&quot;")
    (d / "in" / "g.xml").write_text(
        '<?xml version="1.0" encoding="utf-8"?><testsuites><testsuite name="pytest" errors="0" failures="0" skipped="1" '
        'tests="2" time="1"><testcase classname="tests.test_max_user.TestAdminName" name="test_a[max-1]" time="0.1"/>'
        f'<testcase classname="tests.test_p" name="t" time="0.1"><skipped type="pytest.skip" message="m">{esc}'
        '</skipped></testcase></testsuite></testsuites>', encoding="utf-8")
    (d / "in" / "g.txt").write_text(text + "\n===== 1 passed, 1 skipped in 1.50s =====\n", encoding="utf-8")
    try:
        rc = sj.main([str(d / "out"), str(d / "in" / "g.xml"), str(d / "in" / "g.txt")])
    except SystemExit as e:
        rc = str(e)
    outs = {f: (d / "out" / f).read_text(encoding="utf-8") for f in ("g.xml", "g.txt") if (d / "out" / f).is_file()}
    return rc, outs, d


def test_beta3_ra_10_sanitizer_replaces_bounded_forms_and_fails_closed(tmp_path, monkeypatch):
    """Forms the re-audit found left silently at exit 0 are now replaced (name after a literal \\n / \\t, followed by a
    digit, after %5C, any Unicode case, 8.3 with a two-digit suffix) or refused with NOTHING written (glued to letters,
    \\u-escaped, split by a line break, a space inside the name); a user name shorter than 5 is refused; a substring of an
    unrelated word is never rewritten; no file and no ParseError traceback on a failure."""
    z = "Zedpersonlong"
    for i, text in enumerate([r"repr: 'logged in as\nZedpersonlong'", r"cols: id\tZedpersonlong",
                              r"D:\profiles\Zedpersonlong2\x", "D:%5Cwork%5CZedpersonlong%5Cx",
                              r"D:\ZEDPE~10\x and D:\zedper~2"]):
        rc, outs, _ = _san(tmp_path, monkeypatch, z, text, f"a{i}")
        assert rc == 0 and len(outs) == 2, (text, rc)
        assert not any("zedper" in t.lower() for t in outs.values()), (text, outs)
    rc, outs, _ = _san(tmp_path, monkeypatch, "Zo\u00ebperson", "owner ZO\u00cbPERSON", "u")
    assert rc == 0 and "zo\u00ebperson" not in outs["g.txt"].lower()
    for i, text in enumerate(["key=xZedpersonlong", r"json: \u005aedpersonlong", "Zedperson\nlong"]):
        rc, outs, d = _san(tmp_path, monkeypatch, z, text, f"b{i}")
        assert rc == 1 and not (d / "out").exists(), text
    rc, outs, d = _san(tmp_path, monkeypatch, "Zed Personlong", "owner Zed.Personlong", "sp")
    assert rc == 1 and not (d / "out").exists()
    for i, user in enumerate(("test", "Will", "max")):
        rc, _, d = _san(tmp_path, monkeypatch, user, "this will be a test", f"s{i}")
        assert isinstance(rc, str) and "shorter than 5" in rc and not (d / "out").exists(), user
    rc, outs, d = _san(tmp_path, monkeypatch, "Maxwell", "Maxwellian distribution", "w")    # never rewritten:
    assert rc == 1 and not (d / "out").exists()                                             # refused instead
    rc, outs, _ = _san(tmp_path, monkeypatch, "Maxwell", "owner Maxwell; maxwells equations", "w2")
    assert rc == 1                                                                          # 'maxwells' refused too
    rc, outs, _ = _san(tmp_path, monkeypatch, "Zedperson", "the person and zed are words; Zedperson ran it", "w3")
    assert rc == 0 and "the person and zed are words; &lt;user&gt; ran it" in outs["g.xml"]


def test_beta3_ra_11_stale_outputs_are_removed_and_a_missing_declaration_is_named(tmp_path):
    """run_configured_suite.bat deletes nodes.csv, recon.json / recon.txt and the other outputs before anything else
    (red at f5d1337: nodes.csv survived); a missing declaration file is a named reason, not a traceback."""
    bat = (TOOLS / "ata_configured" / "run_configured_suite.bat").read_text(encoding="utf-8")
    first = bat.index('del "%OUT%\\subtests.json"')
    assert first < bat.index('call "%~f1"') and first < bat.index(":refused")
    line = bat[first:bat.index("\n", first)]
    for f in ("nodes.csv", "recon.json", "recon.txt", "subtests_expected.csv", "collect.txt"):
        assert f"%OUT%\\{f}" in line, f
    loops = _c("def test_x(self):\n    for v in (1, 2):\n        with self.subTest(v=v):\n            pass")
    xml, con, rec, col = _pytest(tmp_path, {"test_a.py": loops})
    r = _tool().reconcile(str(xml), str(con), str(col), subtests_path=str(tmp_path / "missing.csv"),
                          subtest_record=str(rec), require_verbose=True, historical=False, require_declaration=True)
    assert r["status"] == "REJECTED" and any("missing.csv cannot be read" in x for x in r["reasons"]), r["reasons"]


def test_beta3_ra_12_subtest_ids_are_verified_against_the_source(tmp_path):
    """A real pytest run checked against the source-derived declaration (counts AND ids): the true record is
    ACCOUNTED; invented ids with the right counts, descriptions exchanged between two parents, and a duplicated row
    renamed '#2' with another row dropped are REJECTED (red at f5d1337: all three ACCOUNTED). An expected-failure
    parent with subtests and a skipped subtest are refused by the deriver and named once by the reconciler."""
    loops = _c("def test_loop(self):\n    for i in range(3):\n        with self.subTest(i=i):\n            pass\n"
               "def test_loop2(self):\n    for n in ('a', 'b', 'c'):\n        with self.subTest(n=n):\n            pass")
    xml, con, rec, col = _pytest(tmp_path, {"test_a.py": loops})
    decl = tmp_path / "decl.csv"
    assert _decl().main([str(tmp_path / "qa/ata_adapter/tests"), str(decl)]) == 0
    t = _tool()
    kw = dict(subtests_path=str(decl), require_verbose=True, historical=False, require_declaration=True)
    r = t.reconcile(str(xml), str(con), str(col), subtest_record=str(rec), **kw)
    assert r["status"] == "ACCOUNTED", r["reasons"]
    doc = json.loads(rec.read_text(encoding="utf-8"))
    rows = doc["subtests"]
    p1 = [x for x in rows if x["parent"].endswith("test_loop")]
    p2 = [x for x in rows if x["parent"].endswith("test_loop2")]
    forged = {
        "invented ids": [dict(x, subtest=f"(k={j})") for j, x in enumerate(rows)],
        "exchanged": [dict(a, subtest=b["subtest"]) for a, b in zip(p1, p2)] + [dict(b, subtest=a["subtest"]) for a, b
                                                                               in zip(p1, p2)],
        "renamed duplicate": p1[:2] + [dict(p1[1], subtest=p1[1]["subtest"] + " #2")] + p2,
    }
    for name, new in forged.items():
        assert len(new) == len(rows) and collections.Counter(x["parent"] for x in new) == collections.Counter(
            x["parent"] for x in rows), name
        f = tmp_path / f"{name.replace(' ', '_')}.json"
        f.write_text(json.dumps(dict(doc, subtests=new, count=len(new))), encoding="utf-8")
        r = t.reconcile(str(xml), str(con), str(col), subtest_record=str(f), **kw)
        assert r["status"] == "REJECTED" and any("subtest ids differ" in x for x in r["reasons"]), (name, r["reasons"])
    odd = _c("@unittest.expectedFailure\ndef test_x(self):\n    for v in (1, 2):\n        with self.subTest(v=v):\n"
             "            pass\n    self.assertTrue(False)")
    d = tmp_path / "xf"
    xml, con, rec, col = _pytest(d, {"test_a.py": odd})
    assert _decl().main([str(d / "qa/ata_adapter/tests"), str(d / "decl.csv")]) == 2
    r = t.reconcile(str(xml), str(con), str(col), subtest_record=str(rec), require_verbose=True, historical=False)
    named = [x for x in r["reasons"] if "outcome shape this accounting does not model" in x]
    assert r["status"] == "REJECTED" and len(named) == 1 and not any("declares" in x for x in r["reasons"])
