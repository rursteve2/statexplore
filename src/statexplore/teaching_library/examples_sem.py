"""v1.7.0 workstream res (E): the CFA / SEM worked example around SYNTHETIC psychiatric nursing attitudes.

Two steps on ds.sem_nursing_attitudes (teaching_library/datasets_sem.py): a three-factor CFA, then a latent SEM with
one structural equation (Collaboration on Optimism and Comfort). The five-point items are analysed with ML as
continuous scores, listed explicitly in treat_continuous (the user's recorded acknowledgement; an ordered WLSMV
analysis of the same items is the alternative the lesson names). Every text here says the data are synthetic and the
items are not a validated clinical measure; the structural path is an association in simulated data, not a cause.

Not registered into teaching_library.examples.EXAMPLES: that registry runs registry / mixed / survey / power surfaces
with native-R expected values; the SEM surface is analysis.sem.engine and its checks live in
tests/test_v170_res_example.py (ground truth from the generator, exact R replay). Integration may register it.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from .datasets_sem import FACTORS, ITEMS, NOT_VALIDATED, SPEC

EXAMPLE_ID = "ex.SEM01"
TITLE = "Worked example: attitudes of (synthetic) psychiatric nurses - CFA, then a latent SEM"
CFA_SYNTAX = "".join(f"{f} =~ {' + '.join(items)}\n" for f, items in FACTORS.items())
SEM_SYNTAX = CFA_SYNTAX + "Collaboration ~ b1*Optimism + b2*Comfort\n"
STEPS = (
    "Load the synthetic teaching dataset 'Synthetic psychiatric nursing attitudes' (nothing real is represented).",
    "SEM builder: three factors, four items each (opt1-opt4 Optimism, cmf1-cmf4 Comfort, col1-col4 Collaboration); "
    "marker scaling (first item of each factor fixed to 1).",
    "Estimator ML, complete cases. The items are five-point ratings: list them under 'analyse as continuous' (your "
    "explicit decision, recorded with the model). The ordered alternative is WLSMV.",
    "Fit the CFA; read the fit indices, the standardized loadings and the factor correlations; check admissibility.",
    "Add the structural equation Collaboration ~ Optimism + Comfort and refit; read the standardized paths with "
    "their intervals.",
    "Export the publication diagram (unstandardized and standardized), the compact table and the narrative.",
)
INTERPRETATION = (
    "In these simulated data the three-factor model reproduces the item covariances closely and the paths recover "
    "the values built into the generator. The paths are associations in cross-sectional (simulated) data: they do not "
    "show that optimism or comfort cause support for collaboration. " + NOT_VALIDATED)


def options(**kw: Any):
    from ..analysis.sem import SemOptions

    return SemOptions(treat_continuous=ITEMS, **kw)


def cfa_model():
    from ..analysis.sem import parse

    return parse(CFA_SYNTAX, options(), meta={"title": "Nursing attitudes CFA (synthetic)"})


def sem_model():
    from ..analysis.sem import parse

    return parse(SEM_SYNTAX, options(), meta={"title": "Nursing attitudes SEM (synthetic)"})


def to_dataset(folder) -> Any:
    """Import the synthetic CSV into a NEW core Dataset with the dictionary's measurement levels and roles (as a user
    would declare them). `folder`: a private writable directory."""
    from ..core.importers import import_file
    from .datasets import _MEASURE

    Path(folder).mkdir(parents=True, exist_ok=True)
    p = Path(folder) / "synthetic_sem_nursing_attitudes.csv"
    p.write_text(SPEC.csv_text(), encoding="utf-8", newline="")
    ds = import_file(p)
    for name, v in SPEC.variables.items():
        m = _MEASURE[v.type]
        if m is not None and ds.var(name).measure.value != m:
            ds.set_variable_field(name, "measure", m)
        if v.role == "id":
            ds.set_variable_field(name, "role", "id")
    return ds


def is_example_result(contract: dict[str, Any]) -> bool:
    """A result fitted on (a copy of) the worked-example data: the narrative then repeats the not-validated notice."""
    obs = set((contract.get("binding") or {}).get("kinds") or {})
    return bool(obs) and obs <= set(ITEMS) | {"years"} and len(obs & set(ITEMS)) >= 3 and \
        any(set(v) <= obs for v in FACTORS.values())
