"""V15-PF08 adverse: exact aliasing created by the imputed values of ONE completed dataset (x2 = 2 x1 on every
observed row; imputation 1 imputes the two missing x2 values exactly on that line). The production lm body refuses
aliased coefficients, so that fit fails and the pooled result must be withheld. Standard library only."""
import csv, json
from pathlib import Path
HERE = Path(__file__).parent
x1 = [-1.2, -0.7, -0.3, 0.1, 0.4, 0.9, 1.3, 1.8, 2.2, 2.9, 3.1, 3.6]
y = [0.5, 1.1, 0.7, 1.9, 2.2, 2.0, 3.1, 3.5, 3.2, 4.4, 4.1, 5.0]
miss = {3, 9}
data = [dict(id=i + 1, y=y[i], x1=x1[i], x2="" if i + 1 in miss else 2 * x1[i]) for i in range(12)]
with (HERE / "adverse" / "AL_data.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, ["id", "y", "x1", "x2"], lineterminator="\n"); w.writeheader(); w.writerows(data)
fills = {1: {3: 2 * x1[2], 9: 2 * x1[8]}, 2: {3: 0.0, 9: 5.0}, 3: {3: -1.0, 9: 4.0}}
with (HERE / "adverse" / "AL_completions.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, [".imp", ".id", "id", "y", "x1", "x2"], lineterminator="\n"); w.writeheader()
    for m, fl in fills.items():
        for r in data:
            w.writerow({".imp": m, ".id": r["id"], **r, "x2": fl.get(r["id"], r["x2"])})
case = [dict(id="AL", config="lm y ~ x1 + x2", data="AL_data.csv", file="AL_completions.csv",
             what="exact aliasing (x2 = 2 x1) in completed dataset 1 only", status="failed", reason="fit_failed",
             failed_imputations=[1], error_contains="not identifiable")]
(HERE / "adverse.json").write_bytes((json.dumps(case, indent=1) + "\n").encode("utf-8"))
print("ok")
