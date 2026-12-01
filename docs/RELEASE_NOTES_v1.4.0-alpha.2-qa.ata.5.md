# StatExplore 1.4.0-alpha.2 QA-ATA5 (tag v1.4.0-alpha.2-qa.ata.5) — consolidated W0 closure kit

**This is not a new version and not the accepted 1.4.0-alpha.2.** It is the consolidated W0 delivery under the owner's
directive SX-REV4-W0W1-02 rev 1.1. Only the Application Testing Adapter's controller changes, to version 0.3.3. The QA
program is **unchanged**: keep the QA-ATA3 portable you already have (`StatExplore.exe` SHA-256
`350609a0c29b91e65a03ce810c4ee135feadd1a14bcaae07c9c67bd0be1afdcb`); do not download it again. W0 is **not accepted**:
it goes to the external independent review, then to the owner. Alpha.3 work is provisional, on a separate branch, and
not in any download. No Milestone C or D work.

## What changed

- **AUD-ATA4-01 (P2): process records fail closed.** The QA-ATA4 review accepted a worker or GUI process record set to
  JSON null as if it were an old archive without records, and reported "All cases pass". Every record is now checked
  (type, fields, exit code, kill, reason, and agreement with the status file); a missing, null, malformed or
  contradictory record is reported as `EVIDENCE_INVALID`, never as a pass and never as an ordinary failure.
- **Independent audit corrections AUD-W0D-01..12 (P3):** historical replay (`--legacy`) accepts only the four
  historical archives it exists for, pinned by SHA-256; a claim that differs from the recomputation keeps the
  recomputed outcome and is never "all pass"; a worker that could not start is recorded and replays truthfully;
  failure details no longer contain the evidence folder path; the controller owns `process.json` exclusively.
- The kit launcher ends with `PILOT OUTCOME:` (green only when every case passed and the review reproduced every claim).
- Unchanged: references, tolerances, contract ATA-CONTRACT-1.3, scoring arithmetic, Q01 / Q03 / Q04, D01–D11.

## Developer results (candidate `1907845`, frozen controller, unchanged QA exe, real display)

- Fresh owner-path run from the kit: ATA-001…008 CONTRACT_PASS and GUI_PASS, ATA-R01 REFUSAL_PASS; 634 / 634 contract
  checks, 55 / 55 anchors; strict review consistent; PILOT OUTCOME green.
- The same review on Python 3.11, 3.13 and the frozen controller: identical.
- Adapter tests 211 / 211, none skipped. Forced termination (SR04) and repeat / recovery runs (SR02, SR08): PASS, no
  leftover processes.
- Independent internal audits: four rounds on the exact candidate commits (about 1,000 adversarial runs); final
  verdict GO with no open findings.

## Owner decision requested

Three older defects in the alpha.2 program (P2, not in any W0 test case) were found during Alpha.3 work and confirmed
on the W0 line (W0-D12..D14: one-column datasets with missing values, non-finite t-test options, Cohen's d / Hedges' g
intervals at very large effects). Choose: a corrective QA program build now, or fix them in Alpha.3 (developer
recommendation). See `docs/w0/W0_REPORT.md` section 9.

## Owner check (after the external reviewer's GO)

1. `certutil -hashfile StatExplore-1.4.0-alpha.2-QA-ATA5-Pilot-Kit.zip SHA256` must equal
   `8b54a3c382af4c5b4161f956c0372a9a1c4758361b507c9ab0627d707e17dab6`.
2. Extract it next to the extracted QA-ATA3 portable; keep the three accepted archives in that folder, its parent or
   Downloads.
3. Disconnect the network and double-click `Run_ATA_Pilot.cmd`.
4. Expected: exit 2, `REVIEW: STRICT_REPLAY CONSISTENT … All cases pass.` and a green `PILOT OUTCOME: all cases pass …`.
5. Return `results\ATA_Pilot_*.zip`, `*.review.txt` and `launcher_*.log`.

## Assets

| File | SHA-256 |
|---|---|
| StatExplore-1.4.0-alpha.2-QA-ATA5-Pilot-Kit.zip | `8b54a3c382af4c5b4161f956c0372a9a1c4758361b507c9ab0627d707e17dab6` |
| StatExplore-1.4.0-alpha.2-QA-ATA5-Evidence.zip | see SHA256SUMS-1.4.0-alpha.2-QA-ATA5.txt |
| statexplore-1.4.0-alpha.2-QA-ATA5-source.zip | see SHA256SUMS-1.4.0-alpha.2-QA-ATA5.txt |
| QA program (unchanged, not re-uploaded): StatExplore-1.4.0-alpha.2-QA-ATA3-portable.zip | `c81ad4a89f083dc3e0253fb59d2a232ae96d064b30a491c9c0e840ebf7610e87` |
