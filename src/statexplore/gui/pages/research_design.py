"""Research Design workspace (W1.07, Milestone B-02): prospective power, minimal sample size, minimum detectable effect
and a power curve -- no dataset needed. All numbers come from design.power (one calculation per click); the R code view
reproduces the calculation and its integer rounding in base R."""
from __future__ import annotations

import html
import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QPushButton,
    QSpinBox, QSplitter, QTextBrowser, QVBoxLayout, QWidget,
)

from ...design import equivalence as eqv
from ...design.power import DESIGNS, EFFECT_LABEL, DesignError, DesignSpec, report
from ..state import AppState
from ..teach_link import LessonRequest, learn_button  # v1.5 Teaching Studio 2.0


def _num(v, kind: str = "estimate", refs=()) -> str:
    """A11: a design-report number in the display policy (exact view: the stored value); never crosses `refs` (the
    target power, the 5-count eligibility heuristic) or a probability bound."""
    from ...core import numfmt

    return numfmt.raw(v) if numfmt.show_exact() else numfmt.fmt_num(v, kind=kind, refs=refs)


def _pw(v, rep: dict) -> str:
    """A power value: never shown at or across the target power it does not meet."""
    t = (rep.get("spec") or {}).get("target")
    return _num(v, "probability", (t,) if isinstance(t, (int, float)) and not isinstance(t, bool) else ())

HELP = {
    "one_t": "Cohen's d = (mean - test value) / SD.",
    "paired_t": "Cohen's d_z = mean difference / SD of the differences; n counts pairs (participants).",
    "two_t": "Cohen's d with a common SD (pooled-variance planning; not a Welch planning model). n1 = n, n2 = ceil(ratio x n).",
    "one_prop": "Alternative proportion p1 against the null proportion p0 (normal approximation, not exact binomial).",
    "two_prop": "Proportion p2 in the second group against p1 in the first (normal approximation); n2 = ceil(ratio x n).",
    "correlation": "Population correlation r (Fisher-z normal approximation).",
    "anova": "Cohen's f for k groups of equal size (total n a multiple of k).",
    "regression_overall": "f^2 = R^2 / (1 - R^2) for k predictors.",
    "regression_incremental": "f^2 = (R^2 full - R^2 reduced) / (1 - R^2 full); u tested of k total predictors.",
    "chi_square": "Cohen's w; df = u.",
    "equiv_one": "TOST: is the mean within (lower, upper) of the reference value? Raw units; SD of the observations.",
    "equiv_paired": "TOST on the paired differences; n counts pairs; SD of the DIFFERENCES (not of either measurement).",
    "equiv_two": "TOST for group 2 minus group 1, pooled equal-variance t; common within-group SD; n2 = ceil(ratio x n).",
    "noninf_one": "One-sided t test against the margin; the direction (higher or lower is better) is fixed by the design.",
    "noninf_paired": "One-sided t test on the paired differences against the margin; SD of the DIFFERENCES; n counts pairs.",
    "noninf_two": "One-sided pooled t test for group 2 minus group 1 against the margin; n2 = ceil(ratio x n).",
}


class PowerCurve(QWidget):
    """Power against n, with the target line and the minimal n marked (pure Qt painting)."""

    def __init__(self) -> None:
        super().__init__()
        self.points: list[tuple[int, float]] = []
        self.target = 0.8
        self.mark: int | None = None
        self.setMinimumHeight(220)
        self.setAccessibleName("Power curve")

    def set_data(self, points, target, mark) -> None:
        self.points, self.target, self.mark = list(points), target, mark
        self.setAccessibleDescription(f"Target power {target}. " + "; ".join(f"n {n}: {v:.3f}" for n, v in self.points[::
                                      max(1, len(self.points) // 20)]) if self.points else "No curve yet")
        self.update()

    def paintEvent(self, _e) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(48, 12, max(10, self.width() - 64), max(10, self.height() - 44))
        p.setPen(QPen(QColor("#888"), 1))
        p.drawRect(r)
        p.setPen(QColor("#444"))
        if len(self.points) < 2:
            p.drawText(r, Qt.AlignCenter, "Calculate to see the power curve")
            return
        x0, x1 = self.points[0][0], self.points[-1][0]
        sx = lambda n: r.left() + (n - x0) / max(1, x1 - x0) * r.width()  # noqa: E731
        sy = lambda v: r.bottom() - v * r.height()  # noqa: E731
        for v in (0.0, 0.5, 1.0):
            p.drawText(QRectF(0, sy(v) - 8, 44, 16), Qt.AlignRight | Qt.AlignVCenter, f"{v:.1f}")
        p.drawText(QRectF(r.left(), r.bottom() + 4, 80, 16), Qt.AlignLeft, str(x0))
        p.drawText(QRectF(r.right() - 80, r.bottom() + 4, 80, 16), Qt.AlignRight, str(x1))
        p.drawText(QRectF(r.left(), r.bottom() + 20, r.width(), 16), Qt.AlignCenter, "analysable n")
        p.setPen(QPen(QColor("#c0392b"), 1, Qt.DashLine))
        p.drawLine(QPointF(r.left(), sy(self.target)), QPointF(r.right(), sy(self.target)))
        p.setPen(QPen(QColor("#2b5d8c"), 2))
        pts = [QPointF(sx(n), sy(v)) for n, v in self.points]
        for a, b in zip(pts, pts[1:]):
            p.drawLine(a, b)
        if self.mark is not None and x0 <= self.mark <= x1:
            p.setPen(QPen(QColor("#12263f"), 1, Qt.DotLine))
            p.drawLine(QPointF(sx(self.mark), r.top()), QPointF(sx(self.mark), r.bottom()))


class ResearchDesignPage(QWidget):
    def __init__(self, state: AppState):
        super().__init__()
        self.state = state
        self.last: dict | None = None
        title = QLabel("Research Design")
        title.setObjectName("pageTitle")
        intro = QLabel("Plan a study before collecting data: the sample size for a target power, the power of a planned "
                       "sample, or the smallest effect it can detect. No dataset is needed. Observed (post hoc) power is "
                       "never computed.")
        intro.setWordWrap(True)

        form_box = QGroupBox("Design")
        f = QFormLayout(form_box)
        self.design = QComboBox()
        for k, v in DESIGNS.items():
            self.design.addItem(v, k)
        for k, v in eqv.EQ_DESIGNS.items():      # owner decision 1 (B-02): mean equivalence / noninferiority
            self.design.addItem(v, k)
        self.design.currentIndexChanged.connect(self._design_changed)
        f.addRow("Design", self.design)
        self.help = QLabel()
        self.help.setWordWrap(True)
        self.help.setObjectName("hint")
        f.addRow(self.help)
        self.effect = self._dspin(-10, 10, 0.5, 4)
        self.effect_label = QLabel("Effect")
        f.addRow(self.effect_label, self.effect)
        # mean equivalence / noninferiority (raw units)
        self.diff = self._dspin(-1e6, 1e6, 0.0, 4)
        self.diff_label = QLabel("Expected true difference")
        f.addRow(self.diff_label, self.diff)
        self.sd = self._dspin(0.0001, 1e6, 1.0, 4)
        self.sd_label = QLabel("SD")
        f.addRow(self.sd_label, self.sd)
        self.lower = self._dspin(-1e6, 1e6, -0.5, 4)
        f.addRow("Lower equivalence margin", self.lower)
        self.upper = self._dspin(-1e6, 1e6, 0.5, 4)
        f.addRow("Upper equivalence margin", self.upper)
        self.margin = self._dspin(0.0001, 1e6, 0.5, 4)
        f.addRow("Noninferiority margin (> 0)", self.margin)
        self.direction = QComboBox()
        for k, v in eqv.DIRECTIONS.items():
            self.direction.addItem(v, k)
        f.addRow("Direction (fixed by the design)", self.direction)
        self.p0 = self._dspin(0.0001, 0.9999, 0.5, 4)
        self.p0_label = QLabel("p0")
        f.addRow(self.p0_label, self.p0)
        self.alpha = self._dspin(0.0001, 0.4999, 0.05, 4)
        self.alpha_label = QLabel("Significance level (alpha)")
        f.addRow(self.alpha_label, self.alpha)
        self.target = self._dspin(0.06, 0.9999, 0.8, 4)
        f.addRow("Target power", self.target)
        self.sides = QComboBox()
        self.sides.addItem("Two-sided", 2)
        self.sides.addItem("One-sided (direction of the effect's sign)", 1)
        self.sides_label = QLabel("Test")
        f.addRow(self.sides_label, self.sides)
        self.ratio = self._dspin(0.1, 10, 1.0, 3)
        self.ratio_label = QLabel("Allocation ratio n2 / n1")
        f.addRow(self.ratio_label, self.ratio)
        self.k = QSpinBox()
        self.k.setRange(1, 50)
        self.k.setValue(3)
        self.k_label = QLabel("k")
        f.addRow(self.k_label, self.k)
        self.u = QSpinBox()
        self.u.setRange(1, 50)
        self.u.setValue(1)
        self.u_label = QLabel("u")
        f.addRow(self.u_label, self.u)
        self.attrition = self._dspin(0, 0.99, 0.0, 3)
        f.addRow("Expected attrition (proportion)", self.attrition)
        self.m = QSpinBox()
        self.m.setRange(1, 10000)
        self.m.setValue(1)
        f.addRow(QLabel("Cluster size m (1 = no clusters)"), self.m)
        self.icc = self._dspin(0, 0.99, 0.0, 4)
        f.addRow(QLabel("Intracluster correlation (ICC)"), self.icc)
        self.form = f
        self.use_n = QCheckBox("Also evaluate a planned n")
        self.n = QSpinBox()
        self.n.setRange(4, 1_000_000)
        self.n.setValue(100)
        hn = QHBoxLayout()
        hn.addWidget(self.use_n)
        hn.addWidget(self.n)
        f.addRow(hn)
        buttons = QHBoxLayout()
        self.calc = QPushButton("Calculate")
        self.calc.setDefault(True)
        self.calc.clicked.connect(self.calculate)
        self.code_btn = QPushButton("R code…")
        self.code_btn.setEnabled(False)
        self.code_btn.setToolTip("Calculate first: the script reproduces that calculation.")
        self.code_btn.clicked.connect(self._show_code)
        self.copy_btn = QPushButton("Copy summary")
        self.copy_btn.setEnabled(False)
        self.copy_btn.clicked.connect(self._copy)
        for b in (self.calc, self.code_btn, self.copy_btn):
            buttons.addWidget(b)
        self.learn_btn = learn_button(self, "Research Design", self._lesson_request, ["power:two_t"])
        buttons.addWidget(self.learn_btn)
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.addWidget(form_box)
        ll.addLayout(buttons)
        ll.addStretch(1)

        self.out = QTextBrowser()
        self.curve = PowerCurve()
        right = QSplitter(Qt.Vertical)
        right.addWidget(self.out)
        right.addWidget(self.curve)
        split = QSplitter()
        split.addWidget(left)
        split.addWidget(right)
        split.setStretchFactor(1, 1)
        lay = QVBoxLayout(self)
        lay.addWidget(title)
        lay.addWidget(intro)
        lay.addWidget(split, 1)
        self._design_changed()

    @staticmethod
    def _dspin(lo: float, hi: float, val: float, dec: int) -> QDoubleSpinBox:
        s = QDoubleSpinBox()
        s.setDecimals(dec)
        s.setRange(lo, hi)
        s.setSingleStep(10 ** -min(dec, 2))
        s.setValue(val)
        return s

    def _design_changed(self, *_) -> None:
        d = self.design.currentData()
        self.help.setText(HELP[d])
        eq = eqv.is_mean_equiv(d)
        for w in (self.diff, self.sd, self.lower, self.upper, self.margin, self.direction):
            self.form.setRowVisible(w, eq)
        for w in (self.effect, self.sides, self.m, self.icc):
            self.form.setRowVisible(w, not eq)
        if eq:
            test, layout = eqv._kind(d)
            for w in (self.p0, self.k, self.u):
                self.form.setRowVisible(w, False)
            self.form.setRowVisible(self.ratio, layout == "two")
            self.form.setRowVisible(self.lower, test == "equiv")
            self.form.setRowVisible(self.upper, test == "equiv")
            self.form.setRowVisible(self.margin, test == "noninf")
            self.form.setRowVisible(self.direction, test == "noninf")
            self.diff_label.setText(f"Expected true difference ({eqv.DIFF_LABEL[layout]})")
            self.sd_label.setText(eqv.SD_LABEL[layout][0].upper() + eqv.SD_LABEL[layout][1:])
            self.alpha_label.setText("Significance level of each one-sided test (alpha)")
            return
        self.alpha_label.setText("Significance level (alpha)")
        self.effect_label.setText(EFFECT_LABEL[d])
        prop = d in ("one_prop", "two_prop")
        self.p0.setVisible(prop)
        self.p0_label.setVisible(prop)
        self.p0_label.setText("Null proportion p0" if d == "one_prop" else "Proportion p1 (first group)")
        two = d in ("two_t", "two_prop")
        self.ratio.setVisible(two)
        self.ratio_label.setVisible(two)
        kk = d in ("anova", "regression_overall", "regression_incremental")
        self.k.setVisible(kk)
        self.k_label.setVisible(kk)
        self.k_label.setText("Groups k" if d == "anova" else "Predictors k (total)")
        uu = d in ("regression_incremental", "chi_square")
        self.u.setVisible(uu)
        self.u_label.setVisible(uu)
        self.u_label.setText("Tested predictors u" if d == "regression_incremental" else "Degrees of freedom")
        omnibus = d in ("anova", "regression_overall", "regression_incremental", "chi_square")
        self.sides.setEnabled(not omnibus)
        if omnibus:
            self.sides.setCurrentIndex(0)
        self.sides.setToolTip("F and chi-square tests are omnibus." if omnibus else "")
        if prop and not 0 < self.effect.value() < 1:
            self.effect.setValue(0.4)

    def spec(self) -> DesignSpec | eqv.MeanEquivSpec:
        d = self.design.currentData()
        if eqv.is_mean_equiv(d):
            return eqv.MeanEquivSpec(design=d, diff=self.diff.value(), sd=self.sd.value(), lower=self.lower.value(),
                                     upper=self.upper.value(), margin=self.margin.value(),
                                     direction=self.direction.currentData(), alpha=self.alpha.value(),
                                     target=self.target.value(), ratio=self.ratio.value(),
                                     attrition=self.attrition.value())
        return DesignSpec(design=self.design.currentData(), effect=self.effect.value(), alpha=self.alpha.value(),
                          target=self.target.value(), sides=int(self.sides.currentData()), ratio=self.ratio.value(),
                          p0=self.p0.value(), k=self.k.value(), u=self.u.value(), attrition=self.attrition.value(),
                          cluster_size=self.m.value(), icc=self.icc.value())

    def calculate(self) -> None:
        spec = self.spec()
        try:
            n = self.n.value() if self.use_n.isChecked() else None
            rep = eqv.report(spec, n) if isinstance(spec, eqv.MeanEquivSpec) else report(spec, n)
        except DesignError as e:
            self.last = None
            self.out.setHtml(f"<p style='color:#c0392b'><b>Not calculated:</b> {html.escape(str(e))}</p>")
            self.curve.set_data([], spec.target, None)
            self.code_btn.setEnabled(False)
            self.copy_btn.setEnabled(False)
            return
        self.last = rep
        ss = rep["sample_size"]
        self.curve.set_data(rep["curve"], spec.target, ss["min_n"])
        self.out.setHtml(self._html(spec, rep))
        self.code_btn.setEnabled(True)
        self.copy_btn.setEnabled(True)

    def summary_text(self) -> str:
        if not self.last:
            return ""
        rep, ss = self.last, self.last["sample_size"]
        if rep.get("family") == "mean_equivalence":
            return self._eq_summary(rep)
        c = ss["counts"]
        s = rep["spec"]
        lines = [f"{rep['design_label']}: {rep['effect_label']} = {s['effect']}, alpha = {s['alpha']}, "
                 f"{'two' if s['sides'] == 2 else 'one'}-sided, target power {s['target']}.",
                 f"Minimal analysable n = {ss['min_n']}" + (f" (n1 = {c['n1']}, n2 = {c['n2']}, total {c['total_analyzable']})"
                                                           if c["n2"] else "")
                 + f": power {_pw(ss['power_at_min'], rep)}" + (f"; the previous feasible n = {ss['previous_n']} gives "
                                                              f"{_pw(ss['power_previous'], rep)}." if ss["power_previous"] ==
                                                              ss["power_previous"] else " (the smallest valid n)."),
                 f"Recruit {c['recruited']} for an attrition of {s['attrition']:.0%} (rounded up per arm)."]
        if ss.get("cluster"):
            cl = ss["cluster"]
            lines.append(f"Clusters of {cl['cluster_size']} (ICC {cl['icc']}): design effect {_num(cl['design_effect'])}, "
                         f"{cl['clusters']} clusters = {cl['participants']} participants (approximation).")
        if "power_at_n" in rep:
            lines.append(f"Planned n = {rep['power_at_n']['n']}: power {_pw(rep['power_at_n']['power'], rep)}.")
        if "mde" in rep and "effect" in rep["mde"]:
            lines.append(f"Minimum detectable {rep['effect_label']} at n = {rep['mde']['n']}: {_num(rep['mde']['effect'])}.")
        return "\n".join(lines)

    @staticmethod
    def _eq_setting(rep: dict) -> str:
        s = rep["spec"]
        test, layout = eqv._kind(s["design"])
        what = (f"margins ({s['lower']:g}, {s['upper']:g})" if test == "equiv" else
                f"margin {s['margin']:g}, {eqv.DIRECTIONS[s['direction']]}")
        return (f"{rep['design_label']}: expected difference {s['diff']:g}, {eqv.SD_LABEL[layout]} {s['sd']:g}, {what}, "
                f"alpha = {s['alpha']:g} per one-sided test, target power {s['target']:g}"
                + (f", ratio n2 / n1 = {s['ratio']:g}" if layout == "two" else "") + ".")

    def _eq_summary(self, rep: dict) -> str:
        ss, s = rep["sample_size"], rep["spec"]
        c = ss["counts"]
        lines = [self._eq_setting(rep),
                 f"Minimal analysable n = {ss['min_n']}" + (f" (n1 = {c['n1']}, n2 = {c['n2']}, total {c['total_analyzable']})"
                                                           if c["n2"] else "")
                 + f": power {_pw(ss['power_at_min'], rep)}" + (f"; the previous n = {ss['previous_n']} gives "
                                                              f"{_pw(ss['power_previous'], rep)}." if ss["power_previous"] ==
                                                              ss["power_previous"] else " (the smallest valid n)."),
                 f"Recruit {c['recruited']} for an attrition of {s['attrition']:.0%} (rounded up per arm)."]
        if "power_at_n" in rep:
            lines.append(f"Planned n = {rep['power_at_n']['n']}: power {_pw(rep['power_at_n']['power'], rep)}.")
        return "\n".join(lines)

    def _eq_html(self, rep: dict) -> str:
        ss = rep["sample_size"]
        c = ss["counts"]
        prev = ss["power_previous"]
        rows = [("Minimal analysable n" + (" (first group)" if c["n2"] else " (pairs)" if "paired" in rep["spec"]["design"]
                                           else ""), ss["min_n"]),
                ("Power at that n", _pw(ss['power_at_min'], rep)),
                (f"Power at the previous n = {ss['previous_n']}", _pw(prev, rep)) if prev == prev else
                ("Previous n", "none (this is the smallest valid n)")]
        if c["n2"]:
            rows += [("Second group n2", c["n2"]), ("Total analysable", c["total_analyzable"])]
        rows.append(("Recruit (attrition, rounded up per arm)", c["recruited"]))
        if "power_at_n" in rep:
            pn = rep["power_at_n"]
            rows.append((f"Power at planned n = {pn['n']}", _pw(pn['power'], rep)))
            if pn["counts"].get("n2"):
                rows.append(("Planned second group n2 / total analysable",
                             f"{pn['counts']['n2']} / {pn['counts']['total_analyzable']}"))
            rows.append(("Recruit for the planned n (attrition, per arm)", pn["counts"]["recruited"]))
        if "mde" in rep:
            rows.append(("Minimum detectable effect", "not available: " + rep["mde"]["unavailable"]))
        body = "".join(f"<tr><td>{html.escape(str(a))}</td><td align='right'><b>{html.escape(str(b))}</b></td></tr>"
                       for a, b in rows)
        spec = eqv.MeanEquivSpec(**rep["spec"])
        notes = [self._eq_setting(rep)] + eqv.notes(spec)
        return (f"<h3>{html.escape(rep['design_label'])}</h3><table cellpadding='4'>{body}</table>"
                + "".join(f"<p><i>{html.escape(n)}</i></p>" for n in notes))

    def _html(self, spec: DesignSpec, rep: dict) -> str:
        if rep.get("family") == "mean_equivalence":
            return self._eq_html(rep)
        ss = rep["sample_size"]
        c = ss["counts"]
        prev = ss["power_previous"]
        rows = [("Minimal analysable n" + (" (first group)" if c["n2"] else ""), ss["min_n"]),
                ("Power at that n", _pw(ss['power_at_min'], rep)),
                (f"Power at the previous feasible n = {ss['previous_n']}", _pw(prev, rep)) if prev == prev else
                ("Previous feasible n", "none (this is the smallest valid n for the design)")]
        if c["n2"]:
            rows += [("Second group n2", c["n2"]), ("Total analysable", c["total_analyzable"])]
        rows.append(("Recruit (attrition, rounded up per arm)", c["recruited"]))
        cl = ss.get("cluster")
        if cl:
            rows += [("Design effect 1 + (m - 1) ICC", _num(cl['design_effect'])), ("Clusters", cl["clusters"]),
                     ("Participants", cl["participants"])]
        if "power_at_n" in rep:
            pn = rep["power_at_n"]
            rows.append((f"Power at planned n = {pn['n']}", _pw(pn['power'], rep)))
            pc = pn.get("counts") or {}
            if pc.get("n2"):
                rows.append(("Planned second group n2 / total analysable", f"{pc['n2']} / {pc['total_analyzable']}"))
            if pc:
                rows.append(("Recruit for the planned n (attrition, per arm)", pc["recruited"]))
            if pn.get("cluster"):
                rows.append(("Clusters for the planned n", f"{pn['cluster']['clusters']} = {pn['cluster']['participants']} "
                                                            "participants"))
        if "mde" in rep:
            label = f"Minimum detectable {rep['effect_label']} at n = {rep['mde']['n']}"
            rows.append((label, _num(rep['mde']['effect']) if "effect" in rep["mde"]
                         else "not available: " + rep["mde"]["unavailable"]))
        # rows hold plain text; escaped exactly once, here (ATA-X14-F03: a pre-escaped label was escaped again and the
        # user saw "Cohen&#x27;s d")
        body = "".join(f"<tr><td>{html.escape(str(a))}</td><td align='right'><b>{html.escape(str(b))}</b></td></tr>"
                       for a, b in rows)
        notes = ["Power is for the declared model only: " + html.escape(HELP[spec.design])]
        if cl:
            notes.append(html.escape(cl["note"]))
        if spec.design in ("one_prop", "two_prop", "correlation"):
            notes.append("This design uses a normal approximation, not an exact test.")
        if spec.design in ("one_prop", "two_prop") and "mde" in rep:
            notes.append("Minimum detectable proportion: the alternative proportion closest to the comparison proportion, "
                         "in the direction entered, reaching the target power; offered only where every group expects at "
                         "least 5 events and 5 non-events at the null and at the alternative (eligibility heuristic).")
        extra = self._prop_counts_html(rep) if spec.design in ("one_prop", "two_prop") else ""
        return (f"<h3>{html.escape(rep['design_label'])}</h3><table cellpadding='4'>{body}</table>" + extra
                + "".join(f"<p><i>{n}</i></p>" for n in notes))

    @staticmethod
    def _prop_counts_html(rep: dict) -> str:
        """Owner decision 5 / REQ-12: the actual expected counts behind the eligibility heuristic, a warning outside it,
        the directional convention and the selected calibration statement (not a guarantee)."""
        dom = rep.get("prop_domain") or {}
        parts = []
        blocks = [("At the minimal n", dom.get("min_n")), ("At the planned n", dom.get("planned"))]
        m = rep.get("mde") or {}
        if m.get("expected_counts"):
            blocks.append(("At the minimum detectable proportion" + ("" if "effect" in m else " (refused)"),
                           {"n": m["n"], "expected_counts": m["expected_counts"], "warning": ""}))
        for title, b in blocks:
            if not b:
                continue
            rows = "".join(f"<tr><td>{html.escape(c['group'])}</td><td>{html.escape(c['hypothesis'])}</td>"
                           f"<td align='right'>{_num(c['proportion'], 'probability')}</td><td align='right'>{c['n']}</td>"
                           f"<td align='right'>{_num(c['events'], refs=(5,))}</td><td align='right'>{_num(c['non_events'], refs=(5,))}</td></tr>"
                           for c in b["expected_counts"])
            parts.append(f"<p><b>Expected counts {html.escape(title.lower())} (n = {b['n']})</b></p><table cellpadding='3'>"
                         "<tr><th>Group</th><th>Hypothesis</th><th>Proportion</th><th>n</th><th>Expected events</th>"
                         f"<th>Expected non-events</th></tr>{rows}</table>")
            if b.get("warning"):
                parts.append(f"<p style='color:#c0392b'><b>Warning:</b> {html.escape(b['warning'])}.</p>")
        for key in ("direction_note", "calibration_note"):
            if dom.get(key):
                parts.append(f"<p><i>{html.escape(dom[key])}</i></p>")
        return "".join(parts)

    def _lesson_request(self):
        """Teaching Studio 2.0: the lesson of the design shown (a prospective plan, not a stored result)."""
        spec = (self.last or {}).get("spec") or {}
        d = spec.get("design")
        if not d:
            return None
        return LessonRequest("Research Design", None, [f"power:{d}"], title=f"Research design: {d}", mode="surface")

    def _copy(self) -> None:
        QApplication.clipboard().setText(self.summary_text())

    def _show_code(self) -> None:
        if not self.last:
            return
        from .eda import CodeDialog

        from ...export.code_views import design_views

        self.code_dialog = CodeDialog(None, self, title="Research design", script=self.last["r_code"],
                                      header="Base R script reproducing this calculation and its integer rounding",
                                      views=design_views(self.last), design=self.last)
        self.code_dialog.mode.setCurrentIndex(self.code_dialog.mode.findData("design"))   # B-06: the design view
        self.code_dialog.exec()
