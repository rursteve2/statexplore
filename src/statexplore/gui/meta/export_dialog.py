"""Export for a publication: choose the fields, see every file, then write. The preview and the export use the same plan
(export.meta_export.Plan), so the files that are shown are the files that are written.

The plan and the figures are made in the background. Figures are drawn before the first file is written; a stop leaves
nothing behind. The export makes a new folder, so nothing can be overwritten."""
from __future__ import annotations

import gc
import json
import threading
from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QFontDatabase, QPixmap
from PySide6.QtWidgets import (QCheckBox, QDialog, QFileDialog, QGridLayout, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
                               QPlainTextEdit, QProgressBar, QPushButton, QSplitter, QStackedWidget, QVBoxLayout, QWidget)

from ...export import meta_export as MX
from ...export import meta_fields as MF
from ..isolation import capture, still
from ..widgets.layout import section_scroll
from ..widgets.plot_preview import PlotView
from .parts import STYLE, FocusRing, label, no_collection, say, status_label

DPI, COLLECT = 110, 8
WITHOUT = "Without these numbers no R code file is written, because the code contains them."
WITH = "The R code files, effects.csv, R/study_data.csv and the forest plot will contain these numbers."
MANIFEST_NOTE = "\n\nThe digest of every file is added when the figures have been drawn.\n"
INVENTORY_NOTE = "Written last: the list of all files with their size and digest, and the time of the export.\n"


def size_text(n: int | None) -> str:
    return "" if n is None else f"{n} bytes" if n < 1024 else f"{n / 1024:.0f} KB"


class PublicationDialog(QDialog):
    drawn = Signal(int, int)                     # from the background thread: pages drawn, pages

    def __init__(self, state: Any, result: Any, parent: QWidget | None = None):
        super().__init__(parent)
        self.state, self.result, self.ctx = state, result, capture(state)
        self.plan: MX.Plan | None = None
        self.folder: Path | None = None
        self.paths: list[Path] = []
        self.request, self.picture, self.busy, self.stop_flag = 0, 0, False, threading.Event()
        self.setWindowTitle("Export for a publication")
        self.setStyleSheet(STYLE)
        lay = QVBoxLayout(self)
        lay.addWidget(label("Choose what the files may contain. The list shows every file that will be written.", "guide"))
        split = QSplitter(Qt.Horizontal)
        lay.addWidget(split, 1)
        # ---- left: what to include ----
        left = QWidget()
        L = QVBoxLayout(left)
        L.addWidget(self._head("Entered numbers"))
        self.numbers = QCheckBox("Include the entered numbers of the studies\n(counts, means, SDs or published values)")
        self.numbers.setAccessibleName("Include the entered numbers of the studies")
        self.numbers.toggled.connect(self._changed)
        L.addWidget(self.numbers)
        self.consequence = status_label("What this choice means", "consequence")
        L.addWidget(self.consequence)
        L.addWidget(self._head("Figures"))
        row = QHBoxLayout()
        self.formats: dict[str, QCheckBox] = {}
        for f in MX.FIGURE_FORMATS:
            b = QCheckBox(f.upper())
            b.setAccessibleName(f"Figures as {f.upper()}")
            b.setChecked(True)
            b.toggled.connect(self._changed)
            row.addWidget(b)
            self.formats[f] = b
        row.addStretch()
        L.addLayout(row)
        L.addWidget(self._head("Fields"))
        self.fields: dict[str, QCheckBox] = {}
        for f in MX.field_table(result, MF.fields_of(state.project)):
            n = f["values"]
            b = QCheckBox(f"{f['label']} ({'empty' if not n else n})")
            b.setAccessibleName(f"Include: {f['label']}")
            b.setChecked(f["selected"])
            b.toggled.connect(self._changed)
            L.addWidget(b)
            self.fields[f["field"]] = b
        L.addStretch()
        split.addWidget(section_scroll(left))
        # ---- right: the files and their content ----
        right = QWidget()
        R = QVBoxLayout(right)
        R.setContentsMargins(0, 0, 0, 0)
        self.count = self._head("Files")
        R.addWidget(self.count)
        both = QSplitter(Qt.Vertical)
        self.files = QListWidget()
        self.files.setAccessibleName("Files of the export")
        self.files.setAccessibleDescription("Up and down select a file. Its content is shown below.")
        self.files.setUniformItemSizes(True)
        self.files.currentRowChanged.connect(lambda _i: self._open())
        self.count.setBuddy(self.files)
        both.addWidget(self.files)
        self.view = QStackedWidget()
        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        self.text.setTabChangesFocus(True)
        self.text.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.text.setFont(QFontDatabase.systemFont(QFontDatabase.FixedFont))
        self.image = PlotView("Figure in the selected file")
        self.view.addWidget(self.text)
        self.view.addWidget(self.image)
        low = QWidget()
        lo = QVBoxLayout(low)
        lo.setContentsMargins(0, 0, 0, 0)
        self.shown = status_label("Selected file", "guide")
        lo.addWidget(self.shown)
        lo.addWidget(self.view, 1)
        both.addWidget(low)
        both.setSizes([230, 330])
        both.setChildrenCollapsible(False)
        R.addWidget(both, 1)
        split.addWidget(right)
        split.setSizes([400, 760])
        split.setChildrenCollapsible(False)
        # ---- folder, progress, buttons ----
        grid = QGridLayout()
        self.choose = QPushButton("Choose folder…")
        self.choose.setAccessibleDescription("The export makes a new folder inside this one. Existing files stay as they are.")
        self.choose.clicked.connect(self._choose)
        self.where = label("", "", "Folder for the export")
        grid.addWidget(self.choose, 0, 0)
        grid.addWidget(self.where, 0, 1)
        grid.setColumnStretch(1, 1)
        lay.addLayout(grid)
        self.note = status_label("State of the export")
        self.note.setMaximumHeight(130)
        lay.addWidget(self.note)
        self.bar = QProgressBar()
        self.bar.setAccessibleName("Pages drawn")
        self.bar.hide()
        lay.addWidget(self.bar)
        foot = QHBoxLayout()
        self.go = QPushButton("Export")
        self.go.setObjectName("primary")
        self.go.setAutoDefault(False)
        self.go.clicked.connect(self._export)
        self.stop = QPushButton("Stop")
        self.stop.clicked.connect(self._stop)
        self.show_folder = QPushButton("Open the folder")
        self.show_folder.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.paths[0].parent))))
        self.show_folder.hide()
        self.close_btn = QPushButton("Close")
        self.close_btn.clicked.connect(self.reject)
        for b in (self.go, self.stop, self.show_folder):
            foot.addWidget(b)
        foot.addStretch()
        foot.addWidget(self.close_btn)
        lay.addLayout(foot)
        self.drawn.connect(self._progress)
        self.timer = QTimer(self)                # several quick changes make one new preview
        self.timer.setSingleShot(True)
        self.timer.setInterval(250)
        self.timer.timeout.connect(self._prepare)
        self.ring = FocusRing(self)
        room = self.screen().availableGeometry()
        self.resize(min(1180, room.width() - 40), min(740, room.height() - 60))
        say(self.note, "")
        self._changed()

    @staticmethod
    def _head(text: str) -> QLabel:
        w = label(text, "metaHead")
        w.setWordWrap(False)
        return w

    # ---- the choice and its preview --------------------------------------------------------------------------------------
    def chosen(self) -> dict[str, Any]:
        return {"fields": tuple(k for k, b in self.fields.items() if b.isChecked()), "include_data": self.numbers.isChecked(),
                "formats": tuple(k for k, b in self.formats.items() if b.isChecked())}

    def _changed(self, *_: Any) -> None:
        self.plan = None
        self.request += 1                        # a preview on its way belongs to the old choice
        say(self.consequence, WITH if self.numbers.isChecked() else WITHOUT)
        self._bars()
        self.timer.start()

    def _io(self, work: Any, done: Any, failed: Any) -> None:
        """In the background. Without garbage collection there: it would destroy Qt objects on the wrong thread."""
        def quiet() -> Any:
            with no_collection():
                return work()

        self.state.run_io(quiet, done, failed)

    def _prepare(self) -> None:
        no, project, result, choice = self.request, self.state.project, self.result, self.chosen()

        def done(pre: Any) -> None:
            if no == self.request:
                self._fill(pre)

        def failed(msg: str) -> None:
            if no == self.request:
                self.files.clear()
                self.text.clear()
                say(self.note, msg, announce=True)

        self._io(lambda: MX.preview(project, result, **choice), done, failed)

    def _fill(self, pre: dict[str, Any]) -> None:
        self.plan = pre["plan"]
        keep = self.files.currentItem().data(Qt.UserRole) if self.files.currentItem() else ""
        self.files.blockSignals(True)
        self.files.clear()
        for f in pre["files"]:
            size = size_text(f["bytes"])
            it = QListWidgetItem(f"{f['file']}  –  {f['content']}" + (f"  ({size})" if size else ""))
            it.setData(Qt.UserRole, f["file"])
            self.files.addItem(it)
        self.files.setCurrentRow(max(0, self.plan.names.index(keep) if keep in self.plan.names else 0))
        self.files.blockSignals(False)
        self.count.setText(f"Files ({len(pre['files'])})")
        self._open()
        self._bars()

    def _open(self) -> None:
        """Show the content of the selected file."""
        it = self.files.currentItem()
        self.picture += 1
        if it is None or self.plan is None:
            return
        name, plan = it.data(Qt.UserRole), self.plan
        if name not in plan.plots:
            body = plan.texts[name].decode("utf-8") if name in plan.texts else INVENTORY_NOTE if name == MX.INVENTORY else \
                json.dumps(plan.about, indent=2, ensure_ascii=False) + MANIFEST_NOTE
            self.text.setLineWrapMode(QPlainTextEdit.WidgetWidth if name.endswith((".md", ".txt")) else QPlainTextEdit.NoWrap)
            self.text.setPlainText(body)
            self.text.setAccessibleName(f"Content of {name}")
            self.view.setCurrentWidget(self.text)
            say(self.shown, name)
            return
        plot, _f, page = plan.plots[name]
        no = self.picture
        self.image.clear()
        self.view.setCurrentWidget(self.image)
        say(self.shown, f"{name}: drawing…")

        def done(png: bytes) -> None:
            if no != self.picture:
                return
            pix = QPixmap()
            pix.loadFromData(png)
            self.image.set_image(pix)
            self.image.setAccessibleDescription(plot.alt)
            say(self.shown, name + (f" (page 1 of {plot.pages})" if page is None and plot.pages > 1 else ""))

        self._io(lambda: plot.render("png", page or 0, DPI), done,
                 lambda msg: say(self.shown, f"{name} could not be drawn: {msg}") if no == self.picture else None)

    # ---- export ----------------------------------------------------------------------------------------------------------
    def _bars(self) -> None:
        """Which controls can be used now."""
        why = ("" if self.plan is not None else "The preview is being prepared.") or (
            "" if self.folder is not None else "Choose a folder first.")
        self.go.setEnabled(not self.busy and not why)
        self.go.setToolTip(why)
        self.go.setAccessibleDescription(why)
        self.stop.setVisible(self.busy)
        self.bar.setVisible(self.busy)
        for w in (*self.fields.values(), self.numbers, *self.formats.values(), self.choose):
            w.setEnabled(not self.busy)
        self.where.setText(f"A new folder will be made in {self.folder}. Existing files stay as they are." if self.folder else
                           "No folder is chosen yet.")

    def _choose(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Folder for the export", str(self.folder or ""))
        if folder:
            self.folder = Path(folder)
        self._bars()

    def _export(self) -> None:
        if self.busy or self.plan is None or self.folder is None:
            return
        if not still(self.state, self.ctx):
            say(self.note, "Not exported. The project or its data changed while this window was open. Close it and start again.",
                announce=True)
            return
        project, plan, folder = self.state.project, self.plan, self.folder
        try:
            MX.require_current(project, plan.result)
        except MX.ExportError as e:
            say(self.note, str(e), announce=True)
            return
        if MF.fields_of(project) != plan.fields:
            MF.set_fields(project, plan.fields)
            self.state.dirty = True
        stop = self.stop_flag = threading.Event()
        self.busy = True
        self.paths = []
        self.show_folder.hide()
        self.bar.setRange(0, plan.steps + 1)     # the last step writes the files
        self.bar.setValue(0)
        say(self.note, "Exporting…")
        self._bars()
        self.stop.setFocus()

        def tell(done: int, pages: int) -> bool:
            if stop.is_set():
                return False
            self.drawn.emit(done, pages)
            return True

        def finished(paths: list[Path]) -> None:
            self.paths = paths
            root = paths[-1].parent              # the inventory is in the top folder
            self.paths.sort(key=lambda p: p.parent != root)
            names = [p.relative_to(root).as_posix() for p in paths]
            self._ended(f"Exported {len(names)} files to the new folder\n{root}\n" + ", ".join(names))
            self.show_folder.show()
            self.show_folder.setFocus()

        def failed(msg: str) -> None:
            self._ended(msg if msg.startswith(("Not exported", "Stopped")) else f"Not exported. {msg}")
            self.go.setFocus()

        self._io(lambda: MX.export_publication(project, plan.result.id, folder, include_data=plan.include_data, prepared=plan,
                                               progress=tell), finished, failed)

    def _progress(self, done: int, pages: int) -> None:
        if not self.busy or self.stop_flag.is_set():
            return
        self.bar.setValue(done)
        say(self.note, f"Drawing the figures: {done} of {pages} pages." if done < pages else "Writing the files.")
        if done and done % COLLECT == 0:         # what the drawing left behind, on this thread
            gc.collect()

    def _stop(self) -> None:
        self.stop_flag.set()
        self.stop.setEnabled(False)
        say(self.note, "Stopping after the present page…", announce=True)

    def _ended(self, text: str) -> None:
        self.busy = False
        self.stop.setEnabled(True)
        self._bars()
        say(self.note, text, announce=True)

    def reject(self) -> None:
        """Closing stops a running export; nothing is left behind."""
        self.stop_flag.set()
        self.timer.stop()
        self.request += 1
        self.picture += 1
        super().reject()
