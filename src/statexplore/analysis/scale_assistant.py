"""v1.6.0 R10: Scale Development Assistant (workstream B) -- diagnostics only, user-confirmed, versioned.

Workflow: item screening (R09) -> factor analysis (hook to the PCA/EFA workspace) -> reliability (R01-R08) -> score
definition (D02 scoring of workstream A). Rules (binding CONTRACTS.md section 2 R09/R10 and ROUTE_ROSTER R10):
  - the assistant never removes, reverses or recodes an item: `auto_remove` is refused (r10.auto_removal);
  - a step advances only after the user confirmed it (r10.unconfirmed_step); confirming records the step's evidence
    (result ids, settings) and the time;
  - every change of the retained items creates a NEW immutable scale version, only on explicit confirmation; prior
    versions and the step history are kept; cancel discards only the unconfirmed draft;
  - versions are compared on the same respondents (paired rel_compare request); a comparison of results computed on
    different samples is refused as paired (r08.compare.different_samples) and offered as a labelled descriptive
    side-by-side only.
The state serialises to a versioned payload (`PAYLOAD_VERSION`); a newer payload is refused, never stripped.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
from dataclasses import asdict, dataclass, field
from typing import Any

from ..core.refusals import Refused

PAYLOAD_VERSION = "sx-scale-dev/1"
STEPS = ("screening", "factor", "reliability", "score_definition")
STEP_LABELS = {"screening": "Item screening", "factor": "Factor analysis (dimensionality)",
               "reliability": "Reliability", "score_definition": "Score definition"}


def _now() -> str:
    return _dt.datetime.now().isoformat(timespec="seconds")


@dataclass(frozen=True)
class ScaleVersion:
    number: int
    items: tuple[str, ...]
    reverse_items: tuple[str, ...]
    parent: int | None
    reason: str
    created: str
    confirmed_by_user: bool = True

    @property
    def digest(self) -> str:
        body = {"items": list(self.items), "reverse_items": sorted(self.reverse_items), "parent": self.parent,
                "number": self.number}
        return hashlib.sha256(json.dumps(body, sort_keys=True).encode("utf-8")).hexdigest()


@dataclass
class StepState:
    step: str
    confirmed: bool = False
    confirmed_at: str = ""
    evidence: dict[str, Any] = field(default_factory=dict)


class ScaleAssistant:
    def __init__(self, name: str, items: list[str], reverse_items: list[str] | None = None):
        if len(items) < 2:
            raise Refused("r01.alpha.too_few_items", f"{len(items)} item(s) in the initial scale")
        if len(set(items)) != len(items):
            raise ValueError("an item is listed twice")
        rev = list(reverse_items or [])
        if set(rev) - set(items):
            raise ValueError("declared reverse items must be items of the scale")
        self.name = name
        self.versions: list[ScaleVersion] = [ScaleVersion(1, tuple(items), tuple(rev), None, "initial definition",
                                                          _now())]
        self.steps: dict[str, StepState] = {s: StepState(s) for s in STEPS}
        self.current = STEPS[0]
        self.history: list[dict[str, Any]] = [{"at": _now(), "event": "created", "version": 1}]
        self.draft: dict[str, Any] | None = None

    # ---- versions ------------------------------------------------------------------------------------------------
    @property
    def active(self) -> ScaleVersion:
        return self.versions[-1]

    def propose(self, items: list[str], reason: str, reverse_items: list[str] | None = None) -> dict[str, Any]:
        """A user-made draft of a new version (nothing changes until `confirm_version`)."""
        unknown = set(items) - set(self.versions[0].items)
        if unknown:
            raise ValueError(f"items not in the original item pool: {sorted(unknown)}")
        if len(items) < 2:
            raise Refused("r01.alpha.too_few_items", f"{len(items)} item(s) in the proposed version")
        rev = list(reverse_items if reverse_items is not None else [r for r in self.active.reverse_items if r in items])
        self.draft = {"items": list(items), "reverse_items": rev, "reason": reason.strip(),
                      "removed": [i for i in self.active.items if i not in items],
                      "added": [i for i in items if i not in self.active.items]}
        self.history.append({"at": _now(), "event": "draft", "removed": self.draft["removed"],
                             "added": self.draft["added"]})
        return dict(self.draft)

    def confirm_version(self, *, confirmed: bool) -> ScaleVersion:
        if self.draft is None:
            raise ValueError("no draft version to confirm")
        if not confirmed:
            raise Refused("r10.unconfirmed_step", "the new scale version was not confirmed")
        if not self.draft["reason"]:
            raise ValueError("state the reason for the new version (kept in the history)")
        v = ScaleVersion(len(self.versions) + 1, tuple(self.draft["items"]), tuple(self.draft["reverse_items"]),
                         self.active.number, self.draft["reason"], _now())
        self.versions.append(v)
        self.history.append({"at": _now(), "event": "version_confirmed", "version": v.number, "digest": v.digest})
        self.draft = None
        for s in STEPS[STEPS.index("reliability"):]:      # later steps must be re-confirmed for the new version
            self.steps[s] = StepState(s)
        return v

    def cancel(self) -> None:
        """Discard the unconfirmed draft; versions and history are kept."""
        if self.draft is not None:
            self.history.append({"at": _now(), "event": "draft_cancelled"})
        self.draft = None

    @staticmethod
    def auto_remove(*_a: Any, **_k: Any) -> None:
        raise Refused("r10.auto_removal", "an automatic item-removal rule was requested")

    # ---- steps ---------------------------------------------------------------------------------------------------
    def attach(self, step: str, **evidence: Any) -> None:
        """Record a step's diagnostics (e.g. result_id of the screening / EFA / reliability result)."""
        if step not in STEPS:
            raise ValueError(f"unknown step {step!r}")
        self.steps[step].evidence.update(evidence)
        self.steps[step].evidence["scale_version"] = self.active.number

    def confirm_step(self, step: str, *, confirmed: bool) -> None:
        if not confirmed:
            raise Refused("r10.unconfirmed_step", f"{STEP_LABELS[step]} was not confirmed")
        st = self.steps[step]
        st.confirmed, st.confirmed_at = True, _now()
        st.evidence["scale_version"] = self.active.number
        self.history.append({"at": _now(), "event": "step_confirmed", "step": step, "version": self.active.number})

    def advance(self) -> str:
        st = self.steps[self.current]
        if not st.confirmed or st.evidence.get("scale_version") != self.active.number:
            raise Refused("r10.unconfirmed_step", f"{STEP_LABELS[self.current]} is not confirmed for scale version "
                                                  f"{self.active.number}")
        i = STEPS.index(self.current)
        if i + 1 < len(STEPS):
            self.current = STEPS[i + 1]
            self.history.append({"at": _now(), "event": "advanced", "step": self.current})
        return self.current

    def back(self, step: str) -> None:
        if step not in STEPS or STEPS.index(step) > STEPS.index(self.current):
            raise ValueError("can only go back to an earlier step")
        self.current = step
        self.history.append({"at": _now(), "event": "back", "step": step})

    # ---- comparison ----------------------------------------------------------------------------------------------
    def comparison_request(self, a: int, b: int, coefficient: str = "alpha") -> dict[str, Any]:
        """The paired same-respondent rel_compare request of two versions (positions in the union of their items)."""
        va, vb = self.versions[a - 1], self.versions[b - 1]
        union = [i for i in self.versions[0].items if i in va.items or i in vb.items]
        pos = lambda v: ", ".join(str(union.index(i) + 1) for i in v.items)   # noqa: E731
        return {"key": "rel_compare", "vars": {"items": union},
                "opts": {"version_a": pos(va), "version_b": pos(vb), "coefficient": coefficient,
                         "sample_rule": "same_sample"}}

    @staticmethod
    def compare_results(res_a: Any, res_b: Any) -> dict[str, Any]:
        """Side-by-side of two stored reliability results: paired only on identical samples (else refused as paired
        and labelled descriptive)."""
        def sample(r):
            flow = (getattr(r, "values", {}) or {}).get("sample_flow") or {}
            return (getattr(r, "n_used", None), json.dumps(flow, sort_keys=True, default=str))
        same = sample(res_a) == sample(res_b)
        out = {"same_sample": same, "a": getattr(res_a, "id", ""), "b": getattr(res_b, "id", "")}
        if not same:
            out["refusal"] = Refused("r08.compare.different_samples",
                                     f"n = {sample(res_a)[0]} vs n = {sample(res_b)[0]}").as_dict()
            out["label"] = "Descriptive side-by-side (different samples): not a paired comparison"
        return out

    # ---- persistence ---------------------------------------------------------------------------------------------
    def to_dict(self) -> dict[str, Any]:
        return {"payload": PAYLOAD_VERSION, "name": self.name, "current": self.current, "draft": self.draft,
                "versions": [{**asdict(v), "items": list(v.items), "reverse_items": list(v.reverse_items),
                              "digest": v.digest} for v in self.versions],
                "steps": {k: asdict(v) for k, v in self.steps.items()}, "history": list(self.history)}

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "ScaleAssistant":
        if d.get("payload") != PAYLOAD_VERSION:
            raise ValueError(f"unsupported scale-development payload {d.get('payload')!r} (this version reads "
                             f"{PAYLOAD_VERSION}); nothing was read")
        self = cls.__new__(cls)
        self.name, self.current, self.draft = d["name"], d["current"], d.get("draft")
        self.versions = []
        for v in d["versions"]:
            sv = ScaleVersion(v["number"], tuple(v["items"]), tuple(v["reverse_items"]), v["parent"], v["reason"],
                              v["created"], v.get("confirmed_by_user", True))
            if sv.digest != v["digest"]:
                raise ValueError(f"scale version {sv.number}: digest mismatch (damaged payload)")
            self.versions.append(sv)
        self.steps = {k: StepState(**v) for k, v in d["steps"].items()}
        self.history = list(d["history"])
        return self
