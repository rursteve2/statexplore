# StatExplore 1.4.0-alpha.2 QA-ATA4 (tag v1.4.0-alpha.2-qa.ata.4) — W0 closure kit

**This is not a new version and not the accepted 1.4.0-alpha.2.** It is the W0 closure delivery under the owner's
directive SX-REV4-W0W1-01. Only the Application Testing Adapter's controller changes, to version 0.3.2. The QA
program is **unchanged**: keep the QA-ATA3 portable you already have (`StatExplore.exe` SHA-256
`350609a0c29b91e65a03ce810c4ee135feadd1a14bcaae07c9c67bd0be1afdcb`). If you have it, do not download it again.
W0 is **not accepted**: it now goes to the external independent review, then to the owner. Milestones C and D have not started; A+B work is
provisional, kept on a separate branch, and not in any download.

## What changed

- **AUD-ATA3-01 (P2): the strict review now gives the same verdict on every Python version.** The independent review of
  the QA-ATA3 evidence failed under Python 3.13 even though every number was within tolerance. Python 3.12 changed how
  `sum()` adds floating-point numbers, so the last digits of 30 GEE reference values changed. The controller now uses
  an explicitly specified left-to-right summation, the same arithmetic the QA-ATA3 controller used. No tolerance was
  changed and every record must still match exactly. Archives from the QA-ATA3 kit can be replayed strictly with
  `--legacy`; `--rescore` is a separate diagnostic.
- **W0-D11 (P2, new): truthful review of stopped workers.** When test workers had to be stopped at the time limit,
  the review called the run's correct "worker timeout" statements "not verified". It now reproduces them, from a
  recorded exit code and stop for every worker. The strict review also requires these records and the controller's
  own digest.
- **W0-D10 re-audit:** a worker that writes "completed" and is stopped before exiting is never counted. Real workers
  were stopped with a 2-second limit on the frozen controller: the race occurred and was labelled correctly, and no
  processes were left behind.
- The review's last line now says plainly whether all cases passed. Exit 2 still only means "completed".

## Developer results (candidate `6023e47` (controller identical to `18656d4`), frozen controller, unchanged QA exe, real display)

- Fresh owner-path run from the downloaded kit: ATA-001…008 CONTRACT_PASS and GUI_PASS, ATA-R01 REFUSAL_PASS.
  It covered 634 / 634 contract checks and 55 / 55 anchors, and the review was strictly consistent.
- Review of the same evidence under Python 3.11 and 3.13 and with the frozen controller: identical.
- Adapter tests: 156 / 156, none skipped. Stress SR04 / SR02 / SR08: PASS.
- Independent audits (Fable): the design audit found 7 issues, all fixed. The final audit gave GO-with-fixes, and those fixes are in this release (`docs/w0/closure/FABLE_AUDITS.md`).

## Owner check (after the external reviewer's intake approval)

1. Check the kit ZIP's SHA-256, for example `certutil -hashfile StatExplore-1.4.0-alpha.2-QA-ATA4-Pilot-Kit.zip SHA256`.
2. Extract it next to the extracted QA-ATA3 portable. Keep the three accepted archives in that folder, its parent folder or Downloads.
3. Disconnect the network and double-click `Run_ATA_Pilot.cmd`.
4. Expected: exit 2 and `REVIEW: STRICT_REPLAY CONSISTENT … All cases pass.`
5. Return `results\ATA_Pilot_*.zip`, `*.review.txt` and `launcher_*.log`.

## Files

| File | SHA-256 |
|---|---|
| StatExplore-1.4.0-alpha.2-QA-ATA4-Pilot-Kit.zip | `fb7f902242cc696bef8c90bd6db6128f847e7cbbf05e07bff1cc0c438ec39acf` |
| StatExplore-1.4.0-alpha.2-QA-ATA4-Evidence.zip | see SHA256SUMS-1.4.0-alpha.2-QA-ATA4.txt |
| statexplore-1.4.0-alpha.2-QA-ATA4-source.zip | see SHA256SUMS-1.4.0-alpha.2-QA-ATA4.txt |
| QA program (unchanged, not re-uploaded): StatExplore-1.4.0-alpha.2-QA-ATA3-portable.zip | `c81ad4a89f083dc3e0253fb59d2a232ae96d064b30a491c9c0e840ebf7610e87` |
| QA_BUILD_SHA256SUMS.txt in the kit | `48ff6601e84020537c182f56919de704feeb4a4b46a9633ab1f34cd789c1d8a0` |
