# W1 (Alpha.3, Milestones A+B) — provisional status snapshot at the W0 qa.ata.5 delivery

**Checkpoint:** W0 consolidated delivery (directive SX-REV4-W0W1-02 §6, DP-04). **Everything here is PROVISIONAL:** built
on the unaccepted W0 baseline, not qualified, not merged into W0 or `main`, not released, not packaged in any download.
No formal W1 gate is claimed. No C+D work.

| Item | Value |
|---|---|
| Branch | `dev/w1-ab-provisional` (separate worktree), never merged into `qa/w0-closure` / `main` (verified by the independent auditor: no tag or W0 branch contains its commits) |
| HEAD | `14baf94082bd7d60d9a3db33041b57a1100afdfe` (code = `439c2a6`; `14baf94` changes only the ledger) |
| Base | `ae3db11` (application `src` identical to the W0 candidate's; reconcile docs at integration) |
| Detailed ledger | `docs/w1/W1_PROGRESS_LEDGER.md` on the branch (per-group scope, red/green evidence, internal audit log, DP-01..04) |

## Group status

| Group | Status | Commits | Tests (provisional) | Independent audit |
|---|---|---|---|---|
| W1.01 registry, contracts, identities | **IN_PROGRESS — corrections required** (implementation complete; independent audit W1-AUD1: GO-with-fixes) | 98f4ab9, 7a583f0 | see below | W1-AUD1 found P2 W1-AUD-03 (stored typed records refused after registry metadata changes), W1-AUD-06 (code-export parity not enforced on the single-result bundle surface) + P3s |
| W1.02 existing methods (slice 1: C01–C04 t-tests) | **IN_PROGRESS — corrections required** (GO-with-fixes) | 439c2a6 | see below | P2 W1-AUD-01 (d / g CI at large t, inherited), W1-AUD-02 (C01 estimand label), W1-AUD-04 / -05 (side effects of the W1-DEF-01 fix) + P3s. C01–C04 t, df, p (one- and two-sided) and CI independently verified against SciPy to 1e-9 |
| W1.03 categorical / nonparametric / equivalence | NOT_STARTED | — | — | — |
| W1.04 robust SE and bootstrap | NOT_STARTED | — | — | — |
| W1.05 Poisson, NB2, quasi-Poisson, Gamma | NOT_STARTED | — | — | — |
| W1.06 effect-size library | NOT_STARTED | — | — | — |
| W1.07 Research Design and assumptions | NOT_STARTED | — | — | — |
| W1.08 comparisons, missingness, teaching, code, plots | NOT_STARTED | — | — | — |
| W1.09 persistence, recovery, interface | NOT_STARTED | — | — | — |
| W1.10 combined A+B qualification | NOT_STARTED (only after W0 acceptance, integration and authorization) | — | — | — |

No completion percentage is claimed.

## Test and audit rounds

| Round | Result | Evidence (`E:\sx_w1_work`) |
|---|---|---|
| W1 tests on 439c2a6 | 78 passed, 6 skipped (by design) | `logs/w1_e3.txt` |
| Red runs | new W1.01 tests on 98f4ab9: 34 failed; W1.02 tests on 7a583f0: 11 failed (4 controls passed) | `logs/w1_red_*` |
| Pinned full regression (snapshot = 439c2a6, verified byte-identical, 231 files) | g1 122 passed / 6 skipped; g2 222 passed; attempt-1 g3 aborted for the W0 stress window; g3–g6 rerun by the coordinator on the same snapshot (finished after the W0 publication): g3 548 passed / 234 skipped, g4 84 passed, g5 87 passed, g6 46 passed / 1 skipped — **0 failed**. The 235 skips match the reconciled historical set (pandas-2-only, declared no-op controls, screenshot capture) by count; a per-ID reconciliation is due at the next checkpoint | `logs/pin_439c2a6_g1..g2.txt`, `logs/pin3_439c2a6_g3..g6.txt` |
| Independent audit W1-AUD1 (separate agent and checkout at 14baf94) | GO-with-fixes for W1.01 and W1.02 slice 1: 6 P2, 9 P3 | `audit1/W1_AUDIT1_REPORT.md` |

## Material items escalated to the owner (with the W0 delivery)

Three **inherited** application defects of the accepted alpha.2 baseline were found by W1 work and independently
reproduced on the W0 line (same source as the reused QA exe). None touches a W0 pilot case or the W0 controller.
They are registered as W0-D12..D14 in `docs/w0/ledger/DEFECT_REGISTER.csv`; disposition is an owner decision (see
the W0 report, section 9):

- **W0-D12 / W1-DEF-01 (P2):** a one-column dataset with missing values: the worker CSV writes `""`; R then fails for
  numeric columns and **silently drops the rows** for text columns. Provisionally fixed on the W1 branch; the fix has
  side effects found by the audit (W1-AUD-04/-05) that must be corrected first.
- **W0-D13 / W1-DEF-02 (P2):** NaN / ±inf `mu` and NaN `conf` pass option validation and reach R. Provisionally fixed
  on the W1 branch.
- **W0-D14 / W1-AUD-01 (P2):** one-sample and two-sample Cohen's d / Hedges' g confidence intervals (effectsize via R
  `pt(ncp=)`) are inaccurate once a bound's noncentrality exceeds about 37.6 — the same class as the W0-Q01 paired
  d_z decision, which fixed only d_z. Not yet fixed.

## Next dependency

Correct the W1-AUD1 P2 findings (red/green regressions) and have them re-audited; then W1.02 C05–C10. Formal W1 work
(contract re-freeze, R0–R11 rounds, integration with the accepted W0 adapter) waits for external W0 verification,
owner acceptance and explicit continuation authorization.
