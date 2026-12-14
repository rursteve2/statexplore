# v1.6.0 workstream CLOSE — notes for the integrator

Scope: G0 baseline verification and the v1.5.1 closeout actions 1–7 of the owner directive of 2026-12-14
(OWN-151-06). Records and post-build tooling only: no file under `src/`, `packaging/`, `r/`, `qa/` changed; no build,
tag, release or published asset touched.

| Requirement | Status | Output |
|---|---|---|
| G0 baseline identity (11 §G0) | DONE | `docs/v1.6.0/closeout/BASELINE_VERIFICATION.md`: 10 / 10 pinned hashes = Baseline_Assets.csv = release SHA256SUMS (all 19 assets of v1.4.0 / v1.5.0 / v1.5.1 verified); tag v1.5.1 -> 2d8f5fd; dev/v160 descends; commits after the build = records / docs / tests / post-build tooling; portables extracted to `E:\sx_v160_work\baseline\<tag>\portable\` |
| Closeout 1 decision register | DONE | generator + registers (`docs/v1.5.1/make_registers.py`, decision / defect / gate CSVs) |
| Closeout 2 records reconciliation | DONE in repo; GitHub description NOT edited | acceptance record v1.1, checklist; proposed release text: `closeout/CLOSEOUT_RECORD_v1.5.1.md` §5 |
| Closeout 3 privacy derivative (X03) | PARTIAL (built + verified, not published; repo / source ZIP / history need owner decision) | `closeout/privacy/` |
| Closeout 4 closure audit | DONE | `docs/v1.5.1/closure_audit/` |
| Closeout 5 carry-forward | DONE (list) | `closeout/CARRY_FORWARD.md` (34 rows) |
| Closeout 6 perf / offline mandatory | DONE (records) | `CARRY_FORWARD.md` §C |
| Closeout 7 record | DONE | `closeout/CLOSEOUT_RECORD_v1.5.1.md` |

Tests (exact node ids):
- `tests/test_v160_close_privacy.py::test_INT_151_11_scanner_self_test_positive_and_negative_controls`,
  `::test_INT_151_11_derivative_removes_token_reissues_manifests_and_verifies`,
  `::test_INT_151_11_verify_adverse_controls` — synthetic token; independent oracle = stdlib zipfile / json re-read and
  hashlib per member; 3 passed (`t_close.bat priv3`).
- Existing `tests/test_v151_docs.py` (21 nodes) after every records change: 21 passed (`docs3`).

Files touched outside the closeout area (merge risk): `.gitattributes` (one line `docs/v1.5.1/closure_audit/** -text`);
`docs/v1.5.1/make_registers.py` and the generated v1.5.1 CSVs / records (the integrator owns registers; changes are
additive columns + OWN-151-06 + texts of G4 / G6 / A02 / EVID-R04 / QUAL-OBS-06).

Owner decisions needed: INT-151-11 remainder (publish derivatives where / how; tracked fixtures, source ZIPs, git
history), INT-151-12, SX151-PRIV-OBS-01, SX151-KL-01 / -02 (not named in the directive), CF-28 option.

Test-encodes-history note (not a defect, reported as required): `tests/test_v151_docs.py::test_V151_docs_decision_register`
asserts every INTEGRATOR_DEFAULT row has status PROPOSED_PENDING_OWNER_RATIFICATION. The ratification is therefore
recorded in new columns and the status column keeps its publication-time value. If the owner wants the status column
itself to change, that test needs an owner-approved superseding test (SUPERSEDED_TESTS.md pattern).

Proposed kit / ATA / PF checks: PF129 privacy part = run `tools/v160_closeout/scan_identifier.py` (and the strict
verifier without the allow-list entry) over every v1.6 public asset; v1.6 kit must not ship the two affected fixtures
(append-only sanitized replacements, new ids).

Scratch / large outputs (not committed): `E:\sx_v160_work\close\` (scan reports with masked contexts, derivatives,
strict-verifier logs); private identity input stays at its v1.5.1 location outside the repository.
