# Work package stop report — W0 closure qa.ata.5 (directive SX-REV4-W0W1-02 rev 1.1)

Template kept as `STOP_REPORT_template.md`; previous: `STOP_REPORT_qa.ata.4.md`.

- **Package / build / candidate:** W0 closure; adapter 0.3.3; candidate `1907845ce41abd5a4baf9b67b989c063c681bf88`
  (`qa/w0-closure`), tag `v1.4.0-alpha.2-qa.ata.5`; kit `StatExplore-1.4.0-alpha.2-QA-ATA5-Pilot-Kit.zip`
  `8b54a3c382af4c5b4161f956c0372a9a1c4758361b507c9ab0627d707e17dab6`; frozen controller digest `3d8e8bb0…`.
- **Accepted predecessor and artifacts:** alpha.2 `1e6b388` (source `b9c24312…`, portable `b81784d2…`, fixtures
  `959c42cc…`); QA exe `350609a0…` in QA-ATA3 portable `c81ad4a8…` (reused, build inputs unchanged since `cd0fbfe`).
- **Owner authorization:** SX-REV4-W0W1-02 rev 1.1 (2026-11-30) incl. DP-01..DP-04 (`STANDING_POLICIES.md`).
- **Decisions / configurations completed:** AUD-ATA4-01 design (DECISION_LOG W0D-PROC); Q01 / Q03 / Q04 unchanged.
- **Mandatory cases declared / executed / pass / fail / blocked / review / not run / N/A / deferred:** 9 / 9 / 9 / 0 / 0 /
  0 / 0 / 0 / 0 (8 pilots + refusal); adapter tests 211 / 211 / 211 / 0 / 0 / 0 / 0 / 0 / 0; W0-PROC 14 / 14 executed.
- **Negative controls and anchors:** NC01–22, XVER-00..07, W0-PROC-01..14, AUD-W0D-01..12 regressions; 55 / 55 anchors.
- **Scope:** developer PC (Windows 10 19045), frozen QA exe and frozen controller, real display, network connected;
  owner offline run pending; clean machine / VM not qualified (owner-approved deferral); physical DPI not run.
- **Native / display / replay evidence:** 634 contract checks, 573 display observations (473 + 100 by design), 578
  GUI-path checks; strict replay identical on 3.11.1, 3.13.9 and the frozen controller.
- **Performance / provenance:** SR02 70.4 / 69.5 s, 470.6 MB peak; build-input diff `cd0fbfe..1907845` empty; ancestry
  verified; kit built from a clean LF worktree of the candidate.
- **Gates:** RELEASE_GATES.md (qa.ata.5 section); raw evidence `E:\sx_w0d_work` (public subset in the Evidence ZIP).
- **Independent audit findings and corrective commits:** AUD-W0D-01..06 (aud1, C1) → fc29f70; 07..10 (aud2) →
  fb965be; 11..12 (aud3) → 1907845; aud4 GO with no open findings.
- **External reviewer verdict:** PENDING.
- **Unverified / unsupported, gaps:** evidence not authenticated (labels, not signatures); `--legacy` limited to four
  pinned archives; taskkill return codes not recorded; A2 beyond the inherited suite, A4, clean machine, DPI not in W0.
  **Inherited application defects W0-D12..D14 (P2) OPEN — owner disposition requested.**
- **Owner action:** after external GO: one offline run of the QA5 kit with the existing QA-ATA3 portable (W0_REPORT §7);
  return the results ZIP, review text and launcher log; decide W0-D12..D14.
- **Recommendation:** GO for external review (controller candidate internally qualified); HOLD W0 acceptance for G5,
  G6 and the W0-D12..D14 disposition. W1 integration / formal qualification needs continuation authorization.
- **QA rounds / audits:** QA_ROUND_LEDGER W0D-R0001..R0006; audits aud1..aud4 on the exact candidate SHAs.
- **Stress inventory:** STRESS_RUN_REGISTER w0d_sr04_c4, w0d_sr02_c4, w0d_sr08_c4 (+ invalidated C1 / C2 samples).
