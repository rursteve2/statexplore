# PF127 registry: v1.6.0 worked-example datasets and native-R references (integration workstream ifix)

`REGISTRY.json` is the v1.6.0 counterpart of the v1.5.0 fixture `tests/fixtures/v150/V15-PF14` (which stays
immutable and keeps pinning the v1.5.0 datasets / examples). It lists, append-only:

- `datasets`: every teaching dataset added in v1.6.0 and the byte-pinned CSV that its generator must reproduce
  (`DATASETS[id].csv_text().encode("utf-8")`); generators, seeds, dictionaries and ground truth live in
  `statexplore.teaching_library.datasets_{rel,efa,mixed,agree}`.
- `references`: the independent native-R reference of each workstream (`examples_reference.R` -> committed
  `examples_expected.json`, SHA-256 pinned) and the worked-example ids it covers. The package file
  `teaching_library/data/examples_expected.json` must equal V15-PF14's 73 entries plus exactly these entries
  (keys disjoint, values equal; `_versions` metadata excluded).

Tests: `tests/test_v160_ifix_teach.py` (v1.6.0 replacement) and the historical checks in
`tests/test_v150_teach_examples.py` (restricted to the V15-PF14 subset; see docs/v1.6.0/WS_IFIX_NOTES.md).

## Fresh native-R runs (2026-12-15, R 4.6.2, `Rscript --vanilla`, fresh processes)

| Reference | Command (Windows paths of the integration worktree) | Fresh output SHA-256 | Equals committed |
|---|---|---|---|
| rel | `Rscript --vanilla -e "setwd('<fixture>'); .libPaths('<repo>/r/library'); source('examples_reference.R')"` (stdout) | ba1f9cb0f9bf9920...0f6f90514 | byte-identical |
| efa | `Rscript --vanilla -e ".libPaths('<repo>/r/library'); commandArgs <- function(trailingOnly = FALSE) '<copy dir>'; source('<fixture>/examples_reference.R')"` (writes `<copy dir>/examples_expected.json`, data copied) | a1476d5ac396adff...44578078 | byte-identical |
| mixed | `Rscript --vanilla <fixture>/examples_reference.R <copy dir> <repo>/r/library` (data copied) | a01cb2e78f7f51a0...040fbe06 | byte-identical |
| long (F) | `Rscript --vanilla -e ".libPaths('<repo>/r/library'); commandArgs <- function(trailingOnly = FALSE) '<copy dir>'; source('<fixture>/examples_reference.R')"` (data copied; 2026-12-15, round 2) | 10efc9b0484e189e...25ff0a4 | byte-identical |
| power (H) | same pattern with the power fixture | e1307dfd544e9ba8...e616ba | byte-identical |
| amd (new; round 3) | `Rscript --vanilla <fixture>/examples_reference.R <PF127_long_teaching>/data/ds.hip_mobility.csv <repo>/r/library > examples_expected.json` (two fresh runs) | 8c033a5d7739da2d...fd34a6d1d | is the committed file |
| med (G; round 3) | `Rscript --vanilla <fixture>/examples_reference.R <copy dir> <repo>/r/library` (data copied) | de71953c82b6176d...f5824b31 | byte-identical |
| agree (new) | `Rscript --vanilla <fixture>/examples_reference.R <fixture> <oracle library> <repo>/r/library <PF109 folder> > examples_expected.json` | bd9660696b0f2e90...50e18 | is the committed file |

The agreement reference (`PF127_agree_teaching`) was written and run BEFORE any application run on its datasets.
It uses direct formulas (Fleiss-Cohen-Everitt 1969 weighted kappa and its null variance, Fleiss 1971 / FNL 1979,
Kendall 1948 with tie correction, McGraw & Wong 1996 ICC(A,1), Bland & Altman 1999 / Carkeet 2015 exact limit
intervals, Bland & Altman 2007 true-value-varies decomposition, Lin 1989 CCC, residual SEM) and stops unless each
direct formula equals the irr 0.85 value (oracle library) to 1e-10; Krippendorff's ordinal alpha is a direct
implementation validated on Krippendorff's (2011) published example (see below);
ICC_vc uses lme4 REML. Tolerances (predeclared in `examples_agree.py`): the inherited example tier (relative 1e-7) for
every closed form; relative 1e-4 for the REML values of ex.A06.

**Disclosure (ex.A03, revised once after the first application comparison).** The first reference run took
Krippendorff's ordinal alpha from `irr::kripp.alpha` (0.829248); the application gave 0.829485. Investigation (before
any change to the application or a tolerance) showed an irr 0.85 defect: for COMPLETE data its coincidence matrix
weights each pair by 1 instead of 1 / (m_u - 1) (it switches to m_u - 1 only when a value is missing), so the N - 1
small-sample correction is wrong with more than two raters (nominal and interval differ too: 0.534248 vs 0.534896,
0.837091 vs 0.837317). The PF109 cases agree with irr because they contain missing values. The reference now
computes alpha directly from Krippendorff (2011) and is validated on his published example before use (nominal .743,
ordinal .815 within 5e-4); the application value was not used to build it. The irr value is not part of the
expected file.

**Round 2 (2026-12-15).** Workstreams F (long) and H (power) merged: their datasets and references are registered
above. `key_map` (optional) maps a reference's own keys to the app's example ids: PF127_long_teaching keeps its
original keys ex.L06-ex.L08 while the app registers ex.W06-ex.W08 (same values; see that fixture's README).

**Round 3 (2026-12-15).** Workstream G (med) merged: datasets ds.ward_strain / ds.overtime_support and the reference
PF127_med_teaching (ex.M01, ex.M05) are registered above; a fresh `Rscript --vanilla` run reproduced the committed output
byte for byte (table). The Structured Model Discovery worked example ex.V01 (workstream V had none; PF127_amd_teaching, independent native-R
reference on the existing dataset ds.hip_mobility) is registered too.
