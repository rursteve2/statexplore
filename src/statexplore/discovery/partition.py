"""Partition / fold roster verification (alpha.6, EXT-A4-21; REQ-05, REQ-11).

A validation is only as honest as its partitions. This module checks, independently of the code that made them:

- the PLANNED roster (AMD validation manifests and bootstrap draws, made in Python before anything is fitted): exact
  legal row membership (no unexpected, duplicate or missing row IDs), legal fold IDs for the declared mode, non-empty
  training and test parts, no participant / cluster overlap for grouped targets, chronology for time-ordered splits,
  declared repeat structure, and bootstrap draws that resample whole units with their declared multiplicities;
- the ACTUAL roster that R used (training rows, test rows, the rows of the selected model's fit, the rows predicted and
  whether the selection ran on the training rows only), for AMD validation and for the R-generated folds of the
  Validation workspace (k-fold, grouped k-fold, temporal, holdout, full-procedure and subsampling routes);
- failed-part accounting (every planned part exactly once, a legal status, a reason for every unscored part, held-out
  predictions only for scored parts and exactly as many as reported).

Every problem is a `Finding` with a STABLE check identifier (CHECKS); each mutation of a valid roster fails on its own
check. Nothing here repairs a roster: a finding refuses the result.
"""
from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Any, Iterable

from ..core.identity import digest

SCHEMA = 1

CHECKS: dict[str, str] = {
    # exact schema and identity types (alpha.7, EXT-A4-21): checked BEFORE anything is coerced; a record that fails is
    # excluded from every later check (never repaired: int(0.9) == 0 and False == 0 must never become legal IDs)
    "schema.fields": "every record is a mapping with exactly the declared fields (none missing, none undeclared)",
    "id.malformed": "every row ID is present and an exact integer (not missing, Boolean, fractional or non-finite)",
    "fold.malformed": "every fold / repeat / draw / position identity is present and an exact integer (not missing, "
                      "Boolean, fractional or non-finite)",
    # planned roster (AMD manifests)
    "split.roster": "the splits are exactly the declared ones (holdout, cv1..cvR, time), each once, legal repeat numbers",
    "id.unexpected": "every row ID is an analysed row of the search (no unexpected IDs)",
    "id.duplicate": "no row ID appears twice in one split / part",
    "id.missing": "every analysed row is in the split (none missing; K-fold: every row tested exactly once)",
    "id.unit_mismatch": "the unit keys recorded for a row are that row's participant / cluster",
    "fold.illegal": "fold IDs are legal for the mode (holdout 0/1, K-fold 1..K, time -1..number of origins)",
    "fold.empty_test": "every planned part has at least one test row (K-fold: folds 1..K all used)",
    "fold.empty_train": "every planned part has at least one training row",
    "unit.overlap": "no participant (or cluster, for new clusters) is in both the training and the test part",
    "cluster.no_training": "new participants in existing clusters: every test cluster has training participants",
    "time.chronology": "time-ordered parts: fold = origins <= time, training rows strictly earlier than every test row",
    # bootstrap draws
    "draw.roster": "bootstrap draws are exactly 1..B, each once",
    "draw.position": "draw positions are 1..n without gaps or repeats",
    "draw.unexpected_id": "every drawn row is an analysed row",
    "draw.unit_integrity": "each drawn unit carries all rows of exactly one original unit, each once",
    "draw.size": "each draw resamples as many units as the target has (per cluster for participants within clusters)",
    # actual roster returned by R
    "roster.part": "R returned exactly the dispatched parts, each once",
    "roster.unexpected_id": "R's training / test rows are analysed rows",
    "roster.duplicate_id": "R's training / test parts have no duplicate rows",
    "roster.overlap": "no row is in both R's training and test part",
    "roster.train_mismatch": "R's training rows are exactly the planned training rows",
    "roster.test_mismatch": "R's test rows are exactly the planned test rows",
    "roster.fit_outside_train": "the selected model was fitted to training rows only",
    "roster.prediction_outside_test": "only test rows were predicted",
    "roster.selection": "candidate selection (fitting, ranking, stopping) ran on the training rows only",
    "roster.draw_mismatch": "R fitted each bootstrap draw to exactly the declared rows (with their multiplicities)",
    # failed-part accounting
    "accounting.part": "every planned (committed) part is reported exactly once",
    "accounting.status": "every part has a legal status (scored / failed / budget; draws fitted / failed / budget)",
    "accounting.reason": "every part that was not scored has a reason",
    "accounting.predictions": "held-out predictions exist only for scored parts, exactly n_test of them",
    "accounting.totals": "the failure accounting totals agree with the parts",
    # identity
    "identity.partition": "the stored partition identity is the digest of the stored roster",
}

PART_STATUSES = {"scored", "failed", "budget"}
DRAW_STATUSES = {"fitted", "failed", "budget"}


@dataclass(frozen=True)
class Finding:
    check: str
    part: str
    detail: str

    def text(self) -> str:
        return f"[{self.check}] {self.part}: {self.detail}" if self.part else f"[{self.check}] {self.detail}"


class PartitionError(ValueError):
    """A roster failed verification; `findings` lists every failed check."""

    def __init__(self, findings: list[Finding]):
        self.findings = list(findings)
        super().__init__("Partition verification failed: " + "; ".join(f.text() for f in self.findings[:8])
                         + (f" (+{len(self.findings) - 8} more)" if len(self.findings) > 8 else ""))


_INT_TEXT = re.compile(r"^-?(0|[1-9][0-9]{0,15})$")


def strict_int(x: Any) -> int | None:
    """An exact integer identity, validated BEFORE any coercion (alpha.7, EXT-A4-21): a Python / numpy integer that is
    not a Boolean, an integral finite float (JSON / pandas may carry 3.0) or canonical decimal text ("12"). Everything
    else - None, a Boolean (False == 0), a fractional number (int(0.9) == 0, int(1.9) == 1), NaN / infinity, "1.0",
    "" - is malformed: None. Never truncates or rounds."""
    try:
        import numpy as np
        if isinstance(x, (bool, np.bool_)):
            return None
        if isinstance(x, np.integer):
            return int(x)
        if isinstance(x, np.floating):
            x = float(x)
    except ImportError:          # pragma: no cover - numpy is a dependency
        if isinstance(x, bool):
            return None
    if isinstance(x, bool):
        return None
    if isinstance(x, int):
        return x
    if isinstance(x, float):
        return int(x) if math.isfinite(x) and x.is_integer() and abs(x) <= 2 ** 53 else None
    if isinstance(x, str) and _INT_TEXT.match(x):
        return int(x)
    return None


def _ids(xs: Iterable[Any]) -> list[int]:
    out = []
    for x in xs or []:
        v = strict_int(x)
        if v is None:
            raise TypeError(f"row ID {x!r} is not an exact integer (missing, Boolean, fractional or non-finite)")
        out.append(v)
    return out


# declared record layouts (exact field sets) of the planned roster
UNIT_FIELDS = ("row_id", "participant", "cluster")
MANIFEST_FIELDS = ("split", "mode", "repeat", "row_id", "participant", "cluster", "fold")
DRAW_FIELDS = ("b", "position", "row_id", "draw_participant", "draw_cluster", "original_participant", "original_cluster")
_TEXT = {"split", "mode", "participant", "cluster", "draw_participant", "draw_cluster", "original_participant",
         "original_cluster"}


def _typed_records(recs: Any, fields: tuple[str, ...], what: str, out: list["Finding"], *,
                   optional: tuple[str, ...] = ()) -> list[dict[str, Any]]:
    """Schema and identity types of planned-roster records, before any coercion: exactly the declared fields, text
    fields as text, integer identities exact. Returns the well-formed records with their integers parsed; each
    malformed record is reported once (schema.fields / id.malformed / fold.malformed) and EXCLUDED."""
    good: list[dict[str, Any]] = []
    if recs is None:
        recs = []
    if not isinstance(recs, (list, tuple)):
        out.append(Finding("schema.fields", what, f"the {what} are not a list of records"))
        return good
    bad: dict[str, list[str]] = defaultdict(list)
    for i, r in enumerate(recs, start=1):
        if not isinstance(r, dict):
            bad["schema.fields"].append(f"#{i} is not a record")
            continue
        keys = set(r)
        miss = [f for f in fields if f not in keys and f not in optional and f != "row_id"]
        extra = sorted(map(str, keys - set(fields) - set(optional)))
        if miss or extra:
            bad["schema.fields"].append(f"#{i}" + (f" lacks {', '.join(miss)}" if miss else "")
                                        + (f" has undeclared {', '.join(extra)}" if extra else ""))
            continue
        rec = dict(r)
        ok = True
        if "row_id" in fields:
            v = strict_int(r.get("row_id"))
            if v is None or v < 1:
                bad["id.malformed"].append(f"#{i} row_id {r.get('row_id', '<missing>')!r}")
                ok = False
            else:
                rec["row_id"] = v
        for f in fields:
            if f == "row_id" or f not in r:
                continue
            if f in _TEXT:
                if not isinstance(r[f], str):
                    bad["schema.fields"].append(f"#{i} {f} {r[f]!r} is not text")
                    ok = False
            else:
                v = strict_int(r[f])
                if v is None:
                    bad["fold.malformed"].append(f"#{i} {f} {r[f]!r}")
                    ok = False
                else:
                    rec[f] = v
        if ok:
            good.append(rec)
    for check, xs in bad.items():
        out.append(Finding(check, what, f"{len(xs)} malformed record(s), excluded: {_show(xs, 3)}"))
    return good


def _as_list(x: Any) -> list[Any]:
    if x is None:
        return []
    if isinstance(x, (list, tuple)):
        return list(x)
    return [x]


def _show(xs: Iterable[Any], n: int = 5) -> str:
    xs = sorted(xs, key=lambda v: (str(type(v)), v))
    return ", ".join(map(str, xs[:n])) + (f" (+{len(xs) - n})" if len(xs) > n else "")


# ---- generic part roster (actual assignments) ------------------------------------------------------------------------

def verify_parts(universe: Iterable[int], parts: list[dict[str, Any]], scheme: str, *, k: int | None = None,
                 unit_of: dict[int, str] | None = None, cluster_of: dict[int, str] | None = None,
                 times: dict[int, float] | None = None, cover: bool | None = None,
                 cluster_coverage: bool = False) -> list[Finding]:
    """Legality of an actual roster: parts = [{part, fold, train, test, [fit], [predicted], [selection_ok]}].

    scheme: "kfold" (row folds), "grouped" (unit folds: `unit_of`), "holdout", "temporal" (time-ordered, `times`),
    "subsample" (training sample only, no test part). `cover`: every universe row tested exactly once (default for
    kfold / grouped) or in training + test (holdout)."""
    U = set(_ids(universe))
    out: list[Finding] = []
    cover = scheme in ("kfold", "grouped") if cover is None else cover
    names = [str(p.get("part")) for p in parts]
    for n, c in Counter(names).items():
        if c > 1:
            out.append(Finding("roster.part", n, f"reported {c} times"))
    if scheme in ("kfold", "grouped") and k is not None:
        labels = [strict_int(p.get("fold")) for p in parts]
        mal = [repr(p.get("fold")) for p, lab in zip(parts, labels) if lab is None]
        if mal:
            out.append(Finding("fold.malformed", "", f"fold IDs {_show(mal)} are not exact integers"))
        bad = [lab for lab in labels if lab is not None and not 1 <= lab <= int(k)]
        if bad:
            out.append(Finding("fold.illegal", "", f"fold IDs {_show(map(str, bad))} outside 1..{k}"))
        if sorted(lab for lab in labels if lab is not None and 1 <= lab <= int(k)) != list(range(1, int(k) + 1)):
            have = Counter(lab for lab in labels if lab is not None)
            miss = [f for f in range(1, int(k) + 1) if f not in have]
            if miss:
                out.append(Finding("fold.empty_test", "", f"fold(s) {_show(miss)} have no part (no test rows)"))
    tested: Counter = Counter()
    for p in parts:
        name = str(p.get("part"))
        try:
            tr, te = _ids(p.get("train")), _ids(p.get("test"))
            fit = None if p.get("fit") is None else _ids(_as_list(p.get("fit")))
            pred = None if p.get("predicted") is None else _ids(_as_list(p.get("predicted")))
        except TypeError as e:
            out.append(Finding("id.malformed", name, str(e)))
            continue
        for lab, xs in (("training", tr), ("test", te)):
            unexp = set(xs) - U
            if unexp:
                out.append(Finding("roster.unexpected_id", name, f"{lab} rows {_show(unexp)} are not analysed rows"))
            dup = [x for x, c in Counter(xs).items() if c > 1]
            if dup:
                out.append(Finding("roster.duplicate_id", name, f"{lab} rows {_show(dup)} appear more than once"))
        trs, tes = set(tr), set(te)
        if trs & tes:
            out.append(Finding("roster.overlap", name, f"rows {_show(trs & tes)} are in both parts"))
        if not tr:
            out.append(Finding("fold.empty_train", name, "no training rows"))
        if scheme != "subsample" and not te:
            out.append(Finding("fold.empty_test", name, "no test rows"))
        if unit_of is not None and scheme == "grouped":
            ut = {unit_of.get(x) for x in trs if x in U}
            us = {unit_of.get(x) for x in tes if x in U}
            if ut & us:
                out.append(Finding("unit.overlap", name, f"{len(ut & us)} unit(s) in both parts"))
        if cluster_of is not None:
            ct = {cluster_of.get(x) for x in trs if x in U}
            cs = {cluster_of.get(x) for x in tes if x in U}
            if cluster_coverage and not cs <= ct:
                out.append(Finding("cluster.no_training", name, f"{len(cs - ct)} test cluster(s) without training rows"))
            elif not cluster_coverage and ct & cs:
                out.append(Finding("unit.overlap", name, f"{len(ct & cs)} cluster(s) in both parts"))
        if scheme == "temporal" and times is not None and tr and te:
            tt = [times.get(x, math.nan) for x in tr]
            ts = [times.get(x, math.nan) for x in te]
            if any(not math.isfinite(t) for t in tt + ts) or not max(tt) < min(ts):
                out.append(Finding("time.chronology", name, "a training row is not strictly earlier than every test row"))
        if fit is not None and not set(fit) <= trs:
            out.append(Finding("roster.fit_outside_train", name, f"fit rows {_show(set(fit) - trs)} are not training rows"))
        if pred is not None and not set(pred) <= tes:
            out.append(Finding("roster.prediction_outside_test", name,
                               f"predicted rows {_show(set(pred) - tes)} are not test rows"))
        if p.get("selection_ok") is not None and p.get("selection_ok") is not True:
            out.append(Finding("roster.selection", name, "the selection did not run on exactly the training rows"))
        if cover and scheme == "holdout" and (trs | tes) != U:
            out.append(Finding("id.missing", name, f"rows {_show(U - trs - tes)} are in neither part"))
        if cover and scheme in ("kfold", "grouped") and trs != U - tes:
            out.append(Finding("roster.train_mismatch", name, "training rows are not all the non-test rows"))
        tested.update(tes)
    if cover and scheme in ("kfold", "grouped"):
        miss = U - set(tested)
        if miss:
            out.append(Finding("id.missing", "", f"rows {_show(miss)} are never tested"))
        twice = [x for x, c in tested.items() if c > 1]
        if twice:
            out.append(Finding("id.duplicate", "", f"rows {_show(twice)} are tested in more than one fold"))
    return out


# ---- AMD planned manifests --------------------------------------------------------------------------------------------

def expected_split_ids(cfg: dict[str, Any]) -> list[tuple[str, str, int]]:
    modes = list(cfg.get("modes") or [])
    out = []
    if "time" in modes:
        out.append(("time", "time", 1))
    if "holdout" in modes:
        out.append(("holdout", "holdout", 1))
    if "cv" in modes:
        out += [(f"cv{r}", "cv", r) for r in range(1, int(cfg.get("repeats", 1)) + 1)]
    return out


def _unit_col(target: str) -> str:
    return "cluster" if target == "cluster" else "participant"


def time_fold(t: float, cuts: list[float]) -> int:
    if not isinstance(t, (int, float)) or not math.isfinite(t):
        return -1
    return sum(1 for c in sorted(cuts) if c <= t)


def manifest_parts(manifest: list[dict[str, Any]], split: str, mode: str) -> dict[int, dict[str, set[int]]]:
    """{fold: {train, test}} planned by one split's manifest (fold 0 never tested; time: training = earlier folds).
    Records with a malformed row or fold identity are in no part (they fail `verify_manifest`; never coerced)."""
    fold_of: dict[int, int] = {}
    for r in manifest:
        if r.get("split") == split:
            rid, fo = strict_int(r.get("row_id")), strict_int(r.get("fold"))
            if rid is not None and fo is not None:
                fold_of.setdefault(rid, fo)
    out = {}
    for f in sorted({v for v in fold_of.values() if v > 0}):
        test = {r for r, v in fold_of.items() if v == f}
        train = ({r for r, v in fold_of.items() if 0 <= v < f} if mode == "time" else
                 {r for r, v in fold_of.items() if v != f and v >= 0})
        out[f] = {"train": train, "test": test}
    return out


def _unit_map(units: Any, out: list[Finding]) -> dict[int, dict[str, Any]]:
    """The analysed rows (exact schema; duplicates reported)."""
    good = _typed_records(units, UNIT_FIELDS, "units", out)
    U = {u["row_id"]: u for u in good}
    if len(U) != len(good):
        out.append(Finding("id.duplicate", "units", "the analysed-row list has duplicate row IDs"))
    return U


def _verify_split_records(sid: str, mode: str, recs: list[dict[str, Any]], U: dict[int, dict[str, Any]], target: str,
                          k: int | None, cuts: list[float] | None, times: dict[int, float] | None) -> list[Finding]:
    """One split's (well-formed) records against the analysed rows: exact membership, legal folds for the mode,
    non-empty training / test parts, unit overlap, cluster coverage and chronology. `k` / `cuts` None (the inherited
    single-split check without the configuration): legal = any positive fold (cv) / any fold >= -1 (time), and the
    tested folds are the ones present."""
    out: list[Finding] = []
    ids = [r["row_id"] for r in recs]
    unexp = set(ids) - set(U)
    if unexp:
        out.append(Finding("id.unexpected", sid, f"rows {_show(unexp)} are not analysed rows"))
    dup = [x for x, c in Counter(ids).items() if c > 1]
    if dup:
        out.append(Finding("id.duplicate", sid, f"rows {_show(dup)} appear more than once"))
    miss = set(U) - set(ids)
    if miss:
        out.append(Finding("id.missing", sid, f"rows {_show(miss)} are missing"))
    recs = [r for r in recs if r["row_id"] in U]
    mism = [r["row_id"] for r in recs if ("participant" in r and str(r.get("participant")) != str(U[r["row_id"]]["participant"]))
            or ("cluster" in r and str(r.get("cluster", "")) != str(U[r["row_id"]].get("cluster", "")))]
    if mism:
        out.append(Finding("id.unit_mismatch", sid, f"rows {_show(mism)} carry another row's unit keys"))
    fold_of: dict[int, int] = {}
    for r in recs:
        fold_of.setdefault(r["row_id"], r["fold"])
    if mode == "holdout":
        legal = lambda f: f in (0, 1)  # noqa: E731
        what = "0/1"
    elif mode == "cv":
        lo = 0 if target == "participant_in_cluster" else 1
        legal = (lambda f: lo <= f <= k) if k is not None else (lambda f: f >= lo)  # noqa: E731
        what = f"{lo}..{k}" if k is not None else f"{lo} or more"
    elif mode == "time":
        legal = (lambda f: -1 <= f <= len(cuts)) if cuts is not None else (lambda f: f >= -1)  # noqa: E731
        what = f"-1..{len(cuts)}" if cuts is not None else "-1 or more"
    else:
        out.append(Finding("split.roster", sid, f"unknown split mode {mode!r}"))
        return out
    bad = {r: f for r, f in fold_of.items() if not legal(f)}
    if bad:
        out.append(Finding("fold.illegal", sid, f"fold IDs {_show(set(bad.values()))} are illegal for {mode} "
                                                f"(legal {what}; rows {_show(bad)})"))
    fold_of = {r: f for r, f in fold_of.items() if legal(f)}
    if mode == "cv" and target == "participant_in_cluster":
        per = defaultdict(set)
        for u in U.values():
            per[str(u.get("cluster", ""))].add(str(u["participant"]))
        zero = [r for r, f in fold_of.items() if f == 0 and len(per[str(U[r].get("cluster", ""))]) >= 2]
        if zero:
            out.append(Finding("fold.illegal", sid, f"rows {_show(zero)} of eligible clusters are never tested"))
    t = times or {}
    if mode == "time":
        if cuts is not None:
            wrong = [r for r, f in fold_of.items() if f != time_fold(t.get(r, math.nan), cuts)]
            if wrong:
                out.append(Finding("time.chronology", sid, f"rows {_show(wrong)} are not in the fold of their time"))
            tested_folds = list(range(1, len(cuts) + 1))
        else:
            tested_folds = sorted({f for f in fold_of.values() if f > 0}) or [1]
    elif mode == "holdout":
        tested_folds = [1]
    elif k is not None and target != "participant_in_cluster":
        tested_folds = list(range(1, k + 1))
    else:
        tested_folds = sorted({f for f in fold_of.values() if f > 0}) or [1]
    for f in tested_folds:
        test = {r for r, v in fold_of.items() if v == f}
        train = ({r for r, v in fold_of.items() if 0 <= v < f} if mode == "time" else
                 {r for r, v in fold_of.items() if v != f and v >= 0})
        name = f"{sid}:fold{f}"
        if not test:
            out.append(Finding("fold.empty_test", name, "no test rows"))
        if not train:
            out.append(Finding("fold.empty_train", name, "no training rows"))
        if not test or not train:
            continue
        if mode == "time":
            tt = [t.get(r, math.nan) for r in train]
            ts = [t.get(r, math.nan) for r in test]
            if any(not math.isfinite(x) for x in tt + ts) or not max(tt) < min(ts):
                out.append(Finding("time.chronology", name, "a training row is not earlier than every test row"))
            continue
        if target in ("participant", "cluster", "participant_in_cluster"):
            col = _unit_col(target)
            ut = {str(U[r][col]) for r in train}
            us = {str(U[r][col]) for r in test}
            if ut & us:
                out.append(Finding("unit.overlap", name, f"{len(ut & us)} {col}(s) in both parts"))
        if target == "participant_in_cluster":
            ct = {str(U[r].get("cluster", "")) for r in train}
            cs = {str(U[r].get("cluster", "")) for r in test}
            if not cs <= ct:
                out.append(Finding("cluster.no_training", name, f"{len(cs - ct)} test cluster(s) without training"))
    return out


def verify_manifest(units: list[dict[str, Any]], manifest: list[dict[str, Any]], cfg: dict[str, Any],
                    times: dict[int, float] | None = None) -> list[Finding]:
    """Legality of the planned AMD split manifests (records: split, mode, repeat, row_id, participant, cluster, fold).
    alpha.7 (EXT-A4-21): the exact record schema and every row / fold / repeat identity are validated FIRST, without
    coercion; malformed records are reported and excluded (so the rows they should have carried are also missing)."""
    out: list[Finding] = []
    target = str(cfg.get("target", ""))
    U = _unit_map(units, out)
    good = _typed_records(manifest, MANIFEST_FIELDS, "manifest", out)
    by: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in good:
        by[r["split"]].append(r)
    exp = expected_split_ids(cfg)
    want = {sid: (mode, rep) for sid, mode, rep in exp}
    for sid in sorted(set(by) - set(want)):
        out.append(Finding("split.roster", sid, "undeclared split"))
    for sid in sorted(set(want) - set(by)):
        out.append(Finding("split.roster", sid, "declared split missing"))
    k = strict_int(cfg.get("k", 0) or 0)
    cuts = [float(c) for c in cfg.get("time_cuts") or []]
    for sid, recs in sorted(by.items()):
        if sid not in want:
            continue
        mode, rep = want[sid]
        if any(r["mode"] != mode or r["repeat"] != rep for r in recs):
            out.append(Finding("split.roster", sid, f"records do not carry mode {mode!r} / repeat {rep}"))
        out += _verify_split_records(sid, mode, recs, U, target, k or 0, cuts, times)
    return out


def verify_split(units: list[dict[str, Any]], split: Any, target: str, *, k: int | None = None,
                 cuts: list[float] | None = None, times: dict[int, float] | None = None) -> list[Finding]:
    """The inherited single-split check (validate.check_split, v1.3.3) on the same rules as `verify_manifest`
    (alpha.7, EXT-A4-21): split = {id, mode, repeat, folds: {row_id: fold}}. Exact schema and integer identities first
    (no coercion), then exact membership (no extra / missing rows), legal folds for the mode, non-empty training and
    test parts, unit overlap, cluster coverage and chronology."""
    out: list[Finding] = []
    U = _unit_map(units, out)
    if not isinstance(split, dict) or not isinstance(split.get("folds"), dict):
        return out + [Finding("schema.fields", "split", "the split is not a mapping with a 'folds' mapping")]
    sid = split.get("id")
    mode = split.get("mode")
    if not isinstance(sid, str) or mode not in ("holdout", "cv", "time"):
        out.append(Finding("schema.fields", str(sid), f"split id {sid!r} / mode {mode!r} is not a declared split"))
        return out
    recs, mal_id, mal_fold = [], [], []
    for r, f in split["folds"].items():
        rid, fo = strict_int(r), strict_int(f)
        if rid is None or rid < 1:
            mal_id.append(repr(r))
        elif fo is None:
            mal_fold.append(f"row {rid}: {f!r}")
        else:
            recs.append({"row_id": rid, "fold": fo})
    if mal_id:
        out.append(Finding("id.malformed", sid, f"{len(mal_id)} row ID(s) are not exact integers: {_show(mal_id, 3)}"))
    if mal_fold:
        out.append(Finding("fold.malformed", sid, f"{len(mal_fold)} fold ID(s) are not exact integers: "
                                                  f"{_show(mal_fold, 3)}"))
    if mode == "time" and times is None:
        out.append(Finding("time.chronology", sid, "a time-ordered split needs the time values of the analysed rows"))
        return out
    return out + _verify_split_records(sid, mode, recs, U, target, k, cuts, times)


def verify_draws(units: list[dict[str, Any]], draws: list[dict[str, Any]], cfg: dict[str, Any]) -> list[Finding]:
    """Bootstrap draws (records: b, position, row_id, draw_participant, draw_cluster, original_participant,
    original_cluster): whole units resampled with replacement, each drawn unit = all rows of one original unit once."""
    out: list[Finding] = []
    if "bootstrap" not in (cfg.get("modes") or []):
        if draws:
            out.append(Finding("draw.roster", "", "draws present for a validation without bootstrap"))
        return out
    target = str(cfg.get("target", ""))
    U = _unit_map(units, [])          # unit-list findings are reported by verify_manifest (not twice)
    rows_of: dict[str, list[int]] = defaultdict(list)
    for rid, u in U.items():
        rows_of[str(u["participant"]) if target != "rows" else str(rid)].append(rid)
    clusters: dict[str, set[str]] = defaultdict(set)
    for u in U.values():
        clusters[str(u.get("cluster", ""))].add(str(u["participant"]))
    by: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for r in _typed_records(draws, DRAW_FIELDS, "draws", out):
        by[r["b"]].append(r)
    B = strict_int(cfg.get("B", 0) or 0) or 0
    if sorted(by) != list(range(1, B + 1)):
        out.append(Finding("draw.roster", "", f"draws {_show(by)} are not 1..{B}"))
    for b, recs in sorted(by.items()):
        name = f"boot{b}"
        pos = [r["position"] for r in recs]
        if sorted(pos) != list(range(1, len(recs) + 1)):
            out.append(Finding("draw.position", name, "positions are not 1..n"))
        unexp = {r["row_id"] for r in recs} - set(U)
        if unexp:
            out.append(Finding("draw.unexpected_id", name, f"rows {_show(unexp)} are not analysed rows"))
        recs = [r for r in recs if r["row_id"] in U]
        units_in: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for r in recs:
            units_in[str(r["draw_participant"])].append(r)
        broken = []
        for du, rr in units_in.items():
            orig = {str(r["original_participant"]) for r in rr}
            key = next(iter(orig)) if len(orig) == 1 else None
            ok = key is not None and sorted(r["row_id"] for r in rr) == sorted(rows_of.get(key, []))
            ok = ok and all((str(U[r["row_id"]]["participant"]) if target != "rows" else str(r["row_id"]))
                            == key and str(r.get("original_cluster", "")) == str(U[r["row_id"]].get("cluster", ""))
                            for r in rr)
            if not ok:
                broken.append(du)
        if broken:
            out.append(Finding("draw.unit_integrity", name, f"drawn unit(s) {_show(broken)} are not one whole unit"))
        n_units = len(rows_of)
        if target == "cluster":
            dcl: dict[str, set[str]] = defaultdict(set)
            for r in recs:
                dcl[str(r["draw_cluster"])].add(str(r["original_participant"]))
            if len(dcl) != len(clusters) or any(
                    len({str(r["original_cluster"]) for r in recs if str(r["draw_cluster"]) == c}) != 1
                    or ps != clusters[next(str(r["original_cluster"]) for r in recs if str(r["draw_cluster"]) == c)]
                    for c, ps in dcl.items()):
                out.append(Finding("draw.size", name, f"{len(dcl)} drawn clusters for {len(clusters)} clusters, or a "
                                                      "drawn cluster is not one whole cluster"))
        elif target == "participant_in_cluster":
            per: Counter = Counter()
            for du, rr in units_in.items():
                per[str(rr[0].get("original_cluster", ""))] += 1
            if dict(per) != {c: len(ps) for c, ps in clusters.items()}:
                out.append(Finding("draw.size", name, "participants are not resampled within each cluster"))
        elif len(units_in) != n_units:
            out.append(Finding("draw.size", name, f"{len(units_in)} drawn units for {n_units} units"))
    return out


def verify_roster(manifest: list[dict[str, Any]], splits: list[dict[str, Any]], roster: list[dict[str, Any]],
                  parts: list[str], units: list[dict[str, Any]], cfg: dict[str, Any],
                  times: dict[int, float] | None = None) -> list[Finding]:
    """The actual training / test rows that R used for each dispatched split part, against the planned manifest."""
    out: list[Finding] = []
    target = str(cfg.get("target", ""))
    UM = _unit_map(units, out)
    U = list(UM)
    modes = {str(s["split"] if "split" in s else s["id"]): str(s["mode"]) for s in splits}
    got = {}
    for i, r in enumerate(roster or [], start=1):
        # alpha.7 (EXT-A4-21): the part identity is validated before use (a fold 1.9 / True is never part 1)
        if not isinstance(r, dict) or not {"split", "fold", "train", "test"} <= set(r) or not isinstance(r.get("split"), str):
            out.append(Finding("schema.fields", f"roster #{i}", "a roster record lacks split / fold / train / test"))
            continue
        fo = strict_int(r.get("fold"))
        if fo is None:
            out.append(Finding("fold.malformed", f"roster #{i}", f"fold {r.get('fold')!r} is not an exact integer"))
            continue
        r = dict(r, fold=fo)
        pid = f"{r.get('split')}:fold{fo}"
        if pid in got:
            out.append(Finding("roster.part", pid, "returned twice"))
        got[pid] = r
    for pid in sorted(set(parts) - set(got)):
        out.append(Finding("roster.part", pid, "dispatched part without a returned roster"))
    for pid in sorted(set(got) - set(parts)):
        out.append(Finding("roster.part", pid, "roster returned for a part that was not dispatched"))
    unit_of = {rid: str(u[_unit_col(target)]) for rid, u in UM.items()} if target in (
        "participant", "cluster", "participant_in_cluster") else None
    for pid in sorted(set(parts) & set(got)):
        r = got[pid]
        sid, mode = str(r["split"]), modes.get(str(r["split"]), "")
        plan = manifest_parts(manifest, sid, mode).get(int(r["fold"]))
        rec = {"part": pid, "fold": r["fold"], "train": _as_list(r.get("train")), "test": _as_list(r.get("test")),
               "fit": r.get("fit"), "predicted": r.get("predicted"), "selection_ok": r.get("selection_ok")}
        cl = ({rid: str(u.get("cluster", "")) for rid, u in UM.items()}
              if target == "participant_in_cluster" and mode != "time" else None)
        out += verify_parts(U, [rec], "temporal" if mode == "time" else ("grouped" if unit_of else "kfold"),
                            unit_of=unit_of, cluster_of=cl, cluster_coverage=True, times=times, cover=False)
        if plan is None:
            out.append(Finding("roster.part", pid, "no such part in the planned manifest"))
            continue
        try:
            tr, te = set(_ids(rec["train"])), set(_ids(rec["test"]))
        except TypeError:
            continue
        if tr != plan["train"]:
            out.append(Finding("roster.train_mismatch", pid, f"{len(tr - plan['train'])} unplanned, "
                                                             f"{len(plan['train'] - tr)} missing training row(s)"))
        if te != plan["test"]:
            out.append(Finding("roster.test_mismatch", pid, f"{len(te - plan['test'])} unplanned, "
                                                            f"{len(plan['test'] - te)} missing test row(s)"))
    return out


def verify_boot_roster(draws: list[dict[str, Any]], roster: list[dict[str, Any]], bs: list[int],
                       statuses: dict[int, str] | None = None, denied: int | None = None) -> list[Finding]:
    """The rows R fitted in each bootstrap draw (in draw order, with multiplicities) against the declared draw.

    B2-VAL-O01 (beta.3): `statuses` = {draw: returned status}, `denied` = fits the chunk's hard cap refused. A draw whose
    selection did not complete (`selected` FALSE) makes no selection claim only when it is a budget draw of a chunk in
    which the cap refused a fit; a fitted draw without a completed selection, a budget draw without a refused fit, or
    any other interrupted selection (a genuine error) fails closed."""
    out: list[Finding] = []
    decl: dict[int, list[tuple[int, str]]] = defaultdict(list)
    for r in sorted(_typed_records(draws, DRAW_FIELDS, "draws", out), key=lambda r: (r["b"], r["position"])):
        decl[r["b"]].append((r["row_id"], str(r["draw_participant"])))
    got = {}
    for i, r in enumerate(roster or [], start=1):
        b = strict_int(r.get("b")) if isinstance(r, dict) else None
        if b is None:
            out.append(Finding("fold.malformed", f"roster #{i}", "the draw number is missing or not an exact integer"))
            continue
        if b in got:
            out.append(Finding("roster.part", f"boot{b}", "returned twice"))
        got[b] = r
    for b in sorted(set(bs) - set(got)):
        out.append(Finding("roster.part", f"boot{b}", "dispatched draw without a returned roster"))
    for b in sorted(set(got) - set(bs)):
        out.append(Finding("roster.part", f"boot{b}", "roster returned for a draw that was not dispatched"))
    for b in sorted(set(bs) & set(got)):
        r = got[b]
        try:
            rows = _ids(_as_list(r.get("rows")))
        except TypeError as e:
            out.append(Finding("roster.draw_mismatch", f"boot{b}", str(e)))
            continue
        gids = [str(x) for x in _as_list(r.get("gid"))]
        want = decl.get(b, [])
        dropped = strict_int(r.get("dropped", 0) or 0)
        dropped = 1 if dropped is None else dropped       # a malformed count is never "nothing dropped"
        # the fitted rows as a multiset of (source row, drawn unit): R may reorder rows within the draw
        same = (Counter(zip(rows, gids)) == Counter(want)) if len(gids) == len(rows) else False
        if not same or dropped:
            out.append(Finding("roster.draw_mismatch", f"boot{b}", f"R fitted {len(rows)} row(s), declared "
                                                                   f"{len(want)} (multiset {'equal' if same else 'different'}); "
                                                                   f"{dropped} declared row(s) not found"))
        st = (statuses or {}).get(b)
        if r.get("selected") is False and st == "budget":
            if not _count(denied):      # BETA3-AUD-10: NaN, negative, fractional or missing is not a refused fit
                out.append(Finding("roster.selection", f"boot{b}", "a draw reported as stopped by the fit budget, but "
                                                                   "the hard cap refused no fit (refused-fit counter "
                                                                   f"{denied!r})"))
            continue          # interrupted by the fit budget: no selection, no fit, no estimate is claimed
        if r.get("selected") is False and st == "fitted":
            out.append(Finding("roster.selection", f"boot{b}", "a fitted draw whose selection did not complete"))
        if r.get("selection_ok") is not None and r.get("selection_ok") is not True:
            out.append(Finding("roster.selection", f"boot{b}", "the selection did not run on exactly the drawn rows"))
    return out


# ---- failed-part accounting -----------------------------------------------------------------------------------------

def verify_accounting(v: dict[str, Any]) -> list[Finding]:
    """Every committed planned part exactly once with a legal status; reasons; predictions only for scored parts."""
    out: list[Finding] = []
    ex = v.get("execution") or {}
    ledger = ex.get("parts") or []
    committed = {p["part"] for p in ledger if p.get("committed")}
    def pid_of(rec: Any, what: str) -> str | None:
        fo = strict_int(rec.get("fold")) if isinstance(rec, dict) else None
        if fo is None:
            out.append(Finding("fold.malformed", what, f"fold {rec.get('fold') if isinstance(rec, dict) else rec!r} "
                                                       "is not an exact integer"))
            return None
        return f"{rec.get('split')}:fold{fo}"

    folds = [f for f in (v.get("folds") or []) if pid_of(f, "folds") is not None]
    seen: Counter = Counter(pid_of(f, "folds") for f in folds)
    for p, c in seen.items():
        if c > 1:
            out.append(Finding("accounting.part", p, f"reported {c} times"))
    split_parts = {p for p in committed if not p.startswith("boot")}
    for p in sorted(split_parts - set(seen)):
        out.append(Finding("accounting.part", p, "committed part missing from the results"))
    for p in sorted(set(seen) - split_parts):
        out.append(Finding("accounting.part", p, "result for a part that was not committed"))
    n_pred: Counter = Counter(x for x in (pid_of(p, "predictions") for p in v.get("predictions") or []) if x)
    for f in folds:
        pid = str(pid_of(f, "folds"))
        st = str(f.get("status"))
        if st not in PART_STATUSES:
            out.append(Finding("accounting.status", pid, f"illegal status {st!r}"))
        if st != "scored" and not str(f.get("reason") or "").strip():
            out.append(Finding("accounting.reason", pid, f"{st} without a reason"))
        n_test = f.get("n_test")
        if st == "scored":
            try:
                ok = int(n_test) == n_pred.get(pid, 0)
            except (TypeError, ValueError):
                ok = False
            if not ok:
                out.append(Finding("accounting.predictions", pid, f"n_test {n_test!r} but {n_pred.get(pid, 0)} prediction(s)"))
        elif n_pred.get(pid, 0):
            out.append(Finding("accounting.predictions", pid, f"{n_pred[pid]} prediction(s) for a {st} part"))
    boot_parts = {p for p in committed if p.startswith("boot")}
    bb_ok = []
    for b in v.get("bootstrap") or []:
        if strict_int(b.get("b") if isinstance(b, dict) else None) is None:
            out.append(Finding("fold.malformed", "bootstrap", "a draw number is missing or not an exact integer"))
        else:
            bb_ok.append(b)
    bseen: Counter = Counter(f"boot{strict_int(b.get('b'))}" for b in bb_ok)
    for p, c in bseen.items():
        if c > 1:
            out.append(Finding("accounting.part", p, f"reported {c} times"))
    for p in sorted(boot_parts ^ set(bseen)):
        out.append(Finding("accounting.part", p, "draw committed and reported do not agree"))
    for b in bb_ok:
        st = str(b.get("status"))
        if st not in DRAW_STATUSES:
            out.append(Finding("accounting.status", f"boot{b.get('b')}", f"illegal status {st!r}"))
        if st != "fitted" and not str(b.get("reason") or "").strip():
            out.append(Finding("accounting.reason", f"boot{b.get('b')}", f"{st} without a reason"))
    fa = v.get("failure_accounting") or {}
    if fa:
        scored = sum(1 for f in folds if str(f.get("status")) == "scored")
        if fa.get("parts_returned") != len(folds) or fa.get("parts_scored") != scored or \
                fa.get("parts_not_scored") != len(folds) - scored:
            out.append(Finding("accounting.totals", "", "parts returned / scored / not scored disagree with the parts"))
        if "draws_returned" in fa:
            bb = v.get("bootstrap") or []
            fitted = sum(1 for b in bb if str(b.get("status")) == "fitted")
            if fa.get("draws_returned") != len(bb) or fa.get("draws_fitted") != fitted:
                out.append(Finding("accounting.totals", "", "draws returned / fitted disagree with the draws"))
    out += _verify_ledger_and_budget(v, folds, bb_ok, pid_of)
    return out


def _count(x: Any) -> int | None:
    """An exact non-negative counter (never a bool, NaN or fraction), else None."""
    if isinstance(x, bool) or not isinstance(x, (int, float)) or x != x or x < 0 or x != int(x):
        return None
    return int(x)


def _verify_ledger_and_budget(v: dict[str, Any], folds: list[dict[str, Any]], boots: list[dict[str, Any]],
                              pid_of: Any) -> list[Finding]:
    """B2-VAL-O01 (beta.3): a committed part's ledger status is its reported status (a budget-interrupted draw cannot be
    re-labelled fitted in one place only), and the stored fit-budget counters agree with the committed chunks: used =
    the sum of the committed chunks' fits and never above the cap, refused fits exactly when a committed part was
    stopped by the budget, and a run with a budget-stopped part is never COMPLETE. Records without an execution ledger
    (v1.3.5 and earlier) have nothing to compare."""
    out: list[Finding] = []
    ex = v.get("execution") or {}
    ledger = [p for p in ex.get("parts") or [] if isinstance(p, dict) and p.get("committed")]
    if not ledger:
        return out
    rep = {str(pid_of(f, "folds")): str(f.get("status")) for f in folds}
    rep.update({f"boot{strict_int(b.get('b'))}": str(b.get("status")) for b in boots})
    for p in ledger:
        pid, st = str(p.get("part")), str(p.get("status"))
        if "status" in p and pid in rep and rep[pid] != st:
            out.append(Finding("accounting.status", pid, f"the execution ledger says {st!r} but the part is reported "
                                                         f"{rep[pid]!r}"))
    stopped = sorted(str(p.get("part")) for p in ledger if p.get("status") == "budget")
    if stopped and str(v.get("status")) == "complete":
        out.append(Finding("accounting.status", "", f"{len(stopped)} part(s) stopped by the fit budget in a validation "
                                                    "reported COMPLETE"))
    fb = v.get("fit_budget")
    if not isinstance(fb, dict):
        if stopped:     # BETA3-AUD-10: a budget-stopped part without the budget counters cannot be accounted
            out.append(Finding("accounting.totals", "fit_budget", f"part(s) {', '.join(stopped[:5])} stopped by the fit "
                                                                  "budget, but the record has no fit-budget counters"))
        return out
    used, cap, denied = _count(fb.get("used")), _count(fb.get("cap")), _count(fb.get("denied"))
    if used is None or cap is None or denied is None:
        out.append(Finding("accounting.totals", "fit_budget", "the fit-budget counters (used / cap / denied) are not "
                                                              "exact non-negative integers"))
        return out
    if used > cap:
        out.append(Finding("accounting.totals", "fit_budget", f"{used} fits used, above the cap of {cap}"))
    elif denied and used != cap:
        # BETA3-AUD-10: the hard cap refuses a fit only when it is used up (each chunk runs with the remaining budget)
        out.append(Finding("accounting.totals", "fit_budget", f"{denied} fit(s) refused by the cap, but only {used} of "
                                                              f"{cap} allowed fits were used"))
    if denied and not stopped:
        out.append(Finding("accounting.totals", "fit_budget", f"{denied} fit(s) refused by the cap, but no committed "
                                                              "part was stopped by the budget"))
    if stopped and not denied:
        out.append(Finding("accounting.totals", "fit_budget", f"part(s) {', '.join(stopped[:5])} stopped by the fit "
                                                              "budget, but the cap refused no fit"))
    att = [a for a in ex.get("attempts") or [] if isinstance(a, dict) and a.get("outcome") == "committed"]
    for a in att:       # BETA3-AUD-10: per chunk, a refused fit means the chunk used its whole remaining budget
        rem, au, ad = _count(a.get("remaining_before")), _count(a.get("used")), _count(a.get("denied"))
        if None not in (rem, au, ad) and ad and au != rem:
            out.append(Finding("accounting.totals", f"chunk{a.get('chunk')}", f"{ad} fit(s) refused in a chunk that "
                                                                             f"used {au} of its {rem} remaining fits"))
    for k in ("used", "denied"):        # per committed chunk ("denied" recorded since beta.3)
        xs = [_count(a.get(k)) for a in att]
        if att and all(a.get(k) is not None for a in att):
            if any(x is None for x in xs) or sum(xs) != (used if k == "used" else denied):
                out.append(Finding("accounting.totals", "fit_budget", f"{k} = {fb.get(k)!r} is not the sum of the "
                                                                      f"committed chunks' counters"))
    return out


# ---- identity --------------------------------------------------------------------------------------------------------

def part_digests(manifest: list[dict[str, Any]], splits: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Per planned part: exact training / test row sets (sizes and SHA-256 of the sorted row IDs)."""
    out = []
    for s in splits:
        sid, mode = str(s["split"] if "split" in s else s["id"]), str(s["mode"])
        for f, pt in manifest_parts(manifest, sid, mode).items():
            tr, te = sorted(pt["train"]), sorted(pt["test"])
            out.append({"part": f"{sid}:fold{f}", "split": sid, "mode": mode, "fold": int(f),
                        "train_rows": len(tr), "test_rows": len(te),
                        "train_sha256": digest(tr), "test_sha256": digest(te)})
    return out


def partition_identity(units: list[dict[str, Any]], manifest: list[dict[str, Any]], draws: list[dict[str, Any]],
                       cfg: dict[str, Any], times: dict[int, float] | None = None) -> str:
    keys = ("target", "modes", "k", "repeats", "B", "seed", "holdout_fraction", "time_cuts", "time_var")
    return digest({"schema": SCHEMA, "config": {k: cfg.get(k) for k in keys},
                   "units": [[int(u["row_id"]), str(u["participant"]), str(u.get("cluster", ""))] for u in units],
                   "manifest": [[str(r["split"]), int(r["row_id"]), int(r["fold"])] for r in manifest],
                   "draws": [[int(r["b"]), int(r["position"]), int(r["row_id"]), str(r["draw_participant"]),
                              str(r["draw_cluster"])] for r in draws],
                   "times": sorted([int(k), float(v)] for k, v in (times or {}).items() if math.isfinite(v))})


def verify_record(v: dict[str, Any]) -> dict[str, Any]:
    """Re-verify a stored AMD validation record: planned manifests, draws, failed-part accounting, predictions inside
    their test parts, and the stored partition identity. Returns {verified, findings, identity}. Records written before
    alpha.6 have no partition block: they are checked but reported as `legacy` (never as verified actual rosters)."""
    cfg = v.get("config") or {}
    units = v.get("units") or []
    pb = v.get("partition") or {}
    bad_t = [k for k, _ in (pb.get("times") or []) if strict_int(k) is None]
    times = ({strict_int(k): float(x) for k, x in (pb.get("times") or []) if strict_int(k) is not None}
             if pb.get("times") is not None else None)
    manifest, draws = v.get("manifest") or [], v.get("draws") or []
    f = verify_manifest(units, manifest, cfg, times if cfg.get("target") == "forecast" else None)
    f += verify_draws(units, draws, cfg)
    f += verify_accounting(v)
    if bad_t:
        f.append(Finding("id.malformed", "partition.times", f"time rows {_show(map(repr, bad_t))} are not exact IDs"))
    splits = [{"split": sid, "mode": mode} for sid, mode, _ in expected_split_ids(cfg)]
    plan = {p["part"]: p for p in part_digests(manifest, splits)}
    for p in v.get("predictions") or []:
        fo, rid = strict_int(p.get("fold")), strict_int(p.get("row_id"))
        if fo is None or rid is None:
            f.append(Finding("id.malformed", "predictions", f"prediction identity (fold {p.get('fold')!r}, row "
                                                            f"{p.get('row_id')!r}) is not exact"))
            continue
        pid = f"{p.get('split')}:fold{fo}"
        if pid in plan:
            test = manifest_parts(manifest, str(p.get("split")), plan[pid]["mode"]).get(fo, {})
            if rid not in test.get("test", set()):
                f.append(Finding("roster.prediction_outside_test", pid, f"row {p.get('row_id')} is not a test row"))
        else:
            f.append(Finding("accounting.predictions", pid, "prediction for an unplanned part"))
    malformed = any(x.check in ("schema.fields", "id.malformed", "fold.malformed") for x in f)
    # a malformed roster has no identity: it is never digested after coercion
    ident = None if malformed else partition_identity(units, manifest, draws, cfg, times)
    legacy = not pb
    if pb and not malformed:
        if pb.get("identity") != ident:
            f.append(Finding("identity.partition", "", "the stored partition identity is not the digest of the roster"))
        stored = {p["part"]: p for p in pb.get("parts") or []}
        if stored != plan:
            f.append(Finding("identity.partition", "", "the stored per-part row digests differ from the manifest"))
        if pb.get("roster_verified") is not True:
            f.append(Finding("roster.part", "", "the actual R roster was not verified when the validation ran"))
    return {"verified": not f and not legacy, "legacy": legacy, "identity": ident,
            "findings": [vars(x) for x in f]}
