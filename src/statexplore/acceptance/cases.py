"""Acceptance cases I and 55-61 + owner diagnostic D (see the package docstring for the execution kinds). Settings follow
docs/v1.3.6/manual_acceptance_v1.3.6.md; expected values are the owner's recorded references (prompt section 2) or are
computed here by an independent oracle (R, or a separate log-domain implementation). Fixtures are synthetic (no private
data) and are the verified staged copies of the release-pinned set (AUD136-04).

v1.4.0-alpha.1 (AUD136-03): every check has a STABLE id `(case, check_id)` declared in `contract.INVENTORY`; display
names may carry run-specific details (bootstrap B, measured times, result ids) but the id never does, and dynamic
identifiers (result ids, export folders) are recorded in the `evidence` field and verified against the actual result
they name. Negative controls are credited only for a nonzero exit WITH the named failing check (a crash or an unrelated
failure is not a rejection)."""
from __future__ import annotations

import json
import math
import shutil
import subprocess
import threading
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

S55L = dict(outcome="y", candidates=["x1", "x3", "x2"], family="gaussian", strategy="focal", covariate_mode="focal",
            max_predictors=2, workers=1, max_models=None, max_minutes=None)
S51C = dict(outcome="TestScore", candidates=["Sleep", "Anxiety", "Attendance"], required=["Time", "Gender"],
            participant="StudentID", time="Time", cluster="School", structure="rs", strategy="combinations",
            include_main=True, max_order=3, max_predictors=5, family="gaussian", workers=2, max_models=None,
            max_minutes=None, study="longitudinal")
EXACT_SPLIT = "split manifest: participant and cluster keys are the exact recorded identities (fit-time unit map)"
EXACT_DRAW = ("bootstrap draw manifest: original participant and cluster keys are the exact recorded identities "
              "(fit-time unit map)")


def _settings(**kw):
    from ..discovery.space import SearchSettings

    return SearchSettings(**kw)


def _search(d, **kw):
    from ..discovery import engine

    run = engine.create_run(d, _settings(**kw))
    engine.execute(run, d)
    return run


def _imp(ctx, name, **kw):
    from ..core.importers import import_file

    return import_file(ctx.fx(name), **kw)


def _folder(files) -> Path:
    return Path(next(f for f in files if Path(f).name == "bundle_inventory.json")).parent


def _session(ctx, w, name="s"):
    from ..analysis.session import RSession

    return RSession(w, ctx.dir(name))


def _reproduce(ctx, folder: Path, label: str) -> tuple[int, pd.DataFrame | None, str]:
    """Run the exported script; the check table is None when the script produced none (crash, syntax error)."""
    chk = folder / "validation_check_results.csv"
    chk.unlink(missing_ok=True)
    r = ctx.run_r(folder, "validation_reproduce.R")
    tab = pd.read_csv(chk, keep_default_na=False, dtype=str) if chk.is_file() else None
    return r.returncode, tab, r.stdout + r.stderr


def _edit(folder: Path, fname: str, fn) -> None:
    df = pd.read_csv(folder / fname, dtype=str, keep_default_na=False)
    fn(df)
    df.to_csv(folder / fname, index=False, lineterminator="\n")


def rejection(rc: int, tab: pd.DataFrame | None, required: list[str], prefix: bool = False) -> tuple[bool, str]:
    """A tamper is REJECTED for the right reason only when the script exits nonzero AND wrote a complete check table
    (unique check names) AND every required check is a FAIL (exact name, or name prefix when `prefix`)."""
    if rc == 0:
        return False, "exit 0 (accepted)"
    if tab is None or tab.empty:
        return False, f"exit {rc} without a check table (crash, not a verified rejection)"
    if tab["check"].duplicated().any():
        return False, "duplicate check names in the table"
    fails = set(tab.loc[tab["status"] == "FAIL", "check"])
    miss = [c for c in required if not (any(f.startswith(c) for f in fails) if prefix else c in fails)]
    return (not miss), ("named failures present: " + "; ".join(required) if not miss else
                        "required failing check(s) not failed: " + "; ".join(miss))


def clean_replay(rc: int, tab: pd.DataFrame | None) -> tuple[bool, str]:
    if tab is None or tab.empty:
        return False, f"exit {rc}, no check table"
    n_fail = int((tab["status"] == "FAIL").sum())
    return rc == 0 and n_fail == 0 and not tab["check"].duplicated().any(), \
        f"exit {rc}, {len(tab)} checks, {n_fail} FAIL"


# ---- independent log-domain multiplicity oracle (not the app's engine.log_bh / log_holm) ----------------------------

def oracle_log_bh(lp: list[float]) -> list[float]:
    m = len(lp)
    order = sorted(range(m), key=lambda i: lp[i])
    out = [0.0] * m
    run = 0.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        run = min(run, lp[i] + math.log(m) - math.log(rank)) if rank < m else min(0.0, lp[i])
        out[i] = min(run, 0.0)
    return out


def oracle_log_holm(lp: list[float]) -> list[float]:
    m = len(lp)
    order = sorted(range(m), key=lambda i: lp[i])
    out = [0.0] * m
    run = -math.inf
    for rank, i in enumerate(order, start=1):
        run = max(run, lp[i] + math.log(m - rank + 1))
        out[i] = min(run, 0.0)
    return out


def adjusted_oracle_ok(tf: pd.DataFrame, correction: str) -> tuple[bool, str]:
    """Every in-family test's adjusted log p equals the independent per-family adjustment (abs 1e-9 on the log scale)."""
    fam = tf[tf["in_family"]]
    worst = 0.0
    sizes = {}
    for ttype, g in fam.groupby("test_type"):
        lp = [float(x) for x in g["log_p"]]
        want = oracle_log_bh(lp) if correction == "BH" else oracle_log_holm(lp)
        got = [float(x) for x in g["log_p_adj"]]
        worst = max([worst] + [abs(a - b) for a, b in zip(want, got)])
        sizes[ttype] = (len(g), int(g["family_size"].iloc[0]))
    ok = worst <= 1e-9 and all(a == b for a, b in sizes.values())
    return ok, f"max |log difference| {worst:.3g}; family sizes (tests, recorded) {sizes}"


# ---- I: realized analysis-view identity (AUD136-01) -------------------------------------------------------------------

class _CtlWorker:
    """Controlled worker (no R) for the reuse / failure paths; `fail_on` makes a read or prepare step raise."""

    def __init__(self):
        self.alive, self.generation, self.calls, self.fail_on = True, 1, [], None

    def run(self, code, **kw):
        if self.fail_on and self.fail_on in code:
            raise RuntimeError("controlled failure")
        self.calls.append(code)


def case_identity(ctx) -> None:
    """Realized analysis-view identity and worker reuse (AUD136-01): same nominal holdout spec with different realized
    masks in both orders, worker reload, failed read / prepare, provenance binding, equivalent reimport, view changes,
    enforced raw immutability, save / reopen, schema-3 records, and real-R one-sample t on each realized view vs an
    independent R t.test on the exact CSV the worker read."""
    from ..analysis.builders import BY_KEY
    from ..analysis.framework import run_analysis
    from ..analysis.session import RSession
    from ..core.dataset import HoldoutSpec
    from ..core.derive import DerivedSpec, FilterSpec
    from ..core.identity import IDENTITY_SCHEMA, content_id, view_id
    from ..core.importers import import_file
    from ..core.project import Project

    f = ctx.dir("data") / "scores.csv"
    f.write_text("score\n" + "\n".join(map(str, range(1, 21))) + "\n", encoding="utf-8")

    def mk(mask_seed: int = 1):
        d = import_file(f)
        d.set_holdout(HoldoutSpec(0.25, 1))
        if mask_seed != 1:      # controlled: same nominal spec (seed 1), the realized mask of another seed
            o = import_file(f)
            o.set_holdout(HoldoutSpec(0.25, mask_seed))
            d._holdout_mask = o._holdout_mask.copy()
        return d
    a, b = mk(1), mk(2)
    pre = (content_id(a) == content_id(b), a.holdout.to_dict() == b.holdout.to_dict(),
           not a.holdout_labels().equals(b.holdout_labels()),
           round(float(a.analysis_frame()["score"].mean()), 10), round(float(b.analysis_frame()["score"].mean()), 10))
    ctx.check("I.control.precondition", "controlled probe: same content and nominal spec, different realized mask, "
              "training means 10.2 / 10.8", (True, True, True, 10.2, 10.8), pre)
    ab = (view_id(a), view_id(b))
    ba = (view_id(b), view_id(a))
    ctx.check("I.view.differs.ab", "view identities differ (a then b)", True, ab[0] != ab[1])
    ctx.check("I.view.differs.ba", "view identities differ (b then a), order-independent", True,
              ba[1] != ba[0] and (ba[1], ba[0]) == ab)
    ctx.check("I.prepare.differs", "worker prepare signatures differ", True,
              RSession._metadata_signature(a) != RSession._metadata_signature(b))
    a2 = mk(1)
    ctx.check("I.view.same.repeat_reimport", "same view repeated and an equivalent reimport: same identity", (True, True),
              (view_id(a) == view_id(a), view_id(a2) == view_id(a)))
    v_f, v_d, v_c = mk(1), mk(1), mk(1)
    v_f.add_filter(FilterSpec(variable="score", op=">", value=2))
    v_d.add_derived(DerivedSpec(name="sq", op="square", sources=["score"]))
    v_c.set_variable_field("score", "measure", "ordinal")
    ctx.check("I.view.changes", "filter / derived variable / coding change each give a new identity", True,
              len({view_id(x) for x in (a, v_f, v_d, v_c)}) == 4)
    r = ctx.dir("data") / "reversed.csv"
    r.write_text("score\n" + "\n".join(map(str, range(20, 0, -1))) + "\n", encoding="utf-8")
    rev = import_file(r)
    rev.set_holdout(HoldoutSpec(0.25, 1))
    ctx.check("I.view.row_order", "same values in another row order: other content and view identity", (True, True),
              (content_id(rev) != content_id(a), view_id(rev) != view_id(a)))
    try:
        a2.raw.iloc[0, 0] = 99
        refused, still = False, view_id(a2) == view_id(a)
    except (ValueError, TypeError) as e:
        refused, still = "read-only" in str(e) or isinstance(e, TypeError), view_id(a2) == view_id(a)
    # refused (numpy buffers are read-only) -> identity unchanged; or, when pandas copy-on-write replaced the storage
    # (a live column view existed), the identity follows the new values - never a stale identity
    ctx.check("I.raw.inplace_refused", "in-place edit of imported values is refused, or re-identified (never stale)",
              True, (refused and still) or (not refused and not still), evidence=f"refused={refused}")
    # AUD140A1-01 (alpha.2): no writeable alias of the installed values - not the column Series cached at import (the
    # auditor's path), not an array of the frame handed to the Dataset; every buffer read-only along its base chain
    from ..core import identity as _ident
    from ..core.dataset import Dataset

    m, ref = mk(1), mk(1)
    m_id = content_id(m)
    try:
        m.raw["score"].to_numpy()[0] = 99
        alias_refused = False
    except ValueError:
        alias_refused = True
    ctx.check("I.raw.alias_refused", "write through the imported column's numpy array is refused; values and "
              "identity unchanged", (True, True, True),
              (alias_refused, m.raw.equals(ref.raw), content_id(m) == m_id))
    bufs = _ident._numpy_buffers(_ident._storage(m.raw))
    ctx.check("I.raw.buffers_read_only", "every numpy buffer of the installed frame is read-only along its base chain",
              True, bool(bufs) and all(_ident._read_only(x) for x in bufs), evidence=f"buffers={len(bufs)}")
    handed = ref.raw.copy(deep=True)
    pre_alias = handed["score"].to_numpy()
    inst = Dataset(handed, list(ref.variables.values()), ref.source)
    inst_id = content_id(inst)
    if pre_alias.flags.writeable:
        pre_alias[0] = 99
    handed.iloc[1, 0] = 98
    ctx.check("I.raw.alias_before_install", "edits through the frame handed to a Dataset (and an array taken before) "
              "never reach the installed values", (True, True), (inst.raw.equals(ref.raw), content_id(inst) == inst_id))
    # worker reuse with a controlled worker: reuse only for the same realized view
    w = _CtlWorker()
    s = RSession(w, ctx.dir("ctl"))
    s.ensure_data(a)
    n1 = len(w.calls)
    s.ensure_data(a)
    n2 = len(w.calls)
    csv_a = (ctx.dir("ctl") / "data.csv").read_bytes()
    s.ensure_data(b)
    n3 = len(w.calls)
    csv_b = (ctx.dir("ctl") / "data.csv").read_bytes()
    ctx.check("I.worker.reuse_and_reload", "same view reused (no call); other realized view reloads and rewrites the CSV",
              (2, 2, 4, True), (n1, n2, n3, csv_a != csv_b))
    w.generation = 2
    s.ensure_data(b)
    ctx.check("I.worker.generation", "a new worker generation reloads", 6, len(w.calls))
    try:
        s.provenance(a, "x")
        prov_refused = False
    except RuntimeError:
        prov_refused = True
    ctx.check("I.provenance.bound", "provenance is refused for a view the worker was not synchronized with", True,
              prov_refused)
    for step, marker in (("read", "read.csv"), ("prepare", "dat <-")):
        w2 = _CtlWorker()
        s2 = RSession(w2, ctx.dir(f"fail_{step}"))
        s2.ensure_data(a)
        w2.fail_on = marker
        try:
            s2.ensure_data(b)
            raised = False
        except RuntimeError:
            raised = True
        state = (raised, s2.bound is None, s2._signature is None)
        w2.fail_on = None
        before = len(w2.calls)
        s2.ensure_data(a)
        ctx.check(f"I.worker.failed_{step}", f"failed {step}: no signature claims the data; the next call reloads",
                  (True, True, True, True), state + (len(w2.calls) > before,))
    # save / reopen keeps the identity; a schema-3 (v1.3.6) record is not verified
    pr = Project(mk(1))
    pth = ctx.dir("proj") / "i.sxp"
    pr.save(pth)
    re_ = Project.open(pth)
    ctx.check("I.project.reopen", "save / reopen: same view identity", view_id(pr.dataset), view_id(re_.dataset))
    from ..discovery import engine

    d55 = _imp(ctx, "StatExplore_Test55L_LegacyUnderflow.csv")
    r3 = engine.create_run(d55, _settings(**S55L))
    fresh = r3.compatibility()
    r3.identity_schema = 3                    # a v1.3.6 record: realized identity computed through the removed memo
    why3 = r3.compatibility()
    ctx.check("I.schema.legacy3", "identity schema 4; a schema-3 (v1.3.6) record is unverified (no resume / cache)",
              (4, "", True), (IDENTITY_SCHEMA, fresh, "identity schema 3" in why3 and bool(why3)))
    # real R: one-sample t on each realized view; independent t.test on the exact CSV the worker read
    w3 = ctx.worker()
    got = []
    try:
        sess = _session(ctx, w3, "t_real")
        for label, d in (("a", a), ("b", b), ("a_again", a)):
            res, _ = run_analysis(sess, d, BY_KEY["t_one_sample"], {"dependent": ["score"]}, {})
            keep = ctx.dir("t_inputs") / f"{label}.csv"
            shutil.copyfile(ctx.dir("t_real") / "data.csv", keep)
            t = next(t for t in res.tables if t.name == "One-sample t-test")
            row = dict(zip(t.columns, t.rows[0]))
            got.append((label, keep, row, res.values["analysis_provenance"]["input_sha256"]))
    finally:
        w3.stop()
    paths = ", ".join(f'"{k.as_posix()}"' for _, k, _, _ in got)
    o = ctx.oracle(f"""for (f in c({paths})) {{ d <- utils::read.csv(f, colClasses = "character")
  x <- as.numeric(d[[1]][d$sx_split == "train"]); tt <- stats::t.test(x)   # column 1 = score (alias)
  cat(sprintf("%.15g %.15g %.15g %.15g %.15g %d %s\\n", mean(x), tt$statistic, tt$parameter, tt$conf.int[1],
              tt$conf.int[2], length(x), paste(which(d$sx_split == "train"), collapse = "|"))) }}""", "o_identity_t")
    ref = [ln.split() for ln in o.stdout.strip().splitlines()]
    for (label, keep, row, sha), rr in zip(got, ref):
        m, t, df, lo, hi, n = map(float, rr[:6])
        ok = all(abs(float(row[k]) - v) <= 1e-9 * max(1, abs(v)) for k, v in
                 (("mean", m), ("t", t), ("ci_low", lo), ("ci_high", hi))) and int(row["n"]) == int(n) == 15
        from .integrity import sha256_file

        ctx.check(f"I.realR.t.{label}", f"real R t on realized view {label} = independent t.test on the exact worker CSV "
                  f"(mean {m:.4g})", True, ok and sha256_file(keep) == sha, tol="rel 1e-9", kind="app+R",
                  evidence=f"train rows {rr[6]}; input sha {sha[:12]}")
    want_rows = [sorted(int(i) + 1 for i in np.flatnonzero(~d._holdout_mask.to_numpy())) for d in (a, b, a)]
    ctx.check("I.realR.sample_ids", "training row ids of each fit = the realized mask of that view (a, b, a)",
              [ "|".join(map(str, w)) for w in want_rows], [rr[6] for rr in ref], kind="app+R")
    ctx.check("I.realR.means", "means 10.2 / 10.8 / 10.2 (no stale worker data)", [10.2, 10.8, 10.2],
              [round(float(rr[0]), 10) for rr in ref], kind="app+R")


# ---- 55 ---------------------------------------------------------------------------------------------------------------

def _zero(col):
    return lambda df: df.__setitem__(col, ["0" + x for x in df[col]])


def case_55(ctx) -> None:
    """Extreme probabilities, bootstrap and reproduction (55L legacy tails, 51C tails + AMD bootstrap, exported
    reproduction with tamper / partial replay, exact manifest identity negative controls AUD136-02)."""
    from ..discovery import engine
    from ..discovery import validate as V

    d = _imp(ctx, "StatExplore_Test55L_LegacyUnderflow.csv")
    run = _search(d, **S55L)
    tf = engine.tests_frame(run, interpret=False)
    o = ctx.oracle(f"""d <- utils::read.csv("{ctx.fx('StatExplore_Test55L_LegacyUnderflow.csv').as_posix()}")
one <- function(a, b) {{ f1 <- stats::lm(stats::reformulate(c(a, b, paste0(a, ":", b)), "y"), d)
  f0 <- stats::lm(stats::reformulate(c(a, b), "y"), d); A <- stats::anova(f0, f1)
  stats::pf(A$F[2], A$Df[2], A$Res.Df[2], lower.tail = FALSE, log.p = TRUE) / log(10) }}
cat(sprintf("%.10f", c(one("x1", "x3"), one("x1", "x2"), one("x3", "x2"))), sep = "\\n")""", "o55l")
    want = [float(x) for x in o.stdout.split()]
    for idx in (0, 1, 2):
        got = tf.loc[tf["idx"] == idx, "log10_p"].iloc[0]
        ctx.close(f"55.L.log10p.{idx}", f"55L #{idx} log10 p (lm + pf log.p oracle)", want[idx], float(got),
                  1e-6 * max(1, abs(want[idx])))
    rk = engine.discovery_ranking(tf)
    ctx.check("55.L.ranking", "55L ranking by log tail: #1 (x1 x x2) first, #0 second", [1, 0],
              [int(x) for x in rk["idx"][:2]])
    ctx.check("55.L.underflow", "55L both p underflow to 0 but log tails differ", True,
              bool((tf.loc[tf["idx"].isin([0, 1]), "p"] == 0).all() and want[1] < want[0] < -300))
    w = ctx.worker()
    try:
        sess = _session(ctx, w)
        cfg = V.ValidationConfig(target="rows", modes=["holdout", "cv", "bootstrap"], k=2, B=2 if ctx.quick else 3,
                                 seed=7, max_fits=100_000)
        v = V.ValidationRunner(sess, d, run, cfg).execute()
        ctx.check("55.L.val.status", "55L AMD validation status", "complete", v["status"], kind="app+R")
        ctx.check("55.L.val.selects", "55L every part selects #1 (training log tail)", True,
                  all(f["selected_index"] == 1 for f in v["folds"]) and all(b["selected_index"] == 1 for b in v["bootstrap"]),
                  kind="app+R")
        dst = ctx.dir("export ü é")
        f = _folder(V.export(v, str(dst), ds=d, include_data=True, run=run))
        rc, tab, out = _reproduce(ctx, f, "clean")
        ok, why = clean_replay(rc, tab)
        ctx.check("55.L.repro.clean", "55L exported reproduction: exit 0, complete check table, no FAIL", True, ok,
                  kind="script-R", evidence=why)
        ctx.check("55.L.repro.exact_identity_checks", "55L clean reproduction verifies exact manifest identity (named "
                  "checks present and PASS)", True, tab is not None and all(
                      (tab.loc[tab["check"] == c, "status"] == "PASS").any() for c in (EXACT_SPLIT, EXACT_DRAW)),
                  kind="script-R")
        ctx.check("55.L.repro.complete", "55L reproduction says complete", True,
                  "The complete validation was reproduced" in out, kind="script-R")
        tampers = [
            ("55.L.tamper.predictions", "predictions.csv",
             [("predictions.csv", lambda df: df.__setitem__("predicted", [repr(float(df["predicted"][0]) + 0.01)]
                                                           + list(df["predicted"][1:])))], ["predictions: predicted"]),
            ("55.L.tamper.stability", "stability.csv",
             [("stability.csv", lambda df: df.__setitem__("estimate_median", ["100" if x else x for x in df["estimate_median"]]))],
             ["stability (recomputed from the reproduced draws and the declared pool): estimate_median"]),
            ("55.L.tamper.ledger", "execution_ledger.csv",
             [("execution_ledger.csv", lambda df: df.__setitem__("status", ["failed"] + list(df["status"][1:])))],
             ["execution ledger: status"]),
            # AUD136-02: identity controls (the audit's consistent relabel: every split AND draw label prefixed "0")
            ("55.L.id.relabel", "consistent leading-zero relabel of split + draw manifests",
             [("split_manifest.csv", _zero("participant")), ("bootstrap_draws.csv", _zero("original_participant"))],
             [EXACT_SPLIT, EXACT_DRAW, "split manifest: participant", "bootstrap draw manifest: original_participant"]),
            ("55.L.id.merge", "two participants merged in the split manifest",
             [("split_manifest.csv", lambda df: df.__setitem__("participant", [df["participant"][1]] + list(df["participant"][1:])))],
             [EXACT_SPLIT, "split manifest: participant keys identify the analysed participants"]),
            ("55.L.id.one_field", "one original participant label altered in the draw manifest",
             [("bootstrap_draws.csv", lambda df: df.__setitem__("original_participant", ["0" + df["original_participant"][0]]
                                                               + list(df["original_participant"][1:])))],
             [EXACT_DRAW, "bootstrap draw manifest: original_participant"]),
            ("55.L.id.missing_row", "one split manifest row removed",
             [("split_manifest.csv", lambda df: df.drop(index=0, inplace=True))], ["split manifest: same rows"]),
            ("55.L.id.duplicate_row", "one split manifest row duplicated",
             [("split_manifest.csv", lambda df: df.loc.__setitem__(len(df), df.iloc[0]))],
             ["split manifest: unique keys (app)"]),
            ("55.L.id.extra_row", "an unexpected row added to the split manifest",
             [("split_manifest.csv", lambda df: df.loc.__setitem__(len(df), ["holdout", "holdout", "1", "999999",
                                                                                "999999", "", "0"]))],
             ["split manifest: same rows"]),
        ]
        for cid, what, edits, need in tampers:
            t = f.parent / f"tamper_{cid.split('.')[-1]}"
            shutil.copytree(f, t)
            for fname, fn in edits:
                _edit(t, fname, fn)
            rc2, tab2, _ = _reproduce(ctx, t, cid)
            ok2, why2 = rejection(rc2, tab2, need, prefix=False)
            ctx.check(cid, f"55L {what}: exit 1 naming {need[0]}", True, ok2, kind="script-R", evidence=why2)
        # a deliberate syntax error is a crash, never credited as a statistical corruption rejection
        t = f.parent / "control_syntax_error"
        shutil.copytree(f, t)
        p = t / "validation_reproduce.R"
        p.write_text(p.read_text(encoding="utf-8") + "\nthis is ( not R\n", encoding="utf-8")
        (t / "validation_check_results.csv").unlink(missing_ok=True)
        rc3 = ctx.run_r(t, "validation_reproduce.R").returncode
        chk3 = t / "validation_check_results.csv"     # R evaluates sequentially: the (all-PASS) table may exist
        tab3 = pd.read_csv(chk3, keep_default_na=False, dtype=str) if chk3.is_file() else None
        ok3, why3 = rejection(rc3, tab3, [EXACT_SPLIT])
        ctx.check("55.L.control.syntax_error", "55L syntax-error control: nonzero exit but NOT credited as a rejection",
                  (True, False), (rc3 != 0, ok3), kind="script-R", evidence=why3)
        # partial replay (AUD135-04): cancel after the first chunk
        calls = {"n": 0}

        def stop():
            calls["n"] += 1
            return calls["n"] > 1
        pv = V.ValidationRunner(sess, d, run, V.ValidationConfig(target="rows", modes=["holdout", "cv"], k=2, seed=11,
                                                                 max_fits=100_000)).execute(should_stop=stop)
        ctx.check("55.L.partial.status", "55L cancelled validation: status and committed parts", ("cancelled", 1, 3),
                  (pv["status"], pv["execution"]["committed_parts"], pv["execution"]["planned_parts"]), kind="app+R")
        pf = _folder(V.export(pv, str(ctx.dir("partial")), ds=d, include_data=True, run=run))
        rc4, tab4, out4 = _reproduce(ctx, pf, "partial")
        ctx.check("55.L.partial.repro", "55L partial reproduction exits 0 and reports 1 of 3 parts, not complete", True,
                  clean_replay(rc4, tab4)[0] and "1 of 3 planned parts committed" in out4
                  and "complete validation was reproduced" not in out4, kind="script-R")
        # 51C tails + AMD bootstrap (new clusters, whole pipeline); separate multiplicity families
        d51 = _imp(ctx, "StatExplore_Test51C_ThreeWayInteraction.csv")
        r51 = _search(d51, **S51C)
        t51 = engine.tests_frame(r51)
        ctx.check("55.C.counts", "51C candidates / tests", (18, 48), (len(r51.rows), len(t51)), kind="app+R")
        cols = set(t51.columns)
        need_cols = {"idx", "test_type", "log10_p", "log_p", "log_p_adj", "family_size", "in_family"}
        ctx.check("55.C.schema", "51C tests frame has the family / log-domain columns", [], sorted(need_cols - cols))
        t17 = t51[t51["idx"] == 17]
        types17 = sorted(t17["test_type"].tolist())
        ctx.check("55.C.17.types", "51C #17 has exactly one whole-model and one joint test", True,
                  types17.count("overall") == 1 and types17.count("joint_interaction") == 1)

        def lp(tt):
            s = t17.loc[t17["test_type"] == tt, "log10_p"]
            return float(s.iloc[0]) if len(s) == 1 else None
        ctx.close("55.C.overall.log10p", "51C #17 whole-model log10 p", -485.200773, lp("overall"), 0.05)
        ctx.close("55.C.joint.log10p", "51C #17 joint log10 p", -419.542529, lp("joint_interaction"), 0.05)
        fam = t51[t51["in_family"]]
        sizes = fam.groupby("test_type").size().to_dict()
        rec = fam.groupby("test_type")["family_size"].first().astype(int).to_dict()
        ctx.check("55.C.family.denominators", "51C whole-model and joint tests are separate families with their own "
                  "denominators (recorded size = tests of that type)", (True, True, sizes),
                  ("overall" in sizes and "joint_interaction" in sizes, rec == sizes, rec), kind="app+R")
        ok, why = adjusted_oracle_ok(t51, r51.settings.correction)
        ctx.check("55.C.family.adjusted_oracle", f"51C adjusted log p per family = independent log-domain "
                  f"{r51.settings.correction}", True, ok, tol="abs 1e-9 (log scale)", kind="app+R", evidence=why)
        B = 3 if ctx.quick else 20
        v51 = V.ValidationRunner(sess, d51, r51, V.ValidationConfig(target="cluster", modes=["bootstrap"], B=B, seed=133,
                                                                    max_fits=100_000)).execute()
        ctx.check("55.C.boot", f"51C bootstrap selects #17 in {B}/{B} draws, complete", (B, "complete"),
                  (sum(1 for b in v51["bootstrap"] if b["selected_index"] == 17), v51["status"]), kind="app+R")
        f51 = _folder(V.export(v51, str(ctx.dir("51C export ü")), ds=d51, include_data=True, run=r51))
        rc5, tab5, out5 = _reproduce(ctx, f51, "51C")
        ctx.check("55.C.repro", "51C exported reproduction exits 0, no FAIL, complete", True,
                  clean_replay(rc5, tab5)[0] and "The complete validation was reproduced" in out5, kind="script-R",
                  evidence=clean_replay(rc5, tab5)[1])
        # composite (cluster, participant) identity: consistent relabel of clusters, and of within-cluster ids
        for cid, what, col, fn in (
                ("55.C.id.cluster_relabel", "consistent cluster relabel in the draw manifest", "original_cluster",
                 lambda x: x.replace("('c', ", "('c', 'X")),
                ("55.C.id.participant_relabel", "consistent participant relabel in the draw manifest",
                 "original_participant", lambda x: x.replace("'id', ", "'id', 'X"))):
            t = f51.parent / f"tamper_{cid.split('.')[-1]}"
            shutil.copytree(f51, t)
            _edit(t, "bootstrap_draws.csv", lambda df, c=col, g=fn: df.__setitem__(c, [g(x) for x in df[c]]))
            rc6, tab6, _ = _reproduce(ctx, t, cid)
            ok6, why6 = rejection(rc6, tab6, [EXACT_DRAW, f"bootstrap draw manifest: {col}"])
            ctx.check(cid, f"51C {what}: exit 1 naming the exact identity check", True, ok6, kind="script-R",
                      evidence=why6)
    finally:
        w.stop()


# ---- 56 ---------------------------------------------------------------------------------------------------------------

def case_56(ctx) -> None:
    """GEE structures and QIC (48D): structure-specific working correlation, QIC/QICu/CIC vs owner references and an
    independent geepack oracle, transfer keeps the correlation, same-view cache reuse unchanged."""
    from ..analysis import mixed
    from ..discovery import engine

    d = _imp(ctx, "StatExplore_Test48D_GEE.csv")
    o = ctx.oracle(f"""suppressMessages(library(geepack))
d <- read.csv("{ctx.fx('StatExplore_Test48D_GEE.csv').as_posix()}"); d <- d[order(d$ID, d$TIME), ]
d$occ <- as.integer(factor(d$TIME)); out <- NULL
for (cs in c("independence", "exchangeable", "ar1")) {{
  m <- geeglm(Y ~ TIME * X, id = ID, waves = occ, corstr = cs, data = d, family = gaussian()); q <- QIC(m)
  out <- rbind(out, data.frame(corstr = m$corstr, QIC = q[["QIC"]], QICu = q[["QICu"]], CIC = q[["CIC"]]))
}}
write.csv(out, "gee.csv", row.names = FALSE)""", "o48d")
    ref = pd.read_csv(ctx.dir("oracle") / "gee.csv").set_index("corstr")
    owner = {"independence": 1146.365433, "exchangeable": 1147.731438, "ar1": 1149.21553}
    for cs, val in owner.items():
        ctx.close(f"56.oracle.QIC.{cs}", f"48D oracle QIC {cs} vs owner reference", val, float(ref.loc[cs, "QIC"]), 5e-6,
                  kind="oracle-R")
    names = {"gee_ind": "independence", "gee_exch": "exchangeable", "gee_ar1": "ar1"}
    base = dict(outcome="Y", candidates=["X"], required=["TIME"], participant="ID", time="TIME", workflow="structure",
                time_interactions=True, workers=1, family="gaussian", max_models=None, max_minutes=None,
                study="longitudinal")
    runs = []
    for k, order in enumerate((["gee_ind", "gee_exch", "gee_ar1"], ["gee_ar1", "gee_exch", "gee_ind"]), start=1):
        run = _search(d, structures=order, **base)
        runs.append(run)
        for r in run.rows:
            cs = names[r["structure"]]
            ctx.check(f"56.order{k}.{cs}.corstr", f"48D {'/'.join(order)}: {cs} fitted working correlation", cs,
                      r["gee"]["corstr"], kind="app+R")
            for key, col in (("qic", "QIC"), ("qicu", "QICu"), ("cic", "CIC")):
                ctx.close(f"56.order{k}.{cs}.{col}", f"48D {cs} {col} vs geepack oracle ({'/'.join(order)})",
                          float(ref.loc[cs, col]), float(r[key]), 1e-6)
        ctx.check(f"56.order{k}.noaic", "48D no AIC for GEE rows", True,
                  all(r.get("aic") is None or r.get("aic") != r.get("aic") for r in run.rows), kind="app+R")
    row = next(r for r in runs[0].rows if r["structure"] == "gee_exch")
    w = ctx.worker()
    try:
        spec = mixed.spec_from_discovery(runs[0], row)
        res, _ = mixed.run(_session(ctx, w), d, spec)
        txt = json.dumps([t.rows for t in res.tables] + [res.values.get("effective_spec")], default=str).lower()
        ctx.check("56.transfer", "48D transfer keeps the exchangeable working correlation", ("exchangeable", True, True),
                  (spec.gee_corstr, res.status.value in ("ok", "warning"), "exchangeable" in txt), kind="app+R")
    finally:
        w.stop()
    again = engine.create_run(d, _settings(structures=["gee_ind", "gee_exch", "gee_ar1"], **base))
    cache = engine.cache_from(again, [runs[0]], d)
    ctx.check("56.cache", "48D same verified view: fit identity unchanged and all 3 rows reusable", (runs[0].fit_id, 3),
              (again.fit_id, len(cache)))


# ---- 57 ---------------------------------------------------------------------------------------------------------------

def case_57(ctx) -> None:
    """Historical project and resume compatibility (52D refusal, linked new search, save / reopen / resume to 15;
    workbook A/B; legacy identity)."""
    from ..core.project import Project
    from ..discovery import engine
    from ..discovery.history import context

    src = ctx.fx("StatExplore_Test52S_Persistence.sxp")
    p = Project.open(src)
    old = next(r for r in p.searches if r.id == "ea77ac2fedc4")
    before = json.dumps(old.rows, sort_keys=True, default=str)
    why = old.resume_reason(p.dataset)
    ctx.check("57.52D.refused", "52D resume refused with fit rules 3 reason", True, bool(why) and "fit rules 3" in why)
    ctx.check("57.52D.unverified", "52D legacy identity: context unverified", "unverified", context(p.dataset, old).state)
    new = engine.restart_from(old, p.dataset)
    new.settings.mode, new.settings.max_models, new.settings.workers = "D", 5, 2
    p.searches.append(new)
    engine.execute(new, p.dataset)
    ctx.check("57.restart", "restarted search: new id, parent link, partial 5/15", (True, old.id, "partial", 5, 15),
              (new.id != old.id, new.parent_id, new.status, new.n_done, new.total), kind="app+R", evidence=new.id)
    path = ctx.dir("projects") / "p57.sxp"
    p.save(path)
    p2 = Project.open(path)
    r2 = next(r for r in p2.searches if r.id == new.id)
    ctx.check("57.reopen", "after save / reopen: resumable, no reason", (True, ""),
              (r2.resumable, r2.resume_reason(p2.dataset)))
    r2.settings.max_models = 10
    engine.execute(r2, p2.dataset, cache=engine.cache_from(r2, p2.searches))
    ctx.check("57.resume", "resumed: complete 15/15, every candidate once, budgets 5 then 10",
              ("complete", 15, list(range(15)), [5, 10]),
              (r2.status, r2.n_done, sorted(r["idx"] for r in r2.rows), [e["max_models"] for e in r2.executions]),
              kind="app+R")
    o2 = next(r for r in p2.searches if r.id == old.id)
    ctx.check("57.original_unchanged", "original 52D search unchanged", before,
              json.dumps(o2.rows, sort_keys=True, default=str))
    a = _imp(ctx, "AUD135_06_two_sheets.xlsx", sheet="A")
    b = _imp(ctx, "AUD135_06_two_sheets.xlsx", sheet="B")
    s = dict(outcome="y", candidates=["x", "z", "w"], family="gaussian", strategy="focal", max_predictors=2,
             workers=1, mode="D", max_models=1, max_minutes=None)
    ra = engine.create_run(a, _settings(**s))
    engine.execute(ra, a)
    ctx.check("57.wb.signatures", "workbook: same source SHA-256, different signatures", (True, True),
              (a.source.sha256 == b.source.sha256, ra.signature != engine.data_signature(b)))
    ctx.check("57.wb.noresume_B", "workbook: sheet-A partial cannot resume on sheet B", True, bool(ra.resume_reason(b)))
    ctx.check("57.wb.resume_A", "workbook: sheet-A partial resumes on sheet A (re-imported)", "",
              ra.resume_reason(_imp(ctx, "AUD135_06_two_sheets.xlsx", sheet="A")))
    ctx.check("57.wb.nocache", "workbook: no cache admission across sheets", 0,
              len(engine.cache_from(engine.create_run(b, _settings(**s)), [ra], b)))


# ---- 58 ---------------------------------------------------------------------------------------------------------------

def case_58(ctx) -> None:
    """Candidate enumeration and cumulative validation (Null13: minimum count, 5 + 10 = 15 cumulative, 7 restricted,
    training-only trace, execution scope)."""
    from ..discovery import engine
    from ..discovery import validate as V
    from ..discovery.space import SearchSpaceError, count_candidates, enumerate_candidates, validate_settings

    d = _imp(ctx, "StatExplore_Test51F_Null_13.csv")
    base = dict(outcome="Y", participant="StudentID", time="Time", required=["Time"], family="gaussian",
                study="longitudinal", workers=2, max_minutes=None)
    s3 = _settings(candidates=["X01", "X02", "X03"], strategy="focal", max_predictors=4, min_predictors=3,
                   covariate_mode="focal", max_models=None, **base)
    try:
        validate_settings(d, s3)
        n_focal = count_candidates(s3)
    except SearchSpaceError as e:
        n_focal = f"refused: {e}"
    ctx.check("58.min3.focal", "min 3 candidates, focal covariates: refused or empty (a pair has 2)", True,
              (isinstance(n_focal, str) and "refused" in n_focal) or n_focal == 0)
    s3.covariate_mode = "subsets"
    cs = list(enumerate_candidates(s3))
    ctx.check("58.min3.subsets", "min 3, subsets: exactly 3 models, each with X01, X02, X03", (3, True),
              (len(cs), all({"X01", "X02", "X03"} <= set(c.focal + c.covariates) for c in cs)))
    s = _settings(candidates=[f"X{i:02d}" for i in range(1, 7)], strategy="focal", covariate_mode="focal",
                  max_predictors=3, min_predictors=1, mode="D", max_models=5, **{k: v for k, v in base.items()
                                                                                  if k != "max_minutes"},
                  max_minutes=None)
    run = engine.create_run(d, s)
    engine.execute(run, d)
    run.settings.max_models = 10
    engine.execute(run, d)
    ctx.check("58.modeD", "mode D 5 then 10: complete 15", ("complete", 15), (run.status, run.n_done), kind="app+R")
    cfg = lambda **k: V.ValidationConfig(target="participant", modes=["holdout"], **k)  # noqa: E731
    ctx.check("58.pools", "pool sizes cumulative / original / prefix 7", (15, 5, 7),
              (V.pool_size(run, cfg()), V.pool_size(run, cfg(pool="original")), V.pool_size(run, cfg(pool="prefix",
                                                                                                        prefix_n=7))))
    lab = V.pool_label(run, cfg())
    ctx.check("58.label", "cumulative label names 5 + 10 and ADAPTIVE", True, "5 + 10" in lab and "ADAPTIVE" in lab)
    w = ctx.worker()
    try:
        v = V.ValidationRunner(_session(ctx, w), d, run, cfg(seed=58)).execute()
        tr = pd.DataFrame(v["trace"])
        ctx.check("58.val", "validation complete; training trace holds the 15 declared candidates", ("complete", 15),
                  (v["status"], int(tr["candidate_index"].nunique()) if len(tr) else 0), kind="app+R")
        ctx.check("58.ledger", "ledger: 1 planned part, committed", (1, 1),
                  (v["execution"]["planned_parts"], v["execution"]["committed_parts"]), kind="app+R")
        f = _folder(V.export(v, str(ctx.dir("export")), ds=d, include_data=True, run=run))
        rc, tab, out = _reproduce(ctx, f, "null13")
        ok, why = clean_replay(rc, tab)
        ctx.check("58.repro", "Null13 reproduction exits 0, no FAIL (incl. exact manifest identity)", True,
                  ok and (tab.loc[tab["check"] == EXACT_SPLIT, "status"] == "PASS").any(), kind="script-R", evidence=why)
    finally:
        w.stop()


# ---- 59 ---------------------------------------------------------------------------------------------------------------

def case_59(ctx) -> None:
    """Historical dataset and model identity (50/50E audit, reused folders + consent, ordinary holdout result
    exported after a seed change, real-R t-test oracle on the exact realized training rows)."""
    from ..analysis.builders import BY_KEY
    from ..analysis.framework import run_analysis
    from ..core.dataset import HoldoutSpec
    from ..core.importers import import_file
    from ..core.project import Project
    from ..export.audit import read_audit, write_audit
    from ..export.exporters import export

    p = Project.open(ctx.fx("StatExplore_Test50S_Reproducibility.sxp"))
    run = p.searches[0]
    fa = write_audit(run, p.dataset, ctx.dir("audit"))
    a = read_audit(fa[0])
    h = a["data"]["historical"]
    ctx.check("59.50.sha", "50: historical source SHA-256 (3586bd71...)", True, str(h["source_sha256"]).startswith("3586bd71"))
    ctx.check("59.50.unverified", "50: legacy search identity is labelled unverified", (False, "unverified"),
              (a["data"]["current_context"]["matches_analysis"], a["data"]["current_context"]["state"]))
    ctx.check("59.50.validation_runs", "50: the pinned project records no validation run (its export check is not "
              "applicable to this fixture)", 0, len(run.validation_runs))
    e = import_file(ctx.fx("StatExplore_Test50E_ModifiedValues.csv"))
    p.dataset.raw = e.raw
    p.dataset.source.sha256, p.dataset.source.path = e.source.sha256, e.source.path
    fb = write_audit(run, p.dataset, ctx.dir("audit"))
    b = read_audit(fb[0])
    ctx.check("59.50E.historical", "50E: historical block identical", json.dumps(h, sort_keys=True),
              json.dumps(b["data"]["historical"], sort_keys=True))
    ctx.check("59.50E.current", "50E: current context differs (8b7d2a4f...)", (False, True),
              (b["data"]["current_context"]["matches_analysis"],
               str(b["data"]["current_context"]["source_sha256"]).startswith("8b7d2a4f")))
    ctx.check("59.audit.folders", "audit exports went to two new folders", True, _folder(fa) != _folder(fb))
    # ordinary analysis on a holdout: seed 1 result exported after the seed changed (real R + t.test oracle)
    f = ctx.dir("t") / "scores.csv"
    pd.DataFrame({"score": [x + 0.5 for x in range(20)]}).to_csv(f, index=False)
    ds = import_file(f)
    ds.set_variable_field("score", "measure", "continuous")
    ds.set_holdout(HoldoutSpec(0.25, 1))
    pr = Project(ds)
    w = ctx.worker()
    try:
        sess = _session(ctx, w, "t_sess")
        r1, a1 = run_analysis(sess, ds, BY_KEY["t_one_sample"], {"dependent": ["score"]}, {})
        x1 = ds.analysis_frame()["score"].tolist()
        ds.set_holdout(HoldoutSpec(0.25, 2))
        r2, a2 = run_analysis(sess, ds, BY_KEY["t_one_sample"], {"dependent": ["score"]}, {})
        x2 = ds.analysis_frame()["score"].tolist()
    finally:
        w.stop()
    pr.add_result(r1, a1)
    pr.add_result(r2, a2)
    o = ctx.oracle("for (x in list(c(" + ", ".join(map(repr, x1)) + "), c(" + ", ".join(map(repr, x2)) + "))) {"
                   "tt <- t.test(x); cat(sprintf('%.15g %.15g %.15g %.15g %d\\n', mean(x), tt$statistic, tt$conf.int[1], "
                   "tt$conf.int[2], length(x))) }", "o_t")
    ref = [list(map(float, ln.split())) for ln in o.stdout.strip().splitlines()]
    ctx.check("59.t.oracle", "t oracle: same n, means 9.7 vs 10.3", (15, 15, 9.7, 10.3),
              (int(ref[0][4]), int(ref[1][4]), round(ref[0][0], 10), round(ref[1][0], 10)), kind="oracle-R")
    # independent expected membership: the documented split (numpy Generator(seed) permutation, round(f * n) rows)
    expect = {}
    for seed in (1, 2):
        held = set(np.random.default_rng(seed).permutation(20)[:5].tolist())
        expect[seed] = [i + 1 for i in range(20) if i not in held]
    for k, (res, (m, t, lo, hi, _n)) in enumerate(((r1, ref[0]), (r2, ref[1])), start=1):
        tab = next(x for x in res.tables if x.name == "One-sample t-test")
        row = dict(zip(tab.columns, tab.rows[0]))
        ok = int(row["n"]) == 15 and all(abs(float(row[c]) - v) <= 1e-9 * max(1, abs(v)) for c, v in
                                          (("mean", m), ("t", t), ("ci_low", lo), ("ci_high", hi)))
        ctx.check(f"59.fit.seed{k}", f"app result of seed {k} = t.test oracle on its training rows", True, ok,
                  tol="rel 1e-9", kind="app+R", evidence=f"result id {res.id}")
    out = ctx.dir("reports")
    (out / "data.csv").write_text("an older export\n")
    w1 = export(pr, [r1.id, r2.id], out, {"R"}, include_history=False, include_data=True)
    w0 = export(pr, [r1.id, r2.id], out, {"R"}, include_history=False, include_data=False)
    ctx.check("59.reports.folders", "reports: two new folders, older file untouched", (True, "an older export\n"),
              (_folder(w1) != _folder(w0), (out / "data.csv").read_text()))
    ctx.check("59.reports.noconsent", "no consent: no data file anywhere in that export", 0,
              len([x for x in _folder(w0).rglob("*.csv") if "data" in x.name]))
    for k, (res, (m, t, lo, hi, _n)) in enumerate(((r1, ref[0]), (r2, ref[1])), start=1):
        # the stable id names the seed; the dynamic result id is the evidence, verified to be THIS result's bundle
        sps = [Path(x) for x in w1 if Path(x).suffix == ".R" and res.id in Path(x).parent.name]
        sp = sps[0] if len(sps) == 1 else None
        ok = False
        detail = f"result id {res.id}; {len(sps)} matching bundle script(s)"
        if sp is not None:
            data = next((q for q in sp.parent.glob("*.csv") if "data" in q.name), None)
            mem = pd.read_csv(data, dtype=str, keep_default_na=False) if data is not None else None
            train = [i + 1 for i, lab in enumerate(mem["sx_split"]) if lab == "train"] \
                if mem is not None and "sx_split" in mem else []
            rr = ctx.run_r(sp.parent, sp.name)
            got = json.loads((sp.parent / f"result_{res.id}.json").read_text()) if rr.returncode == 0 else {"tables": []}
            tb = next((x["data"] for x in got["tables"] if x["name"] == "One-sample t-test"), {})
            ok = rr.returncode == 0 and tb.get("n") == [15] and train == expect[k] and all(
                abs(tb[c][0] - v) <= 1e-9 * max(1, abs(v)) for c, v in (("mean", m), ("t", t), ("ci_low", lo),
                                                                         ("ci_high", hi)))
            detail += f"; bundle training rows {'|'.join(map(str, train))}"
        ctx.check(f"59.bundle.seed{k}", f"bundle of the seed-{k} result reproduces its own rows / n / mean / t / CI "
                  "(t.test oracle, documented split)", True, ok, tol="rel 1e-9", kind="script-R", evidence=detail)


# ---- 60 ---------------------------------------------------------------------------------------------------------------

def case_60(ctx) -> None:
    """Large model spaces, cancellation and computational budgets (53A counts and bounded retrieval, budget 100,
    cancellation, exact cap and mid-chunk partial on 55L)."""
    from ..discovery import engine
    from ..discovery import validate as V
    from ..discovery.space import candidate_key, count_candidates, enumerate_candidates

    d = _imp(ctx, "StatExplore_Test53A_30Predictors.csv")
    huge = dict(outcome="Y", candidates=[f"X{i:02d}" for i in range(1, 31)], required=["Time"], participant="StudentID",
                time="Time", strategy="combinations", include_main=True, max_predictors=6, family="gaussian",
                structure="ri", study="longitudinal", workers=2, max_minutes=None)
    t0 = time.perf_counter()
    n = count_candidates(_settings(max_models=None, **huge))
    el = time.perf_counter() - t0
    ctx.check("60.count", "53A count 147,713,444 without materializing (< 2 s)", (147_713_444, True), (n, el < 2),
              tol=f"measured {el:.2f} s")
    run = engine.create_run(d, _settings(mode="D", max_models=100, **huge))
    engine.execute(run, d)
    ctx.check("60.budget100", "53A mode D budget 100: 100 attempted, partial", (100, "partial"), (len(run.rows), run.status),
              kind="app+R")
    c = next(enumerate_candidates(run.settings, start=50))
    t1 = time.perf_counter()
    info = V.feasibility(d, run, V.ValidationConfig(target="participant", modes=["holdout"], pipeline="fixed",
                                                    candidate=50))
    ctx.check("60.fixed50", "fixed candidate #50 feasibility immediate, verified key, pool 1", (True, 1, True),
              (time.perf_counter() - t1 < 10, info["pool"], candidate_key(c) == next(r["key"] for r in run.rows
                                                                                       if r["idx"] == 50)))
    canc = engine.create_run(d, _settings(mode="D", max_models=2000, **huge))
    ev = threading.Event()
    th = threading.Thread(target=lambda: engine.execute(canc, d, cancel=ev))
    th.start()
    time.sleep(3.0)
    ev.set()
    tc = time.perf_counter()
    th.join()
    lat = time.perf_counter() - tc
    k = len(canc.rows)
    time.sleep(1.0)
    ctx.check("60.cancel", "cancel: status cancelled, no rows after acknowledgement", ("cancelled", k),
              (canc.status, len(canc.rows)), kind="app+R")
    ctx.check("60.cancel_latency", "cancel latency < 30 s", True, lat < 30, tol=f"measured {lat:.1f} s", kind="app+R")
    ctx.measure("60.cancel_latency_s", "cancel acknowledgement latency", round(lat, 2), "s")
    pre = engine.create_run(d, _settings(mode="D", max_models=100, **huge))
    ev2 = threading.Event()
    ev2.set()
    engine.execute(pre, d, cache=engine.cache_from(pre, [run], d), cancel=ev2)
    ctx.check("60.precancel", "pre-cancelled, all cached: nothing committed", ("cancelled", 0), (pre.status, len(pre.rows)))
    d5 = _imp(ctx, "StatExplore_Test55L_LegacyUnderflow.csv")
    r5 = _search(d5, **S55L)
    w = ctx.worker()
    try:
        sess = _session(ctx, w)
        cfg = V.ValidationConfig(target="rows", modes=["holdout"], seed=5, max_fits=100_000)
        U = V.ValidationRunner(sess, d5, r5, cfg).execute()["fit_budget"]["used"]
        outs = {}
        for cap in (U, U - 1):
            r = V.ValidationRunner(sess, d5, r5, cfg)
            r.budget["cap"] = cap
            outs[cap] = r.execute()
        ctx.check("60.cap.exact", f"exact cap {U}: complete, used == cap, not exhausted", ("complete", U, False),
                  (outs[U]["status"], outs[U]["fit_budget"]["used"], outs[U]["fit_budget"]["exhausted"]), kind="app+R")
        ctx.check("60.cap.short", f"cap {U - 1}: partial, part stopped by the budget, cap not exceeded",
                  ("partial", "budget", True),
                  (outs[U - 1]["status"], outs[U - 1]["folds"][0]["status"], outs[U - 1]["fit_budget"]["used"] <= U - 1),
                  kind="app+R")
        f = _folder(V.export(outs[U - 1], str(ctx.dir("cap")), ds=d5, include_data=True, run=r5))
        rc, tab, out = _reproduce(ctx, f, "cap")
        ctx.check("60.cap.repro", "budget-stopped export reproduces exactly (same guard), exit 0, not complete", True,
                  clean_replay(rc, tab)[0] and "not a reproduction of a complete validation" in out, kind="script-R")
    finally:
        w.stop()


# ---- 61 ---------------------------------------------------------------------------------------------------------------

def _peak_rss_mb() -> float | None:
    """Peak working set of this (application) process in MB; R worker processes are separate and not included.
    K32GetProcessMemoryInfo with declared argument types (without them the 64-bit handle is truncated and the call
    fails silently)."""
    try:
        import ctypes
        from ctypes import wintypes

        class PMC(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                        ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                        ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.GetCurrentProcess.restype = wintypes.HANDLE
        f = k.K32GetProcessMemoryInfo
        f.argtypes = [wintypes.HANDLE, ctypes.POINTER(PMC), wintypes.DWORD]
        f.restype = wintypes.BOOL
        c = PMC()
        c.cb = ctypes.sizeof(PMC)
        if f(k.GetCurrentProcess(), ctypes.byref(c), c.cb):
            return round(c.PeakWorkingSetSize / 2 ** 20, 1)
    except Exception:  # noqa: BLE001 - not Windows: no value (the contract then fails the measurement)
        return None
    return None


def case_61(ctx) -> None:
    """Large-dataset performance and sorting (54B 100k: real search; full adjusted ranking against the adjusted
    log-tail field, the independent log-domain adjustment and the planted candidates of an independent lm oracle;
    family-specific raw vs adjusted order; identity fingerprint budget). Timings are measurements, not PASS."""
    from ..core.identity import content_id, values_digest, view_id
    from ..core.importers import import_file
    from ..discovery import engine

    t0 = time.perf_counter()
    d = import_file(ctx.fx("StatExplore_Test54B_100K.csv"))
    load = time.perf_counter() - t0
    t1 = time.perf_counter()
    values_digest(d.raw)
    cold = time.perf_counter() - t1
    t2 = time.perf_counter()
    for _ in range(20):
        content_id(d)
        view_id(d)
    warm = (time.perf_counter() - t2) / 20
    ctx.check("61.fingerprint_budget", "100k identity: cold value hash < 5 s, cached content + realized view identity "
              "< 50 ms", True, cold < 5 and warm < 0.05, tol=f"measured cold {cold:.2f} s, warm {warm * 1000:.1f} ms")
    ctx.measure("61.load_s", "54B import", round(load, 2), "s")
    ctx.measure("61.identity_cold_s", "54B value digest (cold)", round(cold, 3), "s")
    ctx.measure("61.identity_warm_ms", "54B content + view identity (warm)", round(warm * 1000, 2), "ms")
    cands = [f"X{i:02d}" for i in range(1, 7)]
    s = dict(outcome="Y", family="gaussian", participant="StudentID", time="Time", required=["Time"], structure="ri",
             cluster="School", strategy="focal", covariate_mode="focal", max_predictors=3, min_predictors=2,
             include_main=False, workers=4, max_models=None, max_minutes=None, study="longitudinal", correction="BH",
             mode="C", candidates=cands)
    t3 = time.perf_counter()
    run = _search(d, **s)
    wall = time.perf_counter() - t3
    ctx.measure("61.search_wall_s", "54B search wall time (15 lmer fits on 100k rows, 4 workers)", round(wall, 1), "s")
    ctx.measure("61.peak_memory_mb", "peak working set of the application process (R workers not included)",
                _peak_rss_mb(), "MB")
    tf = engine.tests_frame(run, interpret=False)
    ctx.check("61.counts", "54B: 15 candidates fitted on 100,000 rows, 2 BH-significant", (15, True, 2),
              (len(run.rows), all(int(r.get("n") or 0) == 100_000 for r in run.rows if r.get("status") in ("ok", "warning")),
               int(tf["sig_adj"].sum())), kind="app+R")
    # independent oracle of the planted design: OLS interaction F per candidate pair (base R lm on the same file)
    o = ctx.oracle(f"""d <- utils::read.csv("{ctx.fx('StatExplore_Test54B_100K.csv').as_posix()}")
v <- c({", ".join(f'"{c}"' for c in cands)}); out <- NULL
for (i in 1:5) for (j in (i + 1):6) {{ a <- v[i]; b <- v[j]
  f1 <- stats::lm(stats::reformulate(c("Time", a, b, paste0(a, ":", b)), "Y"), d)
  f0 <- stats::lm(stats::reformulate(c("Time", a, b), "Y"), d); A <- stats::anova(f0, f1)
  out <- rbind(out, data.frame(a = a, b = b, lp = stats::pf(A$F[2], A$Df[2], A$Res.Df[2], lower.tail = FALSE, log.p = TRUE))) }}
out <- out[order(out$lp), ]; write.csv(out, "o54b.csv", row.names = FALSE)""", "o54b")
    oc = pd.read_csv(ctx.dir("oracle") / "o54b.csv")
    planted = [frozenset((r["a"], r["b"])) for _, r in oc.head(2).iterrows()]
    rk = engine.discovery_ranking(tf, by="p_adj")
    primary = str(tf.loc[tf["primary"], "test_type"].iloc[0])
    fam = rk[rk["test_type"] == primary]
    top = fam.head(2)

    def pair(idx):
        row = next(r for r in run.rows if r["idx"] == idx)
        return frozenset(row.get("focal") or [])
    ctx.check("61.sort.planted", "adjusted sort: the two planted interactions (independent lm oracle) are first, in "
              "the oracle's order", [sorted(p) for p in planted], [sorted(pair(int(i))) for i in top["idx"]],
              kind="app+R", evidence=f"oracle log p {oc['lp'].head(2).round(1).tolist()}")
    lpa = pd.to_numeric(fam["log_p_adj"], errors="coerce").to_numpy()
    ctx.check("61.sort.adjusted_field", "adjusted ranking is ordered by the adjusted log-tail field (within the family),"
              " both planted below log10 -300", (True, True),
              (bool(np.all(np.diff(lpa[~np.isnan(lpa)]) >= 0)), bool((top["log10_p"] < -300).all())), kind="app+R")
    ok, why = adjusted_oracle_ok(tf, "BH")
    ctx.check("61.adj.oracle", "54B adjusted log p = independent log-domain BH per family", True, ok,
              tol="abs 1e-9 (log scale)", kind="app+R", evidence=why)
    # family-specific raw vs adjusted order (constructed tests frame; app ranking code)
    syn = pd.DataFrame({"idx": [0, 1, 2, 3], "test_id": ["0.a", "1.a", "2.a", "3.a"],
                        "test_type": ["focal_interaction", "focal_interaction", "overall", "overall"],
                        "in_family": True, "log_p": [-50.0, -10.0, -60.0, -1.0]})
    syn["log_p_adj"] = [-49.0, -9.0, -59.0, -0.5]
    raw = [int(x) for x in engine.discovery_ranking(syn, by="p")["idx"]]
    adj = [int(x) for x in engine.discovery_ranking(syn, by="p_adj")["idx"]]
    want_adj = [i for t in engine.FAMILY_ORDER for i in syn[syn["test_type"] == t].sort_values("log_p_adj")["idx"]]
    ctx.check("61.sort.family_order", "raw sort is one list by log p; adjusted sort is within families in the fixed "
              "family order", ([2, 0, 1, 3], want_adj), (raw, adj))
    ctx.check("61.no_zero", "54B no literal 0 shown for underflowed p", True,
              all("0" != engine._p_text(float(r["p"]), float(r["log_p"])).strip() for _, r in top.iterrows()))


# ---- owner R diagnostic (AUD135-01/02) on the GENERATED verifier ------------------------------------------------------

_STUB = """sx_long <- function() FALSE
sx_disc_has_cluster <- FALSE
sx_val_index <- c(0); sx_val_keys <- c("candidate0"); sx_val_labels <- c("candidate 0")
sx_val_full <- data.frame(y = 1:20, row.names = as.character(1:20))
sx_alias <- character()
"""
_DIAG = r"""
res <- list()
add <- function(id, expected, actual) res[[length(res) + 1L]] <<- data.frame(test = id, expected = as.character(expected),
  actual = as.character(actual), status = if (identical(as.character(expected), as.character(actual))) "PASS" else "FAIL")
add("NUM-01 identical finite", TRUE, sx_num_ok(1, 1, 1e-6, 1e-6))
add("NUM-02 different finite", FALSE, sx_num_ok(1, 2, 1e-6, 1e-6))
add("NUM-03 both missing", TRUE, sx_num_ok(NA_real_, NA_real_, 1e-6, 1e-6))
add("NUM-04 same positive infinity", TRUE, sx_num_ok(Inf, Inf, 1e-6, 1e-6))
add("NUM-05 same negative infinity", TRUE, sx_num_ok(-Inf, -Inf, 1e-6, 1e-6))
add("NUM-06 opposite infinities", FALSE, sx_num_ok(-Inf, Inf, 1e-6, 1e-6))
add("NUM-07 finite versus infinity", FALSE, sx_num_ok(1, Inf, 1e-6, 1e-6))
add("NUM-08 invalid text versus missing", FALSE, sx_num_ok("corrupted", NA_real_, 1e-6, 1e-6))
add("NUM-09 both invalid numeric text", FALSE, sx_num_ok("bad", "bad", 1e-6, 1e-6))
utils::write.csv(data.frame(id = "1", participant = "001"), "app.csv", row.names = FALSE)
spec <- list(keys = "id", cols = data.frame(name = c("id", "participant"), type = c("int", "text"), flags = c("", ""),
             stringsAsFactors = FALSE))
sx_chk <- sx_chk[0, ]
sx_compare("identity", "app.csv", data.frame(id = 1L, participant = "1"), spec)
add("ID-01 numeric-looking string identity", "FAIL", sx_chk$status[sx_chk$check == "identity: participant"])
add("SEL-01 underflowed ordinary p distinct log tails", 2L, sx_select_min(c(-434, -651) * log(10)))
add("SEL-02 true tie", 1L, sx_select_min(c(-5, -5)))
add("SEL-03 withheld test rejected", TRUE, is.na(sx_primary_logp(list(status = "ok", tests = list(list(log_p = -5, withheld = "negative LR"))))))
# extra controls
add("X-01 decimal overflow is malformed", "bad", sx_parse_num("1e999")$state)
add("X-02 silent underflow is malformed", "bad", sx_parse_num("1e-400")$state)
add("X-03 subnormal is a number", "num", sx_parse_num("5e-324")$state)
add("X-04 NaN text is malformed", "bad", sx_parse_num("NaN")$state)
add("X-05 hex text is malformed", "bad", sx_parse_num("0x10")$state)
add("X-06 reproduced NaN is malformed", FALSE, sx_num_ok(NaN, NaN, 1e-6, 1e-6))
add("X-07 missing not allowed by the field", FALSE, sx_num_ok("", NA_real_, 1e-6, 1e-6, missing = FALSE))
add("X-08 infinity not allowed by the field", FALSE, sx_num_ok("Inf", Inf, 1e-6, 1e-6, inf = FALSE))
add("X-09 integer text 007 vs 7", FALSE, sx_int_ok("007", 7))
add("X-10 integer 7 vs 7", TRUE, sx_int_ok("7", 7))
add("X-11 non-integer reproduced count", FALSE, sx_int_ok("2", 2.5))
add("X-12 delimiter-collision keys differ", TRUE, length(unique(sx_key(data.frame(a = c("a|b", "a"), b = c("c", "b|c")),
                                                          c("a", "b"), c("text", "text")))) == 2L)
add("X-13 empty vs literal NA text", FALSE, sx_text_ok("NA", ""))
add("X-14 Unicode text exact", TRUE, sx_text_ok(enc2utf8("Zürich ×"), "Zürich ×"))
sx_chk <- sx_chk[0, ]
sx_add_chk("indeterminate", NA)
sx_add_chk("declared n/a", FALSE, applicable = FALSE)
sx_add_chk("vector", c(TRUE, TRUE))
add("X-15 NA comparison is FAIL", "FAIL", sx_chk$status[1])
add("X-16 NOT APPLICABLE only when declared", "NOT APPLICABLE", sx_chk$status[2])
add("X-17 a vector is not a pass", "FAIL", sx_chk$status[3])
tab <- do.call(rbind, res)
utils::write.csv(tab, "diagnostic_results.csv", row.names = FALSE)
print(tab[tab$status != "PASS", ])
cat("DIAG", sum(tab$status == "PASS"), "of", nrow(tab), "\n")
"""
DIAG_IDS = (["NUM-0%d" % i for i in range(1, 10)] + ["ID-01", "SEL-01", "SEL-02", "SEL-03"]
            + ["X-%02d" % i for i in range(1, 18)])
SUM_CASES = (("SUM-01", "clean summary", "none", None),
             ("SUM-02", "corrupted coefficient", "coefficient", "bootstrap coefficients: estimate"),
             ("SUM-03", "corrupted count", "count", "stability (recomputed from the reproduced draws and the declared pool): selected"),
             ("SUM-04", "altered estimand median", "summary",
              "bootstrap estimands (recomputed from the reproduced coefficients): estimate_median"),
             ("SUM-05", "altered selection frequency", "frequency",
              "stability (recomputed from the reproduced draws and the declared pool): freq_of_attempted"),
             ("SUM-06", "altered sign stability", "sign",
              "stability (recomputed from the reproduced draws and the declared pool): positive_sign"),
             ("SUM-07", "altered candidate key", "key",
              "stability (recomputed from the reproduced draws and the declared pool): candidate_key"))


def case_diag(ctx) -> None:
    """Owner R diagnostic NUM-01..09, ID-01, SEL-01..03 + 17 extra controls, and SUM-01..07 (named failing checks), plus a
    syntax-error control that must not be credited, against the verifier this build generates."""
    from ..discovery import validate as V
    from ..discovery.rcode import DISCOVERY_HELPERS

    lib = V.R_REPRO_CHECKS.split("# ---- required files")[0]
    r = ctx.oracle(_STUB + DISCOVERY_HELPERS.split("sx_fit_budget <- new.env()")[0] + "\n" + lib + _DIAG, "diagnostic")
    tab = pd.read_csv(ctx.dir("oracle") / "diagnostic_results.csv") if r.returncode == 0 else pd.DataFrame()
    ctx.check("D.diag.ran", "diagnostic script exit 0 with one row per declared test", (0, len(DIAG_IDS)),
              (r.returncode, len(tab)), kind="script-R")
    for _, row in tab.iterrows():
        tid = str(row["test"]).split(" ", 1)[0]
        ctx.check(f"D.{tid}", f"diagnostic {row['test']}", str(row["expected"]), str(row["actual"]), kind="script-R")
    B = pd.DataFrame({"b": [1, 2], "status": ["fitted", "fitted"], "reason": ["", ""], "selected": ["candidate 0"] * 2,
                      "selected_index": [0, 0], "selected_key": ["candidate0"] * 2, "train_score": [-2.0, -3.0],
                      "visited": [1, 1], "scored": [1, 1], "n_sig_train": [1, 1], "coefficient": ["beta", "beta"],
                      "estimate": [1.0, 3.0], "n_coef": [1, 1], "diagnostics": ["clean", "clean"], "flags": ["", ""],
                      "n": [20, 20], "groups": [20, 20]})
    C = pd.DataFrame({"b": [1, 2], "selected_index": [0, 0], "selected_key": ["candidate0"] * 2, "term": ["beta"] * 2,
                      "coefficient": ["beta"] * 2, "estimate": [1.0, 3.0]})

    def rdf(df):
        from ..rbridge.codegen import r_vec

        return "data.frame(" + ", ".join(
            f"`{c}` = {r_vec([str(x) for x in df[c]])}" if not pd.api.types.is_numeric_dtype(df[c]) else
            f"`{c}` = c({', '.join(repr(float(x)) for x in df[c])})" for c in df.columns) + \
            ", stringsAsFactors = FALSE, check.names = FALSE)"
    for sid, label, tamper, failing in SUM_CASES + (("SUM-CTL", "syntax error control", "syntax", None),):
        Bt = B.assign(coefficient_label=B["coefficient"])
        st = V.stability_table(Bt, ["candidate 0"], [0], ["candidate0"])
        est = V.estimand_table(Bt, C.assign(coefficient_label=C["coefficient"]), {0: "candidate 0"})
        Ca = C.copy()
        if tamper == "summary":
            est[0]["estimate_median"] = 100.0
        if tamper == "frequency":
            st[0]["freq_of_attempted"] = 0.1
        if tamper == "sign":
            st[0]["positive_sign"] = 0.1
        if tamper == "key":
            st[0]["candidate_key"] = "different"
        if tamper == "count":
            st[0]["selected"] = 1
        if tamper == "coefficient":
            Ca.loc[0, "estimate"] = 10.0
        d = ctx.dir(f"sum_{tamper}")
        led = [{"part": f"boot{b}", "mode": "bootstrap", "split": "", "fold": None, "b": b, "chunk": 1,
                "status": "fitted", "committed": True} for b in (1, 2)]
        for name, key, recs in (("bootstrap_results.csv", "bootstrap", Bt.to_dict("records")),
                                ("bootstrap_coefficients.csv", "coefs", Ca.to_dict("records")),
                                ("stability.csv", "stability", st), ("bootstrap_estimands.csv", "estimands", est),
                                ("execution_ledger.csv", "ledger", led)):
            (d / name).write_text(V.evidence_csv(key, recs), encoding="utf-8")
        exp = [{"file": f, "required": True, "rows": n, "applicable": True} for f, n in
               (("bootstrap_results.csv", 2), ("bootstrap_coefficients.csv", 2), ("stability.csv", 1),
                ("bootstrap_estimands.csv", 1), ("execution_ledger.csv", 2))]
        script = V.reproduce_script("", _STUB, [f"sx_result <- list(boot = list(draws = {rdf(B)}, coefs = {rdf(C)}))"],
                                    exp, {"status": "complete", "target": "rows"},
                                    replay={"ledger": led, "pending_manifest": [], "pending_draws": [], "splits": [],
                                            "config": {"holdout_fraction": 0.2, "k": 5}, "alias_map": {}, "rules": {}})
        if tamper == "syntax":
            script += "\nthis is ( not R\n"
        (d / "check.R").write_text(script, encoding="utf-8")
        chk = d / "validation_check_results.csv"
        chk.unlink(missing_ok=True)
        rr = ctx.run_r(d, "check.R", timeout=600)
        tab2 = pd.read_csv(chk, keep_default_na=False, dtype=str) if chk.is_file() else None
        if tamper == "none":
            ok, why = clean_replay(rr.returncode, tab2)
            ctx.check(f"D.{sid}", f"{sid} {label}: ACCEPTED (exit 0, no FAIL)", True, ok, kind="script-R", evidence=why)
        elif tamper == "syntax":
            ok, why = rejection(rr.returncode, tab2, ["bootstrap coefficients: estimate"])
            ctx.check(f"D.{sid}", f"{sid} {label}: nonzero exit, NOT credited as a rejection", (True, False),
                      (rr.returncode != 0, ok), kind="script-R", evidence=why)
        else:
            ok, why = rejection(rr.returncode, tab2, [failing])
            ctx.check(f"D.{sid}", f"{sid} {label}: REJECTED naming {failing}", True, ok, kind="script-R", evidence=why)


CASES = [("D", case_diag), ("I", case_identity), ("55", case_55), ("56", case_56), ("57", case_57), ("58", case_58),
         ("59", case_59), ("60", case_60), ("61", case_61)]


# ---- A3: Alpha.3 additions on the delivered executable (W1.04 / W1.05 / W1.07 / B-08 and R cancellation) ---------------

def _a3_data(ctx) -> Path:
    """Synthetic count / heteroskedastic data (numpy seed 20261202, n = 240). Written with repr() so that every value
    round-trips exactly; the independent R oracles read THIS file, never the worker's CSV."""
    rng = np.random.default_rng(20261202)
    n = 240
    x1 = rng.normal(0.0, 1.0, n)
    x2 = rng.uniform(-1.0, 1.0, n)
    count = rng.poisson(np.exp(0.3 + 0.4 * x1 - 0.2 * x2))
    y = 1.0 + 2.0 * x1 - 0.5 * x2 + rng.normal(0.0, 1.0, n) * (0.5 + np.abs(x1))
    f = ctx.dir("data") / "a3.csv"
    rows = ["id,x1,x2,count,y"] + [f"{i + 1},{float(x1[i])!r},{float(x2[i])!r},{int(count[i])},{float(y[i])!r}"
                                   for i in range(n)]
    f.write_bytes(("\n".join(rows) + "\n").encode("ascii"))
    return f


def _sha(p: Path) -> str:
    from .integrity import sha256_file

    return sha256_file(p)


def _tasklist_has(pid: int) -> bool:
    """Is `pid` a running process? Asked of Windows (tasklist), not of the application."""
    r = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH", "/FO", "CSV"], capture_output=True, text=True,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return f'"{pid}"' in r.stdout


def case_a3(ctx) -> None:
    """Alpha.3 additions on the delivered executable: Poisson GLM (C43) and HC3 robust SE (C13) vs independent R,
    Research Design two-sample t (B-02) vs power.t.test, validated atomic saves under injected faults, rolling backups,
    autosave recovery, repeated save / reopen, a 100k-row project, and cancellation of a running R analysis (worker
    killed, no orphan process, next analysis correct)."""
    import os

    from ..analysis.builders import BY_KEY
    from ..analysis.framework import run_analysis
    from ..core import persistence
    from ..core.identity import content_id, view_id
    from ..core.importers import import_file
    from ..core.project import Project
    from ..design import power
    from ..rbridge.worker import REngineError

    f = _a3_data(ctx)
    d = import_file(f)
    for v in ("x1", "x2", "count", "y"):
        d.set_variable_field(v, "measure", "continuous")
    w = ctx.worker()
    results = []
    try:
        sess = _session(ctx, w, "a3")
        pois, art_p = run_analysis(sess, d, BY_KEY["glm_poisson"], {"dependent": ["count"], "predictors": ["x1", "x2"]}, {})
        rob, art_r = run_analysis(sess, d, BY_KEY["lm_robust"], {"dependent": ["y"], "predictors": ["x1", "x2"]},
                                  {"hc_type": "HC3"})
        results = [(pois, art_p), (rob, art_r)]
    finally:
        w.stop()
    o = ctx.oracle(f"""d <- utils::read.csv("{f.as_posix()}")
m <- stats::glm(count ~ x1 + x2, family = stats::poisson(), data = d, control = stats::glm.control(epsilon = 1e-11, maxit = 200))
s <- summary(m)$coefficients
for (i in 1:3) cat(sprintf("P %s %.17g %.17g\\n", rownames(s)[i], s[i, 1], s[i, 2]))
l <- stats::lm(y ~ x1 + x2, data = d); X <- stats::model.matrix(l); e <- stats::residuals(l)
h <- rowSums((X %*% solve(crossprod(X))) * X); B <- solve(crossprod(X))
V <- B %*% crossprod(X * (e / (1 - h))) %*% B
for (i in 1:3) cat(sprintf("R %s %.17g %.17g\\n", colnames(X)[i], stats::coef(l)[i], sqrt(V[i, i])))
cat(sprintf("T %.17g %.17g\\n", stats::power.t.test(delta = 0.5, sd = 1, sig.level = 0.05, power = 0.8,
    strict = TRUE)$n, stats::power.t.test(n = 64, delta = 0.5, sd = 1, sig.level = 0.05, strict = TRUE)$power))""",
                 "o_a3")
    ref = {}
    for ln in o.stdout.strip().splitlines():
        p = ln.split()
        ref[(p[0], p[1] if p[0] != "T" else "")] = tuple(map(float, p[2:] if p[0] != "T" else p[1:]))

    def rel_ok(table, est_col, se_col, tag):
        rows = [dict(zip(table.columns, r)) for r in table.rows]
        worst = 0.0
        for r in rows:
            want = ref.get((tag, str(r["term"])))
            if want is None:
                return False, f"term {r['term']} not in the oracle"
            for got, exp in ((float(r[est_col]), want[0]), (float(r[se_col]), want[1])):
                worst = max(worst, abs(got - exp) / max(1.0, abs(exp)))
        return len(rows) == 3 and worst <= 1e-8, f"{len(rows)} terms, max rel difference {worst:.3g}"

    tp = next(t for t in pois.tables if t.name == "Coefficients")
    ok, why = rel_ok(tp, "B", "se", "P")
    ctx.check("A3.glm.poisson", "Poisson GLM coefficients and SE = independent R glm (epsilon 1e-11)", True, ok,
              tol="rel 1e-8", kind="app+R", evidence=why)
    tr = next(t for t in rob.tables if t.name.startswith("Coefficients (HC3"))
    ok, why = rel_ok(tr, "estimate", "robust_se", "R")
    ctx.check("A3.robust.hc3", "HC3 robust SE = (X'X)^-1 X' diag(e^2 / (1 - h)^2) X (X'X)^-1 written here in base R", True,
              ok, tol="rel 1e-8", kind="app+R", evidence=why)
    spec = power.DesignSpec(design="two_t", effect=0.5, alpha=0.05, target=0.8, sides=2, ratio=1.0).validate()
    ss = power.solve_n(spec)
    n_r, pw_r = ref[("T", "")]
    ctx.check("A3.design.two_t", "Research Design two-sample t (d 0.5, alpha 0.05, power 0.8): minimal n per group = "
              "ceiling(power.t.test n); power at 64 = power.t.test(strict = TRUE)",
              (math.ceil(n_r), True), (ss.min_n, abs(power.power(spec, 64) - pw_r) <= 1e-6),
              tol="n exact; power abs 1e-6", kind="oracle-R", evidence=f"R n {n_r:.6f}, R power {pw_r:.10f}")

    # ---- B-08 persistence on this executable: faults, backups, recovery, reopen cycles ------------------------------
    pj = Project(d)
    for res, art in results:
        pj.add_result(res, art)
    pdir = ctx.dir("projects")
    pf_ = pdir / "a3.sxp"
    pj.save(pf_)
    before = _sha(pf_)
    pj.settings["edited"] = True
    real_validate, real_write = persistence.validate_written, Project._write
    outcomes = []
    for stage in ("validate", "truncated"):
        if stage == "validate":
            persistence.validate_written = lambda *a, **k: (_ for _ in ()).throw(
                persistence.SaveValidationError("injected read-back failure"))
        else:                      # the REAL validator must catch a write that silently loses a result row
            def lossy(self, con):
                real_write(self, con)
                con.execute("DELETE FROM results WHERE seq = 1")
            Project._write = lossy
        try:
            pj.save(pf_, backups=3)
            raised = False
        except OSError:
            raised = True
        finally:
            persistence.validate_written, Project._write = real_validate, real_write
        outcomes.append((stage, raised, _sha(pf_) == before, not list(pdir.glob("*.sxp.tmp")),
                         len(Project.open(pf_).results)))
    ctx.check("A3.save.faults", "injected read-back failure and a truncated write: save refused, previous file "
              "byte-identical, no temporary file, 2 results", [(s, True, True, True, 2) for s in ("validate", "truncated")],
              outcomes)
    versions = []
    for i in range(6):
        pj.settings["i"] = i
        pj.save(pf_, backups=3)
        versions.append(_sha(pf_))
    kept = persistence.backups(pf_)
    ctx.check("A3.save.backups", "6 saves with 3 backups: exactly the 3 most recently replaced versions, oldest first",
              versions[-4:-1], [_sha(b) for b in kept])
    old_env = os.environ.get("STATEXPLORE_RECOVERY_DIR")
    os.environ["STATEXPLORE_RECOVERY_DIR"] = str(ctx.dir("recovery"))
    try:
        saved = _sha(pf_)
        pj.settings["unsaved"] = "autosaved only"
        rec = persistence.autosave(pj, pf_, "kit-a3")
        entries = persistence.recoverable()
        reopened = Project.open(rec)
        state = (_sha(pf_) == saved, len(entries), entries[0]["original"] if entries else None,
                 entries[0]["results"] if entries else None, reopened.settings.get("unsaved"),
                 [r.id for r in reopened.results] == [r.id for r in pj.results])
        persistence.clear_autosave(pf_, "kit-a3")
        ctx.check("A3.recovery", "autosave writes a recovery copy (user's file untouched), offered with its original "
                  "path and 2 results, reopens with the unsaved edit; cleared afterwards",
                  (True, 1, str(pf_), 2, "autosaved only", True, []), state + (persistence.recoverable(),))
    finally:
        if old_env is None:
            os.environ.pop("STATEXPLORE_RECOVERY_DIR", None)
        else:
            os.environ["STATEXPLORE_RECOVERY_DIR"] = old_env
    cid, vid, ids = content_id(pj.dataset), view_id(pj.dataset), [r.id for r in pj.results]
    typed = sorted(pj.typed)
    cyc = pdir / "cycle.sxp"
    pj.save(cyc)
    t0 = time.perf_counter()
    same = []
    for i in range(25):
        q = Project.open(cyc)
        same.append((content_id(q.dataset) == cid, view_id(q.dataset) == vid, [r.id for r in q.results] == ids,
                     sorted(q.typed) == typed))
        q.settings["cycle"] = i
        q.save(cyc, backups=2)
    per = (time.perf_counter() - t0) / 25
    ctx.check("A3.reopen.cycles", "25 open / save cycles: identical content and view identity, result ids and typed "
              "records every time; 2 backups kept", (25, 2), (sum(all(s) for s in same), len(persistence.backups(cyc))))
    ctx.measure("A3.reopen_cycle_s", "mean open + save cycle (2 results)", round(per, 3), "s")
    big = import_file(ctx.fx("StatExplore_Test54B_100K.csv"))
    pb = Project(big)
    bf = pdir / "big.sxp"
    t1 = time.perf_counter()
    pb.save(bf, backups=1)
    sv = time.perf_counter() - t1
    t2 = time.perf_counter()
    qb = Project.open(bf)
    op = time.perf_counter() - t2
    ctx.check("A3.large.project", "100k-row project: validated save and reopen keep every row and the content identity",
              (len(big.raw), content_id(big)), (len(qb.dataset.raw), content_id(qb.dataset)))
    ctx.measure("A3.large_save_s", "54B 100k-row project save (validated)", round(sv, 2), "s")
    ctx.measure("A3.large_open_s", "54B 100k-row project open", round(op, 2), "s")

    # ---- cancellation of a running R analysis (what the Stop button does: the worker is killed) ---------------------
    # 54B Y (100k rows), B = 2000 percentile / BCa bootstrap: ~13 s of R on the development PC. The kill comes 3 s
    # after the analysis request itself was sent (data loading excluded), observed by wrapping this worker's request.
    big.set_variable_field("Y", "measure", "continuous")
    w2 = ctx.worker()
    try:
        sess2 = _session(ctx, w2, "cancel")
        box: dict[str, Any] = {}
        sent = threading.Event()
        real_request = w2.request

        def watched(cmd, args=None, timeout=120.0):
            if cmd == "run" and "sx_star" in str((args or {}).get("script", "")):
                sent.set()
            return real_request(cmd, args, timeout)
        w2.request = watched

        def long_run():
            try:
                run_analysis(sess2, big, BY_KEY["boot_mean"], {"dependent": ["Y"]}, {"boot_draws": 2000, "seed": 1})
                box["out"] = "completed"
            except REngineError as e:
                box["out"] = f"REngineError: {str(e)[:80]}"
            except Exception as e:  # noqa: BLE001 - recorded: anything else is a FAIL below
                box["out"] = f"{type(e).__name__}: {str(e)[:80]}"
        th = threading.Thread(target=long_run)
        th.start()
        started = sent.wait(300)
        gen0, pid0 = w2.generation, (w2._proc.pid if w2._proc is not None else -1)
        time.sleep(3.0)
        running = th.is_alive()
        tk = time.perf_counter()
        w2.kill()
        th.join(60)
        lat = time.perf_counter() - tk
        time.sleep(1.0)
        orphan = _tasklist_has(pid0)
        ctx.check("A3.cancel.stopped", "a 2000-draw bootstrap of 100k rows, still running 3 s after its request, is "
                  "stopped by killing the worker: the analysis fails with an R engine error and records nothing",
                  (True, True, True, "REngineError"),
                  (started, running, not th.is_alive(), str(box.get("out", "")).split(":")[0]), kind="app+R",
                  evidence=str(box.get("out")))
        ctx.check("A3.cancel.latency", "cancellation acknowledged within 10 s", True, lat < 10,
                  tol=f"measured {lat:.2f} s", kind="app+R")
        ctx.measure("A3.cancel_latency_s", "R analysis cancellation latency", round(lat, 2), "s")
        ctx.check("A3.cancel.no_orphan", "the killed Rscript process no longer exists (Windows tasklist)", (True, False),
                  (pid0 > 0, orphan), evidence=f"pid {pid0}")
        t_res, _ = run_analysis(sess2, d, BY_KEY["t_one_sample"], {"dependent": ["y"]}, {})
        row = dict(zip(*[(t.columns, t.rows[0]) for t in t_res.tables if t.name == "One-sample t-test"][0]))
        yv = [float(x) for x in pd.read_csv(f)["y"]]
        mean = math.fsum(yv) / len(yv)
        ctx.check("A3.cancel.restart", "the next analysis restarts R (new generation) and is correct (mean of y, n 240)",
                  (True, 240, True), (w2.generation > gen0, int(row["n"]), abs(float(row["mean"]) - mean) <= 1e-12 *
                                      max(1.0, abs(mean))), kind="app+R")
    finally:
        w2.stop()

CASES.append(("A3", case_a3))

from .cases_a5 import case_a5  # noqa: E402  (alpha.5: Milestone C + D workflows, SX-ACC-1.4.0a5-1)

CASES.append(("A5", case_a5))

from .cases_a6 import case_a6  # noqa: E402  (alpha.6 corrections, SX-ACC-1.4.0a6-1)

CASES.append(("A6", case_a6))

from .cases_a7 import case_a7  # noqa: E402  (alpha.7 corrections, SX-ACC-1.4.0a7-1)

CASES.append(("A7", case_a7))

from .cases_b1 import case_b1  # noqa: E402  (pre-beta corrections, SX-ACC-1.4.0b1-1)

CASES.append(("B1", case_b1))

from .cases_b2 import case_b2  # noqa: E402  (Beta.2 corrections, SX-ACC-1.4.0b2-1)

CASES.append(("B2", case_b2))

from .cases_b3 import case_b3  # noqa: E402  (Beta.3 corrections, SX-ACC-1.4.0b3-1)

CASES.append(("B3", case_b3))

from .cases_f1 import case_f1  # noqa: E402  (v1.4.0 final corrections, SX-ACC-1.4.0-1)

CASES.append(("F1", case_f1))

from .cases_v150 import CASES as _V150  # noqa: E402  (v1.5.0: C15, P15, R15, T15, M15, N1, SX-ACC-1.5.0-1)

CASES.extend(_V150)

from .cases_v151 import CASES as _V151  # noqa: E402  (v1.5.1: X151, SX-ACC-1.5.1-1)

CASES.extend(_V151)

from .cases_v160 import CASES as _V160  # noqa: E402  (v1.6.0: V16, SX-ACC-1.6.0-1)

CASES.extend(_V160)

from .cases_v160_gui import CASES as _V160GUI  # noqa: E402  (v1.6.0: W16 workspace workflows, SX-ACC-1.6.0-1)

CASES.extend(_V160GUI)

from .cases_v161 import CASES as _V161  # noqa: E402  (v1.6.1: X161 AUD160-001..003 corrections, SX-ACC-1.6.1-1)

CASES.extend(_V161)

from .cases_v162 import CASES as _V162  # noqa: E402  (v1.6.2: X162 AUD161-001 / wide-to-long coding / G5-04, SX-ACC-1.6.2-1)

CASES.extend(_V162)

from .cases_v163 import CASES as _V163  # noqa: E402  (v1.6.3: X163 AUD162-001 / AUD162-002 / INT-162-10, SX-ACC-1.6.3-1)

CASES.extend(_V163)

from .cases_v170 import CASES as _V170  # noqa: E402  (v1.7.0: S170 CFA / SEM tracker rows A01-E03, SX-ACC-1.7.0-1)

CASES.extend(_V170)

from .cases_v171 import CASES as _V171  # noqa: E402  (v1.7.1: X171 AUD170-001 / -002, Stop, large diagram, SX-ACC-1.7.1-1)

CASES.extend(_V171)

from .cases_v180 import CASES as _V180  # noqa: E402  (v1.8.0: X180 meta-analysis, SX-ACC-1.8.0-1)

CASES.extend(_V180)

from .cases_v180_gui import CASES as _V180_GUI  # noqa: E402  (v1.8.0: P180 Meta-analysis page in a real window)

CASES.extend(_V180_GUI)

from .cases_v181 import CASES as _V181  # noqa: E402  (v1.8.1: X181 corrections of the review of v1.8.0, SX-ACC-1.8.1-1)

CASES.extend(_V181)

from .cases_v190 import CASES as _V190  # noqa: E402  (v1.9.0: X190 time to an event, counts, diagnostic accuracy, SX-ACC-1.9.0-1)

CASES.extend(_V190)
