"""The acceptance contract (v1.4.0-alpha.1, AUD136-03 / AUD136-04): versioned and PREDECLARED, never derived from what a
run happened to record. alpha.2 (SX-ACC-1.4.0a2-1) adds three AUD140A1-01 checks to case I (173 checks). alpha.3
(SX-ACC-1.4.0a3-1) adds case A3 (12 checks, 4 measurements): Poisson GLM and HC3 robust SE vs independent R, Research
Design vs power.t.test, validated saves under injected faults, rolling backups, autosave recovery, reopen cycles, a 100k-row
project and cancellation of a running R analysis (185 checks).

- `PINNED_FIXTURES`: the release pin of the official fixture set (names and SHA-256). It is part of this package, so
  the digests cannot be replaced together with the fixtures they protect.
- `INVENTORY`: per case, the stable check ids that MUST be recorded exactly once. Display names may change and may
  carry run details; ids do not, and never contain dynamic analysis identifiers (result ids, timestamps, folders).
- `MEASUREMENTS`: per case, measurement ids that must be recorded (timings, memory): they are evidence, never a PASS.

The inventory is the same for full and quick runs (quick only shortens bootstrap draws); a targeted run (`--only`)
requires exactly the inventory of the requested cases and is labelled as NOT a full release acceptance.
"""
from __future__ import annotations

from collections import Counter
from typing import Any

CONTRACT_VERSION = "SX-ACC-1.4.0a3-1"
FIXTURE_SET = "StatExplore acceptance fixtures 2026-11-28 (10 files; v1.3.6 kit, unchanged)"

PINNED_FIXTURES: dict[str, str] = {
    "AUD135_06_two_sheets.xlsx": "b22ed8f4b06dc3964b96413ca2bfa88863ed168db2bcd24747b5c204731ce02e",
    "StatExplore_Test48D_GEE.csv": "9ba50462f9ee7d758f8457972aa859a15e1982c4a66f875028438264b4cbe7cb",
    "StatExplore_Test50E_ModifiedValues.csv": "8b7d2a4fc8075c74791cc2498f9b1965037694366c43c0e55d1a0ee90269478c",
    "StatExplore_Test50_Reproducibility.sxp": "2a1733cb0f1f60773a9856707b2fb93e496f1be53b39094acb1362251aa99ad4",
    "StatExplore_Test51C_ThreeWayInteraction.csv": "04d6e34f47d2192a8f6e28d71f8d034e3051175b3b2b878c32923510660a63ce",
    "StatExplore_Test51F_Null_13.csv": "2975c585c995fa9c4bba52fd1b9e2214176b2be1366accaa29320e46b3ebef68",
    "StatExplore_Test52D_Persistence.sxp": "2d7e6b80d26b135aaf4f66bd0f8a07747d86c702f9f81f1146c5dff73b743f89",
    "StatExplore_Test53A_30Predictors.csv": "c5938ce4a8f50e26888299f1d01775ffc113191d6323168f3d5a78b1c340b879",
    "StatExplore_Test54B_100K.csv": "8a8dc4e4841d4381bb534f32309c49e0d708a00d9cdddea4aec7105ac48f6876",
    "StatExplore_Test55L_LegacyUnderflow.csv": "b9a5c11dfbaebc2cb7754e73b2401e75be8bed64f4effb71f0e867867f0b62a4",
}

_DIAG = ["NUM-0%d" % i for i in range(1, 10)] + ["ID-01", "SEL-01", "SEL-02", "SEL-03"] + ["X-%02d" % i for i in range(1, 18)]
_GEE = [f"56.order{k}.{cs}.{f}" for k in (1, 2) for cs in ("independence", "exchangeable", "ar1")
        for f in ("corstr", "QIC", "QICu", "CIC")]

INVENTORY: dict[str, list[str]] = {
    "D": ["D.diag.ran"] + [f"D.{t}" for t in _DIAG] + [f"D.SUM-0{i}" for i in range(1, 8)] + ["D.SUM-CTL"],
    "I": ["I.control.precondition", "I.view.differs.ab", "I.view.differs.ba", "I.prepare.differs",
          "I.view.same.repeat_reimport", "I.view.changes", "I.view.row_order", "I.raw.inplace_refused",
          "I.raw.alias_refused", "I.raw.buffers_read_only", "I.raw.alias_before_install",
          "I.worker.reuse_and_reload", "I.worker.generation", "I.provenance.bound", "I.worker.failed_read",
          "I.worker.failed_prepare", "I.project.reopen", "I.schema.legacy3", "I.realR.t.a", "I.realR.t.b",
          "I.realR.t.a_again", "I.realR.sample_ids", "I.realR.means"],
    "55": ["55.L.log10p.0", "55.L.log10p.1", "55.L.log10p.2", "55.L.ranking", "55.L.underflow", "55.L.val.status",
           "55.L.val.selects", "55.L.repro.clean", "55.L.repro.exact_identity_checks", "55.L.repro.complete",
           "55.L.tamper.predictions", "55.L.tamper.stability", "55.L.tamper.ledger", "55.L.id.relabel",
           "55.L.id.merge", "55.L.id.one_field", "55.L.id.missing_row", "55.L.id.duplicate_row", "55.L.id.extra_row",
           "55.L.control.syntax_error", "55.L.partial.status", "55.L.partial.repro", "55.C.counts", "55.C.schema",
           "55.C.17.types", "55.C.overall.log10p", "55.C.joint.log10p", "55.C.family.denominators",
           "55.C.family.adjusted_oracle", "55.C.boot", "55.C.repro", "55.C.id.cluster_relabel",
           "55.C.id.participant_relabel"],
    "56": [f"56.oracle.QIC.{cs}" for cs in ("independence", "exchangeable", "ar1")]
          + [x for k in (1, 2) for x in [g for g in _GEE if g.startswith(f"56.order{k}.")] + [f"56.order{k}.noaic"]]
          + ["56.transfer", "56.cache"],
    "57": ["57.52D.refused", "57.52D.unverified", "57.restart", "57.reopen", "57.resume", "57.original_unchanged",
           "57.wb.signatures", "57.wb.noresume_B", "57.wb.resume_A", "57.wb.nocache"],
    "58": ["58.min3.focal", "58.min3.subsets", "58.modeD", "58.pools", "58.label", "58.val", "58.ledger", "58.repro"],
    "59": ["59.50.sha", "59.50.unverified", "59.50.validation_runs", "59.50E.historical", "59.50E.current",
           "59.audit.folders", "59.t.oracle", "59.fit.seed1", "59.fit.seed2", "59.reports.folders",
           "59.reports.noconsent", "59.bundle.seed1", "59.bundle.seed2"],
    "60": ["60.count", "60.budget100", "60.fixed50", "60.cancel", "60.cancel_latency", "60.precancel", "60.cap.exact",
           "60.cap.short", "60.cap.repro"],
    "61": ["61.fingerprint_budget", "61.counts", "61.sort.planted", "61.sort.adjusted_field", "61.adj.oracle",
           "61.sort.family_order", "61.no_zero"],
    "A3": ["A3.glm.poisson", "A3.robust.hc3", "A3.design.two_t", "A3.save.faults", "A3.save.backups", "A3.recovery",
           "A3.reopen.cycles", "A3.large.project", "A3.cancel.stopped", "A3.cancel.latency", "A3.cancel.no_orphan",
           "A3.cancel.restart"],
}
MEASUREMENTS: dict[str, list[str]] = {
    "60": ["60.cancel_latency_s"],
    "61": ["61.load_s", "61.identity_cold_s", "61.identity_warm_ms", "61.search_wall_s", "61.peak_memory_mb"],
    "A3": ["A3.reopen_cycle_s", "A3.large_save_s", "A3.large_open_s", "A3.cancel_latency_s"],
}
CASE_ORDER = ["D", "I", "55", "56", "57", "58", "59", "60", "61", "A3"]
# which pinned fixtures each case consumes (explicit policy): a run verifies and stages exactly the union for the
# requested cases - all ten for a full run - and a case can only open a fixture that was verified and staged
CASE_FIXTURES: dict[str, list[str]] = {
    "D": [],
    "I": ["StatExplore_Test55L_LegacyUnderflow.csv"],
    "55": ["StatExplore_Test55L_LegacyUnderflow.csv", "StatExplore_Test51C_ThreeWayInteraction.csv"],
    "56": ["StatExplore_Test48D_GEE.csv"],
    "57": ["StatExplore_Test52D_Persistence.sxp", "AUD135_06_two_sheets.xlsx"],
    "58": ["StatExplore_Test51F_Null_13.csv"],
    "59": ["StatExplore_Test50_Reproducibility.sxp", "StatExplore_Test50E_ModifiedValues.csv"],
    "60": ["StatExplore_Test53A_30Predictors.csv", "StatExplore_Test55L_LegacyUnderflow.csv"],
    "61": ["StatExplore_Test54B_100K.csv"],
    "A3": ["StatExplore_Test54B_100K.csv"],
}


def required_fixtures(requested: list[str], pins: dict[str, str] | None = None) -> dict[str, str]:
    pins = PINNED_FIXTURES if pins is None else pins
    names = {n for c in requested for n in CASE_FIXTURES.get(c, [])}
    if set(requested) >= set(CASE_ORDER):
        names = set(pins)                    # a full run verifies the complete pinned set
    return {n: pins[n] for n in sorted(names) if n in pins} | {n: "" for n in sorted(names) if n not in pins}


def resolve(only: set[str] | None) -> tuple[list[str], list[str], str]:
    """(requested cases in contract order, unknown requested ids, mode label). No `only` = every case."""
    if not only:
        return list(CASE_ORDER), [], "full"
    unknown = sorted(c for c in only if c not in INVENTORY)
    return [c for c in CASE_ORDER if c in only], unknown, "targeted"


def verify(requested: list[str], rows: list[dict[str, Any]], measures: list[dict[str, Any]] | None = None,
           attempted: list[str] | None = None, completed: list[str] | None = None) -> list[str]:
    """Every reason the recorded evidence does NOT satisfy the contract (empty = satisfied). Missing, duplicate and
    unexpected check ids, non-PASS statuses, cases not attempted / completed and missing measurements all fail."""
    errs: list[str] = []
    if not requested:
        return ["no case was requested"]
    if len(set(requested)) != len(requested):
        errs.append("a case was requested twice")
    for c in requested:
        if c not in INVENTORY or not INVENTORY[c]:
            errs.append(f"case {c}: no declared check inventory")
    want = Counter((c, k) for c in requested for k in INVENTORY.get(c, []))
    dup_decl = [k for k, n in want.items() if n != 1]
    if dup_decl:
        errs.append(f"duplicate ids in the declared inventory: {dup_decl}")
    got = Counter((r.get("case"), r.get("check_id")) for r in rows)
    missing = sorted(set(want) - set(got))
    if missing:
        errs.append(f"{len(missing)} mandatory check(s) not recorded: " + ", ".join(f"{c}/{k}" for c, k in missing[:40]))
    unexpected = sorted(k for k in got if k not in want)
    if unexpected:
        errs.append(f"{len(unexpected)} unexpected check(s): " + ", ".join(f"{c}/{k}" for c, k in unexpected[:40]))
    dups = sorted(k for k, n in got.items() if n > 1)
    if dups:
        errs.append(f"{len(dups)} check id(s) recorded more than once: " + ", ".join(f"{c}/{k}" for c, k in dups[:40]))
    bad = [r for r in rows if r.get("status") != "PASS"]
    if bad:
        errs.append(f"{len(bad)} check(s) not PASS: " + ", ".join(f"{r.get('case')}/{r.get('check_id')} {r.get('status')}"
                                                              for r in bad[:40]))
    if measures is not None:
        mwant = {(c, k) for c in requested for k in MEASUREMENTS.get(c, [])}
        mgot = Counter((m.get("case"), m.get("id")) for m in measures)
        mmiss = sorted(mwant - set(mgot))
        if mmiss:
            errs.append("measurement(s) not recorded: " + ", ".join(f"{c}/{k}" for c, k in mmiss))
        empty = sorted((m.get("case"), m.get("id")) for m in measures if m.get("value") is None
                       or (isinstance(m.get("value"), float) and m["value"] != m["value"]))
        if empty:
            errs.append("measurement(s) recorded without a value: " + ", ".join(f"{c}/{k}" for c, k in empty))
        mextra = sorted(k for k, n in mgot.items() if k not in mwant or n > 1)
        if mextra:
            errs.append("unexpected or repeated measurement(s): " + ", ".join(f"{c}/{k}" for c, k in mextra))
    if attempted is not None and sorted(attempted) != sorted(requested):
        errs.append(f"requested {requested} but attempted {attempted}")
    if completed is not None:
        nc = [c for c in requested if c not in completed]
        if nc:
            errs.append(f"case(s) did not run to completion: {nc}")
    return errs


def inventory_rows() -> list[dict[str, str]]:
    return [{"case": c, "check_id": k} for c in CASE_ORDER for k in INVENTORY[c]]
