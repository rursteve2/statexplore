StatExplore 1.4.0 (Beta.3 candidate) ATA Pilot Kit  (Application Testing Adapter v0.9.0, ATA-CONTRACT-1.8.0)
============================================================================================================

This kit runs the Application Testing Adapter against the Beta.3 candidate program itself (it reports version 1.4.0;
its build metadata names the candidate beta.3): the program under test is StatExplore.exe of
StatExplore-1.4.0-portable.zip (its --ata-pilot / --ata-gui test seams are part of the
application; normal launch, --selftest and --acceptance are unaffected). It runs 39 cases: the eight accepted W0 pilots
ATA-001 ... ATA-008 and refusal ATA-R01 (ATA-CONTRACT-1.3), the fourteen Alpha.3 method cases ATA-101 ... ATA-114 and
refusal ATA-R02 (ATA-CONTRACT-1.4.x), the six Alpha.5 C + D cases ATA-201 ... ATA-206 (ATA-CONTRACT-1.5.0) - all
unchanged - the Alpha.6 cases ATA-207 (flexplot raw routes), ATA-208 (flexplot scatter; flexplot refused for fitted
results) and ATA-209 (strict binding: a result without a script fingerprint is never "verified") of ATA-CONTRACT-1.6.0,
unchanged - and the Alpha.7 cases of ATA-CONTRACT-1.7.0: ATA-210 (Visualization Studio: Save plot button and
Ctrl+Shift+S, favourites, reopen in a new window without refit), ATA-211 (the archived alpha.3 ATA-108 band is
withheld, edited bounds are refused), ATA-212 (validation partitions: the 8 adverse controls) and ATA-213 (a fresh
robust HC3 band against exact arithmetic), unchanged - and the pre-beta cases of ATA-CONTRACT-1.8.0: ATA-214
(standardized class probabilities, class contrasts and slopes of an ordinal fit, verified against the maximum-likelihood
fit of the input) and ATA-215 (Teaching Studio: project A / project B with the outcome + 100, input refusals, example
finder classification; through the real Teaching Studio page: nothing of A visible or usable after the switch to B, a
late A drawing dropped, B drawn with its exact numbers), unchanged. Adapter 0.9.0 changes no case, check or tolerance:
its review sums the ATA-214 contrast-SE quadratic form strictly left to right (ATA-ARITH-1), so a replay gives the
same verdict and the same numbers under every Python version.
It is internal qualification evidence, NOT a release acceptance certificate.

Step 0 - BEFORE extracting: check the downloaded ZIPs against the SHA-256 values in the release notes, e.g.
    certutil -hashfile StatExplore-1.4.0-ATA-Pilot-Kit.zip SHA256
    certutil -hashfile StatExplore-1.4.0-portable.zip SHA256
  The kit contains the controller and the expected program hashes, so only this outside check makes them trustworthy.

You need (nothing is installed or downloaded):
  1. This kit, extracted.
  2. The Beta.3 candidate portable "StatExplore-1.4.0-portable.zip", extracted into the same folder as this kit (the
     folder StatExplore\ next to the kit folder; also found when Windows "Extract All" added an extra folder level) -
     otherwise you are asked to pick StatExplore.exe. Only a StatExplore.exe with the expected SHA-256 is used.
  3. The accepted baseline archives, in this folder, its parent folder or your Downloads folder (found by SHA-256;
     a wrong pick is explained and you can choose again). They are the trust anchors of the accepted W0 cases and of
     the bundled R runtime:
       statexplore-1.4.0-alpha.2-source.zip      b9c24312434938cf11927f6712e19405172381e62d21a92505f51c74bee94d82
       StatExplore-1.4.0-alpha.2-portable.zip    b81784d2571323782aa1a32f5d1920cce49c8d08699f69dfe3e24df6b757380b
       StatExplore_Permanent_Fixtures_v0.16.0.zip 959c42ccf0aa6f5a837a18189d80f79391d6a2a86873e6d073dfdd9659db60f7

R runtime check (adapter 0.9.0, EXT-A5-07). The Beta.3 program bundles 157 R packages (none added since Alpha.6; the runtime is the Alpha.7 inventory, unchanged in Beta.1, Beta.2 and Beta.3): the 144 packages of the accepted
Alpha.2 runtime, byte-identical, plus 13 approved additions (flexplot 0.27.0 and its dependencies). The controller checks
every R and rlib file against the pinned candidate inventory (controller/runtime.py, reference/runtime/), every R and
baseline package file against the Alpha.2 portable above, every package version read from its DESCRIPTION file, and the
program's package lock. Any unapproved extra package or file, a missing or changed file, or another version stops the
run before any case (the R installer's uninstall log R/unins000.* is not bundled and must be absent).

Run: double-click Run_ATA_Pilot.cmd. Takes several minutes. Do not use the mouse / keyboard while the StatExplore
windows open and close by themselves (the GUI part drives the real program pages). It
  - checks the program exe and every program file, the archive pins and every bundled R / rlib file,
  - runs the 39 cases, each in a fresh StatExplore.exe --ata-pilot process,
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
