# Unified permanent fixture runner v0.17.0

Successor of the PF055_085 prototype, which stays byte-identical in `PF055_085/runner/`. `run_fixtures_v0170.py`
verifies the archive (unique complete top-level manifest, every SHA-256), loads the prototype from the verified archive
bytes and uses JOBS = prototype JOBS (unchanged) + one job per PF086-104 case (`cases_v0170.json`). Standard library
only; no installation, no network; only run trusted archives.

```
python run_fixtures_v0170.py <library.zip>                          # inspect: integrity + plan, nothing executed
python run_fixtures_v0170.py <library.zip> --family                 # plan for PF086-104 incl. exact oracle commands
python run_fixtures_v0170.py <library.zip> --release 1.5.0          # PF001-044 (prototype bounds) + PF086-104
python run_fixtures_v0170.py <library.zip> --family --execute --rscript <.../bin/x64/Rscript.exe> \
    --applib <R library with mice 3.20.0> --reflib-r <R library with norm, naniar, mitml> \
    --reflib-py <folder containing mpmath> --out <new folder>
```

New-family adapter (`v0170_oracle`): for every oracle step the archive is unpacked into a new work folder in the
provisional `tests/fixtures/v150` layout, the compared output files are deleted from the work copy (a script that does
not write its output fails; an archived copy can never pass for a regenerated one), the archived generator / oracle
commands run in order (R with `--vanilla` and the given libraries; Python with `-s -B`), and each regenerated file is
compared with the archived file: `exact` = byte-identical or, after parsing, every number and string identical;
`{rel, abs}` = the case's tightest declared numeric tolerance; `info` = reported, not gating. Generators run into an
empty folder and every produced file must be byte-identical to its archived counterpart. Step status: PASS, REVIEW
(captured R warnings), FAIL (non-zero exit or mismatch), BLOCKED (process unavailable / timeout). A case without
an oracle step is NOT_RUN with its reason. Logs are written with the work folder, libraries and interpreters replaced
by tokens (`<OUT>`, `<APPLIB>`, ...).

Outputs: `summary_cases.csv`, `summary_steps.csv`, `comparisons.csv`, `environment.txt`, `steps/<step>/log_NN.txt`
and `steps/<step>/comparison.csv`. Historical groups (PF001-085) run through the prototype's own `execute` with its
documented REVIEW / BLOCKED semantics; they were not re-run for v0.17.0.

A PASS reproduces an archived reference with its own scripts. It is not application acceptance.

`test_runner_v0170.py` (unittest, no R) checks the manifest rules, the JOBS table, comparison semantics and the
fail-closed handling of missing outputs on synthetic archives.
