"""v1.6.0 integration (ifix): worked examples of the agreement routes (A01-A09), registered into
teaching_library.examples.

Expected values: tests/fixtures/v160/PF127_agree_teaching/examples_reference.R (independent native R: direct formulas
cross-checked against irr 0.85 from the oracle library, lme4 REML) -> examples_expected.json there, appended to the
package file data/examples_expected.json. Checked cells are numeric table cells of the production result."""
from __future__ import annotations

N4 = ["nurse_a", "nurse_b", "nurse_c", "nurse_d"]
N3 = ["nurse1", "nurse2", "nurse3"]

_K, _L = "Cohen's kappa", "Bias and limits of agreement"
_RL = "Repeated-measures limits of agreement"
CHECKS: dict[str, list[tuple]] = {
    "ex.A01": [(_K, 0, "kappa", "kappa"), (_K, 0, "se", "se"), (_K, 0, "z", "z", "stat"), (_K, 0, "p", "p", "p"),
               (_K, 0, "p_o", "p_o"), (_K, 0, "p_e", "p_e"), (_K, 0, "ci_low", "ci_low"), (_K, 0, "ci_high", "ci_high")],
    "ex.A02": [("Fleiss' kappa", 0, "kappa", "kappa"), ("Fleiss' kappa", 0, "z", "z", "stat"),
               ("Fleiss' kappa", 0, "p", "p", "p")],
    "ex.A03": [("Krippendorff's alpha", 0, "alpha", "alpha")],
    "ex.A04": [("Kendall's W", 0, "W", "w"), ("Kendall's W", 0, "chi_square", "chi2", "stat"),
               ("Kendall's W", 0, "p", "p", "p")],
    "ex.A05": [("Intraclass correlation", 0, "estimate", "icc"), ("Intraclass correlation", 0, "F", "f", "stat"),
               ("Intraclass correlation", 0, "ci_low", "ci_low"), ("Intraclass correlation", 0, "ci_high", "ci_high")],
    "ex.A06": [("Intraclass correlation (variance components)", 0, "estimate", "icc"),
               ("Variance components (REML)", ("component", "Subjects"), "variance", "var_subject"),
               ("Variance components (REML)", ("component", "Raters"), "variance", "var_rater"),
               ("Variance components (REML)", ("component", "Residual"), "variance", "var_error")],
    "ex.A07": [(_L, 0, "estimate", "bias"), ("Bland-Altman summary", 0, "sd_difference", "sd"),
               (_L, 1, "estimate", "lower"), (_L, 2, "estimate", "upper"),
               (_L, 0, "ci_low", "bias_ci_low"), (_L, 0, "ci_high", "bias_ci_high"),
               (_L, 1, "ci_low", "lower_ci_low"), (_L, 1, "ci_high", "lower_ci_high"),
               (_L, 2, "ci_low", "upper_ci_low"), (_L, 2, "ci_high", "upper_ci_high")],
    "ex.A08": [(_RL, 0, "estimate", "bias"), (_RL, 1, "estimate", "lower"), (_RL, 2, "estimate", "upper"),
               ("Variance decomposition of the differences", 0, "value", "msb"),
               ("Variance decomposition of the differences", 1, "value", "msw")],
    "ex.A09": [("Concordance correlation", 0, "estimate", "ccc"), ("Concordance correlation", 0, "ci_low", "ci_low"),
               ("Concordance correlation", 0, "ci_high", "ci_high"),
               ("Pearson correlation (association)", 0, "estimate", "r")],
    "ex.A09m": [("Measurement error", 0, "estimate", "sem"), ("Measurement error", 1, "estimate", "mdc")],
}
_REML = ("lme4 REML (default optimizer) stops at its own tolerance; variance components and ICC_vc agree to relative "
         "1e-4 (stricter than the PAR tier 1e-3 of CONTRACTS section 0.1)")
TOLERANCE = {"ex.A06": (1e-4, _REML)}


def register(add, v, steps, checks: dict, tolerance: dict) -> None:
    add("ex.A01", "method.A01", "Do two nurses agree on pressure injury stages? (weighted kappa)", "ds.ulcer_staging",
        "registry", "agree_kappa", v(raters=["nurse_a", "nurse_b"]), {"weights": "quadratic", "bootstrap": False},
        steps("Agreement workspace (or Analysis Builder > Agreement) > Two raters: Cohen's kappa.",
              "Raters: nurse_a, nurse_b (ordinal 1-4); weights: quadratic; bootstrap off.",
              "Run; read the confusion matrix and the agreement weights first, then kappa with its Wald interval."),
        "Quadratic weights give partial credit to near misses on the ordered stages; percent agreement alone ignores "
        "chance agreement.")
    add("ex.A02", "method.A02", "Four nurses, one coefficient: Fleiss' kappa", "ds.ulcer_staging", "registry",
        "agree_multi", v(raters=N4), {"method": "fleiss", "bootstrap": False},
        steps("Agreement workspace > Several raters.", "Raters: nurse_a..nurse_d; coefficient: Fleiss' kappa.",
              "Run; compare the category-specific kappas and the pairwise agreement matrix."),
        "Fleiss' kappa treats the stages as unordered categories, so it is lower than the weighted kappa of ex.A01.")
    add("ex.A03", "method.A03", "Krippendorff's alpha with an ordinal distance", "ds.ulcer_staging", "registry",
        "agree_kripp", v(raters=N4), {"coefficient": "kripp", "metric": "ordinal", "bootstrap": False},
        steps("Agreement workspace > Krippendorff's alpha / Gwet.", "Raters: nurse_a..nurse_d; Krippendorff's alpha; "
              "distance: ordinal.", "Run; read the coincidence matrix and the observed / expected disagreement."),
        "Alpha = 1 - D_o / D_e with the ordinal distance; it also works with missing ratings.")
    add("ex.A04", "method.A04", "Do three nurses rank wound sizes the same way? (Kendall's W)", "ds.wound_area",
        "registry", "agree_kendall", v(raters=N3), {},
        steps("Agreement workspace > Kendall's W.", "Raters: nurse1, nurse2, nurse3 (scores are ranked within nurse).",
              "Run; W measures concordance of the RANKINGS, not agreement of the values."),
        "Kendall's W with tie correction and its chi-square test on n - 1 df.")
    add("ex.A05", "method.A05", "Inter-rater reliability of traced wound areas (ICC(A,1))", "ds.wound_area", "registry",
        "agree_icc", v(raters=N3), {"model": "twoway", "type": "agreement", "unit": "single", "universe": "random"},
        steps("Agreement workspace > Intraclass correlation.", "Raters: nurse1..nurse3; two-way; absolute agreement; "
              "single rating; rater universe: random.", "Run; compare the ten ICC forms on the same data."),
        "ICC(A,1) generalises to other nurses from the same population; the universe must be declared.")
    add("ex.A06", "method.A06", "ICC when each patient is scored by different physiotherapists", "ds.mobility_raters_long",
        "registry", "agree_icc_vc", v(score="score", id="patient", rater="physio"),
        {"design": "crossed", "type": "agreement", "unit": "single", "boot_b": 100, "seed": 3},
        steps("Agreement workspace > ICC from variance components.", "Score: score; subject: patient; rater: physio; "
              "crossed design; absolute agreement; single rating; B = 100, seed 3.",
              "Run; read the three REML variance components that make up the ICC."),
        "With incomplete crossed raters the balanced-table ICC is refused; REML variance components are used instead.")
    add("ex.A07", "method.A07", "Ruler estimate vs planimetry: Bland-Altman limits of agreement", "ds.wound_area",
        "registry", "agree_ba", v(method_a="planimetry", method_b="ruler"), {"loa_ci": "exact"},
        steps("Agreement workspace > Bland-Altman.", "Method A: planimetry (reference); method B: ruler; differences "
              "B - A; exact limit intervals.", "Run; read the bias and each limit with its OWN interval, then the "
              "proportional-bias diagnostic."),
        "The limits describe where 95 % of single differences fall; their intervals are wider than the bias interval.")
    add("ex.A08", "method.A08", "Wrist vs arm-cuff blood pressure with repeated readings", "ds.bp_devices_long",
        "registry", "agree_ba_repeated", v(id="patient", method_a="cuff", method_b="wrist"),
        {"method": "true_varies", "paired": True, "future_target": "single", "boot_b": 200, "seed": 5},
        steps("Agreement workspace > Bland-Altman with repeated measurements.", "Subject: patient; method A: cuff; "
              "method B: wrist; true value varies (paired readings); future comparison: a single reading each.",
              "Run; read the variance decomposition: between- plus within-patient variance of the differences."),
        "Treating the 84 rows as independent patients would understate the SD of a single difference.")
    add("ex.A09", "method.A09", "Concordance of two nurses' wound areas (Lin's CCC)", "ds.wound_area", "registry",
        "agree_ccc", v(x="nurse1", y="nurse2"), {},
        steps("Agreement workspace > Lin's concordance correlation.", "X: nurse1; Y: nurse2.",
              "Run; CCC penalises the location shift that Pearson's r ignores."),
        "CCC = Pearson r x bias-correction factor; Pearson r is shown separately as association, not agreement.")
    add("ex.A09m", "method.A09", "Standard error of measurement and minimal detectable change", "ds.wound_area",
        "registry", "agree_sem", v(scores=N3), {"source": "residual", "mdc_conf": 0.95, "mdc_label": "MDC95"},
        steps("Agreement workspace > SEM and MDC.", "Scores: nurse1..nurse3 as repeated measurements; SEM from the "
              "residual (sqrt MSE).", "Run; the MDC is a measurement-error threshold, not a clinically important "
              "change."),
        "SEM = sqrt(MSE) of the wounds x nurses ANOVA; MDC95 = 1.96 sqrt(2) SEM.")
    for k, c in CHECKS.items():
        if k in checks:
            raise ValueError(f"duplicate example checks {k}")
        checks[k] = c
    tolerance.update(TOLERANCE)
