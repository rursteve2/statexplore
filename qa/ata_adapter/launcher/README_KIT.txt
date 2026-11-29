StatExplore 1.4.0-alpha.2 QA-ATA Pilot Kit  (Application Testing Adapter v0.2.1)
================================================================================

SEPARATE INTERNAL QA BUILD. NOT the accepted 1.4.0-alpha.2 release and NOT a release acceptance certificate.
The QA StatExplore.exe is alpha.2 plus one opt-in test seam (`StatExplore.exe --ata-pilot ...`); normal launch,
--selftest and --acceptance are unchanged. No Milestone A-D work is included.

Step 0 - BEFORE extracting: check the two downloaded ZIPs against the SHA-256 values in the release notes, e.g.
    certutil -hashfile StatExplore-1.4.0-alpha.2-QA-ATA-Pilot-Kit.zip SHA256
    certutil -hashfile StatExplore-1.4.0-alpha.2-QA-ATA-portable.zip SHA256
  The kit contains the controller and the expected QA hashes, so only this outside check makes them trustworthy.

You need (nothing is installed or downloaded):
  1. This kit, extracted.
  2. The QA portable "StatExplore-1.4.0-alpha.2-QA-ATA-portable.zip", extracted into the same folder as this kit
     (found also when Windows "Extract All" added an extra folder level) - otherwise you are asked to pick it.
  3. The accepted baseline archives, in this folder, its parent folder or your Downloads folder (found by SHA-256;
     otherwise you are asked to pick them):
       statexplore-1.4.0-alpha.2-source.zip      b9c24312434938cf11927f6712e19405172381e62d21a92505f51c74bee94d82
       StatExplore-1.4.0-alpha.2-portable.zip    b81784d2571323782aa1a32f5d1920cce49c8d08699f69dfe3e24df6b757380b
       StatExplore_Permanent_Fixtures_v0.16.0.zip 959c42ccf0aa6f5a837a18189d80f79391d6a2a86873e6d073dfdd9659db60f7

Run: double-click Run_ATA_Pilot.cmd. Takes about one minute. It
  - checks the QA exe against QA_EXE_SHA256.txt and every other QA build file against QA_BUILD_SHA256SUMS.txt
    (compare both printed SHA-256 values with the release notes yourself),
  - verifies the archive pins and every bundled R / rlib file against the accepted portable,
  - runs the eight pilot cases, each in a fresh StatExplore.exe --ata-pilot process,
  - replays the returned evidence ZIP with the independent review.
Exit code 2 = run completed (deliberately never "accepted"); 1 = blocked; 3 = the review recomputed a case
differently from the run's own summary. Results: results\ATA_Pilot_*.zip,
*.review.txt (UTF-8; two check lines, then JSON) and launcher_*.log (full console). Return all three,
including failures.

Expected outcome of this pilot: ATA-001..007 ANCHORS_PASS (25 / 25 frozen anchors), ATA-008 BLOCKED (original
PF034C fixed-scale reference not comparable; the proposed default-scale revision PF034C-R1 is reported separately
and is not adopted). ANCHORS_PASS is not full A1 acceptance.

controller\ATA_Controller is the reviewed controller (adapter_source\controller, reference) frozen with its own
Python runtime (NumPy, SciPy). It contains no StatExplore code; the application worker contains no reference values.
KIT_SHA256SUMS.txt lists every file of this kit.
