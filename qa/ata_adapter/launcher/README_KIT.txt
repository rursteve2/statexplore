StatExplore 1.9.0 (candidate) ATA Pilot Kit  (Application Testing Adapter v0.14.0, ATA-CONTRACT-1.11.0)
========================================================================================================

This kit runs the Application Testing Adapter against the v1.9.0 candidate program itself (it reports version 1.9.0):
the program under test is StatExplore.exe of StatExplore-1.9.0-portable.zip (its --ata-pilot / --ata-pilot-x19 / --ata-pilot-x20 / --ata-pilot-x21 / --ata-gui
test seams are part of the application; normal launch, --selftest and --acceptance are unaffected). It runs 57 cases (the 51 cases of ATA-CONTRACT-1.10.0 + 6):
the 39 cases of ATA-CONTRACT-1.8.0, unchanged (every case, check, tolerance and reference byte-identical): the eight
accepted W0 pilots ATA-001 ... ATA-008 and refusal ATA-R01 (1.3), ATA-101 ... ATA-114 and refusal ATA-R02 (1.4.x),
ATA-201 ... ATA-206 (1.5.0), ATA-207 ... ATA-209 (1.6.0), ATA-210 ... ATA-213 (1.7.0), ATA-214 and ATA-215 (1.8.0) - and
the four v1.5.0 cases of ATA-CONTRACT-1.9.0 (A1, through the program's own code): ATA-216 (Rubin pooling of multiple
imputations: pooled estimates, variances, Barnard-Rubin degrees of freedom, FMI, p values, contrasts, D1 / D2 tests and
the refusal of invalid inputs, against the archived V15-PF06 reference), ATA-217 (the pooled analyses for a mean, a
paired difference, linear, logistic and Poisson-with-exposure regression on five fixed completed datasets, against the
archived native R / mice reference V15-PF07, and four invalid imputation sets withheld or refused), ATA-218 (the
"Your analysis in R" code of six analyses, exported and run in a separate ordinary R process, agrees with the program's
results) and ATA-219 (the adaptive number display: enough digits, p never shown as 0, alpha levels not crossed, exact
values on request, exported text unchanged from v1.4.0) - and the five v1.6.0 cases of ATA-CONTRACT-1.10.0 (A1, through
the program's own code, data-driven, each with a refusal control): ATA-220 reliability (alpha, Feldt interval, item
analysis vs closed forms and native psych), ATA-221 agreement (Cohen kappa and ICC(A,1) with exact route ids vs closed
forms and native irr / psych), ATA-222 principal components (explained variance vs an independent eigensystem),
ATA-223 structured mixed models (crossed LMM; negative-binomial GLMM by adaptive quadrature on GLMMadaptive 0.9-9) and
ATA-224 longitudinal growth (centred quadratic growth vs an analytic oracle), ATA-225 multilevel mediation (level-specific
paths and indirect effects vs an independent oracle), ATA-226 multiple-imputation custom contrasts (pooled record 1.1 vs
native R) and ATA-227 grouped validation partitions of structured model discovery (vs a committed independent partition)
- and the six v1.7.0 CFA / SEM cases of ATA-CONTRACT-1.11.0 (A1, through the program's own code, data-driven, against
the frozen independent oracle references, which never use lavaan): ATA-228 CFA by ML (the implied covariances of a fixed
population model; estimates, standard errors, intervals and fit), ATA-229 CFA by MLR (robust standard errors and the
Yuan-Bentler scaled test), ATA-230 ordinal CFA by WLSMV (thresholds and DWLS estimates; ordinal FIML refused), ATA-231
latent mediation (parallel and serial indirect and total effects), ATA-232 a multigroup invariance step (configural and
metric) and ATA-233 the refusal of a latent interaction (deferred: refused, nothing fitted, R never started).
It is internal qualification evidence, NOT a release acceptance certificate.

Step 0 - BEFORE extracting: check the downloaded ZIPs against the SHA-256 values in the release notes, e.g.
    certutil -hashfile StatExplore-1.9.0-ATA-Pilot-Kit.zip SHA256
    certutil -hashfile StatExplore-1.9.0-portable.zip SHA256
  The kit contains the controller and the expected program hashes, so only this outside check makes them trustworthy.

You need (nothing is installed or downloaded):
  1. This kit, extracted.
  2. The v1.9.0 candidate portable "StatExplore-1.9.0-portable.zip", extracted into the same folder as this kit (the
     folder StatExplore\ next to the kit folder; also found when Windows "Extract All" added an extra folder level) -
     otherwise you are asked to pick StatExplore.exe. Only a StatExplore.exe with the expected SHA-256 is used.
  3. The accepted baseline archives, in this folder, its parent folder or your Downloads folder (found by SHA-256;
     a wrong pick is explained and you can choose again). They are the trust anchors of the accepted W0 cases and of
     the bundled R runtime:
       statexplore-1.4.0-alpha.2-source.zip      b9c24312434938cf11927f6712e19405172381e62d21a92505f51c74bee94d82
       StatExplore-1.4.0-alpha.2-portable.zip    b81784d2571323782aa1a32f5d1920cce49c8d08699f69dfe3e24df6b757380b
       StatExplore_Permanent_Fixtures_v0.16.0.zip 959c42ccf0aa6f5a837a18189d80f79391d6a2a86873e6d073dfdd9659db60f7

R runtime check (adapter 0.14.0, EXT-A5-07; rule CANDIDATE_INVENTORY_1.9.0). The v1.9.0 program bundles 169 R packages: the 144 packages of the accepted
Alpha.2 runtime, byte-identical, plus 25 approved additions (flexplot 0.27.0 and its dependencies since Alpha.6; mice
3.20.0, the multiple-imputation engine, new in v1.5.0; GLMMadaptive 0.9-9, adaptive-quadrature mixed models, new in
v1.6.0, owner decision OWN-160-05; lavaan 0.7-4 with pbivnorm 0.6.0 and quadprog 1.5-8, and semTools 0.5-10, the
CFA / SEM engine, new in v1.7.0, owner decision OWN-170-05; metafor 5.2-1 with metadat 1.6-0, mathjaxr 2.0-0,
pbapply 1.7-5 and digest 0.6.39, the meta-analysis engine, new in v1.8.0, owner decision OWN-180-05; pscl 1.5.9,
the zero-inflated and hurdle count models, new in v1.9.0, owner decision OWN-190-03; v1.8.0 and v1.8.1
bundled 168 R packages, v1.7.0 and v1.7.1 bundled 163 R packages, v1.6.0 ... v1.6.3 bundled 159 R packages). The controller checks
every R and rlib file against the pinned candidate inventory (controller/runtime.py, reference/runtime/), every R and
baseline package file against the Alpha.2 portable above, every package version read from its DESCRIPTION file, and the
program's package lock. Any unapproved extra package or file, a missing or changed file, or another version stops the
run before any case (the R installer's uninstall log R/unins000.* is not bundled and must be absent).

Run: double-click Run_ATA_Pilot.cmd. Takes several minutes. Do not use the mouse / keyboard while the StatExplore
windows open and close by themselves (the GUI part drives the real program pages). It
  - checks the program exe and every program file, the archive pins and every bundled R / rlib file,
  - runs the 57 cases (the 43 cases of ATA-CONTRACT-1.9.0, the 8 of 1.10.0 and the 6 of 1.11.0), each in a fresh
    StatExplore.exe --ata-pilot process (ATA-216 ... ATA-219: --ata-pilot-x19;
    ATA-220 ... ATA-227: --ata-pilot-x20; ATA-228 ... ATA-233: --ata-pilot-x21),
  - runs the 22 W0 / Alpha.3 non-refusal cases and ten C + D cases (ATA-201 ... ATA-205, ATA-207 ... ATA-210, ATA-215) again
    through the real program pages (StatExplore.exe --ata-gui) and checks what is displayed and drawn (your own
    StatExplore settings are not read or changed: the run uses a private settings file); ATA-206 (Automated Model
    Discovery) has no page route yet,
  - replays the returned evidence ZIP with the independent review.
Exit code 2 = run completed (deliberately never "accepted"); 1 = blocked; 3 = the review recomputed a case
differently from the run's own summary. The last line of the review ("REVIEW: ...") says whether all cases
passed, and the launcher repeats it as "PILOT OUTCOME: ..." (green only when every case passed and the review
reproduced every claim). Results: results\ATA_Pilot_*.zip, *.review.txt and launcher_*.log -
return these three files to the developer. The launcher log contains your Windows user and computer name
(as part of folder paths); remove them first if you prefer.

Expected: every case CONTRACT_PASS (refusals REFUSAL_PASS) and every planned A3 run GUI_PASS. Run it with the internet
disconnected if you want to confirm offline operation (and say so when you return the files).
