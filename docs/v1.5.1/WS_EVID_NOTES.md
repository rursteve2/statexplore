# v1.5.1 workstream `evid` — SX150-EVD-001 (public evidence packaging)

No application source changed. New: `tools/sanitize_evidence_v151.py`, `tests/test_v151_evid_sanitizer.py`,
`docs/v1.5.1/READ_TIME_NOTES_v1.5.0_records.md`, this file. Corrected public derivative built outside the repository:
`evidence/work/evid/out/StatExplore-1.5.0-Evidence.public-2.zip` (workspace path; it ships as the separate DRAFT
release asset `StatExplore-1.5.0-Evidence.public-2.zip`, not inside the v1.5.1 evidence ZIP).

## 1. Reproduction on the released asset

- Released asset `StatExplore-1.5.0-Evidence.zip` (`<v1.5.0 release work folder>/release/assets/`): SHA-256
  `1bef183b32758d367ddaf04aad920fe2228dab4ec88f4c725b1477a82e7fa42e`, equal to the release `SHA256SUMS.txt` and to
  `in/Released_v1.5.0_Asset_SHA256SUMS.txt`.
- Auditor probe (`evidence_probe.py`, SHA-256 `ebda3cfc…0311`, equal to the round-1 `SHA256SUMS.txt`), run as
  `python3 -I evidence_probe.py <asset>` from a scratch dir: Q1 (public `ecf03f16…`) 17/17 XML malformed, 24/1945
  manifest mismatches; Q2 (public `6af2870d…`) 10/10 malformed, 15/1898 mismatches; 0 missing. Output byte-for-byte equal
  (as JSON) to the auditor's `evidence_probe_results.json`. Saved: `evidence/work/evid/redgreen/red_evidence_probe_public-1.json`.
- The strict verifier over the WHOLE asset at every depth (`verify`) finds more than the probe checks:
  **52 malformed XML** (8 `suite_of_record/full9_g*.xml`, 17 Q1, 10 Q2, 17 in `predecessors/SX_F150_Q1_…271a0a6c.zip`),
  **64 manifest-line mismatches** (24 Q1, 15 Q2, 24 predecessor Q1, 1 the deliberate adverse control
  `Q2!ata_adverse/bad_checksum.zip`, which mismatches in the original too), **0 privacy hits** (positive control
  detected). `redgreen\red_strict_verify_public-1.{txt,json}`.

Reachability / impact: release evidence only (no GUI, API, export or replay route of the application). Public-1 is
privacy-clean but not machine-verifiable: an auditor cannot parse the JUnit evidence or check the manifests, and the
nested ZIPs that needed no redaction (ATA pilots, kit result archives) were re-compressed, so even their bytes no longer
match the original SHA-256. Proposed severity: **P3** (evidence integrity / packaging; no effect on application
results), as proposed by the auditor.

## 2. Root cause

`<v1.5.0 release work folder>/release/mk_release_v150.py` (`sub()`, `sanitize_zip()`): byte replacement of the host / user name by
`<host>` / `<user>` in every text member regardless of format (the JUnit `hostname="…"` attribute became
`hostname="<host>"`: not well-formed); every nested ZIP was rewritten (re-compressed) even when no member changed; the
member manifests (`SHA256SUMS.txt`, `RESULT_SHA256SUMS.txt`) were never re-issued; the privacy scan ran, but no
format or manifest check. Adjacent routes checked: outer text members (`suite_of_record`, `ata_configured`, network,
predecessors) — same pattern, the 8 `full9` XML files broken (auditor AUD150-E01); the Qualification-Runner asset
(`sub()` applied to text) — re-checked as part of R6 only, not in scope of this repair; the earlier repository tools
`tools/sanitize_evidence.py`, `tools/sanitize_junit.py`, `tools/make_public_fixtures.py` already used XML-safe tokens —
the v1.5.0 release script did not reuse them (common root cause: release packaging bypassed the existing authority).

Private originals located (read-only; SHA-256 checked before and after every run, all 68 files unchanged:
`evidence/work/evid/originals_before.sha256`): Q1 `fq\bind\FQ150\Results\SX_F150_Q1_20261213_181743_7a06b326.zip`
`6aa0a13f65eb6411d95c8142153a3ab7bd4ff28bd58fc2d268d790ca5a56b27b`, Q2 `…\SX_F150_Q2_20261213_192959_2906b10d.zip`
`eda2d9ab88b8a8ab3dd211396b773ad5c6e719ae758fdb7c82c4a2f377abfd07`, predecessor Q1 `evidence\predecessors\…271a0a6c.zip`
`9f25ed47…`, the 6 pilot / kit archives, and the outer text members — each matches the `original_sha256` in public-1
`SANITIZATION.txt` (zips) or reproduces public-1 bytes exactly through the v1.5.0 substitution (text). Identity
occurrences actually present in Q1: computer name in 17 JUnit `hostname` attributes, user folder in 3 configured-ATA
text files (7 occurrences); Q2: computer name in 10 JUnit files. Nothing else.

## 3. Fix: `tools/sanitize_evidence_v151.py` (reusable for the v1.5.1 qualification evidence)

`sanitize ORIGINAL.zip PUBLIC.zip --ledger L.csv [--report R.json]`, `verify ARCHIVE.zip [--expect E.json]`,
`counts ARCHIVE.zip [--glob]`, `compare ORIGINAL.zip PUBLIC.zip --ledger L.csv`. Stdlib only (runs with `python -I`).
- Identities from the environment (USERNAME / COMPUTERNAME / USERPROFILE) + optional private `--identity-file`
  (e-mails); never hard-coded or written. Short (<5 chars) / non-plain values refused.
- Tokens `REDACTED-USER` / `REDACTED-COMPUTER` / `REDACTED-EMAIL` (valid in XML text and attributes, JSON, CSV).
  Raw-byte replacement (everything else byte-identical), then format-aware proof: XML (ElementTree), JSON, JSON Lines,
  CSV/TSV (csv strict) parsed before and after; the derivative must equal the original with the same redaction applied
  to every parsed string; JUnit outcome counts compared. UTF-16 text handled.
- Members without identity copied byte-for-byte; nested ZIPs rebuilt only when a member changes (ZipInfo fields and
  archive comment kept). Manifests listing a changed member re-issued (iterated); a line that was wrong in the ORIGINAL is
  reported, never fixed.
- Ledger: every member at every depth: container, original member, original SHA-256/size → public member, SHA-256/size,
  transform, redaction counts.
- Typed refusals (nothing written): `SX-EVID-BINARY-IDENTITY`, `SX-EVID-ORIGINAL-MALFORMED`,
  `SX-EVID-REDACTION-BROKE-FORMAT`, `SX-EVID-SEMANTIC-CHANGE`, `SX-EVID-COUNTS-CHANGED`, `SX-EVID-DERIVATIVE-INVALID`,
  `SX-EVID-ORIGINAL-CHANGED`, `SX-EVID-OUTPUT-EXISTS`, `SX-EVID-IN-PLACE`, `SX-EVID-NO-IDENTITY`,
  `SX-EVID-SHORT-IDENTITY`, `SX-EVID-IDENTITY-CHARS`.
- Strict verifier: every XML/JSON/JSONL/CSV member parses (a `.csv` whose content is JSON — ATA case inputs — is checked
  as JSON), every manifest line verifies, CRCs, privacy scan = `packaging/build.py` `identity_patterns` + `_scan`
  (escaped / UTF-16 / zip / gzip / zlib streams) + bare user name + e-mails (text members) + `Users/<name>` outside an
  allow list (system folders, synthetic `Probeuser` / `me`, placeholders; the public Test50 fixture's folder through the private identity file, INT-151-11) + identities
  inside parsed XML/JSON strings (entity-escaped). Positive control (identities planted raw / escaped / UTF-16 / in a zip /
  in a zlib stream / XML entity) must all be detected or the verification fails. A problem present byte-identically in
  the original is only accepted when declared (`--expect`); privacy hits can never be declared.

## 4. Corrected derivative (built, not published)

`evidence/work/evid/out/StatExplore-1.5.0-Evidence.public-2.zip` — **SHA-256
`01f93ea81da278147570eedb38c1794c7044a7546e4e53ac181effafeb0447c7`**, 241,031,241 bytes, 87 top-level members, built by
`evidence/work/evid/mk_public2_v150.py` (copy inside the archive under `packaging/`, with the tool, SHA-256
`60d230eb…6a45` = commit bb2f9b3) with WSL Python 3.14 `-I`. Same layout as public-1 plus `SUPERSESSION.md`, new
`README.txt`, `ledger/ORIGINAL_TO_PUBLIC_LEDGER.csv` (30,494 rows; 65 non-identity), `ledger/SANITIZATION_SUMMARY.json`
(per-member provenance + per-archive verification), `EXPECTED_PRE_EXISTING_PROBLEMS.json` (1 entry: the adverse control),
`records_v1.5.1/READ_TIME_NOTES_v1.5.0_records.md`, `superseded_public-1/` (public-1 SANITIZATION.txt and README.txt
verbatim, auditor probe output and strict verification of public-1), and an outer `SHA256SUMS.txt`.
Public-1 is not replaced; records/, pf102/, review/ are byte-identical to public-1.

| archive | original SHA-256 | public-2 SHA-256 | changed |
|---|---|---|---|
| qualification Q1 | `6aa0a13f65eb6411d95c8142153a3ab7bd4ff28bd58fc2d268d790ca5a56b27b` | `9fb875547fc8104498b74a18e95c49fe3dab7104780aac19ef9c275b65146fa0` | 17 XML, 3 text, SHA256SUMS.txt |
| qualification Q2 | `eda2d9ab88b8a8ab3dd211396b773ad5c6e719ae758fdb7c82c4a2f377abfd07` | `0536deca2aee0afbd22c7af024541a7623a603c6dc44b04c60960d61f91f88aa` | 10 XML, SHA256SUMS.txt |
| predecessor Q1 271a0a6c | `9f25ed47a157c70011535bfcfacab6dc72952fff8230806cd3f73eec03ec1fce` | `a3bcb704311f278fcef8a309467710245d49c4317d37d8b140036af3385ae71f` | 17 XML, 3 text, SHA256SUMS.txt |
| 3 ATA pilots, kit rd3 / rd4 / rd5 results | as public-1 SANITIZATION.txt | **identical to the originals** | none |

Verification of public-2:
- Auditor probe: Q1 17 XML / **0 errors**, 1945 entries / **0 mismatches** / 0 missing; Q2 10 XML / **0 errors**, 1898 /
  **0 mismatches** / 0 missing (`redgreen\green_evidence_probe_public-2.json`).
- Strict verifier (whole archive, every depth): 30,507 members; parsed 13,332 JSON, 8,528 CSV, 109 JSONL, 772 XML;
  **0 parse errors**; 34 manifests / 33,379 lines, **0 undeclared mismatches** (1 declared pre-existing: the adverse
  control); **0 privacy hits**; positive control: all forms detected; exit 0 (`redgreen\green_strict_verify_public-2.*`).
- Legacy release scan `privscan.py` over public-2: 70 pattern matches, all allow-listed names (`Probeuser`/`probeuser`
  32, `me` 11, the public Test50 fixture's folder 12, `REDACTED-USER` 15), 0 identity values; on the original Q1 it reports 48 matches including
  the identity (positive control).
- `compare` with the private originals (developer-side; needs the originals): Q1 4,783 ledger rows, Q2 12,848 rows, every
  original and public member hash matches the ledger, every redacted structured member re-checked, JUnit totals equal;
  ok (`evidence/work/evid/repro/compare_Q1.json`, `compare_Q2.json`). Standalone sanitize of Q1/Q2 reproduces the
  public-2 member bytes exactly (deterministic).
- Test counts recovered from the published XML (public-2), equal to the private originals: suite of record `full9`
  8 files, **6159 tests, 247 skipped, 5912 passed, 0 failures, 0 errors** (originals re-parsed: same); Q1 17 XML 6530
  (6272 passed, 258 skipped; includes configured ATA 421); Q2 10 XML 4019 (3767 passed, 252 skipped); predecessor Q1
  6530 with 184 failures (the recorded failed fead1af Q1, V150-Q1-01). These are recounts of recorded results, not a
  fresh independent run; public-1 `suite_of_record` could not be counted at all (8/8 malformed).
- Not claimed: no byte verification of the private Q1/Q2 originals is possible from public-2 (the runner's Q1 pin names
  the private original); identity copies (pilots, kit archives) do equal the original SHA-256 recorded in public-1.

## 5. Placeholders / stale metadata (AUD150-E03)

Documented as read-time corrections in `docs/v1.5.1/READ_TIME_NOTES_v1.5.0_records.md` (also inside public-2), R1–R10:
Gate register identity columns `PENDING` in all 14 rows and Test register `candidate_commit` `PENDING` (root cause:
`docs/v1.5.0/make_registers.py` lines 68-70 never filled); `@@PENDING:real_display_b2_b3` → B2 31/31, B3 23/23 in Q1
and Q2 real-display frozen_acceptance; Evidence ZIP records are the pre-publication snapshot (publication values filled
on main 6cb4473); G6 / ATA-G6 "waits for publication" stale; runner README / binding report "UNBOUND" while
`BINDING_F150.json` is BOUND; public-1 README scope; archive suffix vs session run_id (independent uuid, not a mismatch);
6159/247/5912 inventory. No published v1.5.0 byte was changed.

## 6. Tests

`tests/test_v151_evid_sanitizer.py` (11 tests, synthetic identities only; independent oracle = stdlib parse + hashlib +
own JUnit count + plain substring identity scan + the probe's manifest rule, at every depth):
`test_SX150_EVD_001_oracle_detects_v150_packager_defect`, `..._derivative_parses_and_equals_redacted_original`,
`..._manifests_reissued_identity_members_byte_identical`, `..._ledger_maps_every_member`,
`..._no_identity_left_positive_control`, `..._binary_member_with_identity_is_refused`, `..._glued_identity_fails_closed`,
`..._entity_hidden_identity_detected`, `..._short_or_unsafe_identity_refused`, `..._cli_sanitize_verify_counts`,
`..._pre_existing_problem_declared_for_archive_inside_archive`.
- Green: `cmd.exe /c 'evidence/work/t_evid.bat green2 tests\test_v151_evid_sanitizer.py -v'` → 11 passed
  (`evidence/work/evid/redgreen/green_test_v151_evid_sanitizer.txt`).
- Red (`evidence/work/evid/red_evid.bat`: PYTHONPATH and SX_EVID_TOOL_ROOT = `<v1.5.0 build worktree 241076d>`, i.e. 241076d, which has
  no format-aware sanitizer) → 1 passed (the characterization of the v1.5.0 packager, passes by design), 10 errors
  (`redgreen\red_test_v151_evid_sanitizer.txt`). The substantive red evidence is the released asset itself (probe and
  strict verifier on public-1, section 1) vs green on public-2 (section 4).
- Positive controls: valid synthetic paths (`Probeuser`, `C:/Users/me/a.csv`) kept; members without identity byte-identical;
  JUnit outcomes unchanged; adverse manifest kept wrong.
- Regression of neighbouring evidence tools (unchanged): `tests/test_b3_evid.py tests/test_v150_fix_public.py` → 27 passed.

## 7. Residual, decisions, integrator items

- Owner decision needed: whether / when to attach `StatExplore-1.5.0-Evidence.public-2.zip` to the v1.5.0 release (as an
  added asset with a release-note line; the published assets and `SHA256SUMS.txt` must not be altered — an added asset
  would need its own checksum line in a separate file or a note) or ship it only with v1.5.1 evidence. Not published.
- Use the tool for the v1.5.1 Q1/Q2 evidence and run `verify` (exit 0) before publishing; add to the v1.5.1 release
  packaging: `verify` of the Evidence ZIP as a mandatory gate (proposed kit/ATA check: none — this is packaging, not
  application behaviour; proposed release-gate check: strict verifier exit 0 + auditor probe 0/0).
- Integrator (records): fill `make_registers.py` identity constants for v1.5.1, add a no-`PENDING`-in-identity-fields
  check, re-issue the runner README heading from `BINDING_F150.json` at seal time (READ_TIME_NOTES root-cause paragraph).
- Limitations: generic e-mail detection only in text members (binary noise); the bare user-name token rule redacts the
  name anywhere it stands alone (none found outside paths in v1.5.0 evidence); a name glued to letters is refused, not
  rewritten. The Qualification-Runner asset was not re-packaged (only R6 documented).
- Files touched outside my area: none (new files only; `packaging/build.py` is imported read-only).

## Review follow-ups (2026-12-14, records review R-04 / R-05, diff review F1 / F5)

`tools/sanitize_evidence_v151.py` (outside `src/statexplore`: the src digest and the portable are unchanged):
- R-04: redaction and strict verification cover 8.3 short paths (the account's own `STEM~n` is redacted; any other
  account's short folder fails closed), `home/<name>` folders (WSL / Linux, incl. `\\wsl.localhost\...\home\...`),
  non-ASCII account folders, Windows account SIDs (redacted to REDACTED-SID) and `OneDrive - <organisation>` folders
  (organisation redacted to REDACTED-ORG), at every nested depth; the positive control plants each form.
- R-05 / INT-151-11: the public Test50 fixture's folder name is no longer in tracked source; extra allowed folders are
  read from the private identity file (key `allowed_folders`). Packaging needs that key in the private file.
- F1: ZIP archive comments, member comments and directory-entry names are redacted and scanned by `verify`.
- F5: manifest lines with Windows separators resolve to their member and are re-issued; a line of a redacted member
  that cannot be re-issued refuses the run (`SX-EVID-MANIFEST-NOT-REISSUED`).
- Tests: `tests/test_v151_evid_sanitizer.py::test_SX151_EVID_*` (16): 15 red on the previous tool (60403c0), the
  `/`-separator positive control green on both; all 27 tests of the file green
  (`evidence/work/docsfix/redgreen/`). public-2 still verifies with the new tool (0 privacy hits, the one declared
  adverse-control mismatch; `evidence/work/docsfix/redgreen/verify_public2_final_tool.txt`).
