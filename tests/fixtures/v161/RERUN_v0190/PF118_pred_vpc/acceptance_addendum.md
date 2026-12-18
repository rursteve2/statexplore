# Acceptance addendum - tests/fixtures/v160/PF118_pred_vpc (Permanent Fixtures v0.19.0)

**REFERENCE rerun record only.** It states whether the campaign's own reference / oracle scripts, re-executed
in a clean native environment, reproduce the committed expected values. It is NOT an application acceptance
and NOT a release acceptance (reference PASS, application PASS and release PASS are distinct).

- Campaign: PF118 - Prediction, VPC and influence; folder `tests/fixtures/v160/PF118_pred_vpc`
- Verifier: `tools/pf019/verify_campaign.py` 1.0.0; run started 2026-12-17 06:49 (UTC)
- **Campaign rerun status: NO_REFERENCE_SCRIPT**
- Manifest: PASS (2 files; tools/pf018/source_inputs.sha256 (PF118_pred_vpc/*): 2 listed, 0 mismatched/missing, 0 unlisted)
- Tolerance: **NO_TOLERANCE_DECLARED** for re-execution of the campaign's own scripts; compared exactly (value by value). README.md L7 tiers apply to app comparisons.

## Comparison counts

Output files compared: 0 (0 byte-identical). Values: 0; EXACT 0; WITHIN_TOLERANCE 0; DIFF 0.

| step | script | kind | verdict | rc | time (s) | file | byte-identical | values | exact | within tol | diff | max abs diff |
|---|---|---|---|---|---|---|---|---|---|---|---|---|

Per value: a byte-identical output file means every value in it is EXACT; every value of a file that is not byte-identical is listed with its verdict in `comparison_values.csv` (committed value, rerun value, absolute difference, tolerance).

## Not re-executed in this rerun

| script | status | estimate | existing evidence |
|---|---|---|---|
| `pred_oracle.py` | NO_REFERENCE_SCRIPT (oracle module, no committed output) | - | functions evaluated inside tests/test_v160_mixed_pred.py; no expected values are committed in the folder (GAP: expected) - see PF019_ALTERNATIVE_EVIDENCE_REQUEST.md |

## Environment

- Host: Windows 10; verifier Python 3.11.1
- Python oracle interpreter (`python -I`, application venv): python 3.11.1, implementation CPython, numpy 2.4.6, scipy 1.17.1, mpmath absent, pandas 3.1.1
- Seeds (as written in the scripts): 
