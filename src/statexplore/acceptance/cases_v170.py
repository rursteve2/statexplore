"""Acceptance case of SX-ACC-1.7.0-1 (v1.7.0 CFA / SEM): S170, executed inside the application that runs the kit (the
frozen executable for a kit run). One or more checks per row of the owner's verification tracker (03, rows A01-A03,
B01-B08, C05-C08, D01-D04, E01-E03), on the owner's synthetic controls and the oracle-generated inputs, all regenerated
here byte for byte (s170_inputs; pinned SHA-256 in s170_data.INPUT_SHA256 - a mismatch stops every comparison), through
the public non-GUI routes of analysis/sem (engine.fit, invariance.run, nested.compare, bootstrap.fit, mediation.build,
cfa_copy, state, report, viz.sem_diagram, export.code_views / sem_export / exporters, core.project).

Expected values are independent of the code under test: exact fractions / hand algebra (README of the handoff
fixtures, spec 02) and the frozen independent references of workstream oracle (pure NumPy / SciPy, no lavaan;
s170_data.REF). Tolerances are the PLAN.md predeclared ones, never widened: algebra 1e-10; ML / MLR estimates and SE
(and Wald CI) 1e-6 absolute; fit statistics 1e-6 relative; WLSMV vs the independent DWLS reference 1e-5. Recorded
deviations are not compared (stated in the evidence): DEV-170-B02 (WLSMV SE / test statistics; R-replay only) and the
historical predeclared MLR variant (DEV-170-03: the corrected oracle variant lavaan_yb_mplus is used). Quantities without
an independent reference (bootstrap intervals, ordinal multigroup tests, designed non-convergence) are checked by
replay / structure only and the check says so. E03 covers what a kit run can: 200,000 rows (the 1,000,000-row run is
tests/test_v170_res_stress.py in the suite of record), repeated fits, cancellation and no orphan R process.

  S170.inputs.regenerated            the 15 regenerated inputs equal their pinned SHA-256
  S170.A01.efa_copy_recorded         EFA -> CFA copy only through an explicit mapping, recorded, warns on the same cases,
                                     incomplete / invalid mappings refused, input data unchanged
  S170.A02.builder_refusals          invalid syntax, cycles, ambiguous / unknown names, unsupported settings and R code
                                     refused with typed ids before R; the slot keeps its previous model
  S170.A03.roundtrip_stale_export    builder parameters = syntax = stored record (hash), emit / parse fixed point, undo;
                                     a stale fit cannot be exported as current (sem.state.stale), current again after undo
  S170.B01.implied_matrix            population_cov.csv: all 21 implied entries incl. .56 and .272 (1e-10)
  S170.B02.ml_mlr_estimates_fit      continuous.csv ML estimates / SE / CI vs oracle (1e-6), fit (1e-6 rel); MLR robust
                                     SE (1e-6) and scaled test vs the corrected variant lavaan_yb_mplus (1e-6 rel)
  S170.B03.fiml_listwise_samples     missing.csv: listwise 1080 (540 / 540), FIML 1200 usable, FIML estimates vs oracle
  S170.B04.wlsmv_thresholds          ordinal.csv: five ordered levels, 4 increasing thresholds, thresholds / loadings /
                                     residual variances vs the DWLS 'outer' reference (1e-5); probit / delta
  S170.B05.ordinal_refusals_binary   ordinal FIML refused, mixed indicators refused, empty declared level blocks, binary
                                     undeclared refused, a declared binary item handled with one threshold, never recoded
  S170.B06.designed_failures_flagged Heywood (theta x1 vs oracle), under-identified (df -1), singular covariance refused
                                     before R, iteration limit 2 not converged: all flagged NOT INTERPRETABLE
  S170.B07.nested_comparisons        ML LR differences of the invariance pairs vs oracle; incompatible samples and the
                                     wrong direction blocked
  S170.B08.additional_models         second-order, cross-loading and residual-covariance models vs oracle
  S170.C05.observed_mediation_exact  paths.csv a = .5, b = .4, direct .1, indirect .2, total .3 (1e-6), exact SE, defined
                                     = product / sum (1e-10), saturated caveat
  S170.C06.latent_mediation          parallel and serial latent mediation vs oracle incl. delta-method SE (1e-6)
  S170.C07.bootstrap_seed_failures   same seed bit-identical, other seed differs, percentile limits recomputed, failed
                                     resamples counted (vs an independent base-R recomputation), unsupported routes refused
  S170.C08.latent_interaction_refused latent interaction refused (syntax, imported, engine) with nothing fitted; latent
                                     mediation still fits
  S170.D01.reliability_ave_htmt      AVE A = 1.49/3, omega, HTMT / HTMT2 of the population matrix (exact / 1e-10)
  S170.D02.invariance_partial        configural / metric / scalar / strict and partial releases vs oracle, LR differences
  S170.D03.ordinal_threshold_shift   configural thresholds of both ordinal files vs reference (1e-5); only a2 in B moves
  S170.D04.group_structural_paths    structural equality across groups vs oracle (LR, Wald, betas); latent means guarded
  S170.E01.outputs_agree             diagram, compact table, narrative, three teaching levels, five R views agree with
                                     the contract; the complete view replays bit-identically in a fresh Rscript
  S170.E02.projects_recovery_replay  save / reopen current, an older project (pinned 52S fixture) takes a SEM fit,
                                     interrupted save leaves the file intact, offline replay of the exported R bundle
  S170.E03.stress_cancel_no_orphans  200,000 rows, 5 repeated identical fits, bootstrap cancel kills R and records
                                     nothing, refit works, no R process left
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import subprocess
import threading
import time
from fractions import Fraction
from pathlib import Path
from typing import Any

from .cases_a7 import _guarded

S170_CHECKS = [
    ("S170.inputs.regenerated", "the 15 regenerated synthetic inputs equal their pinned SHA-256"),
    ("S170.A01.efa_copy_recorded", "A01 EFA copy explicit, recorded, same-case warning, no input change"),
    ("S170.A02.builder_refusals", "A02 invalid syntax, cycles, ambiguous names, unsupported settings refused safely"),
    ("S170.A03.roundtrip_stale_export", "A03 model round trip across builder / syntax / record; stale never exported "
                                        "as current"),
    ("S170.B01.implied_matrix", "B01 all 21 implied entries incl. .56 and .272 (1e-10)"),
    ("S170.B02.ml_mlr_estimates_fit", "B02 ML / MLR estimates, SE, CI and fit variants vs the independent oracle"),
    ("S170.B03.fiml_listwise_samples", "B03 1080 complete cases, 1200 usable for FIML, FIML estimates vs oracle"),
    ("S170.B04.wlsmv_thresholds", "B04 five ordered levels, thresholds and WLSMV vs the DWLS reference (1e-5)"),
    ("S170.B05.ordinal_refusals_binary", "B05 FIML refused for ordinal, empty levels block, binary handled explicitly"),
    ("S170.B06.designed_failures_flagged", "B06 non-convergence, singularity, negative residual, under-identification "
                                           "flagged"),
    ("S170.B07.nested_comparisons", "B07 corrected nested comparisons vs oracle; incompatible samples blocked"),
    ("S170.B08.additional_models", "B08 second-order, cross-loading and residual-covariance models vs oracle"),
    ("S170.C05.observed_mediation_exact", "C05 a=.5, b=.4, direct=.1, indirect=.2, total=.3, saturated caveat"),
    ("S170.C06.latent_mediation", "C06 parallel and serial latent mediation incl. uncertainty vs oracle"),
    ("S170.C07.bootstrap_seed_failures", "C07 bootstrap seed replay, failed fit counts, unsupported routes refused"),
    ("S170.C08.latent_interaction_refused", "C08 latent interaction refused without fitting a reduced model; latent "
                                            "mediation available"),
    ("S170.D01.reliability_ave_htmt", "D01 AVE A = 1.49/3, reliability and HTMT vs the independent exact reference"),
    ("S170.D02.invariance_partial", "D02 group constraints, intercepts, residuals and partial releases vs oracle"),
    ("S170.D03.ordinal_threshold_shift", "D03 threshold identification and the changed item a2 in group B"),
    ("S170.D04.group_structural_paths", "D04 structural paths compared across groups; latent means guarded"),
    ("S170.E01.outputs_agree", "E01 diagrams, table, narrative, three teaching levels and five R views agree"),
    ("S170.E02.projects_recovery_replay", "E02 projects: save / reopen, older project, failed save, offline replay"),
    ("S170.E03.stress_cancel_no_orphans", "E03 200k rows, repeated fits, cancellation and no orphan R process "
                                          "(the 1M-row run is in the suite of record)"),
]
CHECK_IDS = {"S170": [c for c, _ in S170_CHECKS]}
_NAME = dict(S170_CHECKS)

ALG, EST, FIT_REL, WLS = 1e-10, 1e-6, 1e-6, 1e-5            # PLAN.md predeclared tolerances (never widened)
CFA = "A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3\n"
ITEMS = ("a1", "a2", "a3", "b1", "b2", "b3")
C05_SYNTAX = "m ~ a*x\ny ~ b*m + cp*x\nind := a*b\ntot := cp + a*b"
LAT4 = {"X": ("x1", "x2", "x3"), "M1": ("m1", "m2", "m3"), "M2": ("w1", "w2", "w3"), "Y": ("y1", "y2", "y3")}
OLD_PROJECT = "StatExplore_Test52S_Persistence.sxp"
SEQ4 = ("configural", "metric", "scalar", "strict")
ORD_SEQ = ("configural", "thresholds", "loadings", "intercepts")
LARGE_N = 200_000


class _State:
    def __init__(self, ctx):
        self.ctx = ctx
        self.paths: dict[str, Path] = {}
        self.inputs_ok = False
        self._worker = None
        self._session = None
        self.cache: dict[str, Any] = {}

    @property
    def worker(self):
        if self._worker is None:
            self._worker = self.ctx.worker()
        return self._worker

    @property
    def sess(self):
        if self._session is None:
            from ..analysis.session import RSession

            self._session = RSession(self.worker, self.ctx.dir("r"))
        return self._session

    def stop(self):
        if self._worker is not None:
            try:
                self._worker.stop()
            finally:
                self._worker, self._session = None, None

    def ds(self, name: str, ordinal: bool = False):
        if not self.inputs_ok:
            raise RuntimeError("the regenerated inputs differ from their pins: nothing is compared")
        from ..core.importers import import_file

        d = import_file(self.paths[name])
        if ordinal:
            from ..core.variables import Measure

            for n in ITEMS:
                d.set_variable_field(n, "measure", Measure.ORDINAL)
        return d

    def fit(self, key: str, data: str, text: str, ordinal: bool = False, **opts):
        if key not in self.cache:
            from ..analysis.sem import SemOptions, parse
            from ..analysis.sem import engine as E

            self.cache[key] = E.fit(self.sess, self.ds(data, ordinal), parse(text, SemOptions(**opts)))[0]
        return self.cache[key]


def case_s170(ctx) -> None:
    """The v1.7.0 CFA / SEM acceptance (see the module text)."""
    S = _State(ctx)
    steps = [_inputs, _a01, _a02, _a03, _b01, _b02, _b03, _b04, _b05, _b06, _b07, _b08, _c05, _c06, _c07, _c08,
             _d01, _d02, _d03, _d04, _e01, _e02, _e03]
    try:
        for (cid, _n), fn in zip(S170_CHECKS, steps):
            _guarded(ctx, [(cid, _NAME[cid])], lambda check, fn=fn: fn(S, check))
    finally:
        S.stop()


# ==== helpers ===========================================================================================================
def _rel(a, b) -> float:
    if a is None or b is None:
        return 0.0 if a is None and b is None else math.inf
    return abs(a - b) / abs(b) if b != 0 else abs(a - b)


def _max(xs) -> float:
    xs = [x for x in xs]
    return max(xs) if xs else math.inf


def _report(S, check, cid, conds: dict[str, bool], num: dict[str, Any], tol: str, kind: str = "app+R",
            note: str = "") -> None:
    """One check from named conditions: expected every condition True; the measured differences are evidence."""
    check(cid, _NAME[cid], {k: True for k in conds}, {k: bool(v) for k, v in conds.items()}, tol=tol, kind=kind,
          evidence=(note + " " if note else "") + json.dumps(num, default=str)[:1500])


def _key(text: str, latents=(), second_order=False):
    for op in ("=~", "~~", "~1", "~"):
        if f" {op}" in text:
            lhs, rhs = (x.strip() for x in text.split(f" {op}", 1))
            if op == "~" and second_order and lhs in latents and rhs in latents:
                return (rhs, "=~", lhs)                          # oracle F ~ G == lavaan G =~ F (second order)
            return (lhs, op, "" if op == "~1" else rhs)
    raise ValueError(text)


def _index(params):
    idx = {}
    for p in params:
        for g in (p.get("group"), p.get("group_label")):
            idx[(g, p["lhs"], p["op"], p["rhs"])] = p
            if p["op"] == "~~":
                idx[(g, p["rhs"], p["op"], p["lhs"])] = p
    return idx


def _cmp_cells(params, cells, latents=(), second_order=False, ci=False):
    """Max |app - oracle| of est / se (/ CI) over every oracle cell [lavaan text, group, est, se(, lo, hi)]; missing
    cells are counted (a missing cell fails the check)."""
    idx = _index(params)
    de, dse, dci, missing = [], [], [], []
    for cell in cells:
        k = _key(cell[0], latents, second_order)
        g = 1 if cell[1] == "all" else cell[1]
        p = idx.get((g,) + k)
        if p is None:
            missing.append(cell[0])
            continue
        de.append(abs(p["est"] - cell[2]))
        dse.append(abs(p["se"] - cell[3]))
        if ci:
            dci += [abs(p["ci_lower"] - cell[4]), abs(p["ci_upper"] - cell[5])]
    return {"n": len(de), "missing": missing, "est": _max(de), "se": _max(dse), "ci": _max(dci) if ci else 0.0}


def _cells_ok(d, tol=EST) -> bool:
    return d["n"] > 0 and not d["missing"] and d["est"] <= tol and d["se"] <= tol and d["ci"] <= tol


def _measures(res) -> dict:
    return res.values["sem"]["blocks"]["fit_full"]["measures"]


def _ps(c) -> dict:
    return {(p["lhs"], p["op"], p["rhs"]): p for p in c["parameters"]}


def _refusal(call):
    from ..analysis.sem import SemRefused

    try:
        call()
    except SemRefused as e:
        return e.rid
    return None


class _NoR:
    def run(self, *a, **k):
        raise AssertionError("R must not run for a refused model")


def _fresh_r(S, text: str, folder: Path, name: str, env_extra: dict | None = None, timeout: int = 900):
    """A fresh `Rscript --vanilla` with the application's R libraries (base + additions)."""
    from ..rbridge.locate import r_library, r_libs_env

    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_text(text, encoding="utf-8")
    env = dict(os.environ, R_LIBS=r_libs_env(str(r_library())), OPENBLAS_NUM_THREADS="1")
    env.pop("STATEXPLORE_R_LIB_EXTRA", None)
    env.update(env_extra or {})
    return subprocess.run([str(S.ctx.rscript), "--vanilla", name], cwd=folder, env=env, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def _dump(expr: str, out: Path) -> str:
    return (f"\nwriteLines(jsonlite::toJSON({expr}, digits = I(17), na = 'null', auto_unbox = TRUE), "
            f"{json.dumps(out.as_posix())})\n")


def _r_descendants() -> list:
    """(pid, image) of every R process descending from this process (Windows CIM; [] elsewhere)."""
    if os.name != "nt":
        return []
    out = subprocess.run(["powershell", "-NoProfile", "-Command",
                          "Get-CimInstance Win32_Process | ForEach-Object { \"$($_.ProcessId),$($_.ParentProcessId),"
                          "$($_.Name)\" }"], capture_output=True, text=True, timeout=120,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
    kids: dict[int, list] = {}
    for line in out.splitlines():
        parts = line.strip().split(",", 2)
        if len(parts) == 3 and parts[0].isdigit() and parts[1].isdigit():
            kids.setdefault(int(parts[1]), []).append((int(parts[0]), parts[2]))
    me, found, todo = os.getpid(), [], [os.getpid()]
    while todo:
        for p, n in kids.get(todo.pop(), []):
            if p != me:
                found.append((p, n))
                todo.append(p)
    return [(p, n) for p, n in found if n.lower() in ("rscript.exe", "rterm.exe", "r.exe")]


# ==== checks ============================================================================================================
def _inputs(S, check) -> None:
    from . import s170_data as D
    from . import s170_inputs as G

    folder = S.ctx.dir("data")
    got = {}
    for name, data in G.all_inputs().items():
        p = folder / name
        p.write_bytes(data)
        S.paths[name] = p
        got[name] = hashlib.sha256(data).hexdigest()
    S.inputs_ok = got == D.INPUT_SHA256
    check("S170.inputs.regenerated", _NAME["S170.inputs.regenerated"], D.INPUT_SHA256, got, kind="app",
          evidence="generators: handoff fixtures/generate.py (seed 170018) and tools/oracle170 case_b06_b08.py / "
                   "case_c06_d04.py, ported in acceptance/s170_inputs.py")


def _a01(S, check) -> None:
    from ..analysis.builders import BY_KEY
    from ..analysis.framework import run_analysis
    from ..analysis.sem import parse
    from ..analysis.sem import binding as B
    from ..analysis.sem import cfa_copy as CC
    from ..analysis.sem import engine as E

    ds = S.ds("continuous.csv")
    before = B.data_identity(ds)
    efa = run_analysis(S.sess, ds, BY_KEY["fa_efa"], {"items": list(ITEMS)}, {"n_factors": 2, "rotation": "oblimin"})[0]
    pat = CC.efa_pattern(efa)
    incomplete = _refusal(lambda: CC.copy_efa_to_cfa(efa, ds, {"A": ["a1", "a2", "a3"], "B": ["b1", "b2"]}))
    invalid = _refusal(lambda: CC.copy_efa_to_cfa(efa, ds, {"A": ["a1", "a2", "zz"]}))
    m = CC.copy_efa_to_cfa(efa, ds, {"A": ["a1", "a2", "a3"], "B": ["b1", "b2", "b3"]})
    src = m.meta["efa_source"]
    res, _ = E.fit(S.sess, ds, m)
    ex = res.values["sem"].get("exploration") or {}
    conds = {"efa_ok": efa.status.value in ("ok", "warning"),
             "suggestion_only": "SUGGESTION ONLY" in pat["suggestion_note"],
             "incomplete_refused": incomplete == "sem.cfa.efa_copy_incomplete",
             "invalid_refused": invalid == "sem.cfa.efa_copy_invalid",
             "explicit_mapping_only": m.model_hash() == parse(CFA).model_hash(),
             "recorded": src["result_id"] == efa.id and src["items"] == list(ITEMS) and src["excluded"] == [],
             "case_rows_recorded": len(src["case_rows"]) == 1200,
             "same_cases_warning": ex.get("overlap_n") == 1200 and "same cases" in str(ex.get("warning", "")),
             "input_unchanged": B.data_identity(ds) == before}
    _report(S, check, "S170.A01.efa_copy_recorded", conds, {"overlap": ex.get("overlap_n"), "pattern": pat.get("m")},
            "exact")


def _a02(S, check) -> None:
    from ..analysis.sem import SemOptions, parse
    from ..analysis.sem import engine as E
    from ..analysis.sem import state as S_

    ds = S.ds("continuous.csv")
    want = {"A =~ a1 + a2 +": "sem.syntax.parse_error", "y ~ x\nx ~ y": "sem.model.nonrecursive",
            CFA + "A ~ A": "sem.model.nonrecursive", CFA + "a1 | t1": "sem.syntax.operator_not_allowed",
            "x <- 1": "sem.syntax.free_form", CFA + "A =~ a1": "sem.syntax.duplicate",
            CFA + "C <~ b1 + b2": "sem.syntax.operator_not_allowed",
            'A =~ a1 + label("x")*a2 + a3': "sem.syntax.modifier_not_allowed"}
    got = {t: _refusal(lambda t=t: parse(t)) for t in want}
    eng = {"a1 =~ a2 + a3 + b1": "sem.model.ambiguous_name", "A =~ a1 + a2 + zz": "sem.model.unknown_name"}
    for t in eng:
        r, _ = E.fit(_NoR(), ds, parse(t))
        got[t] = (r.values.get("refusal") or {}).get("id") if r.status.value == "invalid" and not r.script else "FIT"
    opts = {"cluster": dict(cluster="group"), "weights": dict(weights="id"), "imputation": dict(imputation="pooled"),
            "ordinal_fiml": dict(estimator="WLSMV", ordered=ITEMS, missing="fiml")}
    owant = {"cluster": "sem.options.design_not_supported", "weights": "sem.options.design_not_supported",
             "imputation": "sem.options.design_not_supported", "ordinal_fiml": "sem.options.ordinal_fiml"}
    for k, o in opts.items():
        got[k] = _refusal(lambda o=o: parse(CFA, SemOptions(**o)))
    slot = S_.SemSlot(parse(CFA))
    before = slot.model
    kept = _refusal(lambda: slot.edit_syntax("y ~ x\nx ~ y")) == "sem.model.nonrecursive" and slot.model is before
    expected = {**want, **eng, **owant, "slot_keeps_previous_model": True}
    check("S170.A02.builder_refusals", _NAME["S170.A02.builder_refusals"], expected, {**got,
          "slot_keeps_previous_model": kept}, kind="app", evidence="no R process was used (engine refusals with a "
                                                                    "session that raises on any R call)")


def _a03(S, check) -> None:
    from ..analysis.sem import Param, SemModel, emit, parse
    from ..analysis.sem import report as RP
    from ..analysis.sem import state as S_
    from ..core.project import Project
    from ..export.bundle import ExportError
    from ..export.sem_export import export_publication

    built = SemModel(tuple(Param("=~", f, i) for f, items in (("A", ITEMS[:3]), ("B", ITEMS[3:])) for i in items))
    m = parse(CFA)
    text = emit(m)
    rec = SemModel.from_dict(json.loads(json.dumps(m.to_dict())))
    conds = {"builder_eq_syntax": built.model_hash() == m.model_hash(),
             "emit_parse_fixed_point": parse(text) == m and emit(parse(text)) == text,
             "record_round_trip": rec.model_hash() == m.model_hash() and rec == m}
    ds = S.ds("continuous.csv")
    r = S.fit("cfa_ml", "continuous.csv", CFA)
    proj = Project(ds)
    proj.add_result(r, {})
    slot = proj.sem.add(S_.SemSlot(m))
    conds["recorded_current"] = bool(slot.record_fit(r, ds)) and slot.status(ds).current
    out = S.ctx.dir("a03")
    conds["current_exports"] = bool(export_publication(proj, r.id, out / "current"))
    slot.edit_syntax(CFA + "a1 ~~ b1\n")
    try:
        export_publication(proj, r.id, out / "stale")
        stale_refused = False
    except ExportError as e:
        stale_refused = "sem.state.stale" in str(e)
    conds["stale_refused"] = stale_refused
    conds["stale_labelled"] = "PREVIOUS RESULT" in RP.narrative(r, proj)
    slot.undo()
    conds["undo_current_again"] = slot.status(ds).current and bool(export_publication(proj, r.id, out / "again"))
    _report(S, check, "S170.A03.roundtrip_stale_export", conds, {"hash": m.model_hash()[:16]}, "exact")


def _b01(S, check) -> None:
    from . import s170_data as D

    lam = dict(zip(ITEMS, (Fraction("0.8"), Fraction("0.7"), Fraction("0.6"), Fraction("0.85"), Fraction("0.75"),
                           Fraction("0.65"))))
    text = ("A =~ 0.8*a1 + 0.7*a2 + 0.6*a3\nB =~ 0.85*b1 + 0.75*b2 + 0.65*b3\nA ~~ 1*A\nB ~~ 1*B\nA ~~ 0.4*B\n"
            + "".join(f"{v} ~~ {float(1 - lam[v] ** 2)!r}*{v}\n" for v in ITEMS))
    imp = S.fit("b01", "continuous.csv", text).values["sem"]["blocks"]["implied"][0]["cov"]
    ix = {n: i for i, n in enumerate(imp["rnames"])}

    def hand(a, b):                                           # README: standardized factors, phi .4, theta 1 - l^2
        if a == b:
            return Fraction(1)
        return lam[a] * lam[b] * (1 if a[0] == b[0] else Fraction("0.4"))
    diffs = {f"{a},{b}": abs(imp["rows"][ix[a]][ix[b]] - float(hand(a, b))) for e in D.REF["B01"]["entries"]
             for a, b in [(e[0], e[1])]}
    oracle_same = all(hand(e[0], e[1]) == Fraction(e[2]) for e in D.REF["B01"]["entries"])
    conds = {"21_entries": len(diffs) == 21, "all_within_1e-10": max(diffs.values()) <= ALG,
             "a1_a2_.56": abs(imp["rows"][ix["a2"]][ix["a1"]] - 0.56) <= ALG,
             "a1_b1_.272": abs(imp["rows"][ix["b1"]][ix["a1"]] - 0.272) <= ALG,
             "hand_equals_oracle_fractions": oracle_same and Fraction(D.REF["B01"]["a1_a2"]) == Fraction("0.56")
             and Fraction(D.REF["B01"]["a1_b1"]) == Fraction("0.272")}
    _report(S, check, "S170.B01.implied_matrix", conds, {"max_abs": max(diffs.values())}, "abs 1e-10")


def _b02(S, check) -> None:
    from . import s170_data as D

    ml = S.fit("cfa_ml", "continuous.csv", CFA)
    mlr = S.fit("cfa_mlr", "continuous.csv", CFA, estimator="MLR")
    R = D.REF
    d_ml = _cmp_cells(ml.values["sem"]["parameters"], R["B02_ML"]["cells"], ci=True)
    d_mlr = _cmp_cells(mlr.values["sem"]["parameters"], R["B02_MLR"]["cells"])
    fm, f = _measures(ml), R["B02_ML"]["fit"]
    fit_rel = {k: _rel(fm[a], f[k]) for a, k in (("chisq", "chisq"), ("cfi", "cfi"), ("tli", "tli"),
                                                  ("rmsea", "rmsea_N"), ("logl", "loglik"))}
    fr, sc = _measures(mlr), R["B02_MLR"]["scaled"]
    sc_rel = {k: _rel(fr[a], sc[k]) for a, k in (("chisq.scaling.factor", "scaling_factor"),
                                                 ("chisq.scaled", "chisq_scaled"), ("cfi.scaled", "cfi_scaled"),
                                                 ("rmsea.scaled", "rmsea_scaled_N"))}
    lo = mlr.values["sem"]["lavaan_options"]
    conds = {"ml_est_se_ci": _cells_ok(d_ml), "ml_fit_rel": max(fit_rel.values()) <= FIT_REL,
             "df_npar": (fm["df"], fm["npar"]) == (f["df"], f["npar"]),
             "mlr_robust_se": _cells_ok(d_mlr), "mlr_scaled_rel": max(sc_rel.values()) <= FIT_REL,
             "mlr_options": lo["se"] == "robust.huber.white" and "yuan.bentler.mplus" in lo["test"],
             "interpretable": ml.values["sem"]["admissibility"]["interpretable"] is True}
    _report(S, check, "S170.B02.ml_mlr_estimates_fit", conds, {"ml": d_ml, "mlr": d_mlr, "fit_rel": fit_rel,
                                                               "scaled_rel": sc_rel},
            "abs 1e-6 (est / SE / CI); rel 1e-6 (fit)",
            note="MLR scaled test vs the corrected oracle variant lavaan_yb_mplus (DEV-170-03);")


def _b03(S, check) -> None:
    from . import s170_data as D

    R = D.REF["B03"]
    lw = S.fit("b03_lw", "missing.csv", CFA)
    fi = S.fit("b03_fiml", "missing.csv", CFA, missing="fiml")
    lw2 = S.fit("b03_lw_mg", "missing.csv", CFA, group="group")
    d = _cmp_cells(fi.values["sem"]["parameters"], R["fiml"]["cells"])
    c = R["counts"]
    conds = {"listwise_1080": lw.values["sem"]["sample"]["analysis_n"] == lw.n_used == c["listwise_N"] == 1080,
             "listwise_540_540": lw2.values["sem"]["sample"]["nobs"] == [c["listwise_per_group"]["A"],
                                                                         c["listwise_per_group"]["B"]] == [540, 540],
             "fiml_1200": fi.values["sem"]["sample"]["analysis_n"] == fi.n_used == c["fiml_usable_N"] == 1200,
             "fiml_est_se": _cells_ok(d),
             "fiml_chisq": _rel(_measures(fi)["chisq"], R["fiml"]["chisq"]) <= FIT_REL,
             "listwise_chisq": _rel(_measures(lw)["chisq"], R["listwise"]["chisq"]) <= FIT_REL,
             "assumption_texts": "MAR" in fi.values["sem"]["assumptions"]["missing_text"]
             and "MCAR" in lw.values["sem"]["assumptions"]["missing_text"]}
    _report(S, check, "S170.B03.fiml_listwise_samples", conds, {"fiml": d}, "exact counts; abs 1e-6; rel 1e-6")


def _b04(S, check) -> None:
    from . import s170_data as D

    R = D.REF["B04"]
    res = S.fit("b04", "ordinal.csv", CFA, ordinal=True, estimator="WLSMV", ordered=ITEMS, scaling="unit_variance")
    c = res.values["sem"]
    od = c["ordinal"]
    ps = _ps(c)
    dth, dl, levels, incr = [], [], True, True
    for it in od["items"]:
        levels &= it["levels"] == R["levels"][it["variable"]] == ["1", "2", "3", "4", "5"] and it["n_thresholds"] == 4
        est = [t["est"] for t in it["per_group"][0]["thresholds"]]
        incr &= est == sorted(est)
        dth += [abs(a - b) for a, b in zip(est, R["thresholds"][it["variable"]])]
    for lab, (est, resvar) in R["stdlv"].items():
        key = ("A" if lab[-2] == "a" else "B", "=~", lab[-2:]) if lab.startswith("lambda") else ("A", "~~", "B")
        dl.append(abs(ps[key]["est"] - est))
        if resvar is not None:
            dl.append(abs(ps[(lab[-2:], "~~", lab[-2:])]["est"] - resvar))
    lo = c["lavaan_options"]
    conds = {"five_levels_four_thresholds": levels and len(od["items"]) == 6, "thresholds_increasing": incr,
             "thresholds_1e-5": len(dth) == 24 and max(dth) <= WLS, "loadings_resvar_1e-5": max(dl) <= WLS,
             "probit_delta": od["link"] == "probit" and od["parameterization"] == "delta",
             "dwls_options": lo["estimator"] == "DWLS" and lo["se"] == "robust.sem",
             "df": c["fit_report"]["df"] == R["df"]}
    _report(S, check, "S170.B04.wlsmv_thresholds", conds, {"thr": max(dth), "lambda_resvar": max(dl)}, "abs 1e-5",
            note="WLSMV SE / scaled test statistics not compared (DEV-170-B02: R-replay verified only);")


def _b05(S, check) -> None:
    import pandas as pd

    from ..analysis.sem import SemOptions, parse
    from ..analysis.sem import engine as E
    from ..core.importers import import_file
    from ..core.variables import Measure

    folder = S.ctx.dir("b05")
    got, want = {}, {}
    ds = S.ds("ordinal.csv", ordinal=True)
    r, _ = E.fit(_NoR(), ds, parse(CFA).with_options(estimator="WLSMV", ordered=ITEMS, missing="fiml"))
    got["ordinal_fiml"] = ((r.values.get("refusal") or {}).get("id"), r.script == "")
    want["ordinal_fiml"] = ("sem.options.ordinal_fiml", True)
    r, _ = E.fit(_NoR(), ds, parse(CFA, SemOptions(estimator="WLSMV", ordered=("a1", "a2", "a3"),
                                                   treat_continuous=("b1", "b2", "b3"))))
    got["mixed"], want["mixed"] = (r.values.get("refusal") or {}).get("id"), "sem.cfa.mixed_indicators"
    df = pd.read_csv(S.paths["ordinal.csv"])                       # copy-only mutations
    df.loc[df["a2"] == 5, "a2"] = 4
    df.to_csv(folder / "drop5.csv", index=False)
    d5 = import_file(folder / "drop5.csv")
    for n in ITEMS:
        d5.set_variable_field(n, "measure", Measure.ORDINAL)
        d5.var(n).value_labels = {float(k): str(k) for k in range(1, 6)}          # declared 5-point scale
    r, _ = E.fit(_NoR(), d5, parse(CFA, SemOptions(estimator="WLSMV", ordered=ITEMS)))
    got["empty_level"] = ((r.values.get("refusal") or {}).get("id"),
                          (r.values.get("sem") or {}).get("preflight", {}).get("empty_categories"))
    want["empty_level"] = ("sem.data.empty_category", [{"variable": "a2", "group": "", "category": "5"}])
    df = pd.read_csv(S.paths["ordinal.csv"])
    df["a1"] = (df["a1"] > 3).astype(int) + 1
    df.to_csv(folder / "binary.csv", index=False)

    def binary_ds():
        d = import_file(folder / "binary.csv")
        d.set_variable_field("a1", "measure", Measure.BINARY)
        for n in ITEMS[1:]:
            d.set_variable_field(n, "measure", Measure.ORDINAL)
        return d
    got["binary_undeclared"] = _refusal(lambda: E.prepare(binary_ds(), parse(CFA, SemOptions(
        estimator="ML", treat_continuous=ITEMS[1:]))))
    want["binary_undeclared"] = "sem.model.ordinal_undeclared"
    res, _ = E.fit(S.sess, binary_ds(), parse(CFA, SemOptions(estimator="WLSMV", ordered=ITEMS)))
    od = res.values["sem"].get("ordinal") or {}
    a1 = next((x for x in od.get("items", []) if x["variable"] == "a1"), {})
    got["binary_declared"] = (res.status.value, a1.get("binary"), a1.get("levels"), a1.get("n_thresholds"),
                              od.get("binary"), "never recoded" in str(od.get("binary_text", "")))
    want["binary_declared"] = ("ok", True, ["1", "2"], 1, ["a1"], True)
    check("S170.B05.ordinal_refusals_binary", _NAME["S170.B05.ordinal_refusals_binary"], want, got, kind="app+R",
          evidence="refusals ran with a session that raises on any R call; the binary item fitted with WLSMV")


def _b06(S, check) -> None:
    from . import s170_data as D
    from ..analysis.sem import parse
    from ..analysis.sem import engine as E

    R = D.REF["B06"]
    hey = S.fit("b06_hey", "b06_heywood.csv", "F =~ x1 + x2 + x3", scaling="unit_variance")
    ad = hey.values["sem"]["admissibility"]
    neg = ad["negative_residual_variances"]
    und = S.fit("b06_und", "b06_underidentified.csv", "F =~ u1 + u2", scaling="unit_variance")
    au = und.values["sem"]["admissibility"]
    npd, _ = E.fit(_NoR(), S.ds("b06_nonpd.csv"), parse("F =~ v1 + v2 + v3 + v4"))
    nc = S.fit("b06_nc", "continuous.csv", CFA, iter_max=2)
    cn = nc.values["sem"]
    dth = abs(neg[0]["est"] - R["theta_x1"]) if neg else math.inf
    conds = {"heywood_flagged": hey.status.value == "warning" and ad["admissible"] is False
             and ad["interpretable"] is False and [x["variable"] for x in neg] == ["x1"]
             and hey.messages[0].startswith("NOT INTERPRETABLE"),
             "heywood_theta_x1_1e-6": dth <= EST,
             "underidentified_flagged": au["identified"] is False and au["interpretable"] is False
             and au["df"] == R["und_df"] == -1,
             "singular_refused_before_r": R["nonpd_dependency"] and npd.status.value == "invalid"
             and npd.values["refusal"]["id"] == "sem.data.not_positive_definite",
             "nonconvergence_flagged": cn["convergence"]["converged"] is False and "maxit = 2L" in nc.script
             and cn["admissibility"]["interpretable"] is False}
    _report(S, check, "S170.B06.designed_failures_flagged", conds, {"theta_x1_diff": dth},
            "abs 1e-6 (theta x1); flags exact", note="designed non-convergence has no oracle value: flag only;")


def _b07(S, check) -> None:
    from . import s170_data as D
    from ..analysis.sem import nested as N

    ds = S.ds("continuous.csv")
    fits = {s: S.fit(f"mg_{s}", "continuous.csv", CFA, group="group", group_equal=ge)
            for s, ge in (("configural", ()), ("metric", ("loadings",)), ("scalar", ("loadings", "intercepts")),
                          ("strict", ("loadings", "intercepts", "residuals")))}
    num, ok = {}, True
    for key, r0, r1 in (("metric_vs_configural", "metric", "configural"), ("scalar_vs_metric", "scalar", "metric"),
                        ("strict_vs_scalar", "strict", "scalar")):
        p = N.compare(S.sess, ds, fits[r0], fits[r1])[0].values[N.KIND]
        o = D.REF["B07"][key]
        lv = p.get("lavaan") or {}
        d = [_rel(lv.get("diff"), o[0]), abs((lv.get("pvalue") or math.inf) - o[2]),
             _rel((p.get("recomputed") or {}).get("lr_chisq"), o[0])]
        num[key] = max(d)
        ok &= p.get("state") == "computed" and p.get("method") == "standard" and lv.get("df_diff") == o[1] \
            and max(d) <= FIT_REL
    lw = S.fit("b07_lw_metric", "missing.csv", CFA, group="group", group_equal=("loadings",))
    inc = N.compare(S.sess, ds, lw, fits["configural"])[0]
    wrong = N.compare(S.sess, ds, fits["configural"], fits["metric"])[0]
    conds = {"lr_differences_vs_oracle": ok,
             "incompatible_samples_blocked": inc.status.value == "invalid"
             and inc.values["refusal"]["id"] == "sem.nested.incompatible",
             "wrong_direction_blocked": wrong.values["refusal"]["id"] == "sem.nested.not_nested"}
    _report(S, check, "S170.B07.nested_comparisons", conds, num, "rel 1e-6 (LR), abs 1e-6 (p)")


def _b08(S, check) -> None:
    from . import s170_data as D

    models = {"b08_second_order": "F1 =~ p1 + p2 + p3\nF2 =~ q1 + q2 + q3\nF3 =~ r1 + r2 + r3\nG =~ F1 + F2 + F3",
              "b08_cross_loading": "A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3 + a3",
              "b08_residual_cov": CFA + "a2 ~~ b2"}
    conds, num = {}, {}
    for case, text in models.items():
        r = S.fit(case, case + ".csv", text)
        c = r.values["sem"]
        lat = {"F1", "F2", "F3", "G", "A", "B"}
        d = _cmp_cells(c["parameters"], D.REF["B08"][case]["cells"], lat, second_order=case == "b08_second_order")
        num[case] = d
        spec = c["specification"]
        flag = {"b08_second_order": spec.get("higher_order") == ["G"],
                "b08_cross_loading": spec.get("cross_loadings") == [{"indicator": "a3", "factors": ["A", "B"]}],
                "b08_residual_cov": spec.get("residual_covariances") == [{"lhs": "a2", "rhs": "b2"}]}[case]
        conds[case] = _cells_ok(d) and flag and _rel(_measures(r)["chisq"], D.REF["B08"][case]["chisq"]) <= FIT_REL \
            and _measures(r)["df"] == D.REF["B08"][case]["df"]
    _report(S, check, "S170.B08.additional_models", conds, num, "abs 1e-6; rel 1e-6 (chi-square)")


def _c05(S, check) -> None:
    from . import s170_data as D
    from ..analysis.sem import SemOptions, parse
    from ..analysis.sem import engine as E
    from ..analysis.sem import paths as P

    R = D.REF["C05"]
    ds = S.ds("paths.csv")
    tc = tuple(n for n in ("x", "m", "y") if ds.var(n).is_categorical)
    res, _ = E.fit(S.sess, ds, parse(C05_SYNTAX, SemOptions(treat_continuous=tc)))
    c = res.values["sem"]
    ps = _ps(c)
    ex = {k: Fraction(v) for k, v in R["exact_rational"].items()}
    a, b, cp = (ps[k]["est"] for k in (("m", "~", "x"), ("y", "~", "m"), ("y", "~", "x")))
    ind, tot = ps[("ind", ":=", "a*b")], ps[("tot", ":=", "cp+a*b")]
    dest = {"a": abs(a - .5), "b": abs(b - .4), "direct": abs(cp - .1), "indirect": abs(ind["est"] - .2),
            "total": abs(tot["est"] - .3)}
    se2 = {k: float(Fraction(v)) for k, v in R["ml_se_squared_exact"].items()}
    dse = {k: abs(ps[key]["se"] - math.sqrt(se2[k])) for k, key in (("a", ("m", "~", "x")), ("b", ("y", "~", "m")),
                                                                    ("c", ("y", "~", "x")))}
    dse["indirect"] = abs(ind["se"] - R["defined_se"]["indirect"])
    dse["total"] = abs(tot["se"] - R["defined_se"]["total"])
    s = c["blocks"]["path_summary"]
    conds = {"spec_values_exact": ex["a"] * ex["b"] == ex["indirect"] == Fraction(1, 5)
             and ex["direct"] + ex["indirect"] == ex["total_c_plus_ab"] == Fraction(3, 10),
             "estimates_1e-6": max(dest.values()) <= EST, "se_1e-6": max(dse.values()) <= EST,
             "defined_product_sum_1e-10": abs(ind["est"] - a * b) <= ALG and abs(tot["est"] - (cp + a * b)) <= ALG,
             "saturated_caveat": c["fit"]["df"] == R["df"] == 0 and s["saturated"] is True
             and P.SATURATED_CAVEAT in s["notes"] and "cannot demonstrate theoretical validity" in P.SATURATED_CAVEAT}
    _report(S, check, "S170.C05.observed_mediation_exact", conds, {"est": dest, "se": dse},
            "abs 1e-6 (est / SE); abs 1e-10 (algebra)")


def _c06(S, check) -> None:
    from . import s170_data as D
    from ..analysis.sem import engine as E
    from ..analysis.sem import mediation as MED

    conds, num = {}, {}
    for variant, data, kw, names in (
            ("parallel_lavaan_default", "c06_parallel.csv", {},
             {"ind_1": "ind_M1", "ind_2": "ind_M2", "ind_total": "indirect_total", "total": "total"}),
            ("serial_lavaan_default", "c06_serial.csv", {"serial": True},
             {"ind_1": "ind_M1", "ind_2": "ind_M2", "ind_1_2": "ind_serial", "ind_total": "indirect_total",
              "total": "total"})):
        o = D.REF["C06"][variant]
        m = MED.build(MED.MediationSpec("X", ("M1", "M2"), "Y", measurement=LAT4, **kw))
        res, _ = E.fit(S.sess, S.ds(data), m)
        S.cache[variant] = res
        c = res.values["sem"]
        d = _cmp_cells(c["parameters"], o["cells"])
        eff = c["blocks"]["defined_effects"]
        by = {r["name"]: r for r in eff["effects"]}
        dd = [abs(by[a]["est"] - o["defined"][b][0]) for a, b in names.items()] + \
             [abs(by[a]["se"] - o["defined"][b][1]) for a, b in names.items()]
        num[variant] = {**d, "defined": max(dd)}
        conds[variant] = res.status.value == "ok" and _cells_ok(d) and max(dd) <= EST and eff["verified"] is True \
            and _rel(c["fit"]["chisq"], o["chisq"]) <= FIT_REL and c["fit"]["df"] == o["df"]
    _report(S, check, "S170.C06.latent_mediation", conds, num, "abs 1e-6 (est / delta SE); rel 1e-6 (chi-square)")


def _c07(S, check) -> None:
    import numpy as np

    from ..analysis.sem import SemOptions, parse
    from ..analysis.sem import engine as E

    ds = S.ds("paths.csv")
    tc = tuple(n for n in ("x", "m", "y") if ds.var(n).is_categorical)
    m = parse(C05_SYNTAX, SemOptions(treat_continuous=tc, bootstrap=200, seed=20261223))
    r1, r2, r3 = (E.fit(S.sess, ds, mm)[0] for mm in (m, m, m.with_options(seed=7)))
    b1, b2, b3 = (r.values["sem"]["blocks"]["bootstrap"] for r in (r1, r2, r3))
    lo = (1 - b1["conf"]) / 2
    dq = []
    for p, d in zip(b1["parameters"], b1["draws"]):
        q = np.quantile(np.asarray(d), [lo, 1 - lo], method="linear")            # R quantile type 7
        dq += [abs(q[0] - p["ci_lower"]), abs(q[1] - p["ci_upper"]), abs(np.std(d, ddof=1) - p["boot_se"])]
    # designed failures: x is 0 in 28 of 30 rows -> resamples without variance in x fail (counted, not redrawn)
    import random

    rng = random.Random(170)
    folder = S.ctx.dir("c07")
    x = [0.0] * 28 + [1.0, -1.0]
    mm_ = [0.5 * v + rng.gauss(0, 1) for v in x]
    rows = ["x,m,y"] + [f"{a!r},{round(b, 8)!r},{round(0.4 * b + rng.gauss(0, 1), 8)!r}" for a, b in zip(x, mm_)]
    (folder / "boot_fail.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    from ..core.importers import import_file

    dsf = import_file(folder / "boot_fail.csv")
    tcf = tuple(n for n in ("x", "m", "y") if dsf.var(n).is_categorical)
    rf, _ = E.fit(S.sess, dsf, parse(C05_SYNTAX, SemOptions(treat_continuous=tcf, bootstrap=60, seed=4242)))
    bf = rf.values["sem"]["blocks"]["bootstrap"]
    o = S.ctx.oracle("d <- read.csv('../c07/boot_fail.csv')\nRNGkind('Mersenne-Twister', 'Inversion', 'Rejection')\n"
                     "set.seed(4242L)\nidx <- matrix(sample.int(30L, 30L * 60L, replace = TRUE), nrow = 30L)\n"
                     "w <- which(apply(idx, 2, function(i) stats::var(d$x[i]) == 0))\n"
                     "cat('SXW', paste(w, collapse = ','), '\\n')\n", "c07_failing")
    line = next((ln for ln in o.stdout.splitlines() if ln.startswith("SXW")), "")
    expect = [int(v) for v in line.split()[1].split(",")] if len(line.split()) > 1 else []
    refused = {"mlr": _refusal(lambda: parse(C05_SYNTAX, SemOptions(treat_continuous=tc, estimator="MLR",
                                                                     bootstrap=100, seed=1))),
               "no_seed": _refusal(lambda: parse(C05_SYNTAX, SemOptions(treat_continuous=tc, bootstrap=100))),
               "fiml": _refusal(lambda: parse(C05_SYNTAX, SemOptions(treat_continuous=tc, missing="fiml",
                                                                      bootstrap=100, seed=1)))}
    conds = {"counts_recorded": b1["attempted"] == b1["retained"] == 200 and b1["failed"]["total"] == 0
             and b1["seed"] == 20261223,
             "same_seed_bit_identical": b1["draws"] == b2["draws"] and b1["parameters"] == b2["parameters"],
             "other_seed_differs": b3["draws"] != b1["draws"],
             "percentiles_se_recomputed_1e-12": max(dq) <= 1e-12,
             "failed_resamples_counted": bf["attempted"] == 60 and bf["failed"]["error"] > 0
             and bf["retained"] + bf["failed"]["total"] == 60 and len(bf["draws"][0]) == bf["retained"],
             "failed_resamples_vs_independent_r": bool(expect) and o.returncode == 0
             and [f["resample"] for f in bf["failed_resamples"]] == expect,
             "unsupported_routes_refused": refused == {"mlr": "sem.bootstrap.unsupported_route",
                                                       "no_seed": "sem.bootstrap.seed_required",
                                                       "fiml": "sem.bootstrap.unsupported_route"}}
    _report(S, check, "S170.C07.bootstrap_seed_failures", conds, {"pct_se": max(dq), "failed": expect},
            "exact replay; abs 1e-12 (percentiles)",
            note="bootstrap intervals have no independent oracle value (R-replay / recomputation only);")


def _c08(S, check) -> None:
    import copy

    from ..analysis.sem import SemModel, parse
    from ..analysis.sem import engine as E
    from ..analysis.sem import mediation as MED
    from ..analysis.sem import state as S_

    inter = "A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3\ny ~ A + B + A:B\n"
    slot = S_.SemSlot(MED.build(MED.MediationSpec("X", ("M1", "M2"), "Y", measurement=LAT4)))
    before = slot.model
    rid_syntax = _refusal(lambda: slot.edit_syntax(inter.replace("a", "x").replace("b", "m")))
    src = parse("A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3\ny ~ A + B").to_dict()
    src["params"].append({"op": "~", "lhs": "y", "rhs": "A:B", "value": None, "label": None, "start": None})
    src.pop("model_hash")
    frozen = copy.deepcopy(src)
    rid_import = _refusal(lambda: SemModel.from_dict(src).validate())
    res, _ = E.fit(_NoR(), S.ds("continuous.csv"), SemModel.from_dict(src))
    kept, _ = E.fit(S.sess, S.ds("c06_parallel.csv"), slot.model)
    conds = {"syntax_refused_typed": rid_syntax == "sem.model.latent_interaction" and slot.model is before,
             "imported_refused_unaltered": rid_import == "sem.model.latent_interaction" and src == frozen,
             "engine_never_fits_reduced": res.status.value == "invalid"
             and res.values["refusal"]["id"] == "sem.model.latent_interaction"
             and "parameters" not in res.values["sem"] and res.values["sem"]["model"]["params"] == frozen["params"],
             "latent_mediation_available": kept.status.value == "ok" and slot.record_fit(kept, S.ds("c06_parallel.csv"))
             and kept.values["sem"]["blocks"]["defined_effects"]["verified"] is True}
    _report(S, check, "S170.C08.latent_interaction_refused", conds, {}, "exact",
            note="refused fits ran with a session that raises on any R call;")


def _d01(S, check) -> None:
    from . import s170_data as D
    from ..analysis.sem import quality as Q

    R = D.REF["D01"]
    la, lb = [Fraction("0.8"), Fraction("0.7"), Fraction("0.6")], [Fraction("0.85"), Fraction("0.75"),
                                                                    Fraction("0.65")]
    pop = [[Fraction(x) for x in ln.split(",")[1:]] for ln in S.paths["population_cov.csv"].read_text(
        encoding="utf-8").splitlines()[1:]]
    th = lambda ls: [1 - x * x for x in ls]  # noqa: E731
    L = [[x, 0] for x in la] + [[0, x] for x in lb]
    Phi = [[Fraction(1), Fraction("0.4")], [Fraction("0.4"), Fraction(1)]]
    h, ma, mb = Q.htmt_parts(pop, [0, 1, 2], [3, 4, 5])
    conds = {"ave_A_1.49/3": Q.ave_standardized(la) == Fraction("1.49") / 3 == Fraction(R["ave_A"]),
             "ave_B": Q.ave_standardized(lb) == Fraction(R["ave_B"]),
             "omega_simple": Q.omega_simple(la, Fraction(1), th(la)) == Fraction(R["omega_A"])
             and Q.omega_simple(lb, Fraction(1), th(lb)) == Fraction(R["omega_B"]),
             "omega_general": Q.omega_general(L, Phi, pop, [0, 1, 2]) == Fraction(R["omega_A"])
             and Q.omega_general(L, Phi, pop, [3, 4, 5]) == Fraction(R["omega_B"]),
             "htmt_parts_exact": [h, ma, mb] == [Fraction(x) for x in R["htmt_parts"]]
             and h * h / (ma * mb) == Fraction(R["htmt_squared"]),
             "htmt_1e-10": abs(Q.htmt(pop, [0, 1, 2], [3, 4, 5]) - R["htmt"]) <= ALG,
             "htmt2_1e-10": abs(Q.htmt2(pop, [0, 1, 2], [3, 4, 5]) - R["htmt2"]) <= ALG,
             "negative_control": Q.ave_standardized([Fraction("0.8"), Fraction("0.71"), Fraction("0.6")])
             != Fraction("1.49") / 3}
    _report(S, check, "S170.D01.reliability_ave_htmt", conds, {"htmt": float(Q.htmt(pop, [0, 1, 2], [3, 4, 5]))},
            "exact fractions; abs 1e-10", kind="app")


def _steps(res) -> dict:
    from ..analysis.sem import invariance as I

    return {s["name"]: s for s in res.values[I.KIND]["steps"]}


def _d02(S, check) -> None:
    from . import s170_data as D
    from ..analysis.sem import SemOptions, parse
    from ..analysis.sem import invariance as I

    R = D.REF["D02"]
    ds = S.ds("continuous.csv")
    res = I.run(S.sess, ds, parse(CFA, SemOptions(group="group")), I.InvarianceSpec(steps=SEQ4))
    st = _steps(res)
    num, seq_ok = {}, res.status.value == "ok"
    for name in SEQ4:
        chisq, df, npar, ll = R["steps"][name]
        f = st[name]["fit"]
        num[name] = max(_rel(f["chisq"], chisq), _rel(f["logl"], ll))
        seq_ok &= (f["df"], f["npar"]) == (df, npar) and num[name] <= FIT_REL and st[name]["nobs"] == [600, 600]
    cmp = {(k["restricted"], k["unrestricted"]): k for k in res.values[I.KIND]["comparisons"]}
    lr_ok = True
    for (r, u), key in ((("metric", "configural"), "metric_vs_configural"), (("scalar", "metric"), "scalar_vs_metric"),
                        (("strict", "scalar"), "strict_vs_scalar")):
        k, o = cmp.get((r, u), {}), D.REF["B07"][key]
        lr_ok &= k.get("df_diff") == o[1] and _rel(k.get("chisq_diff"), o[0]) <= FIT_REL
    constraints = sorted(st["metric"]["equal_across_groups"]) == ["A =~ a2", "A =~ a3", "B =~ b2", "B =~ b3"] \
        and {f"{i} ~ 1" for i in ITEMS} <= set(st["scalar"]["equal_across_groups"]) \
        and {f"{i} ~~ {i}" for i in ITEMS} <= set(st["strict"]["equal_across_groups"])
    pres = I.run(S.sess, ds, parse(CFA, SemOptions(group="group")),
                 I.InvarianceSpec(steps=("configural", "metric", "scalar"), releases=("A =~ a2", "a3 ~ 1")))
    ps = _steps(pres)
    part_ok = pres.status.value == "ok"
    for name, key in (("metric", "metric_partial"), ("scalar", "scalar_partial")):
        chisq, df = R["partial"][key]
        part_ok &= ps[name]["fit"]["df"] == df and _rel(ps[name]["fit"]["chisq"], chisq) <= FIT_REL
        part_ok &= "A =~ a2" not in ps[name]["equal_across_groups"] and "A =~ a3" in ps[name]["equal_across_groups"]
    part_ok &= "a3 ~ 1" not in ps["scalar"]["equal_across_groups"] and "a1 ~ 1" in ps["scalar"]["equal_across_groups"]
    pc = {k["restricted"]: k for k in pres.values[I.KIND]["comparisons"]}
    for name, key in (("metric", "lr_metric_partial"), ("scalar", "lr_scalar_partial")):
        part_ok &= pc[name]["df_diff"] == R["lr_partial"][key][1] and \
            _rel(pc[name]["chisq_diff"], R["lr_partial"][key][0]) <= FIT_REL
    conds = {"sequence_fit_vs_oracle": seq_ok, "lr_differences": lr_ok, "constraints_recorded": constraints,
             "partial_releases_vs_reference": part_ok}
    _report(S, check, "S170.D02.invariance_partial", conds, num, "rel 1e-6")


def _d03(S, check) -> None:
    from . import s170_data as D
    from ..analysis.sem import SemOptions, parse
    from ..analysis.sem import invariance as I

    R = D.REF["D03"]
    model = parse(CFA, SemOptions(group="group", estimator="WLSMV", ordered=ITEMS))

    def thr(step):
        out = {}
        for p in step["parameters"]:
            if p["op"] == "|":
                out.setdefault((p["lhs"], p["group_label"]), []).append((int(p["rhs"][1:]), p["est"]))
        return {k: [e for _i, e in sorted(v)] for k, v in out.items()}
    runs, d_tau, order = {}, [], True
    for fname, key in (("ordinal.csv", "ordinal"), ("ordinal_shift.csv", "ordinal_shift")):
        res = I.run(S.sess, S.ds(fname, ordinal=True), model, I.InvarianceSpec(steps=ORD_SEQ))
        c = res.values[I.KIND]
        t = thr(_steps(res)["configural"])
        runs[key] = (res, t)
        for g in ("A", "B"):
            for it in ITEMS:
                d_tau.append(max(abs(a - b) for a, b in zip(t[(it, g)], R["tau"][key][g][it])))
                order &= t[(it, g)] == sorted(t[(it, g)])
        order &= c["state"] == "fitted" and c["indicator_kind"] == "ordered" and c["categories"] == {n: 5 for n in ITEMS}
    t0, t1 = runs["ordinal"][1], runs["ordinal_shift"][1]
    other = max(max(abs(b - a) for a, b in zip(t0[k], t1[k])) for k in t0 if k != ("a2", "B"))
    shift = [b - a for a, b in zip(t0[("a2", "B")], t1[("a2", "B")])]
    ident = any("Wu & Estabrook 2016" in n for n in runs["ordinal_shift"][0].values[I.KIND]["identification"])
    conds = {"configural_thresholds_1e-5": len(d_tau) == 24 and max(d_tau) <= WLS, "ordered_fitted": order,
             "only_a2_B_changes": other <= ALG,
             "a2_B_shift_vs_reference_1e-5": max(abs(x - y) for x, y in zip(shift, R["shift"])) <= WLS
             and all(x < -0.7 for x in shift),
             "identification_documented": ident}
    _report(S, check, "S170.D03.ordinal_threshold_shift", conds, {"tau": max(d_tau), "other": other, "shift": shift},
            "abs 1e-5 (thresholds); 1e-10 (unchanged items)",
            note="ordinal multigroup difference tests have no independent reference (R-replay only, not compared);")


def _d04(S, check) -> None:
    from . import s170_data as D
    from ..analysis.sem import SemOptions, parse
    from ..analysis.sem import invariance as I

    R = D.REF["D04"]
    model = parse("X =~ x1 + x2 + x3\nY =~ y1 + y2 + y3\nY ~ X\n", SemOptions(group="group", group_equal=("loadings",)))
    res = I.run(S.sess, S.ds("d04_groups.csv"), model, I.InvarianceSpec(family="structural", steps=I.STRUCTURAL_STEPS))
    c = res.values[I.KIND]
    st = _steps(res)
    num, ok = {}, res.status.value == "ok"
    for name, key in (("measurement", "beta_free"), ("structural", "beta_equal")):
        d = _cmp_cells(st[name]["parameters"], R[key]["cells"])
        num[name] = d
        ok &= st[name]["fit"]["df"] == R[key]["df"] and _rel(st[name]["fit"]["chisq"], R[key]["chisq"]) <= FIT_REL \
            and _cells_ok(d)
    k, w = c["comparisons"][0], c["structural_tests"][0]
    beta = {p["group_label"]: p["est"] for p in st["measurement"]["parameters"] if p["op"] == "~"}
    lm = c["latent_means"]
    conds = {"steps_vs_oracle": ok,
             "lr_structural": k["family"] == "structural" and k["df_diff"] == R["lr"][1]
             and _rel(k["chisq_diff"], R["lr"][0]) <= FIT_REL,
             "wald_and_betas": w["path"] == "Y ~ X" and _rel(w["stat"], R["wald"][0]) <= FIT_REL
             and abs(beta["A"] - R["wald"][1]) <= EST and abs(beta["B"] - R["wald"][2]) <= EST,
             "constraint_recorded": "Y ~ X" in st["structural"]["equal_across_groups"]
             and "Y ~ X" not in st["measurement"]["equal_across_groups"],
             "latent_means_guarded": lm["available"] is False
             and lm["refusal"]["id"] == "sem.invariance.latent_means_not_comparable"}
    _report(S, check, "S170.D04.group_structural_paths", conds, num, "abs 1e-6; rel 1e-6")


def _e01(S, check) -> None:
    import re

    from ..analysis.sem import engine as E
    from ..analysis.sem import report as RP
    from ..analysis.sem import state as S_
    from ..core.project import Project
    from ..export.code_views import VIEW_ORDER, result_views
    from ..teaching_library import examples_sem as X
    from ..viz import sem_diagram as DG

    folder = S.ctx.dir("e01")
    d = X.to_dataset(folder / "nurse")
    r, _ = E.fit(S.sess, d, X.sem_model())
    c = r.values["sem"]
    proj = Project(d)
    proj.add_result(r, {})
    slot = proj.sem.add(S_.SemSlot(X.sem_model()))
    recorded = slot.record_fit(r, d)
    ps = _ps(c)
    svg = " ".join(re.findall(r">([^<>]+)</text>", DG.render(c, "svg").decode("utf-8")))
    loads = [p for p in c["parameters"] if p["op"] == "=~" and p["free"]]
    diagram_ok = all(f"{p['est']:.2f} ({p['se']:.2f})" in svg for p in loads)
    rows = RP.compact_rows(c)
    reg_rows = [x for x in rows if x["section"] == "Regressions"]
    table_ok = len(rows) == len(c["parameters"]) and all(
        x["estimate"] == ps[(x["parameter"].split(" → ")[1], "~", x["parameter"].split(" → ")[0])]["est"]
        for x in reg_rows) and len(reg_rows) == 2
    txt = RP.narrative(r, proj)
    fb = c["fit"]
    p_opt = next(p for p in c["parameters"] if p["op"] == "~" and p["rhs"] == "Optimism")
    narr_ok = f"χ²({int(fb['df'])}) = {fb['chisq']:.2f}" in txt and f"was {p_opt['est']:.2f} (SE {p_opt['se']:.2f}" \
        in txt and "PREVIOUS RESULT" not in txt and c["model_hash"] in txt
    levels = {lv: RP.explanation(r, lv) for lv in RP.LEVELS}
    teach_ok = len(set(levels.values())) == 3 and RP.fit_sentence(c) in levels["intermediate"] \
        and RP.fit_sentence(c) in levels["advanced"]
    v = result_views(r, d, proj)
    views_ok = tuple(v) == VIEW_ORDER and all(v[k].available for k in ("complete", "educational", "visualization"))
    out = folder / "pe.json"
    done = _fresh_r(S, r.script + _dump("sx_result$blocks$parameters", out), folder / "replay", "replay.R")
    fresh = json.loads(out.read_text(encoding="utf-8")) if done.returncode == 0 and out.is_file() else {}
    replay_ok = [fresh.get("est", [None])[i] if i < len(fresh.get("est", [])) else None
                 for i in range(len(c["parameters"]))] == [p["est"] for p in c["parameters"]] and \
        [fresh.get("se", [None])[i] if i < len(fresh.get("se", [])) else None
         for i in range(len(c["parameters"]))] == [p["se"] for p in c["parameters"]]
    conds = {"fitted_current": r.status.value == "ok" and bool(recorded), "diagram_numbers": diagram_ok,
             "compact_table": table_ok, "narrative": narr_ok, "three_teaching_levels": teach_ok,
             "five_views": views_ok, "complete_view_replays_bit_identically": replay_ok}
    _report(S, check, "S170.E01.outputs_agree", conds, {"replay_rc": done.returncode, "stderr": done.stderr[-300:]},
            "exact (shown numbers = the stored contract; replay bit-identical)")


def _e02(S, check) -> None:
    import re
    import shutil

    from ..analysis.sem import Param, SemModel
    from ..analysis.sem import engine as E
    from ..analysis.sem import state as S_
    from ..core import persistence
    from ..core.project import PROJECT_VERSION_V170, Project
    from ..export.exporters import export

    folder = S.ctx.dir("e02")
    r = S.fit("cfa_ml", "continuous.csv", CFA)
    ds = S.ds("continuous.csv")
    proj = Project(ds)
    proj.add_result(r, {})
    from ..analysis.sem import parse

    slot = proj.sem.add(S_.SemSlot(parse(CFA)))
    conds = {"recorded": bool(slot.record_fit(r, ds))}
    p = folder / "sem_project.sxp"
    proj.save(p)
    before = json.dumps(r.values["sem"], sort_keys=True, default=str)
    again = Project.open(p)
    r2 = next(x for x in again.results if x.id == r.id)
    conds["save_reopen_current"] = persistence.file_version(p) == PROJECT_VERSION_V170 and \
        json.dumps(r2.values["sem"], sort_keys=True, default=str) == before and \
        S_.result_current(r2, again.sem, again.dataset).current
    # an older project (the pinned v1.6.0 persistence fixture) opens, takes a SEM fit and keeps its results
    old = folder / "old.sxp"
    shutil.copy2(S.ctx.fx(OLD_PROJECT), old)
    old_v = persistence.file_version(old)
    po = Project.open(old)
    n_old, old_ids = len(po.results), [x.id for x in po.results]
    num = [n for n, v in po.dataset.variables.items() if not v.is_categorical and v.storage.value == "numeric"
           and not po.dataset.is_derived(n) and po.dataset.var(n).role.value != "id"][:3]
    ro, art = E.fit(S.sess, po.dataset, SemModel(tuple(Param("=~", "F", n) for n in num)))
    po.add_result(ro, art)
    so = po.sem.add(S_.SemSlot(SemModel(tuple(Param("=~", "F", n) for n in num))))
    fitted = so.record_fit(ro, po.dataset)
    po.save(old)
    pa = Project.open(old)
    conds["older_project"] = len(num) == 3 and old_v < PROJECT_VERSION_V170 and persistence.file_version(old) == 5 \
        and bool(po.backup_path) and persistence.file_version(po.backup_path) == old_v \
        and [x.id for x in pa.results][:n_old] == old_ids and len(pa.results) == n_old + 1 \
        and (pa.sem.slots[0].fitted is not None) == bool(fitted)
    # an interrupted save leaves the previous file byte-identical (atomic save)
    good = p.read_bytes()
    slot.edit_syntax(CFA + "a1 ~~ b1\n")
    real = os.replace

    def boom(*a, **k):
        raise OSError("disk full (simulated by the kit)")
    os.replace = boom
    try:
        proj.save(p)
        failed = False
    except OSError:
        failed = True
    finally:
        os.replace = real
    conds["interrupted_save_intact"] = failed and p.read_bytes() == good and \
        not [x for x in folder.iterdir() if x.name.endswith(".sxp.tmp")] and \
        Project.open(p).sem.slots[0].status(Project.open(p).dataset).current
    # offline replay of the exported reproducibility bundle (no reachable network, no installation)
    paths = export(again, [r.id], folder / "bundle", {"R"}, include_history=False, include_data=True)
    script = next((x for x in paths if x.suffix == ".R"), None)
    text = script.read_text(encoding="utf-8") if script else ""
    clean = bool(text) and not re.search(r"^\s*(utils::)?install\.packages\(", text, re.M) and \
        not any(b in text for b in ("download.file(", "url(", "http://", "https://"))
    out = script.parent / "pe.json" if script else folder / "none.json"
    done = _fresh_r(S, text + _dump("sx_result$blocks$parameters", out), script.parent if script else folder,
                    "offline_replay.R", env_extra={"http_proxy": "http://127.0.0.1:9", "https_proxy": "http://127.0.0.1:9",
                                                   "no_proxy": "", "R_REPOS": "http://127.0.0.1:9"})
    fresh = json.loads(out.read_text(encoding="utf-8")) if done.returncode == 0 and out.is_file() else {}
    pp = r.values["sem"]["parameters"]
    conds["offline_replay_bit_identical"] = clean and fresh.get("est", [])[:len(pp)] == [x["est"] for x in pp] \
        and fresh.get("se", [])[:len(pp)] == [x["se"] for x in pp] and len(fresh.get("est", [])) == len(pp)
    _report(S, check, "S170.E02.projects_recovery_replay", conds,
            {"old_version": old_v, "old_status": ro.status.value, "replay_rc": done.returncode,
             "stderr": done.stderr[-300:]}, "exact")


def _e03(S, check) -> None:
    import numpy as np

    from ..analysis.sem import SemOptions, parse
    from ..analysis.sem import bootstrap as BS
    from ..analysis.sem import engine as E
    from ..analysis.sem import state as S_
    from ..core.importers import import_file

    folder = S.ctx.dir("e03")
    num: dict[str, Any] = {}
    # 200,000 rows (the 1,000,000-row run of tests/test_v170_res_stress.py is part of the suite of record)
    g = np.random.Generator(np.random.PCG64(170777))
    F = g.normal(0, 1, (LARGE_N, 2)) @ np.linalg.cholesky(np.array([[1.0, 0.3], [0.3, 1.0]])).T
    E_ = g.normal(0, 1, (LARGE_N, 6))
    X = np.column_stack([lv * F[:, f] + math.sqrt(1 - lv * lv) * E_[:, 3 * f + j]
                         for f in range(2) for j, lv in enumerate((0.8, 0.7, 0.6))])
    big = folder / "big_cfa.csv"
    np.savetxt(big, np.round(X, 6), delimiter=",", header=",".join(ITEMS), comments="", fmt="%.6f")
    dsb = import_file(big)
    t0 = time.perf_counter()
    rb, _ = E.fit(S.sess, dsb, parse(CFA))
    num["fit_200k_s"] = round(time.perf_counter() - t0, 2)
    cb = rb.values["sem"]
    large_ok = rb.status.value == "ok" and cb["sample"]["analysis_n"] == LARGE_N == rb.n_used and \
        cb["sample"]["nobs"] == [LARGE_N] and cb["sample"]["engine_rows_sha256"] == cb["sample"]["case_rows_sha256"] \
        and cb["convergence"]["converged"] and cb["convergence"]["post_check"]
    big.unlink()
    # repeated fits: identical estimates, one worker
    before = set(_r_descendants()) - {(S.worker._proc.pid, "Rscript.exe")} if S.worker._proc is not None else \
        set(_r_descendants())     # kit run: R processes of earlier cases are not this case's (judged at the kit end)
    num["r_before"] = sorted(before)
    ds = S.ds("continuous.csv")
    pid = S.worker._proc.pid
    first, same = None, True
    for _i in range(5):
        r, _ = E.fit(S.sess, ds, parse(CFA))
        est = [p["est"] for p in r.values["sem"]["parameters"]]
        first = first or est
        same &= r.status.value == "ok" and est == first
    same &= S.worker._proc.pid == pid
    # cancellation inside a long bootstrap: R stopped, nothing recorded, a refit works
    dp = S.ds("paths.csv")
    tc = tuple(n for n in ("x", "m", "y") if dp.var(n).is_categorical)
    m = parse(C05_SYNTAX, SemOptions(treat_continuous=tc, bootstrap=BS.MAX_B, seed=99))
    slot = S_.SemSlot(m)
    E.fit(S.sess, dp, m.with_options(bootstrap=0))
    proc = S.worker._proc
    cancel, box = threading.Event(), {}
    th = threading.Thread(target=lambda: box.update(res=BS.fit(S.sess, dp, m, cancel=cancel)[0]), daemon=True)
    th.start()
    time.sleep(4)
    alive = proc is not None and proc.poll() is None and th.is_alive()
    t1 = time.monotonic()
    cancel.set()
    th.join(60)
    num["cancel_s"] = round(time.monotonic() - t1, 2)
    res = box.get("res")
    cancel_ok = alive and not th.is_alive() and num["cancel_s"] < 30 and res is not None and \
        res.status.value == "cancelled" and "blocks" not in res.values["sem"] and proc.poll() is not None and \
        slot.record_fit(res, dp) is False and slot.fitted is None
    again, _ = E.fit(S.sess, dp, m.with_options(bootstrap=20, seed=1))
    cancel_ok &= again.status.value == "ok" and again.values["sem"]["blocks"]["bootstrap"]["retained"] == 20
    # no orphan R process once the case's worker is stopped
    S.stop()
    new = lambda: [x for x in _r_descendants() if x not in before]  # noqa: E731 - baseline-relative (as V16)
    left, t2 = new(), time.time()
    while left and time.time() - t2 < 20:
        time.sleep(0.5)
        left = new()
    num["r_left"] = left
    conds = {"large_200k_fit": large_ok, "five_repeated_fits_identical": same, "cancel_kills_r_records_nothing": cancel_ok,
             "no_orphan_r_processes": left == [] and os.name == "nt"}
    _report(S, check, "S170.E03.stress_cancel_no_orphans", conds, num, "exact; cancel < 30 s",
            note="million-row data, memory ceilings: tests/test_v170_res_stress.py (suite of record), not this kit;")


CASES = [("S170", case_s170)]
