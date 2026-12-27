"""MetaController: the one owner of the syntheses on the Meta-analysis page.

Every view proposes a change through `change()`; a refused change leaves the synthesis as it was. The check is run when a
view asks for it, once per definition and data state. A run gets a snapshot of the data and a number: an answer whose
number is no longer the current one (stopped, replaced, other project) is dropped. Whether a result is current is decided
only by analysis.meta.state.
"""
from __future__ import annotations

import time
from dataclasses import replace
from typing import Any

from PySide6.QtCore import QObject, QTimer, Signal

from ...analysis.meta import check as CK
from ...analysis.meta import engine as E
from ...analysis.meta import state as S
from ...analysis.meta.model import Synthesis
from ...analysis.meta.refusals import MetaRefused
from ...analysis.sem.engine import snapshot
from ..isolation import bound, capture
from . import decisions as D
from .wording import finding

STOPPED = "Stopped. No result was recorded. Your draft is unchanged, and you can run it again."
SLOT_KEY = "meta_synthesis_id"
CHANGED_RUNNING = "the definition or the data changed while the analysis ran"


class MetaController(QObject):
    changed = Signal(str)              # the synthesis, its data or the selected slot changed (source)
    slots_changed = Signal()
    refused = Signal(str)              # a change was refused; nothing changed
    run_changed = Signal()             # started, stopped or finished
    result_ready = Signal(object)      # a run of the selected synthesis gave an answer
    run_message = Signal(str)

    def __init__(self, state: Any, parent: Any = None):
        super().__init__(parent)
        self.state = state
        self.slot: S.MetaSlot | None = None
        self.broken: Any = None                  # the selected saved synthesis that cannot be read
        self._damaged: dict[str, str] = {}       # result id -> why it cannot be read, or ""
        self._last: dict[str, Any] = {}          # slot id -> last answer of this session (also a withheld one)
        self._late: set[str] = set()             # results whose definition or data changed while they ran
        self._deleted: tuple[int, S.MetaSlot] | None = None
        self._check: tuple[Any, Any] | None = None
        self._run, self._task = 0, None
        self.running: S.MetaSlot | None = None
        self.started = 0.0
        self.stage = ""
        state.project_changed.connect(self._project_changed)
        state.metadata_changed.connect(self._data_changed)
        self._project_changed()

    # ---- access ----------------------------------------------------------------------------------------------------------
    @property
    def dataset(self) -> Any:
        return self.state.dataset

    @property
    def store(self) -> S.MetaStore | None:
        p = self.state.project
        if p is None:
            return None
        if getattr(p, "meta", None) is None:
            p.meta = S.MetaStore()
        return p.meta

    @property
    def syn(self) -> Synthesis:
        """The selected synthesis; an untouched draft when none exists yet."""
        return self.slot.synthesis if self.slot is not None else Synthesis()

    def _data_changed(self) -> None:
        self._relink()
        self.changed.emit("data")

    def _project_changed(self) -> None:
        if self.running is not None:             # its answer belongs to the project that was closed
            self._end_run(cancel=True)
        self.slot, self._last, self._late, self._deleted, self._check = None, {}, set(), None, None
        self.broken, self._damaged = None, {}
        st = self.store
        if st is not None and st.slots:
            self.slot = st.slots[0]
        self.slots_changed.emit()
        self.changed.emit("project")

    # ---- edits -------------------------------------------------------------------------------------------------------------
    def change(self, source: str = "edit", **kw: Any) -> bool:
        """Change settings. Confirmations that no longer fit are withdrawn with it (decisions.changed)."""
        try:
            new = self.syn.with_(**D.changed(self.syn, kw))
        except MetaRefused as e:
            return self._refuse(e)
        return self.set(new, source)

    def set(self, new: Synthesis, source: str = "edit") -> bool:
        st = self.store
        if st is None or self.dataset is None:
            self.refused.emit("Open a dataset first.")
            return False
        try:
            new.validate()
        except MetaRefused as e:
            return self._refuse(e)
        if new.to_dict() == self.syn.to_dict():
            return True
        if self.slot is None:
            self.slot = st.add(S.MetaSlot(self.syn, self._name("Synthesis")))
            self.slots_changed.emit()
        self.slot.set(new)
        self._touch(source)
        return True

    def _refuse(self, e: MetaRefused) -> bool:
        self.refused.emit(f"Not changed. {e.reason}" + (f": {e.detail}" if e.detail else "") + ".")
        return False

    def _touch(self, source: str) -> None:
        self._deleted = None
        self.state.dirty = True
        self._relink()
        self.refused.emit("")
        self.changed.emit(source)

    def can_undo(self) -> bool:
        return self._deleted is not None or bool(self.slot and self.slot.undo_stack)

    def undo(self) -> bool:
        """Take back the last change of this synthesis, or a deletion that nothing has followed."""
        if self._deleted is not None and self.store is not None:
            i, slot = self._deleted
            self.store.slots.insert(i, slot)
            self.slot = slot
            self.slots_changed.emit()
        elif self.slot is None or self.slot.undo() is None:
            return False
        self._touch("undo")
        return True

    # ---- saved syntheses ---------------------------------------------------------------------------------------------------
    def _name(self, base: str) -> str:
        names = {s.name for s in (self.store.slots if self.store else [])}
        i = len(names) + 1
        while f"{base} {i}" in names:
            i += 1
        return f"{base} {i}"

    def unreadable(self) -> list[Any]:
        """Saved syntheses that this version cannot read (name, reason). They are kept as they are."""
        return list(getattr(self.store, "unreadable", None) or [])

    def select_broken(self, i: int) -> None:
        self.broken = self.unreadable()[i]
        self.refused.emit("")
        self.changed.emit("select")

    def delete_broken(self) -> None:
        if self.broken is not None:
            self.store.remove_unreadable(self.broken.id)
            self.broken = None
            self.slots_changed.emit()
            self._touch("select")

    def _add(self, slot: S.MetaSlot) -> None:
        self.broken = None
        self.slot = self.store.add(slot)
        self.slots_changed.emit()
        self._touch("select")

    def new(self) -> None:
        if self.store is not None and self.dataset is not None:
            self._add(S.MetaSlot(Synthesis(), self._name("Synthesis")))

    def copy(self) -> None:
        if self.slot is not None:
            names, name, i = {s.name for s in self.store.slots}, f"{self.slot.name} (copy)", 2
            while name in names:
                name, i = f"{self.slot.name} (copy {i})", i + 1
            self._add(self.slot.copy(name))

    def rename(self, name: str) -> None:
        name = " ".join(name.split())
        if self.slot is not None and name and name != self.slot.name:
            self.slot.name = name
            self.slots_changed.emit()
            self._touch("rename")

    def delete(self) -> None:
        if self.slot is None or self.running is self.slot:
            return
        i, gone = self.store.slots.index(self.slot), self.slot
        self.store.remove(gone.id)
        self.slot = self.store.slots[min(i, len(self.store.slots) - 1)] if self.store.slots else None
        self.slots_changed.emit()
        self._touch("select")
        self._deleted = (i, gone)
        self.changed.emit("select")

    def select(self, sid: str) -> None:
        st = self.store
        hit = next((s for s in st.slots if s.id == sid), None) if st else None
        if hit is not None and (hit is not self.slot or self.broken is not None):
            self.slot, self.broken = hit, None
            self.refused.emit("")
            self.changed.emit("select")

    # ---- check ---------------------------------------------------------------------------------------------------------------
    def check(self) -> tuple[CK.Check | None, MetaRefused | None]:
        """(check, None), or (None, why the table cannot be read yet)."""
        ds = self.dataset
        if ds is None:
            return None, None
        # the question is part of a result's identity, but not of the check
        key = (replace(self.syn, question={}, notes="").model_hash(), self.state.context(), id(ds))
        if self._check is None or self._check[0] != key:
            try:
                out: Any = (CK.run(ds, self.syn), None)
            except MetaRefused as e:
                out = (None, e)
            self._check = (key, out)
        if self._check[1][0] is not None:
            self._check[1][0].synthesis = self.syn
        return self._check[1]

    # ---- running ------------------------------------------------------------------------------------------------------------
    def why_not_run(self) -> str:
        """The reason the analysis cannot start now; "" when it can."""
        if self.dataset is None:
            return "Open a dataset first."
        if self.running is not None:
            return "An analysis is running. Stop it first, or wait for its result."
        ck, ref = self.check()
        if ref is not None:
            return f"{ref.reason}: {names_of(ref)}. {ref.alternative[0].upper()}{ref.alternative[1:]}."
        n = len(ck.blockers())
        if n:
            return f"{n} {'finding needs' if n == 1 else 'findings need'} a choice. First: {finding(ck.blockers()[0], self.syn)}"
        return ""

    def run(self) -> bool:
        if self.why_not_run():
            return False
        slot, syn = self.slot, self.slot.synthesis
        snap = snapshot(self.dataset)            # the R thread never reads the live dataset
        ctx = capture(self.state)
        self._run += 1
        no, self.running, self.started, self.stage = self._run, slot, time.monotonic(), "Waiting for R"

        def work(session: Any) -> Any:
            if no == self._run:
                self.stage = "Calculating in R"
            return E.fit(session, snap, syn)

        def done(out: Any) -> None:
            if no == self._run:
                self._end_run()
                self._finished(slot, syn, *out)

        def failed(msg: str) -> None:
            if no == self._run:
                self._end_run()
                self.run_message.emit(STOPPED if msg.startswith("Cancelled by the user") else
                                      f"No result: {msg} Your draft is unchanged.")

        self._task = self.state.run_r(work, bound(self.state, ctx, done), bound(self.state, ctx, failed))
        self.run_changed.emit()
        return True

    def stop(self) -> None:
        if self.running is not None:
            self._end_run(cancel=True)
            self.run_message.emit(STOPPED)

    def _end_run(self, cancel: bool = False) -> None:
        task, self._task, self.running, self.stage = self._task, None, None, ""
        self._run += 1                           # whatever still arrives from the ended run is not ours any more
        self.run_changed.emit()
        if cancel and task is not None:          # the page shows the stop first: ending R can take a moment
            QTimer.singleShot(0, self, lambda: self.state.cancel_r(task))

    def _finished(self, slot: S.MetaSlot, syn: Synthesis, result: Any, artifacts: dict[str, bytes]) -> None:
        result.values[SLOT_KEY] = slot.id        # the history of a synthesis: its own results only
        self.state.add_result(result, artifacts)
        try:
            slot.record_fit(result, self.dataset)
        except MetaRefused:
            self._late.add(result.id)            # kept as an earlier result, never as the current one
        self._last[slot.id] = result
        self.state.dirty = True
        c = (result.values or {}).get("meta") or {}
        ok = c.get("state") in ("fitted", "single")
        self.run_message.emit("Finished. The result is in the Interpret step." if ok else
                              "R has answered, but there is no result to show. The reason is in the Interpret step.")
        if slot is self.slot:
            self.result_ready.emit(result)

    # ---- results -------------------------------------------------------------------------------------------------------------
    def result(self) -> Any:
        """The last answer for this synthesis: of this session, else the recorded one of the project."""
        if self.slot is None or self.state.project is None:
            return None
        old = self.history()
        last = self._last.get(self.slot.id) or next(iter(old), None)
        if last is not None and self.status(last).state == "stale":
            return next((r for r in old if self.status(r).current), last)
        return last

    def _relink(self) -> None:
        """After an undo or a change back: an earlier result of exactly this definition and data is the current one again."""
        if self.slot is None or self.dataset is None or self.slot.status(self.dataset).current:
            return
        want = self.slot.synthesis.model_hash()
        for r in self.history():
            if not self.damaged(r) and r.values["meta"].get("model_hash") == want:
                try:
                    if self.slot.record_fit(r, self.dataset):        # checks definition, data and engine
                        self._late.discard(r.id)
                        return
                except MetaRefused:
                    continue

    def damaged(self, result: Any) -> str:
        """Why a stored result cannot be read; "" when it can."""
        if result.id not in self._damaged:
            self._damaged[result.id] = S.readable(result)
        return self._damaged[result.id]

    def history(self) -> list[Any]:
        """Every kept answer of this synthesis, newest first."""
        p = self.state.project
        if self.slot is None or p is None:
            return []
        rid = (self.slot.fitted or {}).get("result_id")
        return [r for r in reversed(p.results) if r.id == rid or (r.values or {}).get(SLOT_KEY) == self.slot.id]

    def status(self, result: Any) -> S.Status:
        """current | stale | unfitted (an answer without estimates, or one that cannot be read), with the reasons."""
        if self.damaged(result):
            return S.Status("unfitted", (self.damaged(result),))
        c = (getattr(result, "values", None) or {}).get("meta") or {}
        if c.get("state") not in ("fitted", "single"):
            return S.Status("unfitted", ((c.get("refusal") or {}).get("reason", "no estimates"),))
        if result.id in self._late:
            return S.Status("stale", (CHANGED_RUNNING,))
        if self.slot is None or (self.slot.fitted or {}).get("result_id") != result.id:
            return S.Status("stale", ("an earlier result of this synthesis",))
        return self.slot.status(self.dataset)

    def seen_results(self) -> bool:
        """Were pooled results of any synthesis of this project shown before? Later exclusions are then post hoc."""
        p = self.state.project
        return p is not None and any(
            isinstance(c := (r.values or {}).get("meta"), dict) and c.get("state") == "fitted" for r in p.results)


def names_of(ref: MetaRefused) -> str:
    """The detail of a refusal with role ids replaced by their names."""
    from .wording import ROLE_TEXT

    return "; ".join(ROLE_TEXT.get(x, x) for x in ref.facts.get("roles") or [ref.detail]) or "see the Map step"
