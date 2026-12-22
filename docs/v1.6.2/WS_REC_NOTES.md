# v1.6.2 workstream REC: pre-build records

Branch `v162/rec` from dev/v162 `550b16c8`. This reproduces template commit `a33bb27f` ("v1.6.1 records: registers,
release notes draft, manual plan, owner steps, freeze notes") one version further. It records everything that must exist
before the build. Values that only the frozen build produces stay `PENDING` in the registers / notes, or `@@…@@` in the
owner steps. No application code changed.

## Files

- `docs/v1.6.2/DECISIONS_v1.6.2.md`:
  - OWN-162-01..07: the owner instructions of 2026-12-19, as relayed. They cover the private frozen candidate; no
    publish / tag / waiver / v1.7 without approval; preserve bytes / tests / tolerances / refusals / deferrals /
    obligations; no feature expansion; zero unresolved P0–P2 and no unapproved P3; mandatory regression and stress
    testing; owner-attended checks pending until the owner performs them.
  - INT-162-01..10 (proposed):
    - 01: AUD161-001 severity P2.
    - 02: reuse of `d03.reshape.invalid_spec`.
    - 03: wide-to-long coding binding (W2L-01..05, proposed P3).
    - 04: G5-04 fixed, not deferred.
    - 05: the behaviour change.
    - 06: kit SX-ACC-1.6.2-1.
    - 07: ATA 0.11.2.
    - 08: FQ162 1.0.0-F162.0 / PERF162-REV-1.
    - 09: FREEZE162-01.
    - 10: the pre-flight AR(1) note left unchanged (OBS162-01, P4).
- `docs/v1.6.2/make_registers.py` (port of the v1.6.1 generator) builds five registers:
  - `decision_register_v1.6.2.csv` (56 rows): the 17 v1.6.2 rows + all 39 v1.6.1 rows. The carried rows keep their
    status unchanged; v1.6.2 re-confirms nothing.
  - `defect_register_v1.6.2.csv` (61 rows):
    - AUD161-001: P2 proposed, FIXED_PENDING_QUALIFICATION.
    - W2L-01..05: P3 proposed, API only, fixed.
    - G5-04: P4, now FIXED_PENDING_QUALIFICATION. This row replaces the carried v1.6.1 G5-04 row (same id and kind).
    - DEV162-01: the time-zone-aware raw TypeError, P3, fixed.
    - FREEZE162-01: P4, fixed in FQ162.
    - OBS162-01: P4, not changed.
    - The other 51 v1.6.1 rows are carried with their kind and severity, status suffixed "(carried from v1.6.1)".
  - `Gate_Register_v1.6.2.csv`: G0–G6 NOT_RUN / PENDING, G4 PENDING_OWNER, plus G08 SCOPE_ONLY.
  - `Run_Register_v1.6.2.csv`:
    - 8 developer-side runs, taken from the evidence tables of WS_DEV / WS_KIT / WS_ATA.
    - 19 qualification runs, all PENDING. They include STRESS_REGRESSION, REVIEW_REGISTER_26 and
      AUD161_ATTENDED_EXCEL; the PERF_* / OFFLINE* runs are PENDING_OWNER.
    - The 11 bound v1.6.1 qualification runs as history (`V161_*`, gate "-"). Nothing is transferred.
  - `requirements_traceability_v1.6.2.csv`:
    - The 708 v1.6.1 rows carried byte for byte. Each line is the v1.6.1 line followed by `,"<v162_change>"`.
    - `REMAP` is empty: v1.6.2 changes no v1.6.1 mapping.
    - 3 new D03 rows: `D03.v162.aud161_001_temporal_time_refusal`, `D03.v162.w2l_declared_coding_binding` and
      `D03.v162.g5_04_decimal_spacing`. They are mapped to exact node ids (no globs) in `tests/test_v162_aud161.py` and
      `tests/test_v162_kit_cases.py` (the X162 case and its red controls), and to kit ids X162.*.
- `docs/v1.6.2/make_capability_register.py` (wraps the unchanged v1.6.1 generator) builds
  `capability_register_v1.6.2.csv`: 653 rows, every row unchanged since v1.6.1, with notes on the reused
  `d03.reshape.invalid_spec` (AUD161-001 / DEV162-01 / W2L-01..04) and `d03.time.equidistant_substitution` (W2L-05 /
  G5-04).
- `docs/v1.6.2/RELEASE_NOTES_v1.6.2.md` (DRAFT, private candidate): what changed, the behaviour change, the impact
  analysis (actual vs theoretical), known limitations, decisions, and a qualification table that is all PENDING (G4
  PENDING_OWNER).
- `docs/v1.6.2/manual_acceptance_v1.6.2.md`:
  - Port of the v1.6.1 plan: 502 checks, X162, ATA 0.11.2, FQ162.
  - New attended step §2.23: build the two-row workbook in real Excel, then check that numeric coding is refused and
    that Date / time coding (days, origin 2020-01-01) gives 1 missing time, 0 eligible, no gap.
  - The offline section adds the positive control, scoped rules, cleanup and restoration proof; the firewall stays
    enabled.
  - This file makes `test_KIT162_manual_acceptance_guide_exists` green.
- `docs/v1.6.2/OWNER_ATTENDED_STEPS.md`: DRAFT, port of the v1.6.1 page.
  - FQ162 commands, paths and hashes are `@@…@@` placeholders. FQ162 is still running, so no runner file names are
    invented.
  - Baselines v1.4.0 / v1.5.0 / v1.5.1 are carried. The optional block and the rehearsal use v1.6.1 (6a86f9a0…).
  - The PERF162-REV-1 substitutions are listed for owner confirmation.
- `README.md`:
  - A "New in 1.6.2 (private candidate …)" section in the template's style, above "New in 1.6.1".
  - "Current version: 1.6.2 (… private candidate; the latest published release is v1.6.1)", and the "program reports"
    paragraph updated.
  - "Download (1.6.2): not available yet … Use 1.6.1 below".
  - **test_Q08 fix:** the 1.6.1 download section now names `StatExplore-1.6.1-Acceptance-Kit.zip` and the other
    published asset names, as in the published `SHA256SUMS.txt`.
- `tests/test_v162_records.py` (new, 6 tests):
  - exact version 1.6.2;
  - the README private section, with v1.6.1 as the download;
  - the release notes, manual and owner-step contents;
  - the registers are not stale, the statuses, G4 PENDING_OWNER and nothing transferred;
  - the 708 rows carried byte for byte and every new node id exists exactly;
  - capability `--check`, with no capability added.
- **Successor edit** to `tests/test_v161_records.py::test_REL161_readme_private_candidate_section` (only that
  assertion):
  - When the README carries `**New in 1.6.2** (private candidate`, it asserts that v1.6.1 is linked as published and
    that the 1.6.2 download is "not available yet".
  - Otherwise the original `("private candidate" in readme) != ("releases/tag/v1.6.1" in readme)` holds unchanged.

## Tests

`t_rec.bat r1`: test_v162_records, test_v161_records, test_v150_docs, test_v162_kit, test_v160_prefreeze_release,
test_f140_docs, test_b3_docs. Result: **55 passed, 8 skipped** (all skips are the declared historical-record bindings).
Log: `E:\sx_v162_work\ev\rec_r1.log`. test_Q08 and test_KIT162_manual_acceptance_guide_exists now pass.

## Open items (filled after the build)

- Fill the build-dependent fields: `FROZEN` / `RUN_RESULTS` / `GATE_RESULTS` in make_registers.py, every `@@…@@` in
  OWNER_ATTENDED_STEPS.md, and the identity table of the release notes.
- PERF162-REV-1 file names and FQ162 commands come from the FQ162 workstream.
- The PF version for the PF130 binding of v1.6.2 is not decided yet. It is recorded as PENDING, and no version is
  named.

## Owner questions

- Ratify INT-162-01..10. The severity of AUD161-001 is P2; W2L-01..05 and DEV162-01 are P3; G5-04 is fixed rather than
  deferred; the behaviour change is disclosed.
