# v1.7.0 Q1 and Q2: from the sealed originals to the public copies

The independent review found that the public Q1 and Q2 archives, and the `SHA256SUMS.txt` inside each, do not have the SHA-256 values
of the seal records. That is expected: the published evidence holds copies from which the user name and the computer name were
removed. This page states the mapping. The member-by-member ledger is private, because it describes private originals.

| Archive | Sealed original (private) | Public copy | Inner manifest, original | Inner manifest, public |
|---|---|---|---|---|
| Q1 `SX_F170_Q1_20261225_045328_1ef95870.zip` | `c19373fa3d10fc80ea99ea08e7edb991c8ba8b3aeb03643f98682f84f360fc3a` | `1486fae4e9b1c4a17c05f5e3f07d01675e2a85bd5cedb2a9fb2f62dcdbd54c99` | `ec2274d8eeef69ec254259b7b083f0901a3be0f64809ee17dd81cdd3170ed2fa` | `b50e24ee2461e43613e9d6f0c52c161cdb762b9c46207e2ea5113716c94b3726` |
| Q2 `SX_F170_Q2_20261225_063135_1ca51a64.zip` | `089de6b2783d996becaa59be0c73d2bf670eb9660d5bf00b8beb16e54d6770cc` | `13eb56cd396a7dd23d3d1f7c17d38f1b8bae5dd812a196be4f315ab078774822` | `905100177f494f19e2d0a1aaba15360deeacd9b09267071979fd647d4716a1b0` | `145e0989f4553c870dd40dd6fa81bc88d96920c1ce4617623478803f58234611` |

| | Q1 | Q2 |
|---|---:|---:|
| Members | 2,520 | 2,165 |
| Identical bytes | 2,452 | 2,136 |
| Sanitized | 67 | 28 |
| Re-issued manifest (`SHA256SUMS.txt`) | 1 | 1 |
| Not explained | 0 | 0 |
| Replacements: computer name / user name | 64 / 7 | 28 / 0 |

**What was proved** (`tools/provenance171/q_ledger.py`, run on the originals):

- Each original is the sealed archive, its inner manifest is the sealed manifest, and the seal reports no late write.
- The copy in the private raw evidence is the same file as the original.
- Running the sanitizer again on the original gives the public archive byte for byte.
- For each sanitized member, the text outside the replacement tokens is unchanged. This check does not use the sanitizer.
- In each re-issued manifest only SHA-256 fields differ: 67 lines in Q1 and 28 in Q2, one for each sanitized member.
- Every other member has the same SHA-256 in both archives.

**The four tooling changes after the build.** They are in release and evidence tools and their tests. `src`, `packaging` and `r` have no
difference between the build 3d2316f9 and the v1.7.0 records.

| Commit | Change | Effect on Q1 and Q2 |
|---|---|---|
| `f4805f96` | the evidence sanitizer no longer takes the R expression `Model@ceq.JAC` for an e-mail address | the scan no longer refused the evidence; the replacement rules did not change |
| `3c916918` | the release assembler reads base and recommended R packages from the bundled R library | none |
| `364c3dee` | the release privacy gate accepts reviewed values only by exact member and value; the sanitizer's own tokens are neutral | none on the bytes |
| `7b014070` | an allowed value may be written as a JSON string | none |
