"""v1.5.0 MI predeclared defaults (M04/M05/M03): pinned BEFORE the implementation.

The JSON contract `tests/fixtures/v150/mi_predeclared_defaults.json` was committed before `statexplore.mi` existed; these
tests fail until the implementation uses exactly those defaults and thresholds (no silent change of a predeclared value).
"""
from __future__ import annotations

import json
from pathlib import Path

FIX = Path(__file__).parent / "fixtures" / "v150"
PRE = json.loads((FIX / "mi_predeclared_defaults.json").read_text(encoding="utf-8"))


def test_M05_predeclared_adaptive_m_rule_constants():
    from statexplore.mi import defaults as d

    a = PRE["adaptive_m"]
    assert (d.M_FLOOR, d.M_MIN_POOLED, d.M_MAX) == (a["m_floor"], a["m_min_pooled"], a["m_max"])
    assert d.MCSE_TARGET_FRACTION == a["mcse_target_fraction_of_se"]
    it = PRE["iterations"]
    assert (d.MAXIT_DEFAULT, d.MAXIT_MIN, d.MAXIT_MAX) == (it["maxit_default"], it["maxit_min"], it["maxit_max"])


def test_M05_predeclared_round_half_up_not_bankers():
    from statexplore.mi.defaults import round_half_up

    assert [round_half_up(x) for x in (19.5, 20.5, 37.49, 37.5, 62.5, 0.5)] == [20, 21, 37, 38, 63, 1]


def test_M04_predeclared_pmm_and_flag_thresholds():
    from statexplore.mi import defaults as d

    p, f = PRE["pmm"], PRE["flags"]
    assert (d.DONORS_DEFAULT, d.DONORS_MIN, d.DONORS_MAX) == (p["donors_default"], p["donors_min"], p["donors_max"])
    assert d.SPARSE_CATEGORY_MIN == f["sparse_category_min_count"]
    assert d.COLLINEAR_ABS_R == f["collinearity_abs_r"]
    assert d.DONORS_WARN_FACTOR == 10


def test_M03_predeclared_mcar_convention_and_tolerances():
    from statexplore.mi import defaults as d

    m = PRE["mcar_little"]
    assert (d.EM_TOL, d.EM_MAX_ITER, d.MCAR_MIN_VARIABLES, d.MCAR_MIN_OBS_PER_VARIABLE) == (
        m["em_tol"], m["em_max_iter"], m["min_variables"], m["min_observed_per_variable"])
    assert d.SINGULAR_REL_EIGEN == m["singular_rel_eigen"]


def test_M01_predeclared_cell_state_codes_and_precedence():
    from statexplore.mi.missingness import CellState

    c = PRE["cell_states"]["codes"]
    assert {s.name.lower(): int(s) for s in CellState} == c


def test_M06_predeclared_resource_limits_and_rng():
    from statexplore.mi import defaults as d

    lim = PRE["resource_limits_default"]
    got = d.ResourceLimits()
    assert (got.max_m, got.max_cells_per_imputation, got.max_archive_bytes, got.max_member_uncompressed_bytes,
            got.max_seconds, got.max_project_mi_bytes) == (
        lim["max_m"], lim["max_cells_per_imputation"], lim["max_archive_bytes"], lim["max_member_uncompressed_bytes"],
        lim["max_seconds"], lim["max_project_mi_bytes"])
    assert list(d.RNG_KIND) == PRE["rng"]["kind"]
    assert (d.PASSIVE_TOL_REL, d.PASSIVE_TOL_ABS) == (PRE["passive"]["tolerance_rel"], PRE["passive"]["tolerance_abs"])
    assert (d.HEATMAP_ROW_CAP, d.DISPLAY_SAMPLE_SEED) == (PRE["display"]["heatmap_row_cap"],
                                                         PRE["display"]["display_sample_seed"])
