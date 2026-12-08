# Pre-beta VAL fixture (owner decision 42A-02, historical records)

`a7_workflow_b_mmrm_validation.sxp` (SHA-256 `48bb07af417c066b76b0bc832dd3e1778183016dd90e333b822ca21b181ed53f`) was written by `make_fixture.py` running the
UNMODIFIED alpha.7 code (branch base b30350d, before the 42A-02 change). Synthetic data only (60 participants x 4
occasions, seed 4202).

It holds one Gaussian longitudinal workflow B search comparing `ri`, `mmrm_cs` and `mmrm_us` and the two AMD
validation records the alpha.7 code accepted for it: a fixed `mmrm_us` candidate and the whole pipeline (AIC rule,
which selected `mmrm_us`), both holdout of new participants, seed 5, partition identity
`e02ea17cf7ac3607c0a40eaef1fe582dd484d9c00b626d0d40a2ba104018021c`.

These are the only kind of stored AMD validation record of a configuration that 42A-02 now defers (GLMM / CLMM /
workflow A mmrm / survey validation were refused or impossible in every earlier version). `tests/test_pb_val.py`
checks that they still open, re-verify and export with their identities, unchanged, and are labelled as historical
records of a deferred configuration.
