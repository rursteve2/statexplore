# Older tests changed in v1.8.0, and the blocked cases (MA-038)

Compared: tag v1.7.1 (`ce067660`) and tag v1.8.0 (`e94dbf2e`). One row per file with the reason, the decision and the quoted lines: `older_tests_review_v1.8.0.csv`. All differences were read in full.

## Count

| Files changed | |
|---|---:|
| `tests/`, versions before 1.7 (the "29") | 29 |
| `tests/`, versions 1.7.0 and 1.7.1 | 13 |
| `qa/ata_adapter/tests/`, **not counted in the v1.8.0 record** | 15 |
| **Total** | **57** |

No older test file was deleted. `tests/test_v171_rec_sanitizer.py` is new in 1.8.0 although its name says 1.7.1.

## Classes

| Class | Files | of the 29 |
|---|---:|---:|
| version or identity only | 39 | 19 |
| new behavior authorized by a decision | 8 | 6 |
| stronger | 2 | 0 |
| **weaker in one point** | **8** | **4** |

No tolerance was loosened in any of the 57 files. The weaker points:

| File | Weaker point | Does it matter? |
|---|---|---|
| `test_v171_pre_fits.py` | The test that the notice of a numerical problem names centering now asserts the opposite, because the result is no longer withheld at 1,990 SD (PRE-R4-1). The text is still in the program (`cfa.py`, `NUMERIC_TEXT`), and no test covers this half of it any more | **Yes.** Small gap; one assertion in v1.8.1 closes it |
| `test_v161_kit.py`, `test_v162_kit.py`, `test_v163_kit.py`, `test_v171_kit.py` | The hash of the teaching library was one of two fixed values. Now the hash of the shipped file is accepted too, so these lines accept any library | Little. The same equality was already asserted in `test_v150_kit.py` and `test_v170_kit.py`. No test holds the new hash as a fixed value; it stands in `contract.py` |
| `qa/ata_adapter/tests/test_v0120.py` | Two checks of a text in the kit builder accept any version | No. The exact text is asserted in `test_v0100.py`, `test_v0110.py` and `test_v0130.py` |
| `test_v164_runner.py` | New skip outside Windows | No. It runs on Windows; a new test covers the rule on every system |
| `test_v171_stop_diagram.py` | Outside win32 with matplotlib 3.11.2, fewer crossed numbers are accepted | No for the qualification, which uses this renderer and still needs the exact count |

**Not visible in the test files:** the two NUM-7 tests did not change, but their results became worse in v1.8.0. See section 3 of `qualification_reconciliation_v1.8.0.md`.

## The blocked cases, run again from a short folder

The v1.8.0 record speaks of 10 blocked cases. These are the 10 errors. **Two more failures of the same run had the same cause** (`test_F170_measured_assembly_depth_is_the_declared_depth`, `test_F171_root_rule_and_measured_depth`), so 12 cases were blocked by path length.

Both files in their version of `ce067660` (SHA-256 `e620b65e…`, `5882af6a…`), frozen v1.8.0 source ZIP, R and R library of the frozen portable, a folder with a three-letter name at the top of a drive, 30 Dec 2026:

| File | Run of 28 Dec (long path) | Run from the short folder |
|---|---|---|
| `test_v170_kit_fq170.py` | 17 pass, 2 fail, 5 errors | **23 pass, 1 fail, 0 errors** |
| `test_v171_kit_fq171.py` | 12 pass, 3 fail, 5 errors | **17 pass, 3 fail, 0 errors** |

Of the 12 blocked cases 11 pass. One, `test_F171_runner_binding_layout_coverage_and_acceptance`, now runs and fails on identity. The four remaining failures:

| Test | Reason | Class |
|---|---|---|
| `test_F170_root_rule_per_stage_measured_depths_and_boundaries` | the new files `test_v180_*` belong to no stage of the 1.7.0 runner (`'<' not supported between 'NoneType' and 'str'`) | identity |
| `test_F171_identity_ancestry_pins_and_dispositions` | adapter 0.13.0, expected 0.12.1 | identity |
| `test_F171_acceptance_rule_against_the_kit_case_and_contract` | contract SX-ACC-1.8.0-1, expected SX-ACC-1.7.1-1 | identity |
| `test_F171_runner_binding_layout_coverage_and_acceptance` | `REFUSED[CONTRACT_MISMATCH] contracts SX-ACC-1.8.0-1 / SX-ACC-1.7.0-1`: the 1.7.1 runner correctly refuses the newer contract | identity |

None shows a defect of the program.

**Not done:** the original versions of the 29 files and of the 15 adapter files were read, not run, against v1.8.0. Most of them must fail there, because they pin the older version and contract.
