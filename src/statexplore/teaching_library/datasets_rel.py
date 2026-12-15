"""v1.6.0 workstream B: synthetic teaching datasets for the reliability worked examples (R01-R08).

Same contract as teaching_library.datasets (fixed seeds, numpy Generator(PCG64), data dictionary, ground truth,
byte-pinned CSVs under tests/fixtures/v160/PF127_rel_teaching/data). Registered into datasets.DATASETS.
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from .datasets import DatasetSpec, Var, _rng


def _r1(x) -> np.ndarray:
    return np.round(np.asarray(x, float), 1)


def _wellbeing(seed: int) -> pd.DataFrame:
    g = _rng(seed)
    n = 200
    f = g.normal(0, 1, n)
    cols: dict[str, Any] = {"respondent": np.arange(1, n + 1)}
    for i, lam in enumerate([0.8, 0.75, 0.7, 0.65, 0.55, 0.5], start=1):
        z = lam * f + np.sqrt(1 - lam ** 2) * g.normal(0, 1, n)
        cols[f"wb{i}"] = _r1(np.clip(5 + 1.8 * z, 0, 10))
    return pd.DataFrame(cols)


SYMPTOMS = ("tired", "sleep", "energy", "concentrate", "nausea", "appetite", "taste", "bowel", "pain_day",
            "pain_night", "pain_move", "pain_rest")


def _symptoms(seed: int) -> pd.DataFrame:
    g = _rng(seed)
    n = 400
    gen = g.normal(0, 1, n)
    grp = g.normal(0, 1, (n, 3))
    cols: dict[str, Any] = {"patient": np.arange(1, n + 1)}
    gl = [0.6, 0.55, 0.65, 0.5, 0.6, 0.55, 0.5, 0.6, 0.55, 0.6, 0.5, 0.55]
    sl = [0.5, 0.45, 0.4, 0.5, 0.45, 0.5, 0.4, 0.45, 0.5, 0.45, 0.5, 0.4]
    names = SYMPTOMS
    for j, nm in enumerate(names):
        z = gl[j] * gen + sl[j] * grp[:, j // 4] + np.sqrt(1 - gl[j] ** 2 - sl[j] ** 2) * g.normal(0, 1, n)
        cols[nm] = _r1(np.clip(5 + 2 * z, 0, 10))
    return pd.DataFrame(cols)


def _quiz(seed: int) -> pd.DataFrame:
    g = _rng(seed)
    n = 250
    th = g.normal(0, 1, n)
    cols: dict[str, Any] = {"student": np.arange(1, n + 1)}
    for i, b in enumerate(np.linspace(-1.2, 1.2, 8), start=1):
        p = 1 / (1 + np.exp(-(1.3 * th - b)))
        cols[f"q{i}"] = (g.uniform(0, 1, n) < p).astype(int)
    return pd.DataFrame(cols)


def _pain_ordinal(seed: int) -> pd.DataFrame:
    g = _rng(seed)
    n = 500
    f = g.normal(0, 1, n)
    cols: dict[str, Any] = {"patient": np.arange(1, n + 1)}
    for i, (lam, d) in enumerate(zip([0.7, 0.65, 0.6, 0.65, 0.55], [0.0, 0.15, -0.15, 0.1, -0.1]), start=1):
        z = lam * f + np.sqrt(1 - lam ** 2) * g.normal(0, 1, n)
        cols[f"pain{i}"] = np.searchsorted(np.array([-0.7, 0.0, 0.7]) + d, z)
    return pd.DataFrame(cols)


_LIK = ("0", "1", "2", "3")
SPECS: tuple[DatasetSpec, ...] = (
    DatasetSpec("ds.wellbeing6", "Six-item nurse wellbeing scale (0-10 visual analogue items)", "nursing", 160201,
                "200 nurses answer six 0-10 visual analogue wellbeing items of one scale (complete data).",
                "One common factor with loadings 0.8, 0.75, 0.7, 0.65, 0.55, 0.5 (congeneric), item SD 1.8 before "
                "clipping to 0-10 and rounding to 0.1.",
                {"respondent": Var("Respondent ID", "id", "id"),
                 **{f"wb{i}": Var(f"Wellbeing item {i} (0-10)", "continuous", "outcome", "points") for i in range(1, 7)}},
                _wellbeing),
    DatasetSpec("ds.symptoms12", "Twelve symptom-severity items with three symptom clusters", "clinical", 160202,
                "400 patients rate 12 symptoms (0-10) in three clusters of four items: fatigue (items 1-4), "
                "digestive (5-8) and pain (9-12).",
                "Bifactor model: general loadings 0.5-0.65 and group loadings 0.4-0.5 on three clusters (items 1-4, "
                "5-8, 9-12), uncorrelated factors; scores 5 + 2 z clipped to 0-10, rounded to 0.1.",
                {"patient": Var("Patient ID", "id", "id"),
                 **{nm: Var(f"Symptom severity: {nm.replace('_', ' ')} (0-10)", "continuous", "outcome", "points")
                    for nm in SYMPTOMS}},
                _symptoms),
    DatasetSpec("ds.quiz8", "Eight-question knowledge quiz scored correct / incorrect", "general", 160203,
                "250 students answer 8 questions scored 1 = correct, 0 = incorrect.",
                "Rasch-like model: P(correct) = logistic(1.3 theta - b), difficulties b from -1.2 to 1.2 (unequal "
                "item difficulty by design).",
                {"student": Var("Student ID", "id", "id"),
                 **{f"q{i}": Var(f"Question {i} (1 = correct)", "binary", "outcome") for i in range(1, 9)}},
                _quiz),
    DatasetSpec("ds.pain_ordinal5", "Five ordinal pain-interference items (0-3)", "clinical", 160204,
                "500 patients answer five items: 0 = not at all, 1 = a little, 2 = moderately, 3 = a lot.",
                "Latent one-factor model, loadings 0.7, 0.65, 0.6, 0.65, 0.55; thresholds -0.7, 0, 0.7 shifted by up to "
                "0.15 per item. Every category and every bivariate cell is observed (no sparse cells).",
                {"patient": Var("Patient ID", "id", "id"),
                 **{f"pain{i}": Var(f"Pain interference item {i} (0-3)", "ordinal", "outcome", levels=_LIK)
                    for i in range(1, 6)}},
                _pain_ordinal),
)
