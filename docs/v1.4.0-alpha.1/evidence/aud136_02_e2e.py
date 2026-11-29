"""AUD136-02 end to end on a FRESH export of the corrected application (55L configuration of the audit): clean replay,
merged ids, consistent leading-zero relabel of split AND draw manifests (the audit's negative control), one-field
alteration. Each replay must exit as stated AND (for negatives) name the exact-identity check."""
import json, shutil, subprocess, sys, os
from pathlib import Path
import pandas as pd
sys.path.insert(0, r"C:\Users\Stephen\Desktop\My stuff\statexplore")
from statexplore.core.importers import import_file
from statexplore.discovery import engine, validate as V
from statexplore.discovery.space import SearchSettings
from statexplore.analysis.session import RSession
from statexplore.rbridge.worker import RWorker
from statexplore.rbridge.locate import find_rscript, r_library

OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
FX = Path(r"C:\Users\Stephen\Desktop\My stuff\statexplore\tests\fixtures\v135\StatExplore_Test55L_LegacyUnderflow.csv")
d = import_file(FX)
run = engine.create_run(d, SearchSettings(outcome="y", candidates=["x1", "x3", "x2"], family="gaussian", strategy="focal",
                                          covariate_mode="focal", max_predictors=2, workers=1, max_models=None, max_minutes=None))
engine.execute(run, d)
w = RWorker(str(find_rscript())); w.start()
try:
    v = V.ValidationRunner(RSession(w, OUT / "rs"), d, run, V.ValidationConfig(target="rows", modes=["holdout", "cv", "bootstrap"],
                                                                               k=2, B=3, seed=7, max_fits=100_000)).execute()
finally:
    w.stop()
files = V.export(v, str(OUT / "export"), ds=d, include_data=True, run=run)
base = Path(next(f for f in files if Path(f).name == "bundle_inventory.json")).parent
lib = str(r_library()); env = dict(os.environ, R_LIBS=lib, R_LIBS_USER=lib, OPENBLAS_NUM_THREADS="1")

def edit(folder, fname, fn):
    df = pd.read_csv(folder / fname, dtype=str, keep_default_na=False); fn(df)
    df.to_csv(folder / fname, index=False, lineterminator="\n")

def zero(col):
    return lambda df: df.__setitem__(col, ["0" + x for x in df[col]])
variants = {
    "clean": [],
    "merge": [("split_manifest.csv", lambda df: df.__setitem__("participant", [df["participant"][1]] + list(df["participant"][1:])))],
    "relabel": [("split_manifest.csv", zero("participant")), ("bootstrap_draws.csv", zero("original_participant"))],
    "one_field": [("bootstrap_draws.csv", lambda df: df.__setitem__("original_participant", ["0" + df["original_participant"][0]] + list(df["original_participant"][1:])))],
}
H = Path(r"E:\sx_v140_work\handoff\01_Milestone_0\StatExplore_v1.3.7_Corrective_Developer_Handoff_x\replay_inputs")
def transplant(kind):
    return [(f, None, H / kind / f) for f in ("split_manifest.csv", "bootstrap_draws.csv")]
variants["auditor_relabel_verbatim"] = transplant("relabel")
variants["auditor_merge_verbatim"] = transplant("merge")
summary = {}
for name, edits in variants.items():
    t = OUT / f"replay_{name}"
    shutil.copytree(base, t)
    for e in edits:
        if len(e) == 3:
            shutil.copyfile(e[2], t / e[0])          # the auditor's archived file, byte for byte
        else:
            edit(t, e[0], e[1])
    r = subprocess.run([str(find_rscript()), "--vanilla", "validation_reproduce.R"], cwd=t, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=env)
    (t / "process.stdout.txt").write_text(r.stdout, encoding="utf-8"); (t / "process.stderr.txt").write_text(r.stderr, encoding="utf-8")
    chk = pd.read_csv(t / "validation_check_results.csv", keep_default_na=False) if (t / "validation_check_results.csv").is_file() else None
    fails = [] if chk is None else chk.loc[chk["status"] == "FAIL", "check"].tolist()
    summary[name] = {"exit": r.returncode, "checks": None if chk is None else len(chk), "fails": fails}
    print(name, r.returncode, None if chk is None else len(chk), fails[:6])
(OUT / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
