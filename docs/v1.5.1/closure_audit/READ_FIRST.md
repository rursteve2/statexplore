# StatExplore v1.5.1 independent targeted closure audit

Audit date: 2026-12-14. Reviewer: ChatGPT project, separate from the developer's qualification agents, not independent human certification.

## Conclusion
The published v1.5.1 artifacts match all eight official SHA-256 values. The source archive comment, independently computed normalized 368-file source digest, embedded build identity and executable hash match build 2d8f5fde6b77167f9be5a8b39fc6eef6650d5e15. No new application defect was confirmed in this targeted test scope. Recommend retaining v1.5.1 as the corrective baseline and completing owner ratification/documentation before closing the development cycle. This is not a blanket final acceptance, nor another full native qualification run.

## Independent results
- Original 23 application findings: 21 source-level counterexamples exhibit the expected corrected behavior; two partially verified (015, 020). EVD-001: original Q1/Q2 public evidence corruption resolved for the audited manifests/XML. See closure_matrix.csv. Source-level closure does not certify every native route.
- 200 randomized ordinary scalar Rubin comparisons against independent algebra and SciPy: all passed.
- Rerun of 11 selected corrective source test modules: 846 passed, 44 skipped, 4 failed and 1 setup error due to absent R or PySide6. The raw pytest output is preserved. This is a subset, not the full source suite. Python 3.13.5 / Linux, NumPy 2.3.5, pandas 2.2.3, SciPy 1.17.0. No R, PySide6, or pyarrow installed; the published Windows executable was not executed.
- The original Round 2 script aborts on the expected new Tukey refusal (raw stderr retained). The adapted script captures that refusal and checks the three supported adjustments. Production code was not modified. Original Round 3 contains historical output keys and hardcoded calculations describing v1.5.0's faulty generated expressions; those are not new candidate outputs. Actual generated scripts and fresh rational arithmetic (60+120 recruited, 9+18 clusters) support the fix for 015, but were not run in native R here. For 020, original collision now reaches missing Parquet dependency; full set build untested here. Extra synthetic export check exercises both original and secondary reserved names: all user values preserved and metadata names .sx_imp_2 / .sx_id_2 selected.

## Verified recorded evidence (not fresh test execution)
- Original v1.5.0 public-2 root manifest 86/86, Q1 1945/1945, Q2 1898/1898; all 27 Q1/Q2 XML parse, all 8 top-level XML parse. Recounted suite of record 5912 passed, 247 skipped, 0 failed/errors (6159). Each kit 396 unique PASS.
- v1.5.1 root manifest 1397/1397, Q1 2001/2001, Q2 1914/1914; 28 top-level and 36 Q1/Q2 XML parse. Suite of record 7264 passed, 251 skipped, zero failed/errors (7515). Each kit 408 distinct PASS including all 12 X151. Q1 31 PASS_WITHIN_SCOPE + 11 REVIEW_REQUIRED; Q2 22 + 6. No failed/blocked stage in final records. Recorded ATA configured XML contains 444 successful test cases (429 + 15 subtests per release report). Network-monitor logs are not a disconnected test.
- Evidence check covers the two outer manifests and the four final Q1/Q2 manifests/XML, not a recursive audit of every nested archive, every privacy redaction or private original. A declared intentional checksum adverse-control discrepancy is documented in the v1.5.0 public-2 ledger. Do not claim the whole evidence chain was independently re-executed.
- In the archived v1.5.1 suite of record, 70 nodes named for AUD-015 and AUD-020 through 023 record pass. These are developer-run results, not independent native runs.

## Remaining obligations
Matched performance and firewall-block tests are recorded as deferred again (OWN-151-01/02). Obtain explicit owner confirmation if not already given; carry forward with named target release, preferably v1.6. Record published status in final acceptance and decision registers without rewriting tagged build files or release ZIPs. No automatic permission to publish additional changes. Review decisions in owner_ratification.md. Retain original and corrected evidence separately; protect private/HRS data. No new production patch is proposed by this audit.

## Reproduce
Unzip the official v1.5.1 source. In an environment with Python, NumPy, pandas and SciPy, set PYTHONPATH to its src directory; run scripts/round1_original.py with extracted source root argument; scripts/round2_adapted.py and scripts/round3_original.py with the same PYTHONPATH. Install native R/Qt/Parquet dependencies only in a dedicated test environment for additional validation. scripts/check_evidence.py expects the official release assets at /mnt/data (adjust P for another location). The selected test command from the extracted source is:

```
pytest -q tests/test_v151_mcar_category.py tests/test_v151_mcar_mcar.py tests/test_v151_mcar_pooling.py tests/test_v151_pool2.py tests/test_v151_routes.py tests/test_v151_teach_content.py tests/test_v151_teach_sim.py tests/test_v151_teach_report.py tests/test_v151_teach_design.py tests/test_v151_teach_mi.py tests/test_v151_evid_sanitizer.py --tb=line
```
