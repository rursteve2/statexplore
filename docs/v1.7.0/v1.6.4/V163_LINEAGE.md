# v1.6.3 evidence lineage (internal v1.6.4, sanitized record)

Answers the v1.6.3 independent review rows "Evidence lineage" and "Owner readiness" (correction list, last bullet of
"Internal v1.6.4"). Names and SHA-256 only; the full private ledger (container chains, sanitizer member transforms with
redaction counts, storage locations) is kept off the repository with the developer's private v1.6.3 material.
This is a historical record: it adds no runtime result and is not reused to test new bytes.

Files: `V163_LINEAGE.csv` (one row per populated register reference), `SX163OB_SHA256SUMS.txt` (owner bundle manifest),
builder `make_v163_lineage.py` (stdlib; all locations passed as arguments).

## 1. Raw -> public archives

The public evidence asset `StatExplore-1.6.3-Evidence.zip` (`a8dd96a44f4e5b21e3122b514bd554f01e1fd8af6479e594875722757cb7963b`,
equal to the GitHub release v1.6.3 asset digest) is the stage-1 output of `tools/sanitize_evidence_v151.py` 1.0.1
(`b6d263338439306e33f885055cddc57be7f791311c513754aa1e3ea132b42146`) applied to the private raw evidence ZIP
(`5e3b2b8c4672f196ed8acbe97c8e554655ef5a6682b667594e74252f1bf0d3bc`): 49 280 members, 230 changed (identity 49 050,
redact:xml 201, redact:text 18, reissue:manifest 6, rebuild:zip 5).

| Archive | Raw SHA-256 (= register) | Public SHA-256 | Refs | Why the hashes differ |
|---|---|---|---|---|
| SX_F163_Q1_20261223_150323_812f862a.zip | 8a5ba17628ea3ea798c123ce628a4e1896b04a6c53b65bf6ea7c5367c4c07d9c | 91af80cca354785d5e16dfcd03cec4ecad45155cd30f568fa1f6994ebd7ba08c | 25: B01-B19, N01-N05, N08 | redact:text 3 (user name in three ata_configured/configured text logs), redact:xml 52 (machine name in junit.xml `hostname`), reissue:manifest 1 (the archive's own SHA256SUMS.txt re-issued for the redacted members), then rebuild:zip; 2 303 members identity |
| SX_F163_Q2_20261223_165101_3f64f3f8.zip | 518f2e099b1f463cb3d85293f6d7ec1eb63a5a14e3300f671b20ef070f86b2ad | ecd7a541648ad960ae2625f0400ac48911a35d8475f4ac1df59cc376b63f6d4a | 9: B20-B27, N06 | redact:xml 26 (junit.xml `hostname`), reissue:manifest 1, rebuild:zip; 1 982 members identity |
| StatExplore_v1.6.3_Acceptance_Results_20261223_070259_221.zip | 862aae460c5bb27d3ed37af91cd0875a2167023adbd352c8cd6d2479fd15085c | same | 1: N07 | none (2 073 members identity; archive unchanged) |

All 34 referenced Q members (`<stage>/stage.json`) exist in both the raw and the public archive with identical SHA-256
(sanitizer transform identity), so every register result reads the same in the public evidence; only the archive
container hash changes. N09 (real Excel, owner) has no evidence reference. The sanitizer's per-member ledger confirms
each member's raw and public hash (`V163_LINEAGE.csv`, column "Lineage status" = RAW_MATCHES_REGISTER; MEMBER_IDENTICAL;
ARCHIVE_SANITIZED for all 34).

## 2. Private supplements and review records

Private-only members, listed by SHA-256 in `evidence/PRIVATE_SUPPLEMENT_SHA256.txt` of the public evidence; kept in the
private supplement ZIP `ea1474a8a2408dc815dabd0e3c2de4fec162cb620d6eb970ad5bfaa7f22086ed`:

| Member | Bytes | SHA-256 | Reason private |
|---|---|---|---|
| evidence/developer/fq/owner_bundle_1.log | 8 225 | 813ba431b85525c5185cde9fd39b140439a167a98ba730a5957f01826c9670db | synthetic user-folder sample (a user-folder path) |
| evidence/qualification/SX_F163_Q1_20261223_131144_7645feb2.zip | 40 599 910 | b1d21950a87e7b134b40683bc8bab8c0708b4c480ea1a10634acae6d14bd2371 | blocked Q1 package whose own SHA256SUMS no longer verifies (FREEZE163-03 orphan) |

Independent review reports of v1.6.3 (private, with their probe scripts and outputs):

| Report | Scope | Bytes | SHA-256 |
|---|---|---|---|
| REVIEW1.md | corrective d34c078c vs dc386fb | 6 232 | 1980031bbec462aca43b516b293b19186babb6b747836e7dd1c698113ac5f229 |
| FINAL_AUDIT.md | candidate 6d801adb vs dc386fb | 4 476 | 4b7d32ddc59b7c2cbd39be9703a3a0758f1c47f7fb1b6bbea1c93217ed8c1946 |

## 3. SX163OB owner bundle

33 files (32 listed + `SHA256SUMS.txt` itself), manifest `fb42a45975deae7889355dede71adfdb1649688001c9936da7eaf055db88a584`,
copied byte-identically as `SX163OB_SHA256SUMS.txt`; `sha256sum -c` passes on the built folder and on the relocated copy
used for the developer preflight (that copy also holds the preflight record
`evidence/preflight/PREFLIGHT_20261223_171703_578.json`, `90aeb25bb824cf89951b7a8c3ff2a4ef6bc038c3e8d909afa84aac5a71876460`).
Not a public asset. The developer preflight does not establish readiness on the owner's machine; folder location is in
the private ledger for the historical reconciliation.

## 4. Authority

- **Publication.** The owner authorized v1.6.3 publication in chat on 2026-12-23 ("Be the sole decision maker on the
  release and tag — if it looks good to you/fable, feel free to release at the end"). No other publication record exists.
- **FREEZE163-02.** No separate P3 authorization for deferring it was given by the owner. The v1.6.3 freeze notes call it
  "accepted as a disclosed P3 (integrator under the owner's delegation)"; that was the integrator's disposition, not an
  owner P3 approval. It is being fixed in internal v1.6.4 (workstream run), not deferred.
