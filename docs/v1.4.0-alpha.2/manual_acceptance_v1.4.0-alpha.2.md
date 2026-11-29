# v1.4.0-alpha.2 residual manual checks (portable application)

**Run the automated kit first.** `StatExplore-1.4.0-alpha.2-Acceptance-Kit.zip` → `Run_Acceptance.cmd`, select the
`StatExplore.exe` of the extracted `StatExplore-1.4.0-alpha.2-portable.zip`, then upload the one ZIP it writes.

The kit automates every numerical, identity, export, reproduction and negative-control check of tests 55–61, the owner
R diagnostic and the realized-view identity case I (173 mandatory checks; alpha.2 adds three AUD140A1-01 checks to
case I). What remains here is what only a person at the GUI can see. Use the **portable** application. Record each
step as PASS, FAIL, PARTIAL, BLOCKED or NOT RUN.

**Where to read the version (correction of the alpha.1 guide).** StatExplore has no Help ▸ About dialog. The version is
in the window title (`StatExplore 1.4.0-alpha.2`). The R version is in the status bar ("R ready: 4.6.2"). The build
commit is in `StatExplore\_internal\statexplore\_build.json` (alpha.2 and later; also `_build.txt`) and in every
export manifest.

## What changed since alpha.1, and what needs a retest

alpha.2 changes one thing that the GUI can reach: when a dataset is created (import, reshape, opening a project),
StatExplore now keeps a private read-only copy of the imported values instead of making the imported frame read-only in
place (AUD140A1-01). Screens, dialogs, statistics, exports and project files are unchanged. alpha.2 also adds the build
manifest, the provenance tool and three kit checks. The full regression suite and the kit run again on the alpha.2
portable build.

| alpha.1 group | alpha.2 | Why |
|---|---|---|
| P — portable, offline | **retest** (short) | new executable: confirm it starts offline, shows 1.4.0-alpha.2 in the title, and fits |
| 57 — resume after a real restart | **retest** | a reopened project rebuilds its dataset through the changed code path |
| H — v1.3.6 project | reuse alpha.1 result | project migration code unchanged; covered again by the kit (57, 59) and the suite |
| 55 — extreme tails in the GUI | reuse alpha.1 result | display and statistics code unchanged; kit 55 re-verifies the values on this build |
| 59 — export folders and consent | reuse alpha.1 result | export code unchanged; kit 59 re-verifies on this build |
| 60 / 61 — responsiveness | reuse alpha.1 result | search code unchanged. The one extra copy at import is measured by the kit (61: load time, peak memory) |

You may of course repeat any reused group. The steps below are the two retests.

## P — Portable, offline, current machine

1. Disconnect from the internet. Start the portable `StatExplore.exe`.
2. Check the window title: `StatExplore 1.4.0-alpha.2`.
3. Import `StatExplore_Test55L_LegacyUnderflow.csv` and run a one-sample t-test on `y`.

**Expected:** it starts and fits with no network. The status bar shows "R ready: 4.6.2".

## 57 — Resume after a real restart

1. Open a copy of `StatExplore_Test52D_Persistence.sxp` and select search `ea77ac2fedc4`. Resume is disabled (fit rules 3).
2. Click *New search from this one*, set the budget to 5 and run. Save, **close StatExplore**, start it again, and reopen the project.
3. Set the budget to 10 and Resume. **Expected:** complete, 15 / 15; the original search unchanged.

---

## Open items (never reported as PASS)

| Item | Status |
|---|---|
| Clean-machine offline installation | NOT RUN — owner-approved deferral |
| Installer upgrade provenance | NOT RUN — owner-approved deferral (the installer is built but the portable ZIP is the acceptance target) |
| Physical display scaling (150 %) | NOT RUN — previously deferred; simulated scaling is tested (`tests/test_v134_gui.py::test_simulated_display_scaling_layout`) |
