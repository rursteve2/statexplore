"""Diagnostic only (not the predeclared PF17): DGP 1-2 with method 'norm' instead of 'pmm' to separate a PMM property
from an engine defect. Same seeds, same pooling code (pf17_run)."""
import sys, dataclasses
import pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "tests/fixtures/v150/mi_tools"))
import pf17_run as P
from statexplore.mi import plan as PL
_with_m = PL.ImputationPlan.with_m
def with_m(self, m, *, recommended=None):
    p = _with_m(self, m, recommended=recommended)
    return p.with_changes(targets=tuple(dataclasses.replace(t, method="norm", donors=None) for t in p.targets))
PL.ImputationPlan.with_m = with_m
sys.argv = [sys.argv[0]] + sys.argv[1:]
P.main()
