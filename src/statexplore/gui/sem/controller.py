"""SemController: the single owner of CFA / SEM model edits in the GUI.

Every view (builder, diagram, syntax) proposes a complete SemModel through `apply()`. The proposal is validated by the
foundation (model.validate structure checks, then binding.bind dataset checks when a dataset is open); only a valid
model reaches `SemSlot.set_model`. A refusal (typed SemRefused) changes nothing: the previous valid model stays, and
the `refused` signal carries the typed reason for the view that proposed it.

Fitted state is never tracked here: `SemSlot.status(ds)` / `state.result_current` (analysis.sem.state) decide whether
a shown result is current; any model or data change makes it stale until a successful refit.
"""
from __future__ import annotations

from dataclasses import replace
from typing import Any

from PySide6.QtCore import QObject, Signal

from ...analysis.sem import engine as E
from ...analysis.sem import state as S
from ...analysis.sem.binding import bind
from ...analysis.sem.model import SemModel
from ...analysis.sem.refusals import SemRefused
from ...analysis.sem.syntax import edit as syntax_edit
from ...analysis.sem.syntax import parse as syntax_parse
from ..isolation import STALE_NOTE, bound, capture

STALE_CANCELLED = ("Cancelled by the user: the run belonged to the previously open project; no result was recorded and "
                   "nothing was added to this project.")
SETTINGS_KEY = "sem_page"          # project.settings entry: the selected model slot (presentation state)


class SemController(QObject):
    model_changed = Signal(str)        # source: builder | diagram | syntax | undo | redo | select | project | new
    refused = Signal(object, str)      # (SemRefused, source): the proposal was refused, the previous model is intact
    status_changed = Signal()          # fitted / stale state may have changed (model, data or a fit)
    slots_changed = Signal()
    fit_started = Signal()
    fit_finished = Signal(object, bool, object)  # (AnalysisResult, recorded as the slot's current fit, its SemSlot)
    fit_failed = Signal(str)
    analysis_finished = Signal(str, object)   # v170/integ: ("invariance" | "nested", AnalysisResult)
    analysis_failed = Signal(str, str)
    analysis_started = Signal(str)

    def __init__(self, state: Any):
        super().__init__()
        self.state = state
        self.slot: S.SemSlot | None = None
        self._redo: dict[str, list[SemModel]] = {}
        self._last: dict[str, Any] = {}           # slot id -> last result produced in this session (any status)
        self._unbound: dict[str, str] = {}        # result id -> why it was not bound as a current fit
        self.fitting = False
        self._runs: list[Any] = []                # this page's R tasks (fits, invariance, nested), for cancel()
        self.last_refusal: SemRefused | None = None
        state.project_changed.connect(self._project_changed)
        state.metadata_changed.connect(self.status_changed.emit)
        self._project_changed()

    # ---- accessors ----------------------------------------------------------------------------------------------
    @property
    def project(self) -> Any:
        return self.state.project

    @property
    def dataset(self) -> Any:
        return self.state.dataset

    @property
    def store(self) -> S.SemStore | None:
        return getattr(self.project, "sem", None) if self.project is not None else None

    @property
    def model(self) -> SemModel | None:
        return self.slot.model if self.slot is not None else None

    def slots(self) -> list[S.SemSlot]:
        return list(self.store.slots) if self.store is not None else []

    # ---- project -------------------------------------------------------------------------------------------------
    def _project_changed(self) -> None:
        self.slot, self._redo, self._last, self.last_refusal, self._unbound = None, {}, {}, None, {}
        st = self.store
        if st is not None and st.slots:
            sel = (self.project.settings.get(SETTINGS_KEY) or {}).get("selected")
            self.slot = next((s for s in st.slots if s.id == sel), st.slots[0])
        self.slots_changed.emit()
        self.model_changed.emit("project")
        self.status_changed.emit()

    def _remember_selection(self) -> None:
        if self.project is not None:
            self.project.settings[SETTINGS_KEY] = {"selected": self.slot.id if self.slot else None}

    def _changed(self, source: str) -> None:
        self.state.dirty = True
        self.model_changed.emit(source)
        self.status_changed.emit()

    # ---- validation and edits --------------------------------------------------------------------------------------
    def validate(self, model: SemModel) -> SemModel:
        """Structure checks, then (with an open dataset) name resolution + dataset checks. Returns the model with
        display names resolved to dataset variable names; raises SemRefused."""
        model = model.validate()
        if self.dataset is not None:
            model = replace(bind(model, self.dataset).model, meta=dict(model.meta))
        return model

    def apply(self, model: SemModel, source: str) -> bool:
        """Make `model` the current model (a new slot when none is selected). False on refusal: nothing changed."""
        if self.project is None:
            self._refuse(SemRefused("sem.model.empty", "open a dataset or project first"), source)
            return False
        try:
            model = self.validate(model)
            if self.slot is None:
                slot = S.SemSlot(model, name=self._new_name("Model"))
                self.store.add(slot)
                self.slot = slot
                self._remember_selection()
                self.slots_changed.emit()
            else:
                before = (self.slot.model.model_hash(), self.slot.model.meta)
                self.slot.set_model(model)
                if (self.slot.model.model_hash(), self.slot.model.meta) == before:
                    self.last_refusal = None
                    return True                                  # nothing changed (no undo step, no stale)
                self._redo.pop(self.slot.id, None)
        except SemRefused as e:
            self._refuse(e, source)
            return False
        self.last_refusal = None
        self._changed(source)
        return True

    def report_refusal(self, e: SemRefused, source: str) -> None:
        """A view could not even build its proposal (typed reason shown; nothing changed)."""
        self._refuse(e, source)

    def _refuse(self, e: SemRefused, source: str) -> None:
        self.last_refusal = e
        self.refused.emit(e, source)

    def edit_syntax(self, text: str) -> bool:
        """Parse the allowlist syntax (never executed) and apply it; options and meta of the current model are kept."""
        try:
            model = syntax_edit(self.model, text) if self.model is not None else syntax_parse(text)
        except SemRefused as e:
            self._refuse(e, "syntax")
            return False
        return self.apply(model, "syntax")

    def edit_params(self, fn: Any, source: str) -> bool:
        """Apply `fn(params: list) -> list` to the current model's parameters (diagram edits)."""
        base = self.model or SemModel()
        try:
            params = tuple(fn(list(base.params)))
            model = replace(base, params=params)
        except SemRefused as e:
            self._refuse(e, source)
            return False
        return self.apply(model, source)

    def can_undo(self) -> bool:
        return bool(self.slot and self.slot.undo_stack)

    def can_redo(self) -> bool:
        return bool(self.slot and self._redo.get(self.slot.id))

    def undo(self) -> bool:
        if not self.can_undo():
            return False
        cur = self.slot.model
        self.slot.undo()
        self._redo.setdefault(self.slot.id, []).append(cur)
        self._changed("undo")
        return True

    def redo(self) -> bool:
        if not self.can_redo():
            return False
        m = self._redo[self.slot.id].pop()
        try:
            self.slot.set_model(m)            # it was valid when it was current; set_model re-checks the structure
        except SemRefused as e:
            self._refuse(e, "redo")
            return False
        self._changed("redo")
        return True

    # ---- slots (model versions) ------------------------------------------------------------------------------------
    def _new_name(self, base: str) -> str:
        names = {s.name for s in self.slots()}
        i = len(names) + 1
        while f"{base} {i}" in names:
            i += 1
        return f"{base} {i}"

    def new_model(self) -> None:
        """Start an empty draft; the first valid edit creates a new slot (an empty model is never a slot)."""
        self.slot = None
        self._remember_selection()
        self.model_changed.emit("new")
        self.status_changed.emit()

    def select(self, slot_id: str | None) -> None:
        st = self.store
        if st is None:
            return
        self.slot = next((s for s in st.slots if s.id == slot_id), None)
        self._remember_selection()
        self.model_changed.emit("select")
        self.status_changed.emit()

    def compare_copy(self) -> S.SemSlot | None:
        """Duplicate the current model version (no fit of its own) and select the copy for editing."""
        if self.slot is None or self.store is None:
            return None
        base = self.slot.name
        names = {s.name for s in self.slots()}
        k = 1
        while f"{base} (copy {k})" in names:
            k += 1
        import copy as _copy

        model = replace(self.slot.model, meta=_copy.deepcopy(self.slot.model.meta))   # no shared meta (review G-10)
        copy = self.store.add(S.SemSlot(model, f"{base} (copy {k})"))
        self.slot = copy
        self._remember_selection()
        self.slots_changed.emit()
        self._changed("select")
        return copy

    def rename(self, name: str) -> None:
        if self.slot is not None and name.strip() and name.strip() != self.slot.name:
            self.slot.name = name.strip()
            self.state.dirty = True
            self.slots_changed.emit()

    # ---- fit state --------------------------------------------------------------------------------------------------
    def status(self) -> S.SlotStatus:
        if self.slot is None:
            return S.SlotStatus("unfitted")
        return self.slot.status(self.dataset)

    def result_of(self, slot: S.SemSlot | None = None) -> Any:
        """The result shown for a slot: its bound fit (current or now stale), else the last result of this session."""
        slot = slot or self.slot
        if slot is None or self.project is None:
            return None
        if slot.fitted is not None:
            r = next((r for r in self.project.results if r.id == slot.fitted.result_id), None)
            last = self._last.get(slot.id)
            if last is not None and (r is None or last is not r):
                return last                     # a later attempt (refused / failed / stale fit) of this session
            if r is not None:
                return r
        return self._last.get(slot.id)

    def result_status(self, result: Any) -> S.SlotStatus:
        """Current-ness of a result shown for the SELECTED model version: current only when it is that version's
        current fit (foundation SemSlot.result_status); a fit bound to another version, or one that was never bound
        (the model or the data changed while it ran), is a previous result with the concrete reason."""
        c = (getattr(result, "values", None) or {}).get("sem") or {}
        if c.get("state") != "fitted":
            return S.SlotStatus("unfitted", (f"no estimates: the fit was {c.get('state') or 'not run'}",))
        store = self.store or S.SemStore()
        owner = store.slot_of_result(result.id)
        slot = self.slot
        if owner is not None and owner is not slot:
            return S.SlotStatus("stale", (f"a result of the model version {owner.name!r}, not of the selected one",))
        if owner is not None:
            return owner.result_status(result, self.dataset)
        reasons = S.compare_identity(c.get("model_hash", ""), c.get("data_identity") or {}, slot.model,
                                     self.dataset) if slot is not None else ()
        if result.id in self._unbound:
            reasons = tuple(reasons) + (self._unbound[result.id],)
        return S.SlotStatus("stale", reasons or ("a previous result: not this model version's current fit",))

    def export_guard(self, result: Any) -> None:
        """Raises SemRefused (sem.state.stale) when `result` is not the current fit of an unchanged model."""
        S.export_guard(self.project, [result])

    # ---- fitting (background, cancellable through AppState.cancel_r) ----------------------------------------------------
    def fit(self) -> bool:
        slot, ds = self.slot, self.dataset
        if slot is None or ds is None or self.fitting:
            return False
        model = slot.model
        from ...analysis.sem.binding import data_identity

        snap = E.snapshot(ds)                    # v170/integ: the R thread reads this copy, never the live dataset
        ident = data_identity(snap)              # the data the fit was requested for
        self.fitting = True
        self.fit_started.emit()

        title = f"{slot.name}: CFA / SEM ({model.options.estimator})"
        ev = None
        if model.options.bootstrap:            # v170/integ: the cancellable bootstrap route (group C)
            import threading

            from ...analysis.sem import bootstrap as BS

            ev = threading.Event()             # the task's own token: BS.fit watches it while R runs
            run = lambda s: BS.fit(s, snap, model, cancel=ev, title=title)      # noqa: E731
        else:
            run = lambda s: E.fit(s, snap, model, title=title)                  # noqa: E731
        self._submit(run, lambda out: self._fit_done(out, slot, model, ident), self._fit_error, cancel=ev)
        return True

    def _submit(self, fn: Any, done: Any, failed: Any, cancel: Any = None) -> None:
        """Run `fn` on the R thread for the open project and keep its task, so that `cancel` stops exactly the runs of
        this page. A run cancelled before its result was accepted reports a cancellation (AppState.run_r)."""
        ctx = capture(self.state)
        mine: list[Any] = []

        def stale() -> None:                   # the project changed meanwhile: nothing is added to the open one
            failed(STALE_CANCELLED if any(t.cancelled for t in mine) else STALE_NOTE)

        mine.append(self.state.run_r(fn, bound(self.state, ctx, done, stale), bound(self.state, ctx, failed, stale),
                                     **({"cancel": cancel} if cancel is not None else {})))
        self._runs = [t for t in self._runs if t in self.state._r_tasks] + mine

    def _fit_done(self, out: Any, slot: S.SemSlot, model: SemModel, requested: dict | None = None) -> None:
        self.fitting = False
        result, artifacts = out
        self.state.add_result(result, artifacts)
        recorded = False
        c = (result.values or {}).get("sem") or {}
        from ...analysis.sem.binding import data_identity

        if requested is not None and (c.get("data_identity") != requested or
                                      data_identity(self.dataset) != requested):
            # the data changed while the fit ran (whatever the worker read): never bound as the current fit
            self._unbound[result.id] = "the data changed while the fit ran (refit on the current data)"
        elif slot.model.model_hash() == model.model_hash():
            try:
                recorded = slot.record_fit(result, self.dataset)
            except SemRefused:               # the data changed while the fit ran: kept as a previous result
                recorded = False
        self._last[slot.id] = result
        if recorded:
            self.state.dirty = True
        self.fit_finished.emit(result, recorded, slot)
        self.status_changed.emit()

    def _fit_error(self, msg: str) -> None:
        self.fitting = False
        self.status_changed.emit()
        self.fit_failed.emit(msg)                # last: the page shows why the fit did not complete

    def cancel(self) -> None:
        """Stop this page's runs in whatever phase they are; runs of other pages are not touched."""
        for t in self._runs:
            self.state.cancel_r(t)

    def can_cancel(self) -> bool:
        return any(self.state.can_cancel(t) for t in self._runs)

    def stopping(self) -> bool:
        """A run of this page was cancelled and its thread has not ended yet."""
        return any(t in self.state._r_tasks and t.cancelled for t in self._runs)

    # ---- v170/integ: group B / C / D actions -------------------------------------------------------------------------
    def new_version(self, model: SemModel, name: str, source: str) -> S.SemSlot | None:
        """Validate `model` and add it as a NEW model version (slot), selected; the current version is unchanged."""
        if self.store is None:
            self._refuse(SemRefused("sem.model.empty", "open a dataset or project first"), source)
            return None
        try:
            model = self.validate(model)
        except SemRefused as e:
            self._refuse(e, source)
            return None
        slot = self.store.add(S.SemSlot(model, self._unique(name)))
        self.slot = slot
        self._remember_selection()
        self.slots_changed.emit()
        self.last_refusal = None
        self._changed(source)
        return slot

    def _unique(self, base: str) -> str:
        names = {s.name for s in self.slots()}
        if base not in names:
            return base
        k = 2
        while f"{base} ({k})" in names:
            k += 1
        return f"{base} ({k})"

    def apply_modification(self, result: Any, row: dict[str, Any], *, confirmed: bool) -> S.SemSlot | None:
        """Group B's confirmed modification (modindex.apply_modification: only confirmed, only from the selected
        version's CURRENT fit, only a row of its list) as a NEW model version; the fitted version is kept, so the
        two can be compared (nested test) after the new one is fitted."""
        from ...analysis.sem import modindex as MI

        slot = self.slot
        if slot is None:
            return None
        probe = S.SemSlot(slot.model, slot.name, fitted=slot.fitted)       # the checks run on a copy of the binding
        try:
            nm = MI.apply_modification(probe, result, self.dataset, row, confirmed=confirmed)
        except SemRefused as e:
            self._refuse(e, "modification")
            return None
        return self.new_version(nm, f"{slot.name} + {nm.meta['modifications'][-1]['parameter']}", "modification")

    def apply_options(self, source: str, **kw: Any) -> bool:
        """Change model options (e.g. bootstrap / seed) through the validated path."""
        if self.model is None:
            return False
        return self.apply(replace(self.model, options=replace(self.model.options, **kw)), source)

    def _background(self, kind: str, fn: Any) -> bool:
        def done(out: Any) -> None:
            res, arts = out if isinstance(out, tuple) else (out, {})
            self.state.add_result(res, arts)
            self.analysis_finished.emit(kind, res)

        self._submit(fn, done, lambda m: self.analysis_failed.emit(kind, m))
        self.analysis_started.emit(kind)
        return True

    def run_invariance(self, spec: Any) -> bool:
        """Group D's invariance / structural-equality sequence of the selected version (one R run, a dataset snapshot
        taken now)."""
        from ...analysis.sem import invariance as I

        if self.slot is None or self.dataset is None:
            return False
        snap, model = E.snapshot(self.dataset), self.slot.model
        return self._background("invariance", lambda s: I.run(s, snap, model, spec))

    def run_nested(self, restricted: S.SemSlot, unrestricted: S.SemSlot) -> bool:
        """Group B's nested comparison of two versions' CURRENT fits (refused unless both are current)."""
        from ...analysis.sem import nested as N

        if self.dataset is None:
            return False
        res = []
        for sl in (restricted, unrestricted):
            r = self.result_of(sl)
            if r is None or not sl.status(self.dataset).current or sl.fitted is None or r.id != sl.fitted.result_id:
                self._refuse(SemRefused("sem.nested.incompatible", f"{sl.name!r} has no current fit: fit both "
                                        "versions on the current data first"), "nested")
                return False
            res.append(r)
        snap = E.snapshot(self.dataset)
        return self._background("nested", lambda s: N.compare(s, snap, res[0], res[1],
                                                              title=f"Nested test: {restricted.name} in "
                                                                    f"{unrestricted.name}"))
