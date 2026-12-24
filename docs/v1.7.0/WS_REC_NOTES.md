# Workstream rec (internal v1.6.4 records + v1.7.0 register scaffold)

Branch v164/rec from 2f3a4ec9. Records only; no application code, no inherited test edited.

## Done
1. **v1.6.3 lineage** (correction list, last bullet of "Internal v1.6.4"; review rows "Evidence lineage" / "Owner
   readiness"). `docs/v1.7.0/v1.6.4/make_v163_lineage.py` maps each of the 35 populated register references to raw
   archive (private raw evidence ZIP) and public archive (`StatExplore-1.6.3-Evidence.zip`, same bytes as the stage-1
   sanitizer output and as the GitHub v1.6.3 asset digest, checked read-only). Result: all 35 raw hashes equal the
   register; 34 references sit in Q1 `812f862a` (25) and Q2 `3f64f3f8` (9), whose container hashes differ only because
   `sanitize_evidence_v151` 1.0.1 redacted the user name (3 text logs, Q1) and machine name (junit.xml hostname: 52 in Q1,
   26 in Q2), reissued each archive's SHA256SUMS.txt and re-zipped; every referenced `stage.json` is present in both with
   identical SHA-256 (transform identity). N07 acceptance archive identical. N09 has no reference.
   - Repo (sanitized): `docs/v1.7.0/v1.6.4/V163_LINEAGE.md`, `V163_LINEAGE.csv`, `SX163OB_SHA256SUMS.txt` (byte copy,
     `fb42a459...`, 32 entries + itself = 33 files).
   - Private (not in the repo): `<v1.7.0 work folder>/private\v163_lineage\` — `V163_LINEAGE_PRIVATE.csv` (container chains,
     changed members with redaction counts), `V163_LINEAGE_PRIVATE.md` (locations of raw/public/ledger/sanitizer, the two
     private supplements, the two review reports REVIEW1.md / FINAL_AUDIT.md, SX163OB built folder and relocated copy),
     `SX163OB_SHA256SUMS.txt`.
2. **Supplements / reviews**: owner_bundle_1.log `813ba431...`, blocked Q1 `7645feb2` zip `b1d21950...` (container
   `ea1474a8...`); REVIEW1.md `1980031b...`, FINAL_AUDIT.md `4b7d32dd...`.
3. **Authority**: publication authorized by the owner in chat on 2026-12-23 (quoted in V163_LINEAGE.md section 4). No
   separate owner P3 authorization for deferring FREEZE163-02 was given (the v1.6.3 freeze-note wording was the
   integrator's disposition); it is fixed in v1.6.4 by workstream run.
4. **Register scaffold**: `docs/v1.7.0/register_v1.7.0.csv` = the 36 inherited rows byte-identical (BOM, CRLF, 16 columns
   in order) + Requirement, Test IDs, Exact inputs, Expected, Actual, Build, Evidence, Reviewer, Status. Inherited rows are
   `INHERITED_HISTORICAL` with empty Actual/Build/Evidence/Reviewer; no fresh rows (nothing has run on new bytes). Fresh
   rows: Origin "Fresh v1.7.0", ids F###, statuses PASS / FAIL / SKIP / PENDING / NOT_RUN / BLOCKED / OWNER_DEFERRED;
   the validator refuses the v1.6.3 build, reuse of an inherited evidence archive hash, PENDING/NOT_RUN with an Actual,
   PASS/FAIL without inputs/expected/actual/evidence, OWNER_DEFERRED without an OWN-id, SKIP without a reason.
   `docs/v1.7.0/verification_tracker_v1.7.0.csv` = owner tracker (33 rows) byte-identical + "Test ID mapping" column
   (";"-separated, no commas/quotes; the owner's own empty "Test IDs" column is left untouched).
   Generator/validator `docs/v1.7.0/make_register.py` (`--check`); regenerating keeps appended rows/mappings.
   Note: the handoff `history/register.csv` equals `docs/v1.6.3/qualification/Qualification_Register_v1.6.3.csv` plus one
   stray trailing LF; the scaffold drops that empty line (both hashes pinned and checked).

## Tests
`tests/test_v170_register.py`: 15 passed (`t_rec.bat reg tests\test_v170_register.py`, basetemp <temp>/7rec_reg):
pins, 36-row byte identity, no transferred pass, byte-identical regeneration, 8 validator red/green controls, tracker,
lineage records, no host paths in the public records.

## Open items / owner questions
- Later workstreams append fresh rows / fill mappings, then run `make_register.py --check` and this test.
- The v1.6.3 integrator disposition of FREEZE163-02 as "accepted P3" stays in the historical freeze notes (append-only);
  this record states that it was not an owner authorization.
