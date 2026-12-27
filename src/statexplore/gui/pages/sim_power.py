"""Simulation Power workspace (v1.6.0 workstream H; P01-P06): model-refitting power simulation with Monte Carlo
uncertainty, power curves, recruitment and reliability / agreement / factor-analysis planning.

Every simulation runs in the background (dedicated R worker(s), at most 2) with progress and cancellation; the GUI never
blocks. Numbers come from design.simulate / design.planning and reach the screen only through core.numfmt. Typed
refusals are shown with id, reason and alternative; nothing is silently simplified."""
from __future__ import annotations

import html
import threading
import uuid
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit,
    QProgressBar, QPushButton, QSpinBox, QSplitter, QTabWidget, QTextBrowser, QVBoxLayout, QWidget,
)

from ...core.refusals import Refused
from ...design import planning as PL
from ...design import simulate as S
from ..state import AppState
from ..widgets.layout import section_scroll


def _n(v: Any, kind: str = "estimate") -> str:
    from ...core import numfmt

    if v is None:
        return "–"
    return numfmt.raw(v) if numfmt.show_exact() else numfmt.fmt_num(v, kind=kind)


def _pr(v: Any) -> str:
    return _n(v, "probability")


def _floats(text: str, name: str) -> tuple[float, ...]:
    t = text.replace(";", ",").strip()
    if not t:
        return ()
    try:
        return tuple(float(x) for x in t.split(",") if x.strip())
    except ValueError:
        raise S.SimInputError(f"{name}: write numbers separated by commas") from None


def _ints(text: str, name: str) -> tuple[int, ...]:
    vals = _floats(text, name)
    if any(v != int(v) for v in vals):
        raise S.SimInputError(f"{name}: whole numbers only")
    return tuple(int(v) for v in vals)


class _Signals(QObject):
    progress = Signal(object)


class PowerCurveMC(QWidget):
    """Power against the grid value with the Monte Carlo interval of every point and the target line (QPainter)."""

    def __init__(self) -> None:
        super().__init__()
        self.points: list[dict[str, Any]] = []
        self.target = 0.8
        self.mark = None
        self.setMinimumHeight(200)
        self.setAccessibleName("Power curve with Monte Carlo intervals")

    def set_data(self, points, target, mark) -> None:
        self.points, self.target, self.mark = list(points), target, mark
        self.setAccessibleDescription(f"Target power {target}. " + "; ".join(
            f"{q['n']}: {q['power']:.3f}" for q in self.points if q.get("power") is not None) if self.points
            else "No curve yet")
        self.update()

    def paintEvent(self, _e) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(48, 12, max(10, self.width() - 64), max(10, self.height() - 44))
        p.setPen(QPen(QColor("#888"), 1))
        p.drawRect(r)
        pts = [q for q in self.points if q.get("power") is not None]
        if not pts:
            p.setPen(QColor("#444"))
            p.drawText(r, Qt.AlignCenter, "Run a power curve to see power with its Monte Carlo intervals")
            return
        xs = [q["n"] for q in pts]
        x0, x1 = min(xs), max(xs)
        sx = lambda n: r.left() + ((n - x0) / max(1, x1 - x0) if x1 > x0 else 0.5) * r.width()  # noqa: E731
        sy = lambda v: r.bottom() - v * r.height()  # noqa: E731
        p.setPen(QPen(QColor("#c0392b"), 1, Qt.DashLine))
        p.drawLine(QPointF(r.left(), sy(self.target)), QPointF(r.right(), sy(self.target)))
        p.setPen(QPen(QColor("#1f4e79"), 2))
        prev = None
        for q in pts:
            pt = QPointF(sx(q["n"]), sy(q["power"]))
            if prev is not None:
                p.drawLine(prev, pt)
            prev = pt
        for q in pts:
            x = sx(q["n"])
            if q.get("low") is not None:
                p.setPen(QPen(QColor("#1f4e79"), 1))
                p.drawLine(QPointF(x, sy(q["low"])), QPointF(x, sy(q["high"])))
                p.drawLine(QPointF(x - 4, sy(q["low"])), QPointF(x + 4, sy(q["low"])))
                p.drawLine(QPointF(x - 4, sy(q["high"])), QPointF(x + 4, sy(q["high"])))
            p.setBrush(QColor("#1f4e79") if q.get("final") else QColor("#ffffff"))
            p.drawEllipse(QPointF(x, sy(q["power"])), 3.5, 3.5)
        p.setPen(QPen(QColor("#444"), 1))
        for v in (0.0, 0.5, 1.0):
            p.drawText(QPointF(8, sy(v) + 4), f"{v:.1f}")
        p.drawText(QPointF(r.left(), self.height() - 6), f"units per arm {x0} … {x1}   (bars: MC interval; dashed: target)")


class SimPowerPage(QWidget):
    def __init__(self, state: AppState):
        super().__init__()
        self.state = state
        self.running: dict[str, Any] | None = None
        self.last: dict[str, Any] | None = None
        self.signals = _Signals()
        self.signals.progress.connect(self._on_progress)
        root = QVBoxLayout(self)
        head = QLabel("<b>Simulation power</b> — power of the analysis you will actually run, estimated by refitting it "
                      "to simulated datasets of your declared design (Monte Carlo, with uncertainty). Planning only: no "
                      "data are used and no observed (post hoc) power is computed.")
        head.setWordWrap(True)
        root.addWidget(head)
        split = QSplitter(Qt.Horizontal)
        root.addWidget(split, 1)
        self.tabs = QTabWidget()
        self.tabs.addTab(section_scroll(self._refit_form(), 300), "Refitted power")
        self.tabs.addTab(section_scroll(self._plan_form(), 300), "Planning")
        self.tabs.addTab(section_scroll(self._recruit_form(), 300), "Recruitment")
        split.addWidget(self.tabs)
        right = QWidget()
        rv = QVBoxLayout(right)
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.status = QLabel("Ready.")
        self.status.setWordWrap(True)
        self.refusal = QLabel("")
        self.refusal.setObjectName("hint")
        self.refusal.setWordWrap(True)
        self.refusal.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.refusal.setVisible(False)
        self.out = QTextBrowser()
        self.curve = PowerCurveMC()
        rv.addWidget(self.progress)
        rv.addWidget(self.status)
        rv.addWidget(self.refusal)
        rv.addWidget(self.out, 2)
        rv.addWidget(self.curve, 1)
        split.addWidget(right)
        split.setSizes([440, 560])
        self._sync()

    # ------------------------------------------------------------------------------------------------ forms
    @staticmethod
    def _d(lo, hi, val, dec=3, step=0.1) -> QDoubleSpinBox:
        w = QDoubleSpinBox()
        w.setRange(lo, hi)
        w.setDecimals(dec)
        w.setSingleStep(step)
        w.setValue(val)
        return w

    @staticmethod
    def _i(lo, hi, val) -> QSpinBox:
        w = QSpinBox()
        w.setRange(lo, hi)
        w.setValue(val)
        return w

    def _refit_form(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        g = QGroupBox("Design (data-generating process)")
        f = QFormLayout(g)
        self.structure = QComboBox()
        for k, t in (("two_level", "Two-level: clusters / participants"), ("three_level", "Three-level: sites > clusters"),
                     ("crossed", "Crossed: subjects x items")):
            self.structure.addItem(t, k)
        self.family = QComboBox()
        for k, t in (("gaussian", "Continuous (Gaussian)"), ("binomial", "Binary (logit)"), ("poisson", "Count (Poisson)"),
                     ("nb2", "Count (negative binomial NB2)"), ("ordinal", "Ordinal (cumulative logit)")):
            self.family.addItem(t, k)
        self.arm0, self.arm1 = self._i(1, 10000, 10), self._i(1, 10000, 10)
        self.sizes = QLineEdit("5")
        self.times = QLineEdit("")
        self.times.setPlaceholderText("e.g. 0, 1, 2, 3 (empty: no time)")
        self.sites, self.cps, self.assign = self._i(2, 10000, 8), self._i(1, 10000, 3), QComboBox()
        self.assign.addItem("sites (level 3)", 3)
        self.assign.addItem("clusters (level 2)", 2)
        self.items, self.sd_item = self._i(2, 10000, 8), self._d(0, 100, 0.4)
        self.b0, self.btrt = self._d(-50, 50, 0.0), self._d(-50, 50, 0.5)
        self.btime, self.btt = self._d(-50, 50, 0.0), self._d(-50, 50, 0.0)
        self.sd_int, self.sd_slope, self.corr = self._d(0.001, 100, 0.5), self._d(0, 100, 0.0), self._d(-0.99, 0.99, 0.0)
        self.sigma, self.rho = self._d(0.001, 1e4, 1.0), self._d(-0.99, 0.99, 0.0)
        self.sd3 = self._d(0, 100, 0.4)
        self.theta = self._d(0.01, 1e5, 2.0)
        self.thr = QLineEdit("-1, 0, 1")
        self.expo = QCheckBox("Exposure offset, U(lo, hi):")
        self.ex_lo, self.ex_hi = self._d(0.001, 1e5, 0.5), self._d(0.001, 1e5, 2.0)
        self.dropout, self.intermittent = self._d(0, 0.95, 0.0, step=0.01), self._d(0, 0.95, 0.0, step=0.01)
        self.mar = QCheckBox("MAR dropout: logit h = a + b y(t-1)")
        self.mar_a, self.mar_b = self._d(-20, 20, -2.5), self._d(-20, 20, 0.5)
        for box, name in ((self.ex_lo, "Exposure offset: lowest"), (self.ex_hi, "Exposure offset: highest"),
                          (self.mar_a, "MAR dropout: a"), (self.mar_b, "MAR dropout: b")):
            box.setAccessibleName(name)
        ex = QHBoxLayout(); ex.addWidget(self.expo); ex.addWidget(self.ex_lo); ex.addWidget(self.ex_hi)
        mr = QHBoxLayout(); mr.addWidget(self.mar); mr.addWidget(self.mar_a); mr.addWidget(self.mar_b)
        for lab, wd in (("Structure", self.structure), ("Outcome", self.family), ("Control units", self.arm0),
                        ("Treatment units", self.arm1), ("Cluster sizes (cycled)", self.sizes),
                        ("Time schedule", self.times), ("Sites", self.sites), ("Clusters per site", self.cps),
                        ("Treatment assigned to", self.assign), ("Items (crossed)", self.items),
                        ("Item SD", self.sd_item), ("Intercept", self.b0), ("Treatment effect", self.btrt),
                        ("Time effect", self.btime), ("Treatment x time", self.btt),
                        ("Random intercept SD", self.sd_int), ("Random slope SD", self.sd_slope),
                        ("Intercept-slope correlation", self.corr), ("Residual SD", self.sigma),
                        ("Residual AR(1)", self.rho), ("Site SD", self.sd3), ("NB2 theta", self.theta),
                        ("Ordinal thresholds", self.thr)):
            f.addRow(lab, wd)
        f.addRow(ex)
        f.addRow("Dropout hazard (MCAR)", self.dropout)
        f.addRow(mr)
        f.addRow("Intermittent missing (MCAR)", self.intermittent)
        v.addWidget(g)
        g2 = QGroupBox("Planned analysis (fitted to every replicate)")
        f2 = QFormLayout(g2)
        self.engine = QComboBox()
        for k, t in (("structured", "Mixed model, refitted (variances estimated)"), ("gee", "GEE (inherited route)"),
                     ("known_cov", "Known-covariance GLS z test (control; labelled)")):
            self.engine.addItem(t, k)
        self.a_slope = QCheckBox("Random time slope in the model")
        self.method = QComboBox(); self.method.addItems(["REML", "ML"])
        self.inference = QComboBox()
        for k, t in (("satterthwaite", "t, Satterthwaite df"), ("kenward_roger", "t, Kenward-Roger df"), ("z", "Wald z")):
            self.inference.addItem(t, k)
        self.approx = QComboBox(); self.approx.addItems(["laplace", "aghq"])
        self.target = QComboBox()
        self.target.addItem("Treatment", ("trt",)); self.target.addItem("Treatment x time", ("time", "trt"))
        self.alpha = self._d(0.0001, 0.5, 0.05, 4, 0.01)
        self.true_var = QCheckBox("Use the true variances in the test")
        self.deff = QCheckBox("Substitute a design effect for the model")
        for lab, wd in (("Analysis", self.engine), ("", self.a_slope), ("Estimation", self.method),
                        ("Test", self.inference), ("GLMM approximation", self.approx), ("Tested term", self.target),
                        ("Alpha (two-sided)", self.alpha), ("", self.true_var), ("", self.deff)):
            f2.addRow(lab, wd)
        v.addWidget(g2)
        g3 = QGroupBox("Monte Carlo")
        f3 = QFormLayout(g3)
        self.mode = QComboBox()
        self.mode.addItem("Adaptive: stop on precision", "adaptive"); self.mode.addItem("Fixed number", "fixed")
        self.reps, self.batch = self._i(1, S.MAX_REPLICATES, 1000), self._i(1, 10000, 200)
        self.minr, self.maxr = self._i(1, S.MAX_REPLICATES, 400), self._i(1, S.MAX_REPLICATES, 5000)
        self.hw = self._d(0.001, 0.5, 0.02, 3, 0.005)
        self.seed = self._i(1, 2 ** 31 - 1, 20261215)
        self.workers = self._i(1, 2, 1)
        self.stop_power = QCheckBox("Stop when power reaches the target")
        for lab, wd in (("Mode", self.mode), ("Replicates (fixed)", self.reps), ("Batch", self.batch),
                        ("Minimum", self.minr), ("Maximum", self.maxr), ("Wilson half-width", self.hw),
                        ("Seed", self.seed), ("R processes (max 2)", self.workers), ("", self.stop_power)):
            f3.addRow(lab, wd)
        v.addWidget(g3)
        g4 = QGroupBox("Power curve / sample-size search")
        f4 = QFormLayout(g4)
        self.grid = QLineEdit("6, 8, 10, 12")
        self.ratio = self._d(0.1, 10, 1.0, 3)
        self.ptarget = self._d(0.5, 0.99, 0.8, 2, 0.05)
        f4.addRow("Units per arm (grid)", self.grid)
        f4.addRow("Allocation ratio (treatment / control)", self.ratio)
        f4.addRow("Target power", self.ptarget)
        v.addWidget(g4)
        row = QHBoxLayout()
        self.run_btn = QPushButton("Run simulation")
        self.curve_btn = QPushButton("Run power curve")
        self.cancel_btn = QPushButton("Cancel")
        self.code_btn = QPushButton("Your analysis in R")
        self.run_btn.clicked.connect(self.run_sim)
        self.curve_btn.clicked.connect(self.run_curve)
        self.cancel_btn.clicked.connect(self.cancel)
        self.code_btn.clicked.connect(self.show_code)
        self.plot_btn = QPushButton("Curve plot code")
        self.plot_btn.setToolTip("Visualization Studio renderer replay (ggplot2) of the stored curve and its data table")
        self.plot_btn.clicked.connect(self.show_plot_code)
        for b in (self.run_btn, self.curve_btn, self.cancel_btn, self.code_btn, self.plot_btn):
            row.addWidget(b)
        v.addLayout(row)
        # v1.6.0 (J): on request, a finished curve becomes a project result (Studio, Reports); not stored otherwise
        row2 = QHBoxLayout()
        self.store_btn = QPushButton("Store curve in project")
        self.store_btn.setToolTip("Keep the last power curve as a result of the open project (drawn in the Visualization "
                                  "Studio from the stored points, exported in Reports); nothing is re-simulated")
        self.store_btn.clicked.connect(self.store_curve)
        row2.addWidget(self.store_btn)
        row2.addStretch(1)
        v.addLayout(row2)
        v.addStretch(1)
        return w

    def _plan_form(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        g = QGroupBox("ICC precision / power (P04)")
        f = QFormLayout(g)
        self.icc_type, self.icc_atype = QComboBox(), QComboBox()
        for k, t in (("ICC1", "ICC(1) one-way"), ("ICC_C1", "ICC(C,1) consistency"), ("ICC_A1", "ICC(A,1) agreement")):
            self.icc_type.addItem(t, k); self.icc_atype.addItem(t, k)
        self.icc_rho, self.icc_k, self.icc_w = self._d(0, 0.999, 0.7), self._i(2, 100, 3), self._d(0.001, 1.99, 0.2)
        self.icc_rho0, self.icc_rho1, self.icc_target = self._d(0, 0.99, 0.6), self._d(0.01, 0.999, 0.8), self._d(0.5, 0.99, 0.8, 2)
        for lab, wd in (("Planning ICC type", self.icc_type), ("Analysis ICC type", self.icc_atype),
                        ("Expected ICC", self.icc_rho), ("Raters / measurements k", self.icc_k),
                        ("Desired CI width", self.icc_w), ("Null ICC (rho0)", self.icc_rho0),
                        ("Alternative ICC (rho1)", self.icc_rho1), ("Target power", self.icc_target)):
            f.addRow(lab, wd)
        b1, b2 = QPushButton("n for CI width"), QPushButton("n for power")
        b1.clicked.connect(lambda: self._plan("icc_width")); b2.clicked.connect(lambda: self._plan("icc_power"))
        hb = QHBoxLayout(); hb.addWidget(b1); hb.addWidget(b2); f.addRow(hb)
        v.addWidget(g)
        g = QGroupBox("Cronbach's alpha precision (P04)")
        f = QFormLayout(g)
        self.al_a, self.al_k, self.al_w = self._d(0, 0.999, 0.8), self._i(2, 500, 10), self._d(0.001, 1.99, 0.1)
        f.addRow("Expected alpha", self.al_a); f.addRow("Items k", self.al_k); f.addRow("Desired CI width", self.al_w)
        b = QPushButton("n for CI width"); b.clicked.connect(lambda: self._plan("alpha")); f.addRow(b)
        v.addWidget(g)
        g = QGroupBox("Cohen's kappa precision (P04)")
        f = QFormLayout(g)
        self.ka_pi, self.ka_k, self.ka_n = self._d(0.001, 0.999, 0.3), self._d(-0.99, 0.999, 0.6), self._i(2, 100000, 50)
        f.addRow("Prevalence", self.ka_pi); f.addRow("Expected kappa", self.ka_k); f.addRow("Subjects n", self.ka_n)
        b = QPushButton("Expected CI width"); b.clicked.connect(lambda: self._plan("kappa")); f.addRow(b)
        v.addWidget(g)
        g = QGroupBox("Bland-Altman limits of agreement precision (P04)")
        f = QFormLayout(g)
        self.ba_sd, self.ba_w = self._d(0.001, 1e6, 1.0), self._d(0.001, 1e6, 0.8)
        f.addRow("SD of the differences", self.ba_sd); f.addRow("Desired CI width of a limit", self.ba_w)
        b = QPushButton("n for CI width"); b.clicked.connect(lambda: self._plan("loa")); f.addRow(b)
        v.addWidget(g)
        g = QGroupBox("Factor-analysis sample size by simulated recovery (P05)")
        f = QFormLayout(g)
        self.fa_L = QLineEdit("0.7,0; 0.7,0; 0.7,0; 0.7,0; 0,0.7; 0,0.7; 0,0.7; 0,0.7")
        self.fa_phi = QLineEdit("1,0.3; 0.3,1")
        self.fa_n = self._i(5, 100000, 200)
        self.fa_thr = QLineEdit("")
        self.fa_fm = QComboBox(); self.fa_fm.addItems(["ml", "minres", "pa"])
        self.fa_rot = QComboBox(); self.fa_rot.addItems(["oblimin", "varimax", "none"])
        self.fa_ratio = QCheckBox("Use a respondents-per-item rule instead")
        for lab, wd in (("Loadings (rows ';')", self.fa_L), ("Factor correlations", self.fa_phi), ("n", self.fa_n),
                        ("Category thresholds", self.fa_thr), ("Extraction", self.fa_fm), ("Rotation", self.fa_rot),
                        ("", self.fa_ratio)):
            f.addRow(lab, wd)
        b = QPushButton("Run recovery simulation"); b.clicked.connect(self.run_factor); f.addRow(b)
        self.fa_btn = b
        v.addWidget(g)
        v.addStretch(1)
        return w

    def _recruit_form(self) -> QWidget:
        w = QWidget()
        f = QFormLayout(w)
        self.rc_arms = QLineEdit("30, 45")
        self.rc_att = QLineEdit("0.2")
        self.rc_cap = self._i(1, 100000, 8)
        self.rc_max = QLineEdit("")
        self.rc_max.setPlaceholderText("optional: maximum clusters per arm, e.g. 5, 7")
        f.addRow("Analysable per arm", self.rc_arms)
        f.addRow("Attrition (decimal)", self.rc_att)
        f.addRow("Cluster capacity", self.rc_cap)
        f.addRow("Maximum clusters per arm", self.rc_max)
        b = QPushButton("Plan recruitment"); b.clicked.connect(lambda: self._plan("recruit"))
        f.addRow(b)
        return w

    # ------------------------------------------------------------------------------------------------ spec
    def spec(self) -> S.SimSpec:
        fam = self.family.currentData()
        st = self.structure.currentData()
        times = _floats(self.times.text(), "Time schedule")
        sd_s = self.sd_slope.value()
        if sd_s > 0:
            c = self.corr.value() * self.sd_int.value() * sd_s
            G = ((self.sd_int.value() ** 2, c), (c, sd_s ** 2))
        else:
            G = ((self.sd_int.value() ** 2,),)
        att: dict[str, float] = {}
        if self.dropout.value():
            att["dropout"] = self.dropout.value()
        if self.intermittent.value():
            att["intermittent"] = self.intermittent.value()
        if self.mar.isChecked():
            att.update(mar_a=self.mar_a.value(), mar_b=self.mar_b.value())
        units = (self.arm0.value(), self.arm1.value())
        kw: dict[str, Any] = dict(structure=st, family=fam, arms=units, sizes=_ints(self.sizes.text(), "Cluster sizes") or (5,),
                                  times=times, G=G, beta={"intercept": self.b0.value(), "trt": self.btrt.value(),
                                                          "time": self.btime.value(), "trt_time": self.btt.value()},
                                  sigma=self.sigma.value(), rho=self.rho.value() if fam == "gaussian" else 0.0,
                                  attrition=att)
        if st == "three_level":
            kw.update(sites=self.sites.value(), clusters_per_site=self.cps.value(), assign_level=self.assign.currentData(),
                      sd3=self.sd3.value())
        if st == "crossed":
            kw.update(items=self.items.value(), sd_item=self.sd_item.value())
        if fam == "nb2":
            kw["theta"] = self.theta.value()
        if fam == "ordinal":
            kw["thresholds"] = _floats(self.thr.text(), "Thresholds")
        if fam in ("poisson", "nb2") and self.expo.isChecked():
            kw["exposure"] = (self.ex_lo.value(), self.ex_hi.value())
        g = S.DGP(**kw)
        tgt = self.target.currentData()
        fixed = [("trt",)]
        if times:
            fixed = [("trt",), ("time",), ("time", "trt")]
        eng = self.engine.currentData()
        rnd: list[dict[str, Any]] = []
        crossed: tuple = ()
        if st == "two_level":
            rnd = [{"group": ["cluster"], "slopes": ["time"] if self.a_slope.isChecked() and times else []}]
        elif st == "three_level":
            rnd = [{"group": ["site", "cluster"], "nested": True}]
        else:
            rnd = [{"group": ["subject"]}, {"group": ["item"]}]
            crossed = (("subject", "item"),)
        a = S.Analysis(engine=eng, fixed=tuple(fixed), random=tuple(rnd), crossed=crossed,
                       method=self.method.currentText(), inference=self.inference.currentData(),
                       approximation=self.approx.currentText(), offset=g.exposure is not None, target=tgt,
                       alpha=self.alpha.value(), true_variance=self.true_var.isChecked() or eng == "known_cov",
                       design_effect=self.deff.isChecked())
        return S.SimSpec(g, a)

    def settings(self) -> S.MCSettings:
        return S.MCSettings(mode=self.mode.currentData(), replicates=self.reps.value(), batch=self.batch.value(),
                            min_reps=self.minr.value(), max_reps=self.maxr.value(), half_width=self.hw.value(),
                            seed=self.seed.value(), workers=self.workers.value(),
                            stop_when_power=self.ptarget.value() if self.stop_power.isChecked() else None)

    # ------------------------------------------------------------------------------------------------ actions
    def _show_refusal(self, e: Exception) -> None:
        if isinstance(e, Refused):
            txt = f"Refused [{e.rid}]: {e.reason}" + (f" ({e.detail})" if e.detail else "") + \
                  f"\nSupported alternative: {e.alternative}"
        else:
            txt = f"Not run: {e}"
        self.refusal.setText(txt)
        self.refusal.setVisible(True)
        self.status.setText("Not run (see the reason above).")

    def _start(self, what: str, job) -> None:
        if self.running is not None:
            return
        self.refusal.setVisible(False)
        cancel = threading.Event()
        token = uuid.uuid4().hex
        self.running = {"cancel": cancel, "what": what, "token": token}
        self.progress.setValue(0)
        self.status.setText("Running in the background (dedicated R worker)…")
        self._sync()

        def done(res, token=token):
            if self.running is None or self.running["token"] != token:
                return
            self.running = None
            self._sync()
            self._show(what, res)

        def failed(msg, token=token):
            if self.running is None or self.running["token"] != token:
                return
            self.running = None
            self._sync()
            self.refusal.setText(f"The run failed: {msg}")
            self.refusal.setVisible(True)
            self.status.setText("Failed.")

        sig = self.signals
        self.state.run_io(lambda: job(cancel, lambda d: sig.progress.emit(d)), done, failed)

    def _workdir(self) -> Path:
        return Path(self.state._workdir) / "simpower" / uuid.uuid4().hex[:12]

    def run_sim(self) -> None:
        try:
            spec, s = self.spec(), self.settings()
            S.validate(spec, s)
        except (Refused, S.SimInputError) as e:
            self._show_refusal(e)
            return
        wd = self._workdir()
        self._start("sim", lambda cancel, prog: S.run(spec, wd, s, cancel=cancel, progress=prog,
                                                      journal=wd / "journal.csv"))

    def run_curve(self) -> None:
        try:
            spec, s = self.spec(), self.settings()
            S.validate(spec, s)
            grid = sorted(set(_ints(self.grid.text(), "Grid")))
            if not grid:
                raise S.SimInputError("Enter at least one grid value.")
        except (Refused, S.SimInputError) as e:
            self._show_refusal(e)
            return
        wd = self._workdir()
        ratio, target = self.ratio.value(), self.ptarget.value()
        self._curve_req = {"spec": spec.to_dict(), "settings": dict(s.__dict__), "grid": grid, "ratio": ratio}
        self._start("curve", lambda cancel, prog: S.curve(spec, grid, wd, s, ratio=ratio, target=target, cancel=cancel,
                                                          progress=prog))

    def run_factor(self) -> None:
        try:
            L = tuple(_floats(r, "Loadings") for r in self.fa_L.text().split(";") if r.strip())
            phi = tuple(_floats(r, "Factor correlations") for r in self.fa_phi.text().split(";") if r.strip())
            d = PL.FactorDesign(loadings=L, phi=phi, n=self.fa_n.value(), thresholds=_floats(self.fa_thr.text(), "Thresholds"),
                                fm=self.fa_fm.currentText(), rotate=self.fa_rot.currentText(),
                                per_item_rule=10.0 if self.fa_ratio.isChecked() else None)
            PL.factor_validate(d)
            s = self.settings()
            PL._sim_validate_settings(s)
        except (Refused, S.SimInputError) as e:
            self._show_refusal(e)
            return
        self._start("factor", lambda cancel, prog: PL.factor_run(d, s, cancel=cancel, progress=prog))

    def cancel(self) -> None:
        if self.running is not None:
            self.running["cancel"].set()
            self.status.setText("Cancelling: the R worker(s) are stopped at once; completed replicates are kept as a "
                                "PARTIAL result (not final).")

    def _on_progress(self, d: dict) -> None:
        if self.running is None:
            return
        tot = d.get("max_replicates") or 1
        self.progress.setValue(int(100 * d.get("done", 0) / tot))
        pre = f"n = {d['n']}: " if "n" in d else ""
        self.status.setText(f"{pre}{d.get('done')} replicates; estimate {_pr(d.get('estimate'))}, Wilson half-width "
                            f"{_pr(d.get('half_width'))}; about {_n(d.get('seconds_per_replicate'))} s per replicate, at "
                            f"most {_n(d.get('max_remaining_s'))} s more.")

    def _plan(self, what: str) -> None:
        self.refusal.setVisible(False)
        try:
            if what == "icc_width":
                r = PL.icc_n_for_width(self.icc_rho.value(), self.icc_k.value(), self.icc_w.value(),
                                       icc_type=self.icc_type.currentData(), analysis_type=self.icc_atype.currentData())
                body = (f"<p>Smallest n with expected exact-F CI width ≤ {_n(self.icc_w.value())}: <b>{r['n']}</b> "
                        f"(expected width {_n(r.get('expected_width'))}). Bonett (2002) approximation: n = "
                        f"{r['bonett']['n']}.</p>")
            elif what == "icc_power":
                r = PL.icc_n_for_power(self.icc_rho0.value(), self.icc_rho1.value(), self.icc_k.value(),
                                       self.icc_target.value(), icc_type=self.icc_type.currentData(),
                                       analysis_type=self.icc_atype.currentData())
                body = (f"<p>Walter, Eliasziw & Donner (1998) exact F power: smallest n = <b>{r['n']}</b> (power "
                        f"{_pr(r.get('power'))}; at n − 1: {_pr(r.get('power_previous'))}).</p>")
            elif what == "alpha":
                r = PL.alpha_n_for_width(self.al_a.value(), self.al_k.value(), self.al_w.value())
                body = (f"<p>Smallest n with expected Feldt CI width ≤ {_n(self.al_w.value())}: <b>{r['n']}</b> (expected "
                        f"width {_n(r.get('expected_width'))}). Bonett (2002) approximation: n = {r['bonett']['n']}.</p>")
            elif what == "kappa":
                r = PL.kappa_precision(self.ka_pi.value(), self.ka_k.value(), self.ka_n.value())
                body = (f"<p>Expected FCE Wald CI width of kappa at n = {self.ka_n.value()}: <b>{_n(r['expected_width'])}</b> "
                        f"(MCSE {_n(r['mcse'])}; {r['sims']} simulations, seed {r['seed']}; undefined kappa in "
                        f"{r['undefined']} samples, excluded and counted).</p>")
            elif what == "loa":
                r = PL.loa_n_for_width(self.ba_w.value(), self.ba_sd.value())
                body = (f"<p>Smallest n whose expected exact (noncentral-t) CI width of a limit of agreement ≤ "
                        f"{_n(self.ba_w.value())}: <b>{r['n']}</b> (expected width {_n(r.get('expected_width'))}).</p>")
            else:
                arms = list(_ints(self.rc_arms.text(), "Analysable per arm"))
                mx = list(_ints(self.rc_max.text(), "Maximum clusters")) or None
                r = PL.recruitment_plan(arms, float(self.rc_att.text()), self.rc_cap.value(), mx)
                rows = "".join(f"<tr><td>{x['arm']}</td><td>{x['analysable']}</td><td>{x['recruited']}</td>"
                               f"<td>{x['clusters']}</td><td>{x['planned_capacity']}</td></tr>" for x in r["arms"])
                body = ("<table border=1 cellspacing=0 cellpadding=3><tr><th>Arm</th><th>Analysable</th><th>Recruited</th>"
                        f"<th>Clusters</th><th>Planned capacity</th></tr>{rows}</table><p>{html.escape(r['rule'])}.</p>")
        except (Refused, S.SimInputError, ValueError) as e:
            self._show_refusal(e)
            return
        self.last = {"what": what, "result": r}
        self.out.setHtml(body)
        self.status.setText("Done (closed form / planning calculation).")
        self._sync()

    # ------------------------------------------------------------------------------------------------ output
    def _show(self, what: str, res: Any) -> None:
        self.last = {"what": what, "result": res}
        if what == "sim":
            self.out.setHtml(self.sim_html(res))
            self.status.setText(f"{res.status.upper()}: {res.info.get('stop_reason')}.")
        elif what == "curve":
            self.out.setHtml(self.curve_html(res))
            self.curve.set_data(res["points"], res["search"]["target"], res["search"]["n"])
            self.status.setText("Power curve done." if all(p["final"] for p in res["points"]) else
                                "Power curve PARTIAL (cancelled): not final.")
        else:
            self.out.setHtml(self.factor_html(res))
            self.status.setText(f"{res['status'].upper()}.")
        self.progress.setValue(100 if (getattr(res, "final", None) or (isinstance(res, dict) and res.get("final"))) else
                               self.progress.value())

    @staticmethod
    def _flags_html(flags) -> str:
        return "".join(f"<p><b>[{html.escape(f['id'])}]</b> {html.escape(f.get('reason', ''))}: "
                       f"{html.escape(str(f.get('detail', '')))}</p>" for f in flags)

    def sim_html(self, r: S.SimResult) -> str:
        sm = r.summary
        iu, ic = sm.get("interval_unconditional") or {}, sm.get("interval_conditional") or {}
        null = (r.spec["dgp"]["beta"].get({"trt": "trt", "time*trt": "trt_time"}.get("*".join(r.spec["analysis"]["target"]),
                                                                                 "trt")) == 0)
        what = "Type I error (null DGP: tested effect = 0)" if null else "Power"
        fails = ", ".join(f"{k}: {v}" for k, v in sm["failures_by_reason"].items()) or "none"
        head = "" if r.final else "<p style='color:#a00'><b>PARTIAL result — not final.</b></p>"
        return (head + f"<h3>{what}: {_pr(sm['power_unconditional'])}</h3>"
                f"<p>{_n(iu.get('low') if iu else None, 'probability')} to {_pr(iu.get('high') if iu else None)} "
                f"({html.escape(iu.get('method', ''))}; {html.escape(iu.get('label', ''))}); MCSE {_pr(sm['mcse_unconditional'])}."
                f"<br>Unconditional = {html.escape(sm['labels']['power_unconditional'])}.</p>"
                f"<p>Conditional on a valid fit: {_pr(sm['power_conditional'])} ({_pr(ic.get('low'))} to "
                f"{_pr(ic.get('high'))}) = {html.escape(sm['labels']['power_conditional'])}.</p>"
                "<table border=1 cellspacing=0 cellpadding=3>"
                f"<tr><td>Attempts</td><td>{sm['attempts']}</td></tr><tr><td>Valid fits</td><td>{sm['valid']}</td></tr>"
                f"<tr><td>Rejections</td><td>{sm['rejections']}</td></tr><tr><td>Failed (by reason)</td><td>{html.escape(fails)}</td></tr>"
                f"<tr><td>Singular (boundary) valid fits</td><td>{sm['singular']}</td></tr>"
                f"<tr><td>Mean analysable rows</td><td>{_n(sm['mean_obs'])} of {r.info['design_rows']} planned</td></tr>"
                f"<tr><td>Recruited units</td><td>{html.escape(str(r.info['recruited_units']))}</td></tr></table>"
                f"<p>Analysis: {html.escape(r.info['label'])} — {html.escape(r.info['analysis_label'])}; tested term "
                f"{html.escape(r.info['target'])}.</p>"
                f"<p>Seed {r.settings['seed']}, RNG L'Ecuyer-CMRG (stream i per replicate), {r.settings['mode']} mode, "
                f"stop: {html.escape(r.info['stop_reason'])}; overrides {html.escape(str(r.info['overrides']))}; "
                f"R {html.escape(str((r.info['header'].get('versions') or {}).get('r_version')))}.</p>"
                + self._flags_html(r.flags) + "".join(f"<p>{html.escape(m)}</p>" for m in r.messages))

    def curve_html(self, c: dict) -> str:
        rows = "".join(f"<tr><td>{p['n']}</td><td>{p['arms']}</td><td>{_pr(p['power'])}</td><td>{_pr(p['low'])} to "
                       f"{_pr(p['high'])}</td><td>{p['valid']} / {p['attempts']}</td><td>{'yes' if p['final'] else 'PARTIAL'}"
                       f"{' (failures > 10 %)' if p['excess_failures'] else ''}</td></tr>" for p in c["points"])
        s = c["search"]
        res = f"<b>{s['n']}</b> units per arm" if s["n"] is not None else "<b>no grid value qualifies</b>"
        return ("<table border=1 cellspacing=0 cellpadding=3><tr><th>Units / arm</th><th>Arms</th><th>Power</th>"
                f"<th>MC interval</th><th>Valid / attempts</th><th>Final</th></tr>{rows}</table>"
                f"<p>Decision ({html.escape(s['rule'])}; target {_pr(s['target'])}): {res}. {html.escape(s['note'])}"
                f"{' Estimates are not monotone in n (Monte Carlo noise).' if s['non_monotone_estimates'] else ''}</p>"
                f"<p>{html.escape(c['note'])}</p>")

    def factor_html(self, r: dict) -> str:
        iu = r.get("interval_unconditional") or {}
        ir = r.get("interval_retention") or {}
        fails = ", ".join(f"{k}: {v}" for k, v in r["failures_by_reason"].items()) or "none"
        return (("" if r["final"] else "<p style='color:#a00'><b>PARTIAL result — not final.</b></p>")
                + f"<h3>P(recovery) at n = {r['design']['n']}: {_pr(r['p_recovery_unconditional'])}</h3>"
                f"<p>{_pr(iu.get('low'))} to {_pr(iu.get('high'))} ({html.escape(iu.get('method', ''))}); criterion: "
                f"{html.escape(r['criterion'])}. Conditional on a valid fit: {_pr(r['p_recovery_conditional'])}.</p>"
                f"<p>Attempts {r['attempts']}, valid {r['valid']}, Heywood {r['heywood']}, failed: {html.escape(fails)}.</p>"
                + (f"<p>Parallel analysis retained the declared number of factors in {r['retention_correct']} of "
                   f"{r['retention_attempts']} replicates ({_pr(ir.get('low'))} to {_pr(ir.get('high'))}).</p>"
                   if r["retention_attempts"] else "<p>Retention accuracy: not assessed for this design.</p>")
                + self._flags_html(r["flags"]))

    def show_code(self) -> None:
        try:
            from ...export.edu_code_routes import power as EP
        except ImportError:
            self.status.setText("'Your analysis in R' is not available in this build.")
            return
        try:
            spec, s = self.spec(), self.settings()
            S.validate(spec, s)
            text = EP.sim_code(spec.to_dict(), {k: v for k, v in s.__dict__.items()}).render()
        except (Refused, S.SimInputError) as e:
            self._show_refusal(e)
            return
        except Exception as e:  # noqa: BLE001 - shown, never swallowed
            self.status.setText(f"Code not available: {e}")
            return
        QApplication.clipboard().setText(text)
        self.out.setPlainText(text)
        self.status.setText("Concise R simulation loop shown and copied (copy / export only; ILLUSTRATIVE_TEMPLATE).")

    def curve_plot_code(self) -> tuple[str, str]:
        """(R drawing script, plot_data.csv) of the last power curve through the Visualization Studio renderer."""
        from ...viz import render as RD
        from ...viz import style as ST
        from ...viz.power_viz import curve_payload

        if not self.last or self.last.get("what") != "curve":
            raise ValueError("Run a power curve first.")
        p = curve_payload(self.last["result"])
        return (RD.script(p, dict(ST.DEFAULTS), "ggplot2", "plot_data.csv", "power_curve.png", standalone=True),
                RD.table_csv(p))

    def show_plot_code(self) -> None:
        try:
            code, data = self.curve_plot_code()
        except (ValueError, KeyError) as e:
            self.status.setText(str(e))
            return
        QApplication.clipboard().setText(code)
        self.out.setPlainText(code + "\n# ---- plot_data.csv ----\n" + data)
        self.status.setText("Renderer replay script (draws the stored curve; fits nothing) shown and copied.")

    def store_curve(self):
        """v1.6.0 (J): store the last power curve as a project result (analysis.power_store); returns it or None."""
        from ...analysis.power_store import curve_result

        if not self.last or self.last.get("what") != "curve":
            self.status.setText("Run a power curve first; only a curve can be stored in the project.")
            return None
        if self.state.project is None:
            self.status.setText("Open or create a project first: the curve is stored as a result of the open project.")
            return None
        req = getattr(self, "_curve_req", None) or {}      # the design / settings the curve was RUN with
        res = curve_result(self.last["result"], req.get("spec"), req.get("settings"), req.get("grid"),
                           req.get("ratio", 1.0), title="Simulated power curve")
        self.state.add_result(res, {})
        self.status.setText(f"Power curve stored in the project as result {res.id} (Visualization Studio, Reports).")
        return res

    def _sync(self) -> None:
        busy = self.running is not None
        for b in (self.run_btn, self.curve_btn, self.fa_btn, self.plot_btn):
            b.setEnabled(not busy)
        if hasattr(self, "store_btn"):
            self.store_btn.setEnabled(not busy)
        self.cancel_btn.setEnabled(busy)
