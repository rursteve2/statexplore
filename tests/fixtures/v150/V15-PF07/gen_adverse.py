"""V15-PF07 adverse completions (deterministic edits of PF07_completions.csv, standard library only) and the
predeclared expected route outcome of each. Writes adverse/*.csv and adverse.json.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

HERE = Path(__file__).parent
OUT = HERE / "adverse"
OUT.mkdir(exist_ok=True)
rows = list(csv.DictReader((HERE / "PF07_completions.csv").open(encoding="utf-8")))
obs = {r["id"]: r for r in csv.DictReader((HERE / "PF07_data.csv").open(encoding="utf-8"))}
FIELDS = list(rows[0].keys())


def first_imputed(var: str, imp: str) -> dict:
    return next(r for r in rows if r[".imp"] == imp and obs[r["id"]][var] == "")


def first_observed(var: str, imp: str) -> dict:
    return next(r for r in rows if r[".imp"] == imp and obs[r["id"]][var] != "")


def write(name: str, edit) -> None:
    data = [dict(r) for r in rows]
    edit(data)
    with (OUT / name).open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(data)


def edit_row(data, imp, rid, var, value):
    for r in data:
        if r[".imp"] == imp and r["id"] == rid:
            r[var] = value
            return
    raise KeyError((imp, rid))


cases = []
rid = first_imputed("count", "3")["id"]
write("AD1_failed_fit.csv", lambda d: edit_row(d, "3", rid, "count", "-1"))
cases.append(dict(id="AD1", file="AD1_failed_fit.csv", config="C08", what=f"imputation 3: imputed count of row {rid} = -1 "
                  "(invalid count): the production Poisson body stops in that imputation", status="failed",
                  reason="fit_failed", failed_imputations=[3]))
rid = first_imputed("y", "2")["id"]
write("AD2_sample.csv", lambda d: edit_row(d, "2", rid, "y", ""))
cases.append(dict(id="AD2", file="AD2_sample.csv", config="C05", what=f"imputation 2 is incomplete (y of row {rid} "
                  "missing): a different analysed sample", status="refused", reason="incomplete_completed_data"))
rid = first_imputed("ybin", "4")["id"]
write("AD3_coding.csv", lambda d: edit_row(d, "4", rid, "ybin", "2"))
cases.append(dict(id="AD3", file="AD3_coding.csv", config="C07", what=f"imputation 4: imputed ybin of row {rid} = 2, "
                  "a code outside the variable's categories (0 / 1)", status="refused", reason="invalid_category"))
rid = first_observed("y", "1")["id"]
write("AD6_observed_changed.csv",
      lambda d: edit_row(d, "1", rid, "y", repr(float(obs[rid]["y"]) + 1e-9)))
cases.append(dict(id="AD6", file="AD6_observed_changed.csv", config="C05", what=f"imputation 1: OBSERVED y of row {rid} "
                  "changed by 1e-9", status="refused", reason="observed_changed"))
rid = first_observed("time", "2")["id"]
write("AD7_exposure_changed.csv", lambda d: edit_row(d, "2", rid, "time", "9.999"))
cases.append(dict(id="AD7", file="AD7_exposure_changed.csv", config="C08", what="imputation 2: exposure (time) of row "
                  f"{rid} differs from the original (exposure is a design variable, never imputed)",
                  status="refused", reason="observed_changed"))
# separation exists in imputation 1 only: x = 1..20, y = 0 for x <= 10 and 1 for x >= 11 except rows 3 and 17 missing
sep_obs = [dict(id=str(x), x=str(x), ybin="" if x in (3, 17) else ("0" if x <= 10 else "1")) for x in range(1, 21)]
with (OUT / "AD4_sep_data.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, ["id", "x", "ybin"], lineterminator="\n")
    w.writeheader()
    w.writerows(sep_obs)
imp_vals = {1: ("0", "1"), 2: ("1", "1"), 3: ("1", "0")}       # (row 3, row 17)
with (OUT / "AD4_sep_completions.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, [".imp", ".id", "id", "x", "ybin"], lineterminator="\n")
    w.writeheader()
    for i, (v3, v17) in imp_vals.items():
        for r in sep_obs:
            y = r["ybin"] or (v3 if r["id"] == "3" else v17)
            w.writerow({".imp": str(i), ".id": r["id"], "id": r["id"], "x": r["x"], "ybin": y})
cases.append(dict(id="AD4", file="AD4_sep_completions.csv", data="AD4_sep_data.csv", config="logistic ybin ~ x",
                  what="complete separation in imputation 1 only (detectseparation)", status="nonestimable",
                  reason="separation", affected_imputations=[1]))
cases.append(dict(id="AD5", config="C08 with an explicit offset() in the model formula and an exposure",
                  what="offset given twice", status="refused", reason="offset_twice"))
cases.append(dict(id="AD8", config="C05 with m = 1", what="a single completed dataset", status="refused",
                  reason="m_lt_2"))
(HERE / "adverse.json").write_bytes((json.dumps(cases, indent=1) + "\n").encode("utf-8"))
print(len(cases), "adverse cases")
