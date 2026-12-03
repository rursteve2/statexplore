# Alpha.4 developer evidence (unit, build, smoke)

Scope per the owner directive of 2026-12-03: the developer runs essential unit, build and smoke tests; the
independent reviewer and test environment own comprehensive verification and the source audit.

| Item | Result |
|---|---|
| Build commit | `38c1dfe` (tag `v1.4.0-alpha.4`) |
| `StatExplore.exe` SHA-256 | `8dcfb8b9ef0f1dcd9f9a8039afbcfcca3904870c03f2abc90dc75085ae1a63af` |
| Portable / Setup / source SHA-256 | see `SHA256SUMS.txt` attached to the GitHub release |
| Full suite, pinned tree `8b40afd` (code of the build except the V134-017 fix) | 2370 tests: 2125 passed, 241 declared skips, 4 failed (V134-017 minimum width 1375 px > 1366 px, caused by the new Visualize Model button) |
| After the fix (`38c1dfe`) | `test_v134_gui.py`, `test_gui.py` and the Visualize Model test re-run: all pass (minimum width 1289 px) |
| New alpha.4 tests | `test_a4_viz.py` 27, `test_a4_screening.py` 28, `test_a4_assistant.py` 78, `test_a4_predictor_order.py` 12, `test_a4_dispositions.py` 3 — all pass |
| Frozen self-test (`StatExplore.exe --selftest --full`) | OK |
| Build privacy check | PASS (10553 files, no builder identity) |
| Packaged offline Studio smoke | bundled `R\bin\Rscript.exe` + `rlib` only: ggplot2, Base R and flexplot each drew PNG, SVG, PDF and TIFF from a Studio payload (12 / 12); PNG / TIFF pixel size = inches × DPI and PDF / SVG signatures checked |
| flexplot in the build | `rlib\flexplot` 0.27.0, in `rlib\packages.lock.json` |

Not run by the developer (owned by the independent test environment or deferred): ATA adapter pilot (adapter 0.4.5
expects 1.4.0-alpha.3, register A4-L01), acceptance kit run, stress / orphan sampling, A4 performance benchmarks,
pandas 2.x runtimes, physical display scaling, clean-machine installation (owner-approved deferral), installer upgrade.
