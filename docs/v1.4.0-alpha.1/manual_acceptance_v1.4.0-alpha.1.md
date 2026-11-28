# v1.4.0-alpha.1 residual manual checks (portable application)

**Run the automated kit first.** `StatExplore-1.4.0-alpha.1-Acceptance-Kit.zip` → `Run_Acceptance.cmd`, select the
`StatExplore.exe` of the extracted `StatExplore-1.4.0-alpha.1-portable.zip`, then upload the one ZIP it writes.

The kit automates every numerical, identity, export, reproduction and negative-control check of tests 55–61, the owner
R diagnostic and the realized-view identity case I (170 mandatory checks). What remains here is what only a person at
the GUI can see. Use the **portable** application (the primary target). Record each step as PASS, FAIL, PARTIAL,
BLOCKED or NOT RUN; nothing here needs a new statistical comparison.

**Before you start:** Help ▸ About says 1.4.0-alpha.1. Always open a **copy** of a project from the kit's `fixtures\`.

## P — Portable, offline, current machine

1. Disconnect from the internet. Start the portable `StatExplore.exe`.
2. Import `StatExplore_Test55L_LegacyUnderflow.csv` and run a one-sample t-test on `y`.

**Expected:** it starts and fits with no network; Help ▸ About shows the bundled R 4.6.2 and the build commit.

## H — A v1.3.6 project (identity schema 3)

1. Open a project saved with 1.3.6 that holds a search and a t-test (your own, or the kit's 57 output from a 1.3.6
   run).

**Expected**

- The project opens; every result is shown unchanged.
- The search's Resume is disabled; the reason starts "this search was recorded with data identity schema 3
  (StatExplore 1.3.6)". *New search from this one* is enabled.
- Reports ▸ export of the t-test with R writes `REPRODUCTION_UNAVAILABLE.txt` naming identity schema 3.

## 55 — Extreme tails in the GUI

**Dataset:** `StatExplore_Test55L_LegacyUnderflow.csv`. **Settings:** y; Gaussian; candidates x1, x3, x2 in this
order; single focal interaction; covariates focal; max 2; mode C; 1 worker.

**Expected:** the ranking shows #1 (x1 × x2) first and #0 second, by raw and by adjusted p; both show
"< 1e-300 (log10 p = …)" (about −885 and −555); the *log10 p* column sorts the same way.

## 57 — Resume after a real restart

1. Open a copy of `StatExplore_Test52D_Persistence.sxp`, select search `ea77ac2fedc4`: Resume is disabled (fit rules 3).
2. *New search from this one*, budget 5, run. Save, **close StatExplore**, start it again, reopen.
3. Budget 10, Resume. **Expected:** complete, 15 / 15; the original search unchanged.

## 59 — Exports: new folder and consent

1. Reports: tick a result, format R, export into a folder that already holds files; answer **No** to "Include the
   data?". Export again and answer **Yes**.

**Expected:** each export creates a **new** sub-folder (the message names it); old files untouched; the *No* folder
has no `*_data.csv` and its `bundle_inventory.json` says `"bundle_kind": "code-only"`; the *Yes* folder has one
sub-folder per analysis with its own data file. The same for Validation ▸ Export.

## 60 / 61 — Responsiveness

- 53A: *Calculate search space* shows 147,713,444 immediately and the window does not freeze; Cancel during a mode-D
  search (budget 2,000) is acknowledged within seconds.
- 54B (100k rows, 1.3.5 settings): the window stays responsive during the search; sorting by *p (adjusted)* puts the
  two planted interactions first; neither shows a literal 0.

---

## Open items (never reported as PASS)

| Item | Status |
|---|---|
| Clean-machine offline installation | NOT RUN — owner-approved deferral |
| Installer upgrade provenance | NOT RUN — owner-approved deferral (the installer is built but the portable ZIP is the acceptance target) |
| Physical display scaling (150 %) | NOT RUN — previously deferred; simulated scaling is tested (`tests/test_v134_gui.py::test_simulated_display_scaling_layout`) |
| GUI responsiveness during the 100k search | manual step 60 / 61 above (not automated) |
