# v1.7.1 Q1 and Q2: from the sealed originals to the public copies

The public Q1 and Q2 archives, and the `SHA256SUMS.txt` inside each, do not have the SHA-256 values of the seal records, because the user name and the
computer name were removed from the published copies. This page states the mapping, as [for v1.7.0](Q_LEDGER_v1.7.0.md). The ledger that lists every member is private.

| Archive | Sealed original (private) | Public copy | Inner manifest, original | Inner manifest, public |
|---|---|---|---|---|
| Q1: `SX_F171_Q1_20261227_023616_264dff06.zip` | `864b414542db707d932b0b63995001508663e603d1720baf901872e5405d37f0` | `6dc728e248ba3440c78ce652179df8d63a2de4a588a4193d744199510aee1915` | `d7d6264bbb310ca0b8e502212c5ad3114ae044ff2bb9ceccc6a4a11d45eae0ac` | `4ae7a6024eacbb473344c7848e0f1d0e5c78bfdeda02535f5b719c84e8257141` |
| Q2 (repeat, round of record): `SX_F171_Q2_20261227_065908_de3ee7a7.zip` | `f94928b7d6d2617c416fcbd5a89ba031190a9a220eca527bb2c6ab9ef4b72ed4` | `3451a85b57d67b199d7f9d9adfb05efc3c4345a0ef375d1d41ca4087ed7201ce` | `09e560074f16aa48f602ecccff14165c718342d016aa4279e2d86d2e69889cf5` | `d8f6c94609d048294952d2a0598dc2a31b9cc9d5f72f4e50f0779226d978f61e` |
| Q2 (first round, not used): `SX_F171_Q2_20261227_045109_5bd8daef.zip` | `6cb3ed6e3944c9d779ba4071699de4d566566c33da082f755f7832816c18a726` | `2b73df9d31fc91c3ae4b8390124a4ff9a4fd7742dc8179c265c25f2a7b93718a` | `d3f1b659d3d7a7492d4f21e779434631326bb6821cbc9fb51afce192e3393706` | `b2ab24d82657f3b0e1fe744e9fcc0edbac49bb3b5b7784650f7ff76995dd17ad` |

| | Q1 | Q2 repeat | Q2 first round |
|---|---:|---:|---:|
| Members | 2,562 | 2,190 | 2,187 |
| Identical bytes | 2,489 | 2,158 | 2,155 |
| Sanitized | 72 | 31 | 31 |
| Re-issued manifest (`SHA256SUMS.txt`) | 1 | 1 | 1 |
| Not explained | 0 | 0 | 0 |
| Replacements: computer name / user name | 69 / 7 | 31 / 0 | 31 / 0 |

**What was proved** (`tools/provenance171/q_ledger.py`, unchanged since v1.7.1, run on the originals on 27 December 2026):

- Each original is the sealed archive, its inner manifest is the sealed manifest, and the seal reports no late write.
- The copy in the private raw evidence is the same file as the original.
- Running the sanitizer again on the original gives the public archive byte for byte.
- For each sanitized member, the text outside the replacement tokens is unchanged. This check does not use the sanitizer.
- In each re-issued manifest only SHA-256 fields differ, one line for each sanitized member.
- Every other member has the same SHA-256 in both archives.

**The first Q2 round** met its gate, but its network monitor stopped at 02:59:35 and about 1 h 52 min were not monitored. It was repeated in full. Both archives are kept and published; only the repeat counts.

**Tool changes after the build `ce067660`.** `src`, `packaging` and `r` have no difference between the build and the records.

| Commit | Change | Effect on Q1 and Q2 |
|---|---|---|
| `4f7a97de` | a qualification rule lets an open deviation stand with a decision that the owner accepted | none on the archives |
| `de8b4241` | the evidence sanitizer no longer takes 17 exact R expressions of the 1.7.1 fitting method for e-mail addresses | the scan no longer refused the evidence; the replacement rules did not change |
