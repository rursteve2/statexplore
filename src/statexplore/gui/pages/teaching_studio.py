"""Teaching Studio 2.0 (v1.5.0, T01-T09): standalone and analysis-linked learning.

Standalone: no project needed - library sidebar with synonym search, browse by objective / variable type / design /
family, favourites and recent lessons (stored per user), glossary and formula reference. A lesson shows the shared
facts and a four-level explanation (level preference stored per user; compact by default, expandable detail), worked
example / your result, assumptions & alternatives, educational R code (export.edu_code API only, copy / save, no run
button) next to the existing exact code views, seeded simulations, optional exercises and reporting in three styles.

Analysis-linked: ``open_request(LessonRequest)`` binds the page to the exact stored result shown on another surface
(gui.teach_link). Nothing is refitted; the binding is dropped when the project changes (gui.isolation context);
"Back" returns to the originating surface. The interaction-plot Teaching Studio (gui.pages.teaching) is unchanged and
reachable from here.
"""
from __future__ import annotations

import html
import json
import logging
import re
from pathlib import Path
from typing import Any

from PySide6.QtCore import QThread, Qt, Signal
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout,
    QLabel, QLineEdit, QListWidget, QListWidgetItem, QPlainTextEdit, QPushButton, QRadioButton, QScrollArea,
    QSpinBox, QSplitter, QTabWidget, QTextBrowser, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from ... import teaching_library as TL
from ...teaching_library import exercises as EXR
from ...teaching_library import render as R
from ...teaching_library import schema as S
from ...teaching_library import simulate as SIM
from .. import isolation
from ..widgets.sim_plot import SimPlot

log = logging.getLogger(__name__)

PREF_LEVEL, PREF_STYLE, PREF_FAV, PREF_REC = "teaching2/level", "teaching2/style", "teaching2/favourites", "teaching2/recents"
MAX_RECENTS = 12
BROWSE = (("objective", "Research objective", S.OBJECTIVES), ("variables", "Variable type", S.VARIABLE_TYPES),
          ("design", "Design", S.DESIGNS))
STALE_LINK = ("The project changed: the lesson stays open, but it is no longer linked to a result (the previous "
              "project's result is not shown here).")


# ---- markdown-lite -> HTML -------------------------------------------------------------------------------------------

def md_html(text: str) -> str:
    out: list[str] = []
    for block in re.split(r"\n\s*\n", text.strip()):
        lines = block.split("\n")
        if all(ln.lstrip().startswith("- ") for ln in lines if ln.strip()):
            out.append("<ul>" + "".join(f"<li>{_inline(ln.lstrip()[2:])}</li>" for ln in lines if ln.strip()) + "</ul>")
        else:
            out.append("<p>" + "<br>".join(_inline(ln) for ln in lines) + "</p>")
    return "".join(out)


def _inline(s: str) -> str:
    s = html.escape(s)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    return re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", s)


# ---- per-user list preferences (same JSON form as gui.preferences) --------------------------------------------------

def _load(settings: Any, key: str) -> list[str]:
    if settings is None:
        return []
    try:
        d = json.loads(settings.value(key, "") or "{}")
        items = d.get("items") if isinstance(d, dict) else None
        return [x for x in items if isinstance(x, str)] if isinstance(items, list) else []
    except (TypeError, ValueError):
        return []


def _store(settings: Any, key: str, items: list[str]) -> None:
    if settings is None:
        return
    settings.setValue(key, json.dumps({"schema": "sx-teach-prefs/1", "items": items}))
    settings.sync()


class _SimThread(QThread):
    finished_ok = Signal(object)
    failed = Signal(str)

    def __init__(self, sim_id: str, params: dict[str, Any], seed: int):
        super().__init__()
        self.sim_id, self.params, self.seed = sim_id, params, seed
        self.cancel_requested = False

    def run(self) -> None:   # noqa: D401 (Qt)
        try:
            res = SIM.run(self.sim_id, self.params, self.seed, cancel=lambda: self.cancel_requested)
        except SIM.SimCancelled as e:
            self.failed.emit(str(e))
        except SIM.SimError as e:
            self.failed.emit(f"Not run: {e}")
        except Exception as e:      # pragma: no cover - reported, never silent
            log.exception("simulation failed")
            self.failed.emit(f"Simulation failed: {type(e).__name__}: {e}")
        else:
            self.finished_ok.emit(res)


class TeachingStudio2Page(QWidget):
    back_requested = Signal(str)          # section name to return to

    def __init__(self, state: Any):
        super().__init__()
        self.state = state
        self.settings = getattr(state, "settings", None)
        self.lib: TL.Library | None = None
        self.load_error = ""
        try:
            self.lib = TL.load()
        except Exception as e:            # an invalid library is never shown (fail closed, with the reason)
            self.load_error = f"The teaching library could not be loaded: {e}"
            log.error(self.load_error)
        self.lesson_id: str | None = None
        self.link: Any = None             # the bound LessonRequest (result-linked) or None
        self._sim_thread: _SimThread | None = None
        self.last_sim: SIM.SimResult | None = None
        self._exercise_idx = 0
        self._build()
        if hasattr(state, "project_changed"):
            state.project_changed.connect(self._project_changed)
        if self.lib is not None:
            self._fill_tree()
            self._fill_lists()
            self.open_lesson("concept.pvalue" if "concept.pvalue" in self.lib.lessons else sorted(self.lib.lessons)[0],
                             record=False)

    # ================================================================ layout
    def _build(self) -> None:
        lay = QVBoxLayout(self)
        t = QLabel("Teaching Studio 2.0")
        t.setObjectName("pageTitle")
        lay.addWidget(t)
        self.error_label = QLabel(self.load_error)
        self.error_label.setWordWrap(True)
        self.error_label.setVisible(bool(self.load_error))
        lay.addWidget(self.error_label)
        split = QSplitter()
        self.split = split
        lay.addWidget(split, 1)
        # ---- library sidebar
        left = QWidget()
        ll = QVBoxLayout(left)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search methods, synonyms, glossary…")
        self.search.setAccessibleName("Search the teaching library")
        self.search.textChanged.connect(self._search)
        ll.addWidget(self.search)
        br = QHBoxLayout()
        self.facet = QComboBox()
        self.facet.setAccessibleName("Browse by")
        self.facet.addItem("Browse by family", "family")
        for k, lab, _v in BROWSE:
            self.facet.addItem(f"Browse by {lab.lower()}", k)
        self.facet.currentIndexChanged.connect(lambda *_: self._fill_tree())
        br.addWidget(self.facet)
        ll.addLayout(br)
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setAccessibleName("Lessons")
        self.tree.itemActivated.connect(self._tree_open)
        self.tree.itemClicked.connect(self._tree_open)
        ll.addWidget(self.tree, 3)
        ll.addWidget(QLabel("Favourites"))
        self.favs = QListWidget()
        self.favs.setAccessibleName("Favourite lessons")
        self.favs.itemActivated.connect(lambda it: self.open_lesson(it.data(Qt.UserRole)))
        self.favs.itemClicked.connect(lambda it: self.open_lesson(it.data(Qt.UserRole)))
        ll.addWidget(self.favs, 1)
        ll.addWidget(QLabel("Recent"))
        self.recents = QListWidget()
        self.recents.setAccessibleName("Recent lessons")
        self.recents.itemActivated.connect(lambda it: self.open_lesson(it.data(Qt.UserRole)))
        self.recents.itemClicked.connect(lambda it: self.open_lesson(it.data(Qt.UserRole)))
        ll.addWidget(self.recents, 1)
        self.plots_btn = QPushButton("Interaction plots (Teaching Studio)…")
        self.plots_btn.setToolTip("Open the model-based interaction plots, simple slopes and Johnson-Neyman page")
        self.plots_btn.clicked.connect(lambda: self.back_requested.emit("Teaching Studio"))
        ll.addWidget(self.plots_btn)
        from ..widgets.layout import section_scroll

        left.setMinimumWidth(220)
        split.addWidget(section_scroll(left, 240))
        # ---- lesson area
        right = QWidget()
        rl = QVBoxLayout(right)
        top = QHBoxLayout()
        self.title = QLabel("")
        self.title.setObjectName("sectionTitle")
        self.title.setWordWrap(True)
        top.addWidget(self.title, 1)
        top.addWidget(QLabel("Level:"))
        self.level = QComboBox()
        self.level.setAccessibleName("Teaching level")
        for lv in S.LEVELS:
            self.level.addItem(S.LEVEL_LABELS[lv], lv)
        lvl = str(self.settings.value(PREF_LEVEL, S.DEFAULT_LEVEL)) if self.settings is not None else S.DEFAULT_LEVEL
        self.level.setCurrentIndex(max(0, list(S.LEVELS).index(lvl) if lvl in S.LEVELS else 1))
        self.level.currentIndexChanged.connect(self._level_changed)
        top.addWidget(self.level)
        self.fav_btn = QPushButton("☆ Favourite")
        self.fav_btn.setCheckable(True)
        self.fav_btn.setAccessibleName("Favourite this lesson")
        self.fav_btn.toggled.connect(self._toggle_fav)
        top.addWidget(self.fav_btn)
        self.back_btn = QPushButton("◀ Back to result")
        self.back_btn.setVisible(False)
        self.back_btn.clicked.connect(lambda *_: self._back())
        top.addWidget(self.back_btn)
        rl.addLayout(top)
        self.context = QLabel("Standalone learning: no project is needed.")
        self.context.setObjectName("hint")
        self.context.setWordWrap(True)
        rl.addWidget(self.context)
        self.tabs = QTabWidget()
        self.tabs.setAccessibleName("Lesson sections")
        rl.addWidget(self.tabs, 1)
        # lesson
        w = QWidget()
        wl = QVBoxLayout(w)
        self.detail_chk = QCheckBox("Show expanded detail")
        self.detail_chk.toggled.connect(lambda *_: self._render())
        wl.addWidget(self.detail_chk)
        self.lesson_view = self._browser("Lesson text")
        wl.addWidget(self.lesson_view, 1)
        er = QHBoxLayout()
        self.copy_md_btn = QPushButton("Copy lesson (Markdown)")
        self.copy_md_btn.clicked.connect(lambda *_: self.copy_markdown())
        self.export_md_btn = QPushButton("Export lesson…")
        self.export_md_btn.clicked.connect(lambda: self.export_markdown())
        er.addWidget(self.copy_md_btn)
        er.addWidget(self.export_md_btn)
        er.addStretch(1)
        wl.addLayout(er)
        self.tabs.addTab(self._scroll(w), "Lesson")
        # example / your result
        w = QWidget()
        wl = QVBoxLayout(w)
        self.example_view = self._browser("Worked example and your result")
        wl.addWidget(self.example_view, 1)
        self.sandbox_btn = QPushButton("Open this example's data as a synthetic sandbox project…")
        self.sandbox_btn.setToolTip("Creates a new, unsaved synthetic project from the example's generated data. Your "
                                    "current project file is never modified (you are asked to save it first).")
        self.sandbox_btn.clicked.connect(lambda *_: self.open_sandbox())
        wl.addWidget(self.sandbox_btn)
        self.tabs.addTab(self._scroll(w), "Example / your result")
        # assumptions & alternatives
        self.assume_view = self._browser("Assumptions, alternatives and common mistakes")
        self.tabs.addTab(self._scroll(self.assume_view), "Assumptions && alternatives")
        # code
        w = QWidget()
        wl = QVBoxLayout(w)
        self.code_info = QLabel("")
        self.code_info.setWordWrap(True)
        wl.addWidget(self.code_info)
        self.code_text = QPlainTextEdit()
        self.code_text.setReadOnly(True)
        self.code_text.setAccessibleName("Educational R code")
        wl.addWidget(self.code_text, 2)
        self.code_notes = self._browser("Code explanations and packages")
        wl.addWidget(self.code_notes, 1)
        cr = QHBoxLayout()
        self.copy_code_btn = QPushButton("Copy code")
        self.copy_code_btn.clicked.connect(lambda *_: self.copy_code())
        self.save_code_btn = QPushButton("Save .R…")
        self.save_code_btn.clicked.connect(lambda: self.save_code())
        cr.addWidget(self.copy_code_btn)
        cr.addWidget(self.save_code_btn)
        cr.addStretch(1)
        wl.addLayout(cr)
        wl.addWidget(QLabel("Full reproducibility code (existing exact views, unchanged):"))
        self.exact_combo = QComboBox()
        self.exact_combo.setAccessibleName("Exact code view")
        self.exact_combo.currentIndexChanged.connect(self._show_exact)
        wl.addWidget(self.exact_combo)
        self.exact_text = QPlainTextEdit()
        self.exact_text.setReadOnly(True)
        wl.addWidget(self.exact_text, 1)
        self.tabs.addTab(self._scroll(w), "Code")
        self._edu: Any = None
        self._exact_views: dict[str, Any] = {}
        # simulation
        w = QWidget()
        wl = QVBoxLayout(w)
        sr = QHBoxLayout()
        sr.addWidget(QLabel("Simulation:"))
        self.sim_combo = QComboBox()
        self.sim_combo.setAccessibleName("Simulation")
        for k, spec in SIM.CATALOG.items():
            self.sim_combo.addItem(f"{k} {spec.title}", k)
        self.sim_combo.currentIndexChanged.connect(self._build_sim_controls)
        sr.addWidget(self.sim_combo, 1)
        wl.addLayout(sr)
        self.sim_about = QLabel("")
        self.sim_about.setWordWrap(True)
        wl.addWidget(self.sim_about)
        self.sim_form_box = QGroupBox("Controls")
        self.sim_form = QFormLayout(self.sim_form_box)
        wl.addWidget(self.sim_form_box)
        self.sim_widgets: dict[str, QWidget] = {}
        br2 = QHBoxLayout()
        self.seed = QSpinBox()
        self.seed.setRange(0, 2_000_000_000)
        self.seed.setValue(20261211)
        self.seed.setAccessibleName("Random seed")
        br2.addWidget(QLabel("Seed:"))
        br2.addWidget(self.seed)
        self.run_sim_btn = QPushButton("Run")
        self.run_sim_btn.clicked.connect(lambda *_: self.run_sim())
        self.cancel_sim_btn = QPushButton("Cancel")
        self.cancel_sim_btn.setEnabled(False)
        self.cancel_sim_btn.clicked.connect(lambda *_: self.cancel_sim())
        self.reset_sim_btn = QPushButton("Reset controls")
        self.reset_sim_btn.clicked.connect(lambda *_: self._build_sim_controls())
        self.replay_sim_btn = QPushButton("Replay last run")
        self.replay_sim_btn.setEnabled(False)
        self.replay_sim_btn.clicked.connect(lambda *_: self.replay_sim())
        for b in (self.run_sim_btn, self.cancel_sim_btn, self.reset_sim_btn, self.replay_sim_btn):
            br2.addWidget(b)
        br2.addStretch(1)
        wl.addLayout(br2)
        self.sim_status = QLabel("")
        self.sim_status.setWordWrap(True)
        wl.addWidget(self.sim_status)
        self.sim_plot = SimPlot()
        wl.addWidget(self.sim_plot, 2)
        self.sim_text = self._browser("Simulation results (text alternative)")
        wl.addWidget(self.sim_text, 1)
        self.tabs.addTab(self._scroll(w), "Simulation")
        self._build_sim_controls()
        # exercises
        w = QWidget()
        wl = QVBoxLayout(w)
        self.ex_label = QLabel("")
        self.ex_label.setWordWrap(True)
        wl.addWidget(self.ex_label)
        self.ex_prompt = QLabel("")
        self.ex_prompt.setWordWrap(True)
        self.ex_prompt.setTextInteractionFlags(Qt.TextSelectableByMouse)
        wl.addWidget(self.ex_prompt)
        self.ex_opts_box = QWidget()
        self.ex_opts = QVBoxLayout(self.ex_opts_box)
        wl.addWidget(self.ex_opts_box)
        self.ex_answer = QLineEdit()
        self.ex_answer.setPlaceholderText("Your numeric answer")
        self.ex_answer.setAccessibleName("Numeric answer")
        wl.addWidget(self.ex_answer)
        xr = QHBoxLayout()
        self.ex_check_btn = QPushButton("Check")
        self.ex_check_btn.clicked.connect(lambda *_: self.check_exercise())
        self.ex_reveal_btn = QPushButton("Reveal answer")
        self.ex_reveal_btn.clicked.connect(lambda *_: self.reveal_exercise())
        self.ex_reset_btn = QPushButton("Reset")
        self.ex_reset_btn.clicked.connect(lambda: self._show_exercise(self._exercise_idx))
        self.ex_next_btn = QPushButton("Next exercise")
        self.ex_next_btn.clicked.connect(lambda: self._show_exercise(self._exercise_idx + 1))
        for b in (self.ex_check_btn, self.ex_reveal_btn, self.ex_reset_btn, self.ex_next_btn):
            xr.addWidget(b)
        xr.addStretch(1)
        wl.addLayout(xr)
        self.ex_feedback = self._browser("Exercise feedback")
        wl.addWidget(self.ex_feedback, 1)
        self.tabs.addTab(self._scroll(w), "Exercises")
        self._ex_buttons: list[QWidget] = []
        self._ex_group: QButtonGroup | None = None
        # reporting
        w = QWidget()
        wl = QVBoxLayout(w)
        rr = QHBoxLayout()
        rr.addWidget(QLabel("Style:"))
        self.style_box = QComboBox()
        self.style_box.setAccessibleName("Reporting style")
        for st in S.STYLES:
            self.style_box.addItem(S.STYLE_LABELS[st], st)
        sty = str(self.settings.value(PREF_STYLE, "apa7")) if self.settings is not None else "apa7"
        self.style_box.setCurrentIndex(list(S.STYLES).index(sty) if sty in S.STYLES else 0)
        self.style_box.currentIndexChanged.connect(self._style_changed)
        rr.addWidget(self.style_box)
        self.copy_report_btn = QPushButton("Copy reporting text")
        self.copy_report_btn.clicked.connect(lambda *_: self.copy_report())
        rr.addWidget(self.copy_report_btn)
        rr.addStretch(1)
        wl.addLayout(rr)
        self.report_view = self._browser("Reporting guidance and examples")
        wl.addWidget(self.report_view, 1)
        self.tabs.addTab(self._scroll(w), "Reporting")
        # glossary & formulas
        self.glossary_view = self._browser("Glossary and formula reference")
        self.tabs.addTab(self._scroll(self.glossary_view), "Glossary && formulas")
        split.addWidget(right)
        split.setSizes([300, 900])

    @staticmethod
    def _scroll(w: QWidget) -> QScrollArea:
        """Each tab scrolls on small screens instead of forcing a taller / wider window (EXT-A5-05)."""
        sa = QScrollArea()
        sa.setWidget(w)
        sa.setWidgetResizable(True)
        sa.setFrameShape(QScrollArea.NoFrame)
        return sa

    def _browser(self, name: str) -> QTextBrowser:
        b = QTextBrowser()
        b.setOpenLinks(False)
        b.setAccessibleName(name)
        b.anchorClicked.connect(self._anchor)
        return b

    # ================================================================ library navigation
    def _fill_tree(self) -> None:
        if self.lib is None:
            return
        self.tree.clear()
        facet = self.facet.currentData()
        groups: dict[str, list[str]] = {}
        for lid, les in self.lib.lessons.items():
            vals = [les["browse"]["family"]] if facet == "family" else les["browse"].get(facet, [])
            for v in vals:
                groups.setdefault(str(v).replace("_", " "), []).append(lid)
        for g in sorted(groups):
            top = QTreeWidgetItem([g])
            for lid in sorted(groups[g], key=lambda i: self.lib.lessons[i]["title"].lower()):
                it = QTreeWidgetItem([self.lib.lessons[lid]["title"]])
                it.setData(0, Qt.UserRole, lid)
                it.setToolTip(0, self.lib.lessons[lid]["summary"])
                top.addChild(it)
            self.tree.addTopLevelItem(top)

    def _search(self, text: str) -> None:
        if self.lib is None:
            return
        if not text.strip():
            self._fill_tree()
            return
        self.tree.clear()
        top = QTreeWidgetItem([f"Results for '{text.strip()}'"])
        for kind, ident in TL.search(text, self.lib):
            if kind == "lesson":
                it = QTreeWidgetItem([self.lib.lessons[ident]["title"]])
                it.setData(0, Qt.UserRole, ident)
            else:
                it = QTreeWidgetItem([f"Glossary: {ident}"])
                it.setData(0, Qt.UserRole, f"glossary:{ident}")
            top.addChild(it)
        self.tree.addTopLevelItem(top)
        top.setExpanded(True)

    def _tree_open(self, item: QTreeWidgetItem, _col: int = 0) -> None:
        ident = item.data(0, Qt.UserRole)
        if not ident:
            return
        if str(ident).startswith("glossary:"):
            self.show_glossary(str(ident)[9:])
        else:
            self.open_lesson(str(ident))

    def _fill_lists(self) -> None:
        for lw, key in ((self.favs, PREF_FAV), (self.recents, PREF_REC)):
            lw.clear()
            for lid in _load(self.settings, key):
                if self.lib is not None and lid in self.lib.lessons:
                    it = QListWidgetItem(self.lib.lessons[lid]["title"])
                    it.setData(Qt.UserRole, lid)
                    lw.addItem(it)

    def _anchor(self, url) -> None:
        s = url.toString()
        if s.startswith("lesson:"):
            self.open_lesson(s[7:])
        elif s.startswith("glossary:"):
            self.show_glossary(s[9:])

    # ================================================================ lessons
    def current_level(self) -> str:
        return self.level.currentData() or S.DEFAULT_LEVEL

    def current_style(self) -> str:
        return self.style_box.currentData() or "apa7"

    def open_lesson(self, lesson_id: str, record: bool = True) -> None:
        if self.lib is None or lesson_id not in self.lib.lessons:
            return
        self.lesson_id = lesson_id
        if record:
            rec = [lesson_id] + [x for x in _load(self.settings, PREF_REC) if x != lesson_id]
            _store(self.settings, PREF_REC, rec[:MAX_RECENTS])
            self._fill_lists()
        self.fav_btn.blockSignals(True)
        self.fav_btn.setChecked(lesson_id in _load(self.settings, PREF_FAV))
        self.fav_btn.setText("★ Favourite" if self.fav_btn.isChecked() else "☆ Favourite")
        self.fav_btn.blockSignals(False)
        self._render()
        self._fill_code()
        self._exercise_idx = 0
        self._show_exercise(0)
        les = self.lib.lessons[lesson_id]
        if les.get("simulations"):
            i = self.sim_combo.findData(les["simulations"][0])
            if i >= 0:
                self.sim_combo.setCurrentIndex(i)

    def _render(self) -> None:
        if self.lib is None or self.lesson_id is None:
            return
        les = self.lib.lessons[self.lesson_id]
        r = R.render_lesson(self.lesson_id, self.current_level(), self.lib)
        self.title.setText(f"{r.title}  ({les['id']} v{les['version']})")
        h = []
        for n in r.notices:
            h.append(f"<p style='background:#fff7e0;padding:4px'>{html.escape(n)}</p>")
        h.append("<table cellpadding='3'>" + "".join(
            f"<tr><td><b>{html.escape(k)}</b></td><td>{html.escape(v)}</td></tr>" for k, v in r.facts) + "</table>")
        for s in r.sections:
            h.append(f"<h3>{html.escape(s.heading)}</h3>{md_html(s.text)}")
            if s.detail and self.detail_chk.isChecked():
                h.append(md_html(s.detail))
        if les.get("rev1_card"):
            from ...analysis.teaching_cards import CARDS, LIBRARY

            card = CARDS.get(les["rev1_card"])
            if card and self.detail_chk.isChecked():
                h.append(f"<h3>Approved card ({html.escape(LIBRARY)}, {les['rev1_card']}, verbatim)</h3>"
                         + "".join(f"<p><b>{html.escape(k)}:</b> {html.escape(v)}</p>" for k, v in card.items()
                                   if k not in ("scope", "title")))
        h.append(f"<p style='color:#666'>Library {html.escape(self.lib.version)}; reviewed {les['reviewed']}. "
                 "References: " + "; ".join(html.escape(self.lib.references[k]["citation"]) for k in
                                           les.get("references", []) if k in self.lib.references) + "</p>")
        self.lesson_view.setHtml("".join(h))
        self._render_example()
        self._render_assumptions()
        self._render_report()
        self._render_glossary()

    def _render_example(self) -> None:
        from ...teaching_library import datasets as D
        from ...teaching_library import examples as X

        les = self.lib.lessons[self.lesson_id]
        h = []
        if self.link is not None and self.link.result is not None:
            res = self.link.result
            h.append(f"<h3>Your result: {html.escape(res.title)}</h3><p><i>Bound to stored result {html.escape(res.id)} "
                     "(no refit; numbers are its own stored values).</i></p>")
            h.append(md_html(R.result_report(res, self.current_style())))
        eids = [e for e in les.get("examples", []) if e in X.EXAMPLES]
        self.sandbox_btn.setEnabled(any(X.EXAMPLES[e].dataset for e in eids))
        for eid in eids:
            h.append(md_html("\n".join(R.worked_example_markdown(eid)).replace("## ", "")))
            e = X.EXAMPLES[eid]
            if e.dataset:
                ds = D.DATASETS[e.dataset]
                h.append("<p><b>Data dictionary</b> (synthetic, seed " + str(ds.seed) + ")</p><table border='1' "
                         "cellpadding='2'><tr><th>variable</th><th>label</th><th>type</th><th>role</th><th>units</th>"
                         "</tr>" + "".join(f"<tr><td>{html.escape(r['variable'])}</td><td>{html.escape(r['label'])}"
                                           f"</td><td>{r['type']}</td><td>{r['role']}</td><td>{html.escape(r['units'])}"
                                           f"</td></tr>" for r in ds.dictionary_rows()) + "</table>")
                h.append(f"<p><i>{html.escape(D.SYNTHETIC_NOTICE)}</i> Ground truth: {html.escape(ds.truth)}</p>")
        if not h:
            h.append("<p>This lesson has no worked example of its own; see the linked method lessons.</p>")
        self.example_view.setHtml("".join(h))

    def _render_assumptions(self) -> None:
        les = self.lib.lessons[self.lesson_id]
        h = []
        for key, head in (("assumptions", "Assumptions"), ("limitations", "Limitations"),
                          ("valid_cases", "Valid uses"), ("invalid_cases", "Invalid or refused uses")):
            if les.get(key):
                h.append(f"<h3>{head}</h3><ul>" + "".join(f"<li>{_inline(a)}</li>" for a in les[key]) + "</ul>")
        if les.get("alternatives"):
            h.append("<h3>Alternatives (each answers its own question; never choose by the smallest p)</h3><ul>")
            for a in les["alternatives"]:
                t = self.lib.lessons.get(a["lesson"], {}).get("title", a["lesson"])
                h.append(f"<li><a href='lesson:{a['lesson']}'>{html.escape(t)}</a>: {_inline(a['when'])}</li>")
            h.append("</ul>")
        if les.get("mistakes"):
            h.append("<h3>Common mistakes: what not to write</h3><ul>")
            for m in les["mistakes"]:
                h.append(f"<li><b>Wrong:</b> {_inline(m['wrong'])}<br><b>Better:</b> {_inline(m['right'])}"
                         + (f"<br><i>{_inline(m['why'])}</i>" if m.get("why") else "") + "</li>")
            h.append("</ul>")
        if les.get("options"):
            h.append("<h3>Options in this analysis</h3><ul>" + "".join(
                f"<li><code>{html.escape(k)}</code>: {_inline(v)}</li>" for k, v in les["options"].items()) + "</ul>")
        self.assume_view.setHtml("".join(h) or "<p>No assumptions listed for this topic.</p>")

    def report_text(self) -> str:
        """The reporting tab's text (also what Copy copies)."""
        if self.lib is None or self.lesson_id is None:
            return ""
        les = self.lib.lessons[self.lesson_id]
        st = self.current_style()
        parts = []
        if self.link is not None and self.link.result is not None:
            parts.append("Your result (" + S.STYLE_LABELS[st] + "):\n" + R.result_report(self.link.result, st))
        ex = R.reporting_example(self.lesson_id, st, self.lib)
        if ex:
            parts.append("Example paragraph (" + S.STYLE_LABELS[st] + "; synthetic numbers, illustration only):\n" + ex)
        rep = les.get("reporting") or {}
        if rep.get("what_to_report"):
            parts.append("What to report:\n" + "\n".join(f"- {x}" for x in rep["what_to_report"]))
        if rep.get("not_to_write"):
            parts.append("What not to write:\n" + "\n".join(f"- {x}" for x in rep["not_to_write"]))
        return "\n\n".join(parts)

    def _render_report(self) -> None:
        self.report_view.setHtml(md_html(self.report_text() or "No reporting guidance for this topic."))

    def _render_glossary(self, focus: str | None = None) -> None:
        if self.lib is None:
            return
        h = ["<h3>Glossary</h3>"]
        for g in sorted(self.lib.glossary, key=lambda g: g["term"].lower()):
            style = " style='background:#fff7e0'" if focus and g["term"] == focus else ""
            see = ", ".join(f"<a href='lesson:{s}'>{html.escape(self.lib.lessons[s]['title'])}</a>"
                            for s in g.get("see", []) if s in self.lib.lessons)
            h.append(f"<p{style}><a name='{html.escape(g['term'])}'></a><b>{html.escape(g['term'])}</b>: "
                     f"{_inline(g['definition'])}" + (f" <i>See:</i> {see}" if see else "") + "</p>")
        h.append("<h3>R model formula operators</h3><table border='1' cellpadding='3'><tr><th>Operator</th>"
                 "<th>Meaning</th><th>Example</th><th>Expands to</th></tr>")
        for f in self.lib.formula:
            h.append(f"<tr><td><code>{html.escape(f['operator'])}</code></td><td>{_inline(f['meaning'])}</td>"
                     f"<td><code>{html.escape(f['example'])}</code></td><td>{_inline(f['expands_to'])}</td></tr>")
        h.append("</table>")
        self.glossary_view.setHtml("".join(h))
        if focus:
            self.glossary_view.scrollToAnchor(focus)

    def show_glossary(self, term: str) -> None:
        self._render_glossary(term)
        self.tabs.setCurrentIndex(self.tabs.count() - 1)

    def _level_changed(self, *_) -> None:
        if self.settings is not None:
            self.settings.setValue(PREF_LEVEL, self.current_level())
        self._render()

    def _style_changed(self, *_) -> None:
        if self.settings is not None:
            self.settings.setValue(PREF_STYLE, self.current_style())
        self._render_report()
        self._render_example()

    def _toggle_fav(self, on: bool) -> None:
        if self.lesson_id is None:
            return
        favs = [x for x in _load(self.settings, PREF_FAV) if x != self.lesson_id]
        if on:
            favs.insert(0, self.lesson_id)
        _store(self.settings, PREF_FAV, favs)
        self.fav_btn.setText("★ Favourite" if on else "☆ Favourite")
        self._fill_lists()

    # ================================================================ export / copy
    def markdown(self) -> str:
        if self.lib is None or self.lesson_id is None:
            return ""
        return R.lesson_markdown(self.lesson_id, self.current_level(), self.current_style(), self.lib)

    def copy_markdown(self) -> None:
        QApplication.clipboard().setText(self.markdown())

    def export_markdown(self, path: str | None = None) -> bool:
        if self.lesson_id is None:
            return False
        if path is None:
            path, _ = QFileDialog.getSaveFileName(self, "Export lesson", f"{self.lesson_id}.md", "Markdown (*.md)")
            if not path:
                return False
        Path(path).write_bytes(self.markdown().encode("utf-8"))
        return True

    def copy_report(self) -> None:
        QApplication.clipboard().setText(self.report_text())

    # ================================================================ code (export.edu_code API only)
    def _fill_code(self) -> None:
        from ...export import edu_code

        les = self.lib.lessons[self.lesson_id]
        mid = (les.get("code") or {}).get("method_id")
        res = self.link.result if self.link is not None else None
        ec = None
        try:
            if res is not None:
                ec = edu_code.for_result(res, project=getattr(self.state, "project", None)
                                         if res.kind == "meta_analysis" else None)      # v1.8.0: selected fields
            elif mid:
                ec = edu_code.template_for_method(mid)
        except Exception as e:                  # never a crash because of a code route; the reason is shown
            log.exception("educational code")
            ec = edu_code.EduCode(route_id="error", status=edu_code.NOT_AVAILABLE, code="",
                                  reason=f"Educational code could not be generated ({type(e).__name__}).")
        self._edu = ec
        if ec is None:
            self.code_info.setText("No R code applies to this topic.")
            self.code_text.setPlainText("")
            self.code_notes.setHtml("")
        else:
            mode = "Your analysis in R" if res is not None else "General template"
            self.code_info.setText(f"{mode} — status: {ec.status}" + (f". {ec.reason}" if ec.reason else ""))
            self.code_text.setPlainText(ec.code)
            h = []
            if ec.data_note:
                h.append(f"<p><b>Data:</b> {html.escape(ec.data_note)}</p>")
            if ec.differences:
                h.append(f"<p><b>Differences from the app result:</b> {html.escape(ec.differences)}</p>")
            if ec.packages:
                h.append("<p><b>Packages (tested versions):</b> " + ", ".join(
                    f"{html.escape(p)} {html.escape(v)}" for p, v in ec.packages) + "</p>")
            if ec.explanation:
                h.append("<ul>" + "".join(f"<li><code>{html.escape(a)}</code>: {html.escape(b)}</li>"
                                          for a, b in ec.explanation) + "</ul>")
            self.code_notes.setHtml("".join(h))
        has = bool(ec is not None and ec.code)
        self.copy_code_btn.setEnabled(has)
        self.save_code_btn.setEnabled(has)
        why = "" if has else "no code text is available for this topic (see the status above)"
        for b in (self.copy_code_btn, self.save_code_btn):
            b.setToolTip(why or b.text())
            b.setAccessibleDescription(why)
        # existing exact views for a linked result (unchanged)
        self.exact_combo.blockSignals(True)
        self.exact_combo.clear()
        self._exact_views = {}
        if res is not None:
            try:
                from ...export.code_views import VIEW_LABELS, VIEW_ORDER, result_views

                self._exact_views = result_views(res, project=getattr(self.state, "project", None))
                for k in VIEW_ORDER:
                    if k in self._exact_views:
                        self.exact_combo.addItem(VIEW_LABELS[k], k)
            except Exception:
                log.exception("exact code views")
        self.exact_combo.blockSignals(False)
        self._show_exact()

    def _show_exact(self, *_) -> None:
        k = self.exact_combo.currentData()
        v = self._exact_views.get(k) if k else None
        if v is None:
            self.exact_text.setPlainText("Open a lesson from a result ('Learn about this') to see its exact code views."
                                         if self.link is None else "")
        else:
            self.exact_text.setPlainText(v.text if v.available else f"Not available: {v.reason}")

    def copy_code(self) -> None:
        if self._edu is not None and self._edu.code:
            QApplication.clipboard().setText(self._edu.code)       # the code only (contract 05)

    def save_code(self, path: str | None = None) -> bool:
        if self._edu is None or not self._edu.code:
            return False
        if path is None:
            path, _ = QFileDialog.getSaveFileName(self, "Save R code", f"{self._edu.route_id}.R", "R script (*.R)")
            if not path:
                return False
        Path(path).write_bytes(self._edu.code.encode("utf-8"))
        return True

    # ================================================================ simulation
    def _build_sim_controls(self, *_) -> None:
        while self.sim_form.rowCount():
            self.sim_form.removeRow(0)
        self.sim_widgets = {}
        spec = SIM.CATALOG[self.sim_combo.currentData() or "SIM01"]
        self.sim_about.setText(f"{spec.concepts}. Assumptions: {spec.assumptions} {spec.illustrative_note}")
        for c in spec.controls:
            if c.kind == "choice":
                w = QComboBox()
                for k, lab in c.choices:
                    w.addItem(lab, k)
                w.setCurrentIndex([k for k, _ in c.choices].index(c.default))
            elif c.kind == "bool":
                w = QCheckBox()
                w.setChecked(bool(c.default))
            elif c.kind == "int":
                w = QSpinBox()
                w.setRange(int(c.lo if c.lo is not None else -10 ** 9), int(c.hi if c.hi is not None else 10 ** 9))
                w.setValue(int(c.default))
            else:
                w = QDoubleSpinBox()
                w.setDecimals(4)
                w.setRange(float(c.lo if c.lo is not None else -1e9), float(c.hi if c.hi is not None else 1e9))
                w.setValue(float(c.default))
            w.setAccessibleName(c.label)
            self.sim_widgets[c.key] = w
            self.sim_form.addRow(c.label, w)

    def sim_params(self) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for k, w in self.sim_widgets.items():
            if isinstance(w, QComboBox):
                out[k] = w.currentData()
            elif isinstance(w, QCheckBox):
                out[k] = w.isChecked()
            elif isinstance(w, QSpinBox):
                out[k] = int(w.value())
            else:
                out[k] = float(w.value())
        return out

    def run_sim(self, params: dict[str, Any] | None = None, seed: int | None = None,
                sim_id: str | None = None) -> None:
        if self._sim_thread is not None:
            return
        sid = sim_id or self.sim_combo.currentData()
        p = params if params is not None else self.sim_params()
        s = int(self.seed.value()) if seed is None else int(seed)
        try:
            SIM.validate(sid, p)                 # controls are validated BEFORE any computation
        except SIM.SimError as e:
            self.sim_status.setText(f"Not run: {e}")
            return
        self.sim_status.setText("Running…")
        th = _SimThread(sid, p, s)
        th.finished_ok.connect(self._sim_done)
        th.failed.connect(self._sim_failed)
        th.finished.connect(self._sim_finished)
        self._sim_thread = th
        self.run_sim_btn.setEnabled(False)
        self.cancel_sim_btn.setEnabled(True)
        th.start()

    def cancel_sim(self) -> None:
        if self._sim_thread is not None:
            self._sim_thread.cancel_requested = True

    def replay_sim(self) -> None:
        if self.last_sim is not None:
            r = self.last_sim
            self.run_sim(dict(r.params), r.seed, r.sim_id)

    def _sim_finished(self) -> None:
        self._sim_thread = None
        self.run_sim_btn.setEnabled(True)
        self.cancel_sim_btn.setEnabled(False)

    def _sim_failed(self, msg: str) -> None:
        self.sim_status.setText(msg)

    def _sim_done(self, res: SIM.SimResult) -> None:
        self.last_sim = res
        self.replay_sim_btn.setEnabled(True)
        rec = res.record()
        self.sim_status.setText(f"Done: {rec['reps_completed']:,} of {rec['reps_requested']:,} replications, seed "
                                f"{rec['seed']}, {rec['rng']}" + (f"; {rec['failures']} failed replication(s)"
                                                                   if rec["failures"] else ""))
        self.sim_plot.set_payload(res.payload)
        h = [f"<p><b>Text alternative:</b> {html.escape(res.payload.get('alt_text', ''))}</p>",
             "<h4>Repeated-sampling (Monte Carlo) results</h4><table border='1' cellpadding='3'><tr><th>quantity</th>"
             "<th>simulated</th><th>Monte Carlo SE</th></tr>"]
        lab = getattr(res, "labels", None) or {}      # SX150-AUD-016: display labels (e.g. the dynamic CI level)
        for k, q in res.empirical.items():
            h.append(f"<tr><td>{html.escape(lab.get(k, k))}</td><td>{R.fmt_value(q['estimate'])}</td>"
                     f"<td>{R.fmt_value(q['mc_se'], 'se')}</td></tr>")
        h.append("</table><h4>Reference (analytic / known truth of the simulation)</h4><ul>")
        for k, v in res.reference.items():
            val = "undefined" if v["value"] is None else R.fmt_value(v["value"])
            h.append(f"<li>{html.escape(lab.get(k, k))}: {val} ({html.escape(v['kind'])})</li>")
        h.append("</ul><h4>One simulated sample</h4><ul>")
        for k, v in res.one_sample.items():
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                h.append(f"<li>{html.escape(lab.get(k, k))}: {R.fmt_value(v)}</li>")
        h.append("</ul>" + "".join(f"<p><i>{html.escape(n)}</i></p>" for n in res.notes))
        h.append(f"<p><small>Record: <code>{html.escape(json.dumps(rec, default=str))}</code></small></p>")
        self.sim_text.setHtml("".join(h))

    # ================================================================ exercises
    def _lesson_exercises(self) -> list[dict[str, Any]]:
        if self.lib is None or self.lesson_id is None:
            return []
        return EXR.for_lesson(self.lesson_id, self.lib)

    def _show_exercise(self, idx: int) -> None:
        exs = self._lesson_exercises()
        for b in self._ex_buttons:
            b.deleteLater()
        self._ex_buttons = []
        self.ex_feedback.setHtml("")
        self.ex_answer.clear()
        if not exs:
            self.ex_label.setText("No exercise for this lesson.")
            self.ex_prompt.setText("")
            self.ex_answer.setVisible(False)
            for b in (self.ex_check_btn, self.ex_reveal_btn, self.ex_reset_btn, self.ex_next_btn):
                b.setEnabled(False)
            return
        idx %= len(exs)
        self._exercise_idx = idx
        e = exs[idx]
        self.ex_label.setText(f"Exercise {idx + 1} of {len(exs)} ({e['type'].replace('_', ' ')}; objective: "
                              f"{e['objective']}). Optional practice: no score is kept.")
        self.ex_prompt.setText(e["prompt"])
        multi = len(e.get("correct", [])) > 1
        self._ex_group = QButtonGroup(self)
        self._ex_group.setExclusive(not multi)
        if e["mode"] == "choice":
            for i, opt in enumerate(e["options"]):
                b = QCheckBox(opt) if multi else QRadioButton(opt)
                b.setAccessibleName(f"Option {i + 1}")
                self._ex_group.addButton(b, i)
                self.ex_opts.addWidget(b)
                self._ex_buttons.append(b)
        self.ex_answer.setVisible(e["mode"] == "numeric")
        for b in (self.ex_check_btn, self.ex_reveal_btn, self.ex_reset_btn, self.ex_next_btn):
            b.setEnabled(True)

    def current_exercise(self) -> dict[str, Any] | None:
        exs = self._lesson_exercises()
        return exs[self._exercise_idx % len(exs)] if exs else None

    def check_exercise(self) -> EXR.Feedback | None:
        e = self.current_exercise()
        if e is None:
            return None
        if e["mode"] == "choice":
            ans = [i for i, b in enumerate(self._ex_buttons) if b.isChecked()]
        else:
            ans = self.ex_answer.text()
        fb = EXR.check(e["id"], ans, self.lib)
        h = [f"<p><b>{html.escape(fb.message)}</b></p>"] + [f"<p>{html.escape(x)}</p>" for x in fb.per_option]
        if fb.accepted and fb.rationale and fb.correct:
            h.append(f"<p><i>Why:</i> {html.escape(fb.rationale)}</p>")
        self.ex_feedback.setHtml("".join(h))
        return fb

    def reveal_exercise(self) -> None:
        e = self.current_exercise()
        if e is not None:
            self.ex_feedback.setHtml(md_html(EXR.reveal(e["id"], self.lib)))

    # ================================================================ analysis-linked entry
    def open_request(self, req: Any) -> None:
        """Bind to a 'Learn about this' request (gui.teach_link.LessonRequest)."""
        if self.lib is None:
            return
        self.link = None
        if req.result is not None and req.ctx is not None and not isolation.live(self.state, req.ctx):
            req = type(req)(req.origin, None, req.routes, req.title, req.ctx, req.lesson_id, "surface")
        if req.result is not None:
            link = R.lessons_for_result(req.result, self.lib)
            self.link = req
            lid = req.lesson_id or (link.lessons[0] if link.lessons else None)
            note = link.note if link.specific else link.note
            self.context.setText(("Linked to the stored result shown in " + req.origin + ". " if link.specific else
                                  "Generic lesson (not specific to this result). ") + note)
        else:
            found: list[str] = []
            for r in req.routes:
                for les in self.lib.lessons_for_route(r):
                    if les["id"] not in found:
                        found.append(les["id"])
            lid = req.lesson_id or (found[0] if found else R.GENERIC_FALLBACK)
            if req.mode == "recommendation":
                self.context.setText(f"Recommendation from {req.origin}: this lesson explains a suggested method; "
                                     "no analysis has been run.")
            else:
                self.context.setText(f"Lesson for {req.origin} (no stored result is shown there, so this lesson is "
                                     "about the method in general, not about a result)." if found else
                                     f"No specific lesson for {req.origin}; showing a GENERIC lesson.")
        self._origin = req.origin
        self.back_btn.setVisible(bool(req.origin))
        self.back_btn.setText(f"◀ Back to {req.origin}")
        if lid:
            self.open_lesson(lid)

    def _back(self) -> None:
        origin = getattr(self, "_origin", "")
        if origin:
            self.back_requested.emit(origin)

    def _project_changed(self) -> None:
        if self.link is not None:
            self.link = None
            self.context.setText(STALE_LINK)
            if self.lesson_id:
                self._render()
                self._fill_code()

    # ================================================================ synthetic sandbox
    def open_sandbox(self) -> bool:
        """Open the current lesson's example data as a NEW unsaved synthetic project (after the usual save / discard
        question). The previous project's file is never written or modified."""
        from ...core.project import Project
        from ...teaching_library import datasets as D
        from ...teaching_library import examples as X

        if self.lib is None or self.lesson_id is None:
            return False
        eids = [e for e in self.lib.lessons[self.lesson_id].get("examples", []) if e in X.EXAMPLES
                and X.EXAMPLES[e].dataset]
        if not eids:
            return False
        ds_id = X.EXAMPLES[eids[0]].dataset
        win = self.window()
        if hasattr(win, "_discard_answer"):
            ok, _discard = win._discard_answer()
            if not ok:
                return False
        elif getattr(self.state, "dirty", False):
            return False
        import tempfile

        folder = Path(tempfile.mkdtemp(prefix="sx_teach_sandbox_"))
        ds = D.to_dataset(ds_id, folder)
        proj = Project(ds)
        proj.settings["teaching_sandbox"] = {"dataset": ds_id, "notice": D.SYNTHETIC_NOTICE}
        self.state.set_project(proj)
        self.context.setText(f"Opened the synthetic dataset {ds_id} as a new unsaved sandbox project. "
                             + D.SYNTHETIC_NOTICE)
        return True
