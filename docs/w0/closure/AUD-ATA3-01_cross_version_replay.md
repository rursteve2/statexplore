# AUD-ATA3-01: strict evidence replay across Python versions

Directive SX-REV4-W0W1-01, section 4.1. Severity: **P2** (confirmed). A verifier compatibility defect: the
scientific verdicts were right on every runtime, but the strict reviewer could not replay the archived evidence
under Python 3.13. It blocks W0 regardless of severity.

## Reproduction (original QA-ATA.3 reviewer, unmodified)

| Item | Value |
|---|---|
| Reviewer source | worktree of `5f77a7415b9413285a7607c995fbf24d242a46d2` (QA-ATA.3 kit commit), clean |
| Archive | `ATA_Pilot_20261130_122223_a30a5377.zip`, extracted (only this member) from `StatExplore-1.4.0-alpha.2-QA-ATA3-Evidence.zip` (SHA-256 `e4ec45f5…`), member path `…/owner_kit_dry_run/kit_5f77a74/…`; SHA-256 `03f9ddebf2a81284e9d46317d594e9192f7f2f24e4f6c0075b433f6961f3324a` (matches the directive) |
| Fixtures | `StatExplore_Permanent_Fixtures_v0.16.0.zip`, SHA-256 `959c42cc…60f7` |
| Contract / SUP-1 hashes in the archive | `7d3f0337…04a8` / `139ddc0d…3ea4` (match the directive) |
| Command | `python -X utf8 controller\review.py <archive> <fixtures> --worker-sha 350609a0…afdcb --worker-tree-sha 48ff6601…a8d0` |
| Python 3.11.1 (MSC v.1934, Windows 10 19045, AMD64) | JSON review, 55/55 anchors, CLI exit 2, empty stderr |
| Python 3.13.9 (MSC v.1944, Windows 10 19045, AMD64; python.org embeddable, SHA-256 `91d828c2…402a`) | `ValueError: claimed anchor checks inconsistent with raw evidence`, exit 1 |

Raw stdout/stderr: `logs/aud01_orig_py311.*`, `logs/aud01_orig_py313.*` in the evidence archive.

A field-level diagnostic (the reviewer's own `evaluate`, claims compared record by record; `diag/dump_checks.py`)
found **62 differing fields, all in the 30 ATA-008 PF034C records** (`expected`, `abs_error`, `allowed_error`, and
the controller-computed `observed` of `score_zero.*`). The 25 frozen anchors, every contract check, every
`log10` value and every status were identical. Python 3.14.4 on Linux (glibc) gave the same 62 differences as
3.13 on Windows, i.e. the cause is the interpreter, not the C runtime.

## Root cause

`qa/ata_adapter/controller/pf034c.py` reduced every sum (X'X, X'y, residual sums, score, cluster meat, QL, CIC
trace, matrix products) with the built-in `sum()`. CPython 3.12 changed `sum()` of floats from left-to-right
double addition to compensated (Neumaier) summation (`sum([0.1]*10)` is `0.9999999999999999` on 3.11 and `1.0`
on 3.13). The frozen kit controller runs CPython 3.11, so archives carry 3.11 last digits; any 3.12+ reviewer
recomputes slightly different expected values and errors (e.g. initialised scale `11.95413584854234` vs
`11.954135848542336`, QIC `17224.995377310177` vs `17224.99537731017`) and the exact `checks.json` comparison fails.
The differences are 10^9 times smaller than the frozen tolerances; no verdict changed.

## Correction (controller 0.3.2, ATA-ARITH-1)

Preferred option of the directive: an explicitly specified deterministic algorithm, not a tolerance.

* `pf034c._seqsum`: explicit left-to-right IEEE-754 double summation, the exact operation of CPython <= 3.11
  `sum()` for an all-float sequence starting at 0. Every reduction uses it; `x ** 2` (C `pow`) became `x * x`.
  Every remaining operation is a single correctly rounded IEEE operation (+ - * / abs) or `repr()` (shortest
  round trip), neither of which depends on the interpreter version. The only libm function on any scored path
  is `math.log10` (observed p values); it gave identical results on Windows UCRT (3.11, 3.13) and Linux glibc
  (3.14) for all evidence here, and any future platform difference fails strict replay (closed), never passes.
* Nothing else changed in scoring: same contract (`ATA-CONTRACT-1.3`, unchanged CSV and SUP-1 hashes), same
  frozen tolerances, exact `checks.json` and summary equality kept. No `isclose`, no rounding, no reproducibility
  allowance, no claimed value trusted.
* Review modes (`review.py`, also `ATA_Controller.exe review`):
  * `STRICT_REPLAY` (default): archive of adapter 0.3.2 under the same contract; exact equality.
  * `LEGACY_STRICT_REPLAY` (`--legacy`): archive of adapter 0.3.1 under the identical contract and SUP-1 hashes;
    the same exact equality. Valid because 0.3.1's frozen controller ran CPython 3.11, whose `sum()` is
    ATA-ARITH-1. Reported as legacy; a strict review without `--legacy` rejects a 0.3.1 archive and says why.
  * `DIAGNOSTIC_RESCORE` (`--rescore`): unchanged purpose; never a strict consistency claim.
  * Structured output: `mode`, `archive_adapter`, `consistent_with_claimed_summary`, `a1_status_counts`,
    `a3_status_counts`, `all_cases_pass`, and one `REVIEW:` line. Exit codes 2 (claims match) / 3 (claims differ) /
    1 (archive rejected) / 64 (usage error) for both entry points; exit 2 is never an acceptance verdict.
    (`review.py` used to exit 2 on an argparse usage error, the same code as "completed"; fixed.)
* `pf034c._num`: native GEE values must be JSON numbers; `float()` used to coerce strings and booleans.

## Results

| Run | 3.11.1 | 3.13.9 |
|---|---|---|
| Original reviewer, QA3 archive | 55/55, exit 2 | **ValueError, exit 1** (red) |
| Corrected reviewer `--legacy`, QA3 archive | LEGACY_STRICT_REPLAY CONSISTENT, 55/55, 8 CONTRACT_PASS + R01, A3 8 GUI_PASS | identical (green) |
| Corrected reviewer strict, QA3 archive | rejected: written by 0.3.1, use `--legacy` | same |
| Field diff of recomputed vs archived records | 0 | 0 (3.14 Linux: 0) |

Permanent tests: `qa/ata_adapter/tests/test_xver.py` (XVER-00 .. XVER-07), run under 3.11 with the reviewer
spawned on every interpreter in `ATA_XVER_PYTHONS` (3.11.1 and 3.13.9) and on the frozen `ATA_Controller.exe`.
Owner machines need no Python: the frozen controller carries its own runtime.
