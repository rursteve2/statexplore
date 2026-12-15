"""PF105 generator (seed 105): synthetic questionnaire for D01 lineage and D02 scoring.

Run: python -I gen_pf105.py <out_dir>. numpy only; never imports statexplore. Writes data.csv, ordinal.csv,
definitions.json, adverse_names.json (bytes, LF line ends)."""
import json
import sys
from pathlib import Path

import numpy as np

SEED = 105
N = 240
ITEMS = [f"q{i:02d}" for i in range(1, 13)]


def main(out: Path) -> None:
    rng = np.random.default_rng(SEED)
    trait_a, trait_b = rng.normal(size=N), rng.normal(size=N)
    employed = (rng.random(N) > 0.15).astype(int)
    X = np.empty((N, 12))
    for j in range(12):
        t = trait_a if j < 6 else trait_b
        latent = 0.9 * t + rng.normal(scale=0.8, size=N)
        if ITEMS[j] in ("q03", "q07", "q10"):
            latent = -latent                                   # reverse-keyed items
        X[:, j] = np.clip(np.round(3 + 1.1 * latent), 1, 5)
    X[rng.random((N, 12)) < 0.08] = np.nan                    # MCAR
    # structural: q11, q12 not applicable (code 9) when not employed
    X[employed == 0, 10] = 9
    X[employed == 0, 11] = 9
    # planted rows
    X[0:3, :] = np.nan; employed[0:3] = 1                     # zero answered
    X[3, :] = 3; X[3, 0] = 6                                  # out of range (above)
    X[4, :] = 2; X[4, 4] = 0                                  # out of range (below)
    X[5, :] = 4; X[5, 7] = 7                                  # out of range in subscale B
    employed[3:10] = 1
    X[6, :] = [1, 2, 3, 4, 5, 1, 2, 3, 4, np.nan, np.nan, np.nan]          # exactly 9 answered
    X[7, :] = [5, 4, 3, 2, 1, 5, 4, 3, np.nan, np.nan, np.nan, np.nan]     # exactly 8 answered
    X[8, :6] = [1, np.nan, 5, np.nan, 2, np.nan]                           # A: exactly 3 answered
    X[9, :6] = [np.nan, np.nan, 5, np.nan, 2, np.nan]                      # A: exactly 2 answered
    employed[10:12] = 0
    X[10, 6:] = [2, 3, 4, 5, 9, 9]                                         # B: structural q11/q12, 4 answered
    X[11, 6:] = [np.nan, 3, 4, 5, 9, 9]                                    # B: structural, 3 answered
    X[12, 6:] = [1, 2, 3, 4, 9, 5]                                         # structural q11 only (employed = 1)
    employed[12] = 1
    q13 = np.full(N, 3.0)                                                  # zero-variance item
    pid = [f"P{i:03d}" for i in range(1, N + 1)]
    lines = ["pid,employed," + ",".join(ITEMS) + ",q13"]
    fmt = lambda v: "" if np.isnan(v) else str(int(v))
    for i in range(N):
        lines.append(",".join([pid[i], str(int(employed[i]))] + [fmt(v) for v in X[i]] + [fmt(q13[i])]))
    (out / "data.csv").write_bytes(("\n".join(lines) + "\n").encode("utf-8"))
    # ordinal items with typed category ids (text): numeric-looking strings and NFC / NFD variants are DISTINCT ids
    cats1 = np.array(["1", "2", "3", "10"])
    o1 = cats1[rng.integers(0, 4, N)].astype(object)
    o1[rng.random(N) < 0.05] = ""
    o1[20] = "x"                                                           # undeclared category
    cats2 = np.array(["n\u00e9", "ok", "bad"])
    o2 = cats2[rng.integers(0, 3, N)].astype(object)
    o2[21] = "ne\u0301"                                                    # NFD spelling of the NFC id
    rows = ["pid,o1,o2"] + [f"{pid[i]},{o1[i]},{o2[i]}" for i in range(N)]
    (out / "ordinal.csv").write_bytes(("\n".join(rows) + "\n").encode("utf-8"))
    A, B = ITEMS[:6], ITEMS[6:]
    struct = {"q11": [9], "q12": [9]}
    defs = {
        "D1_total_sum_complete": dict(items=ITEMS, range=[1, 5], reverse=["q03", "q07", "q10"], rule="complete",
                                      aggregate="sum", structural_codes=struct, structural_rule="count_as_missing"),
        "D2_total_mean_min9": dict(items=ITEMS, range=[1, 5], reverse=["q03", "q07", "q10"], rule="min_answered",
                                   min_answered={"count": 9}, aggregate="mean", structural_codes=struct,
                                   structural_rule="exclude_from_denominator"),
        "D3_A_mean_prop50": dict(items=A, range=[1, 5], reverse=["q03"], rule="min_answered",
                                 min_answered={"proportion": 0.5}, aggregate="mean", structural_codes={},
                                 structural_rule="count_as_missing"),
        "D4_B_prorated_min4": dict(items=B, range=[1, 5], reverse=["q07", "q10"], rule="min_answered",
                                   min_answered={"count": 4}, aggregate="prorated_sum", structural_codes=struct,
                                   structural_rule="exclude_from_denominator"),
        "D5_A_weighted_sum": dict(items=A, range=[1, 5], reverse=["q03"], rule="complete", aggregate="sum",
                                  weights={"q01": 1, "q02": 2, "q03": 1, "q04": 0.5, "q05": 1, "q06": 1.5},
                                  structural_codes={}, structural_rule="count_as_missing"),
        "D6_B_weighted_prorated": dict(items=B, range=[1, 5], reverse=["q07", "q10"], rule="min_answered",
                                       min_answered={"proportion": 0.6}, aggregate="prorated_sum",
                                       weights={"q07": 2, "q08": 1, "q09": 1, "q10": 1, "q11": 0.5, "q12": 0.5},
                                       structural_codes=struct, structural_rule="exclude_from_denominator"),
        "O1_ordinal_map": dict(items=["o1"], ordinal_map={"o1": {"1": 4, "2": 3, "3": 2, "10": 1}}, rule="complete",
                               aggregate="sum", structural_codes={}, structural_rule="count_as_missing"),
        "O2_ordinal_nfc": dict(items=["o2"], ordinal_map={"o2": {"n\u00e9": 1, "ok": 2, "bad": 3}}, rule="complete",
                               aggregate="sum", structural_codes={}, structural_rule="count_as_missing"),
    }
    (out / "definitions.json").write_bytes(json.dumps(defs, indent=1, ensure_ascii=True).encode("utf-8") + b"\n")
    adverse = {"reserved": [".imp", ".IMP", ".id", ".sx_imp", ".SX_ID", "row_id", "Row_ID", " row_id "],
               "existing_source": ["q01", "Q01", "pid"],
               "nfd_of_existing": ["Cafe\u0301"], "existing_for_nfd": "Caf\u00e9",
               "numeric_looking": ["12", "1e3", "-0.5", " 3.5 ", "Inf", "NaN"],
               "empty": ["", "   "],
               "free_formula": ["log(q01) + system('calc')", "q01; unlink('x')", "__import__('os')"]}
    (out / "adverse_names.json").write_bytes(json.dumps(adverse, indent=1, ensure_ascii=True).encode("utf-8") + b"\n")


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "."))
