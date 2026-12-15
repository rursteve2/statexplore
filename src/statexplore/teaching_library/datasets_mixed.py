"""v1.6.0 workstream E: synthetic teaching datasets for the structured mixed-model worked examples (L02 / L04).

Same contract as teaching_library.datasets (fixed seeds, numpy Generator(PCG64), data dictionary, ground truth,
byte-pinned CSVs under tests/fixtures/v160/PF127_mixed_teaching/data). Registered into datasets.DATASETS.
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from .datasets import DatasetSpec, Var, _rng


def _pain_wards(seed: int) -> pd.DataFrame:
    """10 wards x 8 patients x 5 weekly pain ratings; patient IDs are numbered WITHIN each ward (1..8), so the
    nesting must be declared (ward:patient)."""
    g = _rng(seed)
    rows: list[dict[str, Any]] = []
    tau0, tau1, rho = 1.0, 0.25, -0.3
    for w in range(1, 11):
        arm = "Protocol" if w % 2 == 0 else "Control"
        u_w = g.normal(0, 0.5)
        for pid in range(1, 9):
            z1, z2 = g.normal(0, 1, 2)
            b0 = tau0 * z1
            b1 = tau1 * (rho * z1 + np.sqrt(1 - rho ** 2) * z2)
            for week in range(5):
                mu = 6.0 + u_w + b0 + (-0.3 + b1) * week - 0.25 * week * (arm == "Protocol")
                rows.append({"ward": f"W{w:02d}", "patient": pid, "arm": arm, "week": week,
                             "pain": float(np.round(np.clip(mu + g.normal(0, 0.6), 0, 10), 1))})
    return pd.DataFrame(rows)[["ward", "patient", "arm", "week", "pain"]]


def _falls(seed: int) -> pd.DataFrame:
    """20 wards x 12 months of inpatient falls with the month's patient-days as the exposure."""
    g = _rng(seed)
    rows: list[dict[str, Any]] = []
    for w in range(1, 21):
        prog = "Yes" if w > 10 else "No"
        u = g.normal(0, 0.35)
        base_days = g.integers(550, 900)
        for m in range(1, 13):
            days = int(base_days + g.integers(-60, 61))
            staffing = float(np.round(g.normal(7.5, 0.8), 1))
            eta = np.log(3.0 / 1000) + u + np.log(0.75) * (prog == "Yes") - 0.1 * (staffing - 7.5)
            rows.append({"ward": f"W{w:02d}", "month": m, "programme": prog, "staffing": staffing,
                         "patient_days": days, "falls": int(g.poisson(days * np.exp(eta)))})
    return pd.DataFrame(rows)[["ward", "month", "programme", "staffing", "patient_days", "falls"]]


SPECS: tuple[DatasetSpec, ...] = (
    DatasetSpec("ds.pain_wards_long", "Weekly pain ratings of patients nested in wards", "nursing", 160501,
                "10 wards (5 control wards with usual care, 5 with a pain-management protocol, assigned by ward) x 8 patients x 5 "
                "weekly ratings (week 0-4), one row per rating. Patient IDs are numbered 1-8 WITHIN each ward: "
                "patient 3 of ward W01 is not patient 3 of ward W02 (declare the nesting ward:patient).",
                "pain = 6.0 + u_ward + b0 + (-0.3 + b1) week - 0.25 week x protocol + e; ward SD 0.5; patient "
                "random intercept SD 1.0 and slope SD 0.25 per week with correlation -0.3; residual SD 0.6; clipped "
                "to 0-10 and rounded to 0.1.",
                {"ward": Var("Ward", "id", "group"),
                 "patient": Var("Patient number within ward", "id", "id"),
                 "arm": Var("Ward arm", "binary", "predictor", levels=("Control", "Protocol")),
                 "week": Var("Week since admission", "time", "time", "weeks"),
                 "pain": Var("Pain rating (0-10)", "continuous", "outcome", "points")},
                _pain_wards),
    DatasetSpec("ds.falls_wards", "Monthly inpatient falls per ward with patient-days", "clinical", 160502,
                "20 wards x 12 months; falls counted per ward-month with the month's patient-days (exposure); 10 "
                "wards run a falls-prevention programme (ward-level); nurse staffing in hours per patient-day.",
                "falls ~ Poisson(patient_days x exp(log(3/1000) + u_ward + log(0.75) programme - 0.1 (staffing - "
                "7.5))); ward SD 0.35 on the log scale (true rate ratio of the programme 0.75, conditional on the "
                "ward).",
                {"ward": Var("Ward", "id", "group"),
                 "month": Var("Month", "time", "time"),
                 "programme": Var("Falls-prevention programme", "binary", "predictor", levels=("No", "Yes")),
                 "staffing": Var("Nurse hours per patient-day", "continuous", "predictor", "hours"),
                 "patient_days": Var("Patient-days in the month", "continuous", "exposure", "days"),
                 "falls": Var("Number of falls", "count", "outcome")},
                _falls),
)
