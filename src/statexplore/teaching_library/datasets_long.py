"""v1.6.0 workstream F: synthetic teaching datasets for the longitudinal worked examples (L06 within-between, L07
piecewise growth, L08 residual covariance).

Same contract as teaching_library.datasets (fixed seeds, numpy Generator(PCG64), data dictionary, ground truth,
byte-pinned CSVs under tests/fixtures/v160/PF127_long_teaching/data). Registered into datasets.DATASETS.
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from .datasets import DatasetSpec, Var, _rng


def _typing(seed: int) -> pd.DataFrame:
    """40 typists x 4-12 sessions: faster than one's OWN usual speed -> more errors (within +0.15 per wpm); typists
    who are faster on average make fewer errors (between -0.10 per wpm): opposite signs."""
    g = _rng(seed)
    rows: list[dict[str, Any]] = []
    for i in range(1, 41):
        n = int(g.integers(4, 13))
        mu = g.normal(60, 10)
        exp_years = float(np.round(g.uniform(0, 20), 1))
        u = g.normal(0, 0.8)
        for s in range(1, n + 1):
            x = mu + g.normal(0, 5)
            y = 8 + 0.15 * (x - mu) - 0.10 * (mu - 60) - 0.05 * (exp_years - 10) + u + g.normal(0, 1)
            rows.append({"typist": f"T{i:02d}", "session": s, "speed": float(np.round(x, 1)),
                         "errors": float(np.round(y, 2)), "experience": exp_years})
    return pd.DataFrame(rows)[["typist", "session", "speed", "errors", "experience"]]


def _mobility(seed: int) -> pd.DataFrame:
    """50 patients after hip surgery, 4-7 visits at irregular weeks in 0-12 (week 0 always): fast recovery until week
    4, slower afterwards (continuous piecewise-linear mean)."""
    g = _rng(seed)
    rows: list[dict[str, Any]] = []
    grid = np.arange(1, 13)
    for i in range(1, 51):
        k = int(g.integers(4, 8))
        ts = np.sort(np.concatenate([[0], g.choice(grid, size=k - 1, replace=False)]))
        b0, b1 = g.normal(0, 4), g.normal(0, 0.5)
        for t in ts:
            mu = 20 + 4 * min(t, 4) + 1 * max(t - 4, 0)
            rows.append({"patient": f"H{i:02d}", "week": int(t),
                         "mobility": float(np.round(mu + b0 + b1 * t + g.normal(0, 2.5), 1))})
    return pd.DataFrame(rows)[["patient", "week", "mobility"]]


def _bp(seed: int) -> pd.DataFrame:
    """60 patients x monthly visits 0-5 (about 8 % of later visits missing); systolic BP falls faster with treatment;
    residuals AR(1) over months (SD 6, correlation 0.6 between adjacent months), no separate random effect."""
    g = _rng(seed)
    rows: list[dict[str, Any]] = []
    T = 6
    S = 36.0 * 0.6 ** np.abs(np.subtract.outer(np.arange(T), np.arange(T)))
    L = np.linalg.cholesky(S)
    for i in range(1, 61):
        arm = "Treatment" if i % 2 == 0 else "Placebo"
        e = L @ g.standard_normal(T)
        keep = g.uniform(size=T) > 0.08
        keep[0] = True
        for m in range(T):
            if keep[m]:
                mu = 150 - 1.0 * m - 2.0 * m * (arm == "Treatment")
                rows.append({"patient": f"B{i:02d}", "arm": arm, "month": m, "sbp": float(np.round(mu + e[m], 1))})
    return pd.DataFrame(rows)[["patient", "arm", "month", "sbp"]]


SPECS: tuple[DatasetSpec, ...] = (
    DatasetSpec("ds.typing_wb", "Typing speed and errors: within- and between-typist associations", "general", 160601,
                "40 typists with 4-12 timed sessions each (unbalanced), one row per session. Speed varies around each "
                "typist's own usual speed; experience is a typist-level variable (constant within typist).",
                "errors = 8 + 0.15 (speed - typist mean) - 0.10 (typist mean - 60) - 0.05 (experience - 10) + u + e; "
                "typist mean speed ~ N(60, 10^2), session deviation SD 5, typist SD 0.8, residual SD 1.0. Within "
                "effect +0.15 and between effect -0.10 have opposite signs (contextual effect -0.25).",
                {"typist": Var("Typist", "id", "id"),
                 "session": Var("Session number", "time", "time"),
                 "speed": Var("Typing speed", "continuous", "predictor", "words per minute"),
                 "errors": Var("Errors per 100 words", "continuous", "outcome", "errors"),
                 "experience": Var("Years of typing experience", "continuous", "covariate", "years")},
                _typing),
    DatasetSpec("ds.hip_mobility", "Mobility recovery after hip surgery (irregular visits)", "nursing", 160602,
                "50 patients, 4-7 physiotherapy assessments each at irregular weeks between 0 and 12 (week 0 = "
                "surgery, always assessed), one row per assessment.",
                "mobility = 20 + 4 min(week, 4) + 1 max(week - 4, 0) + b0 + b1 week + e; patient intercept SD 4, "
                "slope SD 0.5 per week (independent), residual SD 2.5: 4 points per week until week 4, 1 point per "
                "week afterwards.",
                {"patient": Var("Patient", "id", "id"),
                 "week": Var("Weeks since surgery", "time", "time", "weeks"),
                 "mobility": Var("Mobility score", "continuous", "outcome", "points")},
                _mobility),
    DatasetSpec("ds.bp_visits", "Systolic blood pressure at monthly visits by arm", "clinical", 160603,
                "60 patients randomised 1:1 to treatment or placebo, systolic blood pressure at months 0-5 (some later "
                "visits missing), one row per visit.",
                "sbp = 150 - 1.0 month - 2.0 month x treatment + e; e AR(1) over the monthly occasions within a "
                "patient with SD 6 and correlation 0.6 between adjacent months.",
                {"patient": Var("Patient", "id", "id"),
                 "arm": Var("Arm", "binary", "predictor", levels=("Placebo", "Treatment")),
                 "month": Var("Month since randomisation", "time", "time", "months"),
                 "sbp": Var("Systolic blood pressure", "continuous", "outcome", "mmHg")},
                _bp),
)
