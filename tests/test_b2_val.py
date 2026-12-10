"""Beta.2 workstream VAL: BETA1-AUD-05 - multinomial bootstrap coefficient estimands.

At beta.1 `sx_val_coef` read `names(coef(m))`; `coef(multinom)` is a (K - 1) x term matrix, so every bootstrap draw of a
multinomial search recorded zero coefficients, the results showed an empty table captioned "one row per coefficient"
with NaN signs / percentiles, and the replay's coefficient-identity check passed over zero records. Owner-preferred
scope (pending the integrator's C-08 / ATA-W02 clause crosswalk): category-specific multinomial bootstrap coefficient
summaries are explicitly UNAVAILABLE (stable capability id `amd.validation.estimand.multinomial_coefficients`), stated
before and at analysis, in results, reports, the capability registry, export manifests and the generated reproduction
script, distinct from failed draws, empty valid draws, missing data and supported estimands; everything else of the
multinomial validation (class-probability metrics, selection frequency / stability, partitions, real R replay) is
preserved, and other families still produce real per-coefficient rows.

Every test name starts with the finding id. Synthetic data only.
"""
from __future__ import annotations

import copy
import json
import math
import os
import shutil
import subprocess
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402

from statexplore.core.importers import import_file  # noqa: E402
from statexplore.discovery import validate as V  # noqa: E402

CAP = "amd.validation.estimand.multinomial_coefficients"
FIXTURE = Path(__file__).parent / "fixtures" / "b2_val" / "beta1_multinomial_bootstrap_validation.sxp"
FIXTURE_SHA256 = "921a0ab2e1888f08e8b1b26329a8693aa07afb6901f96d86c00a7cbb3f887651"
PER_COEF_CAPTION = "One row per coefficient"
STATUS_FILE = "bootstrap_estimand_status.csv"


# ================================================================ data / helpers (synthetic)

def _load(tmp_path, df, name, **measures):
    p = tmp_path / name
    p.write_bytes(df.to_csv(index=False, lineterminator="\n").encode())
    ds = import_file(p)
    for k, v in measures.items():
        ds.set_variable_field(k, "measure", v)
    return ds


def _data(tmp_path, n=300, seed=5205):
    """Three unordered classes (1, 2, 3) depending on x and g, a binary outcome on the same predictors, and a noise
    predictor z."""
    rng = np.random.default_rng(seed)
    x, g, z = rng.normal(size=n), rng.integers(0, 2, n), rng.normal(size=n)
    P = np.column_stack([np.ones(n), np.exp(0.3 + 0.9 * x), np.exp(-0.2 + 0.8 * g)])
    P /= P.sum(1, keepdims=True)
    y = np.array([rng.choice(3, p=r) for r in P]) + 1
    yb = (rng.random(n) < 1 / (1 + np.exp(-(0.2 + 0.9 * x + 0.5 * g)))).astype(float)
    df = pd.DataFrame({"y": y.astype(float), "yb": yb, "x": x, "g": g.astype(float), "z": z})
    return _load(tmp_path, df, "b2val.csv", y="nominal", yb="nominal", g="nominal"), df


def _search(ds, workdir, **kw):
    from statexplore.discovery.engine import create_run, execute
    from statexplore.discovery.space import SearchSettings

    base = dict(candidates=["x", "g", "z"], workers=1, max_models=None, max_minutes=None, strategy="main")
    base.update(kw)
    run = create_run(ds, SearchSettings(**base))
    execute(run, ds, workdir=workdir / f"w_{run.id}")
    return run


def _replay(folder: Path, tamper=None, name="replay"):
    """Run the exported validation_reproduce.R with the real Rscript in a copy of the export folder."""
    from statexplore.rbridge.locate import find_rscript

    moved = folder.parent / name
    shutil.copytree(folder, moved)
    if tamper is not None:
        tamper(moved)
    lib = Path(__file__).resolve().parents[1] / "r" / "library"
    env = dict(os.environ, R_LIBS=str(lib), R_LIBS_USER=str(lib), OPENBLAS_NUM_THREADS="1")
    r = subprocess.run([str(find_rscript()), "--vanilla", "validation_reproduce.R"], cwd=moved, capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=1800, env=env)
    f = moved / "validation_check_results.csv"
    chk = pd.read_csv(f, keep_default_na=False, dtype=str) if f.exists() else \
        pd.DataFrame(columns=["check", "status", "detail"])
    return r, chk


def _export(v, ds, run, folder: Path) -> Path:
    from statexplore.discovery.space import view

    folder.mkdir(parents=True, exist_ok=True)
    files = V.export(v, str(folder), ds=view(ds, run.settings), include_data=True)
    return Path(files[-1]).parent


def _failed(chk):
    return chk[chk["status"] == "FAIL"]


def _edit_csv(path: Path, fn) -> None:
    d = pd.read_csv(path, keep_default_na=False, dtype=str)
    d = fn(d)
    path.write_bytes(d.to_csv(index=False, lineterminator="\n").encode())


def _by_hand(y, P):
    """Independent loop-based multinomial metrics (not the app's vectorised code)."""
    n, K = len(y), len(P[0])
    ll = br = acc = 0.0
    for yi, p in zip(y, P):
        ll -= math.log(min(max(p[yi - 1], 1e-12), 1 - 1e-12))
        br += sum((p[k] - (1.0 if k == yi - 1 else 0.0)) ** 2 for k in range(K))
        best = max(range(K), key=lambda k: (p[k], -k))
        acc += 1.0 if best == yi - 1 else 0.0
    return {"log_loss": ll / n, "Brier_multiclass": br / n, "accuracy": acc / n}


@pytest.fixture(scope="module")
def mn(r_worker, tmp_path_factory):
    """One multinomial search (reference = the LAST category, so reference-first and declared class order differ)
    and one binary logistic search on the same synthetic rows, each validated once (holdout + bootstrap)."""
    from statexplore.analysis.session import RSession

    tmp = tmp_path_factory.mktemp("b2val")
    ds, df = _data(tmp)
    ref = ds.levels("y")[-1]
    run = _search(ds, tmp, outcome="y", family="multinomial", reference=ref)
    brun = _search(ds, tmp, outcome="yb", family="binomial", event=1.0)
    s = RSession(r_worker, tmp / "rs")
    cfg = V.ValidationConfig(target="rows", modes=["holdout", "bootstrap"], pipeline="pipeline", rule="p", B=5,
                             seed=11, holdout_fraction=0.25)
    v = V.ValidationRunner(s, ds, run, cfg).execute()
    vb = V.ValidationRunner(s, ds, brun, cfg).execute()
    return {"tmp": tmp, "ds": ds, "df": df, "run": run, "brun": brun, "session": s, "cfg": cfg, "v": v, "vb": vb,
            "ref": ref}


# ================================================================ registry / text parity (pure Python)

def test_beta1_aud_05_registry_is_the_single_source_of_the_unavailable_estimand():
    from statexplore.core import registry as REG

    assert dict(REG.AMD_VALIDATION_COEF_UNAVAILABLE) == {"multinomial": CAP}
    assert set(REG.AMD_VALIDATION_UNAVAILABLE_ESTIMANDS) == {CAP}
    text = REG.amd_validation_unavailable_text(CAP)
    assert V.VALIDATION_CAPABILITIES[CAP] == text
    for phrase in ("UNAVAILABLE", "not a failed draw", "not an empty valid draw", "not missing data",
                   "never an estimate of zero", "nothing of it is replayed", "Selection frequency and stability"):
        assert phrase in text, phrase
    with pytest.raises(REG.RegistryError):
        REG.amd_validation_unavailable_text("amd.validation.estimand.unknown")
    # the R code carries the same family -> capability map (parity, no second hand-written list)
    assert f'sx_val_coef_unavailable_cap <- c(multinomial = "{CAP}")' in V.R_VALIDATE
    # an unavailable estimand is not a refused / deferred configuration: multinomial validation stays eligible
    assert "multinomial" in REG.AMD_VALIDATION_FAMILIES and CAP not in REG.AMD_VALIDATION_DEFERRED
    st = V.coefficient_estimand_status(type("R", (), {"family": "multinomial"})())
    assert st == {"schema": 1, "status": "unavailable", "capability": CAP, "reason": text}
    for fam in ("binomial", "gaussian", "ordinal", "poisson", "nb2", "gamma", "quasipoisson", "lmm", "gee"):
        assert V.coefficient_estimand_status(type("R", (), {"family": fam})())["status"] == "supported", fam


def test_beta1_aud_05_versioned_schemas_and_historical_columns():
    """Record schema 3 / evidence schema 2 are new versions; schema-1 columns (what every stored beta.1 script
    declares) are still produced for historical records, and the new table does not exist in schema 1."""
    # v1.4.0 (B3-MAN-04) adds record schema 4 / evidence schema 3; schema 3 records still declare evidence schema 2
    assert V.EVIDENCE_OF_RECORD[3] == 2 and V.ESTIMAND_STATUS_FILE == STATUS_FILE
    assert V.RECORD_SCHEMA == 4 and V.EVIDENCE_SCHEMA_VERSION == 3
    b1 = [c[0] for c in V.evidence_columns("bootstrap", schema=1)]
    b2 = V.evidence_columns("bootstrap", schema=2)
    assert b1 == [c[0] for c in V.EVIDENCE["bootstrap"]["cols"]] and "coef_status" not in b1
    assert [c[0] for c in b2] == b1 + ["coef_status"]
    assert dict((c[0], c[2]) for c in b2)["n_coef"] == "na"                        # not recorded != zero
    assert dict((c[0], c[2]) for c in V.evidence_columns("bootstrap", schema=1))["n_coef"] == ""
    assert [c[0] for c in V.evidence_columns("stability", schema=2)][-1] == "estimate_status"
    with pytest.raises(V.EvidenceError):
        V.evidence_columns("estimand_status", schema=1)
    with pytest.raises(V.EvidenceError):
        V.evidence_columns("bootstrap", schema=4)
    assert "estimand_status" not in V._r_schema(1) and "coef_status" not in V._r_schema(1)
    assert "estimand_status" in V._r_schema(2) and "coef_status" in V._r_schema(2)
    assert V.evidence_schema_of({}) == 1 and V.evidence_schema_of({"evidence_schema": 2}) == 2


def test_beta1_aud_05_supported_rows_from_older_producers_keep_their_meaning():
    """A bootstrap table built without per-draw status (e.g. the acceptance kit's synthetic summaries) is written with
    the SUPPORTED reading: fitted with coefficients = estimated, fitted without = none (empty valid draw), else
    not_fitted - never unavailable."""
    recs = [{"b": 1, "status": "fitted", "n_coef": 2}, {"b": 2, "status": "fitted", "n_coef": 0},
            {"b": 3, "status": "failed", "n_coef": 0}, {"b": 4, "status": "budget", "n_coef": 0}]
    assert [V._legacy_coef_status(r) for r in recs] == ["estimated", "none", "not_fitted", "not_fitted"]
    csv = V.evidence_csv("bootstrap", [dict(r, reason="", selected="", selected_index=0 if r["status"] == "fitted" else None,
                                            selected_key="", coefficient="", diagnostics="", flags="",
                                            n=10 if r["status"] == "fitted" else None,
                                            groups=10 if r["status"] == "fitted" else None) for r in recs])
    assert [ln.split(",")[-1] for ln in csv.strip().split("\n")[1:]] == ["estimated", "none", "not_fitted",
                                                                       "not_fitted"]


# ================================================================ multinomial: new record (real R)

@pytest.mark.r
def test_beta1_aud_05_multinomial_bootstrap_states_unavailable_not_empty_or_zero(mn):
    """Red on beta.1: the multinomial bootstrap record shows an empty per-coefficient table / NaN signs and zero
    coefficient counts with no disclosure. Corrected: explicit UNAVAILABLE with the stable id everywhere."""
    v = mn["v"]
    assert v["status"] == "complete", v["problems"]
    fitted = [b for b in v["bootstrap"] if b["status"] == "fitted"]
    assert len(fitted) == mn["cfg"].B
    # no zero is recorded as a coefficient count or estimate
    assert all(V._missing(b.get("n_coef")) for b in fitted), [b.get("n_coef") for b in fitted]
    assert all(V._missing(b.get("estimate")) and not b.get("coefficient") for b in fitted)
    assert v["coefs"] == [] and v["estimands"] == []
    # results: no table promising per-coefficient rows, no NaN signs / percentiles shown
    tabs = {name: (cols, rows, notes) for name, cols, rows, notes in V.tables(v)}
    assert "Bootstrap estimands" not in tabs
    assert all(PER_COEF_CAPTION not in notes for _, _, notes in tabs.values())
    cols, rows, notes = tabs["Bootstrap coefficient estimands"]
    assert rows == [["UNAVAILABLE", CAP, "recorded status", mn["cfg"].B, mn["cfg"].B]]
    assert "never an estimate of zero" in notes
    scols, srows, snotes = tabs["Bootstrap stability"]
    assert not {"positive_sign", "estimate_p2.5", "estimate_median", "estimate_p97.5", "coefficient"} & set(scols)
    assert "estimate_status" in scols and f"[{CAP}]" in snotes
    assert not {"n_coef", "estimate"} & set(tabs["Bootstrap draws"][0])
    assert f"UNAVAILABLE [{CAP}]" in V.summary_text(v)
    # the explicit, versioned declaration and its reader
    assert v["schema"] == V.RECORD_SCHEMA and v["evidence_schema"] == V.EVIDENCE_SCHEMA_VERSION
    assert v["coefficient_estimands"] == V.coefficient_estimand_status(mn["run"])
    av = V.estimand_availability(v)
    assert (av["status"], av["capability"], av["origin"]) == ("unavailable", CAP, "recorded")
    assert V.estimand_notes(v) == [f"[{CAP}] " + V.VALIDATION_CAPABILITIES[CAP]]
    # distinct per-draw and per-candidate states (unavailable is not failed / empty / missing)
    assert {b["coef_status"] for b in fitted} == {"unavailable"}
    assert {r["estimate_status"] for r in v["stability"]} == {"unavailable"}


@pytest.mark.r
def test_beta1_aud_05_multinomial_supported_metrics_class_order_and_stability_preserved(mn):
    """Class-probability validation is unchanged: declared class order (not reference-first), every probability
    vector complete, log loss / multiclass Brier / accuracy and per-class metrics equal an independent loop over the
    stored probabilities; selection frequency / stability counts are exact."""
    v, run, ds = mn["v"], mn["run"], mn["ds"]
    assert run.settings.reference == mn["ref"] and v["metric_kind"] == "multinomial"
    from statexplore.analysis.eda import category_codes
    from statexplore.discovery.space import view

    declared = [str(x) for x in category_codes(view(ds, run.settings), "y")[1]]
    assert v["classes"] == declared and len(declared) == 3
    Q = pd.DataFrame(v["class_probs"])
    P = pd.DataFrame(v["predictions"])
    wide = Q.pivot_table(index=["split", "fold", "row_id"], columns="class_index", values="probability")
    assert list(wide.columns) == [1, 2, 3]
    assert np.allclose(wide.sum(axis=1), 1.0, atol=1e-9)
    assert (Q.groupby("class_index")["class"].first().tolist()) == declared
    D = P.merge(wide.reset_index(), on=["split", "fold", "row_id"])
    for weighting in ("fold", "observation-weighted (pooled rows)"):
        row = next(r for r in v["performance"] if r["weighting"] == weighting)
        hand = _by_hand(D["observed"].astype(int).tolist(), D[[1, 2, 3]].to_numpy().tolist())
        for k, x in hand.items():
            assert row[k] == pytest.approx(x, rel=1e-12, abs=1e-12), (weighting, k)
    obs = D["observed"].astype(int)
    pred = D[[1, 2, 3]].to_numpy().argmax(axis=1) + 1
    for r in (c for c in v["class_performance"] if c["weighting"] == "fold"):
        k = r["class_index"]
        assert r["n_observed"] == int((obs == k).sum()) and r["n_predicted"] == int((pred == k).sum())
        assert r["mean_probability"] == pytest.approx(float(D[k].mean()), rel=1e-12)
    # selection frequency / stability: counts by candidate identity, both denominators
    B = mn["cfg"].B
    assert sum(s["selected"] for s in v["stability"]) == B
    for s in v["stability"]:
        assert s["attempted"] == B and s["successful"] == B
        assert s["freq_of_attempted"] == pytest.approx(s["selected"] / B)
    assert v["partition"]["roster_verified"] and v["partition_identity"]


@pytest.mark.r
def test_beta1_aud_05_binary_logistic_contrast_still_yields_real_per_coefficient_rows(mn):
    """Contrast: an eligible non-multinomial (binary logistic) search still produces one real record per coefficient,
    finite signs / percentiles and the supported declaration - and these equal an independent recomputation from the
    stored per-draw coefficients."""
    vb = mn["vb"]
    assert vb["status"] == "complete", vb["problems"]
    assert vb["coefficient_estimands"]["status"] == "supported"
    assert V.estimand_availability(vb)["status"] == "supported" and V.estimand_notes(vb) == []
    fitted = [b for b in vb["bootstrap"] if b["status"] == "fitted"]
    assert fitted and all(b["coef_status"] == "estimated" and b["n_coef"] >= 1 for b in fitted)
    assert vb["coefs"] and vb["estimands"]
    C = pd.DataFrame(vb["coefs"])
    for e in vb["estimands"]:
        est = C[(C["selected_index"] == e["candidate_index"]) & (C["coefficient"] == e["coefficient"])]["estimate"]
        assert e["draws_with_estimate"] == len(est) > 0
        assert e["estimate_median"] == pytest.approx(float(np.median(est)), rel=1e-12)
        assert e["positive_sign"] == pytest.approx(float((est > 0).mean()))
        assert math.isfinite(e["estimate_p2.5"]) and math.isfinite(e["estimate_p97.5"])
    names = [n for n, *_ in V.tables(vb)]
    assert "Bootstrap estimands" in names and "Bootstrap coefficient estimands" not in names
    assert {r["estimate_status"] for r in vb["stability"]} <= {"estimated", "not selected"}


@pytest.mark.r
def test_beta1_aud_05_red_control_through_the_inherited_api(mn):
    """Uses only API that already existed at beta.1 (ValidationRunner, tables, summary_text, export, the generated R
    replay), so it runs - and fails for the defect itself - on the predecessor: the multinomial bootstrap record
    recorded n_coef = 0 for every fitted draw, the results showed NaN sign / percentile values without any statement,
    and the replay credited 'bootstrap coefficients: identity' as PASS over zero coefficient records."""
    v, ds, run = mn["v"], mn["ds"], mn["run"]
    fitted = [b for b in v["bootstrap"] if b["status"] == "fitted"]
    assert fitted and not any(b.get("n_coef") == 0 for b in fitted), [b.get("n_coef") for b in fitted]
    shown = V.summary_text(v) + "\n".join(n for *_, n in V.tables(v))
    assert f"[{CAP}]" in shown
    for name, cols, rows, _ in V.tables(v):
        if not name.startswith("Bootstrap"):
            continue
        for row in rows:
            assert not any(isinstance(x, float) and math.isnan(x) for x in row), (name, cols, row)
    out = _export(v, ds, run, mn["tmp"] / "exp_red")
    r, chk = _replay(out, name="replay_red")
    assert r.returncode == 0, r.stderr[-2000:]
    vacuous = chk[chk["check"].str.startswith("bootstrap coefficients: identity") & (chk["status"] == "PASS")]
    assert vacuous.empty, vacuous.to_dict("records")
    assert chk["check"].str.contains(CAP, regex=False).any()


# ================================================================ export manifest + real R replay

@pytest.mark.r
def test_beta1_aud_05_export_manifest_and_replay_report_unavailable_not_a_pass_over_zero_records(mn):
    """Red on beta.1: the replay listed 'bootstrap coefficients: identity' as PASS over zero records and the export
    said nothing. Corrected: manifest, README and replay state UNAVAILABLE [id]; every supported check passes."""
    v, ds, run = mn["v"], mn["ds"], mn["run"]
    out = _export(v, ds, run, mn["tmp"] / "exp_mn")
    names = {p.name for p in out.iterdir()}
    assert "bootstrap_estimands.csv" not in names and "bootstrap_coefficients.csv" not in names
    assert STATUS_FILE in names
    man = json.loads((out / "validation_manifest.json").read_text(encoding="utf-8"))
    assert man["evidence_schema"] == V.EVIDENCE_SCHEMA_VERSION
    ce = man["coefficient_estimands"]
    assert (ce["status"], ce["capability"], ce["origin"]) == ("unavailable", CAP, "recorded") and ce["notes"]
    ef = {e["file"]: e for e in man["evidence_files"]}
    assert not ef["bootstrap_estimands.csv"]["applicable"] and not ef["bootstrap_coefficients.csv"]["applicable"]
    assert ef[STATUS_FILE]["required"]
    st = pd.read_csv(out / STATUS_FILE, keep_default_na=False, dtype=str)
    assert st.to_dict("records") == [{"estimand": "bootstrap coefficient estimands", "status": "unavailable",
                                      "capability": CAP, "fitted_draws": str(mn["cfg"].B),
                                      "draws_with_coefficients": "0", "coefficient_records": "0"}]
    readme = (out / "README.txt").read_text(encoding="utf-8")
    assert f"[{CAP}]" in readme and "bootstrap_estimands.csv" not in readme
    script = (out / "validation_reproduce.R").read_text(encoding="utf-8")
    assert f'sx_coef_declared <- list(status = "unavailable", capability = "{CAP}")' in script
    r, chk = _replay(out)
    assert r.returncode == 0, (r.stdout[-3000:], r.stderr[-3000:])
    assert _failed(chk).empty
    by = dict(zip(chk["check"], chk["status"]))
    assert by[f"bootstrap coefficient estimands: UNAVAILABLE [{CAP}]"] == "NOT APPLICABLE"
    assert by["bootstrap coefficient-estimand status: the app's declaration equals the replayed status"] == "PASS"
    assert by["bootstrap coefficient-estimand status (recomputed from the replayed draws): status"] == "PASS"
    assert not any(c.startswith("bootstrap coefficients: identity") for c in chk["check"])   # no vacuous pass
    assert f"UNAVAILABLE [{CAP}] - not estimated and not reproduced" in r.stdout
    # supported parts are really replayed (non-vacuous): draws, stability, probabilities, metrics, class metrics
    for c in ("bootstrap draws: selected_key", "bootstrap draws: coef_status",
              "stability (recomputed from the reproduced draws and the declared pool): freq_of_attempted",
              "stability (recomputed from the reproduced draws and the declared pool): estimate_status",
              "class probabilities: probability",
              "performance (recomputed in R from the reproduced class probabilities): log_loss",
              "performance (recomputed in R from the reproduced class probabilities): Brier_multiclass",
              "class performance (recomputed in R from the reproduced class probabilities): recall"):
        assert by.get(c) == "PASS", c
    mn["export_mn"] = out


def _tamper_cases():
    def status_supported(d):
        _edit_csv(d / STATUS_FILE, lambda x: x.assign(status="supported", capability=""))

    def status_removed(d):
        (d / STATUS_FILE).unlink()

    def draw_status(d):
        _edit_csv(d / "bootstrap_results.csv", lambda x: x.assign(coef_status=["none"] + list(x["coef_status"][1:])))

    def draw_status_column(d):
        _edit_csv(d / "bootstrap_results.csv", lambda x: x.drop(columns=["coef_status"]))

    def zero_n_coef(d):
        _edit_csv(d / "bootstrap_results.csv", lambda x: x.assign(n_coef="0"))

    def stability_status(d):
        _edit_csv(d / "stability.csv", lambda x: x.assign(estimate_status="estimated"))

    def declaration(d):
        f = d / "validation_reproduce.R"
        f.write_text(f.read_text(encoding="utf-8").replace(
            f'sx_coef_declared <- list(status = "unavailable", capability = "{CAP}")',
            'sx_coef_declared <- list(status = "supported", capability = "")'), encoding="utf-8")
    return {"status_supported": (status_supported,
                                 "bootstrap coefficient-estimand status (recomputed from the replayed draws): status"),
            "status_removed": (status_removed, f"file {STATUS_FILE}"),
            "draw_status": (draw_status, "bootstrap draws: coef_status"),
            "draw_status_column": (draw_status_column, "bootstrap draws: columns"),
            "zero_n_coef": (zero_n_coef, "bootstrap draws: n_coef"),
            "stability_status": (stability_status, "stability (recomputed from the reproduced draws and the "
                                                   "declared pool): estimate_status"),
            "declaration": (declaration, "bootstrap coefficient-estimand status: the app's declaration equals the "
                                         "replayed status")}


@pytest.mark.r
@pytest.mark.parametrize("case", sorted(_tamper_cases()))
def test_beta1_aud_05_missing_or_altered_unavailability_status_is_detected(mn, case):
    out = mn.get("export_mn") or _export(mn["v"], mn["ds"], mn["run"], mn["tmp"] / "exp_mn2")
    mn["export_mn"] = out
    fn, failing = _tamper_cases()[case]
    r, chk = _replay(out, fn, name=f"t_{case}")
    assert r.returncode != 0, case
    assert failing in set(_failed(chk)["check"]), (case, _failed(chk)[["check", "detail"]].to_dict("records"))


@pytest.mark.r
@pytest.mark.parametrize("which,file,column,failing", [
    ("mn", "stability.csv", "freq_of_attempted",
     "stability (recomputed from the reproduced draws and the declared pool): freq_of_attempted"),
    ("mn", "performance.csv", "log_loss", "performance (recomputed in R from the reproduced class probabilities): log_loss"),
    ("mn", "class_performance.csv", "recall",
     "class performance (recomputed in R from the reproduced class probabilities): recall"),
    ("vb", "bootstrap_estimands.csv", "estimate_median",
     "bootstrap estimands (recomputed from the reproduced coefficients): estimate_median"),
])
def test_beta1_aud_05_negative_mutation_of_a_supported_summary_is_detected(mn, which, file, column, failing):
    """One supported summary value changed, row count preserved: the real R replay rejects it with the named check
    (multinomial stability / metrics; binary logistic per-coefficient estimand)."""
    if which == "mn":
        out = mn.get("export_mn") or _export(mn["v"], mn["ds"], mn["run"], mn["tmp"] / "exp_mn3")
        mn["export_mn"] = out
    else:
        out = mn.get("export_vb") or _export(mn["vb"], mn["ds"], mn["brun"], mn["tmp"] / "exp_vb")
        mn["export_vb"] = out
        r0, chk0 = _replay(out, name="clean_vb")
        assert r0.returncode == 0 and _failed(chk0).empty, _failed(chk0).to_dict("records")
        by = dict(zip(chk0["check"], chk0["status"]))
        assert by["bootstrap coefficients: identity (draw, selected candidate, declared key, term, n_coef)"] == "PASS"
        assert by["bootstrap coefficient-estimand status: the app's declaration equals the replayed status"] == "PASS"

    def mutate(d):
        def f(x):
            x = x.copy()
            val = float(x.loc[0, column])
            x.loc[0, column] = repr(val + 0.05 if val < 0.9 else val - 0.05)
            return x
        _edit_csv(d / file, f)
    r, chk = _replay(out, mutate, name=f"m_{which}_{column}")
    assert r.returncode != 0
    assert failing in set(_failed(chk)["check"]), _failed(chk)[["check", "detail"]].to_dict("records")


# ================================================================ draws: valid / failed / missing categories

@pytest.mark.r
def test_beta1_aud_05_failed_draw_and_draw_missing_a_category_are_distinct_from_unavailable(mn):
    """sx_val_boot on crafted draws through the real R worker: an ordinary draw (fitted: coefficient estimands
    unavailable, nothing recorded) versus draws in which an outcome category is absent - the reference category (3) or
    another one (2). A multinomial search needs all its categories (K >= 3, reference present), so those draws FAIL
    with their reason and are not_fitted: never 'unavailable', never a zero coefficient count read as an estimate."""
    from statexplore.discovery.engine import ENGINE_PACKAGES

    ds, run, df = mn["ds"], mn["run"], mn["df"]
    assert run.settings.reference == 3.0 == mn["ref"]
    runner = V.ValidationRunner(mn["session"], ds, run, mn["cfg"])
    rows_all = list(range(1, len(df) + 1))
    no_ref = [i + 1 for i, y in enumerate(df["y"]) if y != 3.0]
    no_two = [i + 1 for i, y in enumerate(df["y"]) if y != 2.0]
    draws = [(1, rows_all), (2, no_ref), (3, no_two)]
    b = ", ".join(str(k) for k, rr in draws for _ in rr)
    ids = ", ".join(f"{r}L" for _, rr in draws for r in rr)
    gid = ", ".join(f'"{k}.{j}"' for k, rr in draws for j in range(len(rr)))
    body = (f"sx_vdraws <- data.frame(b = c({b}), row_id = c({ids}), draw_gid = c({gid}), draw_cluster = \"\", "
            "stringsAsFactors = FALSE)\nsx_result <- list(boot = sx_val_boot(sx_vdraws))")
    res, raw = mn["session"].run(runner.v, kind="amd_validation", title="b2 val crafted draws",
                                 body=runner._setup() + "\n" + body, packages=ENGINE_PACKAGES, inputs={}, timeout=1800)
    assert raw is not None, res.messages
    d = {int(r["b"]): r for r in V._frame(raw["boot"]["draws"]).to_dict("records")}
    assert raw["boot"].get("coefs") in (None, [], {})
    assert d[1]["status"] == "fitted" and d[1]["coef_status"] == "unavailable" and V._missing(d[1].get("n_coef"))
    for k in (2, 3):
        assert d[k]["status"] == "failed" and d[k]["coef_status"] == "not_fitted", d[k]
        assert d[k]["reason"] == "no candidate could be fitted on this resample"
        assert int(d[k]["n_coef"]) == 0                    # a failed draw keeps its historical count semantics
    tr = V._frame(raw["boot"]["trace"])
    for k in (2, 3):                                        # every candidate's own reason is kept in the trace
        t = tr[tr["part"] == f"boot{k}"]
        assert len(t) and (t["status"] != "ok").all() and t["reason"].astype(str).str.len().gt(0).all(), t


@pytest.mark.r
def test_beta1_aud_05_budget_stopped_draws_partial_status_and_replay(mn, tmp_path):
    """A run stopped by the fit budget after its first draw: PARTIAL, the planned draws that never ran are 'not_run'
    in the ledger (not zero-coefficient draws), the estimand stays UNAVAILABLE (not invalid, not supported), and the
    committed scope replays in R with the status file recomputed from the one replayed draw."""
    ds, run = mn["ds"], mn["run"]
    one = V.ValidationConfig(target="rows", modes=["bootstrap"], pipeline="pipeline", rule="p", B=1, seed=3)
    used = V.ValidationRunner(mn["session"], ds, run, one).execute()["fit_budget"]["used"]
    cfg = V.ValidationConfig(target="rows", modes=["bootstrap"], pipeline="pipeline", rule="p", B=4, seed=3)
    runner = V.ValidationRunner(mn["session"], ds, run, cfg)
    runner.chunk = 1
    runner.budget["cap"] = int(used)                       # exactly the first draw's fits: nothing left after it
    v = runner.execute()
    assert v["status"] == "partial", v["problems"]
    assert [b["status"] for b in v["bootstrap"]] == ["fitted"]
    assert [p["status"] for p in v["execution"]["parts"]] == ["fitted", "not_run", "not_run", "not_run"]
    assert v["bootstrap"][0]["coef_status"] == "unavailable" and V._missing(v["bootstrap"][0].get("n_coef"))
    av = V.estimand_availability(v)
    assert av["status"] == "unavailable", av
    assert V.estimand_status_records(v)[0]["fitted_draws"] == 1
    assert sum(s["selected"] for s in v["stability"]) == 1 and v["stability"][0]["attempted"] == 1
    r, chk = _replay(_export(v, ds, run, tmp_path / "exp"))
    assert r.returncode == 0 and _failed(chk).empty, (_failed(chk).to_dict("records"), r.stderr[-2000:])
    assert "only its 1 committed part(s) of 4 planned were reproduced" in r.stdout


@pytest.mark.r
def test_beta1_aud_05_seed_replay_is_reproducible(mn):
    """Same configuration and seed: identical draw manifest, selections, stability and estimand status."""
    v2 = V.ValidationRunner(mn["session"], mn["ds"], mn["run"], mn["cfg"]).execute()
    v = mn["v"]
    assert v2["draws"] == v["draws"] and v2["manifest"] == v["manifest"]
    assert [b["selected_key"] for b in v2["bootstrap"]] == [b["selected_key"] for b in v["bootstrap"]]
    assert [(s["candidate_key"], s["selected"]) for s in v2["stability"]] == \
        [(s["candidate_key"], s["selected"]) for s in v["stability"]]
    assert v2["coefficient_estimands"] == v["coefficient_estimands"]
    assert v2["partition_identity"] == v["partition_identity"]


# ================================================================ record reader: missing / altered status

@pytest.mark.r
def test_beta1_aud_05_record_reader_detects_missing_or_altered_status(mn):
    v, vb = mn["v"], mn["vb"]
    before = copy.deepcopy(v)

    def mut(rec, fn):
        x = copy.deepcopy(rec)
        fn(x)
        return V.estimand_availability(x)
    cases = {
        "block removed": (v, lambda x: x.pop("coefficient_estimands")),
        "status supported": (v, lambda x: x["coefficient_estimands"].update(status="supported", capability="")),
        "capability altered": (v, lambda x: x["coefficient_estimands"].update(capability="amd.validation.other")),
        "block schema": (v, lambda x: x["coefficient_estimands"].update(schema=9)),
        "draw status": (v, lambda x: x["bootstrap"][0].update(coef_status="estimated")),
        "draw zero": (v, lambda x: x["bootstrap"][0].update(n_coef=0)),
        "stability status": (v, lambda x: x["stability"][0].update(estimate_status="estimated")),
        "binary declared unavailable": (vb, lambda x: x["coefficient_estimands"].update(status="unavailable",
                                                                                         capability=CAP)),
        "binary draw unavailable": (vb, lambda x: x["bootstrap"][0].update(coef_status="unavailable")),
    }
    for name, (rec, fn) in cases.items():
        av = mut(rec, fn)
        assert av["status"] == "invalid", (name, av)
    bad = copy.deepcopy(v)
    bad["coefficient_estimands"]["status"] = "supported"
    tabs = {n: (c, r, t) for n, c, r, t in V.tables(bad)}
    assert tabs["Bootstrap coefficient estimands"][1][0][0] == "INVALID STATUS"
    assert "Bootstrap estimands" not in tabs and "INVALID STATUS" in V.summary_text(bad)
    assert V.estimand_notes(bad)[0].startswith("Bootstrap coefficient estimands: INVALID STATUS")
    assert v == before                                                           # the reader never writes


# ================================================================ historical beta.1 record

def test_beta1_aud_05_historical_beta1_record_read_and_labelled_never_rewritten(tmp_path):
    """A record the UNMODIFIED beta.1 code wrote (tests/fixtures/b2_val/README.md) opens unchanged, is labelled as a
    historical record whose coefficient estimands were unavailable but undisclosed, and is exported with the schema-1
    columns its stored reproduction script declares; saving does not rewrite it."""
    import hashlib

    from statexplore.core.project import Project

    assert hashlib.sha256(FIXTURE.read_bytes()).hexdigest() == FIXTURE_SHA256
    p = tmp_path / "hist.sxp"
    shutil.copyfile(FIXTURE, p)
    proj = Project.open(p)
    run = proj.searches[-1]
    assert run.family == "multinomial" and len(run.validation_runs) == 1
    v = run.validation_runs[0]
    before = copy.deepcopy(run.validation_runs)
    assert v["schema"] == 2 and "coefficient_estimands" not in v and "evidence_schema" not in v
    assert all(b["n_coef"] == 0 for b in v["bootstrap"]) and v["estimands"] == []      # the beta.1 defect, as stored
    av = V.estimand_availability(v)
    assert (av["status"], av["capability"], av["origin"], av["record_schema"]) == ("unavailable", CAP, "historical", 2)
    notes = V.estimand_notes(v)
    assert len(notes) == 1 and notes[0].startswith(f"Historical record [{CAP}]")
    assert "n_coef = 0 there means 'not recorded'" in notes[0] and "passed over zero records" in notes[0]
    tabs = {n: (c, r, t) for n, c, r, t in V.tables(v)}
    assert "Bootstrap estimands" not in tabs
    assert tabs["Bootstrap coefficient estimands"][1][0][:3] == ["UNAVAILABLE", CAP,
                                                                 "historical (validation record schema 2)"]
    assert not {"positive_sign", "estimate_median", "n_coef"} & set(tabs["Bootstrap stability"][0])
    assert "historical record: not disclosed" in V.summary_text(v)
    # export: schema-1 evidence exactly as the stored script declares, labelled historical in manifest and README
    files = V.export(v, str(tmp_path / "exp"), ds=proj.dataset, run=run)
    out = Path(files[-1]).parent
    man = json.loads((out / "validation_manifest.json").read_text(encoding="utf-8"))
    assert man["evidence_schema"] == 1 and man["coefficient_estimands"]["origin"] == "historical"
    assert man["coefficient_estimands"]["status"] == "unavailable" and man["coefficient_estimands"]["notes"] == notes
    assert STATUS_FILE not in {f.name for f in out.iterdir()}
    hdr = (out / "bootstrap_results.csv").read_text(encoding="utf-8").split("\n")[0].split(",")
    assert hdr == [c[0] for c in V.evidence_columns("bootstrap", schema=1)]
    assert f"Historical record [{CAP}]" in (out / "README.txt").read_text(encoding="utf-8")
    # report (audit trail): the same honest label
    from statexplore.export.audit import audit_record, report_md

    rec = audit_record(run, proj.dataset)
    assert rec["validation"][0]["coefficient_estimands"]["origin"] == "historical"
    assert f"Historical record [{CAP}]" in report_md(rec)
    assert run.validation_runs == before
    proj.save(tmp_path / "resaved.sxp")
    assert Project.open(tmp_path / "resaved.sxp").searches[-1].validation_runs == before


@pytest.mark.r
def test_beta1_aud_05_historical_beta1_export_still_replays_with_its_own_script(tmp_path):
    """Compatibility: the historical record's stored (beta.1) reproduction script still runs against the schema-1
    evidence this version exports for it (the label lives in the manifest / README, the script is not rewritten)."""
    from statexplore.core.project import Project

    p = tmp_path / "hist.sxp"
    shutil.copyfile(FIXTURE, p)
    proj = Project.open(p)
    run = proj.searches[-1]
    v = run.validation_runs[0]
    files = V.export(v, str(tmp_path / "exp"), ds=proj.dataset, run=run, include_data=True)
    out = Path(files[-1]).parent
    assert (out / "validation_reproduce.R").read_text(encoding="utf-8").count("sx_coef_declared") == 0
    r, chk = _replay(out)
    assert r.returncode == 0 and _failed(chk).empty, (_failed(chk).to_dict("records"), r.stderr[-2000:])


# ================================================================ report (audit trail) for a new record

@pytest.mark.r
def test_beta1_aud_05_audit_report_discloses_unavailable_and_keeps_supported_silent(mn, tmp_path):
    from statexplore.export.audit import read_audit, write_audit

    run, brun = mn["run"], mn["brun"]
    run.validation_runs.append(mn["v"])
    brun.validation_runs.append(mn["vb"])
    try:
        files = write_audit(run, mn["ds"], tmp_path / "a")
        bfiles = write_audit(brun, mn["ds"], tmp_path / "b")
    finally:
        run.validation_runs.pop()
        brun.validation_runs.pop()
    rec = read_audit(next(Path(f) for f in files if str(f).endswith(".json")))
    ce = rec["validation"][0]["coefficient_estimands"]
    assert (ce["status"], ce["capability"], ce["origin"]) == ("unavailable", CAP, "recorded")
    md = next(Path(f) for f in files if str(f).endswith(".md")).read_text(encoding="utf-8")
    assert f"[{CAP}]" in md
    brec = read_audit(next(Path(f) for f in bfiles if str(f).endswith(".json")))
    assert brec["validation"][0]["coefficient_estimands"]["status"] == "supported"
    assert CAP not in next(Path(f) for f in bfiles if str(f).endswith(".md")).read_text(encoding="utf-8")


# ================================================================ GUI (real widgets)

@pytest.fixture
def window(qtbot, tmp_path):
    from PySide6.QtCore import QSettings

    from statexplore.gui.main_window import MainWindow
    from statexplore.gui.state import AppState
    from tests.conftest import close_main_window

    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(tmp_path / "settings"))
    w = MainWindow(AppState())
    yield w
    w.state.dirty = False
    close_main_window(w, qtbot)


@pytest.mark.r
def test_beta1_aud_05_gui_discloses_before_and_at_analysis_and_for_historical_records(window, qtbot, tmp_path, mn):
    """Real window: the panel states the unavailable estimand up front and in the feasibility text as soon as
    bootstrap is chosen for a multinomial search (not for a binary one); a real Run click validates (not refused) and
    the results show UNAVAILABLE [id] without a per-coefficient caption or NaN columns; the beta.1 fixture opened
    through the window shows its historical label; the audit export of the real page discloses it."""
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QMessageBox

    from statexplore.core.project import Project

    ds, _ = _data(tmp_path)
    run = _search(ds, tmp_path, outcome="y", family="multinomial")
    brun = _search(ds, tmp_path, outcome="yb", family="binomial", event=1.0)
    proj = Project(ds)
    proj.searches += [brun, run]
    window.state.set_project(proj)                                         # real project_changed
    page = window.pages["Automated Model Discovery"]
    panel = page.validation_panel
    assert CAP in panel.deferred_note.text()
    assert page.run is run                                                # the last search is shown

    def pick(r):                                                           # the page's own search selector
        i = page.history.findData(r.id)
        page.history.setCurrentIndex(i)
        page.history.activated.emit(i)
        assert page.run is r
    panel.target.setCurrentIndex(panel.target.findData("rows"))
    panel.pipeline.setCurrentIndex(panel.pipeline.findData("pipeline"))
    for k, c in panel.mode_checks.items():
        if c.isChecked() != (k == "holdout"):
            c.click()
    assert f"[{CAP}]" not in panel.feas.text()                          # no bootstrap chosen: nothing to disclose
    panel.mode_checks["bootstrap"].click()
    panel.B.setValue(3)
    assert f"[{CAP}]" in panel.feas.text() and "UNAVAILABLE" in panel.feas.text()
    assert panel.run_btn.isEnabled() and panel.run_btn.toolTip() == ""   # a disclosure, not a refusal
    n0 = len(run.validation_runs)
    qtbot.mouseClick(panel.run_btn, Qt.LeftButton)
    qtbot.waitUntil(lambda: len(run.validation_runs) == n0 + 1, timeout=600000)
    qtbot.waitUntil(lambda: "Validation status:" in panel.status.text() and "RUNNING" not in panel.status.text(),
                    timeout=60000)
    v = run.validation_runs[-1]
    assert v["status"] == "complete" and v["coefficient_estimands"]["status"] == "unavailable"
    txt = panel.view.toPlainText()
    assert f"UNAVAILABLE [{CAP}]" in txt and "Bootstrap coefficient estimands" in txt
    assert PER_COEF_CAPTION not in txt and "nan" not in txt.lower().replace("nanosecond", "")
    # binary search: no disclosure, per-coefficient table present
    pick(brun)
    panel.target.setCurrentIndex(panel.target.findData("rows"))
    assert panel.mode_checks["bootstrap"].isChecked() and f"[{CAP}]" not in panel.feas.text()
    # report: the real page's audit export
    pick(run)
    shown = []
    orig = QMessageBox.information
    QMessageBox.information = lambda *a, **k: shown.append(a)
    try:
        files = page._export_audit(str(tmp_path / "audit"))
    finally:
        QMessageBox.information = orig
    md = next(Path(f) for f in files if str(f).endswith(".md")).read_text(encoding="utf-8")
    assert f"[{CAP}]" in md
    # historical beta.1 record through the real window
    window.state.dirty = False
    p = tmp_path / "hist.sxp"
    shutil.copyfile(FIXTURE, p)
    window.open_project(str(p))
    page = window.pages["Automated Model Discovery"]
    panel = page.validation_panel
    before = copy.deepcopy(page.run.validation_runs)
    assert panel.history.count() == 1
    txt = panel.view.toPlainText()
    assert f"Historical record [{CAP}]" in txt and f"UNAVAILABLE [{CAP}]" in txt and PER_COEF_CAPTION not in txt
    assert page.run.validation_runs == before
