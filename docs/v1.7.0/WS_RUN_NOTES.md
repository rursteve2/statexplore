# WS run (v164/run): FREEZE163-02 and FREEZE163-03

Branch `v164/run` from `2f3a4ec9`. Corrective commit `7d034208` (code + tests); this notes commit follows it.
Details and the API for the v1.7.0 kit workstream: `docs/v1.7.0/v1.6.4/RUNNER_v1.6.4.md`.

## What was done
- **FREEZE163-02.** The runner-root limit is now derived from the measured deepest path of each planned stage.
  - Measured: the `v163_kit` stage writes 249 characters below the root, so the root may have at most 9 characters.
    This reproduces the 260-character path seen from `E:\sx163fq`.
  - Other stages, including the owner rounds, keep the inherited limit of 20 characters.
  - Owner-bundle rules are unchanged: bundle root 40, runner root 20.
  - Roots are normalised. Relative roots and components ending in a space or a dot are refused.
  - A verified short workspace is available for stages that no root can hold.
  - Measurement helper: `measure_assembly`.
- **FREEZE163-03.** Stage processes are now contained in a Windows Job Object (KILL_ON_JOB_CLOSE, root started
  suspended); on POSIX, a process group.
  - Only the stage tree is ever terminated.
  - Observation failures are recorded and can no longer block cleanup. Cleanup is verified before the call returns.
  - Interruption raises `StageInterrupted`. KeyboardInterrupt is re-raised with the process record attached.
  - Resume keeps every earlier attempt append-only, and each one is sealed as adverse evidence.
  - Evidence ZIPs are built from the same bytes as their manifest. Writes after sealing are reported in `late_writes`.
- The new code is version-scoped successor modules: `tools/fq170/f170_root.py` and `tools/fq170/f170_proc.py`.
  - Nothing in `tools/fq160..fq163`, `tests/runner_isolation.py` or any inherited test was changed, so no successor
    edits were needed.
  - Wiring them into runner F170 (`combined.py`, bind preflight, owner steps) is left to the v1.7.0 kit workstream, as
    planned (PLAN step 5).

## Files
- `tools/fq170/f170_root.py`, `tools/fq170/f170_proc.py` (new, standard library only)
- `tests/test_v164_runner.py` (14 tests)
- `docs/v1.7.0/v1.6.4/RUNNER_v1.6.4.md`, `docs/v1.7.0/WS_RUN_NOTES.md`

## Tests and evidence (`E:\sx_v170_work\ev\run\`)

| Run | Result | Log |
|---|---|---|
| `test_v164_runner.py` on 45b4b87 (`E:\sx7_base`, temporary copy `test_v164_runner_runws.py`, deleted afterwards; base tree left clean) | 14 failed. The boundary tests fail on the real defect: a 10-character root is accepted. | `red_45b4b87_test_v164_runner.log` |
| `test_v164_runner.py` on `7d034208` | 14 passed | `green_test_v164_runner.log` |
| Inherited `test_v163_kit_fq163.py` + `test_v163_kit_owner_bundle.py` | 23 passed | `inherited_kit163.log` |
| Depth probe (F163 assembly under an audit hook) | longest path below the fixture folder: 224 characters | `depth_probe.log`, `probe/depth_probe.py` |
| Inherited `runner.command` probe (published v1.5.1 body, qualification venv with psutil, WinError 1455 simulated) | **defect reproduced**: the whole 3-process tree kept running and writing; afterwards only the probe's own PIDs were ended | `inherited_command_probe.log`, `probe/inherited_command_probe.py` |

## Open items
- **For the v1.7.0 kit workstream.**
  - Wire the successor modules into F170.
  - Declare `STAGE_DEPTH` for every stage that runs a nested runner assembly. That includes the stage that runs
    `test_v164_runner.py`: its fixture folder `m0` gives a depth of `len('Q1\W\tmp_<stage>\m0\') + 224`.
  - Projection: one more nesting level (F170 over F163) gives a depth of 264, which no runner root can hold. The F170
    kit stage needs `short_workspace` or flatter nesting. Measure it with `measure_assembly`.
- The FREEZE163-03 tests are Windows-verified only. The POSIX branch (process group) is written but was not run here.
- Inherited combined.py also loses a blocked attempt's record on `--retry-blocked`. This is covered by `begin_attempt`
  and is not fixed in the historical runner.

## Owner questions
- None blocking. FREEZE163-02 was accepted as a P3 for v1.6.3; it is now corrected in the successor rule, which takes
  effect once F170 uses it. Please confirm that the disposition can move to "corrected in successor runner" after the
  F170 wiring and a Q1 run.
