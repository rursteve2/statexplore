<!-- DRAFT for the freeze (records workstream rec7, 2026-12-24). The freeze applies this text to README.md: it replaces
the top "New in" lead paragraph position (above "New in 1.6.3"), the "Current version" sentence and adds the download
block for 1.7.0 once the assets exist. Until a release under OWN-170-09 the README keeps saying that 1.7.0 is not
available yet ("**Download (1.7.0):** not available yet"), and the tagged downloads named are those of 1.6.3
(successor rule of tests/test_v150_docs.py). Values marked @@BUILD are filled by the freeze. -->

**New in 1.7.0** (private candidate, December 2026; not published yet; owner-run Excel and timing checks pending, the
offline check deferred by the owner). Confirmatory factor analysis and structural equation modelling on a new
**CFA / SEM** page, plus internal date / time corrections. The application reports version **1.7.0** (window title
`StatExplore 1.7.0`). Until it is released, download the current release
[v1.6.3](https://github.com/rursteve2/statexplore/releases/tag/v1.6.3).

- **One model in three views:** a guided builder, an editable path diagram and validated model syntax (a documented
  allowlist; free-form R is never run) always show the same model. A refused edit keeps the previous model and says
  why; undo / redo and compare copies; any model or data change marks results as previous, and a previous result is
  never exported as current.
- **CFA:** one-factor, correlated-factor and second-order models; cross-loadings, residual covariances, fixed / free /
  equal parameters; ML and MLR with complete cases or full-information ML; WLSMV for ordered items (thresholds,
  delta / theta); admissibility checks before interpretation; fit indices with the standard / scaled / robust variant
  named; nested-model tests with the correct robust corrections; modification indices only as exploratory prompts.
- **Paths and latent SEM:** recursive models with observed and latent variables, mediation (parallel, serial; named
  indirect, direct and total effects, delta-method SE, optional seeded percentile bootstrap); no causal wording.
  Latent interactions (moderation) are not supported yet and are refused with an explanation.
- **Measurement quality and groups:** omega, AVE and HTMT with their definitions (no automated validity verdicts);
  multigroup models, measurement invariance for continuous and ordered items with auditable partial invariance, a
  latent-means gate and separate structural equality tests.
- **Results:** publication diagrams (SVG / PDF / PNG), a compact table and narrative, three explanation levels, the
  five R views (including an exact replay script and educational code), a publication export, and a synthetic worked
  example (invented nursing-attitude items, not a validated measure). Projects save and reopen the SEM state.
- **Corrections:** UTC offsets with invalid minute or hour fields (e.g. `+01:60`) are refused instead of silently
  shifted (AUD163-001); two fall-back clock times of one night stay two distinct instants (AUD163-002).
- **Engine:** bundled offline R packages lavaan 0.7-4 and semTools 0.5-10 (with pbivnorm and quadprog); every result
  records its options, seed, warnings and engine versions.
- **Known limitations:** no BCa bootstrap and no bootstrap for multigroup or ordered models; standardized indirect /
  total effects without SE; diagram positions are kept for the session only; labels of large diagrams need zoom; some
  routes are verified by exact R replay only (e.g. FIML multigroup invariance). Details:
  [release notes](docs/v1.7.0/RELEASE_NOTES_v1.7.0.md).
- **Testing:** acceptance kit `SX-ACC-1.7.0-1` (532 checks = the 509 of 1.6.3 + case S170), testing adapter 0.12.0,
  qualification runner F170.

**Current version: 1.7.0** (December 2026; private candidate until released), for Windows x64, distributed as a
portable ZIP (no installer). 1.7.0 adds CFA / SEM to 1.6.3 as listed under **New in 1.7.0** above
([release notes](docs/v1.7.0/RELEASE_NOTES_v1.7.0.md)); the 1.6.3 corrections
([release notes](docs/v1.6.3/RELEASE_NOTES_v1.6.3.md)) and every earlier release below are included.

**Download (1.7.0):** not available yet (private candidate). After a release: the
[release v1.7.0](https://github.com/rursteve2/statexplore/releases/tag/v1.7.0): `StatExplore-1.7.0-portable.zip`
(unzip it and run `StatExplore\StatExplore.exe`), with `SHA256SUMS.txt`, the source `statexplore-1.7.0-source.zip`, the
acceptance kit `StatExplore-1.7.0-Acceptance-Kit.zip`, the ATA pilot kit `StatExplore-1.7.0-ATA-Pilot-Kit.zip`, the
qualification runner `StatExplore-1.7.0-Qualification-Runner.zip`, the evidence bundle `StatExplore-1.7.0-Evidence.zip`
and the public Permanent Fixtures archives v0.19.0 / v0.19.1 (`@@BUILD`).
