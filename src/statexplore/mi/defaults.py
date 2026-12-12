"""Predeclared defaults and thresholds of the missing-data / MI service (v1.5.0, M01-M07).

Every value here equals `tests/fixtures/v150/mi_predeclared_defaults.json` (schema sx-mi-defaults/1), which was committed
before this module existed (tests/test_v150_mi_predeclared.py). They are technical contract values, not owner votes;
changing one needs a new schema id and a recorded reason. Decisions use the unrounded values; display goes through
`statexplore.core.numfmt`.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

DEFAULTS_SCHEMA = "sx-mi-defaults/1"

# ---- adaptive m (OD12, M05) ------------------------------------------------------------------------------------------
M_FLOOR = 20                    # m_recommended = max(M_FLOOR, round_half_up(pct incomplete rows among the targets))
M_MIN_POOLED = 2                # m = 1 is never pooled MI
M_MAX = 500
MCSE_TARGET_FRACTION = 0.10     # target: Monte Carlo SE of a pooled estimate <= 10 % of its total SE

# ---- iterations (chain stabilization; separate from m) ---------------------------------------------------------------
MAXIT_DEFAULT = 10
MAXIT_MIN = 1
MAXIT_MAX = 200

# ---- PMM ---------------------------------------------------------------------------------------------------------------
DONORS_DEFAULT = 5
DONORS_MIN = 1
DONORS_MAX = 50
DONORS_WARN_FACTOR = 10         # warn when observed values < 10 * donors; block when < donors

# ---- recommendation flags -----------------------------------------------------------------------------------------------
SPARSE_CATEGORY_MIN = 5
COLLINEAR_ABS_R = 0.999

# ---- Little's MCAR test (M03) -----------------------------------------------------------------------------------------
EM_TOL = 1e-12                  # max |change| / max(1, |value|) over mu and Sigma
EM_MAX_ITER = 100_000
MCAR_MIN_VARIABLES = 2
MCAR_MIN_OBS_PER_VARIABLE = 3
SINGULAR_REL_EIGEN = 1e-10      # smallest / largest eigenvalue of the EM covariance below this: singular

# ---- passive variables ------------------------------------------------------------------------------------------------
PASSIVE_TOL_REL = 1e-12
PASSIVE_TOL_ABS = 1e-12

# ---- RNG ---------------------------------------------------------------------------------------------------------------
RNG_KIND = ("L'Ecuyer-CMRG", "Inversion", "Rejection")

# ---- display -----------------------------------------------------------------------------------------------------------
HEATMAP_ROW_CAP = 2000
DISPLAY_SAMPLE_SEED = 20261211


@dataclass(frozen=True)
class ResourceLimits:
    """Configurable resource limits (OD23). A plan above a limit is refused with `mi.plan.budget_exceeded` /
    `mi.store.size_limit` and an explicit smaller alternative; nothing is lowered silently."""

    max_m: int = M_MAX
    max_cells_per_imputation: int = 5_000_000
    max_archive_bytes: int = 512 * 1024 * 1024
    max_member_uncompressed_bytes: int = 1024 * 1024 * 1024
    max_seconds: float = 3600
    max_project_mi_bytes: int = 2 * 1024 * 1024 * 1024

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "ResourceLimits":
        known = set(cls.__dataclass_fields__)
        return cls(**{k: v for k, v in d.items() if k in known})


def round_half_up(x: float) -> int:
    """Round half up (20.5 -> 21), exactly on the decimal value of the float's shortest repr (never banker's rounding)."""
    if not math.isfinite(x):
        raise ValueError("round_half_up needs a finite number")
    return int(Decimal(repr(float(x))).quantize(Decimal(1), rounding=ROUND_HALF_UP))
