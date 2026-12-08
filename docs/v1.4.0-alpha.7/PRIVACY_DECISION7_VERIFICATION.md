# Owner decision 7 (privacy) — verification of the public-1 derivatives

Directive: Alpha.6 pre-beta correction directive Final Rev3, §3 decision 7. Policy reaffirmed: sanitized public
derivatives, privately retained originals, no history rewrite, no destruction of historical trust anchors. The owner's
approval is not an attestation of the mapping; this note records the developer-side verification. The owner's
confirmation of the exact original-to-derivative mapping for the nested case-57 project is still pending.

Tool: `tools/verify_public_derivatives.py ORIGINALS_DIR REPO_ROOT [REPORT.json]` (standard library only; it never prints
or writes the identifiers; exit 0 only when every check passes). Run 2026-12-07 on dev/alpha7 against the private
originals: **13 / 13 checks PASS**.

| Check | Result |
|---|---|
| Private mapping lists the original and derivative SHA-256 of both files | PASS (4 hashes) |
| Identifiers present in the originals | 2 distinct user-folder names (counted, not disclosed) |
| `tests/fixtures/v1_0_project.sxp`: equal length; every differing byte lies inside a `Users<sep><name>` name span and holds the equal-length placeholder | PASS (19 spans) |
| Project: SQLite `integrity_check` ok for original and derivative | PASS |
| Project: same tables and rows; the 5 differing cells differ only by the path name | PASS (0 non-path differences) |
| v1.3.6 acceptance archive: same members, plus only `PUBLIC_DERIVATIVE_NOTE.md` | PASS |
| Archive: each of the 24 changed members differs only in user-folder name bytes (the nested case-57 project is compared byte-wise as a member) | PASS |
| Archive: its `SHA256SUMS.txt` differs only in the hash field of changed members | PASS |
| The second identifier occurs only in `artifacts/57/projects/p57.sxp` (nested case-57 project) | PASS |
| Derivatives contain no original identifier in any form (ASCII / UTF-16, case-insensitive) | PASS (0 hits) |

Checksum migration (unchanged since alpha.6, `docs/v1.3.6/acceptance/PUBLIC_DERIVATIVE_NOTE.md`):

| File | Original SHA-256 (private; in repository history) | Derivative SHA-256 |
|---|---|---|
| `StatExplore_v1.3.6_Acceptance_Results_20261128_033106.zip` → `….public-1.zip` | `7f65ed90c1f247828f52b47cfd6c09d8f2eca4d945e17e6dc9a421b84ba898c8` | `bb0a2f3c95ef1d1938c4e83ba9657988eece89e1c6936ee2486521d266135b82` |
| `tests/fixtures/v1_0_project.sxp` | `208f6d192643ec500669ec737f80679141b7c7ae54edfa6e2beac51c20018d51` | `b8d8fbc0140c776bdc6383919f26635c34a56ba16bb052c691db2a793f8d6399` |

Trust anchors: both originals remain retrievable from git history with their original hashes (archive at commit
`d011136`, project fixture at `3eba54e`) and as private copies; nothing was deleted or rewritten.
