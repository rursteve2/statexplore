"""v1.9.0: worked examples of the count models (N01-N03) and of diagnostic accuracy (D01, D02R).

EXPECTED holds literals of tests/fixtures/v190/counts and accuracy (expected.json: numpy and scipy from the definitions, without R and
without StatExplore). tests/test_v190_counts_accuracy_teaching.py checks that they are equal."""
from __future__ import annotations

EXPECTED: dict[str, dict[str, float]] = {
    "ex.N01": {"b": -0.3794946359411097, "se": 0.15672792184716572, "p": 0.015462578836875877,
               "b_zero": 1.2999500820511816, "theta": 1.6669198773878342, "loglik": -524.4188663249008},
    "ex.N02": {"b": -0.2804816941805056, "se": 0.17645312271888736, "b_any": -0.83643689596208,
               "theta": 1.918990323209207, "loglik": -535.8986838217727},
    "ex.N03": {"b": -0.28038598336801684, "se": 0.17260419890620318, "p": 0.10428092465857637,
               "loglik": -272.72212694315044},
    "ex.D01": {"se": 0.609375, "se_low": 0.4869191788027247, "sp": 0.6612903225806451, "sp_high": 0.7386261368505977,
               "lr": 1.7991071428571428, "ppv10": 0.166597767672592},
    "ex.D02R": {"auc_short": 0.7326612903225805, "auc_long": 0.6263440860215054, "diff": 0.10631720430107516,
               "low": 0.03071099856925659, "high": 0.18192341003289375, "p": 0.005849599081561109},
}
CHECKS: dict[str, list[tuple]] = {
    "ex.N01": [("Count part", 1, "B", "b"), ("Count part", 1, "se", "se", "se"), ("Count part", 1, "p", "p", "p"), ("Extra-zero part", 2, "B", "b_zero"),
               ("Dispersion", 0, "theta", "theta"), ("Model fit", 0, "log_likelihood", "loglik")],
    "ex.N02": [("Count part", 1, "B", "b"), ("Count part", 1, "se", "se", "se"), ("Any-event part", 2, "B", "b_any"),
               ("Dispersion", 0, "theta", "theta"), ("Model fit", 0, "log_likelihood", "loglik")],
    "ex.N03": [("Count part", 1, "B", "b"), ("Count part", 1, "se", "se", "se"), ("Count part", 1, "p", "p", "p"), ("Model fit", 0, "log_likelihood", "loglik")],
    "ex.D01": [("Accuracy", 0, "estimate", "se"), ("Accuracy", 0, "ci_low", "se_low"), ("Accuracy", 1, "estimate", "sp"), ("Accuracy", 1, "ci_high", "sp_high"),
               ("Likelihood ratios", 0, "estimate", "lr", "ratio"), ("Predictive values at an assumed prevalence", 1, "positive_predictive_value", "ppv10")],
    "ex.D02R": [("Area under the curve", 0, "auc", "auc_short"), ("Area under the curve", 1, "auc", "auc_long"), ("Comparison", 0, "difference", "diff"),
                ("Comparison", 0, "ci_low", "low"), ("Comparison", 0, "ci_high", "high"), ("Comparison", 0, "p", "p", "p")],
}
TOLERANCE = {k: (1e-5, "iterative fit: the engine and the independent solution stop at their own limits") for k in ("ex.N01", "ex.N02", "ex.N03")}


def register(add, v, steps, checks: dict, tolerance: dict) -> None:
    base = {"dist": "nb2", "unit": 100.0}
    add("ex.N01", "method.N01", "Restraint initiations of nurses: training, strain and extra zeros", "ds.restraint_initiations", "registry", "cnt_zi",
        v(dependent="initiations", predictors=["training", "strain"], zero_predictors=["strain", "unit"], exposure="hours", id="nurse"), dict(base),
        steps("Analysis Builder > Counts with many or no zeros > Zero-inflated count model.",
              "Count: initiations; predictors: training, strain; predictors of an extra zero: strain, unit; exposure: hours.",
              "Distribution NB2; rates per 100 hours. Run.", "Read both parts, then Predicted means for the overall ratio, and Models compared."),
        "With training the rate is lower among nurses without an extra zero. Extra zeros are more likely on unit B. A count of 0 does not show that a "
        "nurse never uses restraint.")
    add("ex.N02", "method.N02", "Any initiation, and how many? The same nurses in a hurdle model", "ds.restraint_initiations", "registry", "cnt_hurdle",
        v(dependent="initiations", predictors=["training", "strain"], zero_predictors=["strain", "unit"], exposure="hours", id="nurse"), dict(base),
        steps("Analysis Builder > Counts with many or no zeros > Hurdle count model.", "Same variables as in ex.N01.",
              "Run. Compare the sign for unit B with ex.N01: here the part describes ANY event, there it describes extra zeros."),
        "On unit B fewer nurses have any initiation. The sign is opposite to that of the extra-zero part in ex.N01, because the two parts describe opposite things.")
    add("ex.N03", "method.N03", "A register that lists only nurses with at least one initiation", "ds.initiation_register", "registry", "cnt_trunc",
        v(dependent="initiations", predictors=["training", "strain", "unit"], exposure="hours", id="nurse"),
        {**base, "reason": "The register lists only nurses with at least one initiation."},
        steps("Analysis Builder > Counts with many or no zeros > Zero-truncated count model.", "Count: initiations; predictors: training, strain, unit; exposure: hours.",
              "Write down why a zero cannot occur. Run."),
        "Among nurses in the register, the ratio for training refers to the count distribution before the zeros were cut off. The register says nothing about nurses "
        "without an initiation.")
    ref = {"case": "Agitated", "noncase": "Not agitated"}
    add("ex.D01", "method.D01", "How accurate is the short agitation score at a cutoff of 12?", "ds.agitation_screening", "registry", "dx_table",
        v(reference="rating", score="short_score", id="person"), {**ref, "cutoff": "12", "prevalence": "1, 10, 35"},
        steps("Analysis Builder > Diagnostic accuracy > Diagnostic accuracy at one cutoff.", "Reference: rating; score: short_score; present: Agitated; absent: Not agitated.",
              "Cutoff 12, higher scores mean positive; assumed prevalences 1, 10, 35. Run.", "Look first at the people left out, then at sensitivity and specificity, then at the predictive values."),
        "At this cutoff the score misses a part of the agitated patients and gives false alarms. Where agitation is rare, most positive results are false. The score is no "
        "reason for a measure such as restraint.")
    add("ex.D02R", "method.D02R", "Short or long agitation score? Two ROC curves of the same patients", "ds.agitation_screening", "registry", "dx_roc",
        v(reference="rating", score="short_score", score2="long_score", id="person"), dict(ref),
        steps("Analysis Builder > Diagnostic accuracy > ROC curve and AUC.", "Reference: rating; score: short_score; second score: long_score.", "Run. Both curves use the patients who have both scores."),
        "In these simulated data the short score separates the patients better than the long one. The best cutoffs in the table were found in the same data and need new patients.")
    for k, c in CHECKS.items():
        if k in checks:
            raise ValueError(f"duplicate example checks {k}")
        checks[k] = c
    tolerance.update(TOLERANCE)
