# v1.6.1 workstream trace — notes

Branch `v161/trace` from `dev/v161` (4ed30ec). Scope: directive "Qualification evidence obligations" — reconcile the 703
traceability rows / 84 families with exact test evidence, dispositions, skips, gates, owner decisions and residual
limitations; reconcile the auditor regression logs, the raw power environment failure and the blocked v1.6.0 Q1
attempts. No application source, existing test, fixture, register or tolerance was changed. Nothing here is acceptance.

## Delivered

| Item | Path |
|---|---|
| Reconciliation tool (stdlib only) | `tools/trace161/reconcile_traceability.py` |
| Curated, source-cited route links (decisions, limitations, calibration refusals, gate routes) | `tools/trace161/route_annotations.csv` |
| Candidate nodes found by investigation (reported separately, never counted) | `tools/trace161/candidate_supplement_v160.csv` |
| Baseline run on the v1.6.0 suite of record | `docs/v1.6.1/qualification/trace_baseline_v160/` (`routes.csv`, `families.csv`, `nodes.csv`, `gaps.csv`, `summary.md`, `run.json`) |
| Reconciliation notes (matrix, auditor logs, power env FAIL, blocked Q1) | `docs/v1.6.1/qualification/RECONCILIATION_NOTES.md` |
| Tests of the tool (synthetic JUnit / skips / registers) | `tests/test_v161_trace.py` — 8 passed (`t_trace.bat t1 tests\test_v161_trace.py`) |

Tool semantics: node ids rebuilt from JUnit exactly like `tools/fq160/check_junit.py`; a declared node matches itself,
its parametrizations `[..]` and its members `::..`; skips matched exact-then-fnmatch (handles `[[]` escapes) like
`f160_rules.match_skips`; per node PASS / FAIL / ERROR / SKIP_DECLARED:<category> / SKIP_UNDECLARED / NOT_IN_SOR
(+ PASS_WITH_DECLARED_SKIPS for mixed parametrizations). `qualification_status` is either `GAP_*` or
`…_PENDING_OWNER_ACCEPTANCE`; the code asserts it never says accepted.

## Baseline result (v1.6.0 SoR, build 3b4309b)

evidence_status: TEST_EVIDENCE_ALL_PASS 587, REFUSAL_VERIFIED 101, GATE_EVIDENCE_ONLY 8, NO_TEST_EVIDENCE 5 (X02 ×3,
X03 ×2), TEST_EVIDENCE_PARTIAL 2 (X04, declared RUNTIME_CONDITION skips). 617 declared nodes all found in the SoR
(614 PASS, 3 declared skips; 0 FAIL / ERROR / undeclared / missing). Gaps: 5 no test evidence, 3 G4 deferred
(G04, G05, X04.offline_no_network), 1 disposition mismatch (I04.refuse.reiter_domain: free-text id), 1 gate route without
a gate row (G08); 11 conditional routes whose final disposition differs from the plan, each explained by a recorded
decision (OWN-160-08 / -09 / -17). Causes per gap class: RECONCILIATION_NOTES §1.3.

Key caveat: the released matrix is family level and name generated (`docs/v1.6.0/make_registers.py`: every
`test_<FAMILY>_*` in `tests/test_v160_*.py` for every route of the family; 689 rows share their family's list). Only 262
of 703 rows have a passing node named after the route / refusal id. "ALL_PASS" is family evidence, not per-route proof.

Auditor logs: the 3 P05 failures (no R) and 10 X01 setup errors (no PySide6) all PASS in the v1.6.0 SoR → environment
only; both tests lack a dependency guard (test hygiene, not changed). Power: the raw FAIL is `matched_power`
Q2-POWER-ENV (host ≠ historical anchor Python 3.14.6 / Windows 11) in every Q1 / Q2 session; 12 / 12 power pins PASS.
Q1: attempt 1 blocked by runner defect 9 (archive 014647), attempt 2 by host path length (session only, no ZIP),
attempt 3 had 2 blocked stages (defect 10) retried in-session → Q1 of record 053307.

## Re-run on the v1.6.1 suite of record (integrator)

```
python tools/trace161/reconcile_traceability.py --matrix E:\sx_v161_work\in\traceability_as_released.csv ^
  --sor <v1.6.1 SoR run dir: junit\*.xml + declared_skips.json> --registers docs\v1.6.0 ^
  --annotations tools\trace161\route_annotations.csv --supplement tools\trace161\candidate_supplement_v160.csv ^
  --out docs\v1.6.1\qualification\trace_v161 --label "v1.6.1 suite of record <commit>"
```

(`--registers docs\v1.6.1` once v1.6.1 registers exist; the baseline was produced with WSL `python3 -I` from the worktree
root with the same arguments and `--out docs/v1.6.1/qualification/trace_baseline_v160`.) The v1.6.1 test files
(e.g. AUD160 regressions) are not in the released matrix; they appear in the SoR but are not route-mapped unless a
v1.6.1 matrix adds them.

## Open items / owner questions

1. **Family-level mapping.** Is family-level, name-generated evidence acceptable for route acceptance, or should the
   v1.6.1 matrix name route-specific nodes (at least for the 441 rows without a route-named node)?
2. **X02 / X03 (5 rows) have no mapped evidence.** Candidate evidence passes (v1.5.1 audit replays; INT-151-11 /
   OWN-160-14 privacy tests; register tests) but is not mapped; X02.backlog_p4 has none (NOT FOUND). Map, waive or test?
3. **INT-160-01 / INT-160-02** are still `PROPOSED_PENDING_OWNER_RATIFICATION` in the decision register (OWN-161-02
   re-confirmed OWN-160-01..25 only); X01 routes carry INT-160-01.
4. **G4 (OWN-160-23 deferral)**: G04, G05 and X04.offline_no_network stay gaps until the attended offline / performance
   runs exist; this workstream can only confirm the deferral is recorded (decision register, Gate register, release
   notes), not the owner's act of authorization.
5. **Q2-POWER-ENV**: the matched-environment check has never passed in v1.6.0 (host ≠ anchor). Accept the host-anchor
   disposition again, or run `matched_power` on the anchor host?
6. **Register fixes for the integrator** (records, not code): `I04.refuse.reiter_domain` has no typed id;
   `v02.validation.{clmm,mmrm}.uncalibrated` texts omit "forecast / crossed targets only"; G08 has no gate row; the
   committed Gate register still says G6 `PENDING:G6` for a published release; Run register omits Q1 attempts 1 and 2.
7. X04 frozen-layout coverage (kit `V16.runtime.glmmadaptive`, cited by the declared skips) was not opened here.
