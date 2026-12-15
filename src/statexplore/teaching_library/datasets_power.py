"""v1.6.0 workstream H: synthetic pilot datasets for the power-planning worked examples (P01 pilot ICC, P04 pilot alpha).

Same contract as teaching_library.datasets (fixed seeds, numpy Generator(PCG64), data dictionary, ground truth,
byte-pinned CSVs under tests/fixtures/v160/PF127_power_teaching/data). Registered into datasets.DATASETS. A pilot gives
an uncertain planning value; the worked examples show how it is estimated and the lessons why a range of values is then
simulated instead of one point value.
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from .datasets import DatasetSpec, Var, _rng


def _pilot_wards(seed: int) -> pd.DataFrame:
    """12 wards x 8 patients, one patient-reported mobility score each (balanced, no treatment)."""
    g = _rng(seed)
    rows: list[dict[str, Any]] = []
    for w in range(1, 13):
        u = g.normal(0, np.sqrt(0.6))
        for pid in range(1, 9):
            rows.append({"ward": f"W{w:02d}", "patient": pid,
                         "mobility": float(np.round(50.0 + u + g.normal(0, np.sqrt(5.4)), 1))})
    return pd.DataFrame(rows)[["ward", "patient", "mobility"]]


def _pilot_scale(seed: int) -> pd.DataFrame:
    """60 respondents x 6 items of a 1-5 self-efficacy scale (one common factor, loadings 0.6-0.75)."""
    g = _rng(seed)
    lam = np.array([0.75, 0.7, 0.65, 0.6, 0.7, 0.65])
    f = g.normal(0, 1, 60)
    z = f[:, None] * lam + g.normal(0, 1, (60, 6)) * np.sqrt(1 - lam ** 2)
    x = 1 + (z > -1.2).astype(int) + (z > -0.4).astype(int) + (z > 0.4).astype(int) + (z > 1.2).astype(int)
    df = pd.DataFrame(x, columns=[f"item{i}" for i in range(1, 7)])
    df.insert(0, "respondent", np.arange(1, 61))
    return df


SPECS: tuple[DatasetSpec, ...] = (
    DatasetSpec("ds.pilot_wards", "Pilot study: mobility scores of patients in 12 wards", "nursing", 160901,
                "Pilot for a planned cluster-randomized trial: 12 wards x 8 patients, one mobility score per patient "
                "(no intervention yet). Patient numbers restart in every ward (declare ward as the grouping factor).",
                "mobility = 50 + u_ward + e, u_ward ~ N(0, 0.6), e ~ N(0, 5.4) (true ICC 0.1); rounded to 0.1.",
                {"ward": Var("Ward", "id", "group"),
                 "patient": Var("Patient number within ward", "id", "id"),
                 "mobility": Var("Mobility score (0-100)", "continuous", "outcome", "points")},
                _pilot_wards),
    DatasetSpec("ds.pilot_scale", "Pilot study: six-item self-efficacy scale", "general", 160902,
                "Pilot of a new 6-item scale (responses 1-5) in 60 respondents, to plan the main study's sample size "
                "for a precise Cronbach's alpha.",
                "One common factor, standardized loadings 0.75, 0.7, 0.65, 0.6, 0.7, 0.65; latent responses cut at "
                "-1.2, -0.4, 0.4, 1.2 into categories 1-5.",
                {"respondent": Var("Respondent", "id", "id"),
                 **{f"item{i}": Var(f"Self-efficacy item {i} (1-5)", "continuous", "outcome", "points")
                    for i in range(1, 7)}},
                _pilot_scale),
)
