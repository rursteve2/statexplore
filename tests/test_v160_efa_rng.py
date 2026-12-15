"""v1.6.0 workstream D: the rotation-start helper never disturbs the caller's random-number stream (correction found
by the PF112 MC protocol, attempt 1: sx_fa_starts called set.seed on the global RNG, so a caller's later draws were
reset). Red evidence (pre-fix helper) and green evidence are archived in E:/sx_v160_work/efa/redgreen/."""
from __future__ import annotations

import subprocess

from statexplore.analysis.factor_r import FA_R
from tests.v150_rcode_harness import rscript

CHECK = r"""
RNGkind("L'Ecuyer-CMRG"); set.seed(5); a <- runif(3)
RNGkind("L'Ecuyer-CMRG"); set.seed(5); st <- sx_fa_starts(3, 4, 1606); b <- runif(3)
s2 <- sx_fa_starts(3, 4, 1606)
cat(sprintf("same_stream=%s same_kind=%s starts_identical=%s\n", identical(a, b), RNGkind()[1] == "L'Ecuyer-CMRG",
            identical(st, s2)))
"""


def run_check(helpers: str, tmp_path) -> str:
    p = tmp_path / "rng.R"
    p.write_bytes((helpers + "\n" + CHECK).encode("utf-8"))
    out = subprocess.run([rscript(), "--vanilla", str(p)], capture_output=True, timeout=120)
    return out.stdout.decode()


def test_F07_rotation_starts_restore_the_callers_rng(tmp_path):
    out = run_check(FA_R, tmp_path)
    assert "same_stream=TRUE same_kind=TRUE starts_identical=TRUE" in out, out
