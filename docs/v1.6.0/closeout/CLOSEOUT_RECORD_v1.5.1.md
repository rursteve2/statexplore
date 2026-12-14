# StatExplore v1.5.1 — closeout record (owner directive of 2026-12-14, actions 1–7)

Date 2026-12-14 | Prepared by the v1.6.0 closeout workstream (developer-side; records and post-build tooling only) |
Authority: `StatExplore_v1.5.1_Owner_Ratification_and_Closeout.md` (SHA-256
`4621fb7569375540fd7b830a0250f31ac896e6488c31ececb2ad2e0a87fa01b8`), recorded as **OWN-151-06**. Nothing was rebuilt,
re-tagged or published; no published asset, tag or release description was changed. This record is not independent
human certification and the owner does not sign it.

## 1. Actions and status
| # | Directive action | Status | Where |
|---|---|---|---|
| 1 | Decision register with the owner dispositions | DONE (records). The generator `docs/v1.5.1/make_registers.py` now carries OWN-151-06 and per-item columns `owner_disposition`, `owner_disposition_date`, `owner_conditions`, `outstanding_status`; INT-151-11 = NOT_RATIFIED_AS_IS; INT-151-07 / -08 / SX151-EVID-A02 = CONDITIONALLY_ACCEPTED with outstanding status; INT-151-02 = ACCEPTED_WITH_VALIDATION_DOCUMENTATION; no row is PASS. The `status` column of the integrator defaults keeps its publication-time value PROPOSED_PENDING_OWNER_RATIFICATION (historical; pinned by `tests/test_v151_docs.py::test_V151_docs_decision_register`, which this workstream may not edit) | `docs/v1.5.1/decision_register_v1.5.1.csv`, `defect_register_v1.5.1.csv` (A02 / EVID-R04 rows), `Gate_Register_v1.5.1.csv` (G4 note, G6) |
| 2 | Reconcile release description, final acceptance record, gate register, checklist, records branch | DONE in the repository records (acceptance record version 1.1 with the 1.0 decision line preserved in its section 7 and in git history; checklist; gate register G6). GitHub release description: NOT edited (proposed text in section 5 for the integrator / owner). The records branch is this branch until the integrator merges it into `dev/v160` / `dev/v151` | `docs/v1.5.1/Final_Acceptance_Record_v1.5.1.md`, `Final_Release_Acceptance_Checklist_v1.5.1.md` |
| 3 | Privacy: separately versioned sanitized derivatives / withheld members with a ledger | PARTIAL: 8 derivatives built and independently verified (0 identifier hits, exact ledgers, no new manifest failure); NOT published; repository / source ZIPs / git history still carry the identifier (owner decision) | [privacy/PRIVACY_DERIVATIVES.md](privacy/PRIVACY_DERIVATIVES.md) |
| 4 | Preserve the closure audit | DONE: all 20 members byte for byte (+ the directive) | `docs/v1.5.1/closure_audit/` |
| 5 | Carry forward INT-151-07 / -08, PMM guidance, MI custom-contrast GUI gap, every disclosed P4 | DONE (list): 34 rows | [CARRY_FORWARD.md](CARRY_FORWARD.md) |
| 6 | Performance and offline mandatory in the next release | DONE (records): OWN-151-01 / -02 stay DEFERRED_OWNER_APPROVED for v1.5.1, never PASS, and do not carry; v1.6 G4 mandatory (OWN-160-02 / -03); official v1.4.0 / v1.5.0 / v1.5.1 portables verified and extracted for the matched comparison | [CARRY_FORWARD.md](CARRY_FORWARD.md) section C, [BASELINE_VERIFICATION.md](BASELINE_VERIFICATION.md) |
| 7 | Short closeout record | this file | — |

## 2. Outstanding backlog (owner / next release)
- **INT-151-11 (not ratified as-is):** publish or otherwise dispose of the 8 derivatives; decide on the tracked
  fixtures, the identifier string in `tests/test_v134.py`, the four tracked v1.4.0-alpha acceptance ZIPs, the source
  ZIPs since v1.3.4 and git history (CF-07). Until then the public repository and every published source ZIP still
  carry the third-party user-folder identifier.
- **Conditions:** INT-151-02 validation note (CF-05); INT-151-04 list of changed planning numbers (CF-06); INT-151-07
  / -08 versioned reporting correction (CF-01 / CF-02, v1.6 X01); SX151-EVID-A02 publication of tool identity (CF-08).
- **Not named in the directive (still pending):** INT-151-12 (README version identity), SX151-PRIV-OBS-01,
  SX151-KL-01, SX151-KL-02.
- **Backlog:** PMM guidance (CF-03), MI custom-contrast GUI (CF-04), 27 disclosed P4 rows (CF-10 … CF-34 with CF-03 /
  CF-04); matched performance and offline qualification for v1.6 (CF-09).
- **Release description:** the published GitHub text still says "returned for owner review" and "Awaiting owner
  ratification: … INT-151-01 … INT-151-11" (section 5).

## 3. Verification limits
- No application code ran in this workstream except the register generator and the targeted tests named below; no
  native R, no GUI, no frozen executable; the extracted portables were not started.
- The closure audit (preserved) verified 22 of 24 findings within its scope, two partially (SX150-AUD-015 native R
  education execution, SX150-AUD-020 complete archive construction); it checked outer and final Q1 / Q2 manifests, not
  every nested or private member, and is a separate AI review project, not a new native qualification.
- The privacy scan covers every asset of v1.4.0, v1.5.0 and v1.5.1 (19 assets, every nested ZIP, UTF-8 / UTF-16 and
  decodable compressed streams; 12 Parquet members decoded separately with pyarrow, clean). It does not cover
  pre-release assets or releases before v1.4.0, encodings other than those listed, or images / binary formats with
  their own compression beyond zlib / gzip / bz2 / xz / Parquet. It searches one identifier only (the owner-identity
  check over the derivatives is the strict verifier's, section 4 of PRIVACY_DERIVATIVES.md).
- The private originals were not re-audited member by member. The exact 1.0.1 sanitizer bytes used for the released
  v1.5.1 evidence / runner are inferred from timestamps (`fb886bf`); the release ledgers record the version string, not
  the file hash.
- Performance and offline: not run (mandatory in v1.6, not here).

## 4. Evidence hashes
| Item | SHA-256 |
|---|---|
| Owner directive (OWN-151-06) | `4621fb7569375540fd7b830a0250f31ac896e6488c31ececb2ad2e0a87fa01b8` |
| Closure audit ZIP | `f24984085be2a3941dd1347cac424e80cdbe907c5ed93178abd04678db931a3a` |
| Baseline_Assets.csv (handoff) | `3a8cf3b602637751eee1704163a71eb0f4f73917d5591f5d5a40fa798198a374` |
| Published GitHub release body v1.5.1 (as fetched 2026-12-14, 320 lines) | `3a80f5e348d8c27edbca25f1dc5b59d547ef24af9eabbed97540fd5062b17008` |
| v1.5.1 assets (all = Baseline_Assets.csv = release SHA256SUMS) | portable `589c0f8c…`, source `efcbcbd2…`, Evidence `758a5a76…`, public-2 `01f93ea8…`, kit `4e284cac…`, ATA kit `b356a684…`, runner `9a83d3fe…`; SHA256SUMS `15fc3947…` (full values in BASELINE_VERIFICATION.md) |
| v1.5.0 / v1.4.0 pinned assets | portable `3066a069…`, PF public-1 `6889fd97…` / portable `1d997e3e…` |
| Exe inside the portables | v1.5.1 `2130fd88…`, v1.5.0 `d3bce7c5…`, v1.4.0 `0c9fb66a…` |
| Privacy derivatives | listed with full SHA-256 in privacy/PRIVACY_DERIVATIVES.md section 3 and `privacy/ledgers/DERIVATIVES_SHA256SUMS.txt` |
| Tools (post-build, not build source) | `scan_identifier.py` 1.0.0 `530189ea…`; `privacy_derivative.py` 1.0.0 `a020cf11…`; inherited `sanitize_evidence_v151.py`: build commit 1.0.0 `73c57b41…`, release runs 1.0.1 `b9c5f0f0…` (`fb886bf`), current 1.0.1 `b6d26333…` (`809c160`, docstring only) |

Tests run (targeted, this branch): `tests/test_v151_docs.py` 21 passed (registers reproducible, cited nodes exist, no
PASS without evidence, records privacy); `tests/test_v160_close_privacy.py` 3 passed.

## 5. Proposed GitHub release description change for v1.5.1 (not applied)
Replace the opening status block (from "**Status: corrective candidate, returned for owner review.**" through "…
not independent human certification.") with the text below and change the title line to
"# StatExplore 1.5.1: release notes (corrective release)". Everything else, the assets and the tag stay unchanged.

> **Status: published corrective release (Latest since 2026-12-14).** These notes describe one corrective package built
> from the owner's *v1.5.0 post-release independent audit: consolidated corrective handoff* (24 tracked findings:
> 23 source / API / report / export findings `SX150-AUD-001` … `SX150-AUD-023` and one public evidence-packaging
> finding `SX150-EVD-001`). The candidate was returned to the owner as a GitHub draft (OWN-151-04) and **published by
> owner decision on 2026-12-14** (OWN-151-05). **Owner ratification (2026-12-14, OWN-151-06):** after an independent
> targeted closure audit (a separate AI review project; not independent human certification) the owner accepted
> INT-151-01, -03, -04, -05, -06, -09 and -10, accepted INT-151-02 with validation documentation, and accepted
> INT-151-07, INT-151-08 and the packaging deviation SX151-EVID-A02 **with conditions that are still open** (versioned
> reporting-precision correction, read-time notices, tool identity and independent derivative verification).
> **INT-151-11 was not ratified:** a third-party user-folder identifier inside public fixture projects and evidence
> archives is being removed through new, separately versioned privacy derivatives; the assets below are unchanged and
> remain as published. INT-151-12 and the known limitations (section 4) stay pending / backlog. Matched performance
> and the offline firewall-block run are **DEFERRED_OWNER_APPROVED** for this release (OWN-151-01, OWN-151-02), **not
> passed**, and are mandatory for the next release. The qualification is developer-side (an operator agent runs it and
> a separate fresh-context AI reviewer reviews it): this is **not independent human certification**.

Also correct two rendering defects of the published body (present only on GitHub, not in
`docs/v1.5.1/RELEASE_NOTES_v1.5.1.md`): "`0.12, ∞)`" -> "`[0.12, ∞)`" (SX151-MI-C3 line) and the broken link
"[READ_TIME_NOTES_v1.5.0_records.md (`READ_TIME_NOTES_v1.5.0_records.md`)." -> "`READ_TIME_NOTES_v1.5.0_records.md`".
If the derivatives are published, add one line under Assets: "Privacy derivatives (INT-151-11): <names and SHA-256>;
the original assets are unchanged."
