"""What a person can do about one finding of the Check step, and what each choice would change.

A `Choice` only builds a proposed Synthesis; `consequence` checks that proposal and describes the difference to the present
table. Nothing is applied here."""
from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any, Callable

from ...analysis.meta import check as CK
from ...analysis.meta.model import BINARY_ROLES, Decision, LocalArm, Synthesis
from ...analysis.meta.refusals import MetaRefused
from .wording import DESIGN_TEXT, STATE_TEXT, num

PENDING = "(reason not written yet)"


@dataclass(frozen=True)
class Choice:
    id: str
    label: str
    build: Callable[[Synthesis, tuple[int, ...], str, str, bool], Synthesis]     # (syn, rows, reason, option, post_hoc)
    reason: str = ""                    # the question the reason answers; "" = no reason needed
    rows: bool = False                  # the person picks rows
    options: tuple[tuple[str, str], ...] = ()        # (value, text)
    confirm: str = "Confirm this choice"


def exclude(s: Synthesis, rows: tuple[int, ...], reason: str, labels: dict[int, str], post_hoc: bool = False) -> Synthesis:
    """`labels`: row -> study name, stored with the exclusion so that a changed table is noticed."""
    drop = set(rows)
    kept = tuple(d for d in s.decisions if d.row not in drop)
    return s.with_(decisions=kept + tuple(Decision(r, "exclude", reason or PENDING, post_hoc, labels.get(r, "")) for r in rows))


def include_again(s: Synthesis, rows: Any) -> Synthesis:
    drop = set(rows)
    return s.with_(decisions=tuple(d for d in s.decisions if d.row not in drop))


def _exclusion(ck: CK.Check) -> Choice:
    labels = {r.row: r.label for r in ck.rows}
    return Choice("exclude", "Leave out rows, with a reason", lambda s, rows, reason, _o, p: exclude(s, rows, reason, labels, p),
                  "Why are these rows left out?", rows=True, confirm="Leave out these rows")


# ---- saved exclusions whose row holds another study now --------------------------------------------------------------

def _moved(s: Synthesis, ck: CK.Check) -> dict[tuple[int, str], int | None]:
    """(saved row, saved study) -> the only row that holds this study now, or None."""
    now: dict[str, list[int]] = {}
    label = {r.row: r.label for r in ck.rows}
    for r in ck.rows:
        now.setdefault(r.label.casefold(), []).append(r.row)
    out: dict[tuple[int, str], int | None] = {}
    for row, said in [(d.row, d.label) for d in s.decisions] + [
            x for e in s.exclusion_sets for x in zip(e.rows, e.labels or ("",) * len(e.rows))]:
        if row not in label or (said and said.casefold() != label[row].casefold()):
            hit = now.get(said.casefold(), []) if said else []
            out[row, said] = hit[0] if len(hit) == 1 else None
    return out


def _reassign(s: Synthesis, to: dict[tuple[int, str], tuple[int, str] | None]) -> Synthesis:
    """Move saved exclusions to other rows (None: delete them), in the main analysis and in the comparisons."""
    decisions: dict[int, Decision] = {}
    for d in s.decisions:
        new = to.get((d.row, d.label), (d.row, d.label))
        if new is not None:
            decisions.setdefault(new[0], replace(d, row=new[0], label=new[1]))
    sets = []
    for e in s.exclusion_sets:
        pairs = [to.get(x, x) for x in zip(e.rows, e.labels or ("",) * len(e.rows))]
        kept = dict(x for x in pairs if x is not None)
        if kept:
            sets.append(replace(e, rows=tuple(kept), labels=tuple(kept.values()) if any(kept.values()) else ()))
    return s.with_(decisions=tuple(decisions.values()), exclusion_sets=tuple(sets))


def _unknown_choices(issue: CK.Issue, ck: CK.Check) -> list[Choice]:
    moved, label = _moved(ck.synthesis, ck), {r.row: r.label for r in ck.rows}
    key = next((k for k in moved if issue.detail.startswith(f"row {k[0]}" + (f" ({k[1]})" if k[1] else "") + " ")), None)
    if key is None:
        return []

    def act(to: dict[tuple[int, str], tuple[int, str] | None]) -> Callable[..., Synthesis]:
        return lambda s, _r, _reason, _o, _p: _reassign(s, to)

    row, said = key
    out = []
    if moved[key]:
        out.append(Choice("move", f"Move it to row {moved[key]}, where {said} is now", act({key: (moved[key], said)})))
    if len(moved) > 1 and all(moved.values()):
        out.append(Choice("move_all", f"Move all {len(moved)} saved exclusions to the rows where their studies are now",
                          act({k: (v, k[1]) for k, v in moved.items() if v})))
    if row in label:
        out.append(Choice("keep_row", f"Leave out {label[row]}, which is in row {row} now, for the same reason",
                          act({key: (row, label[row])})))
    out.append(Choice("forget", "Delete this saved exclusion", act({key: None})))
    return out


def _set(**kw: Any) -> Callable[..., Synthesis]:
    return lambda s, _r, _reason, _o, _p: s.with_(**kw)


def _text(name: str) -> Callable[..., Synthesis]:
    return lambda s, _r, reason, _o, _p: s.with_(**{name: reason or PENDING})


def _design(texts: tuple[str, ...]) -> Callable[..., Synthesis]:
    return lambda s, _r, _reason, option, _p: s.with_(design_classes={**s.design_classes, **{t: option for t in texts}})


def choices(issue: CK.Issue | None, ck: CK.Check) -> list[Choice]:
    """The allowed choices, without a recommendation. An empty list: the finding is solved in another step, or is a note."""
    leave_out = _exclusion(ck)
    if issue is None:
        return [leave_out]
    rid, s = issue.rid, ck.synthesis
    if rid == "meta.decision.unknown":
        return _unknown_choices(issue, ck)
    rows = set(issue.rows)
    if rid == "meta.map.participants":
        return [Choice("rows_are_studies", "Every row is a study, not a participant", _set(rows_are_studies=True))]
    if rid == "meta.row.ci_unconfirmed":
        return [Choice("ci_normal", f"The limits are ordinary symmetric {100 * s.ci_level:g}% limits based on the normal "
                       "distribution", _set(ci_normal_confirmed=True))]
    if rid == "meta.row.ci_precision":
        return [Choice("decimals", "State how many decimals the source prints for the effect and its limits",
                       lambda s, _r, _reason, option, _p: s.with_(ci_decimals=int(option)),
                       options=tuple((str(n), f"{n} {'decimal' if n == 1 else 'decimals'}") for n in range(7))),
                Choice("as_shown", "The numbers show all published decimals; no zeros at the end are missing",
                       _set(ci_decimals_confirmed=True)), leave_out]
    if rid in ("meta.dep.control", "meta.dep.arm") and issue.key:
        studies = tuple(dict.fromkeys(r.label for r in ck.rows if r.row in rows))
        return [Choice("local_arm", "This name is only a label that each study uses for its own group; the participants differ",
                       lambda s, _r, reason, _o, _p: s.with_(local_arms=(
                           *(x for x in s.local_arms if x.name != issue.key), LocalArm(issue.key, reason or PENDING, studies))),
                       "How do you know that these are different participants?"), leave_out]
    if rid == "meta.dep.report":
        return [Choice("independent", "The rows describe different participants; keep them",
                       _text("reports_independent"), "How do you know that the participants differ?"), leave_out]
    if rid in ("meta.dep.design", "meta.dep.cluster", "meta.dep.paired"):
        texts = tuple(dict.fromkeys(r.ids.get("design", "") for r in ck.rows if r.row in rows and r.ids.get("design")))
        lead = "State what this design means" if rid == "meta.dep.design" else "The design was read wrongly; state what it means"
        return [Choice("design", lead, _design(texts), options=DESIGN_TEXT), leave_out]
    if rid in ("meta.cmp.time", "meta.cmp.adjustment"):
        name, q = (("time_reason", "Why can these time points be combined?") if rid.endswith("time") else
                   ("adjustment_reason", "Why can adjusted and unadjusted effects be combined?"))
        return [Choice("combine", "Combine them, with a reason", _text(name), q), leave_out]
    if rid in ("meta.sparse.pause", "meta.sparse.zero_variance"):
        out = []
        if s.measure in ("RR", "OR"):
            out.append(Choice("mh", "Change the model to Mantel-Haenszel, which uses the original counts", _set(model="mh")))
        if any(_correctable(r) for r in ck.rows if r.row in rows):
            out.append(Choice("add_half", "Sensitivity analysis: add 0.5 to all four cells of each affected study",
                              _set(sparse="add_half")))
        if rid == "meta.sparse.zero_variance":
            out.append(Choice("zero_variance", "Leave out studies whose variance is zero", _set(zero_variance_excluded=True)))
        return [*out, leave_out]
    if rid == "meta.fit.loo_confirm":
        return [Choice("loo_run", f"Run it for all {ck.k} studies. This takes about {loo_time(ck.k)}", _set(leave_one_out_confirmed=True)),
                Choice("loo_off", "Do not repeat the analysis without each study", _set(leave_one_out=False))]
    if rid.startswith(("meta.row.", "meta.dep.", "meta.cmp.")):
        return [leave_out]
    return []


def _correctable(r: CK.Row) -> bool:
    if not r.cells:
        return False
    a, n1, c, n2 = (r.cells[k] for k in BINARY_ROLES)
    return not ((a == 0 and c == 0) or (a == n1 and c == n2))


GO_TO = {"meta.map.direction": "Map", "meta.fit.no_study": "Map", "meta.mh.not_estimable": "Specify",
         "meta.mod.missing": "Specify", "meta.mod.similar": "Specify", "meta.mh.no_comparison": "Specify", "meta.map.missing": "Map", "meta.map.unknown": "Map"}
# solved on another page of the program
OTHER_PAGE = {"meta.map.holdout": "Validation & Uncertainty", "meta.row.filtered": "Dataset Explorer"}
# a value column that tells the rows of a finding apart: "keep only this value"
VALUE_ROLE = {"meta.cmp.outcome": "outcome", "meta.cmp.time": "time", "meta.cmp.adjustment": "adjustment"}


def loo_time(k: int) -> str:
    """Rough time of k repeated fits: SPEC section 2 measured up to 3.5 s for one fit of 1,000 studies."""
    sec = k * (0.05 + 3.5 * (k / 1000) ** 2.2)
    return f"{max(10, round(sec, -1)):.0f} seconds" if sec < 90 else f"{sec / 60:.0f} minutes"


def _list(labels: list[str]) -> str:
    return ", ".join(labels[:6]) + (f" and {len(labels) - 6} more" if len(labels) > 6 else "")


def consequence(ds: Any, before: CK.Check, proposed: Synthesis) -> list[str]:
    """What would change, in sentences. Uses the same check as the page itself."""
    try:
        after = CK.run(ds, proposed)
    except MetaRefused as e:
        return [f"This choice is not possible: {e.reason[0].lower()}{e.reason[1:]}" + (f" ({e.detail})" if e.detail else "") + "."]
    old, s0, s1 = {r.row: r for r in before.rows}, before.synthesis, proposed
    out = [f"Studies included: {before.k} now, {after.k} afterwards."]
    for state in ("included", "excluded", "not contributing", "held"):
        moved = [r.label for r in after.rows if r.state == state and old[r.row].state != state]
        if moved:
            out.append(f"{STATE_TEXT[state]}: {_list(moved)}.")
    fixed = [r for r in after.rows if r.corrected and not old[r.row].corrected]
    if fixed:
        from ...analysis.meta import effects as FX

        ex = fixed[0]
        out.append(f"0.5 is added for {_list([r.label for r in fixed])}. Example {ex.label}: "
                   f"{num(FX.display(ex.yi, s1.is_ratio))}. The results also show the analysis without these studies"
                   + (" and the Mantel-Haenszel result." if s1.measure in ("RR", "OR") else "."))
    if s1.model != s0.model and s1.model == "mh":
        out.append("The whole analysis changes to one common ratio. There is no between-study variance and no prediction "
                   "interval, and subgroups are not available.")
    if s1.zero_variance_excluded and not s0.zero_variance_excluded and s1.measure in ("RD", "RR"):
        out.append("Leaving out studies with a difference of 0 can move the pooled difference away from zero."
                   if s1.measure == "RD" else
                   "The ratio of these studies is exactly 1. Leaving them out can move the pooled ratio away from 1.")
    if s1.leave_one_out_confirmed and not s0.leave_one_out_confirmed:
        out.append(f"This takes about {loo_time(after.k)}. You can stop it at any time.")
    left, was = len(after.blockers()), len(before.blockers())
    out.append("Nothing else needs a choice." if not left else f"Findings that need a choice: {was} now, {left} afterwards.")
    return out


def made(s: Synthesis) -> list[tuple[str, dict[str, Any]]]:
    """Confirmed choices other than left-out rows: (text, the change that takes the choice back)."""
    out: list[tuple[str, dict[str, Any]]] = []
    if s.rows_are_studies:
        out.append(("Every row is a study.", {"rows_are_studies": False}))
    if s.ci_normal_confirmed and s.uncertainty == "ci":
        out.append(("The entered limits are symmetric normal limits.", {"ci_normal_confirmed": False}))
    for name, lead in (("reports_independent", "Rows from one publication are kept"), ("time_reason", "Time points are combined"),
                       ("adjustment_reason", "Adjusted and unadjusted effects are combined")):
        if getattr(s, name).strip():
            out.append((f"{lead}. Reason: {getattr(s, name)}", {name: ""}))
    if s.ci_decimals_confirmed and s.uncertainty == "ci":
        out.append(("The entered numbers show all published decimals.", {"ci_decimals_confirmed": False}))
    for x in s.local_arms:
        out.append((f"The group name \"{x.name}\" is only a label inside each study ({_list(list(x.studies))}). Reason: {x.reason}",
                    {"local_arms": tuple(y for y in s.local_arms if y is not x)}))
    for text, cls in s.design_classes.items():
        out.append((f"Design \"{text}\": {dict(DESIGN_TEXT)[cls][0].lower()}{dict(DESIGN_TEXT)[cls][1:]}.",
                    {"design_classes": {k: v for k, v in s.design_classes.items() if k != text}}))
    if s.sparse == "add_half":
        out.append(("0.5 is added to all cells of studies with a zero cell.", {"sparse": "pause"}))
    if s.zero_variance_excluded:
        out.append(("Studies with a variance of zero are left out.", {"zero_variance_excluded": False}))
    if s.leave_one_out_confirmed:
        out.append(("The analysis is repeated without each study, also above 100 studies.", {"leave_one_out_confirmed": False}))
    return out


# ---- confirmations that lose their meaning when the mapping changes -------------------------------------------------

def changed(old: Synthesis, kw: dict[str, Any]) -> dict[str, Any]:
    """`kw` plus the confirmations it makes void. A confirmation given in the same change is kept."""
    new = replace(old, **kw)
    roles = {r for r in {*old.columns, *new.columns} if old.columns.get(r) != new.columns.get(r)}
    numeric = set(old.required_roles()) | set(new.required_roles())
    void: dict[str, Any] = {}
    data = bool(roles & (numeric - {"study"}))
    if data or any(getattr(old, f) != getattr(new, f) for f in ("kind", "measure", "scale", "swap_arms", "totals_are_nonevents")):
        void.update(direction_confirmed=False, zero_variance_excluded=False)
    if data or old.kind != new.kind:
        void.update(rows_are_studies=False)
    if roles & {"yi", "ci_low", "ci_high"} or old.uncertainty != new.uncertainty or old.ci_level != new.ci_level:
        void.update(ci_normal_confirmed=False)
    if roles & {"yi", "ci_low", "ci_high"}:
        void.update(ci_decimals_confirmed=False, ci_decimals=None)
    if roles & {"arm_t", "arm_c"}:
        void.update(local_arms=())
    for role, name, empty in (("report", "reports_independent", ""), ("time", "time_reason", ""),
                              ("adjustment", "adjustment_reason", ""), ("design", "design_classes", {}),
                              ("moderator", "moderator_reference", "")):
        if role in roles:
            void[name] = empty
    return {**void, **kw}
