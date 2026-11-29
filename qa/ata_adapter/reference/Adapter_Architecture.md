# StatExplore Application Testing Adapter
## Architecture specification v0.1.0 — design for post-v1.3.6 implementation

### 1. Purpose and authority

The independent reference runner verifies the answer key. The application adapter must independently observe what StatExplore actually calculates and reports, then compare those observations with the appropriate accepted reference. A successful reference run is not an application pass. A successful application engine test is not installed-GUI acceptance. Neither replaces existing release gates, inherited regression tests, or owner-approved scope.

The inspected baseline is the v1.3.5 source archive, not a corrected v1.3.6 build. The seven AUD135 findings and all inherited obligations remain in the active v1.3.6 corrective master prompt. This design does not add work to that patch, waive existing obligations, or approve subsequent statistical features. After v1.3.6 independent acceptance, rebase this design on the exact accepted source/commit and contracts. If an accepted release lacks required observation surfaces, document the gap and seek authorization for a minimal nonbehavior-changing seam or later feature; never manufacture results in the harness.

### 2. Architecture and separation of responsibilities

```text
         trusted, pinned fixture ZIP + explicit case contract
                          |                 |
                  reference lane      application lane
                          |                 |
             Unified Runner v0.2.0     synthetic input import
             fresh or archived R       production configuration
             accepted oracle values    real StatExplore worker
                          |                 |
                          |           raw app result + provenance
                          |                 |
                          |           versioned extraction mapping
                          +--------+--------+
                                   |
                    independent typed comparison
                                   |
                   raw evidence + per-layer verdicts
                                   |
                release gate / independent review / owner
```

Keep reference and application execution in separate processes and work directories. The application worker receives the case configuration and inputs, not the expected values, archived R outputs, or comparator. Only the controller/reviewer reads expected results. The app worker must not import the reference implementation or execute a replacement fit to obtain an observed statistic. The comparator must not use the application's report, expected values supplied by the application, or its generated verification summary as the independent oracle. App and oracle may use the same R package when the purpose is interface fidelity; disclose that this is not independent algorithm verification. Preserve independent mathematical or alternative-engine checks where available. A new numerical reference must be accepted independently before it can gate a release.

Proposed repository layout (names provisional, not present in the inspected code):

```text
qa/application_adapter/
  controller.py           # select cases; resolve pinned references; schedule layers
  cases/                  # declarative contracts, immutable IDs and revisions
  bindings/               # version-specific calls to production APIs
  worker.py               # executes real app paths, writes raw observed artifacts
  extractors/             # semantic table/value/identity extraction only
  compare.py              # trusted typed checks independent of the app
  review.py               # validate returned ZIP, replay comparison without app execution
  tests/                  # unit, negative controls, production integration
  windows/                # offline, installed-app launcher and Qt workflows
```

Do not require this external harness at runtime. Keep test-only dependencies outside the normal installation and do not install packages automatically. Do not rewrite the verified reference runner to drive the app: invoke its pinned interfaces separately. No network, real clinical data, production project paths, telemetry, or automatic upload is required. Use a clean, isolated temp root, synthetic datasets, isolated settings, and bounded workers; preserve evidence outside temp root after safe copy and checksum. Paths with spaces and Unicode must work. Avoid shell interpolation and enforce safe archive extraction, timeouts and process-tree cleanup. Record environment including R executable, R and package versions, Python, app build, OS, seeds, worker settings and time limits. An exact same-run reference environment is desirable where numerical conventions depend on package versions. A package version difference is a diagnostic, not an automatic excuse to widen tolerances.

### 3. Execution layers

| Layer | What executes | Evidence / claim |
|---|---|---|
| R0 Reference | Existing pinned runner (plan, replay, fresh) | Independent reference scope only; carry PF039 limitation and PF008 integrity-only status |
| A1 Analysis integration | Real importer, production validation/builders/session/R worker | Exact statistical and sample identity checks at engine/result boundary |
| A2 Workflow integration | Real discovery, validation, history, project, export and reproduction paths | Search universes, statuses, row identities, persisted/exported consistency |
| A3 Qt workflow | Real installed or packaged app, actual user controls, signal completion, result views | UI wiring and selected end-to-end action checks; not subjective UX approval |
| A4 Installation/performance | Clean Windows offline installation and bounded workload tests | Actual packaging and performance evidence; compare to agreed baseline |
| M Human review | Selected usability, education, visual clarity and accessibility | Owner judgment; never simulated as automatic PASS |

A1 first is a deliberate design choice: it is faster and easier to diagnose than automating clicks for every statistical configuration. A2–A4 remain necessary where the feature crosses those boundaries. Calling a builder directly does not prove that its GUI uses the same options or displays results correctly. Mock sessions or mock R processes can test orchestration but cannot pass an A1–A4 real-execution gate. For A3, prefer real Qt test automation with object identifiers and signal synchronization; avoid fragile coordinate clicks and fixed sleeps. Add a small installed-binary smoke suite; source-mode Qt tests are not installed-app evidence.

### 4. Candidate production entry points (inspect again after acceptance)

The v1.3.5 source has a shared declarative `AnalysisSpec` and `AnalysisResult`, useful seams that do not require Qt. Actual source references are in Source_Baseline.md.

| Surface | Candidate seam | Test treatment |
|---|---|---|
| Import and metadata | `core.importers.import_file`, dataset metadata / analysis view | Use production import and treatment APIs, assert source/worksheet and immutable analysis view |
| Ordinary analyses | `analysis.builders.SPECS`, `analysis.framework.run_analysis` | Use same spec key/roles/options as GUI; real `RSession` and `RWorker` |
| Mixed/longitudinal/GEE | `analysis.mixed.MixedSpec`, `run`, `compare_specs` | Explicit family/engine/covariance/time/random terms/inference |
| Survey | `analysis.survey.SurveyDesign`, `run` | Design, domains, weights, design df, estimand and variance |
| AMD | `discovery.engine.create_run`, `execute`, `tests_frame`, `results_frame`, `highlight_mask` | Assert candidate universe and identities, multiplicity, completion, resume and ranking |
| Persistence | `core.project.Project.save/open`, `discovery.history.snapshot/rebuild/context` | Fresh reopen and historical view provenance; no assumption of v1.3.5 identity correctness |
| Exports | `export.exporters.export`, `write_portable`, actual Reports/CodeDialog paths | Real files; independent replay from exported data and generated code |
| Display | `gui.state.AppState`, GUI pages, `gui.result_view.render` | Qt control/result binding, sort, highlights, warnings, raw vs formatted values |

`AnalysisResult` schema v1 includes tables, values, inputs, n_used, status, script, engine information, messages and plots. It does not make all family-specific fields semantically uniform. Proposed adapters must bind stable analysis/metric IDs or reviewed version-specific mappings to original raw values and row labels; never rely on table position, sort order or rounded display strings. If a required identity or statistic is unavailable, record an explicit missing observation and fail/review the required gate. Do not infer undocumented fields or read a private R object as if it were reported to the user. Test fitted-object values and displayed/exported values separately when both are relevant.

### 5. Case definition and statistical alignment

A PF campaign is a reference bundle, not a one-to-one application test. One application case specifies a single exact analysis configuration; one campaign may support multiple app cases and many cases may require additional references. Before execution, freeze input bytes, expected row membership (independently derived from declared rules), metadata, role assignments, factor ordering, event/reference, contrasts, missing policy, transformations, model formula and hierarchy, family/link, engine, inference, covariance, offsets/weights, estimand, scale, CI level, alternative, seed and requested outputs as applicable. Record explicit N/A for irrelevant fields. Compare only like with like: ML vs REML, population vs conditional, sample vs design-weighted, native IRLS vs final-information covariance, fixed vs estimated GEE correlation, conditional vs marginal effects, and exact vs asymptotic p-values must remain distinct. Preserve sign and direction; never take absolute values to force agreement. Ordered levels and numeric categories must not be inferred from display text. Bind output statistics by semantic identity (term, contrast, class, sample ID, candidate ID, fold/draw ID, etc.).

Use `Pilot_Case_Map.csv` as an initial anchor set, not acceptance coverage. It identifies existing archived keys and configurations; output mappings, sample identities, exact availability and full applicable statistic requirements must be completed and reviewed after accepted v1.3.6. If an app supports only a different estimator, establish a new independent oracle or explicitly mark the comparison incompatible. The first pilot must include simple tests with exact equivalence and one mixed/GEE path, then AMD/history and exports. Do not treat future-release reference tests as missing current functionality. A method-by-method capability matrix replaces the runner's coarse cumulative release ceilings for application acceptance. Each supported method gets explicit coverage or a documented gap; each intentionally unsupported configuration gets refusal tests if reachable. PF008 is integrity-only, not an app analysis.

### 6. Comparison principles

Read the trusted expected key sets and tolerances from the authoritative archive, including B/C corrections. Apply their original per-field comparison rules; do not flatten different contracts to a generic absolute tolerance. For new contracts declare and independently approve tolerances before inspecting observed results. Exact identifiers, category values, row sets (and order where material), counts and statuses are exact. Positive probabilities require a valid positive observed value and appropriate relative/log comparison; an underflowed ordinary zero requires the separately verified finite log-p value when supported. Distinguish actual mathematical zero, underflow, not applicable, unavailable, NaN and signed infinities. Reject invalid text, silent coercion, duplicate keys, extra/missing required keys, wrong types and unexpected nonfinite values. Compare full precision; presentation rounding is a separate test. Preserve values, errors, tolerance, comparison method and source for every check. Never pass a field because its row count matches, another layer passed, or the application says it passed.

For native covariance conventions use the exact relevant oracle: PF014B and PF073B preserve both native preceding-iteration and final-information covariance. PF034C compares native fitted-alpha GEE via independently reconstructed score/covariance/QIC; do not compare estimated alpha models to PF025 fixed-alpha values. PF039 warning limitation is only its documented scope, not permission to ignore other warnings. Corrections have explicit precedence as in the unified runner; do not revert to older successes. An oracle failure blocks the affected reference dependency; application results may still be captured but cannot be accepted against an unresolved reference. A reference replay may establish expected values for deterministic frozen cases, but not claim fresh R execution; required independent fresh runs stay separate.

### 7. Release evidence and maintenance

Proposed CLI after implementation (not runnable today):

```text
python -m qa.application_adapter plan --release 1.3.6 --fixtures <pinned.zip>
python -m qa.application_adapter run --build <accepted-source> --cases ATA-001 ATA-002 --layer A1
python -m qa.application_adapter run --build <release-candidate> --release 1.4.0 --layers A1,A2,A3
python -m qa.application_adapter review --trusted-contracts <bundle> --results <returned.zip>
```

Produce one owner evidence ZIP for all requested applicable layers, including failures and blocked results. Recompute verdicts independently from raw evidence, trusted contract and exact app/fixture/adapter identities; no execution of scripts from untrusted returned ZIPs. Checksums detect corruption, not authenticate provenance against a deliberate forger. Keep test manifests, app source commit/hash, environment, raw outputs, logs, artifacts, failed cases, reference versions and comparison results. An optional repeat run in independent environment increases confidence. Keep prior accepted baseline and raw failures; any contract revision must document rationale and preserve old comparison. No automatic baseline overwrite, no fallback to old pass, no tolerance relaxation to green a release. The application adapter is versioned separately from reference runner and PF library.

### 8. Integration with roadmap and owner workflow

- Now: approve design and retain it; no source changes to v1.3.6.
- After independent acceptance of v1.3.6: review source diff, identify usable observation surfaces and map pilot cases, begin A1 with a real worker and pinned R.
- Before v1.4.0 implementation/release: establish baseline A1/A2 and extend method contracts for newly approved scope; determine whether minimal test seam changes require separate owner approval. Do not delay the corrective patch for this project.
- Subsequent releases: add exact method-case mapping, extend A2/A3, reuse accepted fixtures and tests, rerun affected and inherited regressions, track new coverage and unavailable cases. Keep application-output adapter distinct from reference-runner acceptance.
- Owner only runs combined Windows acceptance when developer/independent automated evidence is available and a Windows/installed-path check is actually needed. Target manual testing at interaction, education, accessibility and unexpected results. Never promise all manual testing eliminated.

The design is intentionally narrow: no executable adapter, no changed app or fixture archive, no new statistical feature, no live R testing. Pilot mapping is partially specified and must be completed against the accepted release. See Acceptance_Test_Plan.md for gates.
