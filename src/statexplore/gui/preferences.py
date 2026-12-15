"""Analysis Builder preferences (W1.09 B-09): favourites, recently run analyses and saved form drafts.

These are PRESENTATION / convenience state, kept apart from statistical identity: nothing here is read by an analysis,
a result, a typed record, a content / view identity or an export, and changing them never re-runs or re-labels a fit.

- Favourites and recents are per-user preferences (QSettings, the application's own settings object), versioned JSON
  under `builder/...`. Keys this version does not know (a newer version's analysis) are kept on disk but not offered.
- Drafts hold a form (analysis key, role assignments, options, analysis-specific treatments) and live in the project's
  presentation settings (`project.settings["builder_drafts"]`): variable names only mean something for that dataset.
  A draft is restored only on an explicit request and is re-validated like any typed form; it never runs by itself.
"""
from __future__ import annotations

import datetime as _dt
import json
from typing import Any

PREFS_SCHEMA = "sx-builder-prefs/1"
DRAFT_SCHEMA = "sx-builder-draft/1"
MAX_RECENTS = 10
DRAFTS_KEY = "builder_drafts"


def _load_list(settings, key: str) -> list[str]:
    raw = settings.value(key, "")
    try:
        doc = json.loads(raw) if isinstance(raw, str) and raw else {}
    except ValueError:
        return []          # a damaged preference is ignored (and replaced on the next change), never fatal
    if not isinstance(doc, dict) or doc.get("schema") != PREFS_SCHEMA or not isinstance(doc.get("items"), list):
        return []
    return [x for x in doc["items"] if isinstance(x, str)]


def _store_list(settings, key: str, items: list[str]) -> None:
    settings.setValue(key, json.dumps({"schema": PREFS_SCHEMA, "items": items}))
    settings.sync()


class BuilderPreferences:
    """Favourites (user order) and recents (most recent first, at most MAX_RECENTS) of analysis keys."""

    FAV = "builder/favourites"
    REC = "builder/recents"

    def __init__(self, settings, known: set[str] | None = None):
        self.settings = settings
        self.known = known

    def _visible(self, items: list[str]) -> list[str]:
        return [k for k in items if self.known is None or k in self.known]

    def favourites(self) -> list[str]:
        return self._visible(_load_list(self.settings, self.FAV))

    def is_favourite(self, key: str) -> bool:
        return key in _load_list(self.settings, self.FAV)

    def toggle_favourite(self, key: str) -> bool:
        """Add or remove `key`; returns the new state."""
        items = _load_list(self.settings, self.FAV)
        on = key not in items
        _store_list(self.settings, self.FAV, items + [key] if on else [k for k in items if k != key])
        return on

    def recents(self) -> list[str]:
        return self._visible(_load_list(self.settings, self.REC))

    def add_recent(self, key: str) -> None:
        items = [key] + [k for k in _load_list(self.settings, self.REC) if k != key]
        _store_list(self.settings, self.REC, items[:MAX_RECENTS])


def make_draft(key: str, variables: dict[str, list[str]], options: dict[str, Any],
               treatments: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    return {"schema": DRAFT_SCHEMA, "analysis": key,
            "variables": {k: [str(n) for n in v] for k, v in variables.items()},
            "options": json.loads(json.dumps(options, default=str)), "treatments": list(treatments or []),
            "saved_at": _dt.datetime.now().isoformat(timespec="seconds")}


def drafts(project) -> dict[str, dict[str, Any]]:
    """The project's readable drafts by analysis key (unknown schema versions are left in place and not offered)."""
    if project is None:
        return {}
    raw = project.settings.get(DRAFTS_KEY) or {}
    if not isinstance(raw, dict):
        return {}
    return {k: d for k, d in raw.items()
            if isinstance(d, dict) and d.get("schema") == DRAFT_SCHEMA and d.get("analysis") == k}


def save_draft(project, draft: dict[str, Any]) -> None:
    store = project.settings.get(DRAFTS_KEY)
    store = dict(store) if isinstance(store, dict) else {}
    store[draft["analysis"]] = draft
    project.settings[DRAFTS_KEY] = store


def delete_draft(project, key: str) -> None:
    store = project.settings.get(DRAFTS_KEY)
    if isinstance(store, dict) and key in store:
        store = dict(store)
        del store[key]
        project.settings[DRAFTS_KEY] = store


# ---- A11 display precision (presentation only: never read by an analysis, a record, an identity or an exact export) ----
DISPLAY_KEY = "display/precision"
DISPLAY_SCHEMA = "sx-display-precision/1"
_DISPLAY_FIELDS = ("mode", "sig", "max_sig", "decimals", "apply_to_exports")


def load_display_policy(settings):
    """The saved display precision policy; a missing, damaged, unknown-schema or invalid value gives the default policy
    (never fatal, never partially applied)."""
    from ..core import numfmt

    raw = settings.value(DISPLAY_KEY, "") if settings is not None else ""
    try:
        doc = json.loads(raw) if isinstance(raw, str) and raw else {}
    except ValueError:
        return numfmt.Policy()
    if not isinstance(doc, dict) or doc.get("schema") != DISPLAY_SCHEMA:
        return numfmt.Policy()
    try:
        pol = numfmt.Policy(**{k: doc[k] for k in _DISPLAY_FIELDS if k in doc})
        numfmt.validate(pol)
    except (TypeError, ValueError):
        return numfmt.Policy()
    return pol


def save_display_policy(settings, policy) -> None:
    from ..core import numfmt

    numfmt.validate(policy)
    settings.setValue(DISPLAY_KEY, json.dumps({"schema": DISPLAY_SCHEMA,
                                               **{k: getattr(policy, k) for k in _DISPLAY_FIELDS}}))
    settings.sync()


def apply_display_policy(settings):
    """Load the saved policy and make it the application's display policy (start-up); also restores the user's
    acknowledged legacy export choice (INT-160-01)."""
    from ..core import numfmt

    pol = load_display_policy(settings)
    numfmt.set_policy(pol)
    numfmt.set_export_legacy(load_export_legacy(settings), acknowledged=True)
    return pol


# ---- v1.6.0 INT-160-01: warned legacy (v1.4) rendering of Word / PDF / report-text exports -------------------------
# Kept outside the display Policy (whose fields are pinned by ATA-219). Stored only after the user acknowledged
# numfmt.LEGACY_WARNING; every legacy export carries that warning. Missing / damaged -> off (the report profile).
EXPORT_LEGACY_KEY = "display/export_legacy"
EXPORT_LEGACY_SCHEMA = "sx-export-legacy/1"


def load_export_legacy(settings) -> bool:
    raw = settings.value(EXPORT_LEGACY_KEY, "") if settings is not None else ""
    try:
        doc = json.loads(raw) if isinstance(raw, str) and raw else {}
    except ValueError:
        return False
    return isinstance(doc, dict) and doc.get("schema") == EXPORT_LEGACY_SCHEMA and doc.get("legacy_v14") is True \
        and doc.get("acknowledged") is True


def save_export_legacy(settings, on: bool) -> None:
    settings.setValue(EXPORT_LEGACY_KEY, json.dumps({"schema": EXPORT_LEGACY_SCHEMA, "legacy_v14": bool(on),
                                                     "acknowledged": bool(on)}))
    settings.sync()
