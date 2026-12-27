"""v1.7.1 KIT: the gates of runner 1.0.0-F171.0 that keep an open deviation, an unmerged workstream and an unexpected review
status from passing silently: the OPEN_DEVIATION category (strict xfail, exact node id, finding and pending owner decision; counted
apart from PASS and SKIP; an unexpected pass is a problem), PENDING_WS171, and the review gate of Q1 / Q2. Synthetic data only."""
from __future__ import annotations

import csv
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FQ = ROOT / "tools" / "fq171"


def _isolation_module():
    spec = importlib.util.spec_from_file_location("_sx_runner_isolation", Path(__file__).resolve().with_name("runner_isolation.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_ISO = _isolation_module()
_DIRS = [ROOT / "tools" / d for d in ("fq171", "fq170", "fq163", "fq162", "fq161", "fq160")]
_RESTORE = _ISO.prefer_source(ROOT / "tools", _DIRS)
import bind_f171 as BF  # noqa: E402
import check_junit_f171 as CJ  # noqa: E402
import f171_rules as R  # noqa: E402
import mk_declared_skips_f171 as MD  # noqa: E402
import port_f171 as P  # noqa: E402
import roster_freeze_f171 as RF  # noqa: E402

_ISO.assert_source([R, P, BF, CJ, MD, RF], ROOT / "tools")


@pytest.fixture(scope="module", autouse=True)
def _put_back_preloaded_runner_modules():
    restore = _ISO.prefer_source(ROOT / "tools", _DIRS)
    yield
    restore()
    _RESTORE()


F = "tests/test_v171_num_x.py"
REASON = "OPEN DEVIATION NUM-3, owner decision OWN-171-11 (not a pass): synthetic"
OPEN = {"node": f"{F}::test_a[p1]", "category": "OPEN_DEVIATION", "justification": "search tolerance", "max": 1, "finding": "NUM-3",
        "decision": "OWN-171-11"}
SKIP = {"node": f"{F}::test_s", "category": "RUNTIME_CONDITION", "justification": "pandas >= 3 only", "max": 1}


def _decl(tmp_path, *rows) -> Path:
    p = tmp_path / "declared.json"
    p.write_text(json.dumps({"version": "F160-SKIPS/1", "skips": list(rows)}), encoding="utf-8")
    return p


# ---- the category --------------------------------------------------------------------------------------------------------
def test_GATE171_open_deviation_row_rules(tmp_path):
    assert R.load_declared(_decl(tmp_path, OPEN, SKIP))["skips"] == [OPEN, SKIP]
    for bad in ({"node": f"{F}::test_a*"}, {"node": "tests/test_v170_oracle.py::test_a"}, {"max": 2}, {"finding": ""}, {"finding": "a finding"},
                {"decision": "OWN-170-10"}, {"decision": ""}, {"justification": " "}):
        with pytest.raises(R.Refused, match="BINDING_MALFORMED"):
            R.load_declared(_decl(tmp_path, {**OPEN, **bad}))
    for k in ("finding", "decision"):
        with pytest.raises(R.Refused, match="BINDING_MALFORMED"):
            R.load_declared(_decl(tmp_path, {a: b for a, b in OPEN.items() if a != k}))
    with pytest.raises(R.Refused, match="BINDING_MALFORMED"):                             # only this category carries the two ids
        R.load_declared(_decl(tmp_path, {**SKIP, "finding": "NUM-3", "decision": "OWN-171-11"}))
    with pytest.raises(R.Refused, match="OWNER_APPROVED"):                                # inherited rule kept
        R.load_declared(_decl(tmp_path, {**SKIP, "category": "OWNER_APPROVED"}))
    import f170_rules
    with pytest.raises(f170_rules.Refused):                                               # an older reader refuses the row
        f170_rules.load_declared(_decl(tmp_path, OPEN))


def test_GATE171_open_deviation_matches_its_exact_node_only(tmp_path):
    d = R.load_declared(_decl(tmp_path, OPEN, {**SKIP, "node": f"{F}::test_s*", "max": 2}))
    m = R.match_skips([f"{F}::test_ap", f"{F}::test_s1"], d)
    assert m["undeclared"] == [f"{F}::test_ap"] and m["unused"] == [OPEN["node"]]           # '[p1]' is not a character class here
    m = R.match_skips([OPEN["node"]], d, {OPEN["node"]})
    assert m["declared"] == {OPEN["node"]: OPEN} and not m["undeclared"] and not m["over_max"]


# ---- suite of record --------------------------------------------------------------------------------------------------------
def _junit(folder: Path, cases: dict, file: str = F) -> None:
    body, n = "", {"failures": 0, "skipped": 0}
    for name, (kind, msg) in cases.items():
        inner = {"PASS": "", "XFAIL": f'<skipped type="pytest.xfail" message="{msg}"/>', "SKIP": f'<skipped type="pytest.skip" message="{msg}"/>',
                 "FAIL": f'<failure message="{msg}"/>'}[kind]
        n["failures"] += kind == "FAIL"; n["skipped"] += kind in ("XFAIL", "SKIP")
        body += f'<testcase classname="{file[:-3].replace("/", ".")}" name="{name}">{inner}</testcase>'
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "v171_num.xml").write_text(f'<testsuites><testsuite tests="{len(cases)}" failures="{n["failures"]}" errors="0" skipped="{n["skipped"]}">'
                                         f"{body}</testsuite></testsuites>", encoding="utf-8")


def _reconcile(tmp_path, a, rows=(OPEN, SKIP)) -> dict:
    cases = {"test_ok": ("PASS", ""), "test_s": ("SKIP", "pandas >= 3 only")} | ({"test_a[p1]": a} if a else {})
    _junit(tmp_path / "junit", cases)
    roster = {"stages": {"v171_num": {"nodes": [f"{F}::{n}" for n in ("test_ok", "test_s", "test_a[p1]")]}}, "total": 3}
    return CJ.reconcile(roster, R.load_declared(_decl(tmp_path, *rows)), tmp_path / "junit")


def test_GATE171_reconciliation_counts_the_open_deviation_apart(tmp_path, capsys):
    r = _reconcile(tmp_path, ("XFAIL", REASON))
    assert r["verdict"] == "RECONCILED", r["problems"]
    assert r["totals"] == {"PASS": 1, "SKIP": 1, "OPEN_DEVIATION": 1, "FAIL": 0, "ERROR": 0, "NOT_RUN": 0, "expected": 3}
    assert r["skips"]["declared_hit"] == 1 and "OPEN_DEVIATION" not in r["skips"]["by_category"] and r["skips"]["declared_unused"] == []
    dev = r["open_deviations"][OPEN["node"]]
    assert (dev["finding"], dev["decision"], dev["observed"]) == ("NUM-3", "OWN-171-11", "as declared") and "not approved" in dev["meaning"]
    (tmp_path / "roster.json").write_text(json.dumps({"stages": {"v171_num": {"nodes": [f"{F}::{n}" for n in ("test_ok", "test_s", "test_a[p1]")]}},
                                                      "total": 3}), encoding="utf-8")
    assert CJ.main([str(tmp_path / "roster.json"), str(tmp_path / "declared.json"), str(tmp_path / "junit"), str(tmp_path / "o.json")]) == 0
    assert "OPEN DEVIATION NUM-3 (OWN-171-11 pending, not a pass)" in capsys.readouterr().out


@pytest.mark.parametrize("a, word", [(("PASS", ""), "unexpected pass"), (("FAIL", "[XPASS(strict)]"), "FAIL"), (("SKIP", REASON), "not an expected failure"),
                                     (("XFAIL", "some other reason"), "does not name NUM-3"), (None, "not recorded")])
def test_GATE171_reconciliation_red(tmp_path, a, word):
    r = _reconcile(tmp_path, a)
    assert r["verdict"] == "NOT_RECONCILED" and any(word in p for p in r["problems"]), r["problems"]


def test_GATE171_an_undeclared_xfail_is_a_problem(tmp_path):
    r = _reconcile(tmp_path, ("XFAIL", REASON), rows=(SKIP,))
    assert r["verdict"] == "NOT_RECONCILED" and any("undeclared" in p for p in r["problems"]) and r["totals"]["OPEN_DEVIATION"] == 0


H = R.HISTORY_XFAILS


def _other(tmp_path, node, category, kind="XFAIL"):
    """One more xfail / skip beside a passing test, declared under `category` (None = not declared)."""
    f, name = node.split("::")
    _junit(tmp_path / "junit", {"test_ok": ("PASS", ""), name: (kind, "history")}, f)
    rows = [{"node": node, "category": category, "justification": "x (OWN-171-11)", "max": 1}] if category else []
    return CJ.reconcile({"stages": {"v171_num": {"nodes": [f"{f}::test_ok", node]}}, "total": 2}, R.load_declared(_decl(tmp_path, *rows)), tmp_path / "junit")


@pytest.mark.parametrize("node, category", [(f"{F}::test_body", c) for c in ("RUNTIME_CONDITION", "SUPERSEDED", "OWNER_APPROVED")] + [
    ("tests/test_gui.py::test_x", "RUNTIME_CONDITION"), ("tests/test_v170_cfa_oracle.py::test_other", "SUPERSEDED"), (H[1].replace("metric_vs", "any_vs"), "SUPERSEDED"),
    (H[0], "RUNTIME_CONDITION"), ("qa/ata_adapter/tests/test_x.py::test_y", "ENV_ATA_EVIDENCE")])
def test_GATE171_xfail_under_an_ordinary_category_is_a_problem(tmp_path, node, category):
    """R2-1: whatever the category and wherever the test is; the same declaration still covers a plain skip."""
    r = _other(tmp_path, node, category)
    assert r["verdict"] == "NOT_RECONCILED" and any("neither an open deviation" in p for p in r["problems"]), r["problems"]
    assert _other(tmp_path, node, category, "SKIP")["verdict"] == "RECONCILED"


def test_GATE171_only_the_five_history_xfails_are_excepted(tmp_path):
    assert len(H) == len(set(H)) == 5
    for i, n in enumerate(H):
        r = _other(tmp_path / str(i), n, "SUPERSEDED")
        assert r["verdict"] == "RECONCILED" and r["totals"]["SKIP"] == 1, (n, r["problems"])
        assert _other(tmp_path / str(i), n, None)["verdict"] == "NOT_RECONCILED"
    src = "".join((ROOT / f).read_text(encoding="utf-8") for f in sorted({n.split("::")[0] for n in H}))
    assert src.count("@pytest.mark.xfail(strict=True, reason=\"DEV-170-") == 3             # one of the three has three parameter sets


def test_GATE171_xfail_raised_in_the_body_or_added_at_run_time(tmp_path):
    """Real pytest runs: neither has a mark at collection, both are found in the JUnit file."""
    t = tmp_path / "tests"; t.mkdir()
    (t / "test_v171_num_x.py").write_text(
        "import pytest\n\n\ndef test_body():\n    pytest.xfail('known')\n\n\ndef test_late(request):\n"
        "    request.node.add_marker(pytest.mark.xfail(reason='known'))\n    assert False\n", encoding="utf-8")
    (tmp_path / "junit").mkdir()
    subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--junitxml", str(tmp_path / "junit/v171_num.xml"), "tests"],
                   cwd=tmp_path, capture_output=True, timeout=120)
    nodes = [f"{F}::test_body", f"{F}::test_late"]
    rows = [{"node": n, "category": "RUNTIME_CONDITION", "justification": "x", "max": 1} for n in nodes]
    r = CJ.reconcile({"stages": {"v171_num": {"nodes": nodes}}, "total": 2}, R.load_declared(_decl(tmp_path, *rows)), tmp_path / "junit")
    assert r["totals"]["SKIP"] == 2 and r["verdict"] == "NOT_RECONCILED"
    assert [p.split(":")[2] for p in r["problems"]] == ["test_body", "test_late"], r["problems"]


def test_GATE171_mark_outside_the_v171_tests_is_refused_at_the_freeze():
    m = [{"strict": True, "run": True, "conditional": False, "reason": "known"}]
    none = {"skips": []}
    assert "without an OPEN_DEVIATION" in R.xfail_marker_problems(none, {"tests/test_gui.py::test_x": m})[0]
    assert R.xfail_marker_problems(none, {n: m for n in H}) == []


def test_GATE171_proposal_tool_never_calls_a_v171_xfail_a_skip(tmp_path):
    _junit(tmp_path / "j", {"test_a[p1]": ("XFAIL", REASON), "test_b": ("XFAIL", "superseded"), "test_c": ("SKIP", REASON),
                            "test_s": ("SKIP", "pandas >= 3 only")})
    assert MD.main([str(tmp_path / "o.json"), str(tmp_path / "j")]) == 2
    o = json.loads((tmp_path / "o.json").read_text(encoding="utf-8"))
    assert [(r["node"].split("::")[1], r["category"], r.get("decision")) for r in o["skips"]] == \
        [("test_a[p1]", "OPEN_DEVIATION", "OWN-171-11"), ("test_s", "RUNTIME_CONDITION", None)]
    assert [u["node"].split("::")[1] for u in o["proposal"]["unclassified"]] == ["test_b", "test_c"]


# ---- roster freeze (real collection) and bind ----------------------------------------------------------------------------------
def _tree(tmp_path, mark: str, status="PROPOSED / PENDING_OWNER", text="NUM-3 limits") -> Path:
    src = tmp_path / "statexplore-1.7.1"
    for d in ("tests", "src", "qa/ata_adapter/tests", "docs/v1.7.1"):
        (src / d).mkdir(parents=True, exist_ok=True)
    (src / "tests" / "test_v171_num_x.py").write_text(
        f"import pytest\n\n\n@pytest.mark.parametrize('p', [pytest.param(1, id='p1', marks={mark}), pytest.param(2, id='p2')])\n"
        "def test_a(p):\n    assert p == 2\n", encoding="utf-8")
    (src / "qa/ata_adapter/tests/test_v.py").write_text("def test_q():\n    pass\n", encoding="utf-8")
    with open(src / R.DECISION_REGISTER, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f); w.writerows([["decision_id", "decision", "status"], ["OWN-171-11", text, status]])
    return src


def _freeze(tmp_path, monkeypatch, mark, rows=(OPEN,), **kw):
    monkeypatch.setattr(R, "WS171", ("num",)); monkeypatch.setattr(R, "PENDING_WS171", ())
    monkeypatch.setattr(R, "SOURCE_STAGES", [*R.SUITE_GROUPS, "v171_num", "v171_other"])
    src, out = _tree(tmp_path, mark, **kw), tmp_path / "roster.json"
    try:
        return RF.freeze(src, _decl(tmp_path, *rows), out, sys.executable, tmp_path / "work"), None
    except R.Refused as e:
        return json.loads(out.read_text(encoding="utf-8")), str(e)


STRICT = f"pytest.mark.xfail(strict=True, reason={REASON!r})"
ACCEPTED = "NUM-3 limits. **Accepted by the owner on 2026-12-27 for v1.7.1:** the limits are accepted."


def test_GATE171_roster_freeze_after_the_owner_accepted_the_deviation(tmp_path, monkeypatch):
    """The second legitimate state: decided and accepted. It is still an open deviation, never a pass or a skip."""
    r, err = _freeze(tmp_path, monkeypatch, STRICT, status="DECIDED", text=ACCEPTED)
    assert err is None and r["open_deviation_problems"] == [] and list(r["open_deviations"]) == [OPEN["node"]] and r["declared_skips"] == 0


def test_GATE171_roster_freeze_accepts_the_strict_mark(tmp_path, monkeypatch):
    r, err = _freeze(tmp_path, monkeypatch, STRICT)
    assert err is None and r["declared_skips"] == 0 and r["open_deviation_problems"] == []
    assert r["open_deviations"] == {OPEN["node"]: {"finding": "NUM-3", "decision": "OWN-171-11"}} and r["total"] == 3


@pytest.mark.parametrize("mark, rows, kw, word", [
    (STRICT.replace("strict=True, ", ""), (OPEN,), {}, "strict"), (STRICT.replace("strict=True", "strict=False"), (OPEN,), {}, "strict"),
    (STRICT.replace("strict=True", "strict=True, run=False"), (OPEN,), {}, "executed"), (STRICT.replace("strict=True", "condition=True, strict=True"), (OPEN,), {},
                                                                                       "unconditional"),
    ("pytest.mark.xfail(strict=True, reason='known')", (OPEN,), {}, "does not name"), ("pytest.mark.skip(reason='x')", (OPEN,), {}, "strict"),
    (STRICT, (), {}, "without an OPEN_DEVIATION"), (STRICT, (OPEN,), {"status": "DECIDED"}, "not an open"), (STRICT, (OPEN,), {"text": "other"}, "not an open"),
    (STRICT, (OPEN,), {"status": "DECIDED", "text": ACCEPTED.replace("NUM-3", "NUM-9")}, "nor one that the owner accepted"),
    (STRICT, (OPEN,), {"status": "DECIDED", "text": "NUM-3 limits. Refused by the owner on 2026-12-27 for v1.7.1:"}, "nor one that the owner accepted"),
    (STRICT, (OPEN,), {"status": "PROPOSED", "text": ACCEPTED}, "nor one that the owner accepted"),
    (STRICT, (), {"status": "DECIDED", "text": ACCEPTED}, "without an OPEN_DEVIATION")])
def test_GATE171_roster_freeze_red(tmp_path, monkeypatch, mark, rows, kw, word):
    r, err = _freeze(tmp_path, monkeypatch, mark, rows, **kw)
    assert err and "ROSTER_INVALID" in err and any(word in p for p in r["open_deviation_problems"]), (err, r["open_deviation_problems"])


def test_GATE171_bind_groups_counts_and_texts(tmp_path):
    src = tmp_path / "src"; (src / "tests").mkdir(parents=True); (src / F).write_text("x\n")
    col = {st: {"exit": 0, "selected": [], "canonical": [], "excluded_real_data": [], "files": {}} for st in R.SOURCE_STAGES}
    ids = [OPEN["node"], SKIP["node"], f"{F}::test_ok"]
    col["v171_num"].update(selected=ids, canonical=ids, files={F: R.sha(src / F)})
    _g, suites, total, skips = BF.groups_contracts(col, R.load_declared(_decl(tmp_path, OPEN, SKIP)), src)
    for st in ("v171_num", "q2_v171_num"):
        s = suites["suites"][st]
        assert s["open_deviations"] == [OPEN["node"]] and s["declared_skips"][OPEN["node"]] == "[OPEN_DEVIATION] NUM-3 OWN-171-11: search tolerance"
    assert (total, skips) == (3, 1)
    near = {**OPEN, "node": f"{F}::test_a[p9]"}                                              # an exact id that is not collected
    with pytest.raises(R.Refused, match="matching no collected node"):
        BF.groups_contracts(col, R.load_declared(_decl(tmp_path, near)), src)


# ---- workstreams not merged ----------------------------------------------------------------------------------------------------
def test_GATE171_nothing_is_frozen_or_bound_while_a_workstream_is_not_merged(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(R, "PENDING_WS171", ("num",))
    with pytest.raises(R.Refused, match="not merged"):
        RF.freeze(tmp_path, tmp_path / "d.json", tmp_path / "o.json", sys.executable, tmp_path)
    monkeypatch.setattr(BF, "load", lambda: {"binding_status": "UNBOUND"})
    ran = []
    monkeypatch.setattr(BF, "cmd_preflight", lambda b: ran.append("preflight") or 0)
    monkeypatch.setattr(BF, "cmd_manifest", lambda b: ran.append("manifest") or 0)
    monkeypatch.setitem(BF.CMDS, "seal", lambda b, a: ran.append("seal"))
    monkeypatch.setattr(BF, "commit", lambda b, files: ran.append("commit"))
    monkeypatch.setattr(BF, "placeholders", lambda b: [])
    for cmd in ("preflight", "manifest", "seal"):
        assert BF.main([cmd]) == 1 and "not merged" in capsys.readouterr().out, cmd
    assert ran == []
    monkeypatch.setattr(R, "PENDING_WS171", ())
    for cmd in ("preflight", "manifest", "seal"):
        assert BF.main([cmd]) == 0, cmd
    assert ran == ["preflight", "manifest", "seal", "commit"]


# ---- review gate of Q1 / Q2 ------------------------------------------------------------------------------------------------------
import review_gate_f171 as G  # noqa: E402

EXPECTED = json.loads((FQ / "contracts" / "review_expected_f171.json").read_text(encoding="utf-8"))
NUM = {"status": "REVIEW_REQUIRED", "counts": {"PASS": 158, "OPEN_DEVIATION": 4}, "declared_skips": 0, "skips_reconciled": True, "undeclared_skips": [],
       "open_deviation_problems": {}, "open_deviations": {n: {"finding": f, "decision": d} for n, f, d in
                                                            (("a", "NUM-3", "OWN-171-11"), ("b", "NUM-3", "OWN-171-11"), ("c", "NUM-7", "OWN-171-18"), ("d", "NUM-7", "OWN-171-18"))}}


def _session(tmp_path, rnd="Q1") -> dict:
    """A round as expected: every listed stage with its listed numbers, everything else passed."""
    st = {n: {"status": "PASS_WITHIN_SCOPE", "counts": {"PASS": 5}} for n in ("frozen_acceptance", "suite_g2")}
    for n, e in EXPECTED[rnd].items():
        if e["rule"] == "SKIPS_RECONCILED":
            st[n] = json.loads(json.dumps(NUM)) if e.get("open_deviations") else \
                {"status": "REVIEW_REQUIRED", "counts": {"PASS": 9, "NOT_RUN": 1}, "declared_skips": 1, "skips_reconciled": True, "undeclared_skips": []}
        else:
            st[n] = {"status": "REVIEW_REQUIRED", "counts": {"PASS": 9, **e["not_pass"]}, "scope": " ".join(e.get("contains", [])), **e.get("fields", {})}
    (tmp_path / "matched_power").mkdir(exist_ok=True)
    (tmp_path / "matched_power" / "checks.json").write_text(json.dumps([{"id": "Q2-POWER-ENV", "status": "FAIL"}, {"id": "x", "status": "PASS"}]))
    for n, e in EXPECTED[rnd].items():
        if "skip_ids" in e:
            (tmp_path / n).mkdir(exist_ok=True)
            rows = [dict(zip(("class", "name"), i.split("::", 1))) | {"type": "pytest.skip"} for i in EXPECTED["skip_ids"][e["skip_ids"]]]
            (tmp_path / n / "raw_skips.json").write_text(json.dumps(rows), encoding="utf-8")
    return {"round": rnd, "planned": list(st), "stages": st}


@pytest.mark.parametrize("rnd", ["Q1", "Q2"])
def test_GATE171_review_gate_accepts_the_expected_round_and_counts_apart(tmp_path, rnd):
    r = G.gate(rnd, _session(tmp_path, rnd), EXPECTED, tmp_path)
    assert r["verdict"] == "GATE OK", r["problems"]
    assert r["passed"] == 2 and len(r["review_required_expected"]) == len(EXPECTED[rnd]) and sum(map(len, r["open_deviations"].values())) == 4
    assert all(e["reason"] for e in EXPECTED[rnd].values()) and set(EXPECTED) == {"version", "note", "Q1", "Q2", "skip_ids"}
    assert all(e.get("skip_ids") == n and len(EXPECTED["skip_ids"][n]) == e["not_pass"]["NOT_RUN"] for n, e in EXPECTED[rnd].items() if n.startswith("suite_g"))


def test_GATE171_review_gate_red(tmp_path):
    def stop(change, word, rnd="Q1"):
        s = _session(tmp_path, rnd); change(s["stages"])
        r = G.gate(rnd, s, EXPECTED, tmp_path)
        assert r["verdict"] == "STOP" and any(word in p for p in r["problems"]), (word, r["problems"])
    stop(lambda t: t["suite_g2"].update(status="REVIEW_REQUIRED"), "not on the expected list")
    stop(lambda t: t["suite_g2"].update(status="FAIL"), "suite_g2: FAIL")
    stop(lambda t: t["suite_g2"].update(status="BLOCKED_OR_INTERRUPTED"), "BLOCKED")
    stop(lambda t: t["suite_g1"]["counts"].update(NOT_RUN=7), "expected {'NOT_RUN': 6}")
    stop(lambda t: t["suite_g1"]["counts"].update(FAIL=1), "outcomes that are not PASS")
    stop(lambda t: t["v170_sem"]["counts"].update(FAIL=1), "more than 1 declared skip")
    stop(lambda t: t["v170_sem"].update(skips_reconciled=False), "not reconciled")
    stop(lambda t: t["v171_num"]["open_deviations"].pop("a"), "open deviations {'NUM-3': 1, 'NUM-7': 2}")
    stop(lambda t: t["v171_num"].update(open_deviation_problems={"a": "x"}), "not reconciled")
    stop(lambda t: t["v171_num"].update(status="PASS_WITHIN_SCOPE"), "unexpected pass")
    stop(lambda t: t["v170_sem"].update(open_deviations={"z": {"finding": "NUM-9", "decision": "OWN-171-19"}}), "NUM-9")
    stop(lambda t: t["pf019"].update(scope="other"), "text missing")
    stop(lambda t: t["path_long"].update(temp_length=12), "temp_length", "Q2")
    stop(lambda t: t.pop("suite_g3"), "without a result")
    (tmp_path / "matched_power" / "checks.json").write_text(json.dumps([{"id": "another", "status": "FAIL"}]))
    r = G.gate("Q1", {**_session(tmp_path), "round": "Q2"}, EXPECTED, tmp_path)
    assert any("not a complete Q1 session" in p for p in r["problems"])


def test_GATE171_review_gate_compares_the_skipped_ids(tmp_path):
    """R2-4: the right number of other tests is not the expected round; the ids come from the attempt that counts."""
    s = _session(tmp_path); p = tmp_path / "suite_g1" / "raw_skips.json"; good = json.loads(p.read_text(encoding="utf-8"))

    def problems():
        return G.gate("Q1", s, EXPECTED, tmp_path)["problems"]
    p.write_text(json.dumps([{**good[0], "name": "test_another"}, *good[1:]]), encoding="utf-8")
    assert len(problems()) == 1 and "skipped tests differ" in problems()[0] and "test_another" in problems()[0]
    p.write_text(json.dumps([{**good[0], "type": "pytest.xfail"}, *good[1:]]), encoding="utf-8")
    assert len(problems()) == 1 and "expected failure (xfail)" in problems()[0]
    p.unlink()
    assert "skipped tests differ" in problems()[0]
    s["stages"]["suite_g1"]["evidence"] = "suite_g1/retry_1"
    (tmp_path / "suite_g1/retry_1").mkdir(); (tmp_path / "suite_g1/retry_1/raw_skips.json").write_text(json.dumps(good), encoding="utf-8")
    assert problems() == []


def test_GATE171_review_gate_command_line(tmp_path):
    (tmp_path / "session.json").write_text(json.dumps(_session(tmp_path)), encoding="utf-8")
    cmd = [sys.executable, "-B", str(FQ / "review_gate_f171.py"), "Q1", str(tmp_path), "--out", str(tmp_path / "gate.json")]
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    assert p.returncode == 0 and re.search(r"GATE OK: Q1 \d+ stages: 2 pass, \d+ REVIEW_REQUIRED \(no pass\), 4 open deviation", p.stdout), p.stdout
    assert json.loads((tmp_path / "gate.json").read_text(encoding="utf-8"))["verdict"] == "GATE OK"
    (tmp_path / "session.json").unlink()
    assert subprocess.run(cmd, capture_output=True, text=True, timeout=120).returncode == 1
