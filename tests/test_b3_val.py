"""Beta.3 workstream VAL: B2-VAL-O01 (fit budget exhausted INSIDE a bootstrap draw) and OD-B2-01 (scope confirmation).

B2-VAL-O01: at beta.2 a fit-budget stop inside a bootstrap draw's selection left the draw's roster `selection_ok = FALSE`
(`sx_val_boot` sets it only after `sx_val_select` returns), so the roster verifier reported "[roster.selection] bootN: the
selection did not run on exactly the drawn rows", the chunk stayed uncommitted, the counters became a lower bound and the
whole validation was FAILED. Owner decision 4: such a run is PARTIAL - committed draws kept, exact budget counters, the
interrupted draw a budget draw (never fitted, no selection / estimate claimed), the draw identity still verified, the
replay covering exactly the committed draws - while a genuine selection error inside a draw still fails closed, a cancel
stays CANCELLED, and a record / archive claiming the interrupted draw as fitted or altering the counters fails with a
named reason.

Every test name starts with the finding id. Synthetic data only.
"""
from __future__ import annotations

import copy
import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402

from statexplore.discovery import partition as PV  # noqa: E402
from statexplore.discovery import validate as V  # noqa: E402
from tests.test_b2_val import _edit_csv, _export, _failed, _load, _replay, _search  # noqa: E402
from tests.test_v136 import _ChunkSession, _runner  # noqa: E402

OLD_MSG = "the selection did not run on exactly the drawn rows"


def _checks(fs):
    return {f.check for f in fs}


# ================================================================ roster verifier (pure Python)

def _draws(bs=(1, 2)):
    return [{"b": b, "position": i, "row_id": i, "draw_participant": f"{b}.{i}", "draw_cluster": "",
             "original_participant": str(i), "original_cluster": ""}
            for b in bs for i in (1, 2, 3)]


def _ro(b, selected, selection_ok):
    r = {"b": b, "rows": [1, 2, 3], "gid": [f"{b}.1", f"{b}.2", f"{b}.3"], "dropped": 0, "selection_ok": selection_ok}
    if selected is not None:
        r["selected"] = selected
    return r


def test_b2_val_o01_verifier_budget_interrupted_selection_makes_no_claim_and_fails_closed_otherwise():
    d = _draws()
    ok1 = _ro(1, True, True)
    # draw 2 interrupted by the cap during its selection: no selection claim, nothing to verify beyond its rows
    assert PV.verify_boot_roster(d, [ok1, _ro(2, False, False)], [1, 2], {1: "fitted", 2: "budget"}, 1) == []
    # ... but its rows are still verified (draw identity)
    bad_rows = dict(_ro(2, False, False), rows=[1, 2, 2])
    assert _checks(PV.verify_boot_roster(d, [ok1, bad_rows], [1, 2], {1: "fitted", 2: "budget"}, 1)) == \
        {"roster.draw_mismatch"}
    # a budget draw in a chunk where the cap refused nothing: fail closed
    f = PV.verify_boot_roster(d, [ok1, _ro(2, False, False)], [1, 2], {1: "fitted", 2: "budget"}, 0)
    assert _checks(f) == {"roster.selection"} and "refused no fit" in f[0].text()
    # a genuine error inside the selection (draw failed): beta.2 behaviour, fail closed
    f = PV.verify_boot_roster(d, [ok1, _ro(2, False, False)], [1, 2], {1: "fitted", 2: "failed"}, 0)
    assert _checks(f) == {"roster.selection"} and OLD_MSG in f[0].text()
    # a draw claimed fitted although its selection never completed
    f = PV.verify_boot_roster(d, [ok1, _ro(2, False, True)], [1, 2], {1: "fitted", 2: "fitted"}, 1)
    assert [x.detail for x in f] == ["a fitted draw whose selection did not complete"]
    # selection completed on other rows: still a finding whatever the status
    f = PV.verify_boot_roster(d, [ok1, _ro(2, True, False)], [1, 2], {1: "fitted", 2: "budget"}, 1)
    assert _checks(f) == {"roster.selection"} and OLD_MSG in f[0].text()
    # roster without the `selected` field (beta.2 R code) / no statuses: unchanged beta.2 semantics
    assert _checks(PV.verify_boot_roster(d, [ok1, _ro(2, None, False)], [1, 2], {2: "budget"}, 1)) == \
        {"roster.selection"}
    assert _checks(PV.verify_boot_roster(d, [ok1, _ro(2, False, False)], [1, 2])) == {"roster.selection"}


# ================================================================ controlled session (no R)

class _MidDrawSession(_ChunkSession):
    """Bootstrap chunks as the beta.3 R code returns them: a budget draw has `selected = FALSE` (its selection was
    interrupted or never started). `fail_b` = a draw whose selection hit a genuine error (failed, selected FALSE);
    `kill_on` = the worker is killed while that chunk runs (a cancel)."""

    def __init__(self, cost=2, fail_b=None, kill_on=None, on_kill=None):
        super().__init__(cost=cost)
        self.fail_b, self.kill_on, self.on_kill = fail_b, kill_on, on_kill

    def run(self, v, **kw):
        if self.kill_on and self.kill_on in kw["title"]:
            self.titles.append(kw["title"])
            if self.on_kill:
                self.on_kill()
            raise RuntimeError("the R worker was stopped")
        res, raw = super().run(v, **kw)
        bt = raw.get("boot")
        if bt:
            for d, r in zip(bt["draws"], bt["roster"]):
                if d["b"] == self.fail_b and d["status"] == "fitted":
                    d.update(status="failed", reason="injected selection error", selected_index=None)
                r["selected"] = d["status"] == "fitted"
                r["selection_ok"] = d["status"] == "fitted"
        return res, raw


def _boot_runner(session, B=4, chunk=1, cap=10_000):
    r = _runner(session, modes=("bootstrap",), B=B)
    r.chunk = chunk
    r.budget["cap"] = cap
    return r


@pytest.mark.parametrize("chunk, cap, draws, ledger, used, denied, status", [
    # exactly at a draw boundary, one draw per chunk: the next chunk is never dispatched
    (1, 4, ["fitted", "fitted"], ["fitted", "fitted", "not_run", "not_run"], 4, 0, "partial"),
    # inside draw 3 (cost 2: one fit left)
    (1, 5, ["fitted", "fitted", "budget"], ["fitted", "fitted", "budget", "not_run"], 5, 1, "partial"),
    # exactly at a boundary INSIDE a chunk: draw 2 is refused its first fit; chunk 2 is never dispatched
    (2, 2, ["fitted", "budget"], ["fitted", "budget", "not_run", "not_run"], 2, 1, "partial"),
    # a chunk boundary: the cap is used up by chunk 1 (draws 1, 2), chunk 2 never dispatched, nothing refused
    (2, 4, ["fitted", "fitted"], ["fitted", "fitted", "not_run", "not_run"], 4, 0, "partial"),
    # after the last draw: the whole allowance used, nothing refused - COMPLETE (AUD135-05)
    (1, 8, ["fitted"] * 4, ["fitted"] * 4, 8, 0, "complete"),
])
def test_b2_val_o01_budget_before_during_after_draw_boundaries(chunk, cap, draws, ledger, used, denied, status):
    v = _boot_runner(_MidDrawSession(), chunk=chunk, cap=cap).execute()
    assert v["status"] == status, v["problems"]
    assert [b["status"] for b in v["bootstrap"]] == draws
    assert [p["status"] for p in v["execution"]["parts"]] == ledger
    fb = v["fit_budget"]
    assert (fb["used"], fb["denied"], fb["counters_known"]) == (used, denied, True)
    assert not any("Partition verification failed" in p for p in v["problems"])
    assert v["partition"]["roster_verified"] is True and v["partition_identity"]
    assert PV.verify_record(v)["findings"] == []
    for b in v["bootstrap"]:
        if b["status"] == "budget":          # never a fitted / selected / estimated claim
            assert V._missing(b["selected_index"]) and V._missing(b["estimate"]) and b["reason"]
    # the replay covers exactly the committed chunks and carries their recorded counters
    sc = v["reproduce_script"]
    att = [a for a in v["execution"]["attempts"] if a["outcome"] == "committed"]
    assert sc.count("# ---- committed chunk") == len(att) == v["execution"]["chunks_committed"]
    assert "sx_rec_budget <- data.frame(`chunk` = c(" in sc
    assert f"`denied` = c({', '.join(str(a['denied']) + 'L' for a in att)})" in sc


def test_b2_val_o01_true_selection_error_inside_a_draw_still_fails():
    v = _boot_runner(_MidDrawSession(fail_b=2)).execute()
    assert v["status"] == "failed"
    assert any(f"[roster.selection] boot2: {OLD_MSG}" in p for p in v["problems"]), v["problems"]
    assert [p["status"] for p in v["execution"]["parts"]] == ["fitted", "uncommitted", "not_run", "not_run"]
    assert v["fit_budget"]["counters_known"] is False


def test_b2_val_o01_cancel_mid_draw_is_cancelled_not_partial():
    flag = {"stop": False}
    s = _MidDrawSession(kill_on="bootstrap 2-2", on_kill=lambda: flag.update(stop=True))
    v = _boot_runner(s, cap=5).execute(should_stop=lambda: flag["stop"])
    assert v["status"] == "cancelled"
    assert [p["status"] for p in v["execution"]["parts"]] == ["fitted", "uncommitted", "not_run", "not_run"]
    assert [b["status"] for b in v["bootstrap"]] == ["fitted"]
    assert v["fit_budget"]["used"] == 2 and v["fit_budget"]["counters_known"] is False
    assert v["reproduce_script"].count("# ---- committed chunk") == 1


# ================================================================ record tamper (pure Python)

@pytest.fixture(scope="module")
def mid_record():
    return _boot_runner(_MidDrawSession(), chunk=1, cap=5).execute()


def _tamper_fitted_everywhere(v):
    b = v["bootstrap"][2]
    b.update(status="fitted", reason="", selected_index=1, estimate=1.0)
    v["execution"]["parts"][2]["status"] = "fitted"
    v["failure_accounting"]["draws_fitted"] += 1


RECORD_TAMPERS = [
    ("draw_fitted", lambda v: v["bootstrap"][2].update(status="fitted", reason=""), "accounting.status"),
    ("ledger_fitted", lambda v: v["execution"]["parts"][2].update(status="fitted"), "accounting.status"),
    ("fitted_everywhere", _tamper_fitted_everywhere, "accounting.totals"),
    ("used_altered", lambda v: v["fit_budget"].update(used=4), "accounting.totals"),
    ("used_above_cap", lambda v: v["fit_budget"].update(used=6), "accounting.totals"),
    ("denied_zeroed", lambda v: v["fit_budget"].update(denied=0), "accounting.totals"),
    ("chunk_used_altered", lambda v: v["execution"]["attempts"][1].update(used=1), "accounting.totals"),
    ("counter_malformed", lambda v: v["fit_budget"].update(denied=True), "accounting.totals"),
    ("claimed_complete", lambda v: v.update(status="complete"), "accounting.status"),
]


@pytest.mark.parametrize("name, fn, check", RECORD_TAMPERS, ids=[t[0] for t in RECORD_TAMPERS])
def test_b2_val_o01_record_claiming_the_interrupted_draw_or_altering_counters_fails_verification(mid_record, name, fn,
                                                                                               check):
    assert PV.verify_record(mid_record)["verified"] is True
    v = copy.deepcopy(mid_record)
    fn(v)
    rep = PV.verify_record(v)
    assert rep["verified"] is False and check in {f["check"] for f in rep["findings"]}, rep["findings"]


# ================================================================ real R, end to end

def _gauss(tmp_path, n=200, seed=1):
    rng = np.random.default_rng(seed)
    x, g, z = rng.normal(size=n), rng.integers(0, 2, n), rng.normal(size=n)
    df = pd.DataFrame({"y": 1 + 0.5 * x + 0.3 * g + rng.normal(size=n), "x": x, "g": g.astype(float), "z": z})
    return _load(tmp_path, df, "b3val.csv")


@pytest.fixture(scope="module")
def gs(r_worker, tmp_path_factory):
    """A Gaussian main-effects search (3 candidates) and the fit cost of each of its 4 bootstrap draws, measured from an
    uncapped run with one draw per chunk; the planned selection visits all candidates, then refits the winner."""
    from statexplore.analysis.session import RSession

    tmp = tmp_path_factory.mktemp("b3val")
    ds = _gauss(tmp)
    run = _search(ds, tmp, outcome="y", family="gaussian")
    s = RSession(r_worker, tmp / "rs")
    cfg = V.ValidationConfig(target="rows", modes=["bootstrap"], pipeline="pipeline", rule="p", B=4, seed=3)

    def go(cap, chunk=1, setup_extra=""):
        r = V.ValidationRunner(s, ds, run, cfg)
        r.chunk, r.budget["cap"] = chunk, cap
        if setup_extra:
            base = r._setup
            r._setup = lambda: base() + "\n" + setup_extra
        return r.execute()
    full = go(100_000)
    assert full["status"] == "complete", full["problems"]
    cost = [a["used"] for a in full["execution"]["attempts"]]
    assert len(cost) == 4 and all(c >= 3 for c in cost), cost
    return {"tmp": tmp, "ds": ds, "run": run, "go": go, "cost": cost, "full": full}


def _assert_mid_partial(v, n_fitted, cap):
    assert v["status"] == "partial", v["problems"]
    assert not any("Partition verification failed" in p or "lower bound" in p for p in v["problems"]), v["problems"]
    fb = v["fit_budget"]
    assert fb["used"] == cap and fb["denied"] == 1 and fb["counters_known"] is True and fb["exhausted"] is True
    st = [b["status"] for b in v["bootstrap"]]
    assert st == ["fitted"] * n_fitted + ["budget"]
    bd = v["bootstrap"][-1]
    assert bd["reason"].startswith("fit budget") and not bd["selected"] and V._missing(bd["estimate"])
    assert bd["coef_status"] == "not_fitted"
    assert v["partition"]["roster_verified"] is True and v["partition_identity"]
    assert PV.verify_record(v)["findings"] == []
    stab = v["stability"]
    assert stab[0]["attempted"] == n_fitted + 1 and stab[0]["successful"] == n_fitted
    assert sum(r["selected"] for r in stab) == n_fitted


@pytest.mark.r
def test_b2_val_o01_mid_draw_selection_is_partial_with_exact_counters_and_replays(gs, tmp_path):
    """The beta.2 reproduction (Gaussian, B = 4, one draw per chunk): the cap runs out during draw 2's SELECTION."""
    c1, c2 = gs["cost"][:2]
    cap = c1 + c2 // 2                           # about half of draw 2's fits: the cap stops it inside the selection
    v = gs["go"](cap)
    _assert_mid_partial(v, 1, cap)
    assert [p["status"] for p in v["execution"]["parts"]] == ["fitted", "budget", "not_run", "not_run"]
    tr = pd.DataFrame(v["trace"])
    n2 = int((tr["part"] == "boot2").sum())      # candidates fully evaluated before the refusal (audit trace only)
    assert 1 <= n2 < len(v["candidates"]), n2
    folder = _export(v, gs["ds"], gs["run"], tmp_path / "exp")
    r, chk = _replay(folder)
    assert r.returncode == 0 and _failed(chk).empty, (_failed(chk).to_dict("records"), r.stderr[-2000:])
    assert "only its 2 committed part(s) of 4 planned were reproduced" in r.stdout
    for n in ("fit budget: the replayed chunks stopped by the hard cap are exactly the recorded ones",
              "fit budget: replayed fits within each chunk's recorded allowance (all of it where the cap stopped the chunk)",
              "replay scope: replayed statuses equal the committed statuses", "bootstrap draws: status"):
        assert (chk.loc[chk["check"] == n, "status"] == "PASS").any(), n
    # archive tamper: the interrupted draw claimed fitted (results file / ledger) fails a named replay check
    for fname, check in (("bootstrap_results.csv", "bootstrap draws: status"),
                         ("execution_ledger.csv", "execution ledger: status")):
        def t(m, fname=fname):
            _edit_csv(m / fname, lambda d: d.assign(status=["fitted" if (x == "budget") else x for x in d["status"]]))
        r2, chk2 = _replay(folder, tamper=t, name=f"tamper_{fname[:-4]}")
        assert r2.returncode == 1 and check in set(_failed(chk2)["check"]), _failed(chk2).to_dict("records")


@pytest.mark.r
def test_b2_val_o01_refit_refused_after_a_completed_selection_is_partial(gs):
    """The cap runs out exactly at draw 2's final refit (its selection completed): PARTIAL, as at beta.2."""
    c1, c2 = gs["cost"][:2]
    cap = c1 + c2 - 1
    v = gs["go"](cap)
    _assert_mid_partial(v, 1, cap)


@pytest.mark.r
def test_b2_val_o01_boundaries_inside_a_chunk_and_after_the_last_draw(gs):
    c = gs["cost"]
    v = gs["go"](c[0], chunk=2)          # draw 2 is refused its very first fit inside chunk 1
    _assert_mid_partial(v, 1, c[0])
    v = gs["go"](c[0], chunk=1)          # same cap at a chunk boundary: nothing refused, the rest never dispatched
    assert v["status"] == "partial" and v["fit_budget"]["denied"] == 0 and v["fit_budget"]["used"] == c[0]
    assert [p["status"] for p in v["execution"]["parts"]] == ["fitted", "not_run", "not_run", "not_run"]
    v = gs["go"](sum(c))                 # exactly the whole allowance: COMPLETE with at_cap
    assert v["status"] == "complete" and v["fit_budget"]["at_cap"] is True and v["fit_budget"]["denied"] == 0
    assert [b["selected_key"] for b in v["bootstrap"]] == [b["selected_key"] for b in gs["full"]["bootstrap"]]


@pytest.mark.r
def test_b2_val_o01_genuine_selection_error_inside_a_draw_still_fails(gs):
    """Fault injection: candidate scoring raises a (non-budget) error inside draw 2's selection only."""
    inj = ('sx_b3_score0 <- sx_val_score\nsx_val_score <- function(a) { if (identical(sx_dd_ctx(), "boot2")) '
           'stop("injected selection error"); sx_b3_score0(a) }\n'
           'sx_dd_ctx <- function() if (!is.null(rownames(sx_dd)) && startsWith(rownames(sx_dd)[1], "b2.")) "boot2" else ""')
    v = gs["go"](100_000, setup_extra=inj)
    assert v["status"] == "failed", v["problems"]
    assert any(f"[roster.selection] boot2: {OLD_MSG}" in p for p in v["problems"]), v["problems"]
    assert [p["status"] for p in v["execution"]["parts"]] == ["fitted", "uncommitted", "not_run", "not_run"]


@pytest.mark.r
def test_b2_val_o01_multinomial_mid_draw_partial_estimand_unavailable_and_replay(r_worker, tmp_path):
    """OD-B2-01 interplay: a multinomial validation stopped inside draw 2 stays PARTIAL, its coefficient estimands stay
    explicitly UNAVAILABLE (fitted draw) / not_fitted (budget draw), and the committed scope replays."""
    from statexplore.analysis.session import RSession
    from tests.test_b2_val import _data

    ds, _ = _data(tmp_path, n=200)
    run = _search(ds, tmp_path, outcome="y", family="multinomial", reference=ds.levels("y")[-1])
    s = RSession(r_worker, tmp_path / "rs")
    cfg = V.ValidationConfig(target="rows", modes=["bootstrap"], pipeline="pipeline", rule="p", B=3, seed=3)
    r0 = V.ValidationRunner(s, ds, run, cfg)
    r0.chunk = 1
    c1 = r0.execute()["execution"]["attempts"][0]["used"]
    r = V.ValidationRunner(s, ds, run, cfg)
    r.chunk, r.budget["cap"] = 1, c1 + 1
    v = r.execute()
    _assert_mid_partial(v, 1, c1 + 1)
    assert v["bootstrap"][0]["coef_status"] == "unavailable" and V.estimand_availability(v)["status"] == "unavailable"
    rr, chk = _replay(_export(v, ds, run, tmp_path / "exp"))
    assert rr.returncode == 0 and _failed(chk).empty, (_failed(chk).to_dict("records"), rr.stderr[-2000:])


def test_b2_val_o01_generated_r_parses(tmp_path):
    """The changed R builder code (R_VALIDATE with sx_val_boot; a generated replay with the budget block) parses in R."""
    from tests.test_v136 import rscript

    v = _boot_runner(_MidDrawSession(), chunk=1, cap=5).execute()
    p = tmp_path / "s.R"
    p.write_text(V.R_VALIDATE, encoding="utf-8")
    q = tmp_path / "r.R"
    q.write_text(v["reproduce_script"], encoding="utf-8")
    code = (f'invisible(parse(file = "{q.as_posix()}")); '
            f'invisible(parse(file = "{p.as_posix()}")); cat("PARSE OK\\n")')
    res = rscript(code, tmp_path)
    assert res.returncode == 0 and "PARSE OK" in res.stdout, res.stderr[-3000:]


@pytest.mark.parametrize("fixture", ["b2_val/beta1_multinomial_bootstrap_validation.sxp",
                                     "pb_val/a7_workflow_b_mmrm_validation.sxp",
                                     # OWN-160-14: sanitized replacements of the v1.3.4 fixtures (same records)
                                     "v160/OWN160_14_sanitized/StatExplore_Test50S_Reproducibility.sxp",
                                     "v160/OWN160_14_sanitized/StatExplore_Test52S_Persistence.sxp"])
def test_b2_val_o01_historical_records_unchanged_and_pass_the_ledger_and_budget_checks(fixture, tmp_path):
    """Records written by earlier versions (beta.1 / alpha.7 / v1.3.4 producers) are read unchanged and the new
    ledger-status and fit-budget consistency checks raise nothing on them (no execution ledger = nothing to compare)."""
    import hashlib
    import shutil

    from statexplore.core.project import Project

    src = Path(__file__).parent / "fixtures" / fixture
    sha = hashlib.sha256(src.read_bytes()).hexdigest()
    p = tmp_path / "h.sxp"
    shutil.copyfile(src, p)
    proj = Project.open(p)
    runs = [v for s in proj.searches for v in (getattr(s, "validation_runs", None) or [])]
    for v in runs:
        before = copy.deepcopy(v)
        new = [f for f in PV.verify_accounting(v) if f.check in ("accounting.status", "accounting.totals")
               and (f.part == "fit_budget" or "execution ledger" in f.detail or "COMPLETE" in f.detail)]
        assert new == [], (fixture, new)
        assert v == before
    assert hashlib.sha256(src.read_bytes()).hexdigest() == sha
