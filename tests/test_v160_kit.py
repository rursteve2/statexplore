"""v1.6.0 KIT: acceptance kit SX-ACC-1.6.0-1 = SX-ACC-1.5.1-1 unchanged (408 checks, 12 measurements; every case, id,
measurement, threshold and order) with the OWN-160-14 fixture substitution (50 / 52D -> sanitized 50S / 52S, same check
ids) + case V16 (31 checks, module cases_v160, no measurement); reserved cases for G / I / V (PENDING_CASES).

Pure tests: contract identity (digest of the SX-ACC-1.5.1-1 tables at 1bea439 reproduced with the substitution undone),
the substitution itself (pins = the sanitized fixtures' SHA256SUMS, ledger, originals gone), the V16 inventory against the
case source, the embedded data (v160_data) = the ATA 1.10.0 reference data byte for byte, the V16 evaluator on synthetic
records (positive + red), kit texts, the kit builder's fixture list. The case runs from source in test_v160_kit_cases.py.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SAN = ROOT / "tests" / "fixtures" / "v160" / "OWN160_14_sanitized"
ACC_151_1_DIGEST = "87a535b0691e355210e4d03188f13636628822046018802decfb22e88a0ada56"   # SX-ACC-1.5.1-1 at 1bea439 (= 2d8f5fd tables)
V160 = ("V16", "G16", "I16", "A16", "W16")
V161 = ("X161", "X162", "X163", "S170", "X171", "X180", "P180", "X181", "X190")   # v1.6.1 successor rule: SX-ACC-1.6.1-1 = SX-ACC-1.6.0-1 unchanged + X161 (tests/test_v161_kit.py); v1.6.2: + X162 (tests/test_v162_kit.py); v1.6.3: + X163 (tests/test_v163_kit.py); v1.7.0: + S170 (tests/test_v170_kit.py); left out here


def _digest(contract, drop, pins, case_fixtures) -> str:
    f = lambda d: {k: v for k, v in d.items() if k not in drop}                       # noqa: E731
    gen = {k: v for k, v in contract.GENERATED_FIXTURES.items() if not k.startswith(tuple(c.lower() + "_" for c in drop))}
    return hashlib.sha256(json.dumps([f(contract.INVENTORY), f(contract.MEASUREMENTS),
                                      [c for c in contract.CASE_ORDER if c not in drop], f(case_fixtures), pins, gen],
                                     sort_keys=True).encode()).hexdigest()


def test_KIT160_contract_identity_inherited_408_unchanged():
    from statexplore.acceptance import contract

    assert contract.CONTRACT_VERSION in ("SX-ACC-1.6.0-1", "SX-ACC-1.6.1-1", "SX-ACC-1.6.2-1", "SX-ACC-1.6.3-1", "SX-ACC-1.7.0-1", "SX-ACC-1.7.1-1", "SX-ACC-1.8.0-1", "SX-ACC-1.8.1-1", "SX-ACC-1.9.0-1")   # v1.6.0, or its successor (+ X161; + X162; + X163; + S170)
    assert _digest(contract, V160 + V161, contract.inherited_pins(), contract.inherited_case_fixtures()) == ACC_151_1_DIGEST
    assert sum(len(v) for k, v in contract.INVENTORY.items() if k not in V160 + V161) == 408
    assert sum(len(v) for v in contract.MEASUREMENTS.values()) == 12 and "V16" not in contract.MEASUREMENTS
    assert {c: len(contract.INVENTORY[c]) for c in V160} == {"V16": 31, "G16": 5, "I16": 4, "A16": 2, "W16": 33}
    assert sum(len(v) for k, v in contract.INVENTORY.items() if k not in V161) == 483
    assert [c for c in contract.CASE_ORDER if c not in V161][-5:] == list(V160) and all(contract.CASE_FIXTURES[c] == [] for c in V160)
    assert contract.REAL_DISPLAY_CASES == ["N1"]
    inherited = {k for c, v in contract.INVENTORY.items() if c not in V160 + V161 for k in v}
    for c in V160:
        assert not inherited & set(contract.INVENTORY[c]) and all(k.startswith(c + ".") for k in contract.INVENTORY[c])
        assert contract.verify([c], [], [], [c], [c])                         # an empty run never satisfies the contract
    assert "(483 checks, 12 measurements)" in contract.__doc__ and "(408 checks, 12 measurements)" in contract.__doc__
    assert contract.PENDING_CASES == {}                                      # round 2: nothing reserved any more


def test_KIT160_OWN_160_14_fixture_substitution():
    from statexplore.acceptance import contract

    sums = dict(reversed(line.split("  ./")) for line in (SAN / "SHA256SUMS.txt").read_text().splitlines())
    for new, (old, old_sha) in contract.SUPERSEDED_FIXTURES.items():
        assert contract.PINNED_FIXTURES[new] == sums[new] == hashlib.sha256((SAN / new).read_bytes()).hexdigest()
        assert old not in contract.PINNED_FIXTURES and not (ROOT / "tests/fixtures/v134" / old).exists()
        assert all(old not in v for v in contract.CASE_FIXTURES.values())
    ledger = (SAN / "SANITIZATION_LEDGER.csv").read_text(encoding="utf-8")
    for new, (old, old_sha) in contract.SUPERSEDED_FIXTURES.items():
        assert old_sha in ledger and old in ledger                              # the parent the derivative was made from
    assert [n for n in contract.CASE_FIXTURES["57"]] == ["StatExplore_Test52S_Persistence.sxp", "AUD135_06_two_sheets.xlsx"]
    assert contract.CASE_FIXTURES["59"][0] == contract.CASE_FIXTURES["A6"][0] == "StatExplore_Test50S_Reproducibility.sxp"
    kit = (ROOT / "packaging/acceptance_kit/fixtures_SHA256SUMS.txt").read_text(encoding="utf-8")
    assert {ln.split("  ")[1]: ln.split("  ")[0] for ln in kit.splitlines() if ln.strip()} == contract.PINNED_FIXTURES
    src = "".join((ROOT / "src/statexplore/acceptance" / f).read_text(encoding="utf-8") for f in ("cases.py", "cases_a6.py"))
    assert "Test52D_Persistence" not in src and "Test50_Reproducibility" not in src
    assert '"57.52D.refused"' in (ROOT / "src/statexplore/acceptance/cases.py").read_text(encoding="utf-8")   # ids kept


def test_KIT160_V16_inventory_is_the_case_source():
    from statexplore.acceptance import cases, cases_v160, cases_v160_gui, contract

    assert [c for c, _n in cases_v160.V16_CHECKS] == contract.INVENTORY["V16"]
    for c, ids in (("G16", cases_v160.G16_CHECKS), ("I16", cases_v160.I16_CHECKS), ("A16", cases_v160.A16_CHECKS),
                   ("W16", cases_v160_gui.W16_CHECKS)):
        assert [x for x, _n in ids] == contract.INVENTORY[c], c
    for c, fn in (("V16", cases_v160.case_v16), ("G16", cases_v160.case_g16), ("I16", cases_v160.case_i16),
                  ("A16", cases_v160.case_a16), ("W16", cases_v160_gui.case_w16)):
        assert (c, fn) in cases.CASES
    src = (ROOT / "src/statexplore/acceptance/cases_v160.py").read_text(encoding="utf-8")
    assert set(cases_v160.FAMILIES.values()) == {"ATA-220", "ATA-221", "ATA-222", "ATA-223", "ATA-224"}
    assert "V16.gui.workspaces" in src and "_with_window" in src                      # a real window, not API only


def test_KIT160_embedded_data_equal_the_ata_reference_data():
    from statexplore.acceptance import v160_data

    r = subprocess.run([sys.executable, str(ROOT / "tools/make_v160_kit_data.py"), "--check"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    x20 = ROOT / "qa/ata_adapter/reference/x20"
    refs = {row["reference"]: row["sha256"] for row in csv.DictReader(io.StringIO((x20 / "X20_References.csv").read_text(encoding="utf-8")))}
    for name, sha in refs.items():
        assert v160_data.SHA256["REF:" + name] == sha and hashlib.sha256(v160_data.load("REF:" + name)).hexdigest() == sha
    for row in csv.DictReader(io.StringIO((x20 / "X20_Case_Map.csv").read_text(encoding="utf-8"))):
        assert v160_data.SHA256["BUNDLE:" + row["case_id"]] == row["dataset_sha256"]
    assert v160_data.load("X20_CHECKS") == (x20 / "X20_Checks.csv").read_bytes()


def test_KIT160_changed_embedding_refused(monkeypatch):
    from statexplore.acceptance import v160_data

    monkeypatch.setitem(v160_data.SHA256, "X20_CHECKS", "0" * 64)
    with pytest.raises(ValueError, match="differs from its pinned SHA-256"):
        v160_data.load("X20_CHECKS")


def _set_path(root, path, value):
    toks = path.split("|"); cur = root
    for i, t in enumerate(toks):
        last = i == len(toks) - 1
        nxt = None if last else toks[i + 1]
        make = (lambda: []) if nxt is not None and ("=" in nxt or nxt.lstrip("-").isdigit()) else (lambda: {})
        if isinstance(cur, list):
            if "=" in t:
                k, v = t.split("=", 1)
                el = next((x for x in cur if str(x.get(k)) == v), None)
                if el is None:
                    el = {k: v}; cur.append(el)
                cur = el
            else:
                j = int(t)
                while len(cur) <= j:
                    cur.append(None)
                if last:
                    cur[j] = value
                else:
                    cur[j] = cur[j] if cur[j] is not None else make(); cur = cur[j]
        elif last:
            cur[t] = value
        else:
            cur = cur.setdefault(t, make())


class _T:
    def __init__(self, name, columns, rows):
        self.name, self.columns, self.rows = name, columns, rows


class _R:
    def __init__(self, tables, n_used=None):
        self.tables, self.n_used = tables, n_used


def test_KIT160_V16_evaluator_positive_and_red():
    """The case's row evaluator (same semantics as ATA controller/x20.py) on synthetic records built from the pinned
    references: every positive row passes; a perturbed value, a wrong route / engine / refusal id fails."""
    from statexplore.acceptance import cases_v160 as V

    rows = list(csv.DictReader(io.StringIO((ROOT / "qa/ata_adapter/reference/x20/X20_Checks.csv").read_text(encoding="utf-8"))))
    recs: dict = {}
    for r in rows:
        rec = recs.setdefault((r["case_id"], r["sub"]), {"status": "ok", "refusal": None, "route": None, "typed": None,
                                                           "tables": {}, "n": None})
        want = r["ref"][6:] if r["ref"].startswith("EXACT:") else None
        if r["kind"] == "refusal":
            rec.update(status="RAISED", refusal={"id": want, "message": f"[{want}] reason. Supported alternative: x"})
        elif r["kind"] == "typed":
            sc, cap = want.split("|"); rec["typed"] = {"schema": sc, "capability_id": cap, "verify_stored": True}
        elif r["kind"] == "route":
            rec["route"] = want
        elif r["kind"] == "n_used":
            rec["n"] = V.ref_value(r["ref"])
        elif r["kind"] == "value":                               # round 2: a path into values / record
            head, _, rest = r["column"].partition("|")
            _set_path(rec.setdefault(head, {}), rest, want if want is not None else V.ref_value(r["ref"]))
        else:
            t = rec["tables"].setdefault(r["table"], {})
            vals = [want] if r["kind"] == "cell" else V.ref_value(r["ref"])
            vals = vals if isinstance(vals, list) else [vals]
            cols = r["column"].split(",")
            if r["row"] == "*" or ":" in r["row"]:
                a0 = int(r["row"].split(":")[0]) if ":" in r["row"] else 0
                pairs = [(cols[0], a0 + i, v) for i, v in enumerate(vals)]
            else:
                pairs = [(c, int(r["row"]), v) for c, v in zip(cols, vals)]
            for c, i, v in pairs:
                t.setdefault(c, {})[i] = v

    def build(rec):
        if rec["refusal"]:
            return {**rec, "result": None}
        if not rec["tables"] and rec.get("record") is not None:        # a record entry (MI / AMD): no AnalysisResult tables
            return {**rec, "result": _R([], rec["n"])}
        tabs = []
        for name, cols in rec["tables"].items():
            n = max(max(v) for v in cols.values()) + 1
            tabs.append(_T(name, list(cols), [[cols[c].get(i) for c in cols] for i in range(n)]))
        return {**rec, "result": _R(tabs, rec["n"])}
    for r in rows:
        ok, obs, exp = V.eval_row(r, build(recs[(r["case_id"], r["sub"])]))
        assert ok is True, (r["check_id"], obs, exp)
    # red controls
    r = next(x for x in rows if x["check_id"] == "ATA-220.alpha")
    rec = build(recs[("ATA-220", "alpha_feldt")]); t = rec["result"].tables[0]
    t.rows[0][t.columns.index("estimate")] += 2e-9
    assert V.eval_row(r, rec)[0] is False
    r = next(x for x in rows if x["check_id"] == "ATA-221.kappa_route")
    assert V.eval_row(r, {**build(recs[("ATA-221", "kappa_nominal")]), "route": "A01.cohen.weighted"})[0] is False
    r = next(x for x in rows if x["check_id"] == "ATA-223.nb2_engine")
    rec = build(recs[("ATA-223", "nb2_ri_aghq")]); t = next(x for x in rec["result"].tables if x.name == "Model fit")
    t.rows[0][t.columns.index("engine")] = "glmer.nb"
    assert V.eval_row(r, rec)[0] is False
    r = next(x for x in rows if x["check_id"] == "ATA-224.refusal")
    assert V.eval_row(r, {"status": "ok", "refusal": None, "result": _R([])})[0] is False
    r = next(x for x in rows if x["check_id"] == "ATA-224.beta")
    assert V.eval_row(r, {"status": "invalid", "refusal": {"id": "x"}, "result": _R([])})[0] is False   # never a silent pass
    assert V.eval_row(r, None)[0] is False
    assert not V.close(float("nan"), 1.0, "cf:1e-10") and V.close(1 + 1e-11, 1.0, "cf:1e-10") and not V.close(1 + 1e-9, 1.0, "cf:1e-10")


def test_KIT160_kit_texts_name_the_v160_contract():
    kit = ROOT / "packaging/acceptance_kit"
    readme = (kit / "README.md").read_text(encoding="utf-8")
    assert "SX-ACC-1.6.0-1" in readme and "483 mandatory checks" in readme and "| V16 |" in readme
    assert all(f"| {c} |" in readme for c in ("G16", "I16", "A16", "W16"))
    assert "SX-ACC-1.5.1-1" in readme and "408 mandatory checks" in readme and "50S / 52S" in readme   # lineage kept
    for f in ("Run_Acceptance.cmd", "Run_Acceptance.ps1"):
        t = (kit / f).read_text(encoding="utf-8")
        assert "SX-ACC-1.6.0-1" in t and "V16" in t, f
    assert not re.search(r"C:\\\\Users\\\\[A-Za-z]", readme)


def test_KIT160_V16_edu_unsafe_rule_is_the_ata218_rule():
    from statexplore.acceptance import cases_v160 as V

    assert V.unsafe_lines("# Install once if needed: install.packages(c('lme4'))\nfit <- lm(y ~ x)") == []
    assert V.unsafe_lines("x <- 'install.packages(1)'") == []
    assert V.unsafe_lines("install.packages('x')\nsystem ('dir')") == ["install.packages('x')", "system ('dir')"]
