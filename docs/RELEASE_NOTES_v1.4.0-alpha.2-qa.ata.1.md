# StatExplore 1.4.0-alpha.2 QA-ATA (tag v1.4.0-alpha.2-qa.ata.1) — separate internal QA build

**This is not a new version and not the accepted 1.4.0-alpha.2.** It is an internal QA build for the independent
**Application Testing Adapter v0.2.1** pilot: the accepted alpha.2 program plus one opt-in test entry point,
`StatExplore.exe --ata-pilot`, which runs only eight fixed statistical pilot cases on pinned synthetic data. Normal use,
`--selftest` and `--acceptance` are unchanged. Do not use it in place of the accepted alpha.2 download. Not a release
acceptance certificate and not adapter acceptance. Milestones A–D have not started.

## Developer pilot results

| Case | Pilot | Result (source A1, frozen QA A1, owner kit) |
|---|---|---|
| ATA-001 | Welch t-test, Control − Simulation | ANCHORS_PASS (3 / 3 anchors) |
| ATA-002 | Paired t-test, Post − Pre | ANCHORS_PASS (3 / 3) |
| ATA-003 | One-way ANOVA | ANCHORS_PASS (3 / 3) |
| ATA-004 | Pearson correlation | ANCHORS_PASS (4 / 4) |
| ATA-005 | Binary logistic regression | ANCHORS_PASS (3 / 3) |
| ATA-006 | Gaussian nlme ML random intercept | ANCHORS_PASS (6 / 6) |
| ATA-007 | Complex-survey mean | ANCHORS_PASS (3 / 3) |
| ATA-008 | GEE Gaussian independence | **BLOCKED**: the archived PF034C reference uses a fixed scale, the program estimates it; a proposed default-scale reference (PF034C-R1) passes 34 / 34 but needs a decision |

Exact sample identity for all 4,196 analysed rows. Every failed or blocked run, including the first run of the adapter
as received, is in the Evidence ZIP. The full report is in
[docs/ata-pilot-v0.2.1/ATA_PILOT_REPORT.md](ata-pilot-v0.2.1/ATA_PILOT_REPORT.md); the GEE decision request is in
[PF034C-R1_proposal.md](ata-pilot-v0.2.1/PF034C-R1_proposal.md).

Regression on the QA build: acceptance kit SX-ACC-1.4.0a2-1 **173 / 173 PASS**, `--selftest --full` OK, full test suite
990 passed / 0 failed. `R/` and `rlib/` are byte-identical to the accepted portable. Two independent code reviews
(32 findings, none HIGH) were addressed before release.

## Downloads

| File | What it is | SHA-256 |
|---|---|---|
| `StatExplore-1.4.0-alpha.2-QA-ATA-portable.zip` | the QA program (labelled QA-ATA) | `4c23c6f272957bc549c0d8442ce2db27f3b7e62319209cb97b3a1e11696efc06` |
| `StatExplore-1.4.0-alpha.2-QA-ATA-Pilot-Kit.zip` | one-click pilot runner with its own controller runtime (no Python or R packages to install) | `a42c10453a351208f1678e5e2e10655d2c621dc09e0242455c3b1f8cb9a848c9` |
| `StatExplore-1.4.0-alpha.2-QA-ATA-Evidence.zip` | raw pilot evidence, logs, provenance, reviews | `f3bdbc8b5127ee730a267cd4752353e31cbaabcd24ba2694fd0f6a5c2d85000c` |
| `statexplore-1.4.0-alpha.2-QA-ATA-source.zip` | source of the build commit | `b9ea5216bb65cbc330192432af475b8581f624a02a289a402ca16a2130121acd` |

Values the pilot kit prints (cross-checks, meaningful once the kit ZIP's hash above has been verified):

- QA `StatExplore.exe`: `6f250c1b896f4e7fa85ffb3ef1bb2012954df4d2eb8e3e772c465423b2189f6b`
- `QA_BUILD_SHA256SUMS.txt` (every QA file except `R/`, `rlib/`): `cda2d178ce800a7e694e4880f10c324109ab5ec06f89cd70b2796ba33c00502c`

Accepted baseline used (download from the
[1.4.0-alpha.2 release](https://github.com/rursteve2/statexplore/releases/tag/v1.4.0-alpha.2)) plus the owner's fixture
archive: source zip `b9c24312…94d82`, portable zip `b81784d2…7380b`, Permanent Fixtures v0.16.0 `959c42cc…60f7`.

## Running the pilot (owner, Windows)

1. Check the two downloaded ZIPs: `certutil -hashfile <file>.zip SHA256` must match the table above.
2. Extract the QA portable and the pilot kit into the same folder; put the accepted alpha.2 source and portable ZIPs and
   the fixture ZIP in that folder (or leave them in Downloads).
3. Double-click `Run_ATA_Pilot.cmd` in the kit (about one minute). Return `results\ATA_Pilot_*.zip`, its `.review.txt`
   and `launcher_*.log`, including failures. Exit code 2 means "completed" and is never an acceptance verdict.

## Provenance

Build commit `8adcecc27140` (= this tag), built clean with the existing `packaging/build.py`; source change versus
alpha.2 (`1e6b388`): `src/statexplore/ata_pilot.py` (new), `src/statexplore/__main__.py` (+4 lines),
`packaging/statexplore.spec` (+1 hidden import). The pilot kit was built from the same commit
(`qa/ata_adapter/launcher/build_kit.py`). The application still reports version 1.4.0-alpha.2 because the adapter
contract requires it; the files and the build manifest name the QA build.
