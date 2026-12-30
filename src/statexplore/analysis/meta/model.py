"""The synthesis definition: one immutable, hashed object behind the guided and the advanced view.

`Synthesis.model_hash()` is the identity of the question, mapping, decisions and options: a result belongs to one defined
question. Only free `notes` are saved without changing the hash.
"""
from __future__ import annotations

import hashlib
import json
import math
from dataclasses import asdict, dataclass, field, replace
from typing import Any, Mapping

from .refusals import MetaRefused

SCHEMA = "sx-meta-model/1"
KINDS = ("binary", "continuous", "generic")
MEASURES = {"binary": ("RR", "OR", "RD"), "continuous": ("MD", "SMD"), "generic": ("GEN",)}
MEASURE_NAMES = {"RR": "risk ratio", "OR": "odds ratio", "RD": "risk difference", "MD": "mean difference",
                 "SMD": "standardized mean difference (Hedges g)", "GEN": "published effect"}
MODELS = {"random": "random effects (REML)", "common": "common effect (inverse variance)",
          "mh": "common effect (Mantel-Haenszel)"}
TESTS = {"adhoc": "modified Knapp-Hartung", "knha": "plain Knapp-Hartung", "z": "normal limits"}
SENSITIVITIES = ("DL", "knha", "z", "common")
SPARSE = ("pause", "add_half")
DESIGN_CLASSES = ("independent", "adjusted", "cluster_unadjusted", "paired")
QUESTION_FIELDS = ("population", "intervention", "comparator", "outcome", "design", "time_window", "unit",
                   "better")                          # better: "lower" | "higher" | ""
# roles of columns; REQUIRED per kind (generic: plus the uncertainty columns, `required_roles`)
BINARY_ROLES = ("event_t", "total_t", "event_c", "total_c")
CONTINUOUS_ROLES = ("mean_t", "sd_t", "n_t", "mean_c", "sd_c", "n_c")
UNCERTAINTY = {"se": ("se",), "variance": ("vi",), "ci": ("ci_low", "ci_high")}
ID_ROLES = ("study", "cohort", "report", "arm_t", "arm_c", "outcome", "time", "design", "adjustment", "moderator",
            "note", "risk_of_bias")
ENGINE_PIN = "metafor 5.2-1"            # r/packages_v180_additions.lock.json; another version makes stored results out of date
ADDED_181 = ("ci_decimals_confirmed", "local_arms")
MAX_FIT, MAX_ROWS, LOO_CONFIRM = 1000, 10000, 100     # OWN-180-07


@dataclass(frozen=True)
class Decision:
    """The user's documented choice for one row (1-based row number of the imported data)."""
    row: int
    action: str                                       # "exclude"
    reason: str
    post_hoc: bool = False
    label: str = ""                                   # study label at that time: a row that moved is noticed


@dataclass(frozen=True)
class LocalArm:
    """The user's statement that the named studies use this arm name for different participants."""
    name: str                                         # check.arm_key
    reason: str
    studies: tuple[str, ...]                          # study labels at that time: a study added later is asked about


@dataclass(frozen=True)
class ExclusionSet:
    """A comparison copy without some studies; the main analysis stays as it is."""
    name: str
    rows: tuple[int, ...]
    reason: str
    post_hoc: bool = True
    labels: tuple[str, ...] = ()                      # study labels at that time, same order as rows


@dataclass(frozen=True)
class Synthesis:
    kind: str = "binary"
    measure: str = "RR"
    columns: Mapping[str, str] = field(default_factory=dict)          # role -> dataset variable name
    totals_are_nonevents: bool = False                                # total_* columns hold event-free counts
    swap_arms: bool = False                                           # reverse the comparison
    direction_confirmed: bool = False
    rows_are_studies: bool = False                                    # confirmed despite the participant-level warning
    # generic estimates
    scale: str = "difference"                                         # difference | log_ratio | ratio
    uncertainty: str = "se"                                           # se | variance | ci
    ci_level: float = 0.95
    ci_normal_confirmed: bool = False
    generic_mean_difference: bool = False                             # declared: the estimates are raw mean differences
    ci_decimals: int | None = None                                    # stated by the user; None = taken from the entries
    ci_decimals_confirmed: bool = False                               # confirmed: number cells show all published decimals
    # documented decisions
    decisions: tuple[Decision, ...] = ()
    design_classes: Mapping[str, str] = field(default_factory=dict)   # design text -> DESIGN_CLASSES
    local_arms: tuple[LocalArm, ...] = ()                             # arm names that are only labels inside each study
    reports_independent: str = ""                                     # reason, or "" = not confirmed
    time_reason: str = ""
    adjustment_reason: str = ""
    sparse: str = "pause"                                             # pause | add_half
    zero_variance_excluded: bool = False                              # T3: confirmed by the user
    # analysis
    model: str = "random"
    test: str = "adhoc"
    level: float = 0.95
    moderator_type: str = "none"                                      # none | subgroup | continuous
    moderator_reference: str = ""
    moderator_center: float = 0.0
    sensitivities: tuple[str, ...] = ()
    exclusion_sets: tuple[ExclusionSet, ...] = ()
    leave_one_out: bool = True
    leave_one_out_confirmed: bool = False
    egger: bool = False
    question: Mapping[str, str] = field(default_factory=dict)
    notes: str = ""                                                   # not part of the hash

    # ---- derived -----------------------------------------------------------------------------------------------------
    @property
    def is_ratio(self) -> bool:
        return self.measure in ("RR", "OR") or (self.kind == "generic" and self.scale in ("ratio", "log_ratio"))

    @property
    def reversed_text(self) -> str:
        """Said wherever published effects are shown that this synthesis turned around; "" otherwise. Counts and means need no
        such sentence: their arms are named."""
        if self.kind != "generic" or not self.swap_arms:
            return ""
        return "The published effects were turned around: " + (
            "each ratio is 1 divided by the published one." if self.is_ratio else
            "each value has the opposite sign of the published one.")

    @property
    def null(self) -> float:
        return 1.0 if self.is_ratio else 0.0

    def required_roles(self) -> tuple[str, ...]:
        if self.kind == "binary":
            return ("study", *BINARY_ROLES)
        if self.kind == "continuous":
            return ("study", *CONTINUOUS_ROLES)
        return ("study", "yi", *UNCERTAINTY.get(self.uncertainty, ()))

    def with_(self, **kw: Any) -> "Synthesis":
        return replace(self, **kw).validate()

    # ---- validation --------------------------------------------------------------------------------------------------
    def validate(self) -> "Synthesis":
        def bad(text: str) -> None:
            raise MetaRefused("meta.model.invalid", text)

        if self.kind not in KINDS:
            bad(f"data kind {self.kind!r}")
        if self.measure not in MEASURES[self.kind]:
            bad(f"measure {self.measure!r} does not fit {self.kind} data")
        if self.model not in MODELS:
            bad(f"model {self.model!r}")
        if self.model == "mh" and self.measure not in ("RR", "OR"):
            bad("Mantel-Haenszel is available for risk ratio and odds ratio only")
        if self.test not in TESTS:
            bad(f"interval method {self.test!r}")
        for name, v in (("confidence level", self.level), ("level of the entered intervals", self.ci_level)):
            if not (isinstance(v, (int, float)) and 0.5 <= v < 1):
                bad(f"{name} must be at least 50 % and below 100 %")
        if self.scale not in ("difference", "log_ratio", "ratio") or self.uncertainty not in UNCERTAINTY:
            bad("scale or kind of uncertainty")
        if self.sparse not in SPARSE:
            bad(f"zero-cell choice {self.sparse!r}")
        if self.moderator_type not in ("none", "subgroup", "continuous"):
            bad(f"moderator type {self.moderator_type!r}")
        if not math.isfinite(self.moderator_center):
            bad("the center of the moderator is not a finite number")
        if self.ci_decimals is not None and not (isinstance(self.ci_decimals, int) and 0 <= self.ci_decimals <= 15):
            bad("decimals of the entered limits")
        if set(self.sensitivities) - set(SENSITIVITIES):
            bad(f"sensitivity {sorted(set(self.sensitivities) - set(SENSITIVITIES))}")
        if set(self.question) - set(QUESTION_FIELDS):
            bad(f"question field {sorted(set(self.question) - set(QUESTION_FIELDS))}")
        rows = [d.row for d in self.decisions]
        if len(rows) != len(set(rows)):
            bad("two decisions for one row")
        for d in self.decisions:
            if d.action != "exclude" or not d.reason.strip():
                bad(f"row {d.row}: an exclusion needs a reason")
        names = [s.name for s in self.exclusion_sets]
        if len(names) != len(set(names)):
            bad("two comparison sets have the same name")
        for s in self.exclusion_sets:
            if not s.name.strip() or not s.reason.strip() or not s.rows:
                bad("a comparison set needs a name, at least one study and a reason")
            if s.labels and len(s.labels) != len(s.rows):
                bad(f"comparison set {s.name}: labels and rows do not match")
        if any(not (x.name.strip() and x.reason.strip() and x.studies) for x in self.local_arms):
            bad("an arm name that is only a local label needs a reason and its studies")
        if len({x.name for x in self.local_arms}) != len(self.local_arms):
            bad("two statements for one arm name")
        if set(self.design_classes.values()) - set(DESIGN_CLASSES):
            bad("unknown design class")
        used = [c for r, c in self.columns.items() if r in (*BINARY_ROLES, *CONTINUOUS_ROLES, "yi", "se", "vi", "ci_low",
                                                            "ci_high") and r in self.required_roles()]
        dup = sorted({c for c in used if used.count(c) > 1})
        if dup:
            bad(f"column {', '.join(dup)} is assigned twice")
        return self

    # ---- identity and storage ----------------------------------------------------------------------------------------
    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["columns"], d["design_classes"], d["question"] = (dict(sorted(getattr(self, k).items()))
                                                             for k in ("columns", "design_classes", "question"))
        d["decisions"] = [asdict(x) for x in sorted(self.decisions, key=lambda x: x.row)]
        d["exclusion_sets"] = [dict(asdict(x), rows=list(x.rows), labels=list(x.labels)) for x in self.exclusion_sets]
        d["sensitivities"] = [s for s in SENSITIVITIES if s in self.sensitivities]
        d["local_arms"] = [dict(asdict(x), studies=list(x.studies)) for x in sorted(self.local_arms, key=lambda x: x.name)]
        for k in ADDED_181:                              # only when used: definitions of 1.8.0 keep their text and hash
            if not d[k]:
                del d[k]
        return {"schema": SCHEMA, **d}

    def canonical_json(self) -> str:
        d = {k: v for k, v in self.to_dict().items() if k != "notes"}
        return json.dumps(d, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)

    def model_hash(self) -> str:
        return hashlib.sha256(self.canonical_json().encode("utf-8")).hexdigest()

    @classmethod
    def from_dict(cls, d: Any) -> "Synthesis":
        if not isinstance(d, dict) or d.get("schema") != SCHEMA:
            raise MetaRefused("meta.model.layout", str(d.get("schema")) if isinstance(d, dict) else "not an object")
        kw = {k: v for k, v in d.items() if k != "schema"}
        unknown = set(kw) - set(cls.__dataclass_fields__)
        if unknown:
            raise MetaRefused("meta.model.layout", f"unknown fields {sorted(unknown)}")
        try:
            kw["decisions"] = tuple(Decision(**x) for x in kw.get("decisions") or ())
            kw["exclusion_sets"] = tuple(ExclusionSet(**dict(x, rows=tuple(x["rows"]), labels=tuple(x.get("labels") or ())))
                                         for x in kw.get("exclusion_sets") or ())
            kw["local_arms"] = tuple(LocalArm(**dict(x, studies=tuple(x["studies"]))) for x in kw.get("local_arms") or ())
            kw["sensitivities"] = tuple(kw.get("sensitivities") or ())
            return cls(**kw).validate()
        except (TypeError, KeyError, AttributeError) as e:
            raise MetaRefused("meta.model.layout", str(e)) from None
