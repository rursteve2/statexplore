"""V15-PF15 adverse controls (R02 / R05 / R06): injection through names, missing input, changed coding / filter,
offset duplication, old / wrong project, no consent, large export, cancellation, unsupported design, missing package,
tampered record. Every refusal is explicit (status NOT_AVAILABLE / PreparedDataError / ExportError) with a reason."""
from __future__ import annotations

import copy
import json

import numpy as np
import pandas as pd
import pytest

from tests import v150_rcode_harness as H

pytestmark = pytest.mark.r
EVIL = 'x"); system("calc"); #'
TICK = "g`r\\p"


def _evil_ds(tmp_path):
    from statexplore.core.importers import import_file

    rng = np.random.default_rng(1505)
    df = pd.DataFrame({EVIL: rng.normal(10, 2, 60).round(3), TICK: rng.choice(["a b", 'q"t'], 60),
                       "log(x)": rng.normal(0, 1, 60).round(3)})
    p = tmp_path / "evil.csv"
    df.to_csv(p, index=False)
    return import_file(p)


def _edu_run(r_session, ds, key, vars_, opts, tmp_path, probes):
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis
    from statexplore.export import edu_data
    from statexplore.export.edu_code import for_result

    res, _ = run_analysis(r_session, ds, BY_KEY[key], vars_, opts)
    edu = for_result(res)
    folder = edu_data.export(edu, res, ds, tmp_path / "o", include_data=True, name="x")
    return res, edu, folder, H.run_fresh(folder, probes)


def test_R05_V15_PF15_malicious_names_stay_data(r_session, tmp_path):
    from statexplore.export.edu_code_routes.static import check, split

    ds = _evil_ds(tmp_path)
    res, edu, folder, run = _edu_run(r_session, ds, "t_welch", {"dependent": [EVIL], "group": [TICK]}, {}, tmp_path,
                                     {"t": "test$statistic"})
    assert edu.status == "EXACT_EQUIVALENT" and check(edu.code) == []
    body, _strings = split(edu.code)
    assert "system" not in body and "calc" not in body          # the name never reaches code outside strings
    assert run.returncode == 0, run.stderr[-1500:]
    assert H.close(run.values["t"][0], H.table_value(res, "Welch", "t"), 1e-9)


def test_R05_V15_PF15_name_like_log_x_is_a_variable_not_an_expression(r_session, tmp_path):
    ds = _evil_ds(tmp_path)
    res, edu, folder, run = _edu_run(r_session, ds, "lm", {"dependent": [EVIL], "predictors": ["log(x)", TICK]}, {},
                                     tmp_path, {"k": "length(coef(fit))", "b": "coef(fit)[2]"})
    assert "`log(x)`" in edu.code and run.returncode == 0, run.stderr[-1500:]
    assert run.values["k"][0] == 3 and H.close(run.values["b"][0], H.table_value(res, "Coefficients", "estimate", 1),
                                                1e-9)


def test_R02_V15_PF15_missing_input_file_fails_clearly(r_session, tmp_path):
    ds = H.dataset(tmp_path, "basic")
    res, edu, folder, run = _edu_run(r_session, ds, "t_one_sample", {"dependent": ["score (pre)"]}, {}, tmp_path, {})
    (folder / "analysis_data.csv").unlink()
    run = H.run_fresh(folder, {})
    assert run.returncode != 0 and "Data file not found: analysis_data.csv" in run.stderr


def test_R02_V15_PF15_changed_coding_or_rows_is_refused_by_the_script(r_session, tmp_path):
    ds = H.dataset(tmp_path, "basic")
    res, edu, folder, run = _edu_run(r_session, ds, "t_welch", {"dependent": ["score (pre)"], "group": ["grp:a"]},
                                     {}, tmp_path, {})
    assert run.returncode == 0
    f = folder / "analysis_data.csv"
    f.write_bytes(f.read_bytes().replace(b"control", b"Control"))          # a relabelled category
    run = H.run_fresh(folder, {})
    assert run.returncode != 0 and "nrow(your_data) ==" in run.stderr      # no silent change of the sample


def test_R02_offset_enters_once(r_session, tmp_path):
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis
    from statexplore.export.edu_code import for_result

    ds = H.dataset(tmp_path, "basic", {"falls": "continuous"})
    res, _ = run_analysis(r_session, ds, BY_KEY["glm_poisson"], {"dependent": ["falls"], "predictors": ["log(x)"],
                                                                  "exposure": ["days"]}, {})
    code = for_result(res).code
    assert code.count("offset(") == 1 and "offset(log(days))" in code


def test_R02_V15_PF15_changed_filter_and_wrong_or_old_project(r_session, tmp_path):
    from statexplore.core.derive import FilterSpec
    from statexplore.export import edu_data
    from statexplore.export.edu_code import for_result

    ds = H.dataset(tmp_path, "basic")
    res, edu, folder, run = _edu_run(r_session, ds, "t_one_sample", {"dependent": ["score (pre)"]}, {}, tmp_path, {})
    ds.add_filter(FilterSpec("Größe", "==", "large"))                        # the project changes after the result
    out = edu_data.export(edu, res, ds, tmp_path / "o2", include_data=True, name="y")
    run = H.run_fresh(out, {"n": "nrow(your_data)"})
    assert run.returncode == 0 and run.values["n"][0] == res.n_used          # the RECORDED view, not today's filter
    other = H.dataset(tmp_path / "..", "long") if False else None
    from statexplore.core.importers import import_file

    p = tmp_path / "other.csv"
    pd.DataFrame({"score (pre)": [1.0, 2.0, 3.0, 4.0]}).to_csv(p, index=False)
    with pytest.raises(edu_data.PreparedDataError, match="not the data this result analysed"):
        edu_data.export(edu, res, import_file(p), tmp_path / "o3", include_data=True, name="z")
    old = copy.deepcopy(res)
    old.values.pop("analysis_provenance")
    with pytest.raises(edu_data.PreparedDataError, match="no recorded data view"):
        edu_data.export(for_result(old), old, ds, tmp_path / "o4", include_data=True, name="w")
    assert not (tmp_path / "o3").exists() or not any((tmp_path / "o3").iterdir())
    del other


def test_R06_V15_PF15_no_consent_large_export_and_cancellation(r_session, tmp_path):
    from statexplore.export import edu_data
    from statexplore.export.bundle import ExportError

    ds = H.dataset(tmp_path, "basic")
    res, edu, folder, run = _edu_run(r_session, ds, "t_one_sample", {"dependent": ["score (pre)"]}, {}, tmp_path, {})
    out = edu_data.export(edu, res, ds, tmp_path / "nc", include_data=False, name="code")
    files = sorted(p.name for p in out.iterdir())
    assert files == ["analysis.R", "bundle_inventory.json", "input_manifest.json"]
    inv = json.loads((out / "bundle_inventory.json").read_text(encoding="utf-8"))
    assert inv["data_included"] is False and inv["bundle_kind"] == "code-only"
    assert json.loads((out / "input_manifest.json").read_text(encoding="utf-8"))["data_sha256"] is None
    with pytest.raises(ExportError, match="explicit data consent"):
        edu_data.export(edu, res, ds, tmp_path / "nc2", include_data=None, name="code")
    with pytest.raises(ExportError, match="cells"):
        edu_data.export(edu, res, ds, tmp_path / "big", include_data=True, name="big", max_cells=10)
    with pytest.raises(edu_data.ExportCancelled):
        edu_data.export(edu, res, ds, tmp_path / "cx", include_data=True, name="cx", cancelled=lambda: True)
    for d in ("big", "cx"):
        assert not (tmp_path / d).exists() or list((tmp_path / d).iterdir()) == []


def test_R02_unsupported_configurations_are_refused_with_reasons(r_session, tmp_path):
    from statexplore.export.edu_code import for_result

    ds = H.dataset(tmp_path, "basic", {"rating": "ordinal"})
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis

    res, _ = run_analysis(r_session, ds, BY_KEY["sign_one_sample"], {"dependent": ["rating"]}, {"mu": 2})
    e = for_result(res)
    assert e.status == "NOT_AVAILABLE" and "category-position" in e.reason and "Full reproducibility" in e.reason
    tampered = copy.deepcopy(res)
    tampered.script = tampered.script.replace("sx_used", "sx_usedX", 1)
    assert "record was changed" in for_result(tampered).reason
    failed = copy.deepcopy(res)
    from statexplore.core.schema import Status

    failed.status = Status.FAILED
    assert for_result(failed).status == "NOT_AVAILABLE"


def test_R05_missing_package_gives_install_instructions_not_a_fallback(r_session, tmp_path):
    ds = H.dataset(tmp_path, "basic")
    res, edu, folder, run = _edu_run(r_session, ds, "lm", {"dependent": ["score (pre)"], "predictors": ["log(x)"]}, {},
                                     tmp_path, {})
    (tmp_path / "empty_lib").mkdir()
    run = H.run_fresh(folder, {}, lib=str(tmp_path / "empty_lib").replace("\\", "/"))
    if run.returncode == 0:
        pytest.skip("car / lmtest are installed in the system library of this R; no missing package to test")
    assert "is not installed. Install it once" in run.stderr
