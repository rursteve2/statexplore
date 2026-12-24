# Workstream FIX: internal v1.6.4 corrections AUD163-001 / AUD163-002

Branch `v164/fix` (worktree <drive>/sx7_fix) from 2f3a4ec9 (v1.6.3 45b4b87 + records / README). Scope: the two v1.6.3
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

## Tests run (all logs in evidence/fix\)
| Run | Build | Result | Log |
|---|---|---|---|
| red: new test file in <drive>/sx7_base | 45b4b87 | 32 failed / 20 controls passed | red.txt |
| green: test_v164_aud163 + test_v163_aud162 + test_v163_time_audit + test_v162_aud161 + test_v161_aud160 + test_v160_infra_d03 | ce425e22 | 222 passed (incl. the fresh-Rscript TIME-11/12 test) | green.txt |
| runner isolation (FREEZE162-05 successor) test_v163_kit_fq163 -k runner_assembly_isolated | ce425e22 | 1 passed | green.txt |
| test_v164_aud163 -vv (per-test listing) | ce425e22 | 52 passed | green.txt |
| neighbours: test_b3_d03, test_v162_kit_cases, test_v163_records, test_mixed, test_v136 | same src/tests bytes before commit | 113 passed | neighbour_regression.txt |
| supplied probes (7 scripts) | 45b4b87 / ce425e22 | only the AUD163 lines change, as expected | probes_before.txt, probes_after.txt |
| environment | | Python 3.11.1, pandas 3.1.1, numpy 2.4.6, tzdata 2026.6, Windows 10.0.19045 | env.txt |

Helper scripts (not committed, evidence folder): `run_probes.py`, `env_versions.py`. The base tree <drive>/sx7_base was left
clean (copied test deleted; `git status` shows only the untracked r\library junctions).

No inherited test was edited (no successor edits needed). No full-suite run (brief: targeted tests only).

## Open items / owner questions
- OWN-164-01: offset hour range 00-23 (chosen, representable) vs real-world -12:00..+14:00.
- OWN-164-02: ratify refusal of non-existent aware wall times (API-only) and the AUD163-002 exposure conclusion
  (API-only: P3 for shipped exposure, P2 if the API counts as supported).
- v1.6.3 owner questions OWN-TIME-01..03 (matrix limits TIME-02, -03, -06) remain open and unchanged.
- Not in this brief: FREEZE163-02 / -03 (runner root length, interrupted-stage cleanup) and the private archive mapping.
- Limits: offscreen Qt only (no real display), Windows only, one pandas version.

## Review round 1 (independent review of 42682db4: HOLD)

Corrective commit **eb0a2603** on `v164/all` (`src/statexplore/core/structure.py`, `tools/fq170/f170_proc.py`,
`tests/test_v164_aud163.py`, `tests/test_v164_runner.py`, the three v1.6.4 records); this notes commit sets the matrix
Build column. Evidence paths are relative to the private evidence root `evidence/` (defined in CORRECTIONS_v1.6.4.md);
this round's logs are in `evidence/fix_r1/`.

| Finding | Fix | Test (red on 42682db4 -> green on eb0a2603) |
|---|---|---|
| R164-01 (P2) host paths in CORRECTIONS / RUNNER / matrix | replaced by neutral labels (`evidence/fix/...`, "the read-only v1.6.3 build tree", the root `sx163fq` described without a drive); test scope NOT narrowed | `test_v170_register.py::test_V170REG_public_records_have_no_host_paths` (failing on 42682db4 per review; passes) |
| R164-02 (P3) spring-gap refusal out of brief, object storage only | reverted: gap values keep the 45b4b87 result (Python's instant); proposal recorded as OWN-164-02 with the storage / save-reopen inconsistency disclosed | `test_AUD163_002_nonexistent_wall_time_keeps_v163_behaviour_R164_02` (replaces `..._refused_not_shifted`; documents current behaviour) |
| R164-03 (P3) tzinfo with dst() None -> raw ValueError | the zone round trip is gone; encodes [0, 3600] as on 45b4b87 | `test_AUD163_002_tzinfo_dst_none_encodes_as_v163_R164_03` |
| R164-08 (P4) `_fixed_timestamp(pd.NaT)` raw ValueError | NaT excluded from the aware branch: "a missing date (NaT)" again | `test_AUD163_002_fixed_timestamp_nat_is_a_missing_date_R164_08` |
| R164-09 (P4) gap origin generic message | moot after the revert: a gap origin is accepted as on 45b4b87 (probe 20556000) | covered in the R164_02 test |
| probe extra (found in round 1 re-run): aware year 1 / 9999 refused as out of range (45b4b87 encoded them) | falls back to the 45b4b87 `pd.Timestamp(v)` reading when `astimezone(UTC)` overflows | `test_AUD163_002_aware_range_ends_keep_v163_values` |
| R164-06 (P4) planted file under `retry_*` of a sealed attempt not reported | only `retry_*` folders recorded in the session are skipped | `test_FREEZE163_03_unrecorded_retry_folder_under_sealed_attempt_is_reported_R164_06` |
| R164-07 (P4) stale `<zip>.partial` blocks sealing | recorded (`stale_partial_removed`: name, bytes, SHA-256) in the seal record and seal.json, then removed; a non-file `.partial` is left and sealing refuses | `test_FREEZE163_03_stale_partial_is_recorded_and_does_not_block_sealing_R164_07` |
| R164-12 (P4) matrix Build column | Build = eb0a2603 (final corrective commit), green evidence from this round | records |
| R164-04 / R164-05 (P3) | not fixed (wiring belongs to the v1.7.0 kit): RUNNER_v1.6.4.md now states FREEZE163-02/03 stay OPEN until F170 is wired and a real stage is interrupted, and that 12 of the 14 red runner tests are red only because the module is absent (2 boundary tests reproduce the defect) | - |
| R164-10, R164-11 | not changed (performance note; owner to confirm the quoted sentence in V163_LINEAGE.md) | - |

Runs (logs in `evidence/fix_r1/`):
| Run | Build | Result | Log |
|---|---|---|---|
| new R164 tests with src/tools of 42682db4 (stash) | 42682db4 | 5 failed (R164-02/03/06/07/08) | red_r1.txt |
| range-end test with src of the first round-1 commit | pre-amend | 1 failed | red_r1_range.txt |
| test_v164_aud163 + test_v163_aud162 + test_v163_time_audit + test_v162_aud161 + test_v161_aud160 + test_v160_infra_d03 | eb0a2603 | 225 passed | green_aud163.txt |
| test_v164_runner + test_v170_register + test_v163_kit_fq163 | eb0a2603 | 50 passed (16 + 15 + 19) | green_runner_register.txt |
| reviewer `rev_probe_a.py`, `rev_probe_b.py` | eb0a2603 | vs the review's candidate logs only the intended lines change: spring-gap (ZoneInfo, dateutil, Lord Howe, Apia, origin, w2l, wall arithmetic, object storage), dst() None, NaT, year 1 / 9999; these now equal the 45b4b87 log; the timing traceback is gone; all AUD163-001 / fold lines unchanged | probe_a_r1.txt, probe_b_r1.txt |
| reviewer `rev_probe_runner.py` (tools path pointed at this worktree) | eb0a2603 | only the stale `.partial` (now SEALED) and planted `retry_evil` (now reported) lines change | probe_runner_r1.txt |
| supplied probes (`rev_run_probes.py`) | eb0a2603 | identical to the review's candidate log except src path and million.py timings | probes_after_r1.txt |

No inherited test edited. Not run: full suite (brief), real display, POSIX.
Open: OWN-164-01, OWN-164-02 (revised), FREEZE163-02/03 (open until F170 wiring), R164-11 owner confirmation.
