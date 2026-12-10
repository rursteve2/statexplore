"""Build the beta.3 historical validation fixture with the EXACT beta.3 code (PYTHONPATH = copy of E:\\sx_b3_fin\\src):
a Gaussian bootstrap validation (factor g with numeric-looking levels, numeric x, x:g interaction) whose record goes
through the beta.3 Validation tab completion (ValidationPanel._done, the real beta.3 method) and is saved in a project;
then the beta.3 export + its own replay (red evidence for a regenerated beta.3 export)."""
import json, os, shutil, subprocess, sys, types
from pathlib import Path
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import numpy as np, pandas as pd
import statexplore
from statexplore.core.importers import import_file
from statexplore.core.project import Project
from statexplore.analysis.session import RSession
from statexplore.discovery import validate as V
from statexplore.discovery.engine import create_run, execute
from statexplore.discovery.space import SearchSettings, view
from statexplore.rbridge.worker import RWorker
from statexplore.rbridge.locate import find_rscript

out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
print("statexplore from", statexplore.__file__)
rng = np.random.default_rng(31403)
n = 200
x = rng.normal(size=n); g = rng.integers(1, 4, n)
y = 1 + 0.6 * x + 0.5 * (g == 2) + 0.9 * (g == 3) + 0.7 * x * (g == 2) + rng.normal(size=n)
df = pd.DataFrame({"y": np.round(y, 6), "x": np.round(x, 6), "g": g.astype(float)})
csv = out / "f140_hist.csv"
csv.write_bytes(df.to_csv(index=False, lineterminator="\n").encode())
ds = import_file(csv); ds.set_variable_field("g", "measure", "nominal")
s = SearchSettings(outcome="y", candidates=["x", "g"], family="gaussian", workers=1, max_models=None, max_minutes=None,
                   strategy="factorial", max_predictors=2)
run = create_run(ds, s); execute(run, ds, workdir=out / "w")
w = RWorker(); w.start()
try:
    v = V.ValidationRunner(RSession(w, out / "rs"), ds, run, V.ValidationConfig(
        target="rows", modes=["bootstrap"], B=4, seed=11, max_fits=100000)).execute()
finally:
    w.stop()
print("status", v["status"], v["problems"])
from statexplore.gui.widgets.validation_panel import ValidationPanel
fake = types.SimpleNamespace(_running=True, cancel_btn=types.SimpleNamespace(setEnabled=lambda *_: None),
                             get_dataset=lambda: ds, state=types.SimpleNamespace(dirty=False),
                             _fill_history=lambda r: None, refresh=lambda: None)
ValidationPanel._done(fake, run, v)          # the beta.3 completion path (mutates the record as beta.3 did)
print("bootstrap coefficients after _done:", [b["coefficient"] for b in v["bootstrap"]])
print("stability coefficients after _done:", [r["coefficient"] for r in v["stability"]])
proj = Project(ds); proj.searches.append(run)
proj.save(out / "f140_beta3_validation.sxp")
exp = out / "exp"; shutil.rmtree(exp, ignore_errors=True); exp.mkdir()
files = V.export(v, str(exp), ds=view(ds, run.settings), include_data=True)
folder = Path(files[-1]).parent
lib = Path(statexplore.__file__).resolve().parents[2] / "r" / "library"
env = dict(os.environ, R_LIBS=str(lib), R_LIBS_USER=str(lib))
for how, args in (("direct", ["validation_reproduce.R"]), ("source", ["-e", "source('validation_reproduce.R')"])):
    d = out / f"replay_{how}"; shutil.rmtree(d, ignore_errors=True); shutil.copytree(folder, d)
    r = subprocess.run([str(find_rscript()), "--vanilla", *args], cwd=d, capture_output=True, text=True, env=env,
                       encoding="utf-8", errors="replace", timeout=1800)
    chk = pd.read_csv(d / "validation_check_results.csv", dtype=str, keep_default_na=False)
    print(how, "exit", r.returncode, chk["status"].value_counts().to_dict(), chk[chk["status"] == "FAIL"]["check"].tolist())
