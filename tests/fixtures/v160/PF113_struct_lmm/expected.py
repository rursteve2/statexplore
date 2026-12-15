"""PF113 expected values from the independent numpy oracle (lmm_oracle.py). No statexplore import.
Run: python expected.py  -> expected.json. Every case states its model; ids match tests/test_v160_mixed_lmm.py."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
from lmm_oracle import LMM, Block  # noqa: E402


def one(n):
    return np.ones((n, 1))


CASES = {
    # id: (csv, fixed columns, blocks [(group columns joined, effect columns, correlated)], reml)
    "nested_reml": ("nested", ["x", "w"], [(["site"], [], True), (["site", "person"], [], True)], True),
    "nested_ml": ("nested", ["x", "w"], [(["site"], [], True), (["site", "person"], [], True)], False),
    # adverse control: local person IDs wrongly treated as crossed (same ID = same person in every site)
    "nested_as_crossed_reml": ("nested", ["x", "w"], [(["site"], [], True), (["person"], [], True)], True),
    "crossed_reml": ("crossed", ["x"], [(["rater"], [], True), (["item"], [], True)], True),
    "crossed_ml": ("crossed", ["x"], [(["rater"], [], True), (["item"], [], True)], False),
    "slope_corr_reml": ("slopes", ["x1", "x2"], [(["group"], ["x1"], True)], True),
    "slope_corr_ml": ("slopes", ["x1", "x2"], [(["group"], ["x1"], True)], False),
    "slope_indep_reml": ("slopes", ["x1", "x2"], [(["group"], ["x1"], False)], True),
    "multi_slopes_reml": ("slopes", ["x1", "x2"], [(["group"], ["x1", "x2"], True)], True),
    "slopes_two_groups_reml": ("slopes", ["x1", "x2"], [(["group"], ["x1"], True), (["clinic"], ["x2"], True)], True),
    "singular_reml": ("singular", ["x"], [(["g"], [], True)], True),
}


def model(case):
    csv, fx, blocks, reml = CASES[case]
    d = pd.read_csv(HERE / f"{csv}.csv")
    X = np.column_stack([one(len(d))] + [d[c].to_numpy(float)[:, None] for c in fx])
    bl = []
    for groups, effs, corr in blocks:
        lab = d[groups].astype(str).agg("/".join, axis=1).to_numpy()
        E = np.column_stack([one(len(d))] + [d[c].to_numpy(float)[:, None] for c in effs])
        bl.append(Block(lab, E, corr))
    return LMM(d["y"].to_numpy(float), X, bl), reml, ["(Intercept)"] + fx


def main() -> None:
    out = {"oracle": "lmm_oracle.py (numpy " + np.__version__ + ")", "cases": {}}
    for case in CASES:
        m, reml, names = model(case)
        f = m.fit(reml)
        rec = {"reml": reml, "n": m.n, "beta": dict(zip(names, f["beta"].tolist())),
               "se": dict(zip(names, np.sqrt(np.diag(f["vcov"])).tolist())), "sigma2": f["sigma2"],
               "logLik": f["logLik"], "G": [g.tolist() for g in f["G"]], "theta": f["theta"].tolist(),
               "levels": [len(b.levels) for b in m.blocks]}
        if reml and case != "singular_reml":
            phi = m.phi_of(f["G"], f["sigma2"])
            rec["satterthwaite_df"] = {nm: m.satterthwaite(phi, np.eye(m.p)[i], reml) for i, nm in enumerate(names)}
        if case == "nested_reml":
            u = m.blups(f["G"], f["sigma2"], f["beta"])
            rec["blup_site"] = dict(zip(m.blocks[0].levels.tolist(), u[0][:, 0].tolist()))
        out["cases"][case] = rec
    (HERE / "expected.json").write_bytes((json.dumps(out, indent=1) + "\n").encode())


if __name__ == "__main__":
    main()
