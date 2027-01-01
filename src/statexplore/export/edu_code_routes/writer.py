"""Assemble a concise educational R script: setup, data, fit, results, diagnostics, plots (contract 05 §1-2)."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .rsafe import Names, comment_text, r_number, r_str, rvec_str

# Package versions the educational code was tested with: the pinned StatExplore R library (r/packages.lock.json, plus
# sandwich from the same library and mice 3.20.0, the v1.5 addition). tests/test_v150_rcode_static.py checks this table
# against the lock file and the library's DESCRIPTION files.
TESTED = {
    "stats": "R 4.6.2", "graphics": "R 4.6.2", "utils": "R 4.6.2", "car": "3.1-5", "afex": "1.5-1", "emmeans": "2.0.4",
    "lmtest": "0.9-40", "sandwich": "3.1-3", "ordinal": "2026.7-26", "nnet": "7.3-21", "MASS": "7.3-66",
    "detectseparation": "0.4.0", "psych": "2.6.9", "ppcor": "1.1", "lme4": "2.1-0", "lmerTest": "3.2-1",
    "nlme": "3.1-171", "mmrm": "0.3.19", "geepack": "1.3.13", "survey": "4.5", "mclogit": "0.9.15", "mice": "3.20.0",
    "pbkrtest": "0.5.5", "boot": "1.3-32", "effectsize": "1.0.3",
    # v1.6.0 (integration ifix): packages of the v1.6.0 education-code routes; GLMMadaptive from the approved additions
    # library (r/packages_v160_additions.lock.json, OWN-160-05)
    "GPArotation": "2026.8-2", "mvtnorm": "1.4-2", "GLMMadaptive": "0.9-9",
    # v1.6.0 (prefreeze, OWN-160-10): exploratory plots draw with ggplot2 as the production plot does
    "ggplot2": "4.0.4",
    # v1.7.0 (workstream res): the SEM educational route (export/sem_edu.py) uses lavaan from the approved v1.7.0
    # additions library (r/packages_v170_additions.lock.json, OWN-170-05)
    "lavaan": "0.7-4",
    # v1.8.0: meta-analysis, from the approved v1.8.0 additions library (r/packages_v180_additions.lock.json, OWN-180-05)
    "metafor": "5.2-1",
    # v1.9.0: pscl from the approved v1.9.0 additions library (OWN-190-03); survival is a recommended package of the bundled R
    "pscl": "1.5.9",
    "survival": "3.8-12",
}
BASE = ("stats", "graphics", "utils", "grDevices", "methods", "base")
DATA_FILE = "analysis_data.csv"


@dataclass
class Script:
    title: str
    status: str
    route_id: str
    packages: list[str] = field(default_factory=list)
    sections: list[tuple[str, list[str]]] = field(default_factory=list)
    explanation: list[tuple[str, str]] = field(default_factory=list)
    head_notes: list[str] = field(default_factory=list)
    data_note: str = ""
    differences: str = ""
    meta: dict[str, Any] = field(default_factory=dict)

    def need(self, *pkgs: str) -> None:
        for p in pkgs:
            if p not in self.packages:
                self.packages.append(p)

    def add(self, section: str, *lines: str) -> None:
        for name, body in self.sections:
            if name == section:
                body.extend(lines)
                return
        self.sections.append((section, list(lines)))

    def explain(self, fragment: str, text: str) -> None:
        self.explanation.append((fragment, text))

    def package_pairs(self) -> tuple[tuple[str, str], ...]:
        return tuple((p, TESTED.get(p, "")) for p in self.packages if p not in BASE)

    def render(self) -> str:
        import textwrap

        L = [f"# {comment_text(self.title, 110)}"]
        for n in self.head_notes:
            L += [f"# {x}" for x in textwrap.wrap(comment_text(n, 600), 114)]
        L.append("# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.")
        ext = [p for p in self.packages if p not in BASE]
        L += ["", "# ---- Setup ----"]
        if ext:
            L.append("# Packages (tested versions): " + ", ".join(f"{p} {TESTED.get(p, '')}".strip() for p in ext))
            L.append("# Install once if needed (type it yourself in RStudio): install.packages(" + rvec_str(ext) + ")")
            L.append(f"for (pkg in {rvec_str(ext)}) if (!requireNamespace(pkg, quietly = TRUE))")
            L.append("  stop(\"Package '\", pkg, \"' is not installed. Install it once (see the comment above) and run "
                     "again.\", call. = FALSE)")
            L += [f"library({p})" for p in ext]
        else:
            L.append("# Base R only (package stats): no extra packages are needed.")
        for name, body in self.sections:
            if not body:
                continue
            L += ["", f"# ---- {name} ----", *body]
        return "\n".join(L).rstrip("\n") + "\n"


def data_block(s: Script, nm: Names, rv, columns: list[str], *, complete: list[str] | None, n_check: int | None,
               factors: list[str] | None = None, ordered: tuple[str, ...] = (), file: str = DATA_FILE,
               rows_note: str = "", numeric_codes: tuple[str, ...] = ()) -> None:
    """The explicit data precondition: read the prepared file (relative name), restore names / types / factor levels
    and reference categories exactly as recorded, apply the recorded missing-data policy and check the sample size.
    `rv` is the RecordView; `columns` the original variable names of the prepared file (in order)."""
    factors = [c for c in (factors if factors is not None else columns) if rv.var(c).categorical
               and c not in numeric_codes]
    cls = []
    for c in columns:
        v = rv.var(c)
        cls.append(f"{r_str(c)} = {r_str('character' if (v.categorical and c not in numeric_codes) else 'numeric')}")
    view = []
    view.append(f"source file {comment_text(rv.source_file or 'not recorded', 60)}")
    view.append("filters: " + ("; ".join(comment_text(f, 80) for f in rv.filters) if rv.filters else "none"))
    if rv.derived:
        view.append("derived: " + "; ".join(comment_text(d, 80) for d in rv.derived))
    if rv.holdout:
        view.append("holdout: training rows only")
    if rv.treatments:
        view.append("treatment: " + "; ".join(comment_text(t.get("description", ""), 80) for t in rv.treatments))
    L = [
        f"# your_data: the prepared analysis data of this result, {file} (StatExplore: 'Export prepared data',",
        "# written only with your consent). It holds the rows of the recorded analysis view, one column per variable",
        "# below, categories written as their labels. With your own copy, keep the same columns and coding.",
        "# Recorded view: " + " | ".join(view),
    ]
    if rows_note:
        L.append(f"# {rows_note}")
    L += [
        f"data_file <- {r_str(file)}   # relative path: keep the file next to this script (or set your working directory)",
        "if (!file.exists(data_file)) stop(\"Data file not found: \", data_file, \". Export the prepared data from \",",
        "  \"StatExplore (with your consent) next to this script, or point data_file to your own copy.\", call. = FALSE)",
        "your_data <- read.csv(data_file, check.names = FALSE, na.strings = \"\", fileEncoding = \"UTF-8\",",
        "  colClasses = c(" + ", ".join(cls) + "))",
        "stopifnot(all(" + rvec_str(columns) + " %in% names(your_data)))   # every analysis column is present",
    ]
    al = [(o, r) for o, r in nm.aliased if o in columns]
    if al:
        L += ["# Names that cannot be written literally in R code get a simple alias (original name -> R column):"]
        L += [f"#   {r_str(o)} -> {r}" for o, r in al]
        L.append(f"names(your_data)[match({rvec_str([o for o, _ in al])}, names(your_data))] <- "
                 f"{rvec_str([r for _, r in al])}")
    if factors:
        L.append("# Categories in the order StatExplore used (the first level is the reference category):")
        for c in factors:
            v = rv.var(c)
            extra = ", ordered = TRUE" if c in ordered else ""
            L.append(f"{nm.dollar('your_data', c)} <- factor({nm.dollar('your_data', c)}, "
                     f"levels = {rvec_str(v.levels)}{extra})")
    if complete:
        cols = rvec_str([nm.r[c] for c in complete])
        L += ["# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped",
              f"your_data <- droplevels(na.omit(your_data[, {cols}, drop = FALSE]))"]
    if n_check is not None:
        L.append(f"stopifnot(nrow(your_data) == {int(n_check)})   # the sample size of the StatExplore result")
    s.add("Data", *L)
    s.meta["data_columns"] = list(columns)
    s.meta["data_file"] = file
    s.meta["numeric_codes"] = list(numeric_codes)
    s.data_note = (f"Needs {file} (the prepared analysis data, exported only with your consent) or your own data frame "
                   f"with the same columns: {', '.join(columns)}. " + ("Rows: complete cases on the analysis variables"
                   f" ({n_check} expected)." if complete and n_check is not None else ""))
    s.explain("read.csv(...)", "Reads the prepared data with the column names and types exactly as analysed "
              "(check.names = FALSE keeps names such as 'score (pre)').")
    if factors:
        s.explain("factor(..., levels = ...)", "Restores the category order StatExplore used; the first level is "
                  "the reference category of every comparison and coefficient.")
    if complete:
        s.explain("na.omit(...)", "Listwise deletion on the analysis variables, as in StatExplore; stopifnot() "
                  "confirms the analysed sample size.")


def fmt(x: Any) -> str:
    return r_number(x)
