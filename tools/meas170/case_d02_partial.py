"""D02 partial-invariance references (workstream meas): two-group CFA on continuous.csv with user-selected releases.

Independent of lavaan / semTools / statexplore: the frozen oracle engine tools/oracle170/semcore.py (NumPy/SciPy,
analytic gradient, complex-step Hessian) with labels for the equality constraints. Same conventions as B02
(likelihood "normal", marker scaling per group, A first = reference group, latent means free in group 2 once the
intercepts are equal). Models:
  metric_partial : loadings equal except A =~ a2 (free per group)
  scalar_partial : loadings equal except A =~ a2; intercepts equal except a3 ~ 1; latent means free in group 2
Output: tests/fixtures/v170/oracle_meas/d02_partial.json (provenance with SHA-256 of this script and the cores).
Run: python tools/meas170/case_d02_partial.py
"""
import json
import sys
from pathlib import Path

import numpy as np
from scipy import stats

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "tools" / "oracle170"))
import semcore as sc  # noqa: E402
from common import _clean, provenance, sha256_file  # noqa: E402
from case_b02 import FAC, OV, load, starts  # noqa: E402

OUT = REPO / "tests" / "fixtures" / "v170" / "oracle_meas" / "d02_partial.json"


def partial(level, blocks):
    groups = []
    for gi in range(2):
        tag = f".g{gi + 1}"
        shared = {}
        for f, items in FAC.items():
            for it in items[1:]:
                if not (f == "A" and it == "a2"):          # released loading
                    shared[f"l_{f}_{it}"] = f"l_{f}_{it}"
        if level == "scalar_partial":
            for it in OV:
                if it != "a3":                              # released intercept
                    shared[f"nu_{it}"] = f"nu_{it}"
        fix_mean = not (level == "scalar_partial" and gi == 1)
        groups.append(sc.cfa_group(OV, FAC, marker=True, gtag=tag, shared=shared, fix_mean=fix_mean))
    m = sc.Model(groups)
    starts(m, blocks)
    for k, lab in enumerate(m.labels):
        if lab.startswith("nu_") and "." not in lab:
            m.start[k] = blocks[0].ybar[OV.index(lab[3:])]
    return m


def main():
    path, X, grp = load()
    two = sc.blocks_complete([X[grp == "A"], X[grp == "B"]])
    prov = provenance(__file__, {"continuous": path})
    prov["generator"] = "tools/meas170/case_d02_partial.py"
    prov["script_sha256"]["case_b02.py"] = sha256_file(REPO / "tools" / "oracle170" / "case_b02.py")
    out = {"case": "D02_partial", "provenance": prov,
           "conventions": "as b02_continuous.json (likelihood normal, N divisor; se_expected / se_observed)"}
    for level, rel in (("metric_partial", ["A =~ a2"]), ("scalar_partial", ["A =~ a2", "a3 ~ 1"])):
        rep = sc.full_report(partial(level, two), two, ["A", "B"], robust=False)
        rep.pop("_theta", None)
        rep.pop("_V_exp", None)
        rep["releases"] = rel
        out[level] = rep
    ref = json.loads((REPO / "tests/fixtures/v170/oracle/b02_continuous.json").read_text(encoding="utf-8"))
    cfg = ref["mg_configural"]
    for level in ("metric_partial", "scalar_partial"):
        unr = cfg if level == "metric_partial" else out["metric_partial"]
        T = out[level]["chisq"] - unr["chisq"]
        d = out[level]["df"] - unr["df"]
        out[f"lr_{level}"] = {"unrestricted": "mg_configural" if level == "metric_partial" else "metric_partial",
                              "chisq_diff": T, "df": d, "pvalue": float(stats.chi2.sf(T, d))}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_bytes((json.dumps(_clean(out), indent=1, allow_nan=False) + "\n").encode("utf-8"))
    print("wrote", OUT, {k: (out[k]["chisq"], out[k]["df"]) for k in ("metric_partial", "scalar_partial")})


if __name__ == "__main__":
    np.seterr(all="raise")
    main()
