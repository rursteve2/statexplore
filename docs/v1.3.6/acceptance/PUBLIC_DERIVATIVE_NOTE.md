# Public derivative of the v1.3.6 acceptance results (AUD23-04, public-1)

Owner decision 2 of the alpha.5 correction directive rev 1 (2026-12-05): sanitized public derivatives of the two
historical fixtures that embedded a user-profile path; originals kept privately, no history rewrite.

| File | Original SHA-256 (kept privately) | Public derivative | Derivative SHA-256 |
|---|---|---|---|
| `StatExplore_v1.3.6_Acceptance_Results_20261128_033106.zip` | `7f65ed90c1f247828f52b47cfd6c09d8f2eca4d945e17e6dc9a421b84ba898c8` | `StatExplore_v1.3.6_Acceptance_Results_20261128_033106.public-1.zip` | `bb0a2f3c95ef1d1938c4e83ba9657988eece89e1c6936ee2486521d266135b82` |
| `tests/fixtures/v1_0_project.sxp` | `208f6d192643ec500669ec737f80679141b7c7ae54edfa6e2beac51c20018d51` | same path | `b8d8fbc0140c776bdc6383919f26635c34a56ba16bb052c691db2a793f8d6399` |

- Made by `tools/sanitize_public_fixtures.py`: every user-folder name in a `Users<separator><name>` path was replaced by
  an equal-length placeholder (`user000`, `user0`); nothing else changed (19 replacements in the project file; 24 in 24
  archive members: 23 temporary paths of the owner's account and one data-source path of another user folder inside the
  nested case-57 project). The archive keeps every member name, order, timestamp and compression; its `SHA256SUMS.txt` lists the
  derivative hashes of the changed members, and the added member `PUBLIC_DERIVATIVE_NOTE.md` lists each changed
  member's original and derivative SHA-256.
- The original archive is no longer in the working tree (it stays in the repository history). The project fixture keeps
  its path, structure, numeric values and test semantics (SQLite integrity_check ok).
- `tests/test_a6_int.py::test_aud23_04_*` pins both derivative hashes and runs the build privacy check on them.
