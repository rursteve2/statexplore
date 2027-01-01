"""Teaching explanations for Studio plots (D-15, teaching integration).

Fixed, reviewed text per plot kind (what it shows, how to read it, what it does NOT show, pitfalls) plus the payload's
own facts (scale, interval definition, n, display cap, notes). Nothing is inferred from the data's appearance: no
causal language, no "significant" verdicts from a picture.
"""
from __future__ import annotations

from html import escape

from .payload import Payload

TEXT: dict[str, dict[str, str]] = {
    "raw_scatter": {
        "shows": "Each point is one row: its value of the x variable (horizontal) and of the y variable (vertical).",
        "read": "Look for the overall direction (up / down), the shape (straight or curved), the spread around any "
                "trend, clusters, and unusual points far from the rest.",
        "not": "A scatter plot shows an unadjusted association between two variables. It does not show cause and "
               "effect, and it does not account for any other variable. With a group colour, each colour is a "
               "separate subset, not a model.",
        "pitfalls": "Many overlapping points hide density (lower the opacity). A trend line drawn here is a NEW "
                    "descriptive fit of y on x only; it is not the result of any analysis you ran.",
    },
    "raw_histogram": {
        "shows": "How the values of one numeric variable are distributed: each bar counts the rows whose value falls "
                 "in that bin.",
        "read": "Look at the centre, the spread, skewness (a long tail on one side), several peaks, gaps and "
                "outlying values.",
        "not": "The shape depends on the number of bins. A histogram is not a test of normality.",
        "pitfalls": "Try a few bin counts before reading much into small bumps; compare groups on the same bins "
                    "(panels share bins here).",
    },
    "raw_box": {
        "shows": "For each category: the median (thick line), the middle half of the values (the box, from the first "
                 "to the third quartile), and whiskers to the most extreme values within 1.5 × the box length.",
        "read": "Compare medians and spreads across categories; points beyond the whiskers are unusual relative to "
                "their group.",
        "not": "A box plot hides how many rows each group has and whether a distribution has two peaks; show the raw "
               "points to see both. Points beyond the whiskers are not automatically errors.",
        "pitfalls": "Quartiles use R's default definition (type 7), so they can differ slightly from other software.",
    },
    "raw_means": {
        "shows": "The mean of the numeric variable in each category, with a confidence interval for each mean "
                 "computed from that group alone.",
        "read": "The interval shows how precisely each group mean is estimated from these data.",
        "not": "Overlapping or non-overlapping intervals are NOT a test of the difference between groups: two means "
               "can differ significantly even when their intervals overlap. Use an analysis (t test, ANOVA) for a "
               "comparison.",
        "pitfalls": "Means are sensitive to outliers and skew; look at the raw points too.",
    },
    "raw_bar": {
        "shows": "The number of rows in each category (and in each group, side by side).",
        "read": "Compare the sizes of the categories; with groups, compare the pattern within each category.",
        "not": "Counts are not proportions: groups of different sizes need a proportion or a test of association to "
               "be compared.",
        "pitfalls": "Rows with a missing value on a plotted variable are not counted (see the notes).",
    },
    "fitted_points_ci": {
        "shows": "The group means of the analysis, each with its own interval, and the raw observations.",
        "read": "The interval of each mean is descriptive; the test of the difference is in the next panel.",
        "not": "The per-group intervals are not the test's interval for the difference.",
        "pitfalls": "Overlap of the group intervals does not decide significance.",
    },
    "fitted_estimate_ci": {
        "shows": "The estimate the test is about (a mean, or a difference) with the test's own confidence interval, "
                 "and the null value as a dashed line.",
        "read": "If the interval excludes the null line, the test at the matching level rejects the null "
                "(for a two-sided interval).",
        "not": "The interval is about the population value, not about individual observations.",
        "pitfalls": "A one-sided interval has one infinite bound, drawn open.",
    },
    "fitted_strip": {
        "shows": "The individual values (or paired differences) that the test used, with the reference value.",
        "read": "See how the values sit around the reference value and whether a few values dominate.",
        "not": "This is raw data; the estimate and its interval are in the estimate panel.",
        "pitfalls": "Horizontal jitter is for display only.",
    },
    "fitted_pairs": {
        "shows": "Each line joins the two measurements of one pair (first and second).",
        "read": "Mostly rising lines mean the second value tends to be larger; crossing lines show that the change "
                "differs between pairs.",
        "not": "The paired test is about the mean of the differences, not about the two group means.",
        "pitfalls": "Many pairs overlap; the strip of differences is easier to read for large n.",
    },
    "fitted_scatter": {
        "shows": "Diagnostic scatter of the fitted model: observed vs fitted values (with the y = x line) or "
                 "residuals vs fitted values (with the zero line).",
        "read": "Observed vs fitted: points close to the line mean good fit. Residuals: look for curvature (a "
                "missed nonlinear effect) and a funnel shape (unequal variance).",
        "not": "A good-looking plot does not prove the assumptions; a bad one is a reason to check them.",
        "pitfalls": "For counts and binary outcomes residual plots show bands; that is expected.",
    },
    "fitted_line_band": {
        "shows": "The model's fitted mean across the range of one predictor, with the confidence band of that "
                 "fitted mean, with any other predictors held at the stated values.",
        "read": "The band shows the uncertainty of the AVERAGE outcome at each x, from the fitted model.",
        "not": "It is not a prediction interval: individual observations scatter much more widely. Holding other "
               "predictors fixed is a model-based 'what if', not a causal effect.",
        "pitfalls": "Outside the observed range of x the line is an extrapolation. On a non-identity link the band is "
                    "computed on the link scale and transformed, so it can be asymmetric.",
    },
    "fitted_forest": {
        "shows": "Each coefficient of the model (or its ratio form) with its confidence interval, and the no-effect "
                 "line (0, or 1 for ratios).",
        "read": "An interval that does not cross the no-effect line corresponds to a test rejecting no effect at the "
                "matching level. Each coefficient is adjusted for the other terms in the model.",
        "not": "Coefficients on different units are not comparable in size. With interactions, a main-effect "
               "coefficient is the effect at the reference level of the other variable.",
        "pitfalls": "Ratios are drawn on a log axis so that 0.5 and 2 are equally far from 1.",
    },
    "fitted_interaction": {
        "shows": "Cell means of the outcome for each combination of the factors, with their intervals; lines join the "
                 "means of each series.",
        "read": "Parallel lines suggest no interaction; lines that diverge or cross suggest that the effect of one "
                "factor depends on the other. The ANOVA table tests this.",
        "not": "Lines between categories do not imply a continuous change between them.",
        "pitfalls": "Small cells give wide intervals; empty cells are left out.",
    },
    "fitted_trajectories": {
        "shows": "The model's predicted mean over time (lines) with its interval (band), and the observed "
                 "trajectories of participants in grey.",
        "read": "Compare the predicted average change with how much individuals vary around it.",
        "not": "For mixed models the line is the population-level prediction with random effects set to zero; for a "
               "logit link that is a conditional, not a population-averaged, probability. GEE lines are marginal "
               "(population-average) predictions.",
        "pitfalls": "Text time levels are ordered as the data defines them (alphabetical unless you set an order).",
    },
}


TEXT["table_estimates"] = {
    "shows": "The design-based estimates of a survey analysis (means, proportions or coefficients), each with the "
             "interval reported in its table.",
    "read": "Each interval reflects the survey design (weights, strata, clusters), not simple random sampling.",
    "not": "Estimates describe the population the weights represent; non-overlapping intervals are not a test.",
    "pitfalls": "Odds ratios are drawn on a log axis so that 0.5 and 2 are equally far from 1.",
}
TEXT["table_bars"] = {
    "shows": "Weighted row percentages of a survey cross-tabulation: within each row category, the share of each "
             "column category.",
    "read": "Compare the pattern of the bars between row categories.",
    "not": "Weighted percentages are not counts of respondents; the design-adjusted test is in the result.",
    "pitfalls": "Small weighted shares can rest on very few respondents.",
}
TEXT["table_prediction"] = {
    "shows": "The model's predicted mean with its confidence interval (and, for a Gaussian model, the much wider "
             "prediction interval for one new observation), as stored in the result's Predictions table.",
    "read": "The confidence interval is about the AVERAGE outcome; the prediction interval is about one new person.",
    "not": "Other predictors are held at the values stated in the result; this is not a causal effect.",
    "pitfalls": "Outside the observed range of x the predictions are extrapolations.",
}
TEXT["table_folds"] = {
    "shows": "One validation metric in each test split of the cross-validation, with the mean over the splits.",
    "read": "The spread between splits shows how much the performance estimate depends on the particular split.",
    "not": "The splits are not independent samples; their spread is not a confidence interval.",
    "pitfalls": "Compare with the in-sample value in the summary table: the gap is the optimism.",
}
TEXT["table_holdout"] = {
    "shows": "One metric on the training rows and on the reserved holdout rows.",
    "read": "A holdout value much worse than the training value suggests overfitting.",
    "not": "A single holdout gives one noisy estimate, without an interval here.",
    "pitfalls": "Each extra look at the holdout makes it less of an independent test.",
}
TEXT["fitted_compare_lines"] = {
    "shows": "The fitted relationship of several stored models of the same response, predictor and rows, on the "
             "same grid and scale, each with its own interval band.",
    "read": "Where the lines differ, the models disagree about the average outcome at that x.",
    "not": "Overlapping bands are not a test of whether the models differ; each band uses its own model's "
           "covariance.",
    "pitfalls": "The models were fitted separately; their differences can reflect assumptions (family, link, "
                "covariance) rather than the data alone.",
}
TEXT["fitted_compare_estimates"] = {
    "shows": "The estimate of the same quantity (the same difference or mean of the same response on the same rows) "
             "from several stored analyses, each with its own interval.",
    "read": "The estimates agree when the analyses differ only in how they compute the interval (for example pooled "
            "or separate variances); compare the widths of the intervals.",
    "not": "Choosing the analysis with the narrowest interval or the smallest p-value is not a valid way to choose a "
           "method; the method should follow from the design and assumptions.",
    "pitfalls": "Each interval uses its own method, named in the notes.",
}
TEXT["fitted_compare_cells"] = {
    "shows": "The group means of the same factor and response on the same rows from several stored analyses, each "
             "with its own interval (for example a pooled-variance ANOVA and a Welch ANOVA).",
    "read": "The means agree; the intervals differ when the analyses use different variance assumptions.",
    "not": "Overlap of intervals is not a test, and the comparison does not choose a method.",
    "pitfalls": "Each interval uses its own method, named in the notes.",
}
TEXT["fitted_prediction_grid"] = {
    "shows": "Predictions of the stored model at the grid you chose: the predicted mean (line or points) with its "
             "confidence interval, at the stated values of the other predictors or averaged over the analysed rows.",
    "read": "Conditional predictions hold the other predictors at the stated values; averaged (standardized) "
            "predictions average the model's predictions over the analysed rows with the focal predictor set to each "
            "grid value.",
    "not": "These are confidence intervals of the MEAN, not prediction intervals for one new observation, and a "
           "model-based 'what if' is not a causal effect.",
    "pitfalls": "Grid values outside the observed range are extrapolations. On a non-identity link the average of "
                "predictions is not the prediction at the average.",
}
TEXT["fitted_group_means"] = {
    "shows": "The model-based mean of the outcome in each group of the single factor, each with its interval.",
    "read": "Compare the group means and how precisely each is estimated. The ANOVA table tests whether the means "
            "differ.",
    "not": "There is only one factor here, so there is no interaction and no second series. Points are not joined: "
           "the categories are not a continuous scale.",
    "pitfalls": "Small groups give wide intervals; overlap of the intervals does not decide significance.",
}


# v1.9.0: time to an event
TEXT["fitted_survival_curve"] = {
    "shows": "The estimated share of people without the event over time, one step line per group. Points mark times at which people were "
             "censored. The band shows the pointwise limits.",
    "read": "A steeper fall means that events come faster. The median is the time at which a line reaches 0.5.",
    "not": "It does not show the observed risk when another event can prevent the event, and it says nothing about the time after the "
           "line ends.",
    "pitfalls": "At the end of a line few people are left, so it is uncertain. The band does not cover the whole line at once.",
}
TEXT["fitted_incidence_curve"] = {
    "shows": "The estimated probability that this event has happened by each time, while the other event can come first.",
    "read": "Read the height at a time that was chosen in advance. Compare the drawing of the other event too.",
    "not": "A lower line does not show that the event has a lower rate. The other event may only come earlier.",
    "pitfalls": "At the end of a line few people are left, so it is uncertain.",
}
TEXT["fitted_hazard_ratios"] = {
    "shows": "The hazard ratio of every term with its interval, on a log axis. The line at 1 means no difference.",
    "read": "Above 1 the event has a higher rate among the people still at risk, below 1 a lower rate.",
    "not": "A hazard ratio is not a ratio of probabilities and no ratio of times.",
    "pitfalls": "Ratios of numeric predictors are per unit, so their size depends on the unit.",
}
TEXT["fitted_adjusted_survival"] = {
    "shows": "The survival that the Cox model predicts for named profiles. Only the first predictor varies.",
    "read": "Compare the lines at a chosen time. They show what the hazard ratio means as a probability.",
    "not": "The lines are not averages over the people in the data.",
    "pitfalls": "The lines rest on proportional hazards. Check this first.",
}


TEXT["fitted_subdistribution_ratios"] = {
    "shows": "The subdistribution hazard ratio of every term with its interval, on a log axis. The line at 1 means no difference.",
    "read": "Above 1 the cumulative incidence of the event is higher, below 1 it is lower.",
    "not": "The size is not a risk ratio, and it does not compare rates among the people still on observation.",
    "pitfalls": "Ratios of numeric predictors are per unit, so their size depends on the unit.",
}
TEXT["fitted_time_ratios"] = {
    "shows": "The time ratio of every term with its interval, on a log axis. The line at 1 means no difference.",
    "read": "Above 1 the event comes later, below 1 earlier. A ratio of 2 doubles every quantile of the time.",
    "not": "A time ratio is not a hazard ratio: for the same relation they point in opposite directions.",
    "pitfalls": "The ratio rests on the chosen distribution of the times.",
}
TEXT["fitted_predicted_incidence"] = {
    "shows": "The cumulative incidence that the Fine-Gray model predicts for named profiles. Only the first predictor varies.",
    "read": "Compare the lines at a chosen time. They show what the ratio means as a probability.",
    "not": "The lines are not averages over the people in the data, and no limits are calculated.",
    "pitfalls": "The lines assume a ratio that stays constant over time.",
}


# v1.9.0: counts and diagnostic accuracy
TEXT["fitted_count_distribution"] = {
    "shows": "The share of rows with each count, observed (bars) and as the model expects it (points).",
    "read": "Look at 0, at 1 and at the largest counts.",
    "not": "A good fit does not show why the zeros arise.",
    "pitfalls": "A model can hit the zeros and still miss the large counts.",
}
TEXT["fitted_count_ratios"] = {
    "shows": "The ratio of the count part for every term, on a log axis. The line at 1 means no difference.",
    "read": "Above 1 the mean of the count distribution is higher.",
    "not": "It is not the ratio of the overall means.",
    "pitfalls": "Ratios of numeric predictors are per unit, so their size depends on the unit.",
}
TEXT["fitted_zero_ratios"] = {
    "shows": "The odds ratio of an extra zero for every term, on a log axis.",
    "read": "Above 1 extra zeros are more likely, so events are less likely.",
    "not": "It does not say who is an extra zero.",
    "pitfalls": "The direction is opposite to that of a hurdle model.",
}
TEXT["fitted_any_ratios"] = {
    "shows": "The odds ratio of any event for every term, on a log axis.",
    "read": "Above 1 more people have at least one event.",
    "not": "It says nothing about how many events they have.",
    "pitfalls": "The direction is opposite to that of a zero-inflated model.",
}
TEXT["fitted_count_means"] = {
    "shows": "The overall mean count that the model predicts for named profiles, zeros included.",
    "read": "This is the overall result: both parts of the model together.",
    "not": "The points are not averages over the people in the data.",
    "pitfalls": "With an exposure the means belong to the stated unit of exposure.",
}
TEXT["fitted_accuracy_shares"] = {
    "shows": "Sensitivity, specificity and the other shares at the chosen cutoff, with Wilson limits.",
    "read": "Long lines mean few people. Read sensitivity and specificity first.",
    "not": "The predictive values hold only for a group in which the condition is as common as here.",
    "pitfalls": "A cutoff chosen in the same data looks better than it is.",
}
TEXT["fitted_roc_curve"] = {
    "shows": "Sensitivity against 1 minus specificity for every cutoff. The straight line from corner to corner is pure chance.",
    "read": "The closer a curve comes to the upper left corner, the better the score separates the groups.",
    "not": "It does not show which cutoff to use, or whether the score gives correct probabilities.",
    "pitfalls": "Two curves can cross: then one score is better only for some cutoffs.",
}
TEXT["fitted_auc"] = {
    "shows": "The area under each curve with its interval. The line at 0.5 means no better than chance.",
    "read": "Compare the numbers with their intervals; the table Comparison has the test.",
    "not": "It is not the share of people who are classified correctly.",
    "pitfalls": "For two scores of the same people, overlap of the intervals does not decide whether they differ.",
}


def tailored(p: Payload) -> dict[str, str]:
    """The reviewed text for THIS payload's actual layers (EXT-A4-13): sentences about series, panels, trend lines,
    raw points or grey trajectories are kept only when the plot draws them; a one-factor cell-means plot gets the
    group-means text (it has no interaction and no series)."""
    ids = {ly.id for ly in p.layers}
    series = bool(p.series_order)
    key = p.teaching_key
    if key == "fitted_interaction" and not series:
        key = "fitted_group_means"
    t = dict(TEXT.get(key, {}))
    if key == "raw_scatter":
        if not series:
            t["not"] = ("A scatter plot shows an unadjusted association between two variables. It does not show cause "
                        "and effect, and it does not account for any other variable.")
        if "trend" not in ids:
            t["pitfalls"] = "Many overlapping points hide density (lower the opacity)."
    elif key == "raw_histogram" and not (series or p.panels):
        t["pitfalls"] = "Try a few bin counts before reading much into small bumps."
    elif key == "raw_bar" and not series:
        t["shows"] = "The number of rows in each category."
        t["read"] = "Compare the sizes of the categories."
    elif key == "raw_means" and series:
        t["read"] += " Lines join the means of each series across the categories (display only)."
    elif key == "fitted_points_ci" and "raw" not in ids:
        t["shows"] = "The group means of the analysis, each with its own interval."
    elif key == "fitted_trajectories":
        if "observed" not in ids:
            t["shows"] = "The model's predicted mean over time (lines) with its interval (band)."
            t["read"] = "Follow the predicted average change over time and the width of its interval."
        if not series:
            t["shows"] += " There is one predicted trajectory (no grouping factor)."
    return t


def explain(p: Payload, engine: str = "") -> str:
    """HTML explanation for the Teaching tab."""
    t = tailored(p)
    parts = [f"<h3>{escape(p.title or 'Plot')}</h3>"]
    for key, head in (("shows", "What this plot shows"), ("read", "How to read it"),
                      ("not", "What it does not show"), ("pitfalls", "Watch out for")):
        if t.get(key):
            parts.append(f"<p><b>{head}.</b> {escape(t[key])}</p>")
    facts = [f"<li><b>Mode:</b> {'raw data (descriptive)' if p.mode == 'raw' else 'stored analysis result'}</li>"]
    if p.scale:
        facts.append(f"<li><b>Scale:</b> {escape(p.scale)}</li>")
    facts.append(f"<li><b>Interval:</b> {escape(p.interval)}</li>")
    if p.n_full() is not None:
        facts.append(f"<li><b>Points:</b> {p.n_plotted():,} drawn of {p.n_full():,}</li>")
    if engine == "flexplot":
        from .engines import FLEXPLOT_DRAWS

        facts.append("<li><b>Renderer:</b> flexplot draws the raw rows with its OWN summaries / fitted line; those "
                     "numbers are computed by flexplot, not by the Studio payload or by any analysis. Here it draws "
                     + escape(FLEXPLOT_DRAWS.get(p.plot_type, "its own summaries")) + ".</li>")
    for n in p.notes:
        facts.append(f"<li>{escape(n)}</li>")
    parts.append("<p><b>About this figure</b></p><ul>" + "".join(facts) + "</ul>")
    return "".join(parts)
