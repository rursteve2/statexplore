# StatExplore 1.6.3: release notes (DRAFT — private candidate, qualification pending)

> Links are relative to `docs/v1.6.3/`. Draft written before the freeze and filled by the freeze records commit with the
> raw results of the frozen candidate (developer side). Gate verdicts stay **PENDING** the independent review; nothing
> here is reported as a pass without evidence. Nothing of the v1.6.2 qualification (build `dc386fb`) is transferred to v1.6.3 (OWN-162-03, OWN-163-09.6).
> This draft is private candidate wording: it is not a publication and makes no publication claim.

**Status: private candidate, qualification pending.** A corrective release of the published v1.6.2 (build `dc386fb`)
after an independent post-release review; no new features. The application reports version **1.6.3**; its build
metadata carries no candidate label (`_build.json` `"candidate": null`). The frozen candidate stays private and is
returned for independent review: no publication, tag or GitHub release of v1.6.3 and no move to v1.7 without the
owner's explicit approval (OWN-163-01 / -10). The qualification is developer-side (operator agent + independent
review), **not independent human certification**.

## 1. Candidate identity

| Field | Value |
|---|---|
| Version / candidate label | 1.6.3 / none |
| Build commit | `45b4b87` (frozen candidate; `_build.json` 1.6.3, candidate null, clean) |
| Portable SHA-256 | `e0b382e568d531517899e1ae7b2aa8af4d3f278d9701a5a33585d7c097c17c1f` (exe `c7a007f58a4239e48166c0a4cdf2a1c51f60aa0c70e70ec820f33ce6c1f4f1a8`) |
| Acceptance kit | `SX-ACC-1.6.3-1` (509 checks / 12 measurements = `SX-ACC-1.6.2-1` unchanged + case X163), SHA-256 `2e569348ac122ce1c82813def6af8f672363c63ccb7b616aa9af21acf098863c` |
| ATA adapter / contract | 0.11.3 / ATA-CONTRACT-1.10.0 (unchanged); runtime rule CANDIDATE_INVENTORY_1.6.0 (unchanged) |
| Qualification runner | FQ163 1.0.0-F163.0 (bound and sealed; PARTIAL = the owner-run perf placeholders); performance protocol revision PERF163-REV-1 |
| Permanent Fixtures | PF130 successor record `bound_v1.6.3-45b4b87` (ata / sor / kit / runner evidence; timing / offline ABSENT; the v1.6.2 binding preserved); cumulative PF v0.19.2 after finalization (OWN-163-07) |
| R packages | unchanged since v1.6.0 |

Planned private assets: `StatExplore-1.6.3-portable.zip`, `statexplore-1.6.3-source.zip`,
`StatExplore-1.6.3-Acceptance-Kit.zip`, `StatExplore-1.6.3-ATA-Pilot-Kit.zip`, `StatExplore-1.6.3-Qualification-Runner.zip`,
the evidence, the owner bundle and `SHA256SUMS.txt`; every asset passes the identifier / privacy gate first.

## 2. What changed (corrections)

| Finding | Severity | Change | Evidence |
|---|---|---|---|
| AUD162-001 | P2 (OWN-163-02) | Under **Date / time** coding, relative or clock-dependent text ("now", "today", time-only) and origins were resolved against the wall clock: identical cells became different instants (a false second visit) and results changed between calls. Now only fixed, complete dates are read; anything else is refused with `d03.reshape.invalid_spec` before parsing. Missing masks, units and time-zone checks unchanged. | `tests/test_v163_aud162.py`, kit X163, [ROUTE_EXPOSURE.md](time_audit/ROUTE_EXPOSURE.md) |
| AUD162-002 | P2 (OWN-163-02; exposure API only; blocking until the owner's disposition) | **Wide → long** with a declared Date / time coding accepted numeric and mixed schedules and failed on replay (or raised TypeError). Now the observed types and the stored column are checked before a dataset is returned; typed refusal, no partial write. | same |
| TIME-D1 | P2 (proposed) | Long → wide created an empty second visit for two spellings of one time and `restore_long` lost the second spelling; now refused. | `tests/test_v163_time_audit.py` |
| TIME-D2 | P3 (proposed, API) | Wide → long with date objects or numpy numbers gave an unsaveable dataset and numpy integers became text; fixed. | same |
| OBS162-01 / INT-162-10 | P4 | The longitudinal pre-flight AR(1) advisory is never computed from date storage ticks; direct regression and GUI-exposure test. | `tests/test_v163_aud162.py` |
| FREEZE162-05 | P4 (test harness) | Runner fixtures assemble in a fresh interpreter from explicit source paths; extended to every fq test file (REV1-P3-1). | `tests/runner_isolation.py` |
| REV1-P3-2 | P3 (review) | Wide → long refuses two declared occasions with the same time. | review REVIEW1 |

No estimator, fitted model, stored result or report changed; no fitted-model effect was established for any finding.

## 3. Behaviour change and compatibility

- **Behaviour change (INT-163-03):** Date / time coding reads only fixed, complete ISO text (`2020-01-31`, optionally a
  time and an offset) and date objects. Relative, time-only, partial and locale text is refused. Origins that v1.6.2
  accepted and are now refused: `2020/01/01`, `20200101`, `1 Jan 2020`, `2020`, `2020-01`, `…T00:00:00 UTC` (users of
  the GUI origin field). Values now accepted that v1.6.2 refused: mixed ISO forms in one column, surrounding spaces,
  mixed UTC offsets (compared as instants), aware datetime objects in different zones, Period objects, years outside the
  datetime64[ns] range. Numpy-number wide → long schedules are stored as numbers instead of text labels.
- **Refusal ids:** no new id (INT-163-04); every new refusal uses `d03.reshape.invalid_spec`
  ([capability register](capability_register_v1.6.3.csv): every row unchanged since v1.6.2).

## 4. Impact analysis

| Consumer | v1.6.2 impact |
|---|---|
| Longitudinal inspector (Mixed & Longitudinal Models > Inspect / long → wide) | **Actual (AUD162-001, TIME-D1):** clock-dependent visits; two spellings of one time → an empty extra visit |
| Wide → long (API; the GUI never supplies a time coding) | **API only (AUD162-002, TIME-D2)** |
| Restored projects, generated R code | Not exposed (no replay of a time coding; dates exported as ISO text) |
| Longitudinal pre-flight AR(1) note | API only (OBS162-01) |

## 5. Known limitations, refusals and disclosures

Every v1.6.2 limitation stays in force ([defect register](defect_register_v1.6.3.csv), carried rows). Further:
TIME-P4-01 / REV1-P4-06 (Decimal schedules block API saves), REV1-P4-04 (float32 schedule stored as its exact float64
value), REV1-P4-05 (text / object date encoding about 10× slower on 300k unique values; results identical); the open
owner questions OWN-TIME-01 … -04 and PERF163-C1 / -C2 ([decisions](DECISIONS_v1.6.3.md)). Display scaling,
accessibility, installer, upgrade, rollback / uninstall and clean-machine qualification remain deferred to v1.8.

Traceability: the 711 v1.6.2 rows are carried unchanged except `X02.backlog_p4` (now record-level evidence), plus five
new D03 rows ([requirements_traceability_v1.6.3.csv](requirements_traceability_v1.6.3.csv)); reconciliation of owner
decision 9 in [RECONCILIATION_v1.6.3.md](qualification/RECONCILIATION_v1.6.3.md). Mapping is not acceptance.

## 6. Decisions

[DECISIONS_v1.6.3.md](DECISIONS_v1.6.3.md) and the generated [decision register](decision_register_v1.6.3.csv):
OWN-163-01 … OWN-163-11 (owner decisions of 2026-12-22, as relayed, with the Decision 8 / 9 sub-rows), the proposals
INT-163-01 … INT-163-16 (pending owner ratification) and the open owner questions.

## 7. Qualification (evidence recorded; verdicts PENDING the review; G4 PENDING_OWNER)

| Gate | Content | Status |
|---|---|---|
| G0 | identity of the frozen v1.6.3 candidate, ancestry incl. v1.6.2 `dc386fb` | evidence recorded (selftest OK; only the 5 expected portable files differ from v1.6.2; inventory pin unchanged); PENDING review |
| G1 | science: AUD162 / TIME / INT-162-10 regression tests, kit X163 with red controls, review scripts, time audit, power recheck, PF130 successor | evidence recorded (review scripts refuse relative / numeric times; time audit 28 / 28; power 10 / 10 exact pins, Q2-POWER-ENV raw environment FAIL kept); PENDING review |
| G2 | acceptance kit `SX-ACC-1.6.3-1` on the real display (509 / 12) + ATA 0.11.3 | evidence recorded (kit 509 / 509, X163 7 / 7, N1 9 / 9; ATA pilots 0 FAIL; configured suite 471 + 15 reconciled); PENDING review |
| G3 | suite of record (runner F163), stress checks, traceability + conditional-route map | evidence recorded (suite of record RECONCILED: 10033 PASS, 0 FAIL / ERROR / NOT_RUN; stress raw outcomes; trace 716 rows); PENDING review |
| G4 | real-Excel checks, offline firewall test and four-version matched performance (PERF163-REV-1), **run by the owner personally** | PENDING_OWNER (never PASS before the owner's runs) |
| G5 | Q1 / Q2 on the same frozen build, the qualification register (27 prior + new stages) + independent review | evidence recorded (Q1 59 + 18 REVIEW_REQUIRED, Q2 35 + 8, 0 FAIL / BLOCKED; v162_kit and v163_kit clean); PENDING review |
| G6 | zero unresolved P0–P2, no unapproved P3, privacy gate, owner authorization | evidence recorded (identifier and host gates PASS on 8 staged assets; AUD162-002 owner disposition pending); PENDING review and owner authorization |

Freeze findings (defect register, no product impact): FREEZE163-01 (a first kit run started offscreen by the freeze
driver; re-run on the real display), FREEZE163-02 (accepted P3: the runner's `v163_kit` stage needs a runner root of at
most 9 characters; rule fix deferred to the next version), FREEZE163-03 (host memory during Q1, closed by the runner
retry; a blocked stage can leave its child process tree running).

Registers: [Gate register](Gate_Register_v1.6.3.csv), [Run register](Run_Register_v1.6.3.csv),
[qualification register](qualification/Qualification_Register_v1.6.3.csv),
[manual acceptance plan](manual_acceptance_v1.6.3.md), [owner-attended steps](OWNER_ATTENDED_STEPS_v1.6.3.md).
