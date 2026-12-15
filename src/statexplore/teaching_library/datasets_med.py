"""v1.6.0 workstream G: synthetic teaching datasets for the multilevel mediation / moderation worked examples (M01 / M05).

Same contract as teaching_library.datasets (fixed seeds, numpy Generator(PCG64), data dictionary, ground truth,
byte-pinned CSVs under tests/fixtures/v160/PF127_med_teaching/data). Registered into datasets.DATASETS.
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from .datasets import DatasetSpec, Var, _rng


def _ward_strain(seed: int) -> pd.DataFrame:
    """45 wards with 8-11 nurses each (1-1-1 design): workload X, stress M and exhaustion Y all measured per nurse.
    The within- and between-ward paths differ by construction (a_w b_w = 0.20, a_b b_b = 0.07 on the latent ward
    means)."""
    g = _rng(seed)
    rows: list[dict[str, Any]] = []
    for w in range(1, 46):
        n = int(g.integers(8, 12))
        xb = g.normal(0, 1.0)                             # ward workload level (deviation from 6 patients)
        u_m, u_y = g.normal(0, 0.4), g.normal(0, 0.4)
        mb = 0.7 * xb + u_m                               # between part of stress
        for k in range(1, n + 1):
            xw = g.normal(0, 1.2)
            mw = 0.4 * xw + g.normal(0, 0.8)              # within part of stress
            y = 3.0 + 0.5 * mw + 0.1 * mb + 0.1 * xw + 0.2 * xb + u_y + g.normal(0, 0.7)
            rows.append({"ward": f"W{w:02d}", "nurse": k, "workload": float(np.round(6.0 + xb + xw, 1)),
                         "stress": float(np.round(5.0 + mb + mw, 2)), "exhaustion": float(np.round(y, 2))})
    return pd.DataFrame(rows)[["ward", "nurse", "workload", "stress", "exhaustion"]]


def _overtime_support(seed: int) -> pd.DataFrame:
    """40 wards x 10 nurses (cross-level moderation): overtime hours per nurse (raw and centred within the ward, the
    within component built in pairs +d / -d so every ward mean of overtime_w is exactly 0) and the ward's leadership
    support score (level 2)."""
    g = _rng(seed)
    rows: list[dict[str, Any]] = []
    for w in range(1, 41):
        support = float(np.round(g.normal(0, 1), 1))
        ward_mean = float(np.round(g.normal(12, 2.0), 1))
        u0, u1 = g.normal(0, 0.5), g.normal(0, 0.1)
        d = np.round(g.uniform(0.2, 5.0, 5), 1)
        devs = np.ravel(np.column_stack([d, -d]))
        for k, xw in enumerate(devs, 1):
            y = 5.0 + (0.35 + u1) * xw - 0.2 * support - 0.15 * xw * support + u0 + g.normal(0, 0.7)
            rows.append({"ward": f"W{w:02d}", "nurse": k, "support": support,
                         "overtime": float(np.round(ward_mean + xw, 1)), "overtime_w": float(xw),
                         "exhaustion": float(np.round(y, 2))})
    return pd.DataFrame(rows)[["ward", "nurse", "support", "overtime", "overtime_w", "exhaustion"]]


SPECS: tuple[DatasetSpec, ...] = (
    DatasetSpec("ds.ward_strain", "Workload, stress and exhaustion of nurses nested in wards", "nursing", 160601,
                "45 wards with 8-11 nurses each (421 nurses), one row per nurse; workload (patients per shift), "
                "perceived stress and emotional exhaustion measured on each nurse (a 1-1-1 design: X, M and Y at level "
                "1). Nurse numbers restart in every ward. Cross-sectional synthetic data: the temporal order X -> M -> "
                "Y is an assumption of the teaching scenario, not a property of the data.",
                "workload = 6 + x_b + x_w (ward part x_b ~ N(0, 1), nurse part x_w ~ N(0, 1.2^2)); stress = 5 + m_b + "
                "m_w with m_w = 0.4 x_w + e (SD 0.8) and m_b = 0.7 x_b + u (SD 0.4); exhaustion = 3 + 0.5 m_w + 0.1 "
                "m_b + 0.1 x_w + 0.2 x_b + ward effect (SD 0.4) + e (SD 0.7). True within indirect a_w b_w = 0.4 x "
                "0.5 = 0.20; true between indirect a_b b_b = 0.7 x 0.1 = 0.07 (in terms of the latent ward means; "
                "observed ward means of 8-11 nurses estimate them with error).",
                {"ward": Var("Ward", "id", "group"),
                 "nurse": Var("Nurse number within ward", "id", "id"),
                 "workload": Var("Workload (patients per shift)", "continuous", "predictor", "patients"),
                 "stress": Var("Perceived stress score", "continuous", "predictor", "points"),
                 "exhaustion": Var("Emotional exhaustion score", "continuous", "outcome", "points")},
                _ward_strain),
    DatasetSpec("ds.overtime_support", "Overtime, ward leadership support and exhaustion (cross-level moderation)",
                "nursing", 160602,
                "40 wards x 10 nurses, one row per nurse. overtime: monthly overtime hours; overtime_w: overtime minus "
                "the ward mean (within-ward component, ward mean exactly 0); support: the ward's standardised "
                "leadership-support score (level 2, constant within the ward); exhaustion: emotional exhaustion score.",
                "exhaustion = 5 + (0.35 + u1) overtime_w - 0.2 support - 0.15 overtime_w x support + u0 + e; ward "
                "random intercept SD 0.5, random overtime slope SD 0.1 (independent), residual SD 0.7. True "
                "conditional slope of overtime_w at support w: 0.35 - 0.15 w (0.50 at w = -1, 0.35 at w = 0, 0.20 at "
                "w = 1).",
                {"ward": Var("Ward", "id", "group"),
                 "nurse": Var("Nurse number within ward", "id", "id"),
                 "support": Var("Ward leadership support (standardised)", "continuous", "predictor", "SD units"),
                 "overtime": Var("Overtime hours in the month", "continuous", "predictor", "hours"),
                 "overtime_w": Var("Overtime minus the ward mean (within-ward component)", "continuous", "predictor",
                                   "hours"),
                 "exhaustion": Var("Emotional exhaustion score", "continuous", "outcome", "points")},
                _overtime_support),
)
