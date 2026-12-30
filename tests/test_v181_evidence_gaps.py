"""v1.8.1: gaps that the review of the 1.8.0 evidence named (docs/v1.8.1/older_tests_review_v1.8.0.md, build_difference_v1.8.0.md)."""
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_the_notice_of_a_numerical_problem_names_centering():
    from statexplore.analysis.sem.cfa import NUMERIC_TEXT

    assert "center" in NUMERIC_TEXT.lower() or "subtract" in NUMERIC_TEXT.lower(), NUMERIC_TEXT


def test_the_build_gives_pyinstaller_a_fixed_seed_and_time():
    spec = importlib.util.spec_from_file_location("sx_build_v181", ROOT / "packaging" / "build.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    e = m.reproducible_env()
    assert e["PYTHONHASHSEED"] == "0" and ("SOURCE_DATE_EPOCH" not in e or e["SOURCE_DATE_EPOCH"].isdigit())
    text = (ROOT / "packaging" / "build.py").read_text(encoding="utf-8")
    assert text.count('"PyInstaller"') == text.count("env=reproducible_env()") == 1
