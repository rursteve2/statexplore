"""A pooled t test with a selected one-sided alternative: sealed on v1.5.0 (mode write), read on the candidate (mode
read) next to the candidate's own record of the same fits. Version markers and read-time notices."""
import json, sys
import numpy as np, pandas as pd
from statexplore.core.dataset import Dataset, SourceInfo
from statexplore.core.variables import VariableMeta, Storage, Measure, make_alias
from statexplore.mi import routes as R, pooling as P, records
import statexplore
mode, path = sys.argv[1], sys.argv[2]
raw = pd.DataFrame({"y": [3., 4, 5, 6, 7, 2, 3, 4, 5, np.nan, 6, 7], "g": ["A"] * 6 + ["B"] * 6})
g = Dataset(raw, [VariableMeta("y", make_alias(0), Storage.NUMERIC, Measure.CONTINUOUS),
                  VariableMeta("g", make_alias(1), Storage.STRING, Measure.NOMINAL)], SourceInfo(path="synthetic.csv", format="csv"))
q = [0.9, 1.3, 1.1, 0.7, 1.25]; u = [0.40, 0.42, 0.39, 0.45, 0.41]
fits = [{"status": "ok", "rows": list(map(str, range(12))), "n": 12, "est": [a], "V": [[b]], "df_com": 10,
         "levels": {"g": ["A", "B"]}} for a, b in zip(q, u)]
spec = R.MIAnalysisSpec("t_independent", {"dependent": ["y"], "group": ["g"]}, {"alternative": "greater"}, level=0.95)
rec = records.seal(R.assemble(g, spec, R.route_for("t_independent"), {"fits": fits}, R.SetIdentity(), 5, df_rule=R._df_rule(spec)))
def brief(r, d):
    t = r["terms"][0]
    return {"selected_alternative": r["spec"]["options"].get("alternative"), "record_alternative": r.get("alternative"),
            "p": t["p"], "ci": [t["ci_low"], t["ci_high"]], "pooling_version": r.get("pooling_version"),
            "routes_version": r.get("routes_version"), "schema": r.get("schema"),
            "display_columns": d["pooled"]["columns"][3:7:3], "display_row_ci_p": d["pooled"]["rows"][0][3:7:3],
            "notes_mentioning_alternative_or_version": [n[:140] for n in d.get("notes", []) if "lternative" in n or "1.5.0" in n or "one-sided" in n],
            "provenance": d.get("provenance", "")[-120:]}
if mode == "write":
    json.dump(rec, open(path, "w"), allow_nan=True)
    print(json.dumps({"written_by": statexplore.__version__, **brief(rec, records.display(rec))}, indent=1))
else:
    old = records.verify(json.load(open(path)))
    print(json.dumps({"read_by": statexplore.__version__, "v1.5.0_record_as_displayed": brief(old, records.display(old)),
                      "v1.5.1_record_same_fits": brief(rec, records.display(rec)),
                      "d1_reiter_same_inputs": P.d1(np.array([[0., 0, 0]] * 5 + [[1., 2, 3]] * 5)[::1][:10] * 1.0, np.array([np.eye(3)] * 10), 10).to_dict().get("reason")}, indent=1))
