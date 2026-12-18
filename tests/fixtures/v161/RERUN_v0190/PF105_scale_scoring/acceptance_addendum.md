# Acceptance addendum - tests/fixtures/v160/PF105_scale_scoring (Permanent Fixtures v0.19.0)

**REFERENCE rerun record only.** It states whether the campaign's own reference / oracle scripts, re-executed
in a clean native environment, reproduce the committed expected values. It is NOT an application acceptance
and NOT a release acceptance (reference PASS, application PASS and release PASS are distinct).

- Campaign: PF105 - Scale scoring and lineage; folder `tests/fixtures/v160/PF105_scale_scoring`
- Verifier: `tools/pf019/verify_campaign.py` 1.0.0; run started 2026-12-17 06:34 (UTC)
- **Campaign rerun status: REFERENCE_PASS**
- Manifest: PASS (13 files; MANIFEST.sha256: 12 listed, 0 mismatched/missing, 0 unlisted; tools/pf018/source_inputs.sha256 (PF105_scale_scoring/*): 13 listed, 0 mismatched/missing, 0 unlisted)
- Tolerance (predeclared by the campaign, applied only to values not reproduced exactly): CF |a-o| <= 1e-10*max(1,|o|) (scores); EXACT for counts / ids / reasons / flags / digests - source: contract.json `tiers` + README.md L25-26 (CONTRACTS 0.1)

## Comparison counts

Output files compared: 8 (8 byte-identical). Values: 32369; EXACT 32369; WITHIN_TOLERANCE 0; DIFF 0.

| step | script | kind | verdict | rc | time (s) | file | byte-identical | values | exact | within tol | diff | max abs diff |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| gen_pf105 | `gen_pf105.py` | generator | **PASS_EXACT** | 0 | 0.2 | `data.csv` | yes | 3615 | 3615 | 0 | 0 | 0 |
| gen_pf105 | `gen_pf105.py` | generator | **PASS_EXACT** | 0 | 0.2 | `ordinal.csv` | yes | 723 | 723 | 0 | 0 | 0 |
| gen_pf105 | `gen_pf105.py` | generator | **PASS_EXACT** | 0 | 0.2 | `definitions.json` | yes | 133 | 133 | 0 | 0 | 0 |
| gen_pf105 | `gen_pf105.py` | generator | **PASS_EXACT** | 0 | 0.2 | `adverse_names.json` | yes | 24 | 24 | 0 | 0 | 0 |
| oracle_pf105 | `oracle_pf105.py` | oracle | **PASS_EXACT** | 0 | 0.1 | `expected_scores.csv` | yes | 26894 | 26894 | 0 | 0 | 0 |
| oracle_pf105 | `oracle_pf105.py` | oracle | **PASS_EXACT** | 0 | 0.1 | `expected_reverse.csv` | yes | 964 | 964 | 0 | 0 | 0 |
| oracle_pf105 | `oracle_pf105.py` | oracle | **PASS_EXACT** | 0 | 0.1 | `expected_flags.json` | yes | 13 | 13 | 0 | 0 | 0 |
| oracle_pf105 | `oracle_pf105.py` | oracle | **PASS_EXACT** | 0 | 0.1 | `expected_digests.json` | yes | 3 | 3 | 0 | 0 | 0 |

Per value: a byte-identical output file means every value in it is EXACT; every value of a file that is not byte-identical is listed with its verdict in `comparison_values.csv` (committed value, rerun value, absolute difference, tolerance).

## Environment

- Host: Windows 10; verifier Python 3.11.1
- Python oracle interpreter (`python -I`, application venv): python 3.11.1, implementation CPython, numpy 2.4.6, scipy 1.17.1, mpmath absent, pandas 3.1.1
- Seeds (as written in the scripts): gen_pf105: 105, SEED; oracle_pf105: none set in the script
