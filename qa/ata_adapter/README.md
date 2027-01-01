# StatExplore Application Testing Adapter v0.14.0 (ATA-CONTRACT-1.11.0)

**v0.14.0 (2027-01-01, v1.9.0).** Candidate: v1.9.0, which reports `1.9.0` (`adapter.CANDIDATE_APP_VERSION`). The contract is
unchanged: ATA-CONTRACT-1.11.0 byte-identical (57 cases, 2 refusal cases, 32 A3 routes, 55 anchors; every scorer module). The new
models of v1.9.0 are covered by the acceptance kit (case X190), not by a new ATA case. New: the runtime rule
`CANDIDATE_INVENTORY_1.9.0` = historical lock + `Approved_R_Package_Additions_1.9.0.csv` (the 24 rows of 1.8.0 + pscl 1.5.9,
OWN-190-03) + `Candidate_Runtime_Inventory_1.9.0.json` (169 packages).

The inventory is **PROVISIONAL** (`INVENTORY_BOUND_190 = False`): it comes from an emulated runtime (`reference/runtime/emulate_190.py`).
Bind it to the real build with `build_inventory.py`; `launcher/build_kit.py` refuses until then.

Adapter **0.13.1** archives (v1.8.1 release d0d2b185) keep `1.8.1` and `CANDIDATE_INVENTORY_1.8.0` and replay with `--legacy` (controller
digest `b4e4518e...`): source pilot `368fa7e7`, frozen pilot `1cf595e9`, killed-worker pilot `67de2b82`. Tests: `tests/test_v0140.py`;
`test_v0131.py` keeps 0.13.1 as history.

Kit build: `StatExplore-1.9.0-ATA-Pilot-Kit`; the QA program is `StatExplore-1.9.0-portable.zip`.

# StatExplore Application Testing Adapter v0.13.1 (ATA-CONTRACT-1.11.0)

**v0.13.1 (2026-12-30, v1.8.1 corrective release).** Candidate: v1.8.1, which reports `1.8.1` (`adapter.CANDIDATE_APP_VERSION`). The
contract is unchanged: ATA-CONTRACT-1.11.0 byte-identical (57 cases, 2 refusal cases, 32 A3 routes, 55 anchors; every scorer module). The
corrections of v1.8.1 are covered by the acceptance kit (case X181). The runtime rule is unchanged: `CANDIDATE_INVENTORY_1.8.0` stays
`runtime.RULE_CURRENT` with its inventory and pins (v1.8.1 changes no R package; `worker.R` and every `r/packages*.lock.json` are
byte-identical to v1.8.0 e94dbf2e). The only reason for the new adapter version is the expected application version.

Adapter **0.13.0** archives (v1.8.0 release e94dbf2e) keep `1.8.0` and replay with `--legacy` (controller digest `38f30eeb...`): source
pilot `111065f4`, frozen pilot `25a03f7b`, killed-worker pilot `88db9f2d`. Tests: `tests/test_v0131.py`; `test_v0130.py` keeps 0.13.0 as history.

Kit build: `StatExplore-1.8.1-ATA-Pilot-Kit`; the QA program is `StatExplore-1.8.1-portable.zip`.

# StatExplore Application Testing Adapter v0.13.0 (ATA-CONTRACT-1.11.0)

**v0.13.0 (2026-12-27, v1.8.0).** Candidate: v1.8.0, which reports `1.8.0` (`adapter.CANDIDATE_APP_VERSION`). The contract is
unchanged: ATA-CONTRACT-1.11.0 byte-identical (57 cases, 2 refusal cases, 32 A3 routes, 55 anchors; every scorer module). The
meta-analysis is covered by the acceptance kit (case X180), not by a new ATA case. New: the runtime rule
`CANDIDATE_INVENTORY_1.8.0` = historical lock + `Approved_R_Package_Additions_1.8.0.csv` (the 19 rows of 1.7.0 + metafor 5.2-1, metadat
1.6-0, mathjaxr 2.0-0, pbapply 1.7-5, digest 0.6.39, OWN-180-05) + `Candidate_Runtime_Inventory_1.8.0.json` (168 packages).

The inventory is **bound** (`INVENTORY_BOUND_180 = True`): it was first made from an emulated runtime (`reference/runtime/emulate_180.py`), and the first real build gave the same digest.
Bind it to the real build with `build_inventory.py`; `launcher/build_kit.py` refuses until then.

Adapter **0.12.1** archives (v1.7.1 release ce067660) keep `1.7.1` and `CANDIDATE_INVENTORY_1.7.0` and replay with `--legacy` (controller
digest `413cdf03...`). Tests: `tests/test_v0130.py`; `test_v0121.py` keeps 0.12.1 as history. While the source still reports 1.7.1, the
tests that need the candidate version skip with that reason.

Kit build: `StatExplore-1.8.0-ATA-Pilot-Kit`; the QA program is `StatExplore-1.8.0-portable.zip`.

# StatExplore Application Testing Adapter v0.12.1 (ATA-CONTRACT-1.11.0)

**v0.12.1 (2026-12-25, v1.7.1 corrective private candidate).** Candidate: v1.7.1, which reports `1.7.1`
(`adapter.CANDIDATE_APP_VERSION`; `__version__ = "1.7.1"`). The contract is unchanged: ATA-CONTRACT-1.11.0 byte-identical
(every 1.3 ... 1.11.0 contract file, row, tolerance, reference, case map, check table and fixture; the 57 planned cases,
2 refusal cases, 32 A3 routes and 55 anchors keep their expectations and scorers; `controller/x14.py ... x21.py`,
`contract.py`, `display.py` unchanged; the x19 / x20 / x21 workers stay the application's seam modules byte for byte; in
`worker/gui_worker.py` = `src/statexplore/ata_gui.py` one stand-in for `AppState.run_r` accepts its new keyword options, nothing
else changes there). The runtime rule is unchanged: `CANDIDATE_INVENTORY_1.7.0` stays `runtime.RULE_CURRENT` with its inventory and pins (v1.7.1
changes no R package; `worker.R` and every `r/packages*.lock.json` are byte-identical to v1.7.0 3d2316f9). Run-manifest
fields unchanged (`review._M0121 = _M0120`). The only reason for the new adapter version is the expected application
version (a v1.7.1 build reports 1.7.1, which adapter 0.12.0 refuses as `application version mismatch`).

Adapter **0.12.0** archives keep `1.7.0` (`adapter.CANDIDATE_RULE['0.12.0']`) and replay with `--legacy` (controller digest
`2d9f1d7c…`, the v1.7.0 kit = its source tree 3d2316f9): the v1.7.0 release candidate-source pilot `4e4c955a` (SHA-256
`d4126754…`), frozen pilot `51e10563` (`7cd47618…`) and frozen killed-worker pilot `7ff55936` (`ce55d44e…`; frozen archives
need `--worker-sha` / `--worker-tree-sha`). A4-L01: a tree that still reports 1.7.0 is refused as the 1.7.1 candidate, case
by case (`application version mismatch`). Tests: `tests/test_v0121.py` (pure: versions, contract files and scorers
unchanged, legacy declaration, version table; evidence: `ATA_LEGACY120_ZIPS`); inherited tests got the successor edits
(0.12.0 -> 0.12.1, CANDIDATE_RULE filters; `test_v0120.py` keeps 0.12.0 as history like `test_v0113.py` keeps 0.11.3, and its
scorer, runtime and live-source parts stay the tests of the unchanged contract).
Kit build: `StatExplore-1.7.1-ATA-Pilot-Kit`; the QA program is `StatExplore-1.7.1-portable.zip`.

# StatExplore Application Testing Adapter v0.12.0 (ATA-CONTRACT-1.11.0)

**v0.12.0 (2026-12-24, v1.7.0 CFA / SEM private candidate).** Candidate: v1.7.0, which reports `1.7.0`
(`adapter.CANDIDATE_APP_VERSION`). Contract **ATA-CONTRACT-1.11.0 = ATA-CONTRACT-1.10.0 byte-preserved + ATA-228 ...
ATA-233** (`controller/x21.py`, A1 only, data-driven like 1.10.0; every 1.3 ... 1.10.0 contract file, row, tolerance,
reference, case map, check table, fixture and scorer module unchanged, pinned in `tests/test_v0120.py`; the 51 inherited
cases, 2 refusal cases, 32 A3 routes and 55 anchors keep their expectations). The new cases run the v1.7.0 SEM code
(`statexplore.analysis.sem`: `parse` + `engine.fit`, `mediation.build`, `SemModel.from_dict`) through the seam
`StatExplore.exe --ata-pilot-x21` (`worker/pilot_worker_x21.py` = `src/statexplore/ata_pilot_x21.py` byte for byte) on the
v1.7.0 synthetic inputs, and compare with the FROZEN independent oracle references of `tests/fixtures/v170/oracle` (pure
NumPy / SciPy, lavaan never imported; byte copies in `reference/x21/refs`, SHA-256 pinned). `reference/x21/build_x21.py` is
the single source of cases, sub-configurations and 570 check rows (37 check ids); `--check` reproduces the committed files.

| Case | Captures | Tolerance (PLAN.md, never widened) |
|---|---|---|
| ATA-228 | CFA ML: 21 implied entries of the fixed population model (.56, .272) vs hand-exact fractions; marker CFA estimates, observed-information SE, Wald CI, fit; N 1200 | 1e-10 algebra; 1e-6 abs; fit 1e-6 rel |
| ATA-229 | CFA MLR: estimates, Huber-White SE (observed bread), CI; standard fit; Yuan-Bentler scaled fit vs the corrected variant `lavaan_yb_mplus` (DEV-170-03) | 1e-6 abs; fit 1e-6 rel |
| ATA-230 | ordinal WLSMV: 5 levels per item, probit / delta, 24 thresholds, DWLS loadings / correlation / implied residual variances, scaled-shifted a / shift / tr(UΓ) vs `outer`; ordinal FIML refused before R | 1e-5 abs |
| ATA-231 | latent mediation (guided route), parallel + serial: every estimate and SE, defined indirect / total effects and delta SE, self-verification | 1e-6 abs |
| ATA-232 | multigroup invariance step: configural and metric (loadings equal) two-group fits, estimates, SE, fit, per-group N | 1e-6 abs; fit 1e-6 rel |
| ATA-233 | latent interaction refused (`sem.model.latent_interaction`) from syntax and from an imported model: no estimates, **no R request** (no reduced model) | exact |

R-REPLAY VERIFIED ONLY, deliberately not compared (no independent agreement): WLSMV robust SE and test statistics
(DEV-170-B02), the MLR scaled test with FIML, ordinal multigroup threshold tests.

Runtime rule **CANDIDATE_INVENTORY_1.7.0** = historical lock + `Approved_R_Package_Additions_1.7.0.csv` (the 15 rows of 1.6.0
+ lavaan 0.7-4, pbivnorm 0.6.0, quadprog 1.5-8, semTools 0.5-10, OWN-170-05) + `Candidate_Runtime_Inventory_1.7.0.json`
(163 packages, 8957 files), `runtime.RULE_CURRENT`. **BOUND** (`INVENTORY_BOUND_170 = True`: the real v1.7.0 build
reproduced the pin exactly at the freeze); it was PROVISIONAL (`INVENTORY_BOUND_170 = False`): emulated from the v1.6.3
portable by `reference/runtime/emulate_170.py` (build.py's own merge and lock command); the integrator binds it to the real
v1.7.0 build at the freeze (`build_inventory.py`); `launcher/build_kit.py` refuses until then. `worker.R`,
`r/packages.lock.json` and `r/packages_v160_additions.lock.json` are byte-identical to v1.6.3.

Run-manifest fields: `review._M0120 = _M0113 + x21.FILES`. Adapter **0.11.3** archives keep `1.6.3`, ATA-CONTRACT-1.10.0 and
CANDIDATE_INVENTORY_1.6.0 and replay with `--legacy` (controller digest `09fc05e2…`): the v1.6.3 release candidate-source pilot
`0091acd0` (`f1a5d84f…`), frozen pilot `ffd0016c` (`e75d250c…`) and frozen killed-worker pilot `38842307` (`1fb39d6f…`).
Kit build: `StatExplore-1.7.0-ATA-Pilot-Kit`; the QA program is `StatExplore-1.7.0-portable.zip`.

# StatExplore Application Testing Adapter v0.11.3 (ATA-CONTRACT-1.10.0)

**v0.11.3 (2026-12-22, v1.6.3 corrective release).** Candidate: v1.6.3, which reports `1.6.3`
(`adapter.CANDIDATE_APP_VERSION`; `__version__ = "1.6.3"`). The contract is unchanged: ATA-CONTRACT-1.10.0 byte-identical
(every 1.3 ... 1.10.0 contract file, row, tolerance, reference, case map, check table and fixture; the 51 planned cases,
2 refusal cases, 32 A3 routes and 55 anchors keep their expectations and scorers; `controller/x14.py ... x20.py`,
`contract.py`, `display.py` unchanged; the x19 / x20 workers stay the application's seam modules byte for byte). The
runtime rule is unchanged: `CANDIDATE_INVENTORY_1.6.0` stays `runtime.RULE_CURRENT` with its inventory and pins (v1.6.3
changes no R package; `worker.R`, `r/packages.lock.json` and `r/packages_v160_additions.lock.json` are byte-identical to
v1.6.2 dc386fb). Run-manifest fields unchanged (`review._M0113 = _M0112 = _M0110`). The only reason for the new adapter
version is the expected application version (a v1.6.3 build reports 1.6.3, which adapter 0.11.2 refuses as
`application version mismatch`).

Adapter **0.11.2** archives keep `1.6.2` (`adapter.CANDIDATE_RULE['0.11.2']`) and replay with `--legacy` (controller digest
`828d924c…`, the v1.6.2 kit = its source tree dc386fb): the v1.6.2 release candidate-source pilot `c910c339` (SHA-256
`34ef52e3…`), frozen pilot `6fa56a3f` (`0ae1f8d4…`) and frozen killed-worker pilot `95702fd8` (`a056e861…`; frozen archives
need `--worker-sha` / `--worker-tree-sha`). A4-L01: a tree that still reports 1.6.2 is refused as the 1.6.3 candidate, case
by case (`application version mismatch`). Tests: `tests/test_v0113.py` (pure: versions, contract files and scorers
unchanged against dc386fb, legacy 0.11.2, version table, A3 plan, kit texts; `ATA_LEGACY112_ZIPS` + `ATA_FIXTURES_ZIP`:
legacy replay on every interpreter, refused as current evidence). Inherited tests: only their version pins were moved
(0.11.2 -> 0.11.3, CANDIDATE_RULE filters; `test_v0112.py` keeps 0.11.2 as history like `test_v0111.py` keeps 0.11.1).
Kit build: `StatExplore-1.6.3-ATA-Pilot-Kit`; the QA program is `StatExplore-1.6.3-portable.zip`.

# StatExplore Application Testing Adapter v0.11.2 (ATA-CONTRACT-1.10.0)

**v0.11.2 (2026-12-21, v1.6.2 corrective release).** Candidate: v1.6.2, which reports `1.6.2`
(`adapter.CANDIDATE_APP_VERSION`; `__version__ = "1.6.2"`). The contract is unchanged: ATA-CONTRACT-1.10.0 byte-identical
(every 1.3 ... 1.10.0 contract file, row, tolerance, reference, case map, check table and fixture; the 51 planned cases,
2 refusal cases, 32 A3 routes and 55 anchors keep their expectations and scorers; `controller/x14.py ... x20.py`,
`contract.py`, `display.py` unchanged; the x19 / x20 workers stay the application's seam modules byte for byte). The
runtime rule is unchanged: `CANDIDATE_INVENTORY_1.6.0` stays `runtime.RULE_CURRENT` with its inventory and pins (v1.6.2
changes no R package; `worker.R`, `r/packages.lock.json` and `r/packages_v160_additions.lock.json` are byte-identical to
v1.6.1 e23cff2). Run-manifest fields unchanged (`review._M0112 = _M0111 = _M0110`). The only reason for the new adapter
version is the expected application version (a v1.6.2 build reports 1.6.2, which adapter 0.11.1 refuses as
`application version mismatch`).

Adapter **0.11.1** archives keep `1.6.1` (`adapter.CANDIDATE_RULE['0.11.1']`) and replay with `--legacy` (controller digest
`50897e9d…`, the v1.6.1 kit = its source tree e23cff2): the v1.6.1 release candidate-source pilot `5b07822b` (SHA-256
`941e8844…`), frozen pilot `4baa32b9` (`26a46548…`) and frozen killed-worker pilot `ffc61fad` (`ac2a27f6…`; frozen archives
need `--worker-sha` / `--worker-tree-sha`). A4-L01: a tree that still reports 1.6.1 is refused as the 1.6.2 candidate, case
by case (`application version mismatch`). Tests: `tests/test_v0112.py` (pure: versions, contract files and scorers
unchanged against e23cff2, legacy 0.11.1, version table, A3 plan, kit texts; `ATA_LEGACY111_ZIPS` + `ATA_FIXTURES_ZIP`:
legacy replay on every interpreter, refused as current evidence). Inherited tests: only their version pins were moved
(0.11.1 -> 0.11.2, CANDIDATE_RULE filters; `test_v0111.py` keeps 0.11.1 as history like `test_v0110.py` keeps 0.11.0).
Kit build: `StatExplore-1.6.2-ATA-Pilot-Kit`; the QA program is `StatExplore-1.6.2-portable.zip`.

# StatExplore Application Testing Adapter v0.11.1 (ATA-CONTRACT-1.10.0)

**v0.11.1 (2026-12-17, v1.6.1 corrective release, freeze).** Candidate: v1.6.1, which reports `1.6.1`
(`adapter.CANDIDATE_APP_VERSION`; `__version__ = "1.6.1"`). The contract is unchanged: ATA-CONTRACT-1.10.0 byte-identical
(every 1.3 ... 1.10.0 contract file, row, tolerance, reference, case map, check table and fixture; the 51 planned cases,
2 refusal cases, 32 A3 routes and 55 anchors keep their expectations and scorers; `controller/x14.py ... x20.py`,
`contract.py`, `display.py` unchanged; the x19 / x20 workers stay the application's seam modules byte for byte). The
runtime rule is unchanged: `CANDIDATE_INVENTORY_1.6.0` stays `runtime.RULE_CURRENT` with its inventory and pins (v1.6.1
changes no R package; `worker.R`, `r/packages.lock.json` and `r/packages_v160_additions.lock.json` are byte-identical).
Run-manifest fields unchanged (`review._M0111 = _M0110`). The only reason for the new adapter version is the expected
application version (a v1.6.1 build reports 1.6.1, which adapter 0.11.0 refuses as `application version mismatch`).

Adapter **0.11.0** archives keep `1.6.0` (`adapter.CANDIDATE_RULE['0.11.0']`) and replay with `--legacy` (controller digest
`d4fda1f6…`, the v1.6.0 kit): the v1.6.0 release candidate-source pilot `4bafcc09` (SHA-256 `1a761627…`), frozen pilot
`07e5253f` (`35db7515…`) and frozen killed-worker pilot `bec3f429` (`1ea4e058…`; frozen archives need `--worker-sha` /
`--worker-tree-sha`). A4-L01: a tree that still reports 1.6.0 is refused as the 1.6.1 candidate, case by case
(`application version mismatch`). Tests: `tests/test_v0111.py` (pure: versions, contract files and scorers unchanged,
legacy 0.11.0, version table, A3 plan, kit texts; `ATA_LEGACY110_ZIPS` + `ATA_FIXTURES_ZIP`: legacy replay on every
interpreter, refused as current evidence). Inherited tests: only their version pins were moved (0.11.0 -> 0.11.1,
CANDIDATE_RULE filters; `test_v0110.py` keeps 0.11.0 as history like `test_v0101.py` keeps 0.10.1). Kit build:
`StatExplore-1.6.1-ATA-Pilot-Kit`; the QA program is `StatExplore-1.6.1-portable.zip`.

# StatExplore Application Testing Adapter v0.11.0 (ATA-CONTRACT-1.10.0)

**v0.11.0 (2026-12-15, v1.6.0, kit workstream K).** Candidate: v1.6.0, which reports `1.6.0`
(`adapter.CANDIDATE_APP_VERSION`). **ATA-CONTRACT-1.10.0 = ATA-CONTRACT-1.9.0 unchanged** (every 1.3 ... 1.9.0 contract
file, row, tolerance, reference, case map and fixture byte-identical; the 43 cases, 32 A3 routes and 55 anchors keep their
expectations; `controller/x14.py ... x19.py`, `contract.py`, `display.py` unchanged, pinned in `tests/test_v0101.py`)
**+ five A1 cases** of the v1.6.0 typed route families (`controller/x20.py`, worker `worker/pilot_worker_x20.py` = the
application's `--ata-pilot-x20` seam module `src/statexplore/ata_pilot_x20.py`). The cases are DATA-DRIVEN
(`reference/x20/`: `X20_Case_Map.csv` sub-configurations, `X20_Checks.csv` check rows, pinned byte copies of the
independent PF107 / PF109 / PF110 / PF111 / PF113 / PF114 / PF115 references; all generated by `reference/x20/build_x20.py`):

| Case | Family | Sub-configurations (route ids) | Oracle |
|---|---|---|---|
| ATA-220 | reliability | R01 `rel_alpha` (Feldt), R07 `rel_kr` refusal `r07.kr.non_binary` | numpy closed forms + native psych::alpha |
| ATA-221 | agreement | `A01.cohen.unweighted`, `A05.icc.twoway_random.agreement.single`, refusal `a01.kappa.weights_nominal` | numpy formulas + native irr / psych::ICC |
| ATA-222 | factor | F01 `fa_pca`, refusal `f02.efa.too_many_factors` | independent eigensystem |
| ATA-223 | structured mixed | L01 crossed REML, L04 NB2 AGHQ (engine GLMMadaptive), refusal `l01.editor.free_form` | direct likelihood / numpy quadrature optimum |
| ATA-224 | longitudinal | L06 kind: centred quadratic growth (ML), refusal `l07.time.undeclared` | analytic oracle |

| ATA-225 | multilevel mediation | M01 typed, routes `M01.med111.fixed.within` / `.between`, refusal `m01.conflated_levels` | PF117 independent oracle |
| ATA-226 | MI custom contrasts | pooled record `sx-mi-pooled-result/1.1` (+ reader), C1-C4 / Holm, refusal `i07.contrast.route` | PF124 native R |
| ATA-227 | structured AMD validation | grouped partitions (5 parts), refusal `v02.cv.leakage` | PF125 committed partition |

Round 2 (G / I / V merged): ATA-225 / 226 / 227 added BY DATA (new worker entries mlmed / mi_pooled / amd_partitions /
amd_check, check kind `value` with record paths, row slices); `x20.PENDING` is empty. 51 planned cases. Power (H) has no typed kind; it is covered by the acceptance kit. The 1.10.0 cases are A1 only
(`GUI_2XX_110 = GUI_2XX_19`); their GUI surfaces are acceptance-kit case V16. Run-manifest fields: `review._M0110` = 0.10.1
fields + the three x20 digests.

**Runtime rule `CANDIDATE_INVENTORY_1.6.0`** (versioned extension, OWN-160-05, `docs/v1.6.0/binding/PACKAGES.md` §5):
historical lock (`BASELINE_LOCK_PIN` unchanged) + `reference/runtime/Approved_R_Package_Additions_1.6.0.csv` (the 14 rows of
1.5.0 byte-identical + `GLMMadaptive,0.9-9`; `ADDITIONS_PIN_160`) = 159 packages; inventory
`Candidate_Runtime_Inventory_1.6.0.json` (`INVENTORY_PIN_160`, 8882 files) is **BOUND** (`INVENTORY_BOUND_160 = True`: the
real v1.6.0 build reproduced the pin exactly at the freeze); it was PROVISIONAL (`INVENTORY_BOUND_160 =
False`): built by `reference/runtime/emulate_160.py` from the published v1.5.1 portable runtime (verified = the bound 1.5.0
inventory) + `rlib/GLMMadaptive` merged by `packaging/build.py`'s own `merge_extra_library` + the lock regenerated with
build.py's R command. INTEGRATOR (build time): `python reference/runtime/build_inventory.py <dist>/StatExplore`; if the
printed SHA-256 equals `INVENTORY_PIN_160` set `INVENTORY_BOUND_160 = True`, else review / commit the regenerated JSON and
set the pin; `launcher/build_kit.py` refuses while unbound. `worker.R` (`WORKER_R_PIN`) and `r/packages.lock.json` are
unchanged. The 1.5.0 / alpha.7 / alpha.6 rules, files and pins are unchanged (0.10.x archives replay under 1.5.0).

Adapter **0.10.1** archives keep `1.5.1` (`adapter.CANDIDATE_RULE['0.10.1']`) and replay with `--legacy` (controller digest
`24424b80…`, the v1.5.1 kit): source `7f7b21fe` (`f71b4db8…`), frozen `f317699e` (`2a4dea95…`), killed `41554466`
(`737d9ce0…`). Tests: `tests/test_v0110.py` (pure + `ATA_LEGACY101_ZIPS` evidence part); inherited tests revised for the
version bump only (`test_v0100`, `test_v0101`, `test_x143`, `test_x144`, `test_v090`, `test_x17`, `test_x18`, app
`tests/test_a6_ata.py`): no tolerance, reference, expectation or count of an inherited case changed.

# StatExplore Application Testing Adapter v0.10.1 (ATA-CONTRACT-1.9.0)

**v0.10.1 (2026-12-13, v1.5.1 corrective release, integration).** Candidate: v1.5.1, which reports `1.5.1`
(`adapter.CANDIDATE_APP_VERSION`; `__version__ = "1.5.1"`). The contract is unchanged: ATA-CONTRACT-1.9.0 byte-identical
(every 1.3 ... 1.9.0 contract file, row, tolerance, reference, case map and fixture; the 43 cases, 32 A3 routes and 55
anchors keep their expectations and scorers; `controller/x14.py ... x19.py`, `contract.py`, `display.py` unchanged; the x19
worker stays the application's `--ata-pilot-x19` seam module byte for byte). The runtime rule is unchanged:
`CANDIDATE_INVENTORY_1.5.0` stays `runtime.RULE_CURRENT` with its inventory and pins (v1.5.1 changes no R package;
`worker.R` and `r/packages.lock.json` are byte-identical). Run-manifest fields unchanged (`review._M0101 = _M0100`).

Adapter **0.10.0** archives keep `1.5.0` (`adapter.CANDIDATE_RULE['0.10.0']`) and replay with `--legacy` (controller digest
`0e5d134c…`, the v1.5.0 kit): the v1.5.0 release candidate-source pilot `b406ebb0` (SHA-256 `bb7cd42b…`), frozen pilot
`8fbc0cae` (`8931e665…`) and frozen killed-worker pilot `42fa3c2b` (`9c82a5a3…`; frozen archives need `--worker-sha` /
`--worker-tree-sha`). A4-L01: a tree that still reports 1.5.0 is refused as the 1.5.1 candidate, case by case
(`application version mismatch`). Tests: `tests/test_v0101.py` (pure: versions, contract files and scorers unchanged,
legacy 0.10.0, version table, A3 plan, kit texts; `ATA_LEGACY100_ZIPS` + `ATA_FIXTURES_ZIP`: legacy replay on every
interpreter, refused as current evidence). Inherited tests: only their version pins were moved (0.10.0 -> 0.10.1,
CANDIDATE_RULE filters; `test_v0100.py` keeps 0.10.0 as history like `test_v090.py` keeps 0.9.0). Kit build:
`StatExplore-1.5.1-ATA-Pilot-Kit`; the QA program is `StatExplore-1.5.1-portable.zip`.

# StatExplore Application Testing Adapter v0.10.0 (ATA-CONTRACT-1.9.0)

**v0.10.0 (2026-12-12, v1.5.0 kit workstream).** Candidate: v1.5.0, which reports `1.5.0` (`adapter.CANDIDATE_APP_VERSION`;
the integrator sets `__version__ = "1.5.0"`). Adapter 0.9.0 archives keep `1.4.0` (`adapter.CANDIDATE_RULE['0.9.0']`) and
replay with `--legacy` (A4-L01: the adapter checks the reported application version; a tree that still reports 1.4.0 is
refused as the 1.5.0 candidate, case by case, `application version mismatch`).

**Versioning decision.** New cases need a new contract identity (tasks/lessons.md, FABLE-W0-02): ATA-CONTRACT-1.9.0 =
ATA-CONTRACT-1.8.0 byte-identical (every 1.3 ... 1.8.0 contract file, row, tolerance, reference, case map and fixture: 51
data files, tree digest `e9079dce…` computed on the fa919a9 files and pinned in `tests/test_v0100.py`, with the explicit
contract pins; the 39 cases, 32 A3 routes and 55 anchors keep their expectations and scorers, `controller/x14.py ... x18.py`
unchanged; `adapter.IDS` keeps naming those 39 cases, a current run plans `adapter.PLANNED = IDS_19 = IDS + IDS_V15`) +
`reference/contracts/ATA_Contract_v1_9_0.csv` (38 A1 checks, `controller/x19.py`), case map
`reference/x19/X19_Case_Map.csv`, built by `reference/contracts/build_contract_x19.py`. Manifest: `contract_x19_sha256`,
`x19_case_map_sha256` (`review._M0100`). The R worker script is unchanged (`WORKER_R_PIN` holds).

| Case | Requirement | What | Checks |
|---|---|---|---:|
| ATA-216 | M08 / M10 (V15-PF06) | `statexplore.mi.pooling` on the 24 scalar, 14 vector and 6 D2 input cases (no R): qbar, ubar, b, t, riv, lambda, Barnard-Rubin df (mice 3.20.0 form, no small-lambda guard), FMI, SE, statistic, CI, p, log p, full T, contrasts (+ L'TL recomputed exactly), D1 (Li et al. / Reiter, VA7 / VA8 nonestimable), D2 (D203 truncation) against the archived two-oracle reference under its predeclared classes (alg rel 1e-12, cond 1e-6, tail rel 1e-10 abs 1e-14, tailp rel 1e-10 abs 1e-300); the 10 + 5 + 2 adverse inputs refused with the predeclared status / reason and no number; exact compared counts (210 / 264 / 75 / 62 / 28) | 10 |
| ATA-217 | MI-R01 ... MI-R05 (V15-PF07) | the application's own pooled route (`statexplore.mi.routes.run`: the production body fitted by the R worker in each of the 5 FIXED completions, then pooled) for the mean, the paired difference, OLS (contrast, D1), logistic (OR) and Poisson with exposure (offset, rate ratio): per-imputation estimate / SE / n / complete-data df (165 values), pooled values (168), ratios (18) against the archived native plain-R + mice 3.20.0 / mitml reference (classes fit / pool); ratio = exp(pooled values) recomputed; contrast + D1 (24); AD1 failed fit withheld, AD3 invalid category, AD6 observed value changed, AD8 m = 1 refused with the predeclared reasons of `adverse.json`; runtime pins incl. mice | 9 |
| ATA-218 | R01 / R02 / R04 / R05 / R06 (V15-PF15) | six production routes (one-sample / paired t, one-way ANOVA, OLS, logistic, Poisson with exposure) on the PF15 'basic' data (Unicode / non-syntactic names): 'Your analysis in R' (`export.edu_code.for_result`, status EXACT_EQUIVALENT, route id), exported with consent (`export.edu_data.export`; exported bytes = shown code, no absolute path), no executable unsafe call, run by the worker in a FRESH `Rscript --vanilla` (only the runtime library), the 20 declared probes = the typed result cells within the declared rel (1e-9 / 1e-8, abs 1e-12) | 6 |
| ATA-219 | A11 (PRECISION_POLICY, WS_PREC_NOTES §3) | the result-page cell text of the production formatter (`gui.result_view.fmt_cell` over `core.numfmt`, default policy) for 52 declared values, scored by the accepted A3 display rule (`controller/display.py`: half a unit of the last shown digit, `precise_enough`): cells, p cells (`< 1e-300` only below the floor), never 0 / never 1, alpha levels never reached or crossed, probabilities inside (0, 1) or the honest bound, column distinctness, specials, the exact-value view (repr round trip, sign of zero, reset), the v1.4 stored / exported profile = the v1.4.0 build tree's own `fmt_cell` output (golden `reference/x19/fixtures/x19_prec_v14_golden.json`, `reference/x19/make_v14_golden.py`), the log10 tail | 13 |

**References and inputs.** `reference/x19/fixtures/`: byte copies (SHA-256 pinned in `x19.REFERENCES`, equal to the fixtures'
own SHA256SUMS) of V15-PF06 `cases.json` / `expected.csv` / `pf043_fits.json`, V15-PF07 `PF07_data.csv` /
`PF07_completions.csv` / `expected.csv` / `adverse.json`, V15-PF15 `cases.json`, the PF15 'basic' data
(`x19_edu_basic.csv`: `tests/v150_rcode_data.basic()` written with LF line ends) and the v1.4 golden. The worker never
receives a reference: its inputs are DERIVED by declared rules and re-derived by `x19.case_map()` at every run
(`x19_pool_inputs.json` = the PF06 inputs without status / reason / prose, the PF043 fits inline; `x19_pf07_long.csv` = mice
long format with the original data as imputation 0; `x19_prec_values.csv` = the declared value grid). The worker holds only
the declared requests (MI configurations, adverse edits, the six PF15 case definitions). `reference/x19/.gitattributes` keeps
the CRLF bytes of the PF07 copies.

**Worker.** `worker/pilot_worker_x19.py` (NEW file): `worker/pilot_worker.py` stays byte-identical to the application's seam
module `src/statexplore/ata_pilot.py` (inherited pin, `tests/test_ata_pilot.py`, `test_x18.py`). The controller starts it for
ATA-216 ... ATA-219 (source mode) or `StatExplore.exe --ata-pilot-x19` (frozen). **Integrator:** the application has no
`--ata-pilot-x19` seam yet: copy `worker/pilot_worker_x19.py` to `src/statexplore/ata_pilot_x19.py` and route
`--ata-pilot-x19` to its `main()` in `src/statexplore/__main__.py` (next to `--ata-pilot`); until then a frozen run reports
the four cases BLOCKED / FAIL (never a pass).

**A3 plan** (`adapter.GUI_2XX = GUI_2XX_19 = GUI_2XX_18`): unchanged; the 1.9.0 cases are A1 only.

**Runtime rule.** New rule `CANDIDATE_INVENTORY_1.5.0` (`runtime.RULE_CURRENT` = `RULE_CANDIDATE_150`, names `*_150`): `r/packages.lock.json` (the historical
lock, pin `812edbf6…`) is unchanged, but the shared R library now also holds mice 3.20.0 (the only new runtime dependency), so
the v1.5.0 portable bundles 158 packages. Expected set = historical lock + `Approved_R_Package_Additions_1.5.0.csv` (the 13
alpha.6 additions byte-identical + mice 3.20.0, pin `757d5909…`) + `Candidate_Runtime_Inventory_1.5.0.json`. The alpha.7 rule
(v1.4.0 runtime) keeps its generic names (`RULE_CANDIDATE`, `INVENTORY`, `INVENTORY_PIN` `622b2490…`, `ADDITIONS`; inherited
application tests pin them; 0.7.0 ... 0.9.0 archives replay against it); no inventory JSON was overwritten. **PROVISIONAL
binding** (`runtime.INVENTORY_BOUND_150 = False`): no v1.5.0 portable exists yet, so
the committed inventory (pin `51e78a39…`, 8866 files, 158 packages) was built by `reference/runtime/build_inventory.py` from an
EMULATED v1.5.0 runtime: the R/ and rlib/ of the published v1.4.0 portable (the builder reproduces `622b2490…` from it with
`--rule CANDIDATE_INVENTORY_1.4.0-alpha.7`) + rlib/mice copied from the shared library as `packaging/build.py` copies it
(doc / tests / help / html excluded; the shared library otherwise equals that rlib file for file) + the lock regenerated
with build.py's own R command. **Integrator, at build time:** `python reference\runtime\build_inventory.py <dist>\StatExplore`;
if the printed SHA-256 equals `INVENTORY_PIN_150`, set `INVENTORY_BOUND_150 = True`; otherwise review the JSON diff, commit
the regenerated file, set `INVENTORY_PIN_150` to the printed value and `INVENTORY_BOUND_150 = True`, and rerun `tests/test_v0100.py`,
`test_x16.py` ... `test_x19.py` (new controller digest). `launcher/build_kit.py` refuses to build the kit while the rule is
provisional.

**Review.** STRICT replay for 0.10.0 archives (exact manifest fields `_M0100`; runtime rule 1.5.0 or the accepted Alpha.2
rule). Adapter **0.9.0** archives replay with `--legacy` (controller digest `bba787b8…`, the v1.4.0 final kit): the v1.4.0
final candidate-source pilot `7e9fd253` (SHA-256 `4a563e0d…`), frozen pilot `139f4a0b` (`6f13d4f8…`) and frozen killed-worker
pilot `ad0f9af9` (`5de6af98…`; needs `--worker-sha` / `--worker-tree-sha`). Tests: `tests/test_v0100.py` (pure: versions,
inherited files byte-identical, legacy 0.9.0, version table, A3 plan, separate x19 worker, kit texts and the builder's refusal,
the 1.5.0 runtime rule; `ATA_LEGACY90_ZIPS` + `ATA_FIXTURES_ZIP`: legacy replay on every interpreter, refused as current
evidence), `tests/test_x19.py` (pure: contract / case map / derived inputs reproduced and pinned, references = the v1.5.0
fixtures, tampering refused, worker declarations, scorers; `ATA_CANDIDATE_PORTABLE_DIR` (+ `ATA_CANDIDATE_SRC` reporting
1.5.0): the four cases CONTRACT_PASS and a negative control per check family; the 1.4.0 report refused). Inherited tests:
only their version pins were moved (0.9.0 -> 0.10.0 / CANDIDATE_RULE filters, RULES gained the 1.5.0 rule, the current
runtime rule and the current plan in the archive tests); no expectation changed. Two application tests pinned the current
adapter as 0.9.0 / ATA-CONTRACT-1.8.0 (`tests/test_a6_ata.py`, `tests/test_b2_ata.py`) and were updated by the kit developer.

Kit build (`launcher/build_kit.py`): `StatExplore-1.5.0-ATA-Pilot-Kit`; the QA program is `StatExplore-1.5.0-portable.zip`;
the spec bundles the 1.9.0 contract, case map, inputs and references, `controller.x19` and the 1.5.0 runtime files.
Configured suite: `tools/ata_configured/env_template.bat` adds `ATA_LEGACY90_ZIPS`; the second interpreter also runs
`test_v0100` (stdlib only).

**Developer evidence (candidate-source pilots, 2026-12-12; scratch, not release evidence).** Controller digest
`491c2e17abe174880070ebab0242c1fc3b53c917b742c6720c8d45ddfadabd28`. Runtime: the emulated v1.5.0 runtime (R/ + rlib/ of the
published v1.4.0 portable + mice, see above; `Verified bundled R runtime/library files (CANDIDATE_INVENTORY_1.5.0): 8866`).
(1) Candidate source = a scratch copy of this tree's `src/` with ONLY `__version__ = "1.5.0"` (tree digest `e655c57f…`), A1 +
A3 offscreen, `--timeout 600`: `ATA_Pilot_20261212_044729_efed6e3a.zip` (SHA-256 `30016f40…`): 41 CONTRACT_PASS, 2
REFUSAL_PASS, A3 32 GUI_PASS, anchors 55/55; independent review STRICT_REPLAY CONSISTENT, all cases pass (exit 2).
(2) The unmodified tree (reports 1.4.0), A1 only: `ATA_Pilot_20261212_045224_e9346ed7.zip` (SHA-256 `6f74fac9…`): every one
of the 43 cases refused with `application version mismatch` (28 FAIL, 15 BLOCKED; fail closed), review STRICT_REPLAY
CONSISTENT, not all pass. Frozen-kit pilots need the v1.5.0 portable, the bound runtime and the `--ata-pilot-x19` seam.

---

# StatExplore Application Testing Adapter v0.9.0 (ATA-CONTRACT-1.8.0)

**v0.9.0 (2026-12-09, Beta.2 corrections BETA1-ATA-01 / -02; unchanged for Beta.3).** Candidate: the current 1.4.0
candidate (Beta.3; Beta.2 before it), which reports `1.4.0` (`adapter.CANDIDATE_APP_VERSION`; `__candidate__ = "beta.3"`
is recorded only in the build metadata). 0.8.0 archives keep
`1.4.0-beta.1`, 0.7.0 `1.4.0-alpha.7`, and so on (`adapter.CANDIDATE_RULE`).

**Contract.** ATA-CONTRACT-1.8.0 is unchanged: every contract file, row, tolerance and case map of 1.3 ... 1.8.0 is
byte-identical (pinned in `tests/test_v090.py`); the 39 contract / refusal cases, the 32 A3 routes and the 55 anchors
are preserved, and so are the run-manifest fields (`review._M090 = _M080`).

**BETA1-ATA-01 (ATA-ARITH-1).** The ATA-214 contrast-SE recomputation (`controller/x18.py`, `_contrast_se`) summed the
delta-method quadratic form J'VJ with the built-in `sum()`. CPython >= 3.12 sums floats with compensation, so the same
0.8.0 archive replayed `STRICT_REPLAY CONSISTENT` under 3.11 and `INCONSISTENT` (last digit of two SEs) under 3.13. The
form is now summed with `pf034c._seqsum` (explicit left-to-right double summation, the order i, j of the former
generator), which is exactly what CPython 3.11 computed: every 0.8.0 claim is reproduced bit for bit under 3.11 and
3.13. Independent check on the Beta.1 archives: the left-to-right form is within 2.5e-16 (relative) of the exact
rational quadratic form of the same J and V, and the application's SEs are within 1.6e-9 of it; the contract tolerance
(rel 2e-3) is unchanged. `tests/test_v090.py` also reviews every built-in `sum()` in the controller (integer counts or
exact rationals only) and spawns every interpreter of `ATA_XVER_PYTHONS`.

**BETA1-ATA-02.** Four tests were stale for 0.8.0 and are updated so that each adverse mutation reaches the safeguard it
targets (named reason): the negative-control case inventory covers every case map (ATA-210 ... ATA-215); the A3 positive
control scores every route through the adapter's dispatcher (`adapter.evaluate_gui`); the relabelled 0.3.1 archive is
refused step by step by the contract-identity, manifest-shape and plan checks (current labels read from the reviewer,
`review.CONTRACT_VERSION`); the relabelled-as-older test writes exactly the 0.3.1 / 0.3.2 run-manifest fields, so the
manifest-shape and process-record safeguards are each reached.

**Interruption archives.** `ATA_CURRENT_KILLED`: an archive of THIS adapter in which the controller killed real workers
(candidate-source run with a short `--timeout` until the frozen candidate exists; for the final candidate, the frozen
SR04 run: the kit controller with `--timeout 3`). `ATA_KILLED_SOURCE_ZIP`: the historical
0.6.0 source-pilot interruption contract, a GENUINE run of the 0.6.0 controller at db03617 (digest `875d93c6…`) whose
workers it killed at `--timeout 4`, pinned in `review.LEGACY_ARCHIVES` and replayed with `--legacy`
(`tests/test_x16.py::InterruptedRun16`). The tests that need a frozen archive accept a candidate-source archive of this
adapter (reviewed without QA pins: the reviewer requires the SOURCE mode exactly when no pins are given).

**Runtime rule.** Unchanged: `CANDIDATE_INVENTORY_1.4.0-alpha.7` (pin `622b2490…`, 8844 files, 157 packages);
`r/packages.lock.json` is byte-identical to beta.1 / alpha.7. Integrator, at build time: `python
reference\runtime\build_inventory.py <dist>\StatExplore` must print the pin (do not relabel or overwrite the pinned JSON).

**Review.** STRICT replay for 0.9.0 archives. Adapter **0.8.0** archives replay with `--legacy` (controller digest
`15df60b2…`): the Beta.1 candidate-source pilot `62e3453d` (SHA-256 `af64af26…`) and the Beta.1 frozen pilot `f7421e21`
(SHA-256 `733162f5…`, needs `--worker-sha` / `--worker-tree-sha`). Tests: `tests/test_v090.py` (pure: versions, contract
files, legacy 0.8.0, version table, A3 plan, kit texts, runtime rule, ATA-ARITH-1; `ATA_LEGACY80_ZIPS` + `ATA_FIXTURES_ZIP`:
legacy replay on every interpreter, the BETA1-ATA-01 symptom reproduced by a compensated summation (red) and absent with
ATA-ARITH-1 (green), mutated claimed / application SE, identity and manifest controls).

Kit build (`launcher/build_kit.py`): `StatExplore-1.4.0-ATA-Pilot-Kit`; the QA program is `StatExplore-1.4.0-portable.zip`.

**Configured suite and evidence accounting.** `tools/ata_configured/run_configured_suite.bat <env.bat> <out> [<tree>]`
(inputs: a copy of `tools/ata_configured/env_template.bat`) runs the complete suite with `pytest -v`, its collection list,
the stdlib-only reviewer modules directly under the second interpreter, and `tools/ata_junit_reconcile.py`, which
reconciles the JUnit header and nested totals, the unique per-node roster, outcomes, collection, console summary, EXIT,
subtests, reruns and truncation, and requires an individual justification for every skip (`tools/ata_configured/skips.csv`).
The Beta.1 header `tests=393` over 378 testcases is the 15 passing unittest subtests of two nodes, which pytest 9 counts in
the header without writing elements.
**Beta.3 (BETA2-AUD-05, correction request decision 5; tools only, adapter 0.9.0 / ATA-CONTRACT-1.8.0 unchanged).** The
runner loads the pytest plugin `tools/ata_configured/sx_subtest_record.py` (`subtests.json`, one record per subtest) and
the reconciler requires every current run's subtests to reconcile per parent (records = console summary = header excess;
unique ids; a declaration file must match exactly) and REJECTS a run that has subtests but no per-parent record. Only the
registered historical archives (`HISTORICAL_ARCHIVES`, identified by content digest, never by a label) keep their
subtest counts as `UNVERIFIABLE`: the count for Beta.1 (non-verbose), the per-parent split for Beta.2 (whose console
summary still verifies the total; `subtest_unverifiable_scope`). Beta.3 internal audit (BETA3-AUD-03 / -11): the runner
derives the EXPECTED per-parent split from the tested tree's source (`tools/ata_configured/subtest_declaration.py`,
`subtests_expected.csv`; currently nc18 = 11, x14 = 4) and the reconciler requires the record to match it parent by
parent (`--require-subtest-declaration`); parents are matched by full node path, an expected failure (xfail) is its own
outcome, and a run without any testcase is rejected.

---

# StatExplore Application Testing Adapter v0.8.0 (ATA-CONTRACT-1.8.0)

**v0.8.0 (2026-12-08, pre-beta WS-KIT).** Candidate: `1.4.0-beta.1` (`adapter.CANDIDATE_APP_VERSION`; 0.7.0 archives keep
`1.4.0-alpha.7`, 0.6.0 `1.4.0-alpha.6`, 0.5.0 `1.4.0-alpha.5`, 0.4.4 / 0.4.5 `1.4.0-alpha.3`, baseline source mode and older
archives `1.4.0-alpha.2`).

**ATA-CONTRACT-1.8.0** = 1.7.0 unchanged (every 1.3 / 1.4.x / 1.5.0 / 1.6.0 / 1.7.0 file, row and tolerance byte-identical,
same scoring; the 37 cases, the 31 A3 routes and the 55 anchors are preserved) + `reference/contracts/ATA_Contract_v1_8_0.csv`
(20 A1 checks, `controller/x18.py`) + `reference/contracts/ATA_Contract_v1_8_0_gui.csv` (9 A3 checks, `controller/x18gui.py`),
case map `reference/x18/X18_Case_Map.csv` (inputs `reference/x18/fixtures/x18_clm.csv` and `x18_teach_a.csv`, byte copies of
the acceptance kit's generated fixtures `b1_d10.csv` / `b1_teach_a.csv` of `SX-ACC-1.4.0b1-1`), built by
`reference/contracts/build_contract_x18.py`. Manifest: `contract_x18_sha256`, `contract_x18_gui_sha256`, `x18_case_map_sha256`.

| Case | Correction | What | Checks |
|---|---|---|---:|
| ATA-214 | 42A-03 (D-10) | ordinal clm `o ~ x + g` on 240 rows, stored-basis route: the stored coefficients are the maximum-likelihood fit of the input (score of the clm log-likelihood computed here = 0); standardized class probabilities at x = -1 / 0.5, their class contrast (stored class order, sums to zero) and the standardized class slopes recomputed from the input rows; contrast SEs by the delta method with the observed information computed here; payload / effect checks empty; a prediction interval still refused (PRED-PI-UNSUPPORTED) | 10 |
| ATA-215 | EXT-A7-03, EXT-A7-01, EXT-A7-02 | A1: project B derived from the input (outcome + 100, exact decimals); the production drawings of A and B = exact OLS of each file (rational arithmetic), B - A = 100, same interaction, B's code names B's file only; 17 adverse settings refused with TeachingInputError, 5 valid settings accepted; the Example Finder's classification of 13 neutral / missing / unknown / positive messages. A3 (real MainWindow): Teaching Studio A drawn; real `set_project` A -> B: nothing of A shown or offered, View Code / Save graph forced enabled or A's output put back do nothing, nothing drawn; a held A request delivered after the switch dropped (and its late error); the explicit B drawing recorded in B only, = exact OLS of B = the A1 drawing of B; drawings counted at every module binding | 10 + 9 A3 |

**A3 plan** (`adapter.GUI_2XX`): the 1.7.0 routes (`GUI_2XX_17`) + ATA-215; ATA-214 is A1 only (API-level correction).

**Runtime rule.** Unchanged: `CANDIDATE_INVENTORY_1.4.0-alpha.7` (pin `622b2490…`). No workstream changed the R library
(`r/packages.lock.json` byte-identical to v1.4.0-alpha.7), so the beta.1 runtime is the alpha.7 inventory. **Integrator, at
build time:** `python reference\runtime\build_inventory.py <dist>\StatExplore` must print the pin; if not, review the
difference and add a NEW rule / inventory for beta.1 (never overwrite the alpha.7 file: 0.7.0 archives replay against it).

**Review.** STRICT replay for 0.8.0 archives (exact manifest fields `_M080`). Adapter **0.7.0** archives replay with
`--legacy` (controller digest `e9413b2c…`): the Alpha.7 candidate-source pilot `de1e7c91` (SHA-256 `35789d6b…`) and the
Alpha.7 release frozen pilot `37b6b86a` (SHA-256 `12d14623…`, needs `--worker-sha` / `--worker-tree-sha`). Tests:
`tests/test_x18.py` (pure: versions, contract / case map reproduced and pinned, inventory, inputs = kit fixtures, worker /
GUI-worker declarations, legacy 0.7.0, A3 plan, spec bundle and kit texts, worker copies, runtime rule, the controller's
derived project B, exact OLS and clm score / information; `ATA_CANDIDATE_PORTABLE_DIR` (+ `ATA_CANDIDATE_SRC` reporting
1.4.0-beta.1): both cases CONTRACT_PASS and negative controls per check family, `ATA_X18_GUI=1` the A3 route offscreen;
`ATA_LEGACY70_ZIPS` + `ATA_FIXTURES_ZIP`: 0.7.0 legacy replay). `tests/test_x17.py` still asserts every 1.7.0 part.

Kit build (`launcher/build_kit.py`): `StatExplore-1.4.0-beta.1-ATA-Pilot-Kit`; the spec bundles the 1.8.0 files and inputs.

---

# StatExplore Application Testing Adapter v0.7.0 (ATA-CONTRACT-1.7.0)

**v0.7.0 (2026-12-08, Alpha.7 WS-K).** Candidate: `1.4.0-alpha.7` (`adapter.CANDIDATE_APP_VERSION`; 0.6.0 archives keep
`1.4.0-alpha.6`, 0.5.0 `1.4.0-alpha.5`, 0.4.4 / 0.4.5 `1.4.0-alpha.3`, baseline source mode and older archives
`1.4.0-alpha.2`).

**ATA-CONTRACT-1.7.0** = 1.6.0 unchanged (every 1.3 / 1.4.x / 1.5.0 / 1.6.0 file, row and tolerance byte-identical, same
scoring) + `reference/contracts/ATA_Contract_v1_7_0.csv` (41 A1 checks, `controller/x17.py`) +
`reference/contracts/ATA_Contract_v1_7_0_gui.csv` (19 A3 checks, `controller/x17gui.py`), case map
`reference/x17/X17_Case_Map.csv` (inputs named relative to `reference/`: the pinned 1.5.0 lm fixture and
`reference/x17/fixtures/ATA-108_alpha3_result.json`, a byte copy of `cases/ATA-108/raw/result.json` of the accepted alpha.3
pilot archive `bdf75a9c`), built by `reference/contracts/build_contract_x17.py`. Manifest: `contract_x17_sha256`,
`contract_x17_gui_sha256`, `x17_case_map_sha256`.

| Case | Correction | What | Checks |
|---|---|---|---:|
| ATA-210 | EXT-A6-01, decision 8 | A1: a project holding saved / favourite plot records and an lm result saved and reopened: records, result and the payload ids rebuilt from the stored raw specification / result unchanged, ONE fit in the whole case; plot-metadata-only dirty flags and prompt text. A3 (real MainWindow): the Save button CLICKED (`QTest.mouseClick`, Qt's `clicked(bool)`), Ctrl+Shift+S in the active window, Cancel and a blank name, the Favourite button and Ctrl+D, the plot-list prompt, project saved, a NEW window opens it, both plots reopened with Enter; model fits and prediction grids counted at every module binding (none after the save); raw payload parity with A1; privacy of the saved records | 8 + 19 A3 |
| ATA-211 | EXT-A3-03 | the GENUINE archived ATA-108 robust result (no covariance): readable, band WITHHELD (`BAND-UNVERIFIED-NO-COVARIANCE`), the line drawn from the stored values, tables unchanged; the reviewer's lower bound 1048.38621272 and four other impossible edits refused (verification problem + PayloadError), each edited input checked to be the genuine grid with exactly that edit; a consistent forgery is never drawn | 12 |
| ATA-212 | EXT-A4-21 | a rows plan over the 40 lm-fixture rows: the returned manifest verified independently (complete roster, exact integers, legal non-empty folds); the helper and verifiers accept it; the 8 adverse controls (extra / missing / empty (train, test) / illegal parts; fold 0.9, fold False, row id 1.9, missing row id) refused with their check ids; each adverse input = the valid plan with exactly the declared edit | 14 |
| ATA-213 | EXT-A3-03 (positive) | a fresh lm_robust HC3 fit: stored covariance = the exact HC3 sandwich of the fixture (rational arithmetic), band verified and drawn, every grid point = exact OLS +- X15:lm.qt x exact HC3 SE (rel 1e-9), an edited bound refused | 7 |

**A3 plan** (`adapter.GUI_2XX`): the 1.6.0 routes + ATA-210; ATA-206 and ATA-211 ... ATA-213 are A1 only (no page route:
API-level corrections). Offscreen runs are not real-display runs.

**Runtime rule.** `CANDIDATE_INVENTORY_1.4.0-alpha.7` (`controller/runtime.py`). No R package was added in alpha.7: the
build source `r/library` holds every rlib file of the alpha.6 inventory byte-identical (only help / doc / html files the
build excludes are extra) and the package set is the same (historical lock + the same 13 approved additions; the alpha.6
additions list and pin are reused). `reference/runtime/Candidate_Runtime_Inventory_1.4.0-alpha.7.json` is therefore the
alpha.6 inventory with candidate `1.4.0-alpha.7` (pin `INVENTORY_PIN`). **Integrator, at build time:** run
`python reference\runtime\build_inventory.py <dist>\StatExplore` and compare the printed SHA-256 with `INVENTORY_PIN`; if
it differs, review, commit the regenerated file and the new pin (new controller digest; rerun `tests/test_x17.py`). The
alpha.6 rule (`CANDIDATE_INVENTORY_1.4.0-alpha.6`, inventory and pin unchanged) stays for the legacy replay of 0.6.0
archives; the reviewer accepts only the alpha.7 rule (or the accepted Alpha.2 rule) for current archives.

**Review.** STRICT replay for 0.7.0 archives (exact manifest fields `_M070`). Adapter **0.6.0** archives replay with
`--legacy` (controller digest `875d93c6…`): the Alpha.6 candidate-source pilot `64c6782c` (SHA-256 `644afae5…`) and the
Alpha.6 release frozen pilot `aab0aa7b` (SHA-256 `6bcded86…`, needs `--worker-sha` / `--worker-tree-sha`). Tests:
`tests/test_x17.py` (pure: versions, contract / case map reproduced and pinned, inventory, inputs, worker / GUI-worker
declarations, legacy 0.6.0, A3 plan, spec bundle, worker copies, runtime rules, the controller's independent partition and
HC3 arithmetic; `ATA_CANDIDATE_PORTABLE_DIR` (+ `ATA_CANDIDATE_SRC` reporting 1.4.0-alpha.7): every case CONTRACT_PASS
and negative controls per check family, `ATA_X17_GUI=1` the A3 route offscreen; `ATA_LEGACY60_ZIPS` + `ATA_FIXTURES_ZIP`:
0.6.0 legacy replay).

Kit build (`launcher/build_kit.py`): `StatExplore-1.4.0-alpha.7-ATA-Pilot-Kit`; the spec bundles the 1.7.0 files, both
inventories and the ATA-108 input.

---

# StatExplore Application Testing Adapter v0.6.0 (ATA-CONTRACT-1.6.0)

**v0.6.0 (2026-12-07, Alpha.6 WS-F, EXT-A5-07).** Candidate: `1.4.0-alpha.6` (`adapter.CANDIDATE_APP_VERSION`; 0.5.0
archives keep `1.4.0-alpha.5`, 0.4.4 / 0.4.5 `1.4.0-alpha.3`, baseline source mode and older archives `1.4.0-alpha.2`).

**Why.** Adapter 0.5.0 accepted exactly one R runtime, the files of the accepted Alpha.2 portable (144 packages,
`reference/Accepted_R_Package_Lock.json`). The Alpha.5 candidate bundles 157 packages (the 144, byte-identical, + 13 for
flexplot 0.27.0), so every case was BLOCKED before it started.

**Candidate runtime rule** (`controller/runtime.py`, `--candidate-runtime`, run manifest `runtime_rule`):

| Rule | Used for | What is verified |
|---|---|---|
| `ACCEPTED_ALPHA2_PORTABLE` | default; every archive before 0.6.0 | unchanged (`adapter.verify_runtime`): every R / rlib file equals the accepted Alpha.2 portable; packages vs the historical lock |
| `CANDIDATE_INVENTORY_1.4.0-alpha.6` | `--candidate-runtime` (candidate source and frozen QA runs) | the pinned inventory `reference/runtime/Candidate_Runtime_Inventory_1.4.0-alpha.6.json` (8844 files: SHA-256 of every R / rlib file; per package version, folder and tree fingerprint; R version; Rscript; candidate lock) and, independently of it: Rscript and every Alpha.2 R / baseline-package file byte-identical to the pinned Alpha.2 portable ZIP; every other file inside an approved addition's folder (`reference/runtime/Approved_R_Package_Additions_1.4.0-alpha.6.csv`, 13 packages with exact versions, pinned) or the candidate lock; disk == inventory (no extra, no missing file); package identity read from each DESCRIPTION = historical lock + approved additions; the candidate `rlib/packages.lock.json` = the same set |

Trust pins are code constants (part of the controller digest): `BASELINE_LOCK_PIN` (the historical lock, unchanged since
Alpha.2, now pinned explicitly), `ADDITIONS_PIN`, `INVENTORY_PIN`. Every historical reference lock and Alpha.2 anchor is
unchanged. Per case, R / package versions are checked against the RUN's rule (`adapter.run_pins`): historical lock, or
historical lock + approved additions. The reviewer validates the rule fields (`review._check_runtime_fields`) and the exact
0.6.0 manifest fields. Preflight: `python controller\runtime.py <Alpha.2 portable ZIP> <candidate StatExplore folder>`.
New inventory for a build with another runtime: `python reference\runtime\build_inventory.py <StatExplore folder>` (refuses
anything that is not historical lock + approved additions), then a reviewed commit of the file and its new
`INVENTORY_PIN` (new controller digest). An unapproved package needs an owner decision and a new additions list (new pin).

**ATA-CONTRACT-1.6.0** = 1.5.0 unchanged (every 1.3 / 1.4.x / 1.5.0 file, row and tolerance byte-identical, same scoring)
+ `reference/contracts/ATA_Contract_v1_6_0.csv` (41 checks, `controller/x16.py`) + `reference/contracts/ATA_Contract_v1_6_0_gui.csv`
(69 A3 checks, `controller/x16gui.py`), case map `reference/x16/X16_Case_Map.csv` (the pinned 1.5.0 fixtures); built by
`reference/contracts/build_contract_x16.py`. Manifest: `contract_x16_sha256`, `contract_x16_gui_sha256`, `x16_case_map_sha256`.

| Case | What | Checks |
|---|---|---:|
| ATA-207 | flexplot 0.27.0 raw routes (histogram, means, box; codes sharing a label) drawn by the bundled flexplot: right-closed counts on its own bin edges, every raw point, median / quartiles type 7 in exact arithmetic, data file identity, PNG | 16 |
| ATA-208 | flexplot scatter with its lm line and 95% band vs exact OLS (X15:lm.qt); flexplot REFUSED by `engines.resolve` for every fitted payload of a stored lm with the class reason (ggplot2 accepted: control); another flexplot version refused | 13 |
| ATA-209 | `core.binding` under the corrected EXT-A4-07 rule: missing / absent / empty script fingerprint -> unverifiable, changed script / fingerprint -> mismatch, incomplete binding -> unverifiable, Studio refusal, the result still loads | 12 |

ATA-209 fails until the corrected `core.binding` (workstream A) is merged: that is the defect it detects (with that
change it passes; checked on a tree carrying it).

**A3 (real pages) for the C + D cases** (`--gui`; `adapter.GUI_2XX`): ATA-201 (Screening page: four adjustment runs from the
page form; ids, n, p, adjusted p, exact p.adjust, what the table DISPLAYS within half a unit of the last digit, parity with
A1), ATA-202 (Guided Assistant: the 8 paths clicked into the question boxes; headings, cards, Open targets, parity), ATA-203
(Studio raw means / histogram, ggplot2 + base R: the page's own drawings vs the independent values), ATA-204 (lm fitted on
the Analysis Builder page, band drawn in the Studio result mode vs exact OLS), ATA-205 / ATA-209 (the Studio refuses a result
whose plot data are bound to other rows / that has no script fingerprint; untampered control drawn), ATA-207 / ATA-208 (the
ATA-207 / -208 checks on the page's drawings; for every fitted panel the page offers flexplot DISABLED with the class
reason). **Not GUI-scored:** ATA-206 (Automated Model Discovery: A1 only), the export dialog and consent prompt of ATA-203
(A1 scores the export API), the other-version flexplot refusal of ATA-208 (no page route: only the installed version is
queried), the assistant's Open-button navigation, and zoom / pan / tooltips (REQ-09). GUI drawings are at the 110 dpi
preview (4 x 3 in -> 440 x 330 px). Offscreen runs are not real-display runs.

**Review.** STRICT replay for 0.6.0 archives (exact manifest fields incl. the runtime rule). The Alpha.5 archive of adapter
**0.5.0** (`eddbae60`, SHA-256 `74ebb7b5…`) replays with `--legacy` (controller digest `defb444d…`, its 30 cases, no A3 for
2xx, historical lock). Tests: `tests/test_x16.py` (pure: versions, contract / case map reproduced, legacy pin, A3 plan, spec
bundle, trust files, synthetic-runtime negative controls; `ATA_CANDIDATE_PORTABLE_DIR` + `ATA_PORTABLE_ZIP` + `ATA_PORTABLE_DIR`:
real runtime; `ATA_CANDIDATE_PORTABLE_DIR`: ATA-207..209 evidence and negative controls, killed worker; `ATA_EVIDENCE_ZIP` (a
0.6.0 pilot with --gui): strict replay, runtime-field tampering, A3 negative controls; `ATA_LEGACY50_ZIPS`: 0.5.0 legacy replay).

Commands (Windows, from `qa\ata_adapter`; `<in>` = the three Alpha.2 archives, `<cand>` = an extracted candidate portable):

```
rem candidate-source pilot (A1 + A3 offscreen, real R, candidate runtime)
python -X utf8 controller\adapter.py --source <in>\statexplore-1.4.0-alpha.2-source.zip --portable <in>\StatExplore-1.4.0-alpha.2-portable.zip ^
  --fixtures <in>\StatExplore_Permanent_Fixtures_v0.16.0.zip --rscript <cand>\R\bin\x64\Rscript.exe --rlib <cand>\rlib ^
  --out <out> --candidate-src <tree>\src --candidate-runtime --gui --gui-offscreen
rem frozen QA pilot (the QA build IS the candidate portable; QA_BUILD_SHA256SUMS.txt from launcher\build_kit.py)
python -X utf8 controller\adapter.py ... --rscript <cand>\R\bin\x64\Rscript.exe --rlib <cand>\rlib --out <out> ^
  --worker-exe <cand>\StatExplore.exe --worker-sha <SHA-256 of the exe> --worker-tree QA_BUILD_SHA256SUMS.txt --candidate-runtime --gui
rem review (exit 2 consistent, 3 inconsistent, 1 rejected)
python -X utf8 controller\review.py <ATA_Pilot_*.zip> <in>\StatExplore_Permanent_Fixtures_v0.16.0.zip [--worker-sha S --worker-tree-sha T]
rem owner kit (frozen controller + launcher; runs --candidate-runtime --gui)
python launcher\build_kit.py --qa-dir <dist\StatExplore> --out <kitout>
```

---

# StatExplore Application Testing Adapter v0.5.0 (ATA-CONTRACT-1.5.0)

**v0.5.0 (2026-12-03, Alpha.5 WS-E).** Candidate: the Alpha.5 application (`adapter.CANDIDATE_RULE`: a 0.5.0 candidate-source
or frozen QA run must report `1.4.0-alpha.5`; 0.4.4 / 0.4.5 archives keep `1.4.0-alpha.3`, baseline source mode and older
archives `1.4.0-alpha.2`). **ATA-CONTRACT-1.5.0** = ATA-CONTRACT-1.4.3 unchanged (every 1.3 / 1.4.x file, row and
tolerance byte-identical, same scoring code) + six A1 cases for the Milestone C + D workflows on committed SYNTHETIC
fixtures (`reference/x15/fixtures`, generated by `reference/x15/make_fixtures.py`, SHA-256 pinned in
`reference/x15/X15_Case_Map.csv` and in the worker), scored by `controller/x15.py` against 95 predeclared checks
(`reference/contracts/ATA_Contract_v1_5_0.csv`, `build_contract_x15.py`) and 66 dual-leg references
(`reference/x15/ATA_X15_expected.csv`, `build_x15.py <Rscript> <rlib>`: R and Python/SciPy/statsmodels/exact
arithmetic must agree before anything is written):

| Case | Workflow | Checks |
|---|---|---:|
| ATA-201 | Screening family (x1..x3 Pearson with per-test missing values, g Welch, const refused) under BH / BY / Holm / Bonferroni: hypothesis and family ids, m, n, raw and adjusted p, exact p.adjust of the app's own p, duplicate row / record / transfer refused | 33 |
| ATA-202 | Guided Assistant c07-2: 8 answer paths (survey paired / one-sample refused, ordinal paired -> sign test), 614 leaves without eligibility problems | 12 |
| ATA-203 | Studio raw payloads (codes sharing a label; histogram edges) drawn by ggplot2 and base R, drawn tuples vs independent values, export manifest SHA-256 / verification / PNG size, consent refusal | 18 |
| ATA-204 | Studio fitted line and band of a stored lm vs exact OLS, drawn by ggplot2 and base R | 9 |
| ATA-205 | core.binding verdicts: verified, mismatch (plot rows, binding, changed data), unverifiable (identity schema 3), Studio refusal | 8 |
| ATA-206 | AMD Poisson search with BY families: family ids / sizes, exact BY, 9 LR statistics vs R glm and statsmodels | 15 |

A3 (`--gui`) is not planned for the 2xx cases (`adapter.gui_planned`). Run manifest: `contract = ATA-CONTRACT-1.5.0` and
`contract_x15_sha256`, `x15_expected_sha256`, `x15_case_map_sha256`. Reviewer: STRICT replay for 0.5.0 archives (the 2xx
fixtures are checked against the committed files); the Alpha.3 release archives of adapter **0.4.5** (`bdf75a9c`,
`bc7846b6`, `db2338b7`) replay with `--legacy` (controller digest `10a85915…`). Owner kit spec bundles every 1.5.0 file.
Tests: `tests/test_x15.py` (pure part always; evidence part with `ATA_PORTABLE_DIR`: every case CONTRACT_PASS and a
negative control per check family; `ATA_LEGACY45_ZIPS` for the legacy replay). Interfaces and limitations:
[docs/v1.4.0-alpha.5/TESTING_INTERFACES.md](../../docs/v1.4.0-alpha.5/TESTING_INTERFACES.md).

---

# StatExplore Application Testing Adapter v0.4.5 (ATA-CONTRACT-1.4.3)

**v0.4.5 (2026-12-02, ALPHA3-AUD22-06).** Contract, scoring and application-version rule unchanged. The run-time check
that every bundled R / rlib file of the program under test equals the accepted alpha.2 portable
(`adapter.verify_runtime`) now lets a QA build **omit** `R/unins000.dat` and `R/unins000.exe` (`OPTIONAL_RUNTIME`): the R
installer's uninstall log and uninstaller, not runtime files; the log records the installing user and computer, so the
Alpha.3 build no longer bundles them. If present they must still be byte-identical; any other missing, extra or
different file is refused as before. Adapter **0.4.4** archives (`d14188da`, `2d949e28`, `be85cc1b`) replay with
`--legacy` (controller digest `eac9f448…`). Tests: `tests/test_x144.py` (`OptionalRuntime145`, `test_legacy_044_is_declared`).

---

# StatExplore Application Testing Adapter v0.4.4 (ATA-CONTRACT-1.4.3)

**v0.4.4 (2026-12-02, Alpha.3 W1.10 qualification).** The contract is unchanged (ATA-CONTRACT-1.4.3: same files, same
rows, same tolerances). Only the application version a case must report changed: adapters up to 0.4.3 required the
accepted baseline string `1.4.0-alpha.2` in every mode, so the Alpha.3 candidate (`1.4.0-alpha.3`) could not be run.
0.4.4 (`adapter.expected_app_version`, read from the run manifest next to the case folder): baseline source mode
(`SOURCE_REAL_R_PILOT_NOT_PORTABLE`, the pinned alpha.2 source) -> `1.4.0-alpha.2`; candidate source
(`--candidate-src`) and frozen QA (`--worker-exe`) -> `1.4.0-alpha.3`; archives of earlier adapters are judged by their
own rule (`1.4.0-alpha.2`). Identity itself stays pinned by the worker executable SHA-256 and QA build manifest (frozen)
or the candidate tree digest (source). Adapter **0.4.3** archives (`01b442ae`) replay with `--legacy` (pinned SHA-256,
controller digest `058502b5…`). The owner kit (`launcher/`) is rebuilt as `StatExplore-1.4.0-alpha.3-ATA-Pilot-Kit`: its
QA program is the Alpha.3 candidate portable itself (the `--ata-pilot` / `--ata-gui` seams are part of the application).
Tests: `tests/test_x144.py`.

---

# StatExplore Application Testing Adapter v0.4.3 (ATA-CONTRACT-1.4.3)

**v0.4.3 (2026-12-02, integrator decision on ATA-X14-F04).** The approved GLM method is native R `glm()` with the declared
control (`epsilon = 1e-11, maxit = 200`, the PF009 control; the application is not changed). **ATA-CONTRACT-1.4.3** = 1.3 +
1.4 + 1.4.1 unchanged + `reference/contracts/ATA_Contract_v1_4_3.csv` in place of the 1.4.2 GLM file (which stays
byte-identical for the replay of 0.4.2 archives): the same 147 ATA-110 / ATA-111 keys, oracle `X143:` =
`reference/x14/ATA_X143_glm_expected.csv`. Tolerance of the keys the stopping point moves (SE, z / t, p, log10 p, CI, ratio
CI, covariance) DERIVED from the declared criterion: `reference/x14/derive_x143_glm_tolerance.R` (accepted R 4.6.2, the
exact datasets; 7 plausible starts + one extra iteration, reduced models too) → `x143_glm_declared_spread.csv` /
`derive_x143_output.txt` → `build_x143.py`: class `GLM_DECL` = relative 10 x the measured spread to the score root, only
where that is wider than the 1.4.2 tolerance (30 keys); every other key keeps its 1.4.2 class. `x143_tolerance_vs_pf009.csv`
compares with the PF009 archive tolerances. Adapter **0.4.2** archives (`053776d7`) replay with `--legacy` (digest `84982571…`).

---

# StatExplore Application Testing Adapter v0.4.2 (ATA-CONTRACT-1.4.2)

**v0.4.2 (2026-12-02, ALPHA3-AUD21 corrections).**
- **ATA-CONTRACT-1.4.2** = 1.4.1 unchanged + `reference/contracts/ATA_Contract_v1_4_2.csv` (`build_contract_x142.py`, 147
  additive checks): every dual-leg reference key of ATA-110 (Poisson with exposure) and ATA-111 (Gamma) — coefficients,
  ratios, covariance, fit, the nested interaction test — in addition to the PF009 archive keys, oracle `X142:` =
  `reference/x14/ATA_X142_glm_expected.csv` (`build_x142.py`: values verbatim from the frozen 1.4 reference). GLM p-values
  get class `GLM14_P` (`classes_x14.klass_142`): relative 1e-7 x max(1, 2 |ln p_ref|), **no absolute floor** (the 1.4
  class GLM14 gave them 1e-9; the 1.4 file and `klass` are unchanged). Manifest: `contract_x142_sha256`, `x142_expected_sha256`.
- **Reviewer** (AUD21-03): every per-case claimed check file (`contract_checks.json`, `gui_checks.json`,
  `gui_path_checks.json`) must equal the recomputation (removed from the extraction before it, so an absent recomputation
  cannot pass); a difference makes the replay INCONSISTENT. Applied to `--legacy` replays as well.
- Adapter **0.4.1** archives (`2778eeeb`, the auditor's `238cf614`) are replayed with `--legacy` (pinned SHA-256, digest
  `a8c3f4fb…`, the 0.4.1 manifest fields, scored by the 1.4 + 1.4.1 rows via `x14.revision`).

---

# StatExplore Application Testing Adapter v0.4.1 (ATA-CONTRACT-1.4.1)

**v0.4.1 (2026-12-02, after the ATA-X14 application corrections).** Two changes, both versioned:
- **ATA-CONTRACT-1.4.1** = 1.4 unchanged (all 1.3 and 1.4 files byte-identical) + `reference/contracts/ATA_Contract_v1_4_1.csv`
  (`build_contract_x141.py`, 53 additive checks, own digest `contract_x141_sha256` in every run manifest): the typed
  records of ATA-108 (lm_robust HC3: coefficients, SE, t, df, p, log10 p, CI, covariance, fit) and ATA-109 (bootstrap:
  estimate, percentile / basic / BCa intervals, BCa parameters, protocol) against the frozen dual-leg 1.4 reference
  values, and the ATA-102 emmeans note ("NOTE: Results may be misleading due to involvement in interactions") stored
  with and displayed under each main-effect marginal-means table (new surfaces `typed` with a dotted table path,
  `table_notes`; policy `contains_text`).
- **Windows error mode at controller start** (`adapter.suppress_error_dialogs`, `SetErrorMode(0x8003)` with a declared
  ctypes signature, inherited by every worker): a worker that cannot start fails at once (`OSError`, WinError 216)
  instead of blocking `CreateProcess` in the modal "Unsupported 16-Bit Application" box (test_w0d03 hung under 0.4.0).

Review modes: STRICT replay is for adapter 0.4.1 archives. Adapter **0.4.0** archives (ATA-CONTRACT-1.4: `840d64bd`,
`6d59570a`) are replayed with `--legacy` (pinned archive SHA-256, pinned 0.4.0 controller digest `6aadfc7b…`, the 0.4.0
run-manifest fields, scored by the 1.4 rows only via `x14.revision`); 0.3.3 archives as before.

---

# StatExplore Application Testing Adapter v0.4.0 (ATA-CONTRACT-1.4)

**v0.4.0 (2026-12-02, Alpha.3 W1 expansion, branch `a3/ata`).** Additive contract revision **ATA-CONTRACT-1.4** =
ATA-CONTRACT-1.3 unchanged (ATA-001…008, ATA-R01, `reference/contracts/ATA_Contract_v1.csv`, SUP-1, PF034C, anchors,
rosters: byte-identical, scored by the unchanged `controller/contract.py`, records still labelled 1.3) + 14 new cases
and one refusal for the W1 methods (`controller/x14.py`, `reference/contracts/ATA_Contract_v1_4.csv`, `reference/x14/`):

| Case | W1 group | Configuration | Oracle |
|---|---|---|---|
| ATA-101 | W1.02 C06 | Welch one-way ANOVA + pairwise Welch (Holm) | R `oneway.test` / `t.test`; SciPy |
| ATA-102 | W1.02 C07 + B-01 | factorial Type II, unbalanced; residual normality | R nested `lm`; statsmodels `anova_lm(typ=2)` |
| ATA-103 | W1.02 C12 | hierarchical regression | R `lm` / `anova`; statsmodels |
| ATA-104 | W1.03 C21 | exact binomial | R `binom.test`; SciPy `binomtest` |
| ATA-105 | W1.03 C32 + W1.06 | Mann–Whitney exact; rank effects, intervals declared unavailable | PF002 (archived); R; SciPy |
| ATA-106 | W1.03 C33 | Kruskal–Wallis, ε² = (H − k + 1)/(n − k) | R `kruskal.test`; SciPy |
| ATA-107 | W1.03 C38 | TOST Welch (PF005 `welch_equiv`) | PF005 (archived); R; SciPy |
| ATA-108 | W1.04 C13 + W1.08 B-07 | OLS HC3 + stored fitted-line band | R own HC3; statsmodels HC3 |
| ATA-109 | W1.04 C14 | paired bootstrap, B = 2000, seed 20261202 | R under the declared protocol; independent Python reimplementation of R's MT19937 / rejection sampling (draws equal to 8.9e-16) |
| ATA-110 | W1.05 C43 + B-01 | Poisson with exposure offset | PF009 `poisson` (archived); R `glm`; statsmodels |
| ATA-111 | W1.05 C46 | Gamma log link | PF009 `gamma` (archived); R `glm`; statsmodels |
| ATA-112 | W1.06 C02 + W1.08 B-05 | Student t, d / g exact noncentral-t CIs; report key facts | R; SciPy `nct` |
| ATA-113 | W1.06 C05 | one-way η², ω² (ω² CI declared unavailable; η² CI not checked: AUD10-06 open) | R / SciPy sums of squares |
| ATA-114 | W1.07 B-02 | power solver, PF007 `two_t` (Research Design page) | PF007 (archived); R `power.t.test(strict = TRUE)`; SciPy `nct` |
| ATA-R02 | refusal | TOST with lower > upper margin (PF005 `bad_margin`) | refused by `framework.validate` before R, no side effects |

Rebuild the frozen 1.4 references (both legs, all keys must agree within their class before anything is written):
`python reference/x14/build_x14.py <fixtures.zip> <Rscript.exe> <rlib>`, then `python reference/contracts/build_contract_x14.py`.
The new cases need the Alpha.3 application: run source mode with `--candidate-src <alpha.3 src>` (frozen QA mode for
them needs an Alpha.3 QA build with the updated seam, not done in this step). Every run manifest records the 1.3 and
1.4 file digests (`contract_sha256`, `sup1_sha256`, `contract_x14_sha256`, `x14_expected_sha256`, `x14_rosters_sha256`,
`x14_draws_sha256`, `x14_case_map_sha256`).

Review modes: STRICT replay is for adapter 0.4.0 archives. Archives of adapter **0.3.3** (the accepted W0 evidence)
are replayed with `--legacy` (pinned archive SHA-256 + pinned 0.3.3 controller digest); their outcome is identical to
the 0.3.3 reviewer's (demonstrated in `docs/w1/ATA_EXPANSION_REPORT.md`). Plan and evidence:
[ATA_EXPANSION_PLAN.md](../../docs/w1/ATA_EXPANSION_PLAN.md), [ATA_EXPANSION_REPORT.md](../../docs/w1/ATA_EXPANSION_REPORT.md).

---

# StatExplore Application Testing Adapter v0.2.1

**v0.2.1 status (2026-11-29, developer pilot).** First real execution done: source A1 and frozen QA A1 runs on the
accepted 1.4.0-alpha.2 baseline give ATA-001…007 `ANCHORS_PASS` (25 / 25 frozen anchors) and ATA-008 `BLOCKED`
(original PF034C fixed-scale reference not comparable; proposed default-scale revision PF034C-R1 reported separately,
not adopted). Evidence, findings and every failed run: [docs/ata-pilot-v0.2.1](../../docs/ata-pilot-v0.2.1/ATA_PILOT_REPORT.md).
Changes from v0.2.0 are listed there (§4). Frozen QA mode now also needs `--worker-tree QA_BUILD_SHA256SUMS.txt`
(trusted manifest of every QA build file except `R/`, `rlib/`), and review needs `--worker-tree-sha`. The owner kit
(`launcher/`, built by `launcher/build_kit.py`) runs frozen QA mode with a self-contained controller. Still **not**
adapter acceptance and not a release acceptance certificate. The text below is the v0.2.0 description as received
(its status table predates the first execution).

---

## v0.2.0 description (as received)

**Accepted baseline:** 1.4.0-alpha.2, commit 1e6b38869cb3. Milestone 0 closed by explicit owner acceptance on 2026-11-29. This package does not change the accepted application. **Not a release acceptance certificate.** Production feature implementation remains gated by independently verified application pilot acceptance.

## What is implemented

- Eight fixed execution-only recipes using the accepted application's import, filter/derive, Analysis Builder, mixed and survey code, actual `RSession` and persistent `RWorker`. Each worker receives a case ID, a pinned synthetic input, and output/R runtime paths; no reference values or tolerances are passed. The separation is architectural, not an operating-system security sandbox. No analysis output is fabricated when R is missing.
- Source-level controller, source and permanent-fixture archive hash gates, exact bundled R/runtime library file verification, fresh isolated worker process for each case, time limit, raw production result JSON, native R response, executed R code, prepared CSV, analysis provenance, original application messages, R capture of analysis-frame membership and available native fit row IDs, artifacts and checksums.
- Independent semantic-table extractor and archived 25 frozen anchor comparisons (seven cases); log10 p for the first three cases is derived from reported positive raw p, not a separate application-reported field. Exact sample identity is compared with the previous independent roster (4,196 rows across eight cases).
- Independent Python/SciPy draft supplemental comparisons for selected degrees of freedom, confidence intervals, point effect sizes, counts; and a separate draft default-scale Gaussian independence GEE mathematical oracle (OLS mean, cluster sandwich, naive covariance/QIC conditional on actual scale). Does not replace the 30 existing PF034C fixed-scale keys. Draft GEE mismatches require review, not silent tolerance relaxation.
- Controller replay of raw returned evidence without executing returned scripts, exact manifest and planned case inventory; semantic comparator unit tests. Fresh source and frozen QA modes distinct. Neither is a completed acceptance gate until independently reviewed.
- Proposed minimal opt-in frozen executable entry point (`developer/entrypoint.patch` plus worker module). Existing alpha.2 `--acceptance` is a fixed inventory; it cannot execute arbitrary adapter pilot cases. The original executable is not patched. A separately labeled QA build and verified provenance are required for frozen mode.

## Pilot status

| Case | Pilot | Archived anchors | Current execution status |
|---|---|---:|---|
| (v0.2.0 status, superseded: see the v0.2.1 status above) | | | |
| ATA-001 | Welch t-test, Control minus Simulation | 3 | Source setup/code generation checked; real R not run |
| ATA-002 | Paired Post minus Pre | 3 | Same |
| ATA-003 | Classical one-way ANOVA | 3 | Same |
| ATA-004 | Pearson correlation | 4 | Same |
| ATA-005 | Binary logistic, Event=1, Stress and age10 | 3 | Same |
| ATA-006 | Gaussian nlme ML random intercept | 6 | Same |
| ATA-007 | Complex survey mean, PSU/strata/weights | 3 | Same |
| ATA-008 | Gaussian GEE independence | 30 dynamic | Source setup checked; original fixed-scale reference BLOCKED; default-scale supplementary proposal pending actual fit and review |

The source inspection and compilation are not R model execution, not Windows acceptance, and not GUI testing. Actual recorded fit identity can still fail (e.g., a package exposes a different row-name representation); investigate and document the native identity mapping, do not substitute expected rosters or inferred row counts. The source path can select nlme via the existing API and uses a production finite recode for `age10=(Age-50)/10` on the canonical integer-age domain; these do not establish GUI reachability. More effect-size CI, post-hoc, warning, prediction, native covariance and full contract checks remain pending. The supplemental tolerances are provisional and explicitly separate from accepted PF keys. No prior reference bytes changed.

## How to run (developer first; owner need not install Python)

On Windows, use a preconfigured Python environment with accepted app dependencies (Python 3.11+, pandas, NumPy, SciPy, remaining dependencies as applicable). Use a fresh extraction of the accepted portable archive with its R and rlib directories unchanged. Do not install/download R packages. Run offline if practical. From this package:

```
python controller/adapter.py --source "PATH\statexplore-1.4.0-alpha.2-source.zip" --portable "PATH\StatExplore-1.4.0-alpha.2-portable.zip" --fixtures "PATH\StatExplore_Permanent_Fixtures_v0.16.0.zip" --rscript "PATH\StatExplore\R\bin\x64\Rscript.exe" --rlib "PATH\StatExplore\rlib" --out results
```

`Run_Source_Pilot.cmd` is an optional interactive source-run launcher for a machine with preinstalled Python dependencies. It does not install dependencies and is not a frozen application acceptance run. The source archive and fixture ZIP filenames can have browser-added suffixes; exact hashes are checked. The command deliberately returns nonzero (2) even if all archived anchors match because full pilot gates remain outstanding. Upload/retain the new `ATA_Pilot_*.zip` including failures; on preflight error retain console text. No fallback to older runs.

For frozen QA, follow `developer/DEVELOPER_HANDOFF.md` and add `--worker-exe PATH\StatExplore.exe --worker-sha VERIFIED_NEW_QA_EXE_SHA256 --worker-tree QA_BUILD_SHA256SUMS.txt` (v0.2.1). Keep source and original portable archive pins as baseline anchors. New QA executable identity and source-to-build provenance must be reviewed separately; a supplied executable hash alone does not prove equivalence. Worker and controller should run in separate processes. The standard source mode uses the supplied accepted R libraries; real installed/portable execution is separate.

Independent review (same trusted controller, not code from returned ZIP):

```
python controller/review.py results/ATA_Pilot_....zip PATH/StatExplore_Permanent_Fixtures_v0.16.0.zip
```

**Review modes (v0.3.3, W0 closure).** These are the modes:

- Default `STRICT_REPLAY`: for archives of this adapter. It needs the archive's controller digest and a valid process record file in every case (AUD-ATA4-01, below).
- `--legacy` (`LEGACY_STRICT_REPLAY`): historical replay under the identical contract. Exact equality is still required. Adapter 0.3.1 archives (QA-ATA.3) have no process records (only a kill is known). Adapter 0.3.2 archives (QA-ATA.4) are accepted only with the pinned 0.3.2 controller digest, and their process records are validated by the 0.3.3 rules. A legacy replay is never evidence for the current candidate. Since the labels are self-declared, `--legacy` accepts only the four historical archives it exists for, pinned by SHA-256 in `review.py` (`LEGACY_ARCHIVES`: the QA-ATA.3 dry run and SR04 run, the QA-ATA.4 final dry run and forced-termination run); any other archive needs a fresh current run (AUD-W0D-08). `--rescore` output never says "All cases pass": it reports a diagnostic recomputation only.
- `--rescore` (`DIAGNOSTIC_RESCORE`, exit 4): never a strict consistency claim.

Exit codes are 2 (claims match the recomputation), 3 (claims differ), 1 (rejected) and 64 (usage). The final `REVIEW:` line says whether all cases passed. Scoring arithmetic is ATA-ARITH-1 (explicit left-to-right double summation), so the verdict is identical under Python 3.11 and 3.13.

**Process records (AUD-ATA4-01, v0.3.3).** Each case's `process.json` must be a JSON object. It may hold only `worker` and `gui` records. The `worker` record is mandatory. A `gui` record exists only where the GUI was planned (not the refusal case, not a run without `--gui`). It is mandatory once the A1 evaluation completed, and must be absent when it did not (the controller starts the GUI only after it). Each record has exactly `exit_code`, `killed` and `reason`: a killed worker has `exit_code` null and a non-empty reason, and an exited worker has an integer `exit_code` (a boolean is not an exit code) and `reason` null. The `killed` flag must agree with the status file. A null, missing, malformed or contradictory record is `EVIDENCE_INVALID` (never a pass, and distinct from a worker that really failed). QA-ATA.4's reviewer treated a JSON-null record like an absent legacy record.

**What a replay can and cannot detect.** Numbers, verdicts, identities, inventories and the manifest are recomputed or checked against trusted references. However, the controller digest and the per-case process records (exit code, kill) are labels written by the controller, not cryptographic attestations. An archive whose labels are rewritten consistently can pass: for example, a 0.3.1 archive relabelled with the public digest and fabricated process records, or a nonzero exit rewritten to 0 together with its status file (FABLE-W0C-12). Only one-sided or inconsistent edits are detected. The trust anchors are the hashes published outside the archive and the chain of custody of the returned ZIP.

Add the independently verified `--worker-sha` and `--worker-tree-sha` (SHA-256 of the trusted `QA_BUILD_SHA256SUMS.txt`) for frozen QA mode (v0.2.1). Recomputes from raw evidence, does not execute returned R scripts. A successful source/QA pilot must not be conflated with production release acceptance or the independent permanent fixture runner.

## Actual preparation verification

See `evidence/source_setup.txt`, `evidence/reference_preflight.txt`, `evidence/unit_tests.txt` of the v0.2.0 package (kept in the v0.2.1 Evidence ZIP, not in this repository). Eight actual alpha.2 imports, parameter validations and builder code generations completed. Original 55 selected archived reference links checked against the pinned PF archive; 25 have frozen values, 30 dynamic. 15 controller unit tests passed; mocks are used for extraction and comparator negative controls only, never counted as application fits. No R executable available on this host. Windows and PyInstaller execution untested. The remaining planned 22 negative-control categories are NOT all covered; retain design Acceptance_Test_Plan and finish coverage before pilot acceptance. Source/fixture archives are not duplicated inside this small package.
