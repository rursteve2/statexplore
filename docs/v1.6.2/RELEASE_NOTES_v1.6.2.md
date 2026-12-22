# StatExplore 1.6.2: release notes (DRAFT — private candidate, qualification pending)

> Links are relative to `docs/v1.6.2/`. Draft written before the freeze. Every qualification field below is
> **PENDING** until the frozen candidate exists and its evidence is bound; nothing here is reported as a pass without
> evidence. Nothing of the v1.6.1 qualification (build `e23cff2`) is transferred to v1.6.2 (OWN-162-03).

**Status: private candidate, qualification pending.** A corrective release of the published v1.6.1 (build `e23cff2`)
after an independent post-release audit; no new features (OWN-162-04). The application reports version **1.6.2**; its
build metadata carries no candidate label (`_build.json` `"candidate": null`). The frozen candidate stays private and is
returned for independent review: no publication, tag or GitHub release of v1.6.2 and no move to v1.7 without the owner's
explicit approval (OWN-162-01 / -02). The qualification is developer-side (operator agent + fresh-context review),
**not independent human certification**.

## 1. Candidate identity

| Field | Value |
|---|---|
| Version / candidate label | 1.6.2 / none |
| Build commit | PENDING (the frozen candidate does not exist yet) |
| Portable SHA-256 | PENDING |
| Acceptance kit | `SX-ACC-1.6.2-1` (502 checks / 12 measurements = `SX-ACC-1.6.1-1` unchanged + case X162), SHA-256 PENDING |
| ATA adapter / contract | 0.11.2 / ATA-CONTRACT-1.10.0 (unchanged); ATA kit SHA-256 PENDING; runtime rule CANDIDATE_INVENTORY_1.6.0 (unchanged) |
| Qualification runner | FQ162 1.0.0-F162.0 (binding PENDING); performance protocol revision PERF162-REV-1 |
| Permanent Fixtures | PF130 bound from this candidate's gate evidence (PENDING); cumulative history preserved |
| R packages | unchanged since v1.6.0 (worker.R and `r/packages.lock.json` byte-identical) |

### 1.1 Assets (planned, private until the owner decides)

`StatExplore-1.6.2-portable.zip`, `statexplore-1.6.2-source.zip`, `StatExplore-1.6.2-Acceptance-Kit.zip`,
`StatExplore-1.6.2-ATA-Pilot-Kit.zip`, `StatExplore-1.6.2-Qualification-Runner.zip`, `StatExplore-1.6.2-Evidence.zip`,
the applicable Permanent Fixtures archives and `SHA256SUMS.txt`; every asset passes the identifier / privacy gate before
any hand-over; private evidence stays out of public release assets.

## 2. What changed (corrections)

| Finding | Severity | Change | Evidence |
|---|---|---|---|
| AUD161-001 | P2 (proposed by the audit; owner ratification requested, INT-162-01) | A **date column under numeric or occasion-index time coding** is refused with `d03.reshape.invalid_spec`, naming the column and its type and pointing to **Date / time coding with explicit units and an origin** (no origin is ever inferred). In v1.6.1 the numeric conversion turned a blank date into a finite storage sentinel: in the audit's two-row workbook (one date, one blank) the inspector counted 1 eligible person with a gap near 9.22 × 10^18, valid dates were read as storage ticks, and the occasion index ranked the blank first. Dates are now recognised before any numeric conversion at every resolution (s / ms / us / ns), with time zones, as periods and as object values; durations are refused in the same way; a value that was missing before conversion and numeric after it is refused. The Date / time control is unchanged (1 missing time, 0 eligible, no gap). | `tests/test_v162_aud161.py`; kit X162; [defect register](defect_register_v1.6.2.csv) |
| W2L-01 … W2L-05 | P3 (proposed; API only, INT-162-03) | **Wide → long with a declared time coding** validates the declared time values under that coding before returning the dataset: `['0','bad','1']` and `['0','Inf']` are refused with `d03.reshape.invalid_spec` under numeric and occasion-index coding, `[0,2,7]` with an occasion index with `d03.time.equidistant_substitution`; `[0,2,7]` under numeric coding stays valid. Stored values stay as declared and the coding stays recorded in the provenance. A spec without a coding (what the Restructure dialog creates) keeps uncoded text labels — unchanged. | `test_W2L_*`; kit X162.reshape.declared_coding |
| G5-04 | P4 (pre-existing; fixed, INT-162-04) | The inspector's irregular-gap count uses the same spacing tolerance as the occasion index (`equally_spaced`: absolute 1e-12 × max(1, first gap), no relative tolerance): [0, 0.1, 0.2, 0.3] is regular, [0, 0.1, 0.2, 0.4] irregular. Raw gaps are still reported. The v1.6.1 disclosure of this limitation is withdrawn. | `test_G5_04_*`; kit X162.inspect.decimal_spacing |
| DEV162-01 | P3 (proposed; found while testing the fix) | Under Date / time coding, time-zone aware dates with a naive origin raised a raw TypeError; now a time-zone aware date needs an aware origin and a naive date a naive origin (typed refusal otherwise). Numbers and durations under Date / time coding are refused (v1.6.1 read numbers as nanoseconds since 1970). | `test_AUD161_001_timezone_aware_dates`, `test_AUD161_001_durations_and_numbers_are_not_dates` |

No estimator, fitted model, stored result or report changed: the audit established no fitted-model error, and input
data and missing masks are never modified (the tests compare deep copies before and after).

## 3. Behaviour change and compatibility

- **Behaviour change (INT-162-05):** a **complete** date column under the default numeric coding was accepted by
  v1.6.1 — long → wide ordered the wide columns correctly (by storage ticks) and the inspector reported gaps in ticks —
  and is now refused with the pointer to Date / time coding. Choose **Date / time** coding with units and an origin for
  calendar dates.
- **Date / time coding:** value = (date − origin) in seconds / unit length (elapsed absolute time: a daylight-saving day
  is 23 or 25 hours); periods use their start time; text dates keep the existing route.
- **Refusal ids:** no new id (INT-162-02); the new cases use `d03.reshape.invalid_spec` and
  `d03.time.equidistant_substitution`. The inspector shows the refusal in its report pane (no new dialog).
- **Wide → long API:** a declared coding that does not fit the declared times is now refused instead of being recorded
  as provenance only.
- Nothing else changed: no new capability, refusal id, education route, lesson or R package; the typed record schema,
  report profile and project format are unchanged ([capability register](capability_register_v1.6.2.csv): every row
  unchanged since v1.6.1).

## 4. Impact analysis (downstream consumers; actual impact separated from theoretical exposure)

| Consumer | v1.6.1 impact |
|---|---|
| Longitudinal inspector (Mixed & Longitudinal Models > Inspect) | **Actual:** false eligibility, sentinel gap and tick units for date columns under numeric coding |
| Occasion index (API; the dialog has no occasion option) | **Actual (API):** a missing date ranked first |
| Long → wide (same dialog) | A missing date was refused by the separate missing-time pre-check (no false row); complete dates: correct order, tick-valued keys — no wrong data, now refused for clarity |
| Wide → long (API; the GUI creates uncoded specs) | The five audit probes were accepted (API observations, no GUI failure) |
| Growth / residual structure models, mixed / longitudinal model pages, model editor, discovery, screening, EDA selectors | **None:** date columns never reach them (non-numeric storage refused / excluded) |
| Longitudinal pre-flight AR(1) gap note | **Theoretical only (OBS162-01, P4):** an API call with a date column would compute an advisory note on ticks; the GUI excludes date columns; not changed (INT-162-10) |

Details: [WS_DEV_NOTES.md](WS_DEV_NOTES.md) §2 – §4.

## 5. Known limitations, refusals and disclosures

Every v1.6.1 limitation, refusal and disclosure stays in force unchanged
([v1.6.1 release notes](../v1.6.1/RELEASE_NOTES_v1.6.1.md) §4; carried rows in the
[defect register](defect_register_v1.6.2.csv)), except G5-04, which is fixed. Further:

- OBS162-01 (P4, theoretical exposure): the longitudinal pre-flight AR(1) gap note is not changed (§4).
- FREEZE162-01 (P4, test hygiene): `tests/test_v161_pf0191.py` was added after the v1.6.1 build without a runner stage;
  the FQ162 runner assigns it one (INT-162-09).
- Display scaling, accessibility, installer, upgrade, rollback / uninstall and clean-machine qualification remain
  deferred to v1.8 (owner-approved), recorded separately from G4.

Traceability: the 708 v1.6.1 rows are carried unchanged (column `v162_change`), plus three new D03 rows mapped to exact
test node ids and kit X162. Mapping is not acceptance:
[requirements_traceability_v1.6.2.csv](requirements_traceability_v1.6.2.csv).

## 6. Decisions

[DECISIONS_v1.6.2.md](DECISIONS_v1.6.2.md) and the generated [decision register](decision_register_v1.6.2.csv):
OWN-162-01 … OWN-162-07 (owner instructions of 2026-12-19, as relayed) and the proposals INT-162-01 … INT-162-10
(pending owner ratification); every v1.6.1 decision is carried with its status.

## 7. Qualification (all PENDING; G4 PENDING_OWNER)

| Gate | Content | Status |
|---|---|---|
| G0 | identity of the frozen v1.6.2 candidate, ancestry incl. v1.6.1 `e23cff2` | PENDING |
| G1 | science: AUD161-001 / W2L / G5-04 regression tests, kit X162 with red controls, auditor scripts, PF130 | PENDING |
| G2 | acceptance kit `SX-ACC-1.6.2-1` on the real display (502 / 12) + ATA 0.11.2 + the attended real-Excel AUD161-001 step | PENDING |
| G3 | suite of record (runner F162), mandatory stress checks (OWN-162-06) + traceability reconciliation | PENDING |
| G4 | offline firewall test (positive control, scoped temporary rules, cleanup and restoration proof) and four-version matched performance (PERF162-REV-1), **run by the owner personally** | PENDING_OWNER (not DEFERRED; never PASS before the owner's runs) |
| G5 | Q1 / Q2 on the same frozen build, the 26-row review register + fresh-context review | PENDING |
| G6 | zero unresolved P0–P2, no unapproved P3, privacy gate, owner authorization | PENDING |

Registers: [Gate register](Gate_Register_v1.6.2.csv), [Run register](Run_Register_v1.6.2.csv),
[capability register](capability_register_v1.6.2.csv), [manual acceptance plan](manual_acceptance_v1.6.2.md),
[owner-attended steps](OWNER_ATTENDED_STEPS.md).
