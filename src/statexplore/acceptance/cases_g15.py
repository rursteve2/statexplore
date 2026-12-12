"""Acceptance case G15 (SX-ACC-1.5.0-1): the Missing Data & Imputation workspace (WS migui, page
`gui/pages/missing_data.py`) through REAL widgets of a real main window (offscreen during a kit run; real mice 3.20.0
runs, real pooled fits), the checks MIGUI-K01..K10 proposed in docs/v1.5.0/WS_MIGUI_NOTES.md section 8, on synthetic
data the case generates (`g15_mi.csv`, bytes pinned in `contract.GENERATED_FIXTURES`; the generator is the migui
source-suite generator `tests/v150_migui_data.mi_frame`, seed 1555, n 80) and the pinned V15-PF15 MI cases embedded in
`v150_data` (PF15_MI_CASES_JSON).

  k01  M04 / OD11: Run refused [UI-MI-UNCONFIRMED] until the plan is confirmed; the confirmed plan id is the manifest's.
  k02  M05: max m 20 -> [mi.plan.budget_exceeded], Confirm disabled; "Use the smaller plan" records ("m", 58, 20) and is
       unconfirmed; m = 1 -> [mi.plan.m_one].
  k03  M07: cancel mid-run -> explicitly incomplete set, pooling refused [mi.store.incomplete].
  k04  EXT-A7-03: a real project switch during a run -> no set in either project, the completion discarded visibly.
  k05  M06: delete with a dependent pooled result -> [mi.store.delete_dependents] until confirmed; the result stays and
       reads "Replay unavailable [mi.store.deleted]".
  k06  M06 export: refused without consent [mi.store.export_consent]; with consent bundle_inventory.json data_consent
       true and imputations_long.csv with .imp / .id first and no .imp = 0 unless "Include the original data" is ticked.
  k07  M13: the pooled MI-R03 record verifies, per-imputation rows = m, table "Pooled estimates (Rubin's rules)"; the
       saved project (format 3) reopens with the record unchanged.
  k08  R02 / V15-PF15: MI-R01a..R05 educational scripts + consented long export in a FRESH Rscript agree with the app
       record (pinned tolerances); status EQUIVALENT_ESTIMAND_DIFFERENT_METHOD.
  k09  M11: the locked delta grid shows its plan hash before results; the stored record carries it; 3 distinct scenario
       hashes.
  k10  A08: mann_whitney refused [mi.route.r22.refused]; the refused-route panel lists r12 / r13 / r14 / r18 / r19 / r20.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from .cases_a7 import _guarded, _sha, _wait

SECTION = "Missing Data & Imputation"
CHECKS = [
    ("G15.fixtures", "generated g15_mi.csv and the embedded V15-PF15 MI cases equal their pins"),
    ("G15.k01.unconfirmed", "MIGUI-K01: Run refused [UI-MI-UNCONFIRMED] until confirmed; confirmed plan id = manifest"),
    ("G15.k02.budget_m_one", "MIGUI-K02: budget exceeded visible, smaller plan recorded and unconfirmed, m = 1 refused"),
    ("G15.k03.cancel_incomplete", "MIGUI-K03: cancel -> incomplete set, pooling refused [mi.store.incomplete]"),
    ("G15.k04.switch_discards", "MIGUI-K04: project switch during a run -> no set in either project, discarded"),
    ("G15.k05.delete_dependents", "MIGUI-K05: delete with a dependent result -> confirm needed; replay unavailable"),
    ("G15.k06.export_consent", "MIGUI-K06: export only with consent; .imp / .id first; .imp = 0 only when opted in"),
    ("G15.k07.sealed_reopen", "MIGUI-K07: pooled record verifies, m rows, table name; unchanged after format-3 reopen"),
    ("G15.k08.pf15_fresh_r", "MIGUI-K08: V15-PF15 MI-R01a..R05 educational code in fresh R agrees with the record"),
    ("G15.k09.delta_hash", "MIGUI-K09: delta grid hash shown before results = stored plan_hash; 3 scenario hashes"),
    ("G15.k10.refused_routes", "MIGUI-K10: mann_whitney refused r22; refused-route panel lists r12/r13/r14/r18/r19/r20"),
]
CHECK_IDS = [c for c, _ in CHECKS]
GUI = [c for c in CHECKS if c[0] not in ("G15.fixtures", "G15.k08.pf15_fresh_r")]
FRESH = [c for c in CHECKS if c[0] == "G15.k08.pf15_fresh_r"]
MEASURES = {"g": "nominal", "ev": "binary"}


def mi_frame(seed: int = 1555, n: int = 80):
    """The migui source-suite generator (tests/v150_migui_data.py::mi_frame), unchanged."""
    import numpy as np
    import pandas as pd

    rng = np.random.default_rng(seed)
    x = rng.normal(0, 1, n)
    g = rng.choice(["a", "b"], n)
    gb = (g == "b").astype(float)
    y = 1 + 0.5 * x + 0.8 * gb + rng.normal(0, 1, n)
    y2 = y + 0.3 + rng.normal(0, 0.5, n)
    p = 1 / (1 + np.exp(-(-0.3 + 0.9 * x + 0.6 * gb)))
    ev = np.where(rng.uniform(size=n) < p, "yes", "no").astype(object)
    expo = rng.choice([1.0, 2.0, 3.0], n)
    cnt = rng.poisson(expo * np.exp(0.2 + 0.3 * x)).astype(float)
    df = pd.DataFrame({"x": x.round(3), "g": g, "y": y.round(3), "y2": y2.round(3), "ev": ev, "cnt": cnt,
                       "expo": expo})
    p_y = 1 / (1 + np.exp(-(-1.4 + 1.2 * x)))
    df.loc[rng.uniform(size=n) < p_y, "y"] = np.nan
    df.loc[rng.uniform(size=n) < 0.10, "y2"] = np.nan
    df.loc[rng.uniform(size=n) < np.where(g == "b", 0.25, 0.08), "ev"] = None
    df.loc[rng.uniform(size=n) < 0.15, "cnt"] = np.nan
    df.loc[rng.uniform(size=n) < 0.10, "x"] = np.nan
    return df


def write_fixtures(folder: Path) -> dict[str, Path]:
    folder.mkdir(parents=True, exist_ok=True)
    out = {}
    for name, (seed, n) in {"g15_mi.csv": (1555, 80), "g15_other.csv": (77, 40)}.items():
        p = folder / name
        p.write_bytes(mi_frame(seed, n).to_csv(index=False, na_rep="", lineterminator="\n").encode("utf-8"))
        out[name] = p
    return out


def _dataset(path: Path):
    from ..core.importers import import_file
    from ..core.variables import Measure

    ds = import_file(path)
    for name, m in MEASURES.items():
        ds.set_variable_field(name, "measure", Measure(m))
    return ds


def case_g15(ctx) -> None:
    """The Missing Data & Imputation workspace MIGUI-K01..K10 (see the module text)."""
    import hashlib

    from . import contract, v150_data

    files = write_fixtures(ctx.dir("data"))
    want = {n: contract.GENERATED_FIXTURES.get(n) for n in files}
    got = {n: _sha(p) for n, p in files.items()}
    want["PF15_MI_CASES_JSON"] = v150_data.SHA256.get("PF15_MI_CASES_JSON")
    try:
        got["PF15_MI_CASES_JSON"] = hashlib.sha256(v150_data.load("PF15_MI_CASES_JSON")).hexdigest()
    except Exception as e:      # noqa: BLE001
        got["PF15_MI_CASES_JSON"] = f"{type(e).__name__}: {e}"
    ctx.check("G15.fixtures", dict(CHECKS)["G15.fixtures"], want, got)
    from .cases_b2 import _with_window

    _with_window(ctx, "g15", GUI, lambda win, check: _gui(ctx, win, files, check))
    _guarded(ctx, FRESH, lambda check: _k08(ctx, files, check))


def _page(win):
    return win.page(SECTION)


def _until_idle(win, page, secs: float = 600) -> None:
    _wait(win.app, lambda: page.running is None, secs, "the MI workspace job to finish",
          state=lambda: page.status.text())
    win.pump(0.1)


def _freeze_and_plan(page, *, maxit: int, m: int) -> None:
    page.freeze_btn.click()
    page.maxit.setValue(maxit)
    page.seed.setValue(15101)
    page.max_m.setValue(page.max_m.maximum())
    page.recommend_btn.click()
    page.m_spin.setValue(m)
    page.apply_btn.click()
    page.confirm_btn.click()


def _pooled_lm(win, page):
    page.analysis.setCurrentIndex(page.analysis.findData("lm"))
    dep = page.slot_widgets["dependent"]
    dep.combo.setCurrentIndex(dep.combo.findData("y"))
    page.slot_widgets["predictors"].selector.set_selected(["x", "g"])
    page._sync()
    page.pool_btn.click()
    _until_idle(win, page)
    return page.current_result


def _gui(ctx, win, files, check) -> None:   # noqa: C901 - one linear GUI scenario
    import pandas as pd

    from ..core import persistence
    from ..core.project import Project
    from ..mi import records
    from ..mi import results as RS

    st = win.st
    st.set_project(Project(_dataset(files["g15_mi.csv"])))
    page = _page(win)
    # ---- K10 / K02 / K01 on the plan ----
    page.freeze_btn.click()
    page.max_m.setValue(20)
    page.maxit.setValue(2)
    page.seed.setValue(15101)
    page.recommend_btn.click()
    k02 = ["[mi.plan.budget_exceeded]" in page.plan_note.text(), not page.confirm_btn.isEnabled(),
           (not page.smaller_btn.isHidden()) and "m = 20" in page.smaller_btn.text()]
    page.smaller_btn.click()
    k02 += [page.plan.m == 20, ("m", 58, 20) in page.plan.user_overrides, page.confirmed_id is None,
            page.confirm_btn.isEnabled()]
    page.m_spin.setValue(1)
    page.apply_btn.click()
    k02 += ["[mi.plan.m_one]" in page.plan_note.text(), page.plan.m == 20, page.confirmed_id is None]
    check("G15.k02.budget_m_one", dict(CHECKS)["G15.k02.budget_m_one"], [True] * 10, k02,
          evidence=page.plan_note.text()[:300])
    page.analysis.setCurrentIndex(page.analysis.findData("mann_whitney"))
    page._sync()
    txt = page.refused_view.text()
    check("G15.k10.refused_routes", dict(CHECKS)["G15.k10.refused_routes"], (False, True, []),
          (page.pool_btn.isEnabled(), "[mi.route.r22.refused]" in page.pool_note.text(),
           [r for r in ("r12", "r13", "r14", "r18", "r19", "r20") if f"[mi.route.{r}.refused]" not in txt]))
    page.m_spin.setValue(2)
    page.apply_btn.click()
    k01 = [not page.run_btn.isEnabled(), "[UI-MI-UNCONFIRMED]" in page.run_note.text()]
    page.confirm_btn.click()
    k01 += [page.run_btn.isEnabled(), page.plan.plan_id[:12] in page.plan_view.toPlainText()]
    plan_id = page.plan.plan_id
    page.run_btn.click()
    _until_idle(win, page)
    s = page.current_set
    k01 += [s is not None and s.is_complete and s.m == 2, s is not None and s.manifest["plan"]["plan_id"] == plan_id]
    check("G15.k01.unconfirmed", dict(CHECKS)["G15.k01.unconfirmed"], [True] * 6, k01, kind="app+R",
          evidence=f"plan {plan_id[:12]}; run status {page.run_status.text()[:120]!r}")
    # ---- K07: pooled MI-R03 record ----
    res = _pooled_lm(win, page)
    rec = records.verify(res.values["mi_pooled"]) if res is not None else {}
    k07 = [res is not None and res.kind == "mi_pooled", rec.get("route_id"), rec.get("m"),
           len(rec.get("per_imputation") or []), res.tables[0].name if res is not None else None]
    # ---- K09: delta grid hash before results ----
    page.delta_target.setCurrentIndex(page.delta_target.findData("y"))
    page.delta_term.setCurrentIndex(page.delta_term.findText("x"))
    page.delta_grid.setText("-1, 0, 1")
    page.delta_rationale.setText("plausible shift of up to one outcome unit")
    page.lock_btn.click()
    sp = page.sens_plan
    before = sp is not None and f"plan hash {sp.plan_hash()}" in page.sens_view.toPlainText() and page.sens_result is None
    page.delta_btn.click()
    _until_idle(win, page)
    dr = page.sens_result
    srec = RS.verify_sensitivity(dr.values["mi_sensitivity"]) if dr is not None else {}
    check("G15.k09.delta_hash", dict(CHECKS)["G15.k09.delta_hash"], (True, sp.plan_hash() if sp else None, 3),
          (before, (srec.get("plan") or {}).get("plan_hash"),
           len({x["scenario_hash"] for x in srec.get("scenario_sets") or []})), kind="app+R")
    # ---- K06: export consent ----
    page.sets_table.selectRow(0)
    page._sync()
    k06 = [not page.export_btn.isEnabled(), "[mi.store.export_consent]" in page.export_note.text()]
    out = ctx.dir("g15_exports")
    page.export_folder.setText(str(out))
    page.export_consent.setChecked(True)
    page._sync()
    page.export_btn.click()
    win.pump(0.2)
    folders = sorted(out.iterdir(), key=lambda q: q.stat().st_mtime_ns)
    long = pd.read_csv(folders[-1] / "imputations_long.csv") if folders else None
    inv = json.loads((folders[-1] / "bundle_inventory.json").read_text(encoding="utf-8")) if folders else {}
    k06 += [list(long.columns[:2]) if long is not None else None,
            sorted(int(i) for i in long[".imp"].unique()) if long is not None else None, inv.get("data_consent")]
    page.export_original.setChecked(True)
    page.export_btn.click()
    win.pump(0.2)
    newest = max(out.iterdir(), key=lambda q: q.stat().st_mtime_ns)
    long0 = pd.read_csv(newest / "imputations_long.csv")
    k06 += [sorted(int(i) for i in long0[".imp"].unique()), len(list(out.iterdir()))]
    check("G15.k06.export_consent", dict(CHECKS)["G15.k06.export_consent"],
          [True, True, [".imp", ".id"], [1, 2], True, [0, 1, 2], 2], k06)
    # ---- K07 continued: save (format 3) and reopen ----
    path = ctx.dir("g15_project") / "mi_project.sxp"
    saved = win.w._save_to(path)
    fmt = persistence.file_version(path) if path.is_file() else None
    st.dirty = False
    st.set_project(Project.open(path))
    p2 = st.project
    r2 = next((r for r in p2.results if res is not None and r.id == res.id), None)
    same = r2 is not None and records.verify(r2.values["mi_pooled"]) == rec
    check("G15.k07.sealed_reopen", dict(CHECKS)["G15.k07.sealed_reopen"],
          [True, "MI-R03", 2, 2, True, True, 3, True],
          k07[:1] + k07[1:4] + [str(k07[4]).startswith("Pooled estimates (Rubin")] + [saved, fmt, same], kind="app+R")
    # ---- K05: delete with a dependent pooled result (on the reopened project) ----
    win.pump(0.2)
    page.sets_table.selectRow(0)
    page._sync()
    k05 = [not page.delete_btn.isEnabled(), "[mi.store.delete_dependents]" in page.delete_note.text()]
    page.delete_confirm.setChecked(True)
    page._sync()
    k05.append(page.delete_btn.isEnabled())
    page.delete_btn.click()
    win.pump(0.2)
    e = p2.imputation_sets.entries.get(s.set_id) if s is not None else None
    k05 += [e is not None and e.archive is None, r2 in p2.results]
    if r2 is not None:
        page.show_result(r2)
    k05.append("Replay unavailable [mi.store.deleted]" in page.pooled_view.toPlainText())
    check("G15.k05.delete_dependents", dict(CHECKS)["G15.k05.delete_dependents"], [True] * 6, k05)
    # ---- K03: cancel mid-run ----
    st.dirty = False
    st.set_project(Project(_dataset(files["g15_mi.csv"])))
    page = _page(win)
    _freeze_and_plan(page, maxit=40, m=8)
    page.run_btn.click()
    running = page.cancel_btn.isEnabled() and "[UI-MI-RUNNING]" in page.run_note.text()
    _wait(win.app, lambda: page.progress.value() >= 1 or page.running is None, 600, "the first imputation")
    page.cancel_btn.click()
    _until_idle(win, page)
    s3 = page.current_set
    page.pool_set.setCurrentIndex(page.pool_set.findData(s3.set_id) if s3 is not None else -1)
    page.analysis.setCurrentIndex(page.analysis.findData("lm"))
    page._sync()
    check("G15.k03.cancel_incomplete", dict(CHECKS)["G15.k03.cancel_incomplete"],
          (True, "incomplete", False, True, False, True),
          (running, s3.status if s3 else None, s3.eligible_for_pooling if s3 else None,
           s3 is not None and 1 <= s3.m < 8, page.pool_btn.isEnabled(), "[mi.store.incomplete]" in page.pool_note.text()),
          kind="app+R")
    # ---- K04: project switch during a run ----
    st.dirty = False
    first = Project(_dataset(files["g15_mi.csv"]))
    st.set_project(first)
    page = _page(win)
    _freeze_and_plan(page, maxit=5, m=4)
    page.run_btn.click()
    other = Project(_dataset(files["g15_other.csv"]))
    st.dirty = False
    st.set_project(other)
    _until_idle(win, page)
    st.wait_idle(60000)
    win.pump(0.2)
    check("G15.k04.switch_discards", dict(CHECKS)["G15.k04.switch_discards"], (0, 0, True, True, True),
          (len(other.imputation_sets), len(first.imputation_sets), page.current_set is None, page.view is None,
           "discarded" in page.status.text()), kind="app+R", evidence=page.status.text()[:200])
    st.dirty = False


def _k08(ctx, files, check) -> None:
    from ..export.edu_code import EQUIVALENT_ESTIMAND_DIFFERENT_METHOD, for_result
    from ..mi import edu_binding, engine, missingness, results, routes
    from ..mi import plan as PL
    from ..mi.store import ExportConsent
    from . import v150_data
    from .cases_v150 import _run_fresh

    cases = json.loads(v150_data.load("PF15_MI_CASES_JSON"))
    d = cases["data"]
    p = ctx.dir("g15_pf15") / "data.csv"
    p.write_bytes(mi_frame(d["seed"], d["n"]).to_csv(index=False, na_rep="", lineterminator="\n").encode("utf-8"))
    ds = _dataset(p)
    view = missingness.freeze_view(ds, ds.names())
    pl = cases["plan"]
    rec0 = PL.recommend(view, pl["targets"], pl["purpose"], auxiliaries=pl["auxiliaries"], seed=pl["seed"],
                        maxit=pl["maxit"])
    plan = rec0.plan.with_m(pl["m"], recommended=rec0.plan.m)
    s = engine.run(plan, view, ctx.dir("g15_pf15_run"), ds=ds)
    w = ctx.worker()
    out = []
    try:
        for case in cases["cases"]:
            spec = routes.MIAnalysisSpec(case["key"], case["variables"], case["options"])
            rec = routes.run(w, ds, spec, s.completed_all(), results.set_identity(s),
                             workdir=ctx.dir(f"g15_pool_{case['case_id']}"))
            res = results.pooled_result(rec, s, spec, ds, edu_binding.edu_values(plan, s, spec, ds, rec))
            edu = for_result(res)
            folder = ctx.dir(f"g15_fresh_{case['case_id']}")
            (folder / "analysis.R").write_bytes(edu.code.encode("utf-8"))
            s.export_long(folder / "imputations_long.csv", ExportConsent(row_level=True, include_original=True))
            rc, vals, err = _run_fresh(ctx, folder, cases["probes"])
            tol = cases["tolerance"][case["class"]]
            k = case["terms"]
            bad = []
            if rc == 0 and rec.get("status") == "ok":
                for name, key in (("est", "qbar"), ("se", "se"), ("df", "df")):
                    v = vals.get(name)
                    col = (v if isinstance(v, list) else [v] if isinstance(v, (int, float)) else [])[-k:]
                    for j, t in enumerate(rec["terms"]):
                        b = t[key]
                        b = math.inf if b == "Inf" else float(b)
                        a = col[j] if j < len(col) else None
                        ok = a is not None and ((math.isinf(b) and a == b) or
                                                abs(a - b) <= max(tol["abs"], tol["rel"] * max(abs(a), abs(b))))
                        if not ok:
                            bad.append(f"{t['term']}.{name}: R {a!r} vs app {b!r}")
            out.append((case["case_id"], rec.get("status"), rec.get("route_id") == case["route"],
                        edu.status == EQUIVALENT_ESTIMAND_DIFFERENT_METHOD, rc, bad))
    finally:
        w.stop()
    check("G15.k08.pf15_fresh_r", dict(CHECKS)["G15.k08.pf15_fresh_r"],
          [(c["case_id"], "ok", True, True, 0, []) for c in cases["cases"]], out, kind="script-R",
          tol="V15-PF15 mi_cases.json: closed form rel 1e-9, iterative rel 1e-6")
