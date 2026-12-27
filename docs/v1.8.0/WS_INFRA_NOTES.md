# Workstream infra (v180/infra): notes

## 1. R packages (OWN-180-05)
- metafor 5.2-1, metadat 1.6-0, mathjaxr 2.0-0, pbapply 1.7-5, digest 0.6.39 in `r/library_v180`, pinned by
  `r/packages_v180_additions.lock.json` (SHA-256 of the archived binary zips; all ten archived files match their
  checksum list, and the library is file for file equal to the unpacked zips). CRAN rebuilt binaries under unchanged
  version numbers, so the build needs the archived files. The three older locks are unchanged.
- Wiring: `locate.ADDITION_LIBRARIES` (third entry, searched last). Worker, package manager and `packaging/build.py`
  read that list. `writer.TESTED` has metafor. `--selftest --full` fits a REML model with a closed-form answer (equal
  variances: mu = 0.45, tau2 = 0.35 / 3 - 0.01).
- Notices: one row for the five packages, one for MathJax 4.0.0 (Apache-2.0) inside mathjaxr. The build leaves out the
  `doc` folders of R packages, so that MathJax copy is not in the bundle; the row says so.

### Scan of the five packages (source tarballs and binary zips; static pattern search, no traffic capture)
| Package | At load | Only when a user calls it |
|---|---|---|
| metafor | `.onAttach` reads the version file from cran.r-project.org, **only in interactive R** and unless `METAFOR_VERSION_CHECK=FALSE` | `reporter()` opens a local file |
| metadat | nothing | `datsearch()` opens a web page; `prep_dat()` starts Rscript |
| mathjaxr | nothing | `preview_rd()` starts R and opens a local page; help pages can use a CDN when the local copy is absent |
| pbapply | sets an option | nothing |
| digest | reads the name of the operating system | nothing; its DLL imports only R, KERNEL32 and the C runtime |

No telemetry, keys, passwords or user paths found. The app starts R with Rscript, which is not interactive (a test checks
it), so the metafor check does not run in the app. **Exported R code that a user opens in RStudio or R GUI would run it at
`library(metafor)`**: the export workstream should put `Sys.setenv(METAFOR_VERSION_CHECK = "FALSE")` before that line.

## 2. Project format 6 (core/project.py)
- `PROJECT_VERSION_V180 = 6`, meta key `v180`, written only when `project.meta` holds a synthesis. `project.meta` creates
  its `MetaStore` on first use, so projects without a synthesis never import the meta package.
- An unreadable `v180` payload refuses the whole project; version 7 is refused as newer. An older file is backed up first.
- All 15 project fixtures (formats 1, 2, 3, 5), opened and saved by the code before and after this change, give the
  same file bytes. Format 4 is covered by a round trip in the tests.

## Successor edits to inherited tests
- `test_v170_sem_infra.py::test_INFRA_extras_order_and_override`: the list has a third library.
- `test_v150_rcode_static.py::test_R05_tested_package_versions_match_the_pinned_library`: also reads the v1.8.0 lock.
- `test_v160_infra_d01.py::test_D01_unreadable_or_edited_lineage_refuses_project`: the newer-format probe is 7, was 6.

## Open
- `tests/test_v180_infra.py`: 4 format-6 tests need `statexplore.analysis.meta`, which is not on this branch. They fail
  here and passed (12 of 12) with the package copied in from dev/v180 while it was still uncommitted. Rerun after the merge.
- Not done: frozen build, replay on a computer without network, runtime inventory of the build.
- A suite runner that sets `STATEXPLORE_R_LIB_EXTRA` must list all three addition libraries.
