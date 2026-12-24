# Runner corrections v1.6.4 (FREEZE163-02, FREEZE163-03): successor API for runner F170

Internal v1.6.4 corrections; never released separately. Commit `7d034208` (branch `v164/run`, from `2f3a4ec9`).
Historical runners are unchanged: `tools/fq160..fq163`, the published v1.5.1 runner body (`runner.py`, `combined.py`)
and the bound F163 runner used for the published v1.6.3 evidence. The fixes are version-scoped successor modules in
`tools/fq170/` (standard library only) for the v1.7.0 kit workstream to wire into runner F170.

## FREEZE163-02: runner-root limit derived from each stage (`tools/fq170/f170_root.py`)

Cause (measured, `ev/run/depth_probe.log`): the `runner` fixture of `tests/test_v163_kit_fq163.py` assembles the runner
through nested scratch folders. During that assembly the deepest temporary path below the fixture folder has 224
characters (`_f162_assembly\_f161_assembly\_f160_assembly\_f151_extract\StatExplore-1.5.1-Qualification-Runner\historical_docs\F140\...\SX_F140_Q1_..._0091b1af.zip`).
The stage puts that folder at `<root>\Q1\W\tmp_v163_kit\fq1630\`, which adds 25 characters, so the stage writes 249
characters below the root. The full path is root + `\` + 249, and Windows allows at most 259. The root can therefore have
at most 9 characters. With `E:\sx163fq` (10 characters) the path was 260 characters, which is the v1.6.3 Q1 failure.
The inherited rule (20 characters for every stage) accepted that root.

Rule: for every planned stage with a measured depth `d` (`STAGE_DEPTH`), `len(root) + 1 + d <= 259`. A drive root
already ends in a separator, so the `+ 1` does not apply to it. Every root also obeys the inherited general limit of 20
characters (`GENERAL_ROOT_MAX`). Roots are first normalised to the absolute Windows form without a trailing
separator. Relative roots are refused. Components ending in a space or a dot are also refused, because Windows strips
them and the folder used would differ from the folder checked. Spaces inside a name are allowed and counted.

| API | Use in F170 |
|---|---|
| `root_problem(root, stages, depths=None)` | preflight (in place of `f163.root_length_problem(ROOT)` in `combined.py`): pass the selected stages of the round |
| `root_limit(stages)` -> `(limit, stage)` | text for README, owner steps and the bind preflight: `v163_kit` gives 9, other stages give 20 |
| `stage_depth_of(round, stage, fixture_dir, rel_len)` | depth from a measurement |
| `measure_assembly(tools_dir, module, f151_zip, out)` | measures the deepest path an assembly opens or creates, transient folders included, using an audit hook in a fresh interpreter |
| `short_workspace(depth, bases, name=None)` | a fresh folder for a stage that no root can hold, checked by writing and removing a real file of exactly the full depth |

Owner bundle rules are separate and unchanged: bundle root at most 40 characters and runner root at most 20
(`mk_owner_bundle_f163.py`). The owner rounds (PERF, PERFNEW, OFFLINE) have no declared depth, so their limit stays 20.

**Projection for F170 (not a measurement).** An F170 runner fixture that nests one more level (`_f163_assembly\`, 15
characters) would have depth 25 + 239 = 264, more than any root can hold. The v1.7.0 kit stage must do one of these:
(a) assemble in `short_workspace(...)`, (b) shorten the nesting, for example by extracting the predecessor runner flat,
or (c) declare the measured depth and refuse. Measure it with `measure_assembly` and add every stage that runs a nested
assembly to `STAGE_DEPTH`. The test files for those stages are `test_v163_kit_fq163.py`, `test_v164_runner.py` (fixture
folder `m0`, depth `len('Q1\W\tmp_<stage>\m0\') + 224`) and the F170 kit test.

## FREEZE163-03: interruption, cleanup, recovery, sealing (`tools/fq170/f170_proc.py`)

Inherited defects:
- `runner.command` reproduced with the published v1.5.1 body (`ev/run/inherited_command_probe.log`). It only catches
  `psutil.Error`. An `OSError` such as WinError 1455 raised during observation escapes. The cleanup handler then
  observes again and fails again, so the whole stage tree, root included, keeps running and keeps writing.
- `package_evidence` hashes the files first and zips them afterwards. A late writer therefore produces a package whose
  own SHA256SUMS does not verify.
- `--retry-blocked` overwrites the session record of the blocked attempt.

| API | Behaviour |
|---|---|
| `run_tree(args, log, cwd, env, timeout, *, stop=None, poll=0.2, grace=3.0, fault=None)` | Replaces `runner.command`. The root starts suspended, is put in a fresh Job Object (KILL_ON_JOB_CLOSE, no breakaway) and is then resumed. On POSIX it gets a new session or process group instead. Cleanup is `TerminateJobObject` / `killpg` of that tree only. Observation errors are recorded, and 25 consecutive errors interrupt the stage. Cleanup is verified (0 active processes) before the call returns. The inherited result keys are kept: `exit`, `timeout`, `elapsed_s`, `owned_descendants_remaining_before_cleanup`. New keys: `containment`, `interrupted`, `tree_pids_seen`, `observation_errors`, `remaining_after_cleanup`, `observed_peak_job_commit_bytes`. |
| `StageInterrupted(reason, process)` | Raised for `OPERATOR_STOP`, `OBSERVATION_FAILURE` or `RUNNER_EXCEPTION` after the cleanup is verified. A `KeyboardInterrupt` is re-raised with `.sx_process` attached. A timeout returns the record (`timeout=True`), as before. `ContainmentFailure` is raised if the tree survives cleanup. |
| `begin_attempt(stages, name, e)` | Resume: returns `None` for a completed stage, which is never re-run. Otherwise it appends the earlier attempt to `prior_attempts` (append-only), seals that folder if the runner died before sealing it, and opens a fresh `retry_<hex>` folder. |
| `finish_attempt(stages, name, result, d, e)` | Records the result. A blocked or interrupted attempt is sealed as adverse evidence (`ATTEMPT.json` + `ATTEMPT_SHA256SUMS.txt`). |
| `verify_attempts(e, stages)` | Re-checks every preserved attempt folder against its seal and against the session record. |
| `seal_evidence(e, dst)` | Replaces `package_evidence`. Each file is read once, so the manifest and the ZIP contain the same bytes. The ZIP is verified, published atomically and never written over an existing one. Changes made after sealing are listed in `late_writes` and in `<zip>.seal.json` (`SEALED_LATE_WRITES_DETECTED`). |
| `verify_sealed(zip)` | The inherited `verify_manifest` rule. |

Wiring for F170 `combined.py`:
1. `d = begin_attempt(s['stages'], name, e)`; skip the stage when the result is `None`.
2. Run the stage with `run_tree` everywhere `r.command` was used.
3. On `StageInterrupted`, store `{'status': 'BLOCKED_OR_INTERRUPTED', 'error': ..., 'process': x.process}` with
   `finish_attempt`. On a normal result, also use `finish_attempt`.
4. At the end, call `seal_evidence(e, results/...)` and keep the seal record in the session.

The stage-depth preflight is described in the previous section.

## Tests

`tests/test_v164_runner.py` has 14 tests:
- Boundary roots of 8, 9 and 10 characters for `v163_kit`, with and without spaces.
- The general limit of 19, 20 and 21 characters without the kit stage, the owner rounds, and the unchanged owner-bundle
  limits.
- Root normalisation.
- The exact rule and the F170 projection.
- The verified short workspace.
- The declared depth compared with a measured assembly (needs the published v1.5.1 runner ZIP; declared skip otherwise).
- Operator stop, observation failure (WinError 1455), KeyboardInterrupt and timeout. Each one is checked for: the tree
  is dead, an unrelated control process is still alive, and no heartbeat changes afterwards.
- Descendants left after a normal exit.
- Interrupt, then seal, then resume, then pass, then seal again (the first package unchanged, the adverse attempt inside
  the second package, tamper detection).
- Resume after the runner died.
- A late writer is reported and the ZIP stays consistent.

On 45b4b87 all 14 fail. The boundary tests fail on the real defect: a 10-character root is accepted. The others fail
because no successor exists. On 7d034208 all 14 pass. The inherited `test_v163_kit_fq163.py` and
`test_v163_kit_owner_bundle.py` pass unchanged (23).
