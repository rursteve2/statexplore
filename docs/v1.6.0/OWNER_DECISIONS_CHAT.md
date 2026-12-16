# Owner decisions given in chat, 2026-12-14 (v1.6.0 kickoff)

| ID | Decision |
|---|---|
| OWN-160-01 | **Publication:** when every mandatory gate (G0–G6) is green, publish v1.6.0 as a normal GitHub release marked **Latest**. This explicitly supersedes the handoff's PRIVATE/HOLD instruction (00_READ_FIRST, 11 §Review return, 13 §5). Same exact qualified bytes; no rebuild/repack. |
| OWN-160-02 | **Offline qualification (G4):** temporary Windows Firewall outbound-block rules for ONLY the portable StatExplore.exe and its bundled R.exe / Rscript.exe / Rterm.exe (and any other bundled child executables), with a positive network control and effective-firewall-state record; one admin prompt; rules removed afterwards. |
| OWN-160-03 | **Matched performance (G4):** when the frozen candidate is ready, message the owner; the owner closes heavy apps and leaves the PC idle. Never run unattended. |
| OWN-160-04 | **Parallelism:** 2–3 concurrent agents until the shared infrastructure (workstream A) is merged; then 4–5 concurrent agents for the method workstreams (owner follow-up, 2026-12-14). |
| OWN-160-05 | **D1:** add GLMMadaptive 0.9-9 (GPL-3, pure R, no new deps) as the only production R package addition, in a separate pinned library (`r/library_v160`, merged into `rlib/` in builds); versioned ATA runtime-rule extension; worker.R and baseline lock unchanged. |
| OWN-160-06 | **D2:** do not ship glmmTMB; test-reference (oracle library) only. |
| OWN-160-07 | **D3:** omega hierarchical via Schmid–Leiman and exploratory bifactor only (labelled); confirmatory bifactor refused with reason; lavaan oracle-only. |
| OWN-160-08 | **D4:** survey-design MI (I08) as a labelled feasibility route, shipped only if the predeclared calibration passes; otherwise stays refused (`mi.route.r14.refused`). |
| OWN-160-09 | **D5:** pre-approved: a conditional VERIFY route (I05, I06, M01 random slopes, R03, L08, A06 unbalanced, P02 NB2/ordinal/GEE, V02 GLMM/CLMM/MMRM, I04 MMRM/GEE) that fails its predeclared calibration ships as a typed refusal with the failed evidence attached and listed in the final record. |
| OWN-160-10 | **D6:** add 7 of 11 previously unavailable concise education-code routes; AMD validation, Statistical Screening, internal stability summary and R Console stay NOT_AVAILABLE with visible reasons. |
| OWN-160-11 | **D7:** two-level imputation of ordinal/nominal variables with >2 categories refused (`i03.multilevel_categorical`) with alternatives; jomo not added. |
| OWN-160-12 | **D8:** matched performance run in ~3 attended idle blocks of ~2 h (+1–2 short blocks for new workloads), each with whole randomized repetition sets; thresholds unchanged (>20 % or ≥1 s investigate); 2 warmups + 20 repeats. |
| OWN-160-13 | **INT-151-11 derivatives:** the 8 cleaned derivative archives (`E:\sx_v160_work\close\derivatives\`, hashes in docs/v1.6.0/closeout/privacy/) are published as assets of the v1.6.0 release only; old release pages and assets stay untouched. |
| OWN-160-14 | **Repo privacy:** clean going forward — sanitized replacement fixtures under new IDs (append-only), remove the identifier from the current tree, identifier-scan gate on every public asset; git history and old source zips unchanged (no force-push). |
| OWN-160-15 | **v1.5.1 GitHub release text:** replace the HOLD status block with the reconciled status and fix the two rendering defects (applied 2026-12-14; assets/tag unchanged; original body archived in `E:\sx_v160_work\relnote151\body_orig.md`). |
| OWN-151-07 | **v1.5.1 pending items:** INT-151-12, SX151-PRIV-OBS-01, SX151-KL-01 and SX151-KL-02 ratified as recorded (record in docs/v1.5.1 registers). |

## Integrator decisions (not owner decisions)
| ID | Decision |
|---|---|
| INT-160-01 | Word/PDF/HTML exports default to the new X01 report profile; the v1.4 export profile stays as a warned legacy option only. Basis: owner's conditional acceptance of INT-151-07 ("keep historical export profile for compatibility only; future reports must not display false zero p …") and handoff 02 X01 ("don't preserve wrong output as new default"). Old golden tests that pin the v1.4 default are retained against the explicit legacy profile / pinned historical version, with new tests for the new default (INT-151-10 precedent). |
| INT-160-02 | The 19-section GUI inventory pins (tests/test_gui.py, tests/test_acceptance_workflow.py) are superseded by a versioned v1.6.0 inventory test listing the inherited 19 sections unchanged plus the new registered workspaces; the old assertion is kept as a historical check of the inherited subset. |

## Owner decisions, 2026-12-14 (later)
| ID | Decision |
|---|---|
| OWN-160-16 | **A08 repeated-measures Bland–Altman limits interval** (cluster-bootstrap percentile covered 0.890 vs 0.95): implement a standard alternative interval (MOVER, Zou 2013) with a new predeclared calibration; if it passes ship it, otherwise ship the A08 point estimates with the interval withheld behind a typed flag. |

## Owner decisions, 2026-12-15
| ID | Decision |
|---|---|
| OWN-160-17 | **I04 MMRM/GEE pooling after MI:** not implemented in v1.6.0; ships as a typed refusal with reason and the LMM/GLMM alternative; roadmap backlog. |
| OWN-160-18 | **Estimator-property calibration misses ship with disclosure:** R08 sample-alpha point bias (matches Feldt exact expectation), PF112 C2 EFA Φ attenuation (0.006–0.011, < δ 0.02), P02 GEE null Type I 0.071 (3.05 MCSE, small-sample sandwich, 50 clusters), I03 2-level random-slope coverage 0.919 vs band 0.920 — routes ship; each recorded as P4 known estimator property with raw evidence in release notes, lessons and defect register; no tolerance changed. |
| OWN-160-19 | **F03 consented smoothing:** stays a sensitivity display only (smoothed matrix + sensitivity table); KMO/Bartlett/EFA on the smoothed matrix stay refused with a clear reason; no eigenvalue floor added. |
| OWN-160-20 | **Matched performance scope (2026-12-15):** full four-version comparison (v1.4.0/v1.5.0/v1.5.1/v1.6.0; 2 warm-ups + 20 repeats; ~7.3 h in 3 attended idle blocks). New-only v1.6 workloads (not shared across versions) get 5 timed repeats under a dated protocol revision committed before any candidate measurement (protocol 11's 20-repeat minimum applies to common workloads); ME-W01 included. Total ~11–12 h in ~5 blocks. |

## Owner decisions, 2026-12-16
| ID | Decision |
|---|---|
| OWN-160-21 | **Performance scope revision (PERF-REV-2, before any candidate measurement):** full matched four-version comparison unchanged (2 warm-ups + 20 repeats, B1–B3). New-only v1.6 workloads: only the 4 heaviest (LM-W02, MI-W11, ME-W01, PW-W01) are calibrated and timed (2 warm-ups + 5 repeats); the remaining new-only/inherited-new workloads get a functional smoke run only (no timing claim), disclosed in the release notes and acceptance record. Total ~10.5 h attended. |
| OWN-160-22 | **Post-freeze runner tool fixes** (d662610, 86168db, c15635e): accepted and disclosed; the runner is its own artifact, product bytes unchanged; diffs and frozen copies kept as evidence; no re-freeze. |
| OWN-160-23 | **G4 deferral (2026-12-16):** the offline firewall qualification (OWN-160-02) and the matched performance runs (OWN-160-20/-21) are deferred to post-release manual testing by the owner, with the v1.5.0 precedent (OWN-150-09/-12). v1.6.0 is published as Latest once every other gate is green (incl. G5 fresh review); G4 is recorded as DEFERRED (owner) — not PASS — in the registers, acceptance record and release notes. The prepared kit, sessions and steps (`docs/v1.6.0/OWNER_ATTENDED_STEPS.md`) stay as the post-release procedure; the unattended new-workload smoke run is deferred with it. |
| OWN-160-24 | **Commit e-mail in the source ZIP (2026-12-16):** the owner's public commit author address in `docs/release-audit-v1.0.0.md` (present since 1.0.0 and in public git history) is accepted in the frozen v1.6.0 source ZIP; no re-freeze. It is removed from the working tree after publication so later releases do not carry it. |
| OWN-160-25 | **PF v0.18.0 gaps (2026-12-16, G5 P3-1):** PF121/PF128/PF130 campaign folders absent and the PF v0.18.0 check identity-only — accepted as an owner-approved known gap (defect register SX160-KL-PF018-GAPS), disclosed in the release notes; filled in a later PF version. |
