"""Standardized result schema shared by every analysis (§26).

Every analysis, from descriptives to discovery-search candidates, produces an
AnalysisResult. Fields are stable and JSON-serialisable; family-specific
content lives in `tables` / `values` rather than in new top-level fields.
"""
from __future__ import annotations

import datetime as _dt
import uuid
from dataclasses import asdict, dataclass, field, fields
from enum import Enum
from typing import Any

SCHEMA_VERSION = 1


class Status(str, Enum):
    OK = "ok"                # completed without problems
    WARNING = "warning"      # completed; warnings must be shown with the result
    INVALID = "invalid"      # rejected before fitting (screening), reason in `messages`
    FAILED = "failed"        # engine error
    CANCELLED = "cancelled"


@dataclass
class Table:
    name: str
    columns: list[str]
    rows: list[list[Any]]
    row_names: list[str] = field(default_factory=list)
    notes: str = ""


@dataclass
class EngineInfo:
    engine: str                       # "R" | "Python"
    version: str                      # e.g. "R version 4.6.2 (...)"
    packages: dict[str, str] = field(default_factory=dict)


@dataclass
class AnalysisResult:
    kind: str                                   # e.g. "describe", "eda_plot"
    title: str
    engine: EngineInfo
    script: str                                 # exact code executed (§18)
    inputs: dict[str, Any]                      # variables (names + aliases), options
    status: Status = Status.OK
    n_used: int | None = None
    missing_data: str = ""                      # missing-data approach applied
    tables: list[Table] = field(default_factory=list)
    values: dict[str, Any] = field(default_factory=dict)
    plots: list[str] = field(default_factory=list)  # artifact keys (PNG files / blobs)
    messages: list[str] = field(default_factory=list)  # warnings / errors / screening reasons
    seed: int | None = None
    elapsed_s: float | None = None
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    created_at: str = field(default_factory=lambda: _dt.datetime.now().isoformat(timespec="seconds"))
    schema_version: int = SCHEMA_VERSION

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["status"] = self.status.value
        # top-level fields this version does not know (written by a later version with the same result schema) are
        # carried through unchanged; known fields always win
        unknown = getattr(self, "_unknown", None) or {}
        return {**{k: v for k, v in unknown.items() if k not in d}, **d}

    @property
    def unknown_fields(self) -> dict[str, Any]:
        """Top-level fields read from a stored result that this version does not know (viewable, preserved)."""
        return dict(getattr(self, "_unknown", None) or {})

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "AnalysisResult":
        """W1.01 forward compatibility: an unknown top-level key no longer raises TypeError (which made a whole project
        unreadable); it is kept aside, stays viewable and is written back unchanged. A result written under a NEWER
        result schema, or one missing a required field, is refused with ResultSchemaError (never half-read)."""
        if not isinstance(d, dict):
            raise ResultSchemaError(f"stored result is not an object ({type(d).__name__})")
        ver = d.get("schema_version", SCHEMA_VERSION)
        if type(ver) is not int or ver < 1:
            raise ResultSchemaError(f"invalid result schema version {ver!r}")
        if ver > SCHEMA_VERSION:
            raise ResultSchemaError(f"result {d.get('id', '?')} uses result schema {ver}, newer than this version "
                                    f"({SCHEMA_VERSION}); it was saved by a newer StatExplore")
        names = {f.name for f in fields(cls)}
        known = {k: v for k, v in d.items() if k in names}
        unknown = {k: v for k, v in d.items() if k not in names}
        try:
            known["status"] = Status(known["status"])
            known["engine"] = EngineInfo(**known["engine"])
            known["tables"] = [Table(**t) for t in known["tables"]]
            out = cls(**known)
        except (KeyError, TypeError, ValueError) as e:
            raise ResultSchemaError(f"stored result {d.get('id', '?')} is malformed: {e}") from None
        if unknown:
            out._unknown = unknown
        return out


class ResultSchemaError(ValueError):
    """A stored result this version cannot read faithfully (newer schema or malformed)."""
