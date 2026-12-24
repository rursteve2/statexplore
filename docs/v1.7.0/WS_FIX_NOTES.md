# Workstream FIX: internal v1.6.4 corrections AUD163-001 / AUD163-002

Branch `v164/fix` (worktree E:\sx7_fix) from 2f3a4ec9 (v1.6.3 45b4b87 + records / README). Scope: the two v1.6.3
follow-up findings only. Full write-up: `docs/v1.7.0/v1.6.4/CORRECTIONS_v1.6.4.md`; matrix:
`docs/v1.7.0/v1.6.4/time_audit_matrix_v1.6.4.csv`.

## Commits
- **ce425e22**: corrective commit (application + tests): `src/statexplore/core/structure.py` (+59 / -5),
  `tests/test_v164_aud163.py` (new, 52 tests).
- this docs commit: CORRECTIONS_v1.6.4.md, time_audit_matrix_v1.6.4.csv, these notes.

## What was done
- AUD163-001: signed UTC offset fields (hours 00-23, minutes 00-59; +HH:MM and +HHMM; both signs) validated before
  pandas parsing, for observations and origins; typed `d03.reshape.invalid_spec` naming the offset and field. Z,
  fractional seconds, minute 59 and the hour boundaries unchanged.
- AUD163-002: the Date / time per-value cache keys plain aware datetimes by (wall time, utcoffset, tzinfo), so fold 0 /
  fold 1 stay distinct instants; their instant comes from Python's own `astimezone(UTC)`; a non-existent aware wall time
  (spring gap) is refused rather than shifted. Naive values are never given a zone. Route trace: API-only (no GUI /
  import / reopen route supplies object-dtype aware datetimes).

## Tests run (all logs in E:\sx_v170_work\ev\fix\)
| Run | Build | Result | Log |
|---|---|---|---|
| red: new test file in E:\sx7_base | 45b4b87 | 32 failed / 20 controls passed | red.txt |
| green: test_v164_aud163 + test_v163_aud162 + test_v163_time_audit + test_v162_aud161 + test_v161_aud160 + test_v160_infra_d03 | ce425e22 | 222 passed (incl. the fresh-Rscript TIME-11/12 test) | green.txt |
| runner isolation (FREEZE162-05 successor) test_v163_kit_fq163 -k runner_assembly_isolated | ce425e22 | 1 passed | green.txt |
| test_v164_aud163 -vv (per-test listing) | ce425e22 | 52 passed | green.txt |
| neighbours: test_b3_d03, test_v162_kit_cases, test_v163_records, test_mixed, test_v136 | same src/tests bytes before commit | 113 passed | neighbour_regression.txt |
| supplied probes (7 scripts) | 45b4b87 / ce425e22 | only the AUD163 lines change, as expected | probes_before.txt, probes_after.txt |
| environment | | Python 3.11.1, pandas 3.1.1, numpy 2.4.6, tzdata 2026.6, Windows 10.0.19045 | env.txt |

Helper scripts (not committed, evidence folder): `run_probes.py`, `env_versions.py`. The base tree E:\sx7_base was left
clean (copied test deleted; `git status` shows only the untracked r\library junctions).

No inherited test was edited (no successor edits needed). No full-suite run (brief: targeted tests only).

## Open items / owner questions
- OWN-164-01: offset hour range 00-23 (chosen, representable) vs real-world -12:00..+14:00.
- OWN-164-02: ratify refusal of non-existent aware wall times (API-only) and the AUD163-002 exposure conclusion
  (API-only: P3 for shipped exposure, P2 if the API counts as supported).
- v1.6.3 owner questions OWN-TIME-01..03 (matrix limits TIME-02, -03, -06) remain open and unchanged.
- Not in this brief: FREEZE163-02 / -03 (runner root length, interrupted-stage cleanup) and the private archive mapping.
- Limits: offscreen Qt only (no real display), Windows only, one pandas version.
