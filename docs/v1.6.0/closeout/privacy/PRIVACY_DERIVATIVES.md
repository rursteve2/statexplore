# INT-151-11 — public archives with the third-party user-folder identifier and their new privacy derivatives

Date 2026-12-14 | Closeout action 3 of the owner directive (OWN-151-06). The identifier itself is never written here,
in the ledgers, the reports or the derivatives; it is read from the private identity file outside the repository
(key `allowed_folders`) and is called "the third-party user-folder identifier" throughout. It is the Windows user
folder of a third party (the machine on which the public Test50 / Test52D fixture projects were saved, and the
independent auditor's runner path in captured ATA results), not the builder's identity.

**Status: derivatives built and independently verified; NOT published.** No published file was changed or replaced;
publication of the derivatives (and any wording on the old releases) is the owner's / integrator's step.

## 1. Tooling (post-build evidence tooling, not application build source)
| Tool | Version | File SHA-256 at the run | Role |
|---|---|---|---|
| `tools/v160_closeout/scan_identifier.py` | 1.0.0 | `530189ea0d36bfb4af4076c877e324f279f0c031268a56f5080b4af2d7a361c1` | recursive scan (nested ZIPs at any depth; raw UTF-8 / Latin-1, UTF-16-LE / -BE; zlib / gzip / bz2 / xz streams decoded); report never contains the identifier |
| `tools/v160_closeout/privacy_derivative.py` | 1.0.0 | `a020cf116039afadd300537fa48c253c8b05165338dee8531a862202fa682e6f` (commit `91faadc`) | `derive` (redact text / withhold binary / re-issue manifests / ledger) and `verify` (independent re-read) |
| `tools/sanitize_evidence_v151.py` (inherited strict verifier, run as an independent second check) | 1.0.1 | `b6d263338439306e33f885055cddc57be7f791311c513754aa1e3ea132b42146` | `verify` with the private identity file WITHOUT the allow-list entry, so the identifier counts as a user folder |

Controls: `tests/test_v160_close_privacy.py` (synthetic token; 3 passed: scanner positive / negative controls,
derive + verify on a synthetic nested archive with text, JSON, UTF-16, zlib-stream and binary members, adverse
controls where verify must fail). Real-data positive control: the tracked fixture
`tests/fixtures/v134/StatExplore_Test50_Reproducibility.sxp` (1 hit) and, in every `verify`, the parent archive (must
have hits, otherwise the check is invalid).

None of these tools is part of `src/` or `packaging/`; the application build of any release is unaffected. The v1.5.1
build source (`2d8f5fd`) carries `tools/sanitize_evidence_v151.py` 1.0.0 (`73c57b41…`); the released v1.5.1 evidence and
runner derivatives were made with 1.0.1 (ledgers `tool: sanitize_evidence_v151 1.0.1`, written 2026-12-14 12:00, i.e.
the bytes of `fb886bf`, `b9c5f0f0…`; `809c160` later changed only a docstring); public-2 was made with 1.0.0 as shipped
inside it (`packaging/sanitize_evidence_v151.py`, `60d230eb…`, an earlier 1.0.0 state whose allow list still named the
identifier — redacted in public-3).

## 2. Scan of every asset of the three stable baselines (scanner 1.0.0)
Full per-member list: [IDENTIFIER_SCAN_HITS.csv](IDENTIFIER_SCAN_HITS.csv); per-archive counts:
[IDENTIFIER_SCAN_SUMMARY.csv](IDENTIFIER_SCAN_SUMMARY.csv).

| Release | Asset | Members with the identifier | Which |
|---|---|---:|---|
| v1.5.1 | StatExplore-1.5.0-Evidence.public-2.zip | 13 | 12 SQLite project copies in kit result archives (`artifacts/57/projects/p57.sxp`, `artifacts/A6/historical/fixture50_copy.sxp`, in Q1 / Q2, predecessors and the real-display kit run) + `packaging/sanitize_evidence_v151.py` (allow-list literal) |
| v1.5.1 | StatExplore-1.5.1-Evidence.zip | 11 | 8 SQLite project copies (same two members in the real-display kit, Q1, Q2 and the superseded 86f4f34 kit run) + 3 text members (`work/fable_diff/tools.diff`, `work/fable_records/scan_pub2.py`, `work/evid/repro/privscan_v150_public2.txt`) |
| v1.5.1 | StatExplore-1.5.1-Acceptance-Kit.zip | 2 | `fixtures/StatExplore_Test50_Reproducibility.sxp`, `fixtures/StatExplore_Test52D_Persistence.sxp` |
| v1.5.1 | StatExplore-1.5.1-Qualification-Runner.zip | 6 | `a6/capture5.zip!ATA/ATA_Pilot_capture.zip!cases/ATA-002/-003/-006/-008/-108/-110/raw/result.json` (auditor runner path in generated R code) |
| v1.5.1 | statexplore-1.5.1-source.zip | 7 | the two tracked fixtures, `tests/test_v134.py` (a negative assertion naming the identifier), four tracked `docs/v1.4.0-alpha.1/-alpha.2/-alpha.3` acceptance-result ZIPs (`p57.sxp`) |
| v1.5.1 | portable, ATA-Pilot-Kit | 0 | (portable: 4 Parquet members not decodable by the stdlib scanner were decoded with pyarrow: clean) |
| v1.5.0 | StatExplore-1.5.0-Evidence.zip (public-1) | 12 | the 12 project copies (corrected copy public-2 -> derivative public-3 below) |
| v1.5.0 | Acceptance-Kit / Qualification-Runner / source | 2 / 6 / 7 | as for v1.5.1 |
| v1.5.0 | portable, ATA-Pilot-Kit, PF v0.17.0 public-1 | 0 | |
| v1.4.0 | StatExplore-1.4.0-Evidence.zip | 6 | 6 project copies (kit, Q1, Q2) |
| v1.4.0 | Acceptance-Kit / source | 2 / 7 | as above |
| v1.4.0 | portable, ATA-Pilot-Kit | 0 | |

Repository (dev/v160 HEAD): `tests/fixtures/v134/StatExplore_Test50_Reproducibility.sxp`,
`tests/fixtures/v134/StatExplore_Test52D_Persistence.sxp`, `tests/test_v134.py` and the four tracked v1.4.0-alpha
acceptance-result ZIPs; the fixtures are tracked since `acb69d9` (v1.3.4), so every tag from v1.3.4 on and every
source ZIP of those releases carries them, and earlier states of `tools/sanitize_evidence_v151.py` in git history name
it in the allow list. Not scanned: assets of pre-releases and of releases before v1.4.0 (inferred affected where they
contain the tracked fixtures or kit results; not claimed either way).

## 3. New separately versioned derivatives (not published)
Naming: `<asset>.public-N` with N one above the last public form of that asset (the published original counts as
public-1; for the v1.5.0 evidence public-2 already exists). Location `E:\sx_v160_work\close\derivatives\` (large ZIPs
not committed). Policy: binary members carrying the identifier (SQLite projects) are WITHHELD (binary members cannot
be redacted safely — same rule as sanitizer 1.0.x); text members are REDACTED (identifier -> `REDACTED-USER`, JSON
structure checked); every hash manifest that lists a changed member is re-issued, lines of withheld members are
removed; every other member is byte-identical to the parent. Each derivative carries `PRIVACY_DERIVATIVE_NOTE.txt`
and `PRIVACY_DERIVATIVE_LEDGER.csv` at its root; the same ledgers and the derive / verify reports are committed in
[ledgers/](ledgers/).

| Derivative | SHA-256 | Bytes | Parent (published) | Withheld | Redacted | Manifests re-issued | Nested ZIPs rebuilt |
|---|---|---:|---|---:|---:|---:|---:|
| StatExplore-1.5.1-Evidence.public-2.zip | `3e79ba34c50316409c2fe5e2e536f05c51006688a50b21bb61d7c3b4708db012` | 229357877 | StatExplore-1.5.1-Evidence.zip `758a5a76…` | 8 | 3 | 7 | 6 |
| StatExplore-1.5.0-Evidence.public-3.zip | `0215384554c581f987cd7169ba947981aed2521251c9dad55003136252dcd39c` | 239828064 | StatExplore-1.5.0-Evidence.public-2.zip `01f93ea8…` | 12 | 1 | 10 | 9 |
| StatExplore-1.5.1-Acceptance-Kit.public-2.zip | `94e8d67480362c0703bec43e2042f9335eede05481b5bcfb13f72140aa6d952d` | 6855990 | StatExplore-1.5.1-Acceptance-Kit.zip `4e284cac…` | 2 | 0 | 1 | 0 |
| StatExplore-1.5.1-Qualification-Runner.public-2.zip | `3954f55e384641722ae489254f4b794f4492aad7a3921a1b1825810eb4d8304c` | 4180291 | StatExplore-1.5.1-Qualification-Runner.zip `9a83d3fe…` | 0 | 6 | 2 | 2 |
| StatExplore-1.5.0-Acceptance-Kit.public-2.zip | `06b83c3f61613347129738a4010185a89dced40417f642b9552a0bddb4f535ed` | 6854896 | StatExplore-1.5.0-Acceptance-Kit.zip (v1.5.0 SHA256SUMS) | 2 | 0 | 1 | 0 |
| StatExplore-1.5.0-Qualification-Runner.public-2.zip | `ce8b20392386ecaca8d17251b44e93958ba3cc811a30a8d728f5aa2a1f93657e` | 3697825 | StatExplore-1.5.0-Qualification-Runner.zip (v1.5.0 SHA256SUMS) | 0 | 6 | 2 | 2 |
| StatExplore-1.4.0-Acceptance-Kit.public-2.zip | `2ac393c8cc7cba77c4c9a1eb98eeb791eeb0e4fc6b16ddbbee284adaa9416af0` | 6861400 | StatExplore-1.4.0-Acceptance-Kit.zip (v1.4.0 SHA256SUMS) | 2 | 0 | 1 | 0 |
| StatExplore-1.4.0-Evidence.public-2.zip | `2331dcb4f594340c155cc2d7eff80d6900281ee0bfdc6a52add322927ebe8adf` | 361380348 | StatExplore-1.4.0-Evidence.zip (v1.4.0 SHA256SUMS) | 6 | 0 | 3 | 5 |

Withheld members (parent SHA-256 in the ledgers): the two kit fixtures `StatExplore_Test50_Reproducibility.sxp`
(`2a1733cb…`) and `StatExplore_Test52D_Persistence.sxp` (`2d7e6b80…`), every kit-result copy
`artifacts/A6/historical/fixture50_copy.sxp` (`2a1733cb…`, the same fixture) and every kit-result project
`artifacts/57/projects/p57.sxp` (per-run bytes). Consequence: the kit derivatives are privacy-corrected public
copies, not runnable for kit cases A6 and 57 (their fixture projects are withheld); the published kits stay the
qualified, runnable originals.

Secondary references (declared, not rewritten): some text members kept byte-identical still quote a parent SHA-256 of
a withheld or rebuilt member (`fixture_preflight.json` and `run.log` of each kit result, the historical public-2
ledgers `ORIGINAL_TO_PUBLIC_LEDGER.csv` / `SANITIZATION_SUMMARY.json` / `superseded_public-1/SANITIZATION.txt`, and the
historical runner manifests `historical_docs/F140|F150/*SHA256SUMS*.txt`); every such case is listed in the derivative
note and in the derive report; the ledger maps each parent hash to the derivative member.

## 4. Independent verification
`privacy_derivative.py verify` (separate re-read of parent and derivative): all eight **VERIFIED** —
positive control (identifier found in the parent: Evidence v1.5.1 11 members, public-2 13, each kit 2, each runner
6, Evidence v1.4.0 6), 0 identifier hits in every derivative at every depth / encoding / decoded stream, every
changed member ledgered with exact parent and derivative SHA-256, every missing member a WITHHELD ledger row, CRCs
clean at every depth, and **no new manifest failure**: the manifest lines that already failed in the parent are
unchanged in number (Evidence v1.5.1 74, runner v1.5.1 719, runner v1.5.0 303, Evidence v1.4.0 37, public-2 1 — the
declared adverse control; the counts match the declared pre-existing problems of the v1.5.1 records).

Second, inherited strict verifier (`sanitize_evidence_v151.py verify`, identity file without the allow-list entry):
see section 5.

## 5. Strict verifier results
`python -I tools/sanitize_evidence_v151.py --identity-file <private file without allowed_folders> verify <archive>` on
each parent and each derivative (Windows app Python, 2026-12-14); problems compared after replacing the archive name.
Raw reports: `E:\sx_v160_work\close\strict\` (not committed).

| Derivative | parent problems | derivative problems | parent privacy hits | derivative privacy hits | parse errors p/d | manifest mismatches p/d | manifest missing p/d | new problems | non-privacy problems resolved | JUnit totals equal | positive control missed |
|---|---:|---:|---:|---:|---|---|---|---:|---:|---|---:|
| StatExplore-1.4.0-Acceptance-Kit.public-2 | 12 | 8 | 2 | 0 | 0 / 0 | 0 / 0 | 10 / 8 | 0 | 2 | yes | 0 |
| StatExplore-1.4.0-Evidence.public-2 | 59 | 53 | 6 | 0 | 16 / 16 | 33 / 33 | 4 / 4 | 0 | 0 | yes | 0 |
| StatExplore-1.5.0-Acceptance-Kit.public-2 | 12 | 8 | 2 | 0 | 0 / 0 | 0 / 0 | 10 / 8 | 0 | 2 | yes | 0 |
| StatExplore-1.5.0-Evidence.public-3 | 13 | 1 | 12 | 0 | 0 / 0 | 1 / 1 | 0 / 0 | 0 | 0 | yes | 0 |
| StatExplore-1.5.0-Qualification-Runner.public-2 | 309 | 303 | 6 | 0 | 0 / 0 | 28 / 28 | 275 / 275 | 0 | 0 | yes | 0 |
| StatExplore-1.5.1-Acceptance-Kit.public-2 | 12 | 8 | 2 | 0 | 0 / 0 | 0 / 0 | 10 / 8 | 0 | 2 | yes | 0 |
| StatExplore-1.5.1-Evidence.public-2 | 83 | 74 | 9 | 0 | 0 / 0 | 1 / 1 | 73 / 73 | 0 | 0 | yes | 0 |
| StatExplore-1.5.1-Qualification-Runner.public-2 | 725 | 719 | 6 | 0 | 0 / 0 | 0 / 0 | 719 / 719 | 0 | 0 | yes | 0 |

Reading: every derivative has 0 privacy hits where its parent has them (the strict verifier's positive control: it
finds the path-shaped occurrences in every parent; the two code-literal occurrences in tools.diff / scan_pub2.py and
the allow-list literal in public-2 are not path-shaped, which is why its parent counts are lower than the identifier
scanner's); 0 new problems in any derivative; parse errors, manifest mismatches and JUnit totals identical to the
parent. The remaining problems are all pre-existing in the parent and unchanged (the declared adverse control of
public-2; the 74 / 719 / 303 declared historical manifest problems of the v1.5.1 evidence / runners; v1.4.0 evidence
16 parse errors, 33 mismatches, 4 missing as published). The kits' "manifest missing" lines are a resolver limit of
the strict verifier (`fixtures_SHA256SUMS.txt` lists files of `fixtures/` by bare name; `privacy_derivative.py`
resolves them and finds 0 failures); the two lines of the withheld fixtures are removed in the derivatives.

## 6. What is not done (owner / integrator)
- Publication: none of the derivatives is attached to any release. Proposed: attach each derivative and its
  SHA-256 to the release of its parent as an added asset with a short note (old assets and SHA256SUMS unchanged), or
  publish them with v1.6.0; the owner decides.
- Repository and source ZIPs: the two tracked fixtures, `tests/test_v134.py` and four tracked v1.4.0-alpha evidence
  ZIPs still carry the identifier in the public repository, in git history and in every source ZIP since v1.3.4. A
  derivative of a source ZIP would no longer equal `git archive` of its tag, and removing the identifier from history
  needs a history rewrite of a public repository: both are owner decisions. Proposed for v1.6.0: new append-only
  sanitized fixtures (same data, neutral source path, new fixture ids / names) used by the v1.6 kit, the old fixtures
  kept only for historical replay tests, and an identifier scan gate (X03) on every v1.6 public asset.
- The private originals of the evidence are kept under the existing private locations; they were not re-audited
  member by member here (verification limit).
