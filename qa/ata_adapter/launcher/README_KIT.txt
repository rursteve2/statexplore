StatExplore 1.4.0-alpha.2 QA-ATA5 Pilot Kit  (Application Testing Adapter v0.3.3, W0 closure qa.ata.5)
=====================================================================================================

This kit replaces only the controller (fail-closed process records AUD-ATA4-01; kept: cross-version strict replay
AUD-ATA3-01, truthful killed-worker review W0-D11). It supersedes the QA-ATA4 kit; do not use the older kit.
The QA program is UNCHANGED: use the same QA-ATA3 portable (StatExplore.exe SHA-256 350609a0...afdcb). If you
already have StatExplore-1.4.0-alpha.2-QA-ATA3-portable.zip, do not download it again.

SEPARATE INTERNAL QA BUILD. NOT the accepted 1.4.0-alpha.2 release and NOT a release acceptance certificate.
The QA StatExplore.exe is alpha.2 plus two opt-in test seams (`--ata-pilot`, `--ata-gui`) AND the W0 corrective fixes
W0-D02..D07 (GEE coefficient p, log10 p display, blank underflowed p, GEE random/residual descriptor, GEE time-form
comparison, JKn / Fay replicate refusal) and the owner's statistical decisions W0-Q01 (paired d_z noncentral-t CI),
W0-Q03 (survey design effect relative to SRS with replacement) and W0-Q04 (GEE case scored on the original PF034C
reference) - see the release notes. Normal launch, --selftest and --acceptance are otherwise unchanged. No Milestone
A-D work is included.

Step 0 - BEFORE extracting: check the two downloaded ZIPs against the SHA-256 values in the release notes, e.g.
    certutil -hashfile StatExplore-1.4.0-alpha.2-QA-ATA5-Pilot-Kit.zip SHA256
    certutil -hashfile StatExplore-1.4.0-alpha.2-QA-ATA3-portable.zip SHA256
  The kit contains the controller and the expected QA hashes, so only this outside check makes them trustworthy.

You need (nothing is installed or downloaded):
  1. This kit, extracted.
  2. The QA portable "StatExplore-1.4.0-alpha.2-QA-ATA3-portable.zip", extracted into the same folder as this kit
     (found also when Windows "Extract All" added an extra folder level) - otherwise you are asked to pick it.
  3. The accepted baseline archives, in this folder, its parent folder or your Downloads folder (found by SHA-256;
     a wrong pick is explained and you can choose again):
       statexplore-1.4.0-alpha.2-source.zip      b9c24312434938cf11927f6712e19405172381e62d21a92505f51c74bee94d82
       StatExplore-1.4.0-alpha.2-portable.zip    b81784d2571323782aa1a32f5d1920cce49c8d08699f69dfe3e24df6b757380b
       StatExplore_Permanent_Fixtures_v0.16.0.zip 959c42ccf0aa6f5a837a18189d80f79391d6a2a86873e6d073dfdd9659db60f7

Run: double-click Run_ATA_Pilot.cmd. Takes a few minutes. Do not use the mouse / keyboard while the StatExplore
windows open and close by themselves (the GUI part drives the real program pages). It
  - checks the QA exe and every QA build file, the archive pins and every bundled R / rlib file,
  - runs the nine cases (eight pilots + one refusal case), each in a fresh StatExplore.exe --ata-pilot process,
  - runs the eight pilots again through the real program pages (StatExplore.exe --ata-gui) and checks what is
    displayed (your own StatExplore settings are not read or changed: the QA run uses a private settings file),
  - replays the returned evidence ZIP with the independent review.
Exit code 2 = run completed (deliberately never "accepted"); 1 = blocked; 3 = the review recomputed a case
differently from the run's own summary. The last line of the review ("REVIEW: ...") says whether all cases
passed, and the launcher repeats it as "PILOT OUTCOME: ..." (green only when every case passed and the review
reproduced every claim). Results: results\ATA_Pilot_*.zip, *.review.txt and launcher_*.log -
return these three files to the developer. The launcher log contains your Windows user and computer name
(as part of folder paths); remove them first if you prefer.

Expected: ATA-001 ... ATA-008 CONTRACT_PASS and A3 GUI_PASS; ATA-R01 REFUSAL_PASS. Run it with the internet
disconnected if you want to confirm offline operation (and say so when you return the files).
