"""v1.7.0 workstream res (E): the SYNTHETIC worked-example dataset of the CFA / SEM lessons.

Psychiatric nursing attitudes, invented for teaching: 450 simulated nurses answer twelve invented five-point
statements written for this example. The items are NOT a published questionnaire and do NOT form a validated clinical
measure or a validated attitude scale: they exist only so that a known three-factor structure (and one known
structural relation) can be recovered and discussed.

Same contract as teaching_library.datasets (fixed seed, numpy Generator(PCG64), data dictionary, ground truth). The
spec is kept in its own registry (SEM_DATASETS) and is not merged into datasets.DATASETS: the v1.6.0 dataset register
(tests/fixtures/v160/PF127_registry) pins that set, and the CSV is byte-pinned under tests/fixtures/v170/res instead.
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from .datasets import DatasetSpec, Var, _rng

NOT_VALIDATED = ("Synthetic teaching data: the twelve attitude statements were invented for this example and do not "
                 "form a validated clinical measure or a validated attitude scale; no real nurse, patient or ward is "
                 "represented.")

FACTORS = {
    "Optimism": ("opt1", "opt2", "opt3", "opt4"),         # therapeutic optimism about recovery
    "Comfort": ("cmf1", "cmf2", "cmf3", "cmf4"),          # comfort when working with people in acute distress
    "Collaboration": ("col1", "col2", "col3", "col4"),    # support for shared decision-making
}
ITEMS = tuple(i for v in FACTORS.values() for i in v)
STATEMENTS = {
    "opt1": "People with severe mental illness can lead fulfilling lives",
    "opt2": "Recovery is a realistic goal for most of the people I care for",
    "opt3": "My work makes a lasting difference to patients",
    "opt4": "Relapse is a setback, not the end of recovery",
    "cmf1": "I feel at ease talking with a patient who is very distressed",
    "cmf2": "I know what to say when a patient is agitated",
    "cmf3": "I can stay calm during a crisis on the ward",
    "cmf4": "I am comfortable spending time with patients who hear voices",
    "col1": "Patients should take part in decisions about their treatment",
    "col2": "Care plans should be written together with the patient",
    "col3": "Families should be involved when the patient agrees",
    "col4": "Patients' own goals should guide the care plan",
}
# standardized latent-response loadings (truth) and the latent relations
LOAD = {"opt1": 0.75, "opt2": 0.80, "opt3": 0.60, "opt4": 0.65, "cmf1": 0.80, "cmf2": 0.70, "cmf3": 0.65,
        "cmf4": 0.55, "col1": 0.75, "col2": 0.80, "col3": 0.55, "col4": 0.70}
PHI_OPT_CMF = 0.35
B_COL_OPT, B_COL_CMF = 0.40, 0.25
THRESHOLDS = np.array([-1.5, -0.5, 0.4, 1.3])
N = 450
SEED = 170501
LIKERT5 = ("1", "2", "3", "4", "5")


def _nursing(seed: int) -> pd.DataFrame:
    g = _rng(seed)
    phi = np.array([[1.0, PHI_OPT_CMF], [PHI_OPT_CMF, 1.0]])
    ex = g.normal(0, 1, (N, 2)) @ np.linalg.cholesky(phi).T
    v_col = B_COL_OPT ** 2 + B_COL_CMF ** 2 + 2 * B_COL_OPT * B_COL_CMF * PHI_OPT_CMF
    col = B_COL_OPT * ex[:, 0] + B_COL_CMF * ex[:, 1] + np.sqrt(1 - v_col) * g.normal(0, 1, N)
    lat = {"Optimism": ex[:, 0], "Comfort": ex[:, 1], "Collaboration": col}
    cols: dict[str, Any] = {"nurse": np.arange(1, N + 1)}
    cols["setting"] = np.where(g.uniform(0, 1, N) < 0.55, "inpatient", "community")
    cols["years"] = np.round(np.clip(g.gamma(2.0, 5.0, N), 0.5, 40.0), 1)
    for f, items in FACTORS.items():
        for it in items:
            lam = LOAD[it]
            z = lam * lat[f] + np.sqrt(1 - lam ** 2) * g.normal(0, 1, N)
            cols[it] = np.searchsorted(THRESHOLDS, z) + 1
    return pd.DataFrame(cols)


SPEC = DatasetSpec(
    "ds.sem_nursing_attitudes", "Synthetic psychiatric nursing attitudes (twelve invented five-point items)", "nursing",
    SEED,
    f"{N} simulated mental-health nurses (inpatient or community setting, years of experience) rate twelve invented "
    "statements from 1 (strongly disagree) to 5 (strongly agree): four on therapeutic optimism, four on comfort with "
    "people in acute distress and four on support for shared decision-making. " + NOT_VALIDATED,
    "Three latent factors: Optimism and Comfort correlate 0.35; Collaboration = 0.40 Optimism + 0.25 Comfort + "
    "residual (unit latent variances). Standardized latent-response loadings 0.55-0.80; five categories cut at "
    "-1.5, -0.5, 0.4, 1.3. No missing values. Setting and years are unrelated to the factors.",
    {"nurse": Var("Nurse number (synthetic)", "id", "id"),
     "setting": Var("Care setting (synthetic)", "binary", "group", levels=("community", "inpatient")),
     "years": Var("Years of mental-health nursing experience (synthetic)", "continuous", "covariate", "years"),
     **{it: Var(f"Invented statement: {STATEMENTS[it]} (1-5)", "ordinal", "outcome", levels=LIKERT5) for it in ITEMS}},
    _nursing,
    notes=(NOT_VALIDATED,))

SEM_DATASETS: dict[str, DatasetSpec] = {SPEC.id: SPEC}

# ---- v1.7.0 integration (integ): registered in the shared teaching registry datasets.DATASETS ----
from . import datasets as _D  # noqa: E402

for _s in SEM_DATASETS.values():
    if _D.DATASETS.get(_s.id, _s) is not _s:
        raise ValueError(f"duplicate teaching dataset {_s.id}")
    _D.DATASETS[_s.id] = _s
