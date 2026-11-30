# Independent internal audits of the W0 closure (Fable)

Fable reports are internal recommendations. They are not the external review (R10) and not owner acceptance (R11).
Full reports are in this folder, with home-directory paths and host names redacted.

| Audit | Exact SHA | Verdict | Report |
|---|---|---|---|
| FABLE-W0C-01: design challenge (AUD-ATA3-01) and D10 audit | `b625857` | GO-with-fixes; D10 HOLD pending real-worker evidence | [FABLE-W0C-01_design_and_D10.md](FABLE-W0C-01_design_and_D10.md) |
| FABLE-W0C-02: final exact-candidate audit (R9) | `18656d4` + kit `63638e5e…` | GO-with-fixes. Code, kit and real-worker evidence sound; D10 CLOSED, W0-D11 CLOSED, AUD-ATA3-01 CLOSED for the code | [FABLE-W0C-02_final.md](FABLE-W0C-02_final.md) |

## Dispositions

| Finding | Sev | Disposition |
|---|---|---|
| FABLE-W0C-01 | P2 | Fixed in `18656d4`. Strict replay requires process records and the controller digest; the kit bundles the real digest. Verified by FABLE-W0C-02 |
| FABLE-W0C-02 | P2 | Fixed in `18656d4` (`tests/test_xver.py`, NC11 replay). Verified |
| FABLE-W0C-03..06 | P3 | Fixed in `18656d4`. Verified |
| FABLE-W0C-07 | P3 | Code fixed in `18656d4` (rescore exit 4, launcher header); ledger rows committed with the closure records |
| FABLE-W0C-08 | P2 | The closure records were uncommitted at audit time. They are now committed in the docs commit that follows the tag commit, which changes no code relative to the tag. The kit artifact row is in `RELEASE_ARTIFACTS.csv` |
| FABLE-W0C-09 | P3 | Fixed in `6023e47`. The boundary verdicts are literal: an error of 0.5 against an allowed 0.5 is PASS, and one ulp more is FAIL. A production PF034C scorer test on the pinned archive was added |
| FABLE-W0C-10 | P3 | Fixed in `6023e47`. The stress sampler also watches `R.exe` and `Rterm.exe`. SR04 was repeated on the rebuilt kit (`stress/f2`). `taskkill` return codes are still not recorded (limitation, W0_REPORT §7) |
| FABLE-W0C-11 | P3 | `logs/app_w0_main.txt` (24 errors "R worker exited unexpectedly") came from the pinned worktree, whose R-library junction had been created with a malformed target (`\C:\…`, a WSL quoting error). The same applies to the first two `app_w0.txt` attempts. Fixed by recreating the junction; the rerun on the same tree gave 51/51. No code involved; retained and labelled |
| FABLE-W0C-12 | P3 (inherent) | Documented in `qa/ata_adapter/README.md` and W0_REPORT §7: the digest and process records are labels, not attestations |
| Notes N-5, N-6 | — | The `build_kit.py` docstring is corrected. The kit README now tells the owner that the returned launcher log contains their Windows user and computer name |
