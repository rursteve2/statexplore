# W0 stress and reliability plan (QA4-04) — predeclared before execution

Scope: the adapter workloads W0 exercises on the frozen QA build (qa.ata.2). Feature workloads (large AMD searches,
Studio, 100k imports — SR01, SR03, SR05, SR06, SR07, SR09, SR10, SR12) belong to W1–W3 and are not claimed here;
the inherited 55–61 performance cases run in the acceptance kit (R8). Synthetic pinned fixtures only, isolated output
folders, no owner data. Machine: developer PC, Windows 10 19045, ~3 GB free RAM (recorded per run).

| ID | Workload | Repetitions | Predeclared thresholds | Measurement |
|---|---|---|---|---|
| SR02-W0 | full frozen pilot (9 cases, A1 + A3 GUI) repeated, fresh process per case | 3 consecutive cycles | every case status identical in all cycles; every contract and display observation identical across cycles (exact); 0 new StatExplore.exe / Rscript.exe processes alive 10 s after each cycle; peak concurrent working set of new StatExplore.exe + Rscript.exe processes ≤ 2.0 GB; max/min cycle elapsed ≤ 1.5 | `tasklist` every 1 s, new PIDs only (pre-existing processes excluded); summary / contract_checks / gui_checks of each cycle |
| SR04-W0 | cancellation: controller time limit forced to 20 s (shorter than a GUI case) | 1 cycle | timed-out cases reported BLOCKED / FAIL (never pass); worker tree gone ≤ 10 s after the limit (taskkill /T); 0 orphans 10 s after the cycle; no case directory claims COMPLETED for a killed worker | same sampling; per-case timestamps from the controller log |
| SR08-W0 | recovery after the forced cancellation | 1 normal cycle immediately after SR04 | identical results to SR02 cycle 1; 0 orphans | as SR02 |
| SR08-unit | worker crash / timeout / missing output (fake executables) | unit | BLOCKED / FAIL with logs, cleanup | adapter tests NC11 (already in the 107-test suite) |

A failure is a finding (no threshold is relaxed after observation); the raw samples are kept in the run folder.
Results go to `docs/w0/ledger/STRESS_RUN_REGISTER.csv` and the W0 report.
