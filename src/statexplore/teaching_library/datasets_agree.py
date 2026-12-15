"""v1.6.0 integration (ifix): synthetic teaching datasets for the agreement worked examples (A01-A09).

Same contract as teaching_library.datasets (fixed seeds, numpy Generator(PCG64), data dictionary, ground truth,
byte-pinned CSVs under tests/fixtures/v160/PF127_agree_teaching/data). Registered into datasets.DATASETS.
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from .datasets import DatasetSpec, Var, _r1, _rng

NURSES4 = ("nurse_a", "nurse_b", "nurse_c", "nurse_d")
ULCER_P = np.array([0.35, 0.30, 0.20, 0.15])
ULCER_BIAS = np.array([0.0, 0.1, -0.1, 0.3])


def _ulcer(seed: int) -> pd.DataFrame:
    g = _rng(seed)
    n = 120
    true = g.choice(np.arange(1, 5), size=n, p=ULCER_P)
    cols: dict[str, Any] = {"patient": np.arange(1, n + 1)}
    for j, nm in enumerate(NURSES4):
        lat = true + ULCER_BIAS[j] + g.normal(0, 0.45, n)
        cols[nm] = np.clip(np.rint(lat), 1, 4).astype(int)
    return pd.DataFrame(cols)


WOUND_BIAS = np.array([0.0, 0.4, -0.2])


def _wound(seed: int) -> pd.DataFrame:
    g = _rng(seed)
    n = 36
    true = np.exp(g.normal(2.0, 0.6, n))
    cols: dict[str, Any] = {"wound": np.arange(1, n + 1)}
    for j in range(3):
        cols[f"nurse{j + 1}"] = _r1(np.maximum(true + WOUND_BIAS[j] + g.normal(0, 0.6, n), 0.2))
    cols["planimetry"] = _r1(np.maximum(true + g.normal(0, 0.3, n), 0.2))
    cols["ruler"] = _r1(np.maximum(1.15 * true + g.normal(0, 0.8, n), 0.2))
    return pd.DataFrame(cols)


def _mobility_raters(seed: int) -> pd.DataFrame:
    g = _rng(seed)
    n, k = 40, 6
    s = g.normal(0, 8, n)
    r = g.normal(0, 3, k)
    recs = []
    for i in range(n):
        for j in sorted(g.choice(k, 3, replace=False)):
            recs.append((i + 1, int(j) + 1, round(float(50 + s[i] + r[j] + g.normal(0, 4)), 1)))
    return pd.DataFrame(recs, columns=["patient", "physio", "score"])


def _bp(seed: int) -> pd.DataFrame:
    g = _rng(seed)
    n = 30
    recs = []
    for i in range(n):
        level = g.normal(135, 15)
        b = g.normal(0, 3)
        m = 2 if i % 5 == 4 else 3
        for t in range(m):
            true = level + g.normal(0, 4)
            recs.append((i + 1, t + 1, int(np.rint(true + g.normal(0, 3))), int(np.rint(true + 2 + b + g.normal(0, 3.5)))))
    return pd.DataFrame(recs, columns=["patient", "reading", "cuff", "wrist"])


_STAGE = ("1", "2", "3", "4")
SPECS: tuple[DatasetSpec, ...] = (
    DatasetSpec("ds.ulcer_staging", "Four nurses stage the same pressure injuries", "nursing", 160301,
                "120 patients; four nurses independently grade the pressure injury stage (1-4) from the same "
                "photographs.",
                "True stage drawn with probabilities 0.35 / 0.30 / 0.20 / 0.15; each nurse's latent grade = true stage "
                "+ a nurse tendency (0, +0.1, -0.1, +0.3: nurse_d grades higher) + N(0, 0.45) noise, rounded and "
                "limited to 1-4.",
                {"patient": Var("Patient ID", "id", "id"),
                 **{nm: Var(f"Pressure injury stage given by {nm.replace('_', ' ')} (1-4)", "ordinal", "outcome",
                            levels=_STAGE) for nm in NURSES4}},
                _ulcer),
    DatasetSpec("ds.wound_area", "Wound area measured by three nurses and two methods", "clinical", 160302,
                "36 wounds; three nurses trace each wound (cm^2), and the area is also measured by digital planimetry "
                "and estimated from ruler length x width.",
                "True area log-normal (median e^2 = 7.4 cm^2). Nurse k = true + tendency (0, +0.4, -0.2) + N(0, 0.6); "
                "planimetry = true + N(0, 0.3); ruler = 1.15 x true + N(0, 0.8) (the rectangle over-estimates, more "
                "for large wounds); all rounded to 0.1 and at least 0.2.",
                {"wound": Var("Wound ID", "id", "id"),
                 **{f"nurse{j}": Var(f"Traced wound area, nurse {j}", "continuous", "outcome", "cm^2")
                    for j in (1, 2, 3)},
                 "planimetry": Var("Wound area by digital planimetry (reference method)", "continuous", "outcome",
                                   "cm^2"),
                 "ruler": Var("Wound area from ruler length x width (new method)", "continuous", "outcome", "cm^2")},
                _wound),
    DatasetSpec("ds.mobility_raters_long", "Mobility scores from a pool of physiotherapists (long format)", "nursing",
                160303,
                "40 patients; each is scored (0-100 mobility scale) by 3 of 6 physiotherapists drawn at random, so "
                "raters are crossed with patients but incompletely: one row per rating.",
                "score = 50 + patient effect N(0, 8^2) + physiotherapist effect N(0, 3^2) + error N(0, 4^2), rounded "
                "to 0.1; true ICC(A,1) = 64 / (64 + 9 + 16) = 0.719.",
                {"patient": Var("Patient ID", "id", "id"),
                 "physio": Var("Physiotherapist (rater) code", "nominal", "group"),
                 "score": Var("Mobility score", "continuous", "outcome", "points")},
                _mobility_raters),
    DatasetSpec("ds.bp_devices_long", "Systolic blood pressure by arm cuff and wrist device, repeated", "clinical",
                160304,
                "30 patients; two or three paired readings per patient, each reading taken with the arm cuff "
                "(reference) and the wrist device at the same time: one row per paired reading.",
                "Patient level N(135, 15^2); the true pressure varies between readings by N(0, 4^2); cuff = true + "
                "N(0, 3^2); wrist = true + 2 + patient-specific device offset N(0, 3^2) + N(0, 3.5^2); rounded to "
                "whole mmHg. Every fifth patient has two readings (unbalanced).",
                {"patient": Var("Patient ID", "id", "id"),
                 "reading": Var("Reading number", "count", "auxiliary"),
                 "cuff": Var("Systolic blood pressure, arm cuff (method A)", "continuous", "outcome", "mmHg"),
                 "wrist": Var("Systolic blood pressure, wrist device (method B)", "continuous", "outcome", "mmHg")},
                _bp),
)
