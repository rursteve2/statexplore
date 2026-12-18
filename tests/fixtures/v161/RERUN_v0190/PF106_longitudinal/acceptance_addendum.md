# Acceptance addendum - tests/fixtures/v160/PF106_longitudinal (Permanent Fixtures v0.19.0)

**REFERENCE rerun record only.** It states whether the campaign's own reference / oracle scripts, re-executed
in a clean native environment, reproduce the committed expected values. It is NOT an application acceptance
and NOT a release acceptance (reference PASS, application PASS and release PASS are distinct).

- Campaign: PF106 - Longitudinal reshape and inspector; folder `tests/fixtures/v160/PF106_longitudinal`
- Verifier: `tools/pf019/verify_campaign.py` 1.0.0; run started 2026-12-17 06:34 (UTC)
- **Campaign rerun status: REFERENCE_PASS**
- Manifest: PASS (12 files; MANIFEST.sha256: 11 listed, 0 mismatched/missing, 0 unlisted; tools/pf018/source_inputs.sha256 (PF106_longitudinal/*): 12 listed, 0 mismatched/missing, 0 unlisted)
- Tolerance (predeclared by the campaign, applied only to values not reproduced exactly): CF |a-o| <= 1e-10*max(1,|o|) (centred values); EXACT for keys / counts / cells - source: contract.json `tiers` + README.md L18

## Comparison counts

Output files compared: 7 (7 byte-identical). Values: 45986; EXACT 45986; WITHIN_TOLERANCE 0; DIFF 0.

| step | script | kind | verdict | rc | time (s) | file | byte-identical | values | exact | within tol | diff | max abs diff |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| gen_pf106 | `gen_pf106.py` | generator | **PASS_EXACT** | 0 | 0.2 | `long.csv` | yes | 10952 | 10952 | 0 | 0 | 0 |
| gen_pf106 | `gen_pf106.py` | generator | **PASS_EXACT** | 0 | 0.2 | `long_dups.csv` | yes | 10976 | 10976 | 0 | 0 | 0 |
| gen_pf106 | `gen_pf106.py` | generator | **PASS_EXACT** | 0 | 0.2 | `crossed.csv` | yes | 72 | 72 | 0 | 0 | 0 |
| oracle_pf106 | `oracle_pf106.py` | oracle | **PASS_EXACT** | 0 | 0.1 | `expected_wide.csv` | yes | 1806 | 1806 | 0 | 0 | 0 |
| oracle_pf106 | `oracle_pf106.py` | oracle | **PASS_EXACT** | 0 | 0.1 | `expected_center.csv` | yes | 21896 | 21896 | 0 | 0 | 0 |
| oracle_pf106 | `oracle_pf106.py` | oracle | **PASS_EXACT** | 0 | 0.1 | `expected_inspect.json` | yes | 20 | 20 | 0 | 0 | 0 |
| oracle_pf106 | `oracle_pf106.py` | oracle | **PASS_EXACT** | 0 | 0.1 | `expected_absent.json` | yes | 264 | 264 | 0 | 0 | 0 |

Per value: a byte-identical output file means every value in it is EXACT; every value of a file that is not byte-identical is listed with its verdict in `comparison_values.csv` (committed value, rerun value, absolute difference, tolerance).

## Environment

- Host: Windows 10; verifier Python 3.11.1
- Python oracle interpreter (`python -I`, application venv): python 3.11.1, implementation CPython, numpy 2.4.6, scipy 1.17.1, mpmath absent, pandas 3.1.1
- Seeds (as written in the scripts): gen_pf106: 106, SEED; oracle_pf106: none set in the script
