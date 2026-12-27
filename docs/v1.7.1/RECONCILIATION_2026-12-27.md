# v1.7.1: evidence reconciliation after publication

27 December 2026. Answers the four evidence requests of the independent audit of v1.7.1. This page **adds** to the records of commit `9e8d4afb`; the registers, test outputs and
published files of v1.7.1 are unchanged. Where a register still says "pending", the table in section 1 names the dated decision or review that answers it.

**Overall acceptance of v1.7.1 by the owner is still open.** Real Excel and matched timing are PENDING; the owner's offline test is OWNER_DEFERRED. None of them is a pass.

## 1. Pending fields and what answers them

| Record of `9e8d4afb` | Field as recorded | State today | Basis |
|---|---|---|---|
| Gate register G0, G1, G2, G3, G5, G6 | `PENDING_REVIEW (completion review)`, `PENDING:G…` | **reviewed: GO** on 27 December 2026 | completion review, section 2 |
| Gate register G4 | `PENDING_OWNER` | unchanged: Excel and timing pending, offline deferred | no owner run has been recorded |
| Tracker V171-12, -13, -14 | PASS | agrees with the gate register once G0 to G6 are read with this page | completion review |
| Tracker V171-15 | PENDING | unchanged | target and protocol are now confirmed, the runs are not done |
| Tracker V171-16 | OWNER_DEFERRED | unchanged | OWN-171-05 |
| Tracker V171-17 | PENDING | unchanged | publication (OWN-171-20) is separate from acceptance |
| Decisions PERF171-C1 | open owner question | **answered:** the published v1.7.1 portable, SHA-256 `bd150adc…f683c` | owner, 27 December 2026 (OWN-180-01) |
| Decisions PERF171-C2 | open owner question | **answered:** the v1.6.3 block is not run | owner, 27 December 2026 (OWN-180-02) |
| Decisions INT-171-01 to -05, older carried items | proposed | unchanged: not ratified | – |
| Raw suite reconciliation | four open deviations | unchanged: accepted deviations, not passes | OWN-171-11 (NUM-3), OWN-171-18 (NUM-7), both later than the raw file |

The owner bundle was sealed before the answers to PERF171-C1 and -C2. Its instructions therefore still say "to be confirmed". The bundle is not changed, so that its hash stays the recorded one; the delivery note carries the answers.

## 2. Completion review: attestation

| | |
|---|---|
| File | `REVIEW_COMPLETION.md`, private; its SHA-256 `3e54d272f852dee58b4639819d18de10b4948fdc8f4658ea208e04214bda31d5` is the value in gate G6 |
| Subject | build `ce067660`, records heads up to `e4779ab1`, and in its closing section the record changes up to the decision OWN-171-21 |
| First verdict | HOLD, with one condition: the owner's own decision on CR-1 |
| Final verdict | **GO**, 27 December 2026, after the owner accepted CR-1 as a documented limit (OWN-171-21) |
| Findings | no open P0, P1 or P2. CR-1 (P3) accepted by the owner; CR-2 to CR-8 (P4) are corrected wording or observations |
| Not done by the reviewer | the long runs were read, not repeated; the three owner checks were outside the review |

The reviewer was a separate AI agent of the development side with no part in writing the code. This is not the independent audit, which is a separate document.

## 3. Q1 and both Q2 archives

The map from the sealed originals to the public copies is in [Q_LEDGER_v1.7.1.md](Q_LEDGER_v1.7.1.md), including the first Q2, which is kept but not used as the round of record.

## 4. Exceptions that stay

| Id | State |
|---|---|
| NUM-3, NUM-7 | accepted open deviations; the four tests stay strict expected failures |
| CR-1 | accepted limit; correction and verification planned for v1.8.0 |
| NUM-1 | robust CFI, TLI, NNFI and RNI stay withheld for WLSMV models with several groups |
| Notices on stored v1.7.0 results | stay |

## 5. AUD171-001 on Windows

**Confirmed**, with the source and with the program code taken from the published `StatExplore.exe`: at a predictor mean of exactly ±2,000 standard deviations, 2 of 7 sample sizes proceed (111 and 571 rows) and 5 are refused, for both signs, with
and without groups, and with missing rows. ±1,999 is always accepted and ±2,001 always refused. The results of fits that proceed at the limit agree with the same data centered at zero, so **no wrong result was found** and the proposed severity P3 is not raised.

One observation of the same kind was added: at the limits that are published as included (outcome mean 1,000,000 SD, SD 0.0001 and 10,000,000), data exactly on the limit are sometimes refused. The numbers, the proposed rule and the tests
are in the [v1.8.0 plan](../v1.8.0/PLAN_v1.8.0.md), section 3. The published notes say "refused from 2,000"; until the correction, center a predictor that lies near the limit.

No application file has to change before the timing begins.
