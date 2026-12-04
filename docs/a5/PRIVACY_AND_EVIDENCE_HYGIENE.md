# Privacy and evidence hygiene (AUD22-06, AUD23-01, AUD23-02, AUD23-04)

## AUD23-02: build privacy check (`packaging/build.py`)

- Patterns come from the build environment (`USERNAME`, `COMPUTERNAME`, `USERPROFILE`): the computer name, the user
  folder (`Users\<name>`, `Users/<name>`), the account (`<computer>\<name>`) and the home folder.
- Each path is also checked in its escaped forms: doubled backslashes (as JSON, R and C write them), doubled twice
  (JSON inside JSON), `%5C` / `%2F` URL encoding and the JSON `\/` form. Every form is checked in UTF-8, UTF-16-LE and
  UTF-16-BE, case-insensitively.
- Compressed content is decompressed and scanned recursively, up to 4 levels deep: zip members, gzip (`.rds`), bzip2,
  xz, and raw zlib streams at any offset. Raw zlib covers R `.rdb` lazy-load objects and PyInstaller PYZ / CArchive
  entries.
- `--release-only` no longer skips the check. `release_artifacts()` checks `dist/StatExplore` before zipping it, and
  then checks the portable zip that is actually shipped.
- Not covered: the Inno Setup installer `.exe` is not unpacked. Its payload is exactly the checked
  `dist/StatExplore` folder (`.iss`: `{DistDir}\StatExplore\*`).
- Cost: about 5 MB/s on this machine, so a full portable (about 650 MB, scanned again inside the zip) takes several
  minutes per build.

## AUD23-01: redacted historical evidence

- The original historical evidence stays private. It is in the repository history, which is not rewritten (owner
  decision).
- The files under `docs/` are public derivatives. `tools/sanitize_evidence.py` replaced the XML-breaking placeholders
  (`<computer>`, `<user>`, `<repo>`, `<v1.3.3 worktree>`) with XML-safe tokens (`REDACTED-COMPUTER`, ...) in 26 JUnit
  files. All XML under `docs/` parses again.
- Three lines of `docs/v1.3.4/evidence/SHA256SUMS.txt` now list the hashes of the public derivatives.
  `docs/v1.3.4/evidence/REDACTION_NOTE.md` keeps the original SHA-256 of each of those files. The original hashes were
  checked against the files before the redaction commit (`8a31a62^`).
- `python tools/sanitize_evidence.py --check` checks the whole tree: every XML file must parse and every manifest line
  must match its file. `tests/test_a5_integrity.py::test_aud23_01_*` runs the same check.
- Text evidence (`.txt`, `.log`, `.py`, `.md`) still contains the `<user>` / `<computer>` placeholders. They are valid
  there and were left unchanged.

## AUD23-04: residual user-profile paths (documented, not changed)

- `C:\Users\<first name>\AppData\Local\Temp\...` and `C:/Users/<first name>/...` remain in two places:
  - 23 members of `docs/v1.3.6/acceptance/StatExplore_v1.3.6_Acceptance_Results_20261128_033106.zip` (log "cwd:"
    lines and oracle R scripts);
  - `tests/fixtures/v1_0_project.sxp` (an embedded source path, generated R code and ggsave paths).
- Both are in the source zip. The portable, the installer payload, the kits and the evidence package contain none.
- Redacting the fixture would change fixture bytes, and with them the historical-compatibility tests. Redacting the
  nested v1.3.6 zip would change archived evidence.
- The accepted alpha.2 portable (the trust anchor of the ATA kit) still contains `R/unins000.dat` with the builder's
  identity. It cannot change without breaking its pin.
- Owner decision required: accept this as first-name-only exposure, or (a) regenerate the fixture under a neutral path
  and (b) re-issue the nested v1.3.6 zip as a sanitized derivative with the same note pattern as AUD23-01.
