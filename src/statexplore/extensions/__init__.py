"""v1.6.0 registration hooks: per-workstream registry modules (docs/v1.6.0/EXTENDING.md).

Every module ``statexplore/extensions/ws_<name>.py`` is discovered here (sorted by name) and may define any of the
hook attributes in HOOKS. A workstream adds its analyses, typed kinds, refusal ids, routes, simulations and GUI pages
in ITS OWN module, so parallel workstreams never edit the same lines of the shared lists (builders.SPECS,
registry.NEW_KEYS / UI_REFUSALS, typed_adapters.ADAPTERS, viz.payload._ADAPT, teaching_library.schema.SIM_IDS,
export.edu_code_routes, gui.main_window SECTIONS).

Rules (enforced, fail closed with ExtensionError):
- A hook value is the data itself, or a zero-argument callable returning it. Hooks marked ``import_time`` are read
  while a shared module is being imported: they must be plain data (no callable), and a ws module's top-level imports
  must stay light (standard library, ``statexplore.extensions``, ``statexplore.core.refusals``) -- import application
  modules inside the callables.
- A key / id / title contributed by an extension must be new: it may not repeat an inherited entry or another
  extension's entry. Nothing inherited is ever replaced.
- A module that fails to import is a program defect and raises; it is never skipped silently.
"""
from __future__ import annotations

import importlib
import pkgutil
from dataclasses import dataclass
from types import ModuleType
from typing import Any, Callable, Iterable, Mapping

PREFIX = "ws_"


class ExtensionError(RuntimeError):
    """A registration hook is malformed or collides with an inherited or another extension's entry."""


@dataclass(frozen=True)
class Hook:
    name: str
    kind: str            # "list" | "dict" | "set" | "routes" (callable(Route) -> list[Route]) | "pages"
    consumer: str        # where the merged value is used
    import_time: bool    # read during the consumer module's import: plain data only


HOOKS: Mapping[str, Hook] = {h.name: h for h in (
    Hook("ANALYSIS_SPECS", "list", "analysis.builders.SPECS (AnalysisSpec)", False),
    Hook("CAPABILITIES", "dict", "core.registry typed configurations (key -> Capability)", False),
    Hook("NEW_KEYS", "set", "core.registry.NEW_KEYS", True),
    Hook("PREDICTION_KEYS", "set", "core.registry.PREDICTION_KEYS", True),
    Hook("TYPED_KINDS", "dict", "core.typed_result schema 0.12 kinds (kind -> TypedKind)", False),
    Hook("VIZ_ADAPTERS", "dict", "viz.payload._ADAPT (panel type -> fit function)", False),
    Hook("SIM_IDS", "list", "teaching_library.schema.SIM_IDS", True),
    Hook("TEACHING_ROUTES", "list", "teaching_library.routes.all_routes (route ids)", False),
    Hook("EDU_CODE_ROUTES", "routes", "export.edu_code_routes.routes (callable(Route) -> list[Route])", False),
    # v1.7.0 (integ, REC7-01): education-code routes of v1.7.0 workspaces, kept out of the v1.6.0 hook above
    Hook("V170_EDU_CODE_ROUTES", "routes", "export.edu_code_routes.v170_routes (callable(Route) -> list[Route])",
         False),
    Hook("REFUSALS", "dict", "core.refusals (id -> (reason, alternative))", True),
    Hook("UI_REFUSALS", "dict", "core.registry.UI_REFUSALS (id -> what is refused)", True),
    Hook("GUI_PAGES", "pages", "gui.main_window SECTIONS / pages (PageEntry)", True),
)}


@dataclass(frozen=True)
class PageEntry:
    """A workspace page: sidebar/Go-menu `title`, inserted after the section `after`; `factory` is
    "module.path:Callable" called with the AppState; `panel` optional (result pane index, share, preferred widths)
    for the responsive list / options / result layout (main_window.PANEL_PAGES)."""
    title: str
    factory: str
    after: str
    panel: tuple[int, float, tuple[int, ...]] | None = None

    def make(self, state: Any) -> Any:
        mod, _, attr = self.factory.partition(":")
        return getattr(importlib.import_module(mod), attr)(state)


_MODULES: list[ModuleType] | None = None


def modules() -> list[ModuleType]:
    """The discovered ws_* registry modules, sorted by name (deterministic order)."""
    global _MODULES
    if _MODULES is None:
        names = sorted(m.name for m in pkgutil.iter_modules(__path__) if m.name.startswith(PREFIX))
        _MODULES = [importlib.import_module(f"{__name__}.{n}") for n in names]
        for m in _MODULES:
            unknown = [a for a in vars(m) if a.isupper() and a not in HOOKS and not a.startswith("_")]
            if unknown:
                raise ExtensionError(f"{m.__name__}: unknown hook attribute(s) {unknown}; known hooks: {sorted(HOOKS)}")
    return _MODULES


def _values(name: str) -> list[tuple[str, Any]]:
    hook = HOOKS[name]
    out = []
    for m in modules():
        if not hasattr(m, name):
            continue
        v = getattr(m, name)
        if callable(v) and hook.kind != "routes":
            if hook.import_time:
                raise ExtensionError(f"{m.__name__}.{name} is read at import time: give plain data, not a callable")
            v = v()
        out.append((m.__name__.rsplit(".", 1)[-1], v))
    return out


def extend_dict(name: str, base: Mapping[str, Any]) -> dict[str, Any]:
    """`base` plus every extension's entries of the dict hook `name`; a repeated key raises ExtensionError."""
    out = dict(base)
    owner = {k: "inherited" for k in base}
    for mod, d in _values(name):
        if not isinstance(d, Mapping):
            raise ExtensionError(f"{mod}.{name} must be a mapping")
        for k, v in d.items():
            if k in owner:
                raise ExtensionError(f"{name}: {k!r} from {mod} collides with {owner[k]}")
            owner[k] = mod
            out[k] = v
    return out


def extend_list(name: str, base: Iterable[Any], key: Callable[[Any], Any] = lambda x: x) -> list[Any]:
    """`base` plus every extension's items of the list/set hook `name` (in module order); a repeated key raises."""
    out = list(base)
    owner = {key(x): "inherited" for x in out}
    for mod, items in _values(name):
        if isinstance(items, (str, bytes, Mapping)):
            raise ExtensionError(f"{mod}.{name} must be a list / tuple / set")
        for x in (sorted(items) if isinstance(items, (set, frozenset)) else items):
            k = key(x)
            if k in owner:
                raise ExtensionError(f"{name}: {k!r} from {mod} collides with {owner[k]}")
            owner[k] = mod
            out.append(x)
    return out


def extension_routes(route_cls: type) -> list[Any]:
    """EDU_CODE_ROUTES of every extension, each called with the Route class."""
    out = []
    for mod, fn in _values("EDU_CODE_ROUTES"):
        if not callable(fn):
            raise ExtensionError(f"{mod}.EDU_CODE_ROUTES must be callable(Route) -> list[Route]")
        out += list(fn(route_cls))
    return out


def pages() -> list[PageEntry]:
    out = extend_list("GUI_PAGES", [], key=lambda p: p.title)
    for p in out:
        if not isinstance(p, PageEntry):
            raise ExtensionError(f"GUI_PAGES entries must be PageEntry, got {type(p).__name__}")
    return out


def sections(base: list[str]) -> list[str]:
    """`base` workspace titles with every extension page inserted after its anchor (in module order). A page may anchor
    after another extension page: pages are placed in passes, each pass in module order, until all are placed."""
    out = list(base)
    titles = {q.title for q in pages()}
    pending = list(pages())
    while pending:
        placed = []
        for p in pending:
            if p.title in out:
                raise ExtensionError(f"GUI_PAGES: page {p.title!r} collides with an existing section")
            if p.after not in out:
                continue
            i = out.index(p.after) + 1
            while i < len(out) and out[i] in titles and out[i] != p.title:
                i += 1                                # several pages after one anchor keep their placement order
            out.insert(i, p.title)
            placed.append(p)
        if not placed:
            p = pending[0]
            raise ExtensionError(f"GUI_PAGES: page {p.title!r} anchors after unknown section {p.after!r}")
        pending = [p for p in pending if p not in placed]
    return out


def reset_for_tests() -> None:
    """Forget the discovered modules (tests that install a temporary ws module)."""
    global _MODULES
    _MODULES = None
