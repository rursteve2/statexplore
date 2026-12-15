"""Acceptance case W16 (v1.6.0): every NEW v1.6.0 workspace driven through its REAL widgets in a real main window
(cases_b2._Win: isolated profile, real pages, real AppState and R worker; a dialog nobody expected or an exception in
an application slot fails every check of that window), with an INDEPENDENT expectation for every number: the permanent
fixture references (tests/fixtures/v160/PF1xx, produced by numpy / pure-Python / separate native R oracles before the
application ran) embedded in `v160_gui_data` (this case) and `v160_data` (case V16, the ATA 1.10.0 references, reused),
closed forms written here (Wilson / Clopper-Pearson, the recruitment rule, a cross-tabulation, a design-matrix rank,
Rubin's rules with the Barnard-Rubin df), or a fresh Rscript running the application's exported educational code.
Numbers are read from the DISPLAY (the rendered QTextDocument / table widgets / canvas marks) and compared with the
reference within the display's own rounding (half a unit of the last shown digit) plus the declared tier; the stored
values are compared with the reference at the fixture's tier.

One window per workspace (a failure in one workspace never hides another's checks):
  scale   Scale Development > Score definition: PF105 D3 (mean, >= 50 % answered, q03 reversed) previewed (row audit
          scores on screen = the hand-scored oracle), confirmed -> derived variable A_v1 with lineage (CF 1e-10);
          implicit weights refused [d02.score.weights_implicit], Confirm disabled, nothing created
  rel     Reliability: alpha + Feldt CI + item statistics on screen = PF107 (numpy + native psych); typed R01 record;
          KR-20 on non-binary items refused [r07.kr.non_binary] before R; the code window's "Your analysis in R"
          exported with data runs in a fresh Rscript and reproduces the PF107 native psych alpha; a fit requested in
          one project and finished after a project switch is discarded (neither project gets it, stale note shown)
  agree   Agreement: Cohen's kappa on screen = PF109, the confusion-matrix heat map = a cross-tabulation of the input;
          ICC(A,1) on screen = PF110 and the ICC-forms plot draws the reference point and interval; linear weights on
          nominal codes refused [a01.kappa.weights_nominal]
  fa      Factor Analysis: PCA percentages = PF111; ML / oblimin heat map (pattern and structure) = PF112 after the
          arbitrary order / sign alignment; compare & select: Tucker congruence shown = PF112 oblimin vs varimax,
          selection only recorded when confirmed, with the reason
  mixed   Structured Mixed Models: guided builder writes the crossed formula, preview rank / rows = the design matrix
          of the CSV (numpy), REML fit on screen = PF113; a free-form term refused [l01.editor.free_form] in preview
          and fit
  long    Longitudinal Growth & Covariance: quadratic growth (ML) on screen = PF115 oracle, plots valid; undeclared time
          units refused [l07.time.undeclared]
  power   Simulation Power: ICC / alpha / LoA planning n on screen = PF120 native R; recruitment = the exact rule;
          a fixed simulation's power and MC interval on screen = Wilson / Clopper-Pearson of its own counts; Cancel ->
          PARTIAL, not final; true variances refused [p01.true_variance_in_analysis]; "Your analysis in R" copied
  med     Multilevel Mediation & Moderation: within / between indirect effects on the path diagram = PF117 oracle, sample
          sizes on the estimand tab; no decomposition refused [m01.conflated_levels]
  amd     Structured Model Discovery: growth roster logLik / AIC / BIC and ranking = PF125 native lme4; cross-engine
          roster refused [v01.amd.incompatible_likelihood]; Transfer (confirmed) loads the exact model into the
          Longitudinal builder with its provenance, the search unchanged
  mi      Missing Data & Imputation > custom contrast editor (I07): a one-sided contrast against a null value on a real
          MI run = Rubin's rules + Barnard-Rubin df computed here from the set's own completed data; invalid / empty
          definitions refused with their ids; a project switch clears the editor
"""
from __future__ import annotations

import json
import math
import re
from fractions import Fraction
from typing import Any

from .cases_a7 import _guarded, _sha, _wait

GROUP_CHECKS: dict[str, list[tuple[str, str]]] = {
    "scale": [("W16.scale.score_confirm", "Scale Development: PF105 D3 preview audit and confirmed scores = oracle"),
              ("W16.scale.refusal", "Scale Development: implicit weights refused on the page, nothing created")],
    "rel": [("W16.rel.alpha", "Reliability: alpha, Feldt CI, item statistics on screen = PF107; typed R01 record"),
            ("W16.rel.refusal", "Reliability: KR-20 on non-binary items refused before R, id + alternative shown"),
            ("W16.rel.edu_fresh", "Reliability: exported 'Your analysis in R' reproduces PF107 native alpha in fresh R"),
            ("W16.rel.switch_discards", "Reliability: a fit finishing after a project switch is discarded")],
    "agree": [("W16.agree.kappa", "Agreement: Cohen's kappa on screen = PF109; heat map = cross-tabulation"),
              ("W16.agree.icc_plot", "Agreement: ICC(A,1) on screen = PF110; the ICC-forms plot draws the reference"),
              ("W16.agree.refusal", "Agreement: weights on nominal codes refused, id + alternative shown")],
    "fa": [("W16.fa.pca", "Factor Analysis: PCA explained variance on screen = PF111"),
           ("W16.fa.efa_heatmap", "Factor Analysis: ML oblimin heat map (pattern, structure) = PF112 after alignment"),
           ("W16.fa.compare_select", "Factor Analysis: congruence shown = PF112; selection only when confirmed")],
    "mixed": [("W16.mixed.guided_preview", "Structured Mixed Models: guided crossed formula, preview rank = numpy"),
              ("W16.mixed.fit", "Structured Mixed Models: crossed REML fit on screen = PF113"),
              ("W16.mixed.typed", "Structured Mixed Models: the page's result is stored with its typed 0.12 L01 record"),
              ("W16.mixed.free_form", "Structured Mixed Models: free-form term refused in preview and fit")],
    "long": [("W16.long.fit", "Longitudinal: quadratic growth (ML) on screen = PF115 oracle; plots valid"),
             ("W16.long.typed", "Longitudinal: the page's result is stored with its typed 0.12 L06 record"),
             ("W16.long.refusal", "Longitudinal: undeclared time units refused, nothing added")],
    "power": [("W16.power.planning", "Simulation Power: planning n = PF120 native R; recruitment = exact rule"),
              ("W16.power.sim", "Simulation Power: power and MC interval on screen = interval of its own counts"),
              ("W16.power.cancel", "Simulation Power: Cancel on the page -> PARTIAL shown, not final"),
              ("W16.power.refusal", "Simulation Power: true variances refused on the page, nothing run"),
              ("W16.power.code", "Simulation Power: 'Your analysis in R' shown and copied, no unsafe call")],
    "med": [("W16.med.within_between", "Mediation: within / between indirect effects on the diagram = PF117"),
            ("W16.med.refusal", "Mediation: conflated levels refused on the page, nothing computed")],
    "amd": [("W16.amd.search", "Model Discovery: growth roster logLik / AIC / BIC and ranking = PF125 native"),
            ("W16.amd.refusal", "Model Discovery: cross-engine roster refused before any fit"),
            ("W16.amd.transfer", "Model Discovery: confirmed transfer loads the exact model with provenance")],
    "mi": [("W16.mi.contrast", "MI contrast editor: one-sided contrast = Rubin / Barnard-Rubin from the completed data"),
           ("W16.mi.contrast_refusal", "MI contrast editor: empty / invalid definitions refused with ids"),
           ("W16.mi.contrast_switch", "MI contrast editor: a project switch clears the editor")],
}
W16_CHECKS: list[tuple[str, str]] = [
    ("W16.fixtures", "embedded W16 references and the generated MI data equal their pins")]
for _g in GROUP_CHECKS.values():
    W16_CHECKS += _g
CHECK_IDS = [c for c, _ in W16_CHECKS]
_NAME = dict(W16_CHECKS)
UNSAFE = ("install.packages(", "system(", "system2(", "shell(", "download.file(", "Sys.setenv(", "unlink(",
          "file.remove(", "setwd(")


# ==== references ========================================================================================================
_GJ: dict[str, Any] = {}       # parsed v160_gui_data entries (a red-control test may substitute one)


def gjson(name: str) -> Any:
    if name not in _GJ:
        from . import v160_gui_data

        _GJ[name] = json.loads(v160_gui_data.load(name).decode("utf-8"))
    return _GJ[name]


def gbytes(name: str) -> bytes:
    from . import v160_gui_data

    return v160_gui_data.load(name)


def ref(spec: str) -> Any:
    """A V16 reference ('<file>#a|b|k1,k2', v160_data; the ATA 1.10.0 rule)."""
    from .cases_v160 import ref_value

    return ref_value(spec)


def bundle_csv(case_id: str, name: str) -> bytes:
    from . import v160_data

    return json.loads(v160_data.load("BUNDLE:" + case_id).decode("utf-8"))["datasets"][name].encode("utf-8")


# ==== display reading ===================================================================================================
def num(text: Any) -> float | None:
    t = str(text).strip().replace("−", "-").replace(",", "")
    try:
        v = float(t)
    except ValueError:
        return None
    return v if math.isfinite(v) else None


def disp_ok(text: Any, want: Any, tol: float = 0.0) -> bool:
    """The displayed number equals `want` within half a unit of its last shown digit (+ tol). numfmt's honest bound
    notation ("< 100" for 99.99999999999997) is read as a bound: `want` on the stated side, within the same tolerance."""
    if not isinstance(want, (int, float)) or isinstance(want, bool) or not math.isfinite(want):
        return False
    t = str(text).strip().replace("−", "-").replace(",", "")
    if t[:2] in ("< ", "> "):
        b = num(t[2:])
        if b is None or not (want < b if t[0] == "<" else want > b):
            return False
        t = t[2:].strip()
    v = num(t)
    if v is None:
        return False
    m = re.fullmatch(r"[-+]?(\d*)(?:\.(\d*))?(?:[eE]([-+]?\d+))?", t)
    if m is None:
        return False
    half = 0.5 * 10.0 ** (int(m.group(3) or 0) - len(m.group(2) or ""))
    return abs(v - float(want)) <= half * (1 + 1e-9) + tol + 1e-15


def doc_tables(view) -> list[tuple[str, list[list[str]]]]:
    """(heading = the last non-table text block before it, rows of cell texts) of every table in a rendered
    QTextDocument, in document order."""
    from PySide6.QtGui import QTextCursor

    doc = view.document() if hasattr(view, "document") else view
    out, seen, last = [], set(), ""
    b = doc.begin()
    while b.isValid():
        t = QTextCursor(b).currentTable()
        if t is None:
            if b.text().strip():
                last = b.text().strip()
        elif t.firstPosition() not in seen:
            seen.add(t.firstPosition())
            rows = []
            for r in range(t.rows()):
                row = []
                for c in range(t.columns()):
                    cell = t.cellAt(r, c)
                    cur = cell.firstCursorPosition()
                    cur.setPosition(cell.lastCursorPosition().position(), QTextCursor.KeepAnchor)
                    row.append(cur.selectedText().replace(" ", " ").strip())
                rows.append(row)
            out.append((last, rows))
        b = b.next()
    return out


def shown_table(view, name: str) -> list[list[str]] | None:
    hits = [rows for head, rows in doc_tables(view) if head == name]
    return hits[0] if len(hits) == 1 else None


def shown_col(rows: list[list[str]] | None, col: str) -> list[str] | None:
    if not rows or col not in rows[0]:
        return None
    j = rows[0].index(col)
    return [r[j] for r in rows[1:]]


def stored_col(res, table: str, col: str) -> list | None:
    ts = [t for t in res.tables if t.name == table] if res is not None else []
    if len(ts) != 1 or col not in ts[0].columns:
        return None
    j = ts[0].columns.index(col)
    return [r[j] for r in ts[0].rows]


def cf(a: Any, o: Any, k: float) -> bool:
    try:
        return len(a) == len(o) and all(isinstance(x, (int, float)) and math.isfinite(x)
                                         and abs(x - y) <= k * max(1.0, abs(y)) for x, y in zip(a, o))
    except TypeError:
        return False


def rel_ok(a: Any, o: Any, k: float) -> bool:
    try:
        return len(a) == len(o) and all(isinstance(x, (int, float)) and y != 0 and abs(x / y - 1) <= k
                                         for x, y in zip(a, o))
    except TypeError:
        return False


def all_disp(texts: list[str] | None, wants: list, tol: float = 0.0) -> bool:
    return texts is not None and len(texts) == len(wants) and all(disp_ok(t, w, tol) for t, w in zip(texts, wants))


def unsafe_lines(code: str) -> list[str]:
    from .cases_v160 import unsafe_lines as u

    return u(code)


# ==== window helpers ====================================================================================================
def _import(ctx, name: str, data: bytes, measures: dict[str, str]):
    from .cases_v160 import _import as imp

    p = ctx.dir("w16_data") / name
    p.write_bytes(data)
    return imp(p, measures)


def _open(win, ds, section: str):
    from ..core.project import Project

    win.st.dirty = False
    win.st.set_project(Project(ds))
    win.pump(0.2)
    return win.page(section)


def _click(win, btn, what: str, secs: float = 120) -> None:
    """Wait for the button to be enabled (a real display may still be busy), then click it."""
    _wait(win.app, btn.isEnabled, secs, f"'{what}' to be enabled")
    btn.click()


def _settle(win, secs: float = 900) -> None:
    st = win.st
    _wait(win.app, lambda: getattr(st, "_busy", 0) == 0 and getattr(st, "_r_busy", 0) == 0, secs,
          "the application to be idle")
    win.pump(0.15)


def _fit(win, page, btn, what: str, secs: float = 900) -> Any:
    page.current = None
    _click(win, btn, what)
    _wait(win.app, lambda: page.current is not None, secs, f"the {what} result",
          state=lambda: page.output.toPlainText()[:300])
    _settle(win)
    return page.current


def _select(combo, data) -> None:
    i = combo.findData(data)
    if i < 0:
        raise ValueError(f"{combo.accessibleName() or 'combo'} has no entry {data!r}")
    combo.setCurrentIndex(i)


def _typed(st, res) -> dict:
    rec = (st.project.typed or {}).get(res.id) if res is not None and st.project is not None else None
    out = {"schema": (rec or {}).get("schema"), "capability": (rec or {}).get("capability_id")}
    if rec is None and res is not None and st.project is not None:
        out["why"] = st.project.typed_status(res)
    return out


# ==== the case ==========================================================================================================
def case_w16(ctx, only: tuple[str, ...] | None = None) -> None:
    """The v1.6.0 workspace workflows (see the module text). `only` (tests) restricts the workspaces run."""
    from .cases_b2 import _with_window

    data = {}
    _guarded(ctx, [("W16.fixtures", _NAME["W16.fixtures"])], lambda check: _fixtures(ctx, check, data))
    for key, declared in GROUP_CHECKS.items():
        if only is not None and key not in only:
            continue
        fn = GROUPS[key]
        _with_window(ctx, f"w16_{key}", declared, lambda win, check, fn=fn: fn(ctx, win, check, data))


def _fixtures(ctx, check, data) -> None:
    from . import contract, v160_data, v160_gui_data
    from .cases_g15 import write_fixtures

    bad = []
    for mod in (v160_gui_data, v160_data):
        for name in mod.SHA256:
            try:
                mod.load(name)
            except Exception as e:      # noqa: BLE001
                bad.append(f"{name}: {type(e).__name__}: {e}")
    files = write_fixtures(ctx.dir("w16_mi"))
    data.update(files)
    got = _sha(files["g15_mi.csv"])
    if got != contract.GENERATED_FIXTURES.get("g15_mi.csv"):
        bad.append(f"g15_mi.csv: {got}")
    check("W16.fixtures", _NAME["W16.fixtures"], [], bad)


# ---- Scale Development ------------------------------------------------------------------------------------------------
D3 = "D3_A_mean_prop50"


def _scale(ctx, win, check, _data) -> None:
    import csv
    import io

    from PySide6.QtCore import Qt

    defn = gjson("PF105_DEFINITIONS")[D3]
    exp = [r for r in csv.DictReader(io.StringIO(gbytes("PF105_EXPECTED_SCORES").decode("utf-8")))
           if r["definition"] == D3]
    want = [float(r["score"]) if r["score"] != "" else None for r in sorted(exp, key=lambda r: int(r["row"]))]
    ds = _import(ctx, "pf105.csv", gbytes("PF105_DATA"), {})
    ws = _open(win, ds, "Scale Development")
    ws.tabs.setCurrentWidget(ws.score)
    page = ws.score
    page.name_edit.setText("A")
    for i in range(page.item_list.count()):
        it = page.item_list.item(i)
        if it.data(Qt.UserRole) in defn["items"]:
            it.setCheckState(Qt.Checked)
    rows = {page.items.item(r, 0).data(Qt.UserRole): r for r in range(page.items.rowCount())}
    for n in defn["reverse"]:
        page.items.item(rows[n], 3).setCheckState(Qt.Checked)
    for n in defn["items"]:
        page.items.item(rows[n], 1).setText(str(defn["range"][0]))
        page.items.item(rows[n], 2).setText(str(defn["range"][1]))
    _select(page.rule, defn["rule"])
    _select(page.min_kind, "proportion")
    page.min_prop.setValue(defn["min_answered"]["proportion"])
    _select(page.aggregate, defn["aggregate"])
    _select(page.structural, defn["structural_rule"])
    _click(win, page.preview_btn, "Preview audit")
    win.pump(0.1)
    hdr = [page.audit.horizontalHeaderItem(c).text() for c in range(page.audit.columnCount())]
    sc = hdr.index("score") if "score" in hdr else None
    shown = [page.audit.item(r, sc).text() if sc is not None and page.audit.item(r, sc) else None
             for r in range(page.audit.rowCount())]
    audit_ok = len(shown) == len(want) and all(
        (w is None and num(s) is None) or (w is not None and disp_ok(s, w)) for s, w in zip(shown, want))
    n_scored = sum(w is not None for w in want)
    msg = page.message.text()
    before_conf = page.confirm_btn.isEnabled()
    _click(win, page.confirm_btn, "Confirm and create scores")
    win.pump(0.1)
    ds = win.st.dataset
    col = ds.column("A_v1").tolist() if "A_v1" in ds.variables else []
    vals_ok = len(col) == len(want) and all(
        (w is None and (v is None or v != v)) or (w is not None and v == v and abs(v - w) <= 1e-10 * max(1, abs(w)))
        for v, w in zip(col, want))
    node = ds.lineage.node("A_v1") if "A_v1" in ds.variables else None
    stored = (ds.scales.get("A") or [None])[0]
    obs = {"audit_scores_shown_eq_oracle": audit_ok, "scored_count_shown": f"{n_scored} of {len(want)}" in msg,
           "confirm_enabled_after_preview": before_conf, "A_v1_eq_oracle_cf1e-10": vals_ok,
           "lineage_confirmed": bool(node is not None and node.confirmed_by_user),
           "definition_v1_confirmed": bool(stored is not None and stored.version == 1 and stored.confirmed_by_user
                                           and stored.item("q03").reverse),
           "created_message": "Created A_v1" in page.message.text()}
    check("W16.scale.score_confirm", _NAME["W16.scale.score_confirm"], {k: True for k in obs}, obs,
          tol="audit: display rounding; stored CF 1e-10 (PF105)", evidence=msg[:200])
    # ---- refusal: a weight on one item only (implicit weights) ----
    nvars, nscales = len(ds.variables), len(ds.scales.get("A") or [])
    page.items.item(0, 4).setText("2")
    _click(win, page.preview_btn, "Preview audit")
    win.pump(0.1)
    msg = page.message.text()
    obs = {"id_shown": "d02.score.weights_implicit" in msg, "confirm_disabled": not page.confirm_btn.isEnabled(),
           "nothing_created": len(ds.variables) == nvars and len(ds.scales.get("A") or []) == nscales}
    check("W16.scale.refusal", _NAME["W16.scale.refusal"], {k: True for k in obs}, obs, evidence=msg[:300])


# ---- Reliability ------------------------------------------------------------------------------------------------------
TAU = [f"t{i}" for i in range(1, 7)]


def _rel(ctx, win, check, _data) -> None:
    from ..gui.isolation import STALE_NOTE

    ds = _import(ctx, "tau300.csv", bundle_csv("ATA-220", "tau300.csv"), {})
    page = _open(win, ds, "Reliability")
    st = win.st
    _select(page.route, "rel_alpha")
    page.items.set_selected(TAU)
    _select(page.option_widgets["ci"], "feldt")
    res = _fit(win, page, page.run_btn, "alpha")
    E = "pf107_expected.json#cases|tau300|"
    a_ref = ref(E + "raw_alpha,std_alpha")
    a_nat = ref("pf107_reference_r.json#tau300|raw_alpha,std_alpha")
    feldt = ref(E + "feldt")
    rest, drop = ref(E + "item_rest"), ref(E + "alpha_if_deleted")
    co, it = shown_table(page.output, "Reliability coefficients"), shown_table(page.output, "Item statistics")
    est = shown_col(co, "estimate")
    ci = [(shown_col(co, c) or [""])[0] for c in ("ci_low", "ci_high")]
    a_app = (stored_col(res, "Reliability coefficients", "estimate") or [])[:2]
    obs = {"shown_alpha_raw_std": all_disp(est[:2] if est else None, a_ref),
           "shown_feldt_ci": all_disp(ci, feldt),
           "shown_item_rest": all_disp(shown_col(it, "item_rest_r"), rest),
           "shown_alpha_if_deleted": all_disp(shown_col(it, "alpha_if_deleted"), drop),
           "stored_alpha_numpy_cf1e-10": cf(a_app, a_ref, 1e-10),
           "stored_alpha_native_cf1e-12": cf(a_app, a_nat, 1e-12),
           "stored_alpha_if_deleted_cf1e-10": cf(stored_col(res, "Item statistics", "alpha_if_deleted"), drop, 1e-10),
           "in_project": res in st.project.results,
           "typed": _typed(st, res) == {"schema": "sx-typed-result/0.12", "capability": "R01"}}
    check("W16.rel.alpha", _NAME["W16.rel.alpha"], {k: True for k in obs}, obs, kind="app+R",
          tol="display rounding; stored CF 1e-10 numpy / 1e-12 native (PF107)", evidence=str(_typed(st, res)))
    # ---- refusal before R ----
    n0 = len(st.project.results)
    _select(page.route, "rel_kr")
    page.items.set_selected(TAU)
    _click(win, page.run_btn, "Run")
    win.pump(0.2)
    txt = page.output.toPlainText()
    obs = {"id_shown": "r07.kr.non_binary" in txt, "alternative_shown": "Supported alternative" in txt,
           "nothing_computed": "Nothing was computed" in txt and len(st.project.results) == n0,
           "note": "r07.kr.non_binary" in page.note.text() and not page.note.isHidden()}
    check("W16.rel.refusal", _NAME["W16.rel.refusal"], {k: True for k in obs}, obs, evidence=txt[:300])
    # ---- educational code from the code window, fresh Rscript ----
    _edu_fresh(ctx, win, page, res, ds, check)
    # ---- project switch while a fit runs ----
    _select(page.route, "rel_alpha")
    page.items.set_selected(TAU)
    _select(page.option_widgets["ci"], "feldt")
    first = st.project
    n_first = len(first.results)
    page.current = None
    _click(win, page.run_btn, "Run")
    from ..core.project import Project

    other = Project(_import(ctx, "tau300_other.csv", bundle_csv("ATA-220", "tau300.csv"), {}))
    st.dirty = False
    st.set_project(other)                    # no event processed between the request and the switch
    _settle(win)
    win.pump(0.3)
    obs = {"first_unchanged": len(first.results) == n_first, "other_empty": len(other.results) == 0,
           "not_shown": page.current is None, "stale_note": STALE_NOTE in page.output.toPlainText()}
    check("W16.rel.switch_discards", _NAME["W16.rel.switch_discards"], {k: True for k in obs}, obs, kind="app+R",
          evidence=page.output.toPlainText()[:200])


def _edu_fresh(ctx, win, page, res, ds, check) -> None:
    from PySide6.QtWidgets import QApplication

    from ..gui.pages.eda import CodeDialog
    from .cases_v150 import _run_fresh

    dlg = CodeDialog(res, page, dataset=ds, project=win.st.project)
    try:
        panel = dlg.edu_panel
        tab = dlg.code_tabs.tabText(dlg.code_tabs.currentIndex())
        _click(win, panel.copy_btn, "Copy code")
        copied = QApplication.clipboard().text()
        folder = panel.export(str(ctx.dir("w16_rel_edu")), include_data=True)
        rc, vals, err = (_run_fresh(ctx, folder, {"raw": "rel$total$raw_alpha", "std": "rel$total$std.alpha",
                                                 "adrop": "rel$alpha.drop$raw_alpha"})
                         if folder is not None else (None, {}, "nothing exported"))
    finally:
        dlg.deleteLater()
        win.pump(0.05)
    nat = "pf107_reference_r.json#tau300|"
    want_raw, want_std = ref(nat + "raw_alpha,std_alpha")
    obs = {"default_tab": tab == "Your analysis in R", "copied_eq_shown": copied == panel.edu.code and bool(copied),
           "no_unsafe_call": unsafe_lines(copied) == [], "exit": rc,
           "raw_alpha_native_cf1e-10": cf(vals.get("raw") if isinstance(vals.get("raw"), list) else [vals.get("raw")],
                                           [want_raw], 1e-10),
           "std_alpha_native_cf1e-10": cf(vals.get("std") if isinstance(vals.get("std"), list) else [vals.get("std")],
                                           [want_std], 1e-10),
           "alpha_drop_native_cf1e-10": cf(vals.get("adrop"), ref(nat + "alpha_drop"), 1e-10)}
    check("W16.rel.edu_fresh", _NAME["W16.rel.edu_fresh"],
          {**{k: True for k in obs}, "exit": 0}, obs, kind="script-R", tol="CF 1e-10 vs PF107 native psych",
          evidence=f"status {panel.edu.status}; stderr {err[-200:]!r}")


# ---- Agreement --------------------------------------------------------------------------------------------------------
def _agree(ctx, win, check, _data) -> None:
    import csv
    import io

    st = win.st
    raw = bundle_csv("ATA-221", "k2_nominal.csv")
    ds = _import(ctx, "k2_nominal.csv", raw, {"r1": "nominal", "r2": "nominal"})
    page = _open(win, ds, "Agreement")
    _select(page.route, "agree_kappa")
    page.slot_widgets["raters"].set_selected(["r1", "r2"])
    page.option_widgets["bootstrap"].setChecked(False)
    _select(page.option_widgets["weights"], "none")
    res = _fit(win, page, page.run_btn, "Cohen's kappa")
    K = "pf109_expected_numpy.csv#k2_nominal|kappa.none."
    t = shown_table(page.output, "Cohen's kappa")
    cols = ("n", "kappa", "se", "se_null", "p_o", "p_e", "ci_low", "ci_high", "z")
    keys = ("n", "kappa", "se", "se0", "po", "pe", "ci_low", "ci_high", "z")
    shown = {c: (shown_col(t, c) or [None])[0] for c in cols}
    disp = {c: disp_ok(shown[c], ref(K + k)) for c, k in zip(cols, keys)}
    stored = {c: (stored_col(res, "Cohen's kappa", c) or [None])[0] for c in cols}
    sto = {c: cf([stored[c]], [ref(K + k)], 1e-10) for c, k in zip(cols, keys)}
    # heat map of the confusion matrix = a cross-tabulation of the CSV (pairs with both ratings)
    pairs = [(r["r1"], r["r2"]) for r in csv.DictReader(io.StringIO(raw.decode("utf-8"))) if r["r1"] and r["r2"]]
    hm = [rows for head, rows in doc_tables(page.matrices) if head == "Confusion matrix"]
    heat_ok = False
    if len(hm) == 1:      # cells = counts of (r1 = row, r2 = column); the Total row / column = the margins
        rows = hm[0]
        colv = rows[0][1:]

        def count(rv, cv):
            return sum(1 for a, b in pairs if (rv == "Total" or _same(a, rv)) and (cv == "Total" or _same(b, cv)))
        cats = {a for a, _b in pairs} | {b for _a, b in pairs}
        heat_ok = rows[-1][0] == "Total" and colv[-1] == "Total" and len(rows) > 2 and all(
            num(cell) == count(row[0], cv) for row in rows[1:] for cv, cell in zip(colv, row[1:])) and \
            all(any(_same(c, r[0]) for r in rows[1:-1]) and any(_same(c, v) for v in colv[:-1]) for c in cats)
    obs = {"shown_eq_pf109": all(disp.values()), "stored_cf1e-10": all(sto.values()),
           "native_kappa_cf1e-10": cf([stored["kappa"]], [ref("pf109_expected_native.csv#k2_nominal|kappa.none.kappa")],
                                      1e-10),
           "heat_map_eq_crosstab": heat_ok,
           "route": (res.values.get("agreement") or {}).get("route") == "A01.cohen.unweighted",
           "typed": _typed(st, res) == {"schema": "sx-typed-result/0.12", "capability": "A01"}}
    check("W16.agree.kappa", _NAME["W16.agree.kappa"], {k: True for k in obs}, obs, kind="app+R",
          tol="display rounding; stored CF 1e-10 (PF109 numpy / native)", evidence={"shown": shown, "heat": hm})
    # ---- refusal: linear weights on nominal codes ----
    ds2 = _import(ctx, "k2_ordinal.csv", bundle_csv("ATA-221", "k2_ordinal.csv"), {"r1": "nominal", "r2": "nominal"})
    page = _open(win, ds2, "Agreement")
    _select(page.route, "agree_kappa")
    page.slot_widgets["raters"].set_selected(["r1", "r2"])
    _select(page.option_widgets["weights"], "linear")
    page.current = None
    _click(win, page.run_btn, "Run")
    win.pump(0.2)
    _settle(win)
    txt = page.output.toPlainText()
    positive = [r for r in st.project.results if not (r.values or {}).get("refusal")]
    obs = {"id_shown": "a01.kappa.weights_nominal" in txt, "alternative_shown": "Supported alternative" in txt,
           "note": "a01.kappa.weights_nominal" in page.note.text(), "no_result": positive == []}
    check("W16.agree.refusal", _NAME["W16.agree.refusal"], {k: True for k in obs}, obs, evidence=txt[:300])
    # ---- ICC(A,1) and the ICC-forms plot ----
    ds3 = _import(ctx, "icc_balanced.csv", bundle_csv("ATA-221", "icc_balanced.csv"),
                  {f"r{j}": "continuous" for j in range(1, 5)})
    page = _open(win, ds3, "Agreement")
    _select(page.route, "agree_icc")
    page.slot_widgets["raters"].set_selected(["r1", "r2", "r3", "r4"])
    for k, v in {"model": "twoway", "type": "agreement", "unit": "single", "universe": "random"}.items():
        _select(page.option_widgets[k], v)
    res = _fit(win, page, page.run_btn, "ICC")
    I = "pf110_expected_numpy.csv#icc_balanced|icc.twoway.agreement.single."
    t = shown_table(page.output, "Intraclass correlation")
    sh = {c: (shown_col(t, c) or [None])[0] for c in ("estimate", "F", "ci_low", "ci_high")}
    want = {"estimate": ref(I + "estimate"), "F": ref(I + "F"), "ci_low": ref(I + "lo"), "ci_high": ref(I + "hi")}
    disp = {c: disp_ok(sh[c], want[c], 1e-7) for c in sh}
    sto = {c: cf([(stored_col(res, "Intraclass correlation", c) or [None])[0]], [want[c]],
                 1e-10 if c in ("estimate", "F") else 1e-7) for c in sh}
    canv = [c for c in page.canvases if c.payload.plot_type == "fitted_agreement_icc_forms"]
    mark_ok = False
    if len(canv) == 1:
        c = canv[0]
        page.tabs.setCurrentWidget(c)
        c.resize(700, 420)
        c.grab()
        pts = [m[2] for m in c.marks if m[1] == "pointrange"]
        mark_ok = any(abs(y - want["estimate"]) <= 1e-10 and abs(lo - want["ci_low"]) <= 1e-7 * max(1, abs(lo))
                      and abs(hi - want["ci_high"]) <= 1e-7 * max(1, abs(hi))
                      for _x, y, lo, hi in pts if None not in (y, lo, hi))
    obs = {"shown_eq_pf110": all(disp.values()), "stored_cf": all(sto.values()),
           "native_estimate_cf1e-10": cf(
               [(stored_col(res, "Intraclass correlation", "estimate") or [None])[0]],
               [ref("pf110_expected_native.csv#icc_balanced|icc.twoway.agreement.single.estimate")], 1e-10),
           "plot_draws_reference_point": mark_ok,
           "route": (res.values.get("agreement") or {}).get("route") == "A05.icc.twoway_random.agreement.single"}
    check("W16.agree.icc_plot", _NAME["W16.agree.icc_plot"], {k: True for k in obs}, obs, kind="app+R",
          tol="estimate / F CF 1e-10, interval CF 1e-7 (PF110); display rounding", evidence=sh)


def _same(a: str, b: str) -> bool:
    if a == b:
        return True
    x, y = num(a), num(b)
    return x is not None and x == y


# ---- Factor Analysis --------------------------------------------------------------------------------------------------
ITEMS12 = [f"i{j:02d}" for j in range(1, 13)]


def align(P, ref_m, Phi=None):
    """(order, signs, aligned P, aligned Phi): the column permutation and signs of P that best match ref_m (the
    exhaustive search maximising the summed |Tucker congruence|, written here independently of the application)."""
    import itertools

    import numpy as np

    P, R = np.asarray(P, float), np.asarray(ref_m, float)
    m = R.shape[1]

    def cong(a, b):
        return float(a @ b / math.sqrt((a @ a) * (b @ b)))
    best = None
    for perm in itertools.permutations(range(m)):
        cs = [cong(P[:, perm[j]], R[:, j]) for j in range(m)]
        s = sum(abs(c) for c in cs)
        if best is None or s > best[0]:
            best = (s, perm, [1.0 if c >= 0 else -1.0 for c in cs], cs)
    _s, perm, signs, cs = best
    A = P[:, perm] * np.array(signs)
    Ph = None
    if Phi is not None:
        Ph = np.asarray(Phi, float)[np.ix_(perm, perm)] * np.outer(signs, signs)
    return list(perm), signs, A, Ph, [abs(c) for c in cs]


def _heat(page):
    return [[page.heat.item(i, j).text() if page.heat.item(i, j) else None for j in range(page.heat.columnCount())]
            for i in range(page.heat.rowCount())]


def _fa(ctx, win, check, _data) -> None:
    import numpy as np

    from PySide6.QtCore import Qt

    st = win.st
    ds = _import(ctx, "cont12.csv", bundle_csv("ATA-222", "cont12.csv"), {})
    page = _open(win, ds, "Factor Analysis")
    page.items.set_selected(ITEMS12)
    # ---- PCA ----
    page.tabs.setCurrentIndex(2)
    pca = _fit(win, page, page.run_buttons["fa_pca"], "PCA")
    t = shown_table(page.output, "Eigenvalues and explained variance")
    pct, cum = ref("pf111_expected.json#cases|cont12|pct_R"), ref("pf111_expected.json#cases|cont12|cum_pct_R")
    obs = {"shown_percent": all_disp(shown_col(t, "percent"), list(pct)),
           "shown_cumulative": all_disp(shown_col(t, "cumulative_percent"), list(cum)),
           "stored_cf1e-10": cf(stored_col(pca, "Eigenvalues and explained variance", "percent"), list(pct), 1e-10),
           "n_used": pca.n_used == ref("pf111_expected.json#cases|cont12|n_listwise"),
           "typed": _typed(st, pca) == {"schema": "sx-typed-result/0.12", "capability": "F01"}}
    check("W16.fa.pca", _NAME["W16.fa.pca"], {k: True for k in obs}, obs, kind="app+R",
          tol="display rounding; stored CF 1e-10 (PF111)", evidence={"cum": shown_col(t, "cumulative_percent")})
    # ---- EFA ML oblimin: heat map ----
    E = gjson("PF112_CONT12")
    w = page.route_widgets["fa_efa"]
    w["n_factors"].setValue(3)
    _select(w["method"], "ml")
    _select(w["rotation"], "oblimin")
    page.tabs.setCurrentIndex(3)
    obl = _fit(win, page, page.run_buttons["fa_efa"], "EFA (oblimin)")
    sup = obl.values["supplement"]["factor"]
    Rp, RPhi, RS = (np.array(E["oblimin"][k], float) for k in ("pattern", "Phi", "structure"))
    perm, signs, A, Ph, _c = align(sup["pattern"], Rp, sup["phi"])
    _select(page.heat_kind, "pattern")
    win.pump(0.05)
    shown_p = _heat(page)
    pat_lab = page.heat_label.text()
    _select(page.heat_kind, "structure")
    win.pump(0.05)
    shown_s = _heat(page)
    str_lab = page.heat_label.text()

    def heat_ok(shown, refm):
        if len(shown) != 12 or any(len(r) != 3 for r in shown):
            return False
        return all(disp_ok(shown[i][perm[j]], signs[j] * refm[i, j], 1e-4) for i in range(12) for j in range(3))
    obs = {"heat_pattern_eq_pf112": heat_ok(shown_p, Rp), "heat_structure_eq_pf112": heat_ok(shown_s, RS),
           "labels": "PATTERN" in pat_lab and "STRUCTURE" in str_lab,
           "stored_pattern_1e-4": float(np.max(np.abs(A - Rp))) <= 1e-4,
           "stored_phi_1e-4": float(np.max(np.abs(Ph - RPhi))) <= 1e-4,
           "criterion_rel1e-6": abs(sup["criterion"] - E["oblimin"]["f"]) <= 1e-6 * abs(E["oblimin"]["f"])}
    check("W16.fa.efa_heatmap", _NAME["W16.fa.efa_heatmap"], {k: True for k in obs}, obs, kind="app+R",
          tol="PF112 PAR abs 1e-4 after order / sign alignment; display rounding",
          evidence={"perm": perm, "signs": signs})
    # ---- second solution (varimax), compare & select ----
    _select(w["rotation"], "varimax")
    vmx = _fit(win, page, page.run_buttons["fa_efa"], "EFA (varimax)")
    Rv = np.array(E["varimax"]["pattern"], float)
    _pv, _sv, Av, _x, _cv = align(vmx.values["supplement"]["factor"]["pattern"], Rv)
    page.tabs.setCurrentIndex(4)
    win.pump(0.1)
    for i in range(page.result_list.count()):
        it = page.result_list.item(i)
        it.setCheckState(Qt.Checked if it.data(Qt.UserRole) in (obl.id, vmx.id) else Qt.Unchecked)
    _select(page.reference, obl.id)
    _click(win, page.compare_btn, "Compare side by side")
    win.pump(0.1)
    text = page.output.toPlainText()
    # independent congruence of the reference rotations (PF112 varimax vs oblimin, aligned here)
    _p2, _s2, _a2, _x2, cong = align(Rv, Rp)
    # the reference line reads 1 for every factor; the varimax line = the oracle's congruences (as a set: the factor
    # order of a rotated solution is arbitrary)
    lines = re.findall(r"Tucker congruence with the reference after alignment: ([^\n]*)", text)
    pat = r"F\d: (unmatched|-?\d+(?:\.\d+)?(?:e-?\d+)?)"
    own = re.findall(pat, lines[0]) if len(lines) == 2 else []
    shown_c = re.findall(pat, lines[1]) if len(lines) == 2 else []
    cong_ok = len(own) == 3 and all(disp_ok(x, 1.0, 1e-9) for x in own) and len(shown_c) == 3 and \
        all(disp_ok(a, b, 1e-3) for a, b in zip(sorted(shown_c, key=lambda x: num(x) or -1.0), sorted(cong)))
    n_before = "sx_factor_selection" in st.project.settings
    page.sel_reason.setText("three factors as designed")
    page.sel_confirm.setChecked(False)
    _click(win, page.select_btn, "Record selection")
    unconfirmed = "sx_factor_selection" not in st.project.settings
    page.sel_confirm.setChecked(True)
    _click(win, page.select_btn, "Record selection")
    rec = st.project.settings.get("sx_factor_selection") or {}
    ent = (rec.get("entries") or [{}])[0]
    obs = {"side_by_side": "Side-by-side comparison" in text and "same sample as the reference" in text,
           "congruence_shown_eq_pf112": cong_ok, "varimax_stored_1e-4": float(np.max(np.abs(Av - Rv))) <= 1e-4,
           "unconfirmed_not_recorded": (not n_before) and unconfirmed,
           "confirmed_recorded_with_reason": rec.get("payload") == "sx-factor-selection/1"
           and ent.get("reason") == "three factors as designed",
           "auto_delete_refused": (not page.auto_btn.isEnabled()) and "f09.auto_delete" in page.auto_note.ids()}
    check("W16.fa.compare_select", _NAME["W16.fa.compare_select"], {k: True for k in obs}, obs, kind="app+R",
          tol="congruence: PF112 references, abs 1e-3 + display rounding",
          evidence={"shown": shown_c, "oracle": cong, "text": text[-400:]})


# ---- Structured Mixed Models ------------------------------------------------------------------------------------------
def _mixed(ctx, win, check, _data) -> None:
    import csv
    import io

    import numpy as np

    st = win.st
    raw = bundle_csv("ATA-223", "crossed.csv")
    ds = _import(ctx, "crossed.csv", raw, {"x": "continuous", "y": "continuous"})
    page = _open(win, ds, "Structured Mixed Models")
    _select(page.outcome, "y")
    page.predictors.set_selected(["x"])
    _select(page.group1, "rater")
    _select(page.group2, "item")
    _select(page.relation, "crossed")
    _click(win, page.build_btn, "Write the formula")
    formula, crossed = page.formula.toPlainText(), page.crossed.text()
    _click(win, page.preview_btn, "Preview")
    pv = page.output.toPlainText()
    rows = [r for r in csv.DictReader(io.StringIO(raw.decode("utf-8")))
            if all(r[c] != "" for c in ("x", "y", "rater", "item"))]
    X = np.column_stack([np.ones(len(rows)), [float(r["x"]) for r in rows]])
    rank = int(np.linalg.matrix_rank(X))
    obs = {"formula": formula, "crossed": crossed, "rank_shown": f"rank {rank}" in pv,
           "rows_shown": f"first rows of {len(rows)})" in pv, "equation_shown": "Model equation" in pv,
           "defaults_visible": (page.method.currentData(), page.inference.currentData())}
    check("W16.mixed.guided_preview", _NAME["W16.mixed.guided_preview"],
          {"formula": "y ~ 1 + x + (1 | rater) + (1 | item)", "crossed": "rater x item", "rank_shown": True,
           "rows_shown": True, "equation_shown": True, "defaults_visible": ("REML", "satterthwaite")}, obs,
          tol="rank / rows: numpy on the CSV", evidence=pv[:300])
    res = _fit(win, page, page.run_btn, "crossed REML fit")
    B = "pf113_expected.json#cases|crossed_reml|"
    beta, se = ref(B + "beta|(Intercept),x"), ref(B + "se|(Intercept),x")
    t = shown_table(page.output, "Fixed effects")
    out = page.output.toPlainText()
    obs = {"shown_estimate": all_disp(shown_col(t, "estimate"), beta, 1e-4),
           "shown_se": all_disp(shown_col(t, "se"), se, 1e-3 * max(abs(v) for v in se)),
           "stored_estimate_cf1e-4": cf(stored_col(res, "Fixed effects", "estimate"), beta, 1e-4),
           "stored_se_rel1e-3": rel_ok(stored_col(res, "Fixed effects", "se"), se, 1e-3),
           "fitted_equation_shown": "Fitted model equation" in out, "kind": res.kind == "mixed_structured"}
    check("W16.mixed.fit", _NAME["W16.mixed.fit"], {k: True for k in obs}, obs, kind="app+R",
          tol="estimate CF 1e-4, se rel 1e-3 (PF113); display rounding")
    check("W16.mixed.typed", _NAME["W16.mixed.typed"], {"schema": "sx-typed-result/0.12", "capability": "L01"},
          _typed(st, res))
    # ---- free-form term refused (preview and fit) ----
    n0 = len(st.project.results)
    page.formula.setPlainText("y ~ x + q(1) + (1 | rater)")
    _click(win, page.preview_btn, "Preview")
    t1 = page.output.toPlainText()
    page.current = None
    _click(win, page.run_btn, "Fit")
    win.pump(0.2)
    t2 = page.output.toPlainText()
    obs = {"preview_refused": "l01.editor.free_form" in t1 and "Supported alternative" in t1,
           "fit_refused": "l01.editor.free_form" in t2 and "Nothing was computed" in t2,
           "note": "l01.editor.free_form" in page.note.text(), "nothing_run": page.current is None
           and len(st.project.results) == n0}
    check("W16.mixed.free_form", _NAME["W16.mixed.free_form"], {k: True for k in obs}, obs, evidence=t2[:300])


# ---- Longitudinal -----------------------------------------------------------------------------------------------------
def _long(ctx, win, check, _data) -> None:
    from ..viz.payload import check as payload_check

    st = win.st
    meas = {"arm": "nominal", "score": "continuous", "sid": "nominal", "week": "continuous"}
    ds = _import(ctx, "growth.csv", bundle_csv("ATA-224", "growth.csv"), meas)
    page = _open(win, ds, "Longitudinal Growth & Covariance")
    _select(page.mode, "growth")
    _select(page.outcome, "score")
    _select(page.subject, "sid")
    _select(page.time, "week")
    page.units.setText("weeks")
    _select(page.form, "quadratic")
    _select(page.random, "intercept")
    _select(page.residual, None)
    _select(page.method, "ML")
    page.times.setText("1;5;9")
    res = _fit(win, page, page.run_btn, "quadratic growth (ML)")
    G = "pf115_expected_oracle.json#cases|G2_quadratic_ri_ml|"
    beta, se = ref(G + "beta|c0,c1,c2"), ref(G + "se|c0,c1,c2")
    t = shown_table(page.output, "Fixed effects")
    bad_plots = [c.payload.title for c in page.canvases if payload_check(c.payload) != []]
    obs = {"shown_estimate": all_disp(shown_col(t, "estimate"), beta, 1e-4 * max(1, max(abs(v) for v in beta))),
           "shown_se": all_disp(shown_col(t, "se"), se, 1e-3 * max(abs(v) for v in se)),
           "stored_estimate_cf1e-4": cf(stored_col(res, "Fixed effects", "estimate"), beta, 1e-4),
           "stored_se_rel1e-3": rel_ok(stored_col(res, "Fixed effects", "se"), se, 1e-3),
           "n_used": res.n_used == ref(G + "n"), "kind": res.kind == "mixed_longitudinal",
           "plots_valid": bool(page.canvases) and bad_plots == [],
           "fitted_equation_shown": "Fitted model equation" in page.output.toPlainText()}
    check("W16.long.fit", _NAME["W16.long.fit"], {k: True for k in obs}, obs, kind="app+R",
          tol="estimate CF 1e-4, se rel 1e-3 (PF115 oracle); display rounding", evidence={"bad_plots": bad_plots})
    check("W16.long.typed", _NAME["W16.long.typed"], {"schema": "sx-typed-result/0.12", "capability": "L06"},
          _typed(st, res))
    n0 = len(st.project.results)
    page.units.setText("")
    page.current = None
    _click(win, page.run_btn, "Fit")
    win.pump(0.2)
    txt = page.output.toPlainText()
    obs = {"id_shown": "l07.time.undeclared" in txt, "alternative_shown": "Supported alternative" in txt,
           "note": "l07.time.undeclared" in page.note.text(),
           "nothing_added": page.current is None and len(st.project.results) == n0}
    check("W16.long.refusal", _NAME["W16.long.refusal"], {k: True for k in obs}, obs, evidence=txt[:300])


# ---- Simulation Power -------------------------------------------------------------------------------------------------
def _button(page, text: str, group: str):
    from PySide6.QtWidgets import QGroupBox, QPushButton

    hits = [b for b in page.findChildren(QPushButton) if b.text() == text
            and isinstance(b.parentWidget(), QGroupBox) and b.parentWidget().title().startswith(group)]
    if len(hits) != 1:
        raise LookupError(f"button {text!r} in {group!r}: {len(hits)} found")
    return hits[0]


def wilson(k: int, n: int, conf: float = 0.95) -> tuple[float, float]:
    from scipy.stats import norm

    z = float(norm.ppf(1 - (1 - conf) / 2))
    p = k / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z / (1 + z * z / n) * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return max(0.0, c - h), min(1.0, c + h)


def clopper(k: int, n: int, conf: float = 0.95) -> tuple[float, float]:
    from scipy.stats import beta

    a = 1 - conf
    return (0.0 if k == 0 else float(beta.ppf(a / 2, k, n - k + 1)),
            1.0 if k == n else float(beta.ppf(1 - a / 2, k + 1, n - k)))


def recruited(n: int, attrition: str) -> int:
    """The smallest whole r with r (1 - attrition) >= n, exact on the entered decimal."""
    keep = 1 - Fraction(attrition)
    r = math.ceil(Fraction(n) / keep)
    return r


def _power(ctx, win, check, _data) -> None:
    from PySide6.QtWidgets import QApplication

    page = win.page("Simulation Power")
    des, exp = gjson("PF120_DESIGNS"), gjson("PF120_EXPECTED_P04")
    obs: dict[str, Any] = {}
    # ICC width (design 0)
    d = des["icc_width"][0]
    _select(page.icc_type, d["type"]); _select(page.icc_atype, d["type"])
    page.icc_rho.setValue(d["rho"]); page.icc_k.setValue(d["k"]); page.icc_w.setValue(d["w"])
    _click(win, _button(page, "n for CI width", "ICC precision"), "ICC n for CI width")
    t = page.out.toPlainText()
    o = exp["icc_width"][0]
    m = re.search(r": (\d+) \(expected width ([^)]+)\)\. Bonett \(2002\) approximation: n = (\d+)", t)
    obs["icc_width_n"] = bool(m) and int(m.group(1)) == o["exact_n"] and int(m.group(3)) == o["bonett_n"] \
        and disp_ok(m.group(2), o["width_at_exact_n"], 1e-6)
    # ICC power (design 0)
    d = des["icc_power"][0]
    _select(page.icc_type, d["type"]); _select(page.icc_atype, d["type"])
    page.icc_rho0.setValue(d["rho0"]); page.icc_rho1.setValue(d["rho1"]); page.icc_k.setValue(d["k"])
    page.icc_target.setValue(d["target"])
    _click(win, _button(page, "n for power", "ICC precision"), "ICC n for power")
    m = re.search(r"smallest n = (\d+)", page.out.toPlainText())
    obs["icc_power_n"] = bool(m) and int(m.group(1)) == exp["icc_power"][0]["n_for_target"]
    # alpha width (design 0)
    d = des["alpha"][0]
    page.al_a.setValue(d["alpha"]); page.al_k.setValue(d["k"]); page.al_w.setValue(d["w"])
    _click(win, _button(page, "n for CI width", "Cronbach"), "alpha n for CI width")
    m = re.search(r": (\d+) \(expected width [^)]+\)\. Bonett \(2002\) approximation: n = (\d+)",
                  page.out.toPlainText())
    o = exp["alpha"][0]
    obs["alpha_n"] = bool(m) and int(m.group(1)) == o["exact_n"] and int(m.group(2)) == o["bonett_n"]
    # LoA (design 0)
    d = des["loa_n"][0]
    page.ba_sd.setValue(d["sigma"]); page.ba_w.setValue(d["w"])
    _click(win, _button(page, "n for CI width", "Bland-Altman"), "LoA n for CI width")
    m = re.search(r"≤ [^:]+: (\d+) \(expected width", page.out.toPlainText())
    obs["loa_n"] = bool(m) and int(m.group(1)) == exp["loa_n"][0]["n"]
    # recruitment (exact rule written here)
    page.rc_arms.setText("21, 30"); page.rc_att.setText("0.3"); page.rc_cap.setValue(10); page.rc_max.setText("")
    from PySide6.QtWidgets import QPushButton

    rb = [b for b in page.findChildren(QPushButton) if b.text() == "Plan recruitment"]
    _click(win, rb[0], "Plan recruitment")
    t = shown_table(page.out, "") or (doc_tables(page.out)[0][1] if doc_tables(page.out) else None)
    want = []
    for i, n in enumerate((21, 30)):
        r = recruited(n, "0.3")
        c = -(-r // 10)
        want.append([str(i), str(n), str(r), str(c), str(c * 10)])
    obs["recruitment"] = t is not None and t[1:] == want
    check("W16.power.planning", _NAME["W16.power.planning"], {k: True for k in obs}, obs,
          tol="EXACT n (PF120 native R p04_reference.R); widths display rounding + 1e-6",
          evidence={"recruitment_shown": t, "expected": want})
    # ---- refusal: true variances in the test ----
    page.true_var.setChecked(True)
    _click(win, page.run_btn, "Run simulation")
    win.pump(0.1)
    rt = page.refusal.text()
    obs = {"id_shown": "[p01.true_variance_in_analysis]" in rt, "alternative_shown": "Supported alternative:" in rt,
           "visible": not page.refusal.isHidden(), "nothing_running": page.running is None}
    page.true_var.setChecked(False)
    check("W16.power.refusal", _NAME["W16.power.refusal"], {k: True for k in obs}, obs, evidence=rt[:300])
    # ---- a small fixed simulation ----
    _select(page.mode, "fixed")
    page.reps.setValue(12); page.batch.setValue(4)
    page.arm0.setValue(5); page.arm1.setValue(5); page.sizes.setText("4")
    _click(win, page.run_btn, "Run simulation")
    _wait(win.app, lambda: page.running is None, 900, "the simulation", state=lambda: page.status.text())
    win.pump(0.1)
    r = page.last["result"]
    rows = {row[0]: row[1] for _h, tb in doc_tables(page.out) for row in tb if len(row) == 2}
    att, rej = num(rows.get("Attempts")), num(rows.get("Rejections"))
    txt = page.out.toPlainText()
    m = re.search(r"Power: (\S+)\s+(\S+) to (\S+) \(", txt)
    ok = att is not None and rej is not None and att > 0 and m is not None
    if ok:
        k, n = int(rej), int(att)
        lo, hi = clopper(k, n) if k in (0, n) else wilson(k, n)
        obs = {"attempts_eq_requested": n == 12, "power_shown": disp_ok(m.group(1), k / n),
               "interval_shown": disp_ok(m.group(2), lo, 1e-12) and disp_ok(m.group(3), hi, 1e-12),
               "stored_interval_1e-12": abs(r.summary["interval_unconditional"]["low"] - lo) <= 1e-12
               and abs(r.summary["interval_unconditional"]["high"] - hi) <= 1e-12,
               "complete_final": r.status == "complete" and r.final is True}
    else:
        obs = {"display_parsed": False}
    check("W16.power.sim", _NAME["W16.power.sim"], {k: True for k in obs}, obs, kind="app+R",
          tol="Wilson / Clopper-Pearson of the shown counts (scipy here); display rounding",
          evidence={"rows": rows, "head": txt[:200]})
    # ---- Cancel -> PARTIAL ----
    page.reps.setValue(4000)
    _click(win, page.run_btn, "Run simulation")
    _wait(win.app, lambda: page.progress.value() > 0 or page.running is None, 900, "the first batch")
    cancel_enabled = page.cancel_btn.isEnabled()
    _click(win, page.cancel_btn, "Cancel")
    _wait(win.app, lambda: page.running is None, 900, "the cancelled simulation to stop")
    win.pump(0.2)
    r = page.last["result"]
    obs = {"cancel_was_enabled": cancel_enabled, "partial_shown": "PARTIAL result — not final" in page.out.toPlainText(),
           "status": r.status, "final": r.final, "flag": any(f["id"] == "p06.partial_result" for f in r.flags),
           "whole_batches": 4 <= len(r.rows) < 4000 and len(r.rows) % 4 == 0,
           "buttons_reset": page.run_btn.isEnabled() and not page.cancel_btn.isEnabled()}
    check("W16.power.cancel", _NAME["W16.power.cancel"],
          {"cancel_was_enabled": True, "partial_shown": True, "status": "partial", "final": False, "flag": True,
           "whole_batches": True, "buttons_reset": True}, obs, kind="app+R", evidence=page.status.text()[:200])
    # ---- Your analysis in R ----
    page.reps.setValue(12)
    _click(win, page.code_btn, "Your analysis in R")
    code = page.out.toPlainText()
    obs = {"copied_eq_shown": QApplication.clipboard().text() == code and bool(code.strip()),
           "no_unsafe_call": unsafe_lines(code) == [], "seed_in_code": str(page.seed.value()) in code}
    check("W16.power.code", _NAME["W16.power.code"], {k: True for k in obs}, obs, evidence=page.status.text()[:200])


# ---- Multilevel mediation ---------------------------------------------------------------------------------------------
def _med(ctx, win, check, _data) -> None:
    st = win.st
    E = gjson("PF117_EXPECTED_MED111_OPP")
    ds = _import(ctx, "med111_opp.csv", gbytes("PF117_MED111_OPP"),
                 {"cluster": "nominal", "x": "continuous", "m": "continuous", "y": "continuous"})
    page = _open(win, ds, "Multilevel Mediation & Moderation")
    _select(page.route, "mlmed_mediation")
    page.set_request(dict(outcome=["y"], predictor=["x"], mediator=["m"], cluster=["cluster"]),
                     dict(interval="mc_independent", R=2000, decomposition="none"))
    page.current = None
    _click(win, page.run_btn, "Run")
    win.pump(0.2)
    txt, rt = page.output.toPlainText(), page.refusal.text()
    obs = {"id_shown": "m01.conflated_levels" in txt and "m01.conflated_levels" in rt,
           "alternative_shown": "Supported alternative" in txt and "Supported alternative" in rt,
           "refusal_visible": not page.refusal.isHidden(), "nothing_computed": page.current is None
           and st.project.results == []}
    check("W16.med.refusal", _NAME["W16.med.refusal"], {k: True for k in obs}, obs, evidence=rt[:300])
    page.set_request({}, dict(decomposition="within_between"))
    res = _fit(win, page, page.run_btn, "2-1-1 mediation")
    page.tabs.setCurrentWidget(page.diagram)
    page.diagram.resize(700, 520)
    page.diagram.grab()
    ind = [v for k, v in page.diagram.labels if k == "indirect"]
    titles = [v for k, v in page.diagram.labels if k == "title"]

    def lab_ok(label, want):
        m = re.match(r"indirect = (\S+)", label or "")
        return bool(m) and disp_ok(m.group(1), want, 1e-4)
    q = res.values["mlmed"]["quantities"]
    est = page.estimands.toPlainText()
    obs = {"diagram_titles": titles == ["Within clusters", "Between clusters"],
           "diagram_within_eq_pf117": len(ind) == 2 and lab_ok(ind[0], E["ind_within"]),
           "diagram_between_eq_pf117": len(ind) == 2 and lab_ok(ind[1], E["ind_between"]),
           "stored_1e-4": abs(q["ind.within"] - E["ind_within"]) <= 1e-4
           and abs(q["ind.between"] - E["ind_between"]) <= 1e-4,
           "sizes_shown": f"{E['n_obs']} observations in {E['n_clusters']} clusters" in est,
           "estimands_shown": "a_w b_w" in est and "a_b b_b" in est,
           "kind": res.kind == "mlmed_mediation" and res in st.project.results}
    check("W16.med.within_between", _NAME["W16.med.within_between"], {k: True for k in obs}, obs, kind="app+R",
          tol="PF117 PAR abs 1e-4; display rounding", evidence={"labels": ind})


# ---- Structured Model Discovery ---------------------------------------------------------------------------------------
NATIVE_GROWTH = {1: "lin_ri", 2: "lin_rs", 3: "quad_ri", 4: "quad_rs"}


def _amd_growth(page) -> None:
    _select(page.roster, "growth")
    _select(page.outcome, "y")
    _select(page.subject, "subj")
    _select(page.time, "time")
    page.units.setText("visits")
    page.covariates.set_selected(["trt", "w"])
    page.forms.set_keys(["linear", "quadratic"])
    page.random_growth.set_keys(["intercept", "linear"])
    page.residuals.set_keys([None])
    _select(page.method, "ML")


def _amd(ctx, win, check, _data) -> None:
    from PySide6.QtWidgets import QMessageBox

    from ..discovery import amd16 as A

    st = win.st
    nat = gjson("PF125_GROWTH_RANKING")
    ds = _import(ctx, "long_gauss.csv", gbytes("PF125_LONG_GAUSS"),
                 {"subj": "nominal", "trt": "nominal", "time": "continuous", "w": "continuous", "y": "continuous"})
    page = _open(win, ds, "Structured Model Discovery")
    _amd_growth(page)
    page.random_growth.set_keys(["intercept", "none"])
    page.residuals.set_keys([None, "ar1"])
    _click(win, page.search_btn, "Search")
    win.pump(0.2)
    txt = page.output.toPlainText()
    obs = {"id_shown": "v01.amd.incompatible_likelihood" in txt, "alternative_shown": "Supported alternative" in txt,
           "nothing_fitted": st.project.results == [] and page.search is None}
    check("W16.amd.refusal", _NAME["W16.amd.refusal"], {k: True for k in obs}, obs, evidence=txt[:300])
    _amd_growth(page)
    page.search = None
    _click(win, page.search_btn, "Search")
    _wait(win.app, lambda: page.search is not None, 900, "the roster search",
          state=lambda: page.output.toPlainText()[:200])
    _settle(win)
    rec = page.search.values["search"]
    roster = {r["idx"]: r for r in rec["roster"]}
    rows_ok = all(abs(roster[i]["logLik"] - nat[k]["logLik"]) <= 1e-6 and roster[i]["k"] == nat[k]["df"]
                  and abs(roster[i]["AIC"] - nat[k]["AIC"]) <= 2e-6 and abs(roster[i]["BIC"] - nat[k]["BIC"]) <= 2e-6
                  for i, k in NATIVE_GROWTH.items() if i in roster) and set(roster) == set(NATIVE_GROWTH)
    order = sorted(NATIVE_GROWTH, key=lambda i: (nat[NATIVE_GROWTH[i]]["AIC"], i))
    # the display: every candidate's AIC on screen (any table with an idx / AIC column pair)
    shown_ok = False
    for _h, tb in doc_tables(page.output):
        hdr = tb[0] if tb else []
        if "AIC" in hdr and any(c in hdr for c in ("idx", "candidate", "Candidate", "#")):
            ic = next(hdr.index(c) for c in ("idx", "candidate", "Candidate", "#") if c in hdr)
            got = {int(num(r[ic])): r[hdr.index("AIC")] for r in tb[1:] if num(r[ic]) is not None}
            if set(got) == set(NATIVE_GROWTH):
                shown_ok = all(disp_ok(got[i], nat[NATIVE_GROWTH[i]]["AIC"], 2e-6) for i in got)
                break
    obs = {"rows_eq_native": rows_ok, "order_eq_native": [o["idx"] for o in rec["ranking"]["order"]] == order,
           "selected": rec["ranking"]["selected"] == order[0], "shown_aic_eq_native": shown_ok,
           "counts": rec["counts"] == {"planned": 4, "fitted": 4, "warning": 0, "failed": 0, "refused": 0},
           "actions_enabled": page.val_btn.isEnabled() and page.transfer_btn.isEnabled()}
    check("W16.amd.search", _NAME["W16.amd.search"], {k: True for k in obs}, obs, kind="app+R",
          tol="logLik abs 1e-6, AIC / BIC abs 2e-6, order EXACT (PF125 native lme4)",
          evidence={"order": [o["idx"] for o in rec["ranking"]["order"]], "native": order})
    # ---- transfer (the confirmation question answered Yes; its text recorded) ----
    before = page.search.to_dict()
    asked: list[str] = []
    saved = QMessageBox.__dict__.get("question")

    def question(*a, **k):
        asked.append(str(a[2]) if len(a) > 2 else str(k.get("text", "")))
        return QMessageBox.Yes
    QMessageBox.question = staticmethod(question)
    try:
        _click(win, page.transfer_btn, "Transfer")
        win.pump(0.2)
    finally:
        if saved is not None:
            QMessageBox.question = saved
        else:
            del QMessageBox.question
    tr = A.confirm(page.transfer_record(), True)
    target = win.w.pages.get("Longitudinal Growth & Covariance")
    m_t = target.model()[0] if target is not None else None
    from ..gui.main_window import SECTIONS

    obs = {"asked_once": len(asked) == 1 and f"candidate {tr['candidate']}" in asked[0],
           "selected_candidate": tr["candidate"] == order[0],
           "exact_model": m_t is not None and A.model_digest(m_t) == tr["model_digest"],
           "provenance_shown": target is not None and "Transferred from structured model discovery"
           in target.output.toPlainText(),
           "workspace_opened": win.w.sidebar.currentRow() == SECTIONS.index("Longitudinal Growth & Covariance"),
           "search_unchanged": page.search.to_dict() == before}
    check("W16.amd.transfer", _NAME["W16.amd.transfer"], {k: True for k in obs}, obs, evidence=(asked or [""])[0][:200])


# ---- MI custom contrast editor ----------------------------------------------------------------------------------------
def _rubin_contrast(completed: list, null: float, alt: str) -> dict:
    """Independent pooled one-sided test of the g = b coefficient of lm(y ~ x + g) over the completed data: numpy OLS
    per completion, Rubin's rules, Barnard-Rubin (1999) df with dfcom = residual df, Student t tail (scipy)."""
    import numpy as np
    from scipy.stats import t as tdist

    qs, us, dfc = [], [], None
    for df in completed:
        d = df[["y", "x", "g"]].dropna()
        X = np.column_stack([np.ones(len(d)), d["x"].to_numpy(float), (d["g"].astype(str) == "b").to_numpy(float)])
        yv = d["y"].to_numpy(float)
        beta, *_ = np.linalg.lstsq(X, yv, rcond=None)
        res = yv - X @ beta
        dfr = len(yv) - X.shape[1]
        s2 = float(res @ res) / dfr
        V = s2 * np.linalg.inv(X.T @ X)
        qs.append(float(beta[2])); us.append(float(V[2, 2]))
        dfc = dfr if dfc is None else dfc
    m = len(qs)
    qbar, ubar = float(np.mean(qs)), float(np.mean(us))
    b = float(np.var(qs, ddof=1))
    T = ubar + (1 + 1 / m) * b
    lam = (1 + 1 / m) * b / T
    dfold = (m - 1) / lam ** 2
    dfobs = (dfc + 1) / (dfc + 3) * dfc * (1 - lam)
    df = dfold * dfobs / (dfold + dfobs)
    tt = (qbar - null) / math.sqrt(T)
    p = float(tdist.sf(tt, df)) if alt == "greater" else float(tdist.cdf(tt, df)) if alt == "less" else \
        float(2 * tdist.sf(abs(tt), df))
    return {"qbar": qbar, "se": math.sqrt(T), "df": df, "t": tt, "p": p, "m": m}


def _mi(ctx, win, check, data) -> None:
    from ..core.project import Project
    from ..mi import records
    from .cases_g15 import SECTION, _dataset, _until_idle

    st = win.st
    st.dirty = False
    st.set_project(Project(_dataset(data["g15_mi.csv"])))
    page = win.page(SECTION)
    page.freeze_btn.click()
    page.maxit.setValue(2)
    page.seed.setValue(16007)
    page.recommend_btn.click()
    page.m_spin.setValue(3)
    page.apply_btn.click()
    page.confirm_btn.click()
    _click(win, page.run_btn, "Run imputation")
    _until_idle(win, page)
    s = page.current_set
    page._refresh_sets(select=s.set_id)
    _select(page.analysis, "lm")
    dep = page.slot_widgets["dependent"]
    dep.combo.setCurrentIndex(dep.combo.findData("y"))
    page.slot_widgets["predictors"].selector.set_selected(["x", "g"])
    page._sync()
    _click(win, page.pool_btn, "Pool")
    _until_idle(win, page)
    base = page.current_result
    ed = page.con_editor
    # ---- refusals in the editor ----
    empty = (not ed.run_btn.isEnabled()) and "[UI-MI-CON-EMPTY]" in ed.note.text()
    n0 = len(ed.contrasts)
    _click(win, ed.add_btn, "Add contrast")          # every weight 0
    invalid = len(ed.contrasts) == n0 and "[i07.contrast.invalid_spec]" in ed.edit_note.text()
    obs = {"run_refused_when_empty": empty, "zero_weights_refused": invalid,
           "bound": bool(ed.basis) and "g=b" in ed.display}
    check("W16.mi.contrast_refusal", _NAME["W16.mi.contrast_refusal"], {k: True for k in obs}, obs,
          evidence=ed.note.text()[:200] + " | " + ed.edit_note.text()[:200])
    # ---- one-sided contrast against 0.2 ----
    ed.set_weight("g=b", 1.0)
    ed.con_name.setText("group b - a")
    ed.con_null.setValue(0.2)
    _select(ed.con_alt, "greater")
    _click(win, ed.add_btn, "Add contrast")
    page._sync_contrasts()
    _click(win, ed.run_btn, "Run pooled analysis with these contrasts")
    _until_idle(win, page)
    res = page.current_result
    rec = records.verify(res.values["mi_pooled"]) if res is not None else {}
    c1 = next((c for c in (rec.get("custom") or {}).get("contrasts") or [] if c.get("id") == "C1"), {})
    o = _rubin_contrast(s.completed_all(), 0.2, "greater")

    def close8(a, b):
        try:
            return abs(float(a) - b) <= 1e-8 * max(abs(b), 1e-300)
        except (TypeError, ValueError):
            return False
    shown = page.pooled_view.toPlainText()
    ct = shown_table(page.pooled_view, "Custom pooled contrasts")
    row = next((r for r in (ct or [])[1:] if any(c in ("C1", "group b - a") for c in r)), None)
    row_ok = row is not None and all(any(disp_ok(c, o[k]) for c in row) for k in ("qbar", "se", "p"))
    obs = {"new_result": res is not None and base is not None and res.id != base.id, "schema": rec.get("schema"),
           "m": rec.get("m") == o["m"], "status": c1.get("status"), "alternative": c1.get("alternative"),
           "estimate_rel1e-8": close8(c1.get("qbar"), o["qbar"]), "se_rel1e-8": close8(c1.get("se"), o["se"]),
           "df_rel1e-8": close8(c1.get("df"), o["df"]), "t_rel1e-8": close8(c1.get("stat"), o["t"]),
           "p_rel1e-8": close8(c1.get("p"), o["p"]), "upper_bound_inf": str(c1.get("ci_high")) == "Inf",
           "table_shown": "Custom pooled contrasts" in shown, "shown_estimate_se_p_eq_oracle": row_ok,
           "same_set": res is not None and base is not None
           and res.values.get("imputation_set") == base.values.get("imputation_set")}
    check("W16.mi.contrast", _NAME["W16.mi.contrast"],
          {**{k: True for k in obs}, "schema": "sx-mi-pooled-result/1.1", "status": "ok", "alternative": "greater"},
          obs, kind="app+R", tol="rel 1e-8 vs Rubin / Barnard-Rubin (numpy + scipy) on the set's completed data",
          evidence={"app": {k: c1.get(k) for k in ("qbar", "se", "df", "stat", "p")}, "oracle": o, "shown_row": row})
    # ---- project switch clears the editor ----
    other = Project(_dataset(data["g15_other.csv"]))
    st.dirty = False
    st.set_project(other)
    win.pump(0.2)
    obs = {"basis_cleared": ed.basis == [], "contrasts_cleared": ed.contrasts == [],
           "run_disabled": not ed.run_btn.isEnabled(),
           "no_base_note": "[UI-MI-CON-NO-BASE]" in ed.note.text()}
    check("W16.mi.contrast_switch", _NAME["W16.mi.contrast_switch"], {k: True for k in obs}, obs)
    st.dirty = False


GROUPS = {"scale": _scale, "rel": _rel, "agree": _agree, "fa": _fa, "mixed": _mixed, "long": _long, "power": _power,
          "med": _med, "amd": _amd, "mi": _mi}
CASES = [("W16", case_w16)]
