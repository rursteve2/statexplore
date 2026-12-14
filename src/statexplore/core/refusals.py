"""v1.6.0 typed refusals: stable id, visible human reason and an actionable supported alternative (BRIEF rule 3).

The ids come from docs/v1.6.0/binding/ROUTE_ROSTER.csv (`refusal_or_flag_id`). Each workstream declares its ids in its
own registry module (statexplore/extensions/ws_<name>.py, hook REFUSALS: id -> (reason, alternative)); this module is
the single lookup. An unknown id raises (fail closed): code can never raise or show an undeclared id.

A *flag* id (roster disposition IMPLEMENT with an id) is declared the same way and attached to a result as a warning
(`Flag`); it never blocks the result.
"""
from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Mapping


@dataclass(frozen=True)
class RefusalDef:
    rid: str
    reason: str
    alternative: str


_DEFS: Mapping[str, RefusalDef] | None = None


def definitions() -> Mapping[str, RefusalDef]:
    global _DEFS
    if _DEFS is None:
        from statexplore import extensions as ext

        out = {}
        for rid, v in ext.extend_dict("REFUSALS", {}).items():
            if not (isinstance(v, tuple) and len(v) == 2 and all(isinstance(s, str) and s.strip() for s in v)):
                raise ext.ExtensionError(f"REFUSALS[{rid!r}] must be (reason, alternative), both non-empty text")
            out[rid] = RefusalDef(rid, v[0], v[1])
        _DEFS = MappingProxyType(out)
    return _DEFS


def lookup(rid: str) -> RefusalDef:
    try:
        return definitions()[rid]
    except KeyError:
        raise KeyError(f"unknown refusal / flag id {rid!r}: not declared by any extensions/ws_* module") from None


class Refused(ValueError):
    """A typed refusal. `detail` names the concrete cause (variable, row, value); the declared reason and alternative
    always come from the registry."""

    def __init__(self, rid: str, detail: str = "", **facts: Any):
        d = lookup(rid)
        self.rid, self.reason, self.alternative, self.detail, self.facts = rid, d.reason, d.alternative, detail, facts
        super().__init__(self.text())

    def text(self) -> str:
        return (f"{self.reason}" + (f": {self.detail}" if self.detail else "") + f" [{self.rid}]. "
                f"Supported alternative: {self.alternative}")

    def as_dict(self) -> dict[str, Any]:
        return {"id": self.rid, "reason": self.reason, "detail": self.detail, "alternative": self.alternative}


@dataclass(frozen=True)
class Flag:
    """A declared warning attached to a result (never a refusal)."""
    rid: str
    detail: str = ""

    def __post_init__(self) -> None:
        lookup(self.rid)

    def as_dict(self) -> dict[str, Any]:
        d = lookup(self.rid)
        return {"id": self.rid, "reason": d.reason, "detail": self.detail}
