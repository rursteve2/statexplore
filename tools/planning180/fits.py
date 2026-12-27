"""Boundary data that proceed (n = 111, mean +/-2000 SD): are the fitted results right? Reference = same data, x centered."""
import sys, json, tempfile, os
from pathlib import Path
import numpy as np, pandas as pd
from statexplore.core.importers import import_file
from statexplore.analysis.sem import parse
from statexplore.analysis.sem import engine as E
from statexplore.analysis.session import RSession
from statexplore.rbridge.worker import RWorker
APP = Path(os.environ["SX_APP"])   # folder of the unpacked v1.7.1 portable
RL = str(APP / "rlib")
rs = next(p for p in (APP/"R/bin/x64/Rscript.exe", APP/"R/bin/Rscript.exe") if p.exists())
MODELS = {"path_df1": "m ~ x\ny ~ m", "path_df0": "m ~ x\ny ~ x + m"}
def data(c, design, k=5):
    n = 1 + sum(j*j for j in range(-k, k+1)); d = np.zeros(n); d[:2*k+1] = np.arange(-k, k+1)
    r = np.random.default_rng(n); m, y = r.normal(size=(2, n)); m = m + .4*d; y = y + .3*m
    df = pd.DataFrame(dict(x=d + c, m=m, y=y))
    if design == "fiml": df.loc[df.index % 7 == 3, "y"] = np.nan
    if design == "group": df = pd.concat([df.assign(g="A"), df.assign(g="B", y=y[::-1])], ignore_index=True)
    return df
out = []
with tempfile.TemporaryDirectory() as td, RWorker(rs, extra_env={"STATEXPLORE_R_LIB": RL, "R_LIBS_USER": RL, "R_LIBS_SITE": RL}) as w:
    for design in ("one", "fiml", "group"):
        for mn, syn in MODELS.items():
            ref = None
            for c in (0, 1999, 2000, -2000):
                p = Path(td)/"d.csv"; data(c, design).to_csv(p, index=False)
                mod = parse(syn).with_options(**({"missing": "fiml"} if design == "fiml" else {"group": "g"} if design == "group" else {}))
                try: res, _ = E.fit(RSession(w, Path(td)/f"{design}{mn}{c}"), import_file(p), mod)
                except Exception as e: print(design, mn, c, "REFUSED", type(e).__name__, str(e)[:200]); continue
                s = res.values["sem"]; P = {(q["lhs"], q["op"], q["rhs"], q.get("group")): (q["est"], q["se"]) for q in s["parameters"] if q["op"] in ("~", "~~")}
                chi = ((s.get("blocks") or {}).get("fit_full") or {}).get("measures", {}).get("chisq")
                if ref is None: ref = (P, chi)
                ks = [k for k in P if ref[0].get(k, (0, 0))[1]]
                dz = max(abs(P[k][0]-ref[0][k][0])/ref[0][k][1] for k in ks); dse = max(abs(P[k][1]/ref[0][k][1]-1) for k in ks)
                out.append(dict(design=design, model=mn, mean=c, state=s.get("state"), chisq=chi, chisq_ref=ref[1], max_dz=dz, max_dse_rel=dse, n_par=len(ks)))
                print(design, mn, c, s.get("state"), "chisq", chi, "ref", ref[1], f"max |d est|/SE {dz:.1e}, max rel d SE {dse:.1e} over {len(ks)} parameters")
json.dump(out, open(sys.argv[1], "w"), indent=1)
