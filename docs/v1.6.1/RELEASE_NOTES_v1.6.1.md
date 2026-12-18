# StatExplore 1.6.1: release notes (DRAFT — private candidate, qualification pending)

> Links are relative to `docs/v1.6.1/`. Qualification fields are filled only from evidence bound to the frozen
> candidate named in §1; a field without such evidence says **PENDING** (G4: **PENDING_OWNER**). Nothing of the v1.6.0
> qualification (build `3b4309b`) or of the superseded v1.6.1 freeze attempts (builds `b3598f1`, `33d9509`) is
> transferred to the frozen candidate.

**Status: private candidate, qualification pending.** A corrective release of the published v1.6.0 (build `3b4309b`)
after an independent post-release audit; no new features. The application reports version **1.6.1**; its build metadata
carries no candidate label (`_build.json` `"candidate": null`). The frozen candidate stays private: no publication, tag
or GitHub release is made by the workstreams; the integrator prepares a DRAFT after the owner-facing review, and
publication needs the owner's authorization. The qualification is developer-side (operator agent + fresh-context
review), **not independent human certification**.

## 1. Candidate identity

| Field | Value |
|---|---|
| Version / candidate label | 1.6.1 / none |
| Build commit | `e23cff25a7e8` (v161/freeze2, attempt 3) |
| Portable SHA-256 | `6a86f9a05f3ab59912f741eb78b85fbd4aedbc52682c73d50dd4d17f5c9b0b42` |
| Acceptance kit | `SX-ACC-1.6.1-1` (495 checks / 12 measurements = `SX-ACC-1.6.0-1` unchanged + case X161), SHA-256 `48b6e43ad3f3e78f9c3c1b812c24e29f5665a0e49311b2ee055bd8db81289edb` |
| ATA adapter / contract | 0.11.1 / ATA-CONTRACT-1.10.0 (unchanged); ATA kit SHA-256 `59c21b7741c466f6e5221322058e4d6afd54fccda362d80e32ffee8041148a6b`; runtime rule CANDIDATE_INVENTORY_1.6.0 (unchanged) |
| Qualification runner | 1.0.0-F161.0 (bound and sealed to e23cff2; `perf.*` open for the owner) |
| Permanent Fixtures | v0.19.0 (workstream pf, OWN-161-01): private `269f2d37…0569128`, public-1 `f706523e…c6f6d7a` (re-cut; the first cut was withdrawn for a privacy defect, FREEZE161-02) (`tools/pf019/`); PF130 is bound from this candidate's gate evidence after the gates (PF v0.19.1) |
| R packages | unchanged since v1.6.0 (worker.R and `r/packages.lock.json` byte-identical) |

### 1.1 Assets (planned, private until the owner decides)

`StatExplore-1.6.1-portable.zip`, `statexplore-1.6.1-source.zip`, `StatExplore-1.6.1-Acceptance-Kit.zip`,
`StatExplore-1.6.1-ATA-Pilot-Kit.zip`, `StatExplore-1.6.1-Qualification-Runner.zip`, `StatExplore-1.6.1-Evidence.zip`,
the Permanent Fixtures v0.19.0 public derivative and `SHA256SUMS.txt`; every asset passes the identifier / privacy gate
before any hand-over.

## 2. What changed (corrections)

| Finding | Severity | Change | Evidence |
|---|---|---|---|
| AUD160-001 | P2 (owner-ratified, OWN-161-03) | The longitudinal inspector (Mixed & Longitudinal Models > Inspect / long → wide) counts **persons with a complete key** (a row with a missing person or declared group key identifies nobody and is reported), **distinct observed visits per outcome** and repeated-measures **eligibility per outcome** (>= 2 distinct observed visits), **gaps between distinct valid times** (a duplicate time no longer makes a zero gap). A duplicate (person, time) cell with conflicting values **counts once** and is **reported** (OWN-161-04). The previous row-count metric is kept and labelled "Row count, not visits". Rows excluded by the active filter / holdout are reported. | `tests/test_v161_aud160.py`; kit X161; [defect register](defect_register_v1.6.1.csv) |
| AUD160-002 | P2 (OWN-161-03) | A **declared nesting** (person ids local to a group) now defines the person key group + person even when no local id is observed to be reused (new key kind `nested_declared`); the inspector and long → wide use the same key. | same |
| AUD160-003 | P2 (OWN-161-03) | A time value that is **+/-infinity** or **not a number** (and not missing) is refused with `d03.reshape.invalid_spec` in numeric and occasion-index time coding, in the inspector, in long → wide and in the declared times of wide → long; the message names the column, the count and an example. Missing times stay missing. v1.6.0 accepted infinity and turned a word into a missing occasion. | same |
| R1-F1 | P2 (review; pre-existing since v1.6.0) | Ordered-visit time coding no longer crashes on an imported text visit column ("unhashable type: 'list'") and keeps a blank / `NA` visit missing instead of refusing it as an unknown visit. | `test_R1_F1_*`; kit X161.visit.text_ordered |
| R1-F2 / R1-F3 | P3 (review) | The occasion index is ranked over the rows the inspector includes (every row is still validated); with reused local ids and no declared nesting, the visit-conflict and eligibility lines are withheld with the reason. | `test_R1_F2_*`, `test_R1_F3_*` |

| G5-01 / G5-02 / G5-03 / G5-05 | P4 (G5 review) | The wide → long declared-time guard also refuses missing declared times (None, pd.NA, NaT) and a non-finite Decimal; the inspector is correct with a non-unique row index (a regression of the first fix); with no value variable identical duplicates are not counted as ties; an integer time beyond the floating-point range is a typed refusal instead of an untyped error. | `tests/test_v161_aud160.py`; [G5 review](qualification/G5_REVIEW.md) |

No estimator, fitted model, stored result or report changed: the audit established no fitted-model error, and the
inspector only reports (it never repairs data).

## 3. Behaviour changes and compatibility

- **New inspector fields and labels:** incomplete-key rows (per key column), missing-time rows, distinct visits per
  outcome, eligibility per outcome, conflicting cells / persons per outcome, filtered-out rows; the line "Persons with >= 2
  distinct observed visits (repeated-measures eligible)" replaces the row-based eligibility, which stays as "Row count,
  not visits: persons with >= 2 rows holding an observed value".
- **Key kind `nested_declared`:** new value next to `globally_unique`, `nested_reused` and `reused_undeclared`.
- **Missing visits** ("row present, value missing") are now counted only over rows with a complete key and a valid
  time (v1.6.0 counted every filtered row).
- **New refusals:** non-finite / non-numeric time values (`d03.reshape.invalid_spec`). An infinite value among
  irregular times used to be refused as `d03.time.equidistant_substitution` and is now refused as
  `d03.reshape.invalid_spec`.
- **Text visits:** ordered-visit coding works on imported text visit columns (the v1.6.0 crash is gone).
- **Performance note:** the inspector does more bookkeeping; on 200,000 clean rows it was about 20–25 % slower in the
  review of the first fix (2.4 s → 2.9 s), while data with many duplicate cells became faster (the duplicate loop now
  visits duplicate rows only). The numbers on the final tree are in `WS_FREEZE_NOTES.md`; the owner's matched
  performance comparison is the qualification measurement.
- Nothing else changed: no new capability, refusal id, education route, lesson or R package; the v1.6.0 typed record
  schema, report profile and project format are unchanged.

## 4. Known limitations, refusals and disclosures

Every v1.6.0 limitation, refusal and disclosure stays in force unchanged
([v1.6.0 release notes](../v1.6.0/RELEASE_NOTES_v1.6.0.md) §4; carried rows in the
[defect register](defect_register_v1.6.1.csv)). Owner decisions OWN-160-01 … OWN-160-25 were re-confirmed by the owner
(OWN-161-02). Record errata found by the traceability reconciliation (ERR161-01 … ERR161-07, the defect register) are
stated there; the v1.6.0 records themselves are history and are not rewritten (for example the v1.6.0 Gate register
still reads G6 READY although v1.6.0 was published, and its Run register omits the two blocked Q1 attempts, now listed in
the [v1.6.1 Run register](Run_Register_v1.6.1.csv)).

Permanent Fixtures v0.19.0 fill PF121 and PF128 (OWN-161-01); PF130 stays PENDING_CANDIDATE until it is bound from this
candidate's gate evidence; the remaining reference gaps are listed in `PF019_ALTERNATIVE_EVIDENCE_REQUEST.md` and await
owner decisions (SX161-KL-PF019; a reference re-run is not an application PASS).

Traceability: the 703 released rows are carried with candidate tests applied only where they genuinely cover the route
(INT-161-04); `X02.backlog_p4` has no test evidence (NOT FOUND); the mapping is family level for most rows. Mapping is
not acceptance: [requirements_traceability_v1.6.1.csv](requirements_traceability_v1.6.1.csv).

**Inspector details not changed (disclosed):** the irregular-gap check compares gaps by exact floating-point equality,
as in v1.6.0, so times such as 0.1, 0.2, 0.3 can be reported as irregular (G5-04, pre-existing P4). The randomized
oracle that tests the inspector restates the inspector's definitions independently in plain Python; it covers numeric
time coding, float times, object ids and a non-unique row index; ordered-visit / date coding and string dtypes are
covered by targeted tests and kit case X161 (G5-09, accepted residual R1-F6).

**Privacy correction before any publication:** a first, never published cut of the Permanent Fixtures v0.19.0 and the
first freeze attempts carried the developer machine's host name in one archived test-report file (FREEZE161-02). The
unpublished history was rewritten, PF v0.19.0 was re-cut under the same label with new bytes, and an extended privacy
gate (host name, user path, `hostname=` attributes, identity e-mails, nested archives, git history) now runs on every
asset and on the history to be pushed.

## 5. Decisions

[DECISIONS_v1.6.1.md](DECISIONS_v1.6.1.md) and the generated [decision register](decision_register_v1.6.1.csv):
OWN-161-01 … OWN-161-04 (owner, 2026-12-17) and the proposals INT-161-01 … INT-161-06 (pending owner ratification).

## 6. Qualification (frozen candidate e23cff2; G4 PENDING_OWNER)

| Gate | Content | Status |
|---|---|---|
| G0 | identity of the frozen v1.6.1 candidate, ancestry incl. v1.6.0 `3b4309b` | PASS (selftest, inventory pin, 5-file diff) |
| G1 | science: AUD160 / R1 regression tests, kit X161, route registry, PF v0.19.0 | PASS (PF v0.19.0 re-cut bound; PF130 bound, PF v0.19.1 pinned) |
| G2 | acceptance kit `SX-ACC-1.6.1-1` on the real display (495 / 12) + ATA 0.11.1 | PASS (495 / 495; configured ATA 455 + 15 subtests) |
| G3 | suite of record (runner F161) + traceability reconciliation on it | PASS (RECONCILED 9806 / 0 fail, 265 declared skips; trace REVIEW_REQUIRED) |
| G4 | offline firewall test and four-version matched performance, **run by the owner personally** | PENDING_OWNER (not DEFERRED; never PASS before the owner's runs) |
| G5 | Q1 / Q2 on the same frozen build + fresh-context review | REVIEW_REQUIRED (Q1 50 + 18 review, Q2 33 + 8 review, 0 FAIL; G5 review GO) |
| G6 | no open P0–P2, no unapproved P3, privacy gate, owner authorization | PENDING (privacy: identifier + host gate PASS on 8 assets and history; owner authorization open) |

Registers: [Gate register](Gate_Register_v1.6.1.csv), [Run register](Run_Register_v1.6.1.csv),
[capability register](capability_register_v1.6.1.csv) (generated from the live code; no capability changed since
v1.6.0), [manual acceptance plan](manual_acceptance_v1.6.1.md), [owner-attended steps](OWNER_ATTENDED_STEPS.md).
