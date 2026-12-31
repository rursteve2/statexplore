# Lessons

## R on Windows
- `R/bin/Rscript.exe` is a launcher that spawns `bin/x64/Rscript.exe` through cmd.exe. Always run the x64 binary and kill process trees, or timeouts leave orphaned R processes (they also lock `worker.R`).
- `jsonlite::toJSON(digits = NA)` gives only 15 significant digits. Use `digits = I(17)` when numbers must round-trip exactly.

## Process/thread hygiene
- Reader threads must capture their own queue or connection at start. Never look up `self.<queue>`, because a restart replaces it and stale events leak into the new worker.

## Verification
- Tests that skip (missing R) are not passing tests. Run the full suite with every dependency present before calling a phase done.
- Read the variable label before interpreting a variable (HRS `R_CESDM` is a missing-item count, not a score).

## R code generation
- Never pass two strings where R expects one: `f(notes = "a", "b")` silently binds "b" to the next positional arg. Use paste0() for multi-part text, and make parsers reject shape mismatches so tests catch it.
- R's multi-model `anova(m1, m2, m3)` tests each step against the LARGEST model's residual variance. For hierarchical F-change, compare consecutive pairs.

## Tests
- pytest-qt closes `qtbot.addWidget` widgets BEFORE fixture teardown; a dirty MainWindow then blocks on a modal dialog. Own the window's lifetime in the fixture.
- Count overlapping missing rows as a set when writing expected n.

## Model identity
- Interactions are sets, not tuples: compare `frozenset(term)` whenever terms come from different sources (UI order vs stored order).

## UI defaults
- When a list refreshes, keep the user's check states AND default newly added items to checked; otherwise "add then compare" silently compares fewer items.

## Labelled codes
- Categorical numeric variables arrive in R as labelled factors; never `as.numeric(as.character(f))` them. Map labels back to codes explicitly.

## Optimizers
- Prefer the package-default optimizer; add fallbacks explicitly and record when they are used.

## Packaging
- A PyInstaller entry script runs as top-level `__main__`: relative imports fail. Use a tiny launcher with absolute imports.
- Windows paths are case-insensitive: `r/library` and `R/library` are the same folder. Never name bundled folders so they differ only by case.
- Verify the frozen build by running it (`--selftest`), not just by building it.

## Flaky vs real
- A test that fails once under heavy load must be rerun and investigated; report it even if it doesn't reproduce.

## Commands I give the user (WSL terminal)
- Never give `cmd.exe /c "\"C:\path with spaces\prog.exe\" args"`: the escaped quotes don't survive. Give the WSL path instead: `"/mnt/c/Program Files/.../prog.exe" args`, or `cmd.exe /c "winget ..."` only for commands without inner quotes. (Mistake made twice: Rscript, gh auth login.)

## Qt attribute names
- Never name a widget attribute after a QWidget/QObject virtual (`event`, `show`, `close`, `update`, `layout`...): `self.event = QComboBox()` shadows `QWidget.event()` and Qt crashes with an access violation on the next event. Use suffixed names (`event_combo`).

## JSON from R
- `jsonlite::toJSON(auto_unbox = TRUE)` turns a length-1 vector into a scalar: a list of one plot path arrived as a string and Python iterated its characters. Wrap vectors that are semantically lists in `I()`, and make the Python side accept a scalar too.

## Disk space
- Drive C: is nearly full on this machine; E: has the space. Run tests with `--basetemp` on E: and put builds/scratch on E:. A full C: made R workers exit at startup with no error text.

## Caches in R workers
- A per-worker cache of fitted statistics must be keyed to the exact rows, not just the formula: other code (stability, procedure CV) re-points `sx_dd` at resampled rows. Validate the cache against `rownames(d)` before reuse. (v1.2: caught by test_stability_and_procedure_cv.)

## pytest naming
- Never import a helper whose name starts with `test` (e.g. `tests_frame`) into a test module: pytest collects it. Alias it.

## Test runs vs live edits
- The editable install imports the working tree: a long pytest run started before edits silently mixes old and new code. Run baselines from a clean worktree (PYTHONPATH to its src, r/library junction), and rerun the suite after the last edit.

## R calls that re-evaluate themselves
- Functions like `geepack::QIC`, `update()`, `anova()` re-evaluate the stored model call: any local variable named in it (`f`, `d`) must be reachable (`QIC(m, env = ...)`). A swallowed error here looked like "QIC not available" for two releases.

## Heuristics on imported data
- A measurement-level heuristic (e.g. "few integer codes = categorical") must be checked against time variables, negative values and decimal-written floats before shipping; run the whole suite, which is full of small synthetic CSVs.

## Drive C: vs E: (correction, 2026-11-23)
- The repo is ON C:. A build or tool that writes inside the repo (PyInstaller dist/build, release zips) writes to C: even when TEMP points at E:. Before any build, set `STATEXPLORE_BUILD_DIR=E:\statexplore_build`; before any test run, `--basetemp` and TEMP/TMP on E:. Check every output path, not just temp.

## R functions that swallow their own errors (v1.3.1, STAT-15)
- `ordinal::nominal_test()` wraps each refit in `try(update(...), silent = TRUE)`: inside a function scope every refit fails and the table is silently NA. Same class as `geepack::QIC`. Never call R helpers that refit via `update()` on a model fitted to local data; refit explicitly and report the reason per row.

## Native statistics
- Take AIC/BIC from the fitted object. Re-deriving them in Python with one "convention" (log n) silently disagreed with R's REML log(n − p) by 0.004. When a convention must differ (mmrm), label it on every row.

## Index columns built before row filtering
- Any derived index (occasion rank, factor levels) must be rebuilt after the rows of THIS model are chosen; otherwise per-model samples and Full Analysis disagree.

## Screenshots
- Offscreen Qt has no fonts on Windows: set `QT_QPA_FONTDIR=C:\Windows\Fonts`, or every glyph is a box.

## QSettings in tests
- `QSettings("Org", "App")` ignores `setDefaultFormat(IniFormat)` and uses the Windows registry: tests read the user's real saved layouts. Re-apply invariants (e.g. minimum section size) after `restoreState`, and don't trust test isolation for settings.

## Inserting into generated code
- Insert lines before wrapping/formatting, never after: the wrapper had split the anchor statement across two lines and the inserted check broke the script.

## cmd.exe quoting (third time)
- Paths with spaces as program + args: write a .bat and run `cmd.exe /c 'E:\path\x.bat'`. Never `cmd.exe /c '"C:\...\python.exe" ...'`.

## Source snapshots for test runs (v1.3.2)
- A copy of `src/` on E: needs the `r\library` junction next to it (the package finds R packages relative to the
  repository root): without it every R test errors at the fixture. Use a .bat with `mklink /J` (cmd quoting).

## Identity fingerprints and speed (v1.3.2)
- `tools::sha256sum` is ~20 MB/s: hashing a whole design matrix per discovery candidate tripled search time. Hash
  each variable once per sample (cached) and the per-model design as (canonical column names + variable hashes).
  Profile with Rprof before guessing; per-element `writeBin` loops were the other cost.

## Labels in generated R
- Factor levels in R are de-duplicated value labels ("Label [2]"). Any R comparison with a category must use
  `factor_label()`, never `ds.level_label()` — a duplicated event label silently made a binary outcome constant.

## Tests that index list rows
- Don't index `QListWidget.item(i)` in tests when the widget may insert header rows; use the selector's `items()`.

## Ask "nested?" before testing structures
- Two structures differing in more than one component (e.g. RI-independent vs RS-AR(1)) have no LR test; a test
  fixture that expects one is wrong, not the app.

## Forms that hold a transferred model (v1.3.3, STAT-47)
- Never rebuild a model from widgets on Fit. Keep the loaded spec as a draft, populate controls under a binding guard,
  and build the request as draft + explicit edits; compare the request with the fitted R object before showing results.

## nlme converts corAR1 (v1.3.3)
- `corAR1` with gaps in the integer covariate is silently turned into `corARMA(p = 1, q = 0)` (same model). Any
  read-back of the fitted correlation class must accept that form, and only that form.

## Deprecation warnings change result status
- `lme4::nobars` now warns (moved to reformulas): an R warning downgrades a clean result to WARNING. Use
  `formula(fit, fixed.only = TRUE)` for merMod and look up optional helpers with `getExportedValue()`.

## Declared dependencies (v1.3.3, V133-EXP-04)
- Scanning a script for `pkg::` declares every package a shared helper mentions. Declare what the analysis loaded
  (result.engine.packages / family list) and write optional helper calls as `getExportedValue("pkg", "fun")`.

## Cancellation must not wait for running work (v1.3.3)
- A cancel flag checked only between batches waited ~6 minutes for 40-candidate nlme batches. Kill the workers of
  in-flight batches, record nothing for them, set the contiguous done prefix, and make resume skip existing rows.

## Low memory on this machine
- Chrome / BlueStacks leave ~2-3 GB free: parallel pytest + repro runs failed with "paging file is too small" and
  OpenBLAS allocation errors. Run heavy jobs one at a time and set OPENBLAS_NUM_THREADS=1 in helper .bat files.

## pytest.main() from a helper script (v1.3.5)
- `python runner.py` -> `pytest.main()` does NOT put the repo root on sys.path (`python -m pytest` does): every test
  that imports `tests.<module>` errored with "No module named 'tests'" (12 false failures). Insert the repo root into
  sys.path in any runner script, and compare a new runner's result with a `-m pytest` baseline before trusting it.

## Fixtures for "below the double range" (v1.3.5)
- Tune an underflow fixture with the EXACT test distribution in R (`pf(..., log.p = TRUE)`), not a chi-square
  approximation (it overstated the tail by ~30 %), and check the margin on the resampled sizes (80 % subsamples) too.

## Check helpers: options keyword-only (v1.3.6)
- `check(name, expected, actual, ok=None, tol=...)` called as `check(name, True, ok, "rel 1e-9")` put the tolerance text
  into `ok` -> every such check PASSED vacuously. Make every option after the compared values keyword-only (`*,`) and
  test that a positional extra raises. Re-read a runner's own results for "too easy" passes before trusting it.

## Clean builds (v1.3.6)
- build.py marks "+ local changes" when a TRACKED file is modified (tasks/todo.md counts). For a clean embedded build id:
  commit code, `git stash push -u`, build, `git stash pop` - and remember the stash also hides uncommitted tool edits.

## Exact-format CSV evidence in R (v1.3.6)
- Read evidence with `colClasses = "character", na.strings = character(0)`; never let read.csv guess types ("001" ->
  1, "NA" -> missing). A schema-required field must reflect every mode: fixed-candidate parts have no training score.

## Hash fixtures as bytes (v1.4.0-alpha.1)
- `Path.write_text` on Windows writes `\r\n`: a test pin computed from b"x\n1\n" never matched. Write test fixtures with
  `write_bytes`, and write manifests meant for `sha256sum -c` as bytes with `\n`.

## The worker CSV uses aliases (v1.4.0-alpha.1)
- `export_data` writes internal aliases (`v001`) as column names: an oracle reading `d$score` from the worker's
  data.csv got NULL. Select oracle columns by position or map aliases explicitly.

## Immutability must be enforced, not documented (v1.4.0-alpha.1, AUD136-01)
- A cache "valid because raw is immutable by contract" was stale after tests edited `ds.raw.loc[...]` in place.
  Freeze the buffers (read-only numpy blocks) and guard the cache with the storage objects' identity; Arrow text is
  replaced, not written in place. A test that needs changed data installs a modified copy.

## Grouping equivalence is not identity (v1.4.0-alpha.1, AUD136-02)
- A partition check passes for any consistent relabel. Verify exact keys against a trust root recorded at fit time and
  embedded independently of the files under test; keep the partition check too.

## Benchmarks: check which code ran (v1.4.0-alpha.1)
- A .bat that `set PYTHONPATH=<baseline src>` without `setlocal` leaked into the next `call` in the same cmd: the
  "new version" benchmark silently ran the baseline. Use `setlocal` in every helper and assert the recorded version of
  each benchmark JSON before comparing numbers.

## Measurements need a value (v1.4.0-alpha.1)
- A ctypes Win32 call without argtypes/restype (64-bit HANDLE) failed silently and the kit recorded peak memory "None"
  as a measurement. Declare ctypes signatures; a measurement without a value must fail the coverage contract.

## Freezing in place leaves older aliases writeable (v1.4.0-alpha.2, AUD140A1-01)
- `arr.flags.writeable = False` affects only that array object: pandas-2 (copy-on-write off) item-cache Series made
  during import and the writeable base under a block view still wrote into the "frozen" memory. Freeze a private deep
  copy, and check the read-only flag along the whole `.base` chain. Test under every supported runtime (pandas 2.x
  CoW off/on, 3.x), not just the bundled one.
- In pandas 2, `df.copy()` clears the SOURCE frame's item cache: taking a snapshot with `d.raw.copy()` before the edit
  hid the very alias under test. Build the oracle separately (re-import), and confirm red on the old code.

## Windowed (console=False) executables have no stderr (QA-ATA, 2026-11-29)
- Python 3.11.1's argparse writes usage errors to `sys.stderr` without a guard; in a PyInstaller windowed exe that is
  `None` -> AttributeError -> modal "unhandled exception" dialog -> the process hangs until a timeout. A reviewer
  "verified" the opposite on a newer Python. Test CLI error paths with `sys.stderr = None` on the BUNDLED Python, and
  give launchers a preflight (`exe --bad-args` must exit within seconds).
- A frozen tool needs a fresh-extraction dry run of the released ZIP: the first one found a data file missing from the
  PyInstaller spec that every source-tree test had passed.

## Contracts and tolerances (W0, 2026-11-29, Fable audits FABLE-W0-02/03)
- A contract revision needs a NEW identity every time its CSV changes (1.1 was used for a 591-row and a 609-row file),
  and every scored claim must come from a run under the committed contract — rescoring old raw evidence is supporting
  evidence, not the run. Record the contract SHA in each run manifest and make the reviewer echo it.
- Never borrow a tolerance by campaign name: PF025's 2e-4 + 5e-4 was set for coefficients / variances / logLik and was
  3.5x larger than a covariance element it was applied to. Derive each class from oracle-vs-oracle calibration and
  from the application's declared configuration (e.g. glm epsilon 1e-8, nlme default control), per quantity type,
  and prove it with mutations (adjustSigma omitted, REML, zero off-diagonal) that must fail on their own check.
- Check the archived reference's README before describing its estimand: PF034C's scale.fix = TRUE holds the
  initialised Pearson scale (= the estimated scale here), not phi = 1.

## Read the display, not only the stored result (W0-D03 / D04)
- Numbers can be right in result.json and wrong on screen: is_p_column matched "log10_p" (shown as "< 1e-300") and an
  unescaped "< 1e-300" was swallowed by Qt's HTML parser (blank cell). Test display through the rendered QTextDocument.

## Native p columns (W0-D02 / D06)
- geepack's summary and anova compute p as 1 - pchisq(): exactly 0 below ~1e-16. Recompute every copied native p
  with lower.tail = FALSE, and do not delegate to anova() methods that re-evaluate the stored call (sx_tidx missing).

## Build checkouts must be created by the git that the build runs (W0, qa.ata.2)
- A worktree made by WSL git has a `.git` file pointing to `/mnt/c/...`; Windows git (called by packaging/build.py from
  Windows Python) cannot resolve it: `git rev-parse` printed nothing and `git status` saw nothing, so `_build.json`
  said commit "" and clean = true. Create build worktrees with Windows `git.exe`, and check `_build.json` (commit
  equals the intended SHA) before using a build.
- Never edit the source checkout while a full suite runs from it: run the final suite from a separate pinned checkout.
- Windows git here has core.autocrlf = true: a build checkout made by it has CRLF files, so bundled data files
  (worker.R, LICENSE) differed from the accepted LF build and would fail the pinned worker.R hash. Check out build
  trees with `git -c core.autocrlf=false`, and compare the built tree with the accepted portable before use.
- Offscreen GUI runs are not real-display runs: on the real display MainWindow's R warm-up (300 ms after start) was
  still busy when the seam clicked Run, the button was disabled and the click silently ignored (timeout). Wait for a
  button to be enabled before clicking, and run the GUI automation on the real display before a release.
- Deriving a batch script by deleting lines (`grep -v sr02`) silently removed a needed line (the SR08 reference), so
  SR08 never ran. Derive scripts by writing them in full, and check each step's log before treating a chain as done.
- Owner-made fixtures (tests/fixtures/v134/*.sxp) embed the owner's Windows path; any evidence that contains derived
  projects must be scanned for private strings (also inside nested ZIPs) before publishing.

## Cross-version replay (W0 closure, AUD-ATA3-01)
- CPython 3.12 changed `sum()` of floats to compensated summation: any verifier that compares serialized floats
  exactly must specify its arithmetic (explicit left-to-right loop, `x * x` not `pow`), and must be tested by running
  the reviewer under every interpreter it claims (spawn them; a frozen exe pins its own runtime).
- Replay real failure archives (killed / crashed workers), not only passing ones: the reviewer can be "fail closed"
  and still untruthful (W0-D11).

## WSL -> Windows command plumbing (W0 closure)
- `mklink /J` called from WSL with a quoted Windows path created a junction to `\C:\...` (R worker "exited
  unexpectedly", empty stderr). Create junctions from a .bat file and check the target with `ls -la`.
- zsh does not word-split `$var` in `for p in ...; set -- $p`; use `for a b in ...`.
- I again edited a controller file while a pilot ran from the same checkout: run evidence only from a pinned
  worktree at a commit, and edit only the main checkout.

## Process evidence must be validated, not just present (W0 closure, AUD-ATA4-01 / AUD-W0D)
- `'worker' in pr` accepted `{"worker": null}`, and `.get(kind)` folded null into "absent legacy record": a null
  record replayed as STRICT CONSISTENT all-pass. Validate type, exact fields and cross-field semantics; a null,
  missing or malformed record is invalid evidence (its own status), never "not recorded".
- A legacy / diagnostic mode keyed only on the archive's self-declared version is a bypass: a current archive
  relabelled "0.3.1" skipped the new checks. Each historical mode must also check that the archive looks like what that
  version wrote (exact manifest fields, presence or absence of records).
- When a claim mismatches, keep the RECOMPUTED outcome in the report (do not replace it by the exception's FAIL):
  otherwise EVIDENCE_INVALID disappears from the counts. An inconsistent replay is never "all pass".
- Failure details that embed absolute paths (FileNotFoundError) differ between the run and every replay: make them
  relative to the case folder, and test an honest failure (exit 0 without result, Popen failure) for a CONSISTENT
  replay, not only tampered archives for rejection.

## Shared machine during stress runs (W0 closure)
- SR08's orphan count picked up an Rscript.exe started by a parallel agent's pytest (same image name). Before orphan
  sampling, pause every other job that launches R / StatExplore, and record what else was running.
- The kit launcher run inherits the user's %TEMP%: GUI results (generated R code) embed C:/Users/<name>/... . Runs meant
  for publication use a neutral TEMP; launcher dry runs on the developer PC stay private.

## Accepted contracts freeze output shapes, not only numbers (Alpha.3, ATA-003)
- The accepted adapter contract checks EXACT table inventories (`table_inventory` policy) for inherited analyses, e.g.
  ATA-003 one-way ANOVA. A new table ("Effect sizes (one-way)") failed the frozen check although all 49 numbers
  passed. Before changing an inherited analysis, grep the contract for its case (all policies, not just the first
  few lines), prefer adding COLUMNS to existing tables, and run the candidate-source pilot (`candg.bat`) on a pinned
  commit before calling the change done.

## Regenerate the full-suite file list for every pinned run (Alpha.3)
- `full2.bat` was generated from the test files present at 3d0b065 and reused for later commits: the cumulative run on
  aec482a silently omitted `tests/test_alpha3_audit2_3.py` (43 tests), found only by checking the junit test count. Build
  the group list from the PINNED tree's `tests/test_*.py` immediately before each run and assert that no file is
  missing; check the junit totals afterwards.

## Audit corrections introduce new defects; budget a re-audit per round (Alpha.3, AUD1..AUD6)
- Several corrections created new P2s (zero-sum check → false acceptance; theta threshold → false refusal; R strings
  split across Python list items → R syntax errors twice). Generate each changed R builder script and parse it in R
  (`parse(file=)`) before running tests, and treat every correction as new code that needs its own red test and re-audit.

## Verifiers must share the producer's semantics, and a numerical mismatch is evidence (Alpha.3, AUD19)
- A displayed R number (`format(signif(v, 4))`) was checked by re-rounding in Python: R rounds some 5th-digit ties the
  other way, so ~5 % of correct plots said CHECK FAILED. Check a shown rounded value as "within half a unit of the
  shown digit" (exact-rational oracle + fresh-R sweep), never by re-rounding in another language.
- Do not identify structure by a character that user labels may contain (':' in `09:00`): look columns up by exact
  name from the stored levels.
- A recompute that disagrees on an ill-conditioned problem may expose a real inaccuracy: measure against a
  well-conditioned oracle (centred refit, exact arithmetic) before widening a tolerance. Here the stored band was off
  by up to 390x; a bound-only tolerance would have certified it.

## Remove the R-library junction before removing a worktree (Alpha.3, W1.10)
- `git worktree remove` on a worktree whose `r\library` is a junction to the shared library deleted the shared
  library's contents; every worktree's R tests then failed. Always `cmd /c rmdir <wt>\r\library` first, then remove
  the worktree. Restore source if it happens: the latest portable's `rlib` (same `packages.lock.json`).

## Check that a scanning tool exists before trusting a zero (Alpha.3, W1.10)
- A scan of old release zips reported "0 hits" because `unzip` is not installed in WSL and its errors were filtered
  out; the files did contain the builder's computer name. Use Python `zipfile` and print a positive control.

## Session state in the persistent R worker (Alpha.5, A5-D01)
- A per-chunk limit (AMD validation fit cap) set in the shared R session outlived the chunk and refused later ordinary
  fits. Any state a script sets for itself in the persistent worker must be reset in `tryCatch(..., finally = ...)`;
  an order-dependent failure that "passes alone" is a candidate for this, not noise.

## Public source archives (Alpha.5)
- `git archive` of the repository ships historical evidence and fixtures with the owner's name (AUD23-04): scan the
  source zip with the build privacy check before publishing, and sanitize the public derivative only.
- Rewriting a `git archive` zip with Python drops its comment (the commit id): `tools/sx_provenance.py` then fails
  archive.commit. Copy `zin.comment` to the new archive.

## Shared identities need one named owner before parallel work starts (alpha.6)
- Workstreams A and B each invented a validation "partition identity" (different keys, different byte layouts) before
  workstream C built the actual roster verifier; the Studio then trusted a fingerprint of an unverified roster
  (A6-I03). When parallel briefs touch a shared identity, name its single producer and field in every brief up front.

## In-place installer upgrades leave stale files (alpha.6)
- Inno Setup without [InstallDelete] keeps files of the previous version in _internal / rlib; an exact runtime
  inventory (ATA candidate runtime) would fail on an upgraded install. Clear the bundled folders on upgrade.

## Rscript file mode on huge scripts (alpha.7)
- `Rscript big.R` on a multi-megabyte generated script took ~25 min; `Rscript -e "source('big.R')"` took 8 s (same
  bundle). Time a slow generated script both ways before profiling R code, and remember a test that "only" times out
  in the full suite may be load + a pre-existing slow path: rerun it alone and compare with the previous release.

## Async completions must carry the identity they were requested under (beta.1, EXT-A7-03 / PB-D01)
- Pages refreshed their lists on `project_changed` but kept `current` output, and `_done` callbacks accepted any
  result — so a fit requested in project A and finishing after a switch was shown AND `add_result`-ed into project B.
  Capture `AppState.context()` at request time, drop completions whose context is not current, clear output and
  disable actions on every switch, and re-check validity inside each action (never rely on button state alone).
- When one page shows a defect class, audit every page for it: the Teaching Studio finding was the mildest instance.

## Measure the cause of a slow path before naming it (beta.1, A7-P01)
- Alpha.7 attributed the slow direct Rscript replay to "re-parsing a multi-megabyte script". Timing showed parse() takes
  0.7 s; the cost was the file-mode REPL re-parsing one 31,424-line expression after every line (quadratic). Profile
  with controlled sizes (1k / 2k / 4k lines) before choosing a fix.

## Run the QA suites with the CURRENT evidence archives before calling them green (beta.1 final evidence)
- The beta.1 adapter suite was reported "378 OK, 205 skipped" from a run without any ATA_* variables: every control
  that reads real 0.8.0 evidence was skipped. With the current source / frozen pilot archives set, 6 tests failed
  (x18 broke ATA-ARITH-1 with a float sum(); four tests stale for 0.8.0). A skip-heavy green is not evidence: run the
  configured suite (current archives + both Python versions) for every adapter version bump, and report its counts.
- A mid-dialog project switch (background import finishing while a modal dialog is open) is the same isolation defect
  class as PB-D01: re-check `state.is_current(ctx)` after every modal `exec()` / `QMessageBox.question`, not only on
  worker completion.

## Beta.2 (2026-12-09)
- A correction can regress a neighbour: the AUD-03 label check accepted only digits after "seed", but R pastes 1e+05.
  Generate test inputs with the producer's own formatter (R paste0 over a spread of values), not hand-picked ones.
- New typed kinds touch every "inventory" test (corpus coverage, schema fingerprint sets): grep tests for the registry
  or fingerprint name before merging an additive kind, and run the full suite before calling the merge done.
- Evidence helpers must set a neutral TEMP themselves: the frozen GUI pilot inherited %TEMP% and its archive embedded
  the profile path; the run had to be repeated so the published archive was the one the qualification suite checked.
- A benchmark flag on a bimodal metric (cancel latency) needs the raw distribution with more repeats, not the median;
  and a shared machine (browser, emulator) makes every run LOADED: plan an idle window with the owner.
- zsh does not word-split `$F` in `sed -i ... $F`: loop over files explicitly, and re-check a generated file after edits.

## Beta.3 (2026-12-10)
- The beta.2 lesson "plan an idle window with the owner" was not applied: the idle benchmark ran last, on a machine
  with an emulator and a browser open, and came out LOADED again. Ask the owner for an idle window (apps closed) when
  the final build is ready, before the benchmark starts, and check the load figure of the first run before letting
  the rest run.
- A register status derived from "a value was set" is not a verdict: B3-REQ-E1 turned CORRECTED as soon as any
  benchmark outcome text existed. Derive gate rows from the outcome (AUD23-05 OPEN keeps E1 OPEN).
- Privacy scans of release zips must descend into nested zips and projects; inherited pinned fixtures can carry a
  third-party path (Test50 `.sxp`): allow that exact path explicitly, never relax the pattern.

## Run the pinned ATA pilot before calling an engine-level change done (v1.4.0 final, B3-MAN-01)
- The first MAN-01 fix discarded each request's R objects (local() wrapper). Every targeted and full-suite test passed,
  but the accepted, pinned ATA adapter's capture probe reads `sx_d` / `sx_fit` from the session AFTER a request: 21 ATA
  cases failed in the configured qualification run, after the candidate had been built. A change to how the R worker
  evaluates requests is a contract-level change: run the ATA source pilot (all 39 cases) on the candidate tree before
  merging, and prefer designs that keep observable post-request state (reset at the NEXT request's start).

## v1.5.1 corrective (2026-12-14)
- Run the independent fresh-context reviews (findings closure, diff, records, test evidence) BEFORE the qualification
  chain is far along: on 86f4f34 they found 2 P3 source defects and numerical edge cases after the build, suite and
  kit had passed, which cost a refreeze and a second 2.5 h chain. Review the fixes of the reviews too (the pooling-fix
  and display-fix reviews found new edge cases in the new code).
- A fix in a numeric routine needs its own adversarial grid against an independent oracle (R log.p, Decimal series,
  exact sums), including the switch point between code paths: the first deep-tail fix silently returned wrong values
  where the old code had raised.
- When the docs tests live inside the build commit, preset IDENTITY.src_digest to the build tree's digest before the
  build commit, or the suite of record fails on its own records test; the commit hash itself is set in the records
  commit after it.
- Evidence sanitizer: historical manifest copies list paths relative to another root; a pre-existing "missing entry"
  stays pre-existing after the manifest is re-issued. Synthetic privacy samples (test logs, review probes) cannot be
  redacted format-neutrally: keep them in a private-only supplement listed with SHA-256.
- Records cite evidence paths: before staging, check every cited `evidence/...` path is a member of the evidence ZIP
  (the first v1.5.1 package missed the workstream red / green folders the registers cite).
- Do not state where a later tool lives "at the release tag" when the tag is on the build commit: say which commit.

## Merging parallel teaching-library branches (v1.6.0)
- After resolving teaching_library conflicts, run `tools/teach_library_manifest.py` and require "problems: 0" BEFORE
  committing the merge: two branches can each add the same reference id with different text (Enders & Tofighi 2007,
  long vs med), which the library refuses at load time. Never chain `&&` past the manifest tool without checking it.
- Rewriting JSON with json.dumps changes number formatting of existing entries (17-digit floats); append new keys
  textually (merge_teach.py) so pinned bytes and CRLF stay unchanged.
- GUI_PAGES from parallel workstreams can collide (two "Scale Development" pages) or anchor on each other in
  discovery order; run a MainWindow smoke test after every merge.

## Archived native test runs (v1.6.1)
- pytest's JUnit XML writes the machine's host name (`hostname=`) and the local UTC offset into every file. Never
  archive a junit.xml as a fixture without sanitizing those first, and run the identifier gate against the host and
  user name taken from the runtime environment (plus nested archives) BEFORE committing evidence, not only at freeze:
  the PF128 leak cost a history rewrite and a full re-freeze.
- Run the fresh-context review before (or alongside) the long build chain, so its fixes fold into a single freeze.

## v1.6.3
- Test isolation that stashes preloaded modules must cover module-level and function-level imports and be re-applied at
  each module's setup (one module's teardown can restore the copies before the next module runs).
- Check free Windows commit memory (not just disk) before Q1: suite_g8 needs > 10 GB; ask the owner to close large apps
  (Chrome, emulators) first. A stage blocked by the runner's own observer can leave its child tree running: kill it
  before --retry-blocked, or the evidence hashes mismatch.
- Runner root length limits must be derived from the deepest extracted path of the newest kit, not inherited.

## v1.7.0
- A frozen build must self-test every optional import its features use: matplotlib was excluded by the build spec and
  only the built-bytes acceptance run found it.
- Test skip guards must look for libraries where the app really loads them, not at a developer junction: 154 SEM tests
  would have skipped silently on a clean extract.
- Never drive the GUI with mouse / keyboard input injection; use only UI Automation / MSAA on a separate desktop that is
  never switched to (an injected click once landed on the owner's desktop).
- R-using runs (kit, suite of record, Q1 / Q2) must never overlap: the machine-wide R process checks see each other.
- Privacy tools must share placeholder tokens; a bare first-name pattern hits third-party authors. Allow a residual only
  by exact member + exact text, never by listing identity values.
- Shared state accessors (AppState.r_session) need a lock: an unlocked lazy create raced and leaked an R worker.

## v1.8.1 (independent audit of 1.8.0)
- A duplicate check over several columns needs ONE index over all of them (row, column, value). Two loops, one per column, look complete and miss
  every match between the columns and inside one row. For each "used twice" rule, write the table of role pairs first and test every cell.
- A numeric value does not carry its written precision. A rule that depends on written digits must get them from the reader (pandas also turns the
  Excel TEXT "2.00" into 2.0), and "not known" must be its own state, never a silent guess in the permissive direction.
- The offscreen Qt style hides layout defects of the Windows style: run the layout audit also with QT_QPA_PLATFORM=windows at scale 1, 1.25 and 1.5.
- `mkdir` as a lock is not reliable between WSL processes on a Windows drive (three lanes ran the same test file): use one scheduler process.
- A page test without the main window has no application-wide style: check there before calling a missing focus frame a defect.
- 10 GB of free commit memory at the start of Q1 is not enough: other programs grow during the 4.5 hours. Start Q1 and Q2 only with 13 GB or more, and log the free memory.
- The runner calls a stage with FAILED tests "REVIEW_REQUIRED". Counting stage states does not show it; only the review gate does. Run the gate before calling a round "interrupted stages only".
- When a completed stage had failed tests, repeat the whole round and keep the first one. Never repeat only the failed stage.
- Rehearse the whole preparation chain on a throwaway build before the real freeze: a missing guide cost one build.
