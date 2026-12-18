# Acceptance addendum - tests/fixtures/v160/OWN160_14_sanitized (Permanent Fixtures v0.19.0)

**REFERENCE rerun record only.** It states whether the campaign's own reference / oracle scripts, re-executed
in a clean native environment, reproduce the committed expected values. It is NOT an application acceptance
and NOT a release acceptance (reference PASS, application PASS and release PASS are distinct).

- Campaign: PF129 - Sanitized replacement fixtures (OWN-160-14); folder `tests/fixtures/v160/OWN160_14_sanitized`
- Verifier: `tools/pf019/verify_campaign.py` 1.0.0; run started 2026-12-17 07:08 (UTC)
- **Campaign rerun status: NO_REFERENCE_SCRIPT**
- Manifest: PASS (5 files; SHA256SUMS.txt: 2 listed, 0 mismatched/missing, 2 unlisted; tools/pf018/source_inputs.sha256 (OWN160_14_sanitized/*): 5 listed, 0 mismatched/missing, 0 unlisted)
- Tolerance: **NO_TOLERANCE_DECLARED** for re-execution of the campaign's own scripts; compared exactly (value by value). 

## Comparison counts

Output files compared: 0 (0 byte-identical). Values: 0; EXACT 0; WITHIN_TOLERANCE 0; DIFF 0.

| step | script | kind | verdict | rc | time (s) | file | byte-identical | values | exact | within tol | diff | max abs diff |
|---|---|---|---|---|---|---|---|---|---|---|---|---|

Per value: a byte-identical output file means every value in it is EXACT; every value of a file that is not byte-identical is listed with its verdict in `comparison_values.csv` (committed value, rerun value, absolute difference, tolerance).

## Not re-executed in this rerun

| script | status | estimate | existing evidence |
|---|---|---|---|
| `make_sanitized.py` | NOT_REFERENCE (sanitizer tool run, private inputs) | - | SANITIZATION_LEDGER.csv + SHA256SUMS.txt (committed) |

## Environment

- Host: Windows 10; verifier Python 3.11.1
- Python oracle interpreter (`python -I`, application venv): python 3.11.1, implementation CPython, numpy 2.4.6, scipy 1.17.1, mpmath absent, pandas 3.1.1
- Seeds (as written in the scripts): 
