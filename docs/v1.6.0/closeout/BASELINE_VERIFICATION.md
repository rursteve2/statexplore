# v1.6.0 G0 — baseline verification of the official v1.4.0, v1.5.0 and v1.5.1 assets

Date 2026-12-14 | Workstream: closeout | Method: `gh release download` from `rursteve2/statexplore` into
`E:\sx_v160_work\baseline\<tag>\` (outside the repository), SHA-256 computed with Python `hashlib` (1 MiB blocks) and
compared with (a) `in/References/Baseline_Assets.csv` of the v1.6.0 handoff (SHA-256
`3a8cf3b602637751eee1704163a71eb0f4f73917d5591f5d5a40fa798198a374`) and (b) the `SHA256SUMS.txt` published with each
release. Nothing was rebuilt, repacked or re-uploaded.

**Result: every pinned hash matches (10 / 10 against Baseline_Assets.csv, 10 / 10 against the release SHA256SUMS);
every other asset of the three releases also matches its release SHA256SUMS (19 / 19 assets in total). Tag v1.5.1
resolves to the build commit 2d8f5fd and dev/v160 descends from it; no commit after the build changes `src/` or
`packaging/`.**

## 1. Pinned assets (Baseline_Assets.csv)
| Release | Asset | Bytes | SHA-256 (computed) | = Baseline_Assets.csv | = release SHA256SUMS |
|---|---|---:|---|---|---|
| v1.5.1 | StatExplore-1.5.1-portable.zip | 331283193 | `589c0f8cb8c8cb74c8a3abf753acd2e8a57a699066643cff9bc1c2b723881b0f` | yes | yes |
| v1.5.1 | statexplore-1.5.1-source.zip | 95404016 | `efcbcbd2e38052d2916f4d99feab83769403fa4739b1a3748d6f714b395538cf` | yes | yes |
| v1.5.1 | StatExplore-1.5.1-Evidence.zip | 230169412 | `758a5a762a7f184f3067a3c4a56d2ada1bb6058f98cc5bd85a523b945f517a3f` | yes | yes |
| v1.5.1 | StatExplore-1.5.0-Evidence.public-2.zip | 241031241 | `01f93ea81da278147570eedb38c1794c7044a7546e4e53ac181effafeb0447c7` | yes | yes |
| v1.5.1 | StatExplore-1.5.1-Acceptance-Kit.zip | 7048263 | `4e284caccc92f2c49210e48c59a0f1bf3426225f28d9bffc9b2257fd456c20e6` | yes | yes |
| v1.5.1 | StatExplore-1.5.1-ATA-Pilot-Kit.zip | 11386838 | `b356a68476dd7bb5b804115d0bbf2b81aa48f6d65d8b0ae307769a6f0e3d8766` | yes | yes |
| v1.5.1 | StatExplore-1.5.1-Qualification-Runner.zip | 4177779 | `9a83d3fec89065abe0e2a4b400782e4b03126432a03707c2dc669353cf452a1a` | yes | yes |
| v1.5.0 | StatExplore-1.5.0-portable.zip | 331199033 | `3066a0692bee77067ae8ff0476993a8812543c0917a7c454bed4665962288458` | yes | yes |
| v1.5.0 | StatExplore_Permanent_Fixtures_v0.17.0.public-1.zip | 13242448 | `6889fd9714066d6acdd410b10568f94ed8305f70dfe5e259615d0343f2f5108f` | yes | yes |
| v1.4.0 | StatExplore-1.4.0-portable.zip | 327897679 | `1d997e3ead6de2cf15abac692f68740e858b806912b4c5da93de550e04e43766` | yes | yes |

Release manifests themselves: v1.5.1 `SHA256SUMS.txt` `15fc394796cfee6111abb3683056c016b6d28f15342cf25a9e798fe4e2e50356`,
v1.5.0 `2302c16c4010acbaa4ee733a813aedbd5777d2228828d7428a4efed13694fc4f`, v1.4.0
`91b1e73a93238f16afe8a99a4e0d74dc5e19ed9b28df42b9d6a4cb995b594fd6`.

Also downloaded for the privacy scan (section 4) and verified with `sha256sum -c` against their release SHA256SUMS: all
remaining v1.5.0 assets (source, Evidence, Acceptance-Kit, ATA-Pilot-Kit, Qualification-Runner) and v1.4.0 assets
(source, Evidence, Acceptance-Kit, ATA-Pilot-Kit): 9 / 9 OK.

The handoff's reference copies in `in/References/` (v1.5.1 Acceptance-Kit, ATA-Pilot-Kit, Qualification-Runner, PF
v0.17.0 public-1) are byte-identical to the official downloads (same SHA-256).

## 2. Release state, tags and ancestry
| Item | Verified value |
|---|---|
| v1.5.1 release | published 2026-12-14T18:15:10Z, not draft, not prerelease, `releases/latest` = v1.5.1 |
| v1.5.0 / v1.4.0 releases | published 2026-12-14T00:47:05Z / 2026-12-11T21:43:05Z, not draft, not prerelease |
| tag v1.5.1 | annotated tag object `1a90cfdf071d22ab9ed389b72576219a4b00b500` -> commit `2d8f5fde6b77167f9be5a8b39fc6eef6650d5e15` (local and remote agree) |
| tag v1.5.0 / v1.4.0 | -> `241076d25c36bd223b39f2f4e69f76267b7ecfb0` / `fa919a94bafc7aa37c3c7252acad6bf2034ccdd9` (local and remote agree) |
| remote main / dev/v151 | both `3dab75fd67d61d54ba629f83ba32fa577b28a124` ("Records: v1.5.1 published as Latest (OWN-151-05); ratifications pending") |
| dev/v160 | `8ba6bb20f5e7f009beb06a1959607f9252b3b25d`; `git merge-base --is-ancestor 2d8f5fd dev/v160` = true |
| src/ and packaging/ after the build | `git diff 2d8f5fd dev/v160 -- src packaging` is empty; `tests/test_v151_docs.py::test_V151_docs_src_digest_is_the_candidate_build` recomputes src_digest `cb880f61...` (368 files) on this tree: passed |

Commits between 2d8f5fd and dev/v160 (10), classified by the paths they touch:

| Commit | Subject | Paths | Class |
|---|---|---|---|
| 66eb2c7 | Sanitizer 1.0.1: keep pre-existing missing manifest entries declared after re-issue | docs/v1.5.1 records + generator, tests/test_v151_evid_sanitizer.py, tools/sanitize_evidence_v151.py | post-build evidence tooling + records + tests |
| fb886bf | Sanitizer: Python matrix multiplication is not an e-mail address | same set | post-build evidence tooling + records + tests |
| 28193d1 | Records: evidence synthetic samples kept private, tool location | docs/v1.5.1 | records |
| a9964c0 | Records: final v1.5.1 identity, qualification of 2d8f5fd and suite-of-record import | docs/v1.5.1 | records |
| 17a849a | Records: final release notes, acceptance record and checklist for 2d8f5fd | docs/v1.5.1 | records |
| b4c3311 | README: 1.5.1 review fixes, compatibility and release-notes link | README.md | docs |
| 6c60267 | Tasks: v1.5.1 review section and lessons | tasks/ | docs |
| 809c160 | Sanitizer docstring: neutral 8.3 short-name example | tools/sanitize_evidence_v151.py (docstring), docs/v1.5.1 | post-build evidence tooling + records |
| e8137b1 | README: 1.5.1 is the current stable release | README.md, docs, tests/test_f140_docs.py, tests/test_v150_docs.py (successor-aware README checks, INT-151-12) | docs + tests |
| 3dab75f | Records: v1.5.1 published as Latest (OWN-151-05); ratifications pending | docs/v1.5.1 | records |
| 8ba6bb2 | v1.6.0 plan and owner kickoff decisions | docs/v1.6.0, tasks/ | docs |

Conclusion: records / docs / tests / post-build evidence tooling only; no application source, packaging or runtime
change. The three test-file changes (sanitizer tests, successor-aware README checks) do not touch program behaviour.

## 3. Extracted portables for matched performance (G4)
Extracted with Python `zipfile` (member paths checked for absolute / `..` entries: none; `testzip()` clean) into
`E:\sx_v160_work\baseline\<tag>\portable\StatExplore\`:

| Release | Members | StatExplore.exe SHA-256 | `_build.json` (version / commit / src_digest) |
|---|---:|---|---|
| v1.4.0 | 12169 | `0c9fb66ae2f1d695377a13b74d6cc5ec3af0a94d89cb2703ae55ee29f26f8299` (= docs/v1.4.0 records) | 1.4.0 / fa919a9 / `b1393266...` (161 files) |
| v1.5.0 | 12351 | `d3bce7c56e43140ca3731b7a15e64ff13d9242583e8c1601b97535fd17c0a50b` (= docs/v1.5.0 records) | 1.5.0 / 241076d / `ac6b466d...` (367 files) |
| v1.5.1 | 12351 | `2130fd88920ed4143e056e4a08df0e9a2d2bc1db6af2d9c77906251c06a6a860` (= docs/v1.5.1 records) | 1.5.1 / 2d8f5fd / `cb880f61...` (368 files) |

All three report candidate null and clean = true. The extracted trees are not executed by this workstream (no
performance run happens before the owner's idle window, OWN-160-03).

## 4. Privacy scan of the downloaded assets (INT-151-11)
Every asset above was scanned recursively for the third-party user-folder identifier (see
[privacy/PRIVACY_DERIVATIVES.md](privacy/PRIVACY_DERIVATIVES.md)); results do not change any baseline hash and no
published file was modified.
