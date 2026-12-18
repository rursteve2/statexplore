"""Write tools/pf019/campaign_specs_v0190.json: how verify_campaign.py re-executes each PF105-PF130 campaign.

Hand-maintained source of the specs (the JSON is the pinned artifact; rerun `python -I tools/pf019/make_specs.py`
after editing and commit both). Per folder: the campaign's reference / oracle / generator scripts with their documented
invocation (each script's own header), the outputs they regenerate (compared with the committed files), the
campaign's OWN predeclared tolerance (cited; `rules` are the numeric criteria stated in the campaign's folder, the
verifier applies the TIGHTEST at each value - never a looser one) or NO_TOLERANCE_DECLARED, and the scripts that are
not re-executed with the reason (RERUN_DEFERRED_COST with the estimate, or NOT_REFERENCE for application code).
"""
from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
V160 = "tests/fixtures/v160"
V161 = "tests/fixtures/v161"
PIN = {"file": "tools/pf018/source_inputs.sha256"}
CF = {"rel_max1": 1e-10}
CALIB_RAW = "E:/sx_v160_work/mi/calib/raw"          # archived raw replicates of the v1.6.0 MI calibration (read only)


def tol(source: str, text: str, *rules: dict) -> dict:
    return {"declared": True, "text": text, "source": source, "rules": list(rules)}


def none(note: str = "") -> dict:
    return {"declared": False, "note": note}


def R(id_, script, outputs=None, args=(), kind="reference", glob=None, **kw):
    s = {"id": id_, "lang": "R", "kind": kind, "script": script, "args": list(args), "timeout_min": kw.pop("timeout_min", 60)}
    if outputs:
        s["outputs"] = outputs
    if glob:
        s["outputs_glob"] = glob
    if kind == "generator":
        s["oracle_first"] = False
    s.update(kw)
    return s


def PY(id_, script, outputs=None, args=(), kind="oracle", glob=None, **kw):
    s = R(id_, script, outputs, args, kind, glob, **kw)
    s["lang"] = "python"
    s.pop("oracle_first", None)
    return s


def out(*names, base="{dir}"):
    return [{"produced": f"{base}/{n}", "committed": n} for n in names]


def subst_here(folder):
    return [[f'"E:/sx_v16_efa/tests/fixtures/v160/{folder}"', '"{dir}"']]


C: dict[str, dict] = {}


def camp(folder, pf, title, tolerance, steps=(), deferred=(), not_reference=(), notes=(), path=None, pin=True,
         tree=False):
    if tree:                                          # a v1.6.1 campaign: its own folder goes into the sandbox too
        for s in steps:
            s["tree"] = [V160, path]
    C[folder] = {"pf": pf, "title": title, "path": path or f"{V160}/{folder}", "tolerance": tolerance,
                 "steps": list(steps), "deferred": list(deferred), "not_reference": list(not_reference),
                 "notes": list(notes)}
    if pin:
        C[folder]["pinned_digests"] = {**PIN, "prefix": f"{folder}/"}


APPCAL = "NOT_REFERENCE (application calibration)"

camp("PF105_scale_scoring", "PF105", "Scale scoring and lineage",
     tol("contract.json `tiers` + README.md L25-26 (CONTRACTS 0.1)", "CF |a-o| <= 1e-10*max(1,|o|) (scores); EXACT "
         "for counts / ids / reasons / flags / digests", CF),
     [PY("gen_pf105", "gen_pf105.py", out("data.csv", "ordinal.csv", "definitions.json", "adverse_names.json"),
         ["{dir}"], kind="generator"),
      PY("oracle_pf105", "oracle_pf105.py", out("expected_scores.csv", "expected_reverse.csv", "expected_flags.json",
                                               "expected_digests.json"), ["{dir}"])])
camp("PF106_longitudinal", "PF106", "Longitudinal reshape and inspector",
     tol("contract.json `tiers` + README.md L18", "CF |a-o| <= 1e-10*max(1,|o|) (centred values); EXACT for keys / "
         "counts / cells", CF),
     [PY("gen_pf106", "gen_pf106.py", out("long.csv", "long_dups.csv", "crossed.csv"), ["{dir}"], kind="generator"),
      PY("oracle_pf106", "oracle_pf106.py", out("expected_wide.csv", "expected_center.csv", "expected_inspect.json",
                                               "expected_absent.json"), ["{dir}"])])
camp("PF107_reliability", "PF107", "Alpha, KR, split/item, intervals",
     none("The folder has no README / contract; no tolerance is declared in it."),
     [PY("generate", "generate.py", glob={"include": ["*.csv", "expected.json"]}, kind="generator+oracle"),
      R("reference", "reference.R", out("reference_r.json"), ["{dir}"])],
     not_reference=[{"script": "mc_calibration.R", "status": APPCAL,
                     "estimate": "alpha R = 2000 x B = 2000 BCa + omega R = 500 x B = 1000 (~4 s per dataset) + cluster "
                                 "R = 1000 x B = 1000: several hours",
                     "evidence": "runs the application's own helper code (analysis/reliability_r.py REL_R); results "
                                 "in docs/v1.6.0/WS_REL_NOTES.md (calibration section); not a reference script"}])
camp("PF108_omega_ordinal", "PF108", "Omega and ordinal reliability",
     none("The folder has no README / contract; no tolerance is declared in it."),
     [PY("generate", "generate.py", glob={"include": ["*.csv", "expected.json"], "exclude": ["ord5b.csv"]},
         kind="generator+oracle"),
      PY("generate_add1", "generate_add1.py", out("ord5b.csv", "expected_add1.json"), kind="generator+oracle"),
      R("reference", "reference.R", out("reference_r.json"), ["{dir}"]),
      R("reference_add1", "reference_add1.R", out("reference_add1_r.json"), ["{dir}"])])
camp("PF109_agreement", "PF109", "Rater agreement",
     tol("README.md L22 (CONTRACTS.md 0.1)", "CF (closed forms) |a-o| <= 1e-10*max(1,|o|); EXACT for counts", CF),
     [PY("generate", "generate.py", glob={"include": ["*.csv"], "exclude": ["expected_native.csv"]},
         kind="generator+oracle"),
      R("native_reference", "native_reference.R", out("expected_native.csv"), ["{dir}", "{oracle_lib}", "{app_lib}"])])
camp("PF110_icc_ba", "PF110", "ICC, BA, CCC, SEM/MDC",
     tol("README.md L23-24 (CONTRACTS.md 0.1)", "CF closed forms |a-o| <= 1e-10*max(1,|o|); SF rel 1e-7; PAR / OBJ "
         "for REML (tightest applied)", CF),
     [PY("generate", "generate.py", glob={"include": ["*.csv"], "exclude": ["expected_native.csv"]},
         kind="generator+oracle"),
      R("native_reference", "native_reference.R", out("expected_native.csv"), ["{dir}", "{oracle_lib}", "{app_lib}"])],
     not_reference=[{"script": "mc/mc_closed.py, mc/mc_mover.py, mc/mc_pilot.py", "status": APPCAL,
                     "estimate": "R = 2000 per check (MC-A05 / A06 / A07 / A08)",
                     "evidence": "import statexplore.analysis.agreement_r (production helper library); committed "
                                 "results mc/mc_closed_results.csv, mc/full_a06.csv, full_a08*.csv, logs; PROTOCOL.md"}])
camp("PF111_factor_matrices", "PF111", "Matrices, PCA, extraction/KMO",
     tol("contract.json `tolerances` (CONTRACTS 0.1)", "CF |a-o| <= 1e-10*max(1,|o|) (tightest of CF / PAR / OBJ / ROT)",
         CF),
     [PY("generate", "generate.py", glob={"include": ["*.csv", "generating_truth.json"]}, kind="generator"),
      PY("expected", "expected.py", out("expected.json")),
      R("reference", "reference.R", out("reference_r.json"), substitute=subst_here("PF111_factor_matrices"))])
camp("PF112_factor_rotation", "PF112", "Rotation, retention, scores/stability",
     tol("contract.json `tolerances` (CONTRACTS 0.1)", "CF |a-o| <= 1e-10*max(1,|o|) (tightest of CF / PAR / OBJ / ROT)",
         CF),
     [R("reference", "reference.R", out("reference_r.json", "pa_draws_tiny5_permutation.csv",
                                         "pa_draws_tiny5_normal.csv"),
        substitute=subst_here("PF112_factor_rotation") +
        [['"E:/sx_v16_efa/tests/fixtures/v160/PF111_factor_matrices"', '"{fixtures}/v160/PF111_factor_matrices"']]),
      PY("expected", "expected.py", out("expected.json"))],
     not_reference=[{"script": "mc/mc_run.py + mc/mc_recovery.R", "status": APPCAL,
                     "estimate": "R = 500 replicates (minutes)",
                     "evidence": "sources fa_helpers.R exported from the application (sx_fa_*); committed "
                                 "mc/results.json, results_attempt1_invalid.json, investigation_n2000.json, PROTOCOL.md"},
                    {"script": "mc/truth.py", "status": "NOT_REFERENCE (population truth of the app calibration)",
                     "evidence": "mc/truth.json (input of the application calibration)"}],
     notes=["expected.py reads the regenerated parallel-analysis draws: in the sandbox it runs on the COMMITTED "
            "draws (its own step), independently of the reference step's regenerated copy."])
camp("PF113_struct_lmm", "PF113", "Crossed and multi-slope LMM",
     tol("README.md L19-21 (CONTRACTS.md 0.1)", "OBJ rel 1e-9; PAR fixed abs 1e-4*max(1,|o|); EXACT counts / ids "
         "(tightest applied at each value)", {"rel": 1e-9}, {"rel_max1": 1e-4}),
     [PY("generate", "generate.py", glob={"include": ["*.csv"], "exclude": ["boundary.csv"]}, kind="generator"),
      PY("expected", "expected.py", out("expected.json")),
      PY("addendum_boundary", "addendum_boundary.py", out("boundary.csv", "expected_boundary.json")),
      R("reference", "reference.R", out("reference_r.json"), ["{dir}", "{dir}/reference_r.json"]),
      R("calibration_chibar", "calibration_chibar.R", out("calibration_chibar.json"), ["{dir}/calibration_chibar.json"],
        kind="reference MC (native lme4)", timeout_min=90)])
camp("PF114_glmm", "PF114", "GLMM expansion and diagnostics",
     tol("README.md L25-26 (CONTRACTS.md 0.1)", "QUAD log-lik abs 1e-5; Laplace abs 1e-6 (tightest applied)",
         {"abs": 1e-6}),
     [PY("generate", "generate.py", glob={"include": ["*.csv"]}, kind="generator"),
      PY("expected", "expected.py", out("expected.json")),
      R("reference", "reference.R", out("reference_r.json"), ["{dir}", "{dir}/reference_r.json", "{oracle_lib}"])])
camp("PF115_within_growth", "PF115", "Within-between and growth",
     tol("README.md L21-23 (CONTRACTS.md 0.1)", "OBJ rel 1e-9; PAR estimate abs 1e-4*max(1,|o|), SE / df rel 1e-3 "
         "(tightest applied)", {"rel": 1e-9}),
     [PY("generate", "generate.py", out("growth.csv", "growth_dup.csv", "wb.csv"), kind="generator"),
      PY("expected", "expected.py", out("expected_oracle.json")),
      R("reference", "reference.R", out("reference_r.json"), ["{dir}"]),
      R("reference_addendum", "reference_addendum.R", out("reference_r_addendum.json"), ["{dir}"])])
camp("PF116_covariance", "PF116", "Covariance and comparisons",
     tol("README.md L21-23", "PAR fixed abs 1e-4*max(1,|o|), SD abs 1e-3, SE rel 1e-3; logLik abs 1e-5 (tightest "
         "applied at each value)", {"rel_max1": 1e-4}, {"rel": 1e-3}, {"abs": 1e-5}),
     [PY("generate", "generate.py", glob={"include": ["*.csv"]}, kind="generator"),
      PY("expected", "expected.py", out("expected_oracle.json")),
      PY("expected_addendum", "expected_addendum.py", out("expected_oracle_addendum.json")),
      PY("expected_addendum2", "expected_addendum2.py", out("expected_oracle_addendum2.json")),
      R("reference", "reference.R", out("reference_r.json"), ["{dir}"])])
camp("PF117_mlmed", "PF117", "Mediation/moderation",
     tol("README.md L26-38 (CONTRACTS.md 0.1 tiers; CF named for the 2-2-1 cluster-level OLS; rel 2e-2 for "
         "Var(sigma_ab))", "CF |a-o| <= 1e-10*max(1,|o|) (tightest applied)", CF),
     [PY("generate", "generate.py", glob={"include": ["*.csv"]}, kind="generator"),
      PY("expected", "expected.py", out("expected.json")),
      PY("expected_addendum", "expected_addendum.py", out("expected_addendum.json")),
      R("reference", "reference.R", out("reference_r.json"), ["{dir}"]),
      R("reference_addendum", "reference_addendum.R", out("reference_addendum_r.json"), ["{dir}"])],
     not_reference=[{"script": "calibrate.py", "status": APPCAL,
                     "estimate": "per calibration_plan.json (MC of the application's ML-MED R code)",
                     "evidence": "imports the application source (src/statexplore); committed calibration_plan.json "
                                 "(predeclared) and calibration_results.json"}])
camp("PF118_pred_vpc", "PF118", "Prediction, VPC and influence", none("README.md L7 tiers apply to app comparisons."),
     not_reference=[{"script": "pred_oracle.py", "status": "NO_REFERENCE_SCRIPT (oracle module, no committed output)",
                     "evidence": "functions evaluated inside tests/test_v160_mixed_pred.py; no expected values are "
                                 "committed in the folder (GAP: expected) - see PF019_ALTERNATIVE_EVIDENCE_REQUEST.md"}])
SCEN = ["bin_alt", "bin_null", "crossed_alt", "gee_bin_alt", "gee_bin_null", "nb2_alt", "nested3_alt", "ordinal_alt",
        "pois_offset_alt", "pois_offset_null", "ri_alt", "ri_kr_alt", "ri_null", "rs_alt", "rs_irregular_mar", "rs_null",
        "tiny_failures"]
camp("PF119_refit_power", "PF119", "Model-refit power",
     tol("README.md L13-20 (CONTRACTS.md 0.1 MC tier, section 7)", "dataset identity EXACT; known covariance CF "
         "|a-o| <= 1e-10*max(1,|o|) (tightest applied)", CF),
     [R(f"native_{s}", "native_reference.R", None, ["{dir}/designs.json", "{dir}", s], kind="reference (native refit)",
        glob={"include": [f"native_{s}.csv", f"data_{s}_rep*.csv"]}, timeout_min=60) for s in SCEN],
     notes=["One step per scenario (`Rscript native_reference.R designs.json <dir> <scenario>`, README table)."])
camp("PF120_planning", "PF120", "Reliability/EFA/GLMM planning",
     tol("README.md L13-17 (CONTRACTS.md 0.1 / 7)", "EXACT n; SF rel 1e-7; PAR-like abs 1e-4 (tightest applied)",
         {"rel": 1e-7}, {"abs": 1e-4}),
     [R("p04_reference", "p04_reference.R", out("expected_p04.json"), ["{dir}/designs.json", "{dir}/expected_p04.json"])]
     + [R(f"factor_{c}", "factor_reference.R", out(f"native_factor_{c}.csv"), ["{dir}/designs.json", "{dir}", c],
          kind="reference (native replicates)") for c in ("ordinal1", "strong2", "weak2")])
for folder, pf, title, t, gen_out in [
        ("PF122_mixed_pool", "PF122", "Design-aware MI calibration (pooled mixed)",
         tol("README.md L6", "CF |a-o| <= 1e-10*max(1,|o|)", CF), ["PF122_data.csv", "PF122_completions.csv"]),
        ("PF122_survey_mi", "PF122", "Design-aware MI calibration (survey)", tol("README.md L6", "Tier CF", CF),
         ["survey_data.csv", "survey_completions.csv"]),
        ("PF123_mi_bounded", "PF123", "Psychometric/advanced pooling (bounded)", tol("README.md L6", "Tier CF", CF),
         ["items_data.csv", "items_completions.csv", "cluster_data.csv", "cluster_completions.csv", "cluster2_data.csv",
          "cluster2_completions.csv"]),
        ("PF123_mi_efa", "PF123", "Psychometric/advanced pooling (EFA)",
         tol("README.md L6", "ROT abs 1e-4; BOOTFIX rel 1e-6 (tightest applied)", {"abs": 1e-4}, {"rel": 1e-6}),
         ["efa_data.csv", "efa_completions.csv", "efa2_data.csv", "efa2_completions.csv"]),
        ("PF124_mi_contrasts", "PF124", "Custom MI contrasts and sensitivity",
         tol("README.md L8-9 (CONTRACTS.md 0.1)", "CF |a-o| <= 1e-10*max(1,|o|)", CF),
         ["PF124_data.csv", "PF124_completions.csv"])]:
    camp(folder, pf, title, t,
         [R("oracle", "oracle.R", out("expected.csv"), kind="oracle"),
          R("generate", "generate.R", out(*gen_out), kind="generator", timeout_min=60)],
         notes=["generate.R is a native mice replay of the FROZEN completions (seeded); oracle.R reads the committed "
                "completions (each step in its own sandbox)."])

CAL = "tests/fixtures/v160/PF123_mi_calibration"
src_common = [['source("E:/sx_v160_work/mi/calib/common.R")', 'source("{dir}/scripts/common.R")']]
aux = {"scripts/common.R": [['CALIB_DIR <- "E:/sx_v160_work/mi/calib"', 'CALIB_DIR <- "{out}"']]}
aux_raw_ro = {"scripts/common.R": [['CALIB_DIR <- "E:/sx_v160_work/mi/calib"', 'CALIB_DIR <- "{out}"'],
                                   ['RAW_DIR <- file.path(CALIB_DIR, "raw")', f'RAW_DIR <- "{CALIB_RAW}"']]}
KEY = ["cell", "method", "r", "estimand"]


def cell(script, c, R_, est):
    files = [f"{CALIB_RAW}/{script.split('_')[0]}_{c}_main.csv"]
    if c not in ("MCAR", "A2"):                       # the archived pilot runs (r = 1-3); MCAR / A2 had none
        files.append(f"{CALIB_RAW}/{script.split('_')[0]}_{c}_pilot.csv")
    return R(f"{script.split('_')[0]}_{c}", f"scripts/{script}.R",
             [{"produced": f"{{out}}/raw/{script.split('_')[0]}_{c}_main.csv",
               "committed": f"raw/{script.split('_')[0]}_{c} (archived pilot + main replicates)",
               "committed_external": files, "csv_key": KEY, "ignore_columns": ["secs"]}],
             [c, "1", str(R_), "main"], kind=f"reference MC cell (native mice; est. {est} min)",
             substitute=src_common, aux_substitute=aux, oracle_first=False, timeout_min=max(90, 3 * est))


camp("PF123_mi_calibration", "PF123", "MI calibration C1-C5 (native)",
     none("PREDECLARED.md declares MC bands (bias / coverage vs truth), not a tolerance for re-execution; compared "
          "exactly (CONTRACTS.md 0.1 REPLAY: equality)."),
     [R("summarize", "scripts/summarize.R", [{"produced": "{out}/summary.json", "committed": "summary.json"}],
        kind="reference (summary of the archived raw replicates)", substitute=src_common, aux_substitute=aux_raw_ro,
        oracle_first=False),
      R("diagnostics", "scripts/diagnostics.R", [{"produced": "{out}/diagnostics.json", "committed": "diagnostics.json"}],
        kind="reference (post hoc diagnostics; reads the archived raw replicates)", substitute=src_common,
        aux_substitute=aux_raw_ro, oracle_first=False,
        timeout_min=90),
      cell("c1_pmm", "TAIL", 500, 10), cell("c1_pmm", "MCAR", 500, 10),
      cell("c5_survey", "S", 500, 7),
      cell("c3_alpha_icc", "A1", 1000, 21), cell("c3_alpha_icc", "A2", 1000, 18),
      cell("c4_efa", "F", 400, 28),
      cell("c2_twolevel", "A", 500, 29), cell("c2_twolevel", "C", 500, 31), cell("c2_twolevel", "B", 500, 38)],
     deferred=[{"script": f"scripts/{s}.R cell {c}", "status": "RERUN_DEFERRED_COST", "estimate": f"{m} min (RESULTS.md)",
                "evidence": f"archived raw replicates {CALIB_RAW}/{f} (outside the library; SHA-256 in "
                            "PF019_ALTERNATIVE_EVIDENCE_REQUEST.md), summary.json / RESULTS.md (committed), "
                            "summarize step of this rerun"}
               for s, c, m, f in [("c2_twolevel", "D", 91.1, "c2_D_*.csv"), ("c3_alpha_icc", "I1", 50.6, "c3_I1_*.csv"),
                                  ("c3_alpha_icc", "I2", 51.0, "c3_I2_*.csv")]],
     notes=["The committed values of a cell rerun are the archived raw replicate CSVs of the v1.6.0 run (pilot r = 1-3 "
            "+ main; outside the library, read only, SHA-256 recorded in run.json); compared keyed by (cell, method, "
            "r, estimand), first occurrence of a duplicated key kept (summarize.R's rule); the wall-clock column "
            "`secs` is not a reference value and is excluded.",
            "The cell reruns run r = 1..R in one process (the v1.6.0 run: pilot r = 1-3, then main); every replicate "
            "sets its own seed (BASE + r).",
            "summarize.R is re-executed on the archived raw replicates (read only) -> summary.json."])
camp("PF125_amd_group_time", "PF125", "Group/time AMD",
     tol("README.md L24-29 (CONTRACTS.md 0.1)", "CF (AIC / BIC) |a-o| <= 1e-10*max(1,|o|); OBJ abs 1e-6; PAR abs "
         "1e-4*max(1,|o|) (tightest applied)", CF),
     [PY("generate", "generate.py", out("long_gauss.csv", "long_count.csv", "clustered_binary.csv",
                                        "clustered_ordinal.csv", "crossed.csv"), kind="generator"),
      PY("folds_oracle", "tests/v160_amd_oracle.py", glob={"include": ["folds_*.csv"]}, script_base="repo"),
      R("reference", "reference.R", out("reference_r.json"), ["{dir}"]),
      R("reference_addendum", "reference_addendum.R", out("reference_addendum_r.json"), ["{dir}"])],
     not_reference=[{"script": "tests/v160_amd_calibrate.py (CALIBRATION.md)", "status": APPCAL,
                     "evidence": "MC of the application's conditional routes; CALIBRATION.md (committed)"}])
camp("PF126_amd_leakage", "PF126", "MI/AMD leakage adverse",
     tol("README.md L16-19", "EXACT (training-artefact identity); PAR abs 1e-4 (tightest applied)", {"abs": 0.0}),
     [PY("generate", "generate.py", out("base.csv", "perturbed_x.csv", "perturbed_y.csv", "perturb_subjects.txt"),
         kind="generator"),
      R("reference", "reference.R", out("reference_r.json"), ["{dir}"])])
camp("PF127_agree_teaching", "PF127", "Teaching (agreement examples)",
     tol("README.md L14-15", "relative 1e-7 (closed forms); relative 1e-4 (REML) (tightest applied)", {"rel": 1e-7}),
     [R("examples_reference", "examples_reference.R", [{"produced": "{out}/stdout.json",
                                                        "committed": "examples_expected.json"}],
        ["{dir}", "{oracle_lib}", "{app_lib}", "{fixtures}/v160/PF109_agreement"], stdout_to="{out}/stdout.json")])
camp("PF127_amd_teaching", "PF127", "Teaching (AMD example)",
     tol("README.md L14", "relative 1e-6 (objective tier, teaching_library/examples_amd.py)", {"rel": 1e-6}),
     [R("examples_reference", "examples_reference.R", [{"produced": "{out}/stdout.json",
                                                        "committed": "examples_expected.json"}],
        ["{fixtures}/v160/PF127_long_teaching/data/ds.hip_mobility.csv", "{app_lib}"], stdout_to="{out}/stdout.json")])
camp("PF127_efa_teaching", "PF127", "Teaching (EFA examples)",
     tol("README.md L9-12 (CONTRACTS 0.1)", "CF relative 1e-7; PAR 1e-4 (tightest applied)", {"rel": 1e-7}),
     [R("examples_reference", "examples_reference.R", out("examples_expected.json"), ["{dir}"])])
camp("PF127_long_teaching", "PF127", "Teaching (longitudinal examples, SIM16)",
     tol("README.md L14-16", "PAR relative 1e-4 (examples); CF 1e-10 (SIM16) (tightest applied)", {"rel": 1e-10}),
     [R("examples_reference", "examples_reference.R", out("examples_expected.json"), ["{dir}"]),
      R("sim16_reference", "sim16_reference.R", out("sim16_reference.json"), ["{dir}"])])
camp("PF127_med_teaching", "PF127", "Teaching (mediation examples)",
     tol("README.md L16-22 (CONTRACTS.md 0.1)", "PAR relative 1e-4; r_check 1e-9 (tightest applied)", {"rel": 1e-9}),
     [R("examples_reference", "examples_reference.R", out("examples_expected.json"), ["{dir}", "{app_lib}"])])
camp("PF127_mixed_teaching", "PF127", "Teaching (mixed examples, SIM14)",
     tol("README.md L13-17 (CONTRACTS.md 0.1)", "PAR relative 1e-4; SIM14 CF 1e-10 relative (tightest applied)",
         {"rel": 1e-10}),
     [R("examples_reference", "examples_reference.R", out("examples_expected.json"), ["{dir}", "{app_lib}"]),
      R("sim14_reference", "sim14_reference.R", out("sim14_reference.json"), ["{dir}", "{app_lib}"])])
camp("PF127_power_teaching", "PF127", "Teaching (power examples, SIM17)",
     tol("README.md L18-25 (CONTRACTS.md 0.1)", "CF 1e-10; SF relative 1e-7; PAR (tightest applied)", {"rel": 1e-10}),
     [R("examples_reference", "examples_reference.R", out("examples_expected.json"), ["{dir}"]),
      R("sim17_reference", "sim17_reference.R", out("sim17_reference.json", "sim17_equivalence_data.csv",
                                                    "sim17_equivalence_native.csv"), ["{dir}"])])
camp("PF127_rel_teaching", "PF127", "Teaching (reliability examples)",
     none("The folder has no README; no tolerance is declared in it."),
     [R("examples_reference", "examples_reference.R", [{"produced": "{out}/stdout.json",
                                                        "committed": "examples_expected.json"}],
        stdout_to="{out}/stdout.json")],
     notes=["Documented run: `Rscript -e 'setwd(<folder>); .libPaths(<lib>); source(\"examples_reference.R\")'`; here "
            "the script runs in file mode with the working directory = the sandbox folder and the pinned libraries."])
camp("PF127_registry", "PF127", "Teaching registry", none(),
     not_reference=[{"script": "-", "status": "NO_REFERENCE_SCRIPT", "evidence": "REGISTRY.json + README.md (registry "
                     "of the teaching campaigns; nothing to re-execute)"}])
camp("X01_EXPORT", "PF129", "Report profile golden (X01)", none(),
     not_reference=[{"script": "make_report_profile_golden.py", "status": "NOT_REFERENCE (golden written by the "
                     "application)", "evidence": "report_profile_golden.json (committed golden bytes)"},
                    {"script": "oracle_x01.py", "status": "NO_REFERENCE_SCRIPT (oracle module, no committed output)",
                     "evidence": "evaluated inside the X01 tests (tests/test_v160_infra2_x01_export.py)"}])
camp("OWN160_14_sanitized", "PF129", "Sanitized replacement fixtures (OWN-160-14)", none(),
     not_reference=[{"script": "make_sanitized.py", "status": "NOT_REFERENCE (sanitizer tool run, private inputs)",
                     "evidence": "SANITIZATION_LEDGER.csv + SHA256SUMS.txt (committed)"}])

camp("PF121_mi_plans", "PF121", "Questionnaire and multilevel MI plans (I01-I03)",
     tol("contract.json `tiers` (CONTRACTS.md 0.1)", "REPLAY (bit-identical draws) / EXACT; CF |a-o| <= "
         "1e-10*max(1,|o|) for the pooled mean (tightest applied)", CF),
     [PY("generate", "generate_pf121.py", glob={"include": ["data_i0*.csv", "native_i0*/*.csv"]}, kind="generator"),
      R("replay", "replay_pf121.R", out("expected_native.json"), ["{dir}"], kind="reference (native mice replay)",
        oracle_first=False),
      PY("oracle", "oracle_pf121.py", out("expected_oracle.json"))],
     path=f"{V161}/PF121_mi_plans", pin=False, tree=True)

camp("PF128_r_education", "PF128", "R education (T04 / T05)", none("The campaign run's comparisons are the source "
     "tests' own predeclared tolerances (README.md); nothing is re-executed by the verifier."),
     not_reference=[{"script": "run_pf128.py", "status": "NOT_REFERENCE (the campaign run itself: application "
                     "suite + fresh native Rscript runs; re-executing it reproduces the campaign, see README.md)",
                     "evidence": "native_results/ of this folder (archived runs, tests.csv, coverage.csv, junit.xml)"}],
     path=f"{V161}/PF128_r_education", pin=False)
camp("PF130_candidate", "PF130", "Integrated candidate qualification", none(),
     not_reference=[{"script": "bind_pf130.py", "status": "PENDING_CANDIDATE (binder; no candidate yet)",
                     "evidence": "STATUS.json; bound at freeze by the integrator"}],
     path=f"{V161}/PF130_candidate", pin=False)


def main() -> None:
    doc = {"schema": "sx-pf019-campaign-specs/1", "library": "0.19.0",
           "placeholders": {"dir": "sandbox copy of the campaign folder", "fixtures": "sandbox tests/fixtures",
                            "out": "sandbox output folder", "oracle_lib": "pinned oracle R library",
                            "app_lib": "pinned application R library (r/library)",
                            "app_lib2": "pinned v1.6.0 additions library (r/library_v160)"},
           "campaigns": C}
    (HERE / "campaign_specs_v0190.json").write_text(json.dumps(doc, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(C)} campaign folders")


if __name__ == "__main__":
    main()
