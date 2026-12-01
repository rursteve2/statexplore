# Development state — initialize in working repository

- Accepted baseline: v1.4.0-alpha.2 / 1e6b38869cb3 (owner accepted).
- QA predecessor: alpha.2-qa.ata.1 / 8adcecc27140; initial owner online and offline pilots passed within anchor scope.
- Authorized package: W0 only. W1–W4 not authorized.
- Current HEAD / branch / dirty state: VERIFY ON START.
- Current task: W0.01.
- Exact pinned inputs and manifests: see release_pins; verify on start.
- Remaining: GEE reference adoption, observation contracts, NC and workflow/GUI qualification, independent/owner acceptance.
- Newly executed tests: NONE in this handoff preparation.
- Blockers / next task / candidate SHA / raw evidence: update at every checkpoint.
- Never request unchanged owner pilot again.

- Rev4 QA policy approved: QA4-01–06; all newly required rounds NOT_RUN. Maintain group/round/stress ledgers and scorecard; owner current computer only for Windows install/upgrade. Final Q1/Q2 NOT_RUN. No P0–P2 waivers.

## 2026-11-30 — W0 closure (directive SX-REV4-W0W1-01)
- Active directive: SX-REV4-W0W1-01 (owner, 2026-11-30): Track 1 W0 closure first; Track 2 provisional W1 (A+B)
  isolated. Overrides only the W1 timing restriction and the obsolete PF034C-R1 replacement premise of W0.03.
- Pins verified on start: Rev4 ZIP a61480a2…, alpha.2 source b9c24312…, portable b81784d2…, fixtures 959c42cc…, QA3
  source 6acc4f39…, portable c81ad4a8…, kit 50144532…, evidence e4ec45f5…, QA exe 350609a0…, worker tree 48ff6601….
- Branches: `qa/w0-closure` (from ae3db11) — candidate 18656d4 + docs; `dev/w1-ab-provisional` (from ae3db11,
  worktree E:\sx_w1_dev) — provisional 98f4ab9. Work dirs E:\sx_w0c_work (W0), E:\sx_w1_work (W1).
- W0 closure state: READY_FOR_EXTERNAL_REVIEW (qa.ata.4). Not accepted. W1 formal work blocked on external W0 GO,
  owner acceptance and recorded W1 continuation authorization. No W2.

## 2026-11-30 (late) — W0 closure qa.ata.5 (directive SX-REV4-W0W1-02 rev 1.1)
- Candidate 1907845 on qa/w0-closure (adapter 0.3.3, AUD-ATA4-01 + AUD-W0D-01..12), kit 8b54a3c3…, QA exe reused.
  Internally qualified; READY_FOR_EXTERNAL_REVIEW. Not accepted.
- Open: external review (G5), owner offline run + acceptance (G6), owner disposition of inherited application
  defects W0-D12..D14 (P2), W1 continuation authorization.
- W1 provisional: dev/w1-ab-provisional 14baf94 (W1.01 + W1.02 slice 1), independent audit W1-AUD1 GO-with-fixes
  (6 P2, 9 P3 open on the branch). Snapshot docs/w1/W1_SNAPSHOT_qa.ata.5.md.
