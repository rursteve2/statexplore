"""v1.6.0 workstream D: synthetic teaching datasets for the PCA / EFA worked examples (F01-F08).

Same contract as teaching_library.datasets (fixed seeds, numpy Generator(PCG64), data dictionary, ground truth,
byte-pinned CSVs under tests/fixtures/v160/PF127_efa_teaching/data). Registered into datasets.DATASETS.
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from .datasets import DatasetSpec, Var, _rng


def _r1(x) -> np.ndarray:
    return np.round(np.asarray(x, float), 1)


def _factor_scores(g: np.random.Generator, n: int, phi: np.ndarray) -> np.ndarray:
    return g.normal(0, 1, (n, phi.shape[0])) @ np.linalg.cholesky(phi).T


SYMPTOMS9 = ("fatigue", "weakness", "low_energy", "nausea", "appetite_loss", "stomach_pain", "worry", "low_mood",
             "irritability")
# pattern: fatigue cluster (F1), digestive cluster (F2), mood cluster (F3); one cross-loading (low_mood on F1)
SYM_LOAD = np.array([[0.80, 0, 0], [0.70, 0, 0], [0.65, 0, 0], [0, 0.75, 0], [0, 0.70, 0], [0, 0.60, 0],
                     [0, 0, 0.75], [0.25, 0, 0.60], [0, 0, 0.55]])
SYM_PHI = np.array([[1.0, 0.30, 0.40], [0.30, 1.0, 0.20], [0.40, 0.20, 1.0]])


def _symptoms9(seed: int) -> pd.DataFrame:
    g = _rng(seed)
    n = 400
    F = _factor_scores(g, n, SYM_PHI)
    h2 = np.sum((SYM_LOAD @ SYM_PHI) * SYM_LOAD, axis=1)
    cols: dict[str, Any] = {"patient": np.arange(1, n + 1)}
    for j, nm in enumerate(SYMPTOMS9):
        z = F @ SYM_LOAD[j] + np.sqrt(1 - h2[j]) * g.normal(0, 1, n)
        cols[nm] = _r1(np.clip(5 + 2 * z, 0, 10))
    return pd.DataFrame(cols)


CLIMATE8 = ("workload1", "workload2", "workload3", "workload4", "support1", "support2", "support3", "support4")
CLI_LOAD = np.array([[0.75, 0], [0.70, 0], [0.65, 0], [0.60, 0], [0, 0.75], [0, 0.70], [0, 0.65], [0, 0.60]])
CLI_PHI = np.array([[1.0, -0.35], [-0.35, 1.0]])
CLI_THR = np.array([-0.7, 0.0, 0.7])


def _climate8(seed: int) -> pd.DataFrame:
    g = _rng(seed)
    n = 500
    F = _factor_scores(g, n, CLI_PHI)
    h2 = np.sum((CLI_LOAD @ CLI_PHI) * CLI_LOAD, axis=1)
    cols: dict[str, Any] = {"nurse": np.arange(1, n + 1)}
    for j, nm in enumerate(CLIMATE8):
        z = F @ CLI_LOAD[j] + np.sqrt(1 - h2[j]) * g.normal(0, 1, n)
        cols[nm] = np.searchsorted(CLI_THR + 0.1 * (j % 3 - 1), z) + 1
    return pd.DataFrame(cols)


ABILITY6 = ("vocabulary", "reading", "verbal_analogies", "arithmetic", "number_series", "geometry")
ABI_LOAD = np.array([[0.85, 0], [0.75, 0], [0.65, 0.15], [0, 0.80], [0, 0.70], [0.10, 0.60]])
ABI_PHI = np.array([[1.0, 0.0], [0.0, 1.0]])
ABI_SD = np.array([15.0, 12.0, 10.0, 8.0, 6.0, 5.0])


def _ability6(seed: int) -> pd.DataFrame:
    g = _rng(seed)
    n = 250
    F = _factor_scores(g, n, ABI_PHI)
    h2 = np.sum(ABI_LOAD ** 2, axis=1)
    cols: dict[str, Any] = {"student": np.arange(1, n + 1)}
    for j, nm in enumerate(ABILITY6):
        z = F @ ABI_LOAD[j] + np.sqrt(1 - h2[j]) * g.normal(0, 1, n)
        cols[nm] = _r1(50 + ABI_SD[j] * z)
    return pd.DataFrame(cols)


_LIK4 = ("1", "2", "3", "4")
SPECS: tuple[DatasetSpec, ...] = (
    DatasetSpec("ds.efa_symptoms9", "Nine symptom-severity items with three correlated symptom clusters", "clinical",
                160401,
                "400 patients rate nine symptoms (0-10): fatigue (fatigue, weakness, low_energy), digestive (nausea, "
                "appetite_loss, stomach_pain) and mood (worry, low_mood, irritability).",
                "Three correlated common factors (phi 0.30, 0.40, 0.20), simple-structure loadings 0.55-0.80 and one "
                "cross-loading (low_mood 0.25 on the fatigue factor); standardized responses 5 + 2 z clipped to 0-10 "
                "and rounded to 0.1.",
                {"patient": Var("Patient ID", "id", "id"),
                 **{nm: Var(f"Symptom severity: {nm.replace('_', ' ')} (0-10)", "continuous", "outcome", "points")
                    for nm in SYMPTOMS9}},
                _symptoms9),
    DatasetSpec("ds.efa_climate8", "Eight four-point ward-climate items: workload and support", "nursing", 160402,
                "500 nurses rate eight statements from 1 (disagree) to 4 (agree): four on workload "
                "and four on team support.",
                "Two correlated latent factors (phi = -0.35: more workload, less support), latent loadings 0.60-0.75; "
                "latent responses cut at thresholds -0.7, 0, 0.7 shifted by -0.1 / 0 / 0.1. Every category and "
                "every bivariate cell is observed.",
                {"nurse": Var("Nurse ID", "id", "id"),
                 **{nm: Var(f"Ward climate: {nm[:-1]} item {nm[-1]} (1-4)", "ordinal", "outcome", levels=_LIK4)
                    for nm in CLIMATE8}},
                _climate8),
    DatasetSpec("ds.efa_ability6", "Six ability test scores (verbal and numerical)", "general", 160403,
                "250 students take six tests: vocabulary, reading, verbal analogies (verbal) and arithmetic, number "
                "series, geometry (numerical).",
                "Two uncorrelated common factors, loadings 0.60-0.85 with two small cross-loadings (0.15, 0.10); scores "
                "50 + SD z with test SDs 15, 12, 10, 8, 6, 5 (so covariance and correlation PCA differ), rounded to 0.1.",
                {"student": Var("Student ID", "id", "id"),
                 **{nm: Var(f"Test score: {nm.replace('_', ' ')}", "continuous", "outcome", "points")
                    for nm in ABILITY6}},
                _ability6),
)
