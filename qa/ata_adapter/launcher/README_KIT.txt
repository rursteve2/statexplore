StatExplore 1.4.0-alpha.3 ATA Pilot Kit  (Application Testing Adapter v0.4.5, ATA-CONTRACT-1.4.3)
=================================================================================================

This kit runs the Application Testing Adapter against the Alpha.3 candidate program itself: the program under test is
StatExplore.exe of StatExplore-1.4.0-alpha.3-portable.zip (its --ata-pilot / --ata-gui test seams are part of the
application; normal launch, --selftest and --acceptance are unaffected). It runs 24 cases: the eight accepted W0 pilots
ATA-001 ... ATA-008 and refusal ATA-R01 (ATA-CONTRACT-1.3, unchanged), and the fourteen Alpha.3 method cases
ATA-101 ... ATA-114 and refusal ATA-R02 (ATA-CONTRACT-1.4 / 1.4.1 / 1.4.3). It is internal qualification evidence,
NOT a release acceptance certificate.

Step 0 - BEFORE extracting: check the downloaded ZIPs against the SHA-256 values in the release notes, e.g.
    certutil -hashfile StatExplore-1.4.0-alpha.3-ATA-Pilot-Kit.zip SHA256
    certutil -hashfile StatExplore-1.4.0-alpha.3-portable.zip SHA256
  The kit contains the controller and the expected program hashes, so only this outside check makes them trustworthy.

You need (nothing is installed or downloaded):
  1. This kit, extracted.
  2. The Alpha.3 portable "StatExplore-1.4.0-alpha.3-portable.zip", extracted into the same folder as this kit (the
     folder StatExplore\ next to the kit folder; also found when Windows "Extract All" added an extra folder level) -
     otherwise you are asked to pick StatExplore.exe. Only a StatExplore.exe with the expected SHA-256 is used.
  3. The accepted baseline archives, in this folder, its parent folder or your Downloads folder (found by SHA-256;
     a wrong pick is explained and you can choose again). They are the trust anchors of the accepted W0 cases and of
     the bundled R runtime / library (every R and rlib file of the Alpha.3 portable is checked against them; the R
     installer's uninstall log R/unins000.* is not bundled in Alpha.3 and may be absent):
       statexplore-1.4.0-alpha.2-source.zip      b9c24312434938cf11927f6712e19405172381e62d21a92505f51c74bee94d82
       StatExplore-1.4.0-alpha.2-portable.zip    b81784d2571323782aa1a32f5d1920cce49c8d08699f69dfe3e24df6b757380b
       StatExplore_Permanent_Fixtures_v0.16.0.zip 959c42ccf0aa6f5a837a18189d80f79391d6a2a86873e6d073dfdd9659db60f7

Run: double-click Run_ATA_Pilot.cmd. Takes several minutes. Do not use the mouse / keyboard while the StatExplore
windows open and close by themselves (the GUI part drives the real program pages). It
  - checks the program exe and every program file, the archive pins and every bundled R / rlib file,
  - runs the 24 cases, each in a fresh StatExplore.exe --ata-pilot process,
  - runs the 22 non-refusal cases again through the real program pages (StatExplore.exe --ata-gui) and checks what is
    displayed (your own StatExplore settings are not read or changed: the run uses a private settings file),
  - replays the returned evidence ZIP with the independent review.
Exit code 2 = run completed (deliberately never "accepted"); 1 = blocked; 3 = the review recomputed a case
differently from the run's own summary. The last line of the review ("REVIEW: ...") says whether all cases
passed, and the launcher repeats it as "PILOT OUTCOME: ..." (green only when every case passed and the review
reproduced every claim). Results: results\ATA_Pilot_*.zip, *.review.txt and launcher_*.log -
return these three files to the developer. The launcher log contains your Windows user and computer name
(as part of folder paths); remove them first if you prefer.

Expected: ATA-001 ... ATA-008 and ATA-101 ... ATA-114 CONTRACT_PASS and A3 GUI_PASS; ATA-R01 and ATA-R02
REFUSAL_PASS. Run it with the internet disconnected if you want to confirm offline operation (and say so when you
return the files).
