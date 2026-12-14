"""Teaching library schema (T02 / T09): the structure every shipped lesson, glossary entry, exercise, reference and
overlay must satisfy. Validation is explicit Python (no third-party schema package) and returns every problem found,
so the shipped-library test lists all defects at once. The loader refuses a library with any problem (fail closed:
an invalid or unreviewed lesson is never shown).

Lesson text is "Markdown-lite": paragraphs separated by blank lines, lines starting "- " are bullets, `code` spans,
**bold**. Formulas are written in plain Unicode text. Numbers that a lesson states come from a ``numeric_example``
whose values are checked against native R by the tests (tests/test_v150_teach_numeric.py); text refers to them as
``{{name}}`` placeholders, filled through ``core.numfmt`` -- a lesson never types a computed number by hand.
"""
from __future__ import annotations

import re
from typing import Any

SCHEMA = "sx-teaching-library/2"
LEVELS = ("beginner", "intermediate", "advanced", "mathematical")
LEVEL_LABELS = {"beginner": "Beginner", "intermediate": "Intermediate (recommended)", "advanced": "Advanced",
                "mathematical": "Mathematical"}
DEFAULT_LEVEL = "intermediate"
KINDS = ("method", "power", "crosscutting", "mi", "concept", "unsupported")
STATUSES = ("supported", "generic", "conditional", "unsupported")
STYLES = ("apa7", "clinical", "general")
STYLE_LABELS = {"apa7": "APA 7", "clinical": "Clinical / biomedical", "general": "General scientific"}
OBJECTIVES = ("compare_means", "compare_distributions", "compare_proportions", "association", "prediction",
              "explain_outcome", "agreement_reliability", "describe", "plan_study", "equivalence", "repeated_change",
              "missing_data", "model_selection", "validation", "visualise", "concepts")
VARIABLE_TYPES = ("continuous", "binary", "nominal", "ordinal", "count", "rankable", "time", "any")
DESIGNS = ("one_sample", "independent_groups", "paired", "repeated_measures", "clustered", "survey", "observational",
           "experimental", "longitudinal", "planning", "any")
EXERCISE_TYPES = ("concept_quiz", "identify_design", "interpret_ci", "interpret_coefficient", "simulation_prediction",
                  "read_formula", "spot_mistake", "worked_numeric")
SIM_IDS = tuple(f"SIM{i:02d}" for i in range(1, 12))
# v1.6.0: + simulations registered by the extension modules (hook SIM_IDS, plain data; docs/v1.6.0/EXTENDING.md)
from statexplore import extensions as _ext  # noqa: E402

SIM_IDS = tuple(_ext.extend_list("SIM_IDS", SIM_IDS))

ID_RE = re.compile(r"^[a-z]+\.[A-Za-z0-9_\-]+$")
SECTION_RE = re.compile(r"^[a-z][a-z0-9_]*$")
PLACEHOLDER_RE = re.compile(r"\{\{\s*([A-Za-z_][A-Za-z0-9_]*)\s*\}\}")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
REF_RE = re.compile(r"^[a-z0-9_]+$")
EXR_RE = re.compile(r"^exr\.[A-Za-z0-9_.\-]+$")
EX_RE = re.compile(r"^ex\.[A-Za-z0-9_.\-]+$")

# section ids every mathematical level must contain (spec 04 section 2: notation, estimand / null, formulas, numeric
# example; "algorithm" replaces "formulas" for iterative estimators without a closed form)
MATH_REQUIRED = ("notation", "estimand")
MATH_ONE_OF = ("formulas", "algorithm")
# phrases a lesson may never contain (spec 04: no universal effect-size adjectives, no proof-of-assumption claims,
# no nonsignificance-as-equivalence); checked case-insensitively on every text field
FORBIDDEN = (
    (re.compile(r"\bproves? (?:that )?(?:the )?(?:null|assumption|normality|equal variances|mcar|mar\b)", re.I),
     "claims that a test proves a null / an assumption"),
    (re.compile(r"\b(?:confirms?|verif(?:y|ies)) (?:that )?(?:the )?(?:data are|data is|residuals are) normal", re.I),
     "claims a test verifies normality"),
    (re.compile(r"\bp\s*(?:is|=)\s*the probability (?:that )?the null(?: hypothesis)? is true", re.I),
     "states p as the probability that the null is true (outside an explicit 'not')"),
)
NEGATION_WINDOW = re.compile(r"\b(?:not|never|no|cannot|does not|do not|isn't|is not|wrong|incorrect|mistake)\b", re.I)


def _text_fields(obj: Any, path: str = ""):
    if isinstance(obj, str):
        yield path, obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield from _text_fields(v, f"{path}.{k}" if path else str(k))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from _text_fields(v, f"{path}[{i}]")


def forbidden_phrases(obj: Any, where: str) -> list[str]:
    """Phrases spec 04 forbids. A phrase inside a sentence that negates it ('a test never proves the null') or inside a
    'mistakes' entry (the wrong wording, shown as wrong) is allowed."""
    out = []
    for path, text in _text_fields(obj):
        if ".mistakes" in f".{path}" or path.startswith("mistakes") or "not_to_write" in path or ".wrong" in path:
            continue
        for sent in re.split(r"(?<=[.;:!?])\s+", text):
            for rx, why in FORBIDDEN:
                if rx.search(sent) and not NEGATION_WINDOW.search(sent):
                    out.append(f"{where}: {path}: {why}: {sent[:120]!r}")
    return out


def _req(d: dict, key: str, typ, where: str, out: list[str], allow_empty: bool = False) -> Any:
    if key not in d:
        out.append(f"{where}: missing field {key!r}")
        return None
    v = d[key]
    if not isinstance(v, typ) or isinstance(v, bool) and typ is not bool:
        out.append(f"{where}: field {key!r} must be {getattr(typ, '__name__', typ)}, got {type(v).__name__}")
        return None
    if not allow_empty and isinstance(v, (str, list, dict)) and not v:
        out.append(f"{where}: field {key!r} is empty")
    return v


def _strs(v: Any, where: str, out: list[str], allow_empty: bool = True) -> list[str]:
    if not isinstance(v, list) or not all(isinstance(x, str) and x.strip() for x in v):
        out.append(f"{where}: must be a list of non-empty strings")
        return []
    if not allow_empty and not v:
        out.append(f"{where}: must not be empty")
    return v


LESSON_KEYS = {
    "id", "version", "kind", "status", "title", "summary", "matrix_ids", "rev1_card", "rev2_topic", "routes",
    "options", "synonyms", "browse", "facts", "levels", "numeric_example", "assumptions", "alternatives", "mistakes",
    "limitations", "inputs", "outputs", "code", "examples", "simulations", "exercises", "reporting", "valid_cases",
    "invalid_cases", "tests", "references", "reviewed", "notes",
}


def validate_numeric_example(ne: Any, where: str, out: list[str]) -> set[str]:
    """``{"data": "...", "r_check": "R code ending in a named numeric vector", "values": {name: number},
    "text": "... {{name}} ..."}``. Returns the value names."""
    if not isinstance(ne, dict):
        out.append(f"{where}: numeric_example must be an object")
        return set()
    for k in ("data", "r_check", "text"):
        _req(ne, k, str, where, out)
    vals = _req(ne, "values", dict, where, out) or {}
    for k, v in vals.items():
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", k):
            out.append(f"{where}: value name {k!r} is not an identifier")
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            out.append(f"{where}: value {k!r} must be a number")
    extra = set(ne) - {"data", "r_check", "values", "text", "kinds"}
    if extra:
        out.append(f"{where}: unknown numeric_example fields {sorted(extra)}")
    kinds = ne.get("kinds", {})
    if not isinstance(kinds, dict):
        out.append(f"{where}: kinds must map value names to numfmt kinds")
    used = set(PLACEHOLDER_RE.findall(ne.get("text", "") or ""))
    missing = used - set(vals)
    if missing:
        out.append(f"{where}: placeholders without a value {sorted(missing)}")
    return set(vals)


def validate_lesson(les: Any, *, routes: set[str] | None = None, refs: set[str] | None = None,
                    lessons: set[str] | None = None, examples: set[str] | None = None,
                    exercises: set[str] | None = None, cards: set[str] | None = None) -> list[str]:
    """All problems of one lesson (empty list = valid). Cross-reference sets are checked when given."""
    out: list[str] = []
    if not isinstance(les, dict):
        return ["lesson is not an object"]
    lid = les.get("id", "?")
    w = f"lesson {lid}"
    unknown = set(les) - LESSON_KEYS
    if unknown:
        out.append(f"{w}: unknown fields {sorted(unknown)}")
    if not isinstance(lid, str) or not ID_RE.match(lid):
        out.append(f"{w}: id must match {ID_RE.pattern}")
    v = _req(les, "version", int, w, out)
    if isinstance(v, int) and v < 1:
        out.append(f"{w}: version must be >= 1")
    kind = _req(les, "kind", str, w, out)
    if kind and kind not in KINDS:
        out.append(f"{w}: kind {kind!r} not in {KINDS}")
    if kind and isinstance(lid, str) and not lid.startswith(kind + "."):
        out.append(f"{w}: id must start with its kind ('{kind}.')")
    status = _req(les, "status", str, w, out)
    if status and status not in STATUSES:
        out.append(f"{w}: status {status!r} not in {STATUSES}")
    for k in ("title", "summary", "reviewed"):
        _req(les, k, str, w, out)
    if isinstance(les.get("reviewed"), str) and not DATE_RE.match(les["reviewed"]):
        out.append(f"{w}: reviewed must be YYYY-MM-DD")
    _strs(les.get("matrix_ids", []), f"{w}.matrix_ids", out)
    card = les.get("rev1_card")
    if card is not None and (not isinstance(card, str) or (cards is not None and card not in cards)):
        out.append(f"{w}: rev1_card {card!r} is not a rev1 card id")
    rt = les.get("rev2_topic")
    if rt is not None and not (isinstance(rt, str) and re.fullmatch(r"T\d\d", rt)):
        out.append(f"{w}: rev2_topic must be a T## id or null")
    rlist = _strs(les.get("routes", []), f"{w}.routes", out)
    if routes is not None:
        bad = [r for r in rlist if r not in routes]
        if bad:
            out.append(f"{w}: routes not in the production enumeration: {bad}")
    if status in ("supported", "conditional") and kind in ("method", "power", "mi") and not rlist:
        out.append(f"{w}: a {status} {kind} lesson must map at least one production route")
    if status == "unsupported" and rlist:
        out.append(f"{w}: an unsupported lesson must not claim production routes")
    opts = les.get("options", {})
    if not isinstance(opts, dict):
        out.append(f"{w}: options must map route ids to explanations")
    else:
        for r, txt in opts.items():
            if not isinstance(txt, str) or not txt.strip():
                out.append(f"{w}: options[{r!r}] must be a non-empty explanation")
            if r not in rlist:
                out.append(f"{w}: options[{r!r}] explains a route the lesson does not claim")
        for r in rlist:
            if "?" in r and r not in opts:
                out.append(f"{w}: option route {r!r} has no explanation in 'options'")
    _strs(les.get("synonyms", []), f"{w}.synonyms", out)
    br = _req(les, "browse", dict, w, out) or {}
    for k, vocab in (("objective", OBJECTIVES), ("variables", VARIABLE_TYPES), ("design", DESIGNS)):
        vals = _strs(br.get(k, []), f"{w}.browse.{k}", out, allow_empty=False)
        bad = [x for x in vals if x not in vocab]
        if bad:
            out.append(f"{w}: browse.{k} values {bad} not in vocabulary")
    if not isinstance(br.get("family"), str) or not br.get("family"):
        out.append(f"{w}: browse.family must be a non-empty string")
    facts = _req(les, "facts", dict, w, out) or {}
    for k in ("estimand", "null", "statistic", "interval"):
        if not isinstance(facts.get(k), str) or not facts.get(k).strip():
            out.append(f"{w}: facts.{k} must be a non-empty string ('not applicable: <why>' when it does not apply)")
    lv = _req(les, "levels", dict, w, out) or {}
    if set(lv) != set(LEVELS):
        out.append(f"{w}: levels must be exactly {LEVELS}")
    names = set()
    if "numeric_example" in les and les["numeric_example"] is not None:
        names = validate_numeric_example(les["numeric_example"], f"{w}.numeric_example", out)
    for level in LEVELS:
        secs = lv.get(level)
        if not isinstance(secs, list) or not secs:
            out.append(f"{w}: level {level!r} must be a non-empty list of sections")
            continue
        ids = []
        for i, s in enumerate(secs):
            sw = f"{w}.levels.{level}[{i}]"
            if not isinstance(s, dict) or set(s) - {"id", "heading", "text", "detail"}:
                out.append(f"{sw}: section must have id / heading / text (and optional detail)")
                continue
            sid = _req(s, "id", str, sw, out)
            _req(s, "heading", str, sw, out)
            txt = _req(s, "text", str, sw, out)
            if sid and not SECTION_RE.match(sid):
                out.append(f"{sw}: section id {sid!r} invalid")
            ids.append(sid)
            for t in (txt or "", s.get("detail") or ""):
                ph = set(PLACEHOLDER_RE.findall(t))
                if ph - names:
                    out.append(f"{sw}: placeholders {sorted(ph - names)} have no numeric_example value")
        if len(set(ids)) != len(ids):
            out.append(f"{w}: duplicate section ids in level {level}")
        if level == "mathematical" and status != "unsupported" and kind in ("method", "power", "mi"):
            missing = [x for x in MATH_REQUIRED if x not in ids]
            if missing:
                out.append(f"{w}: mathematical level lacks sections {missing}")
            if not any(x in ids for x in MATH_ONE_OF):
                out.append(f"{w}: mathematical level needs a 'formulas' or 'algorithm' section")
            if kind in ("method", "power") and status == "supported" and not les.get("numeric_example"):
                out.append(f"{w}: a supported method lesson needs a numeric_example (R-checked)")
    for k in ("assumptions", "limitations", "inputs", "outputs", "valid_cases", "invalid_cases", "tests"):
        _strs(les.get(k, []), f"{w}.{k}", out)
    if kind in ("method", "power", "mi") and status != "unsupported":
        for k in ("assumptions", "limitations", "valid_cases", "invalid_cases"):
            if not les.get(k):
                out.append(f"{w}: {k} must not be empty for a {kind} lesson")
    alts = les.get("alternatives", [])
    if not isinstance(alts, list):
        out.append(f"{w}: alternatives must be a list")
    else:
        for i, a in enumerate(alts):
            if not isinstance(a, dict) or not isinstance(a.get("lesson"), str) or not isinstance(a.get("when"), str):
                out.append(f"{w}.alternatives[{i}]: needs lesson and when")
            elif lessons is not None and a["lesson"] not in lessons:
                out.append(f"{w}.alternatives[{i}]: unknown lesson {a['lesson']!r}")
    mist = les.get("mistakes", [])
    if not isinstance(mist, list) or (kind in ("method", "power", "mi") and status != "unsupported" and not mist):
        out.append(f"{w}: mistakes must be a non-empty list for a {kind} lesson")
    for i, m in enumerate(mist if isinstance(mist, list) else []):
        if not isinstance(m, dict) or not all(isinstance(m.get(k), str) and m.get(k) for k in ("wrong", "right")):
            out.append(f"{w}.mistakes[{i}]: needs 'wrong' and 'right'")
    code = les.get("code")
    if not isinstance(code, dict) or "method_id" not in code:
        out.append(f"{w}: code must be an object with method_id (string or null)")
    elif code["method_id"] is not None and not isinstance(code["method_id"], str):
        out.append(f"{w}: code.method_id must be a string or null")
    for k, rx, known in (("examples", EX_RE, examples), ("exercises", EXR_RE, exercises)):
        vals = _strs(les.get(k, []), f"{w}.{k}", out)
        bad = [x for x in vals if not rx.match(x)]
        if bad:
            out.append(f"{w}: {k} ids {bad} malformed")
        if known is not None:
            unk = [x for x in vals if x not in known]
            if unk:
                out.append(f"{w}: unknown {k} {unk}")
    sims = _strs(les.get("simulations", []), f"{w}.simulations", out)
    if [s for s in sims if s not in SIM_IDS]:
        out.append(f"{w}: unknown simulations {[s for s in sims if s not in SIM_IDS]}")
    rep = les.get("reporting")
    if not isinstance(rep, dict):
        out.append(f"{w}: reporting must be an object")
    else:
        unknown_r = set(rep) - {"what_to_report", "examples", "not_to_write", "table"}
        if unknown_r:
            out.append(f"{w}: reporting has unknown fields {sorted(unknown_r)}")
        _strs(rep.get("what_to_report", []), f"{w}.reporting.what_to_report", out)
        _strs(rep.get("not_to_write", []), f"{w}.reporting.not_to_write", out)
        ex = rep.get("examples", {})
        if not isinstance(ex, dict):
            out.append(f"{w}: reporting.examples must map styles to text")
        else:
            if ex and set(ex) != set(STYLES):
                out.append(f"{w}: reporting.examples must give all styles {STYLES} (same facts in each)")
            phs = []
            for st, t in ex.items():
                if not isinstance(t, str) or not t.strip():
                    out.append(f"{w}: reporting.examples.{st} must be text")
                    continue
                ph = set(PLACEHOLDER_RE.findall(t))
                phs.append(ph)
                if ph - names:
                    out.append(f"{w}: reporting.examples.{st} placeholders {sorted(ph - names)} lack values")
            if phs and any(p != phs[0] for p in phs):
                out.append(f"{w}: reporting styles must state the same facts (same placeholders in every style)")
        if kind in ("method", "power", "mi") and status == "supported" and not ex:
            out.append(f"{w}: a supported {kind} lesson needs reporting examples in every style")
    rl = _strs(les.get("references", []), f"{w}.references", out)
    if refs is not None:
        unk = [r for r in rl if r not in refs]
        if unk:
            out.append(f"{w}: unknown references {unk}")
    if kind in ("method", "power", "mi", "concept") and not rl:
        out.append(f"{w}: at least one reference is required")
    out += forbidden_phrases({k: v for k, v in les.items() if k not in ("mistakes",)}, w)
    return out


def validate_reference(rid: str, ref: Any) -> list[str]:
    w = f"reference {rid}"
    out: list[str] = []
    if not REF_RE.match(rid):
        out.append(f"{w}: id must be lowercase [a-z0-9_]")
    if not isinstance(ref, dict):
        return out + [f"{w}: must be an object"]
    if not isinstance(ref.get("citation"), str) or len(ref["citation"]) < 10:
        out.append(f"{w}: citation text required")
    if ref.get("kind") not in ("primary", "textbook", "guideline", "software", "internal"):
        out.append(f"{w}: kind must be primary / textbook / guideline / software / internal")
    if set(ref) - {"citation", "kind", "doi", "url", "note"}:
        out.append(f"{w}: unknown fields {sorted(set(ref) - {'citation', 'kind', 'doi', 'url', 'note'})}")
    return out


def validate_glossary_entry(e: Any, lessons: set[str] | None = None) -> list[str]:
    out: list[str] = []
    if not isinstance(e, dict):
        return ["glossary entry is not an object"]
    w = f"glossary {e.get('term', '?')}"
    for k in ("term", "definition"):
        _req(e, k, str, w, out)
    _strs(e.get("synonyms", []), f"{w}.synonyms", out)
    see = _strs(e.get("see", []), f"{w}.see", out)
    if lessons is not None and [s for s in see if s not in lessons]:
        out.append(f"{w}: unknown lessons {[s for s in see if s not in lessons]}")
    if set(e) - {"term", "definition", "synonyms", "see"}:
        out.append(f"{w}: unknown fields")
    out += forbidden_phrases(e, w)
    return out


def validate_formula_entry(e: Any) -> list[str]:
    out: list[str] = []
    if not isinstance(e, dict):
        return ["formula entry is not an object"]
    w = f"formula {e.get('operator', '?')}"
    for k in ("operator", "meaning", "example", "expands_to"):
        _req(e, k, str, w, out)
    _strs(e.get("notes", []), f"{w}.notes", out)
    if set(e) - {"operator", "meaning", "example", "expands_to", "notes", "contrast"}:
        out.append(f"{w}: unknown fields")
    return out


def validate_exercise(e: Any, lessons: set[str] | None = None) -> list[str]:
    """Exercise kinds: "choice" (options + correct index list) or "numeric" (answer + tolerance, R-checked)."""
    out: list[str] = []
    if not isinstance(e, dict):
        return ["exercise is not an object"]
    eid = e.get("id", "?")
    w = f"exercise {eid}"
    if not isinstance(eid, str) or not EXR_RE.match(eid):
        out.append(f"{w}: id must match {EXR_RE.pattern}")
    t = _req(e, "type", str, w, out)
    if t and t not in EXERCISE_TYPES:
        out.append(f"{w}: type {t!r} not in {EXERCISE_TYPES}")
    for k in ("prompt", "rationale", "objective"):
        _req(e, k, str, w, out)
    ls = _strs(e.get("lessons", []), f"{w}.lessons", out, allow_empty=False)
    if lessons is not None and [x for x in ls if x not in lessons]:
        out.append(f"{w}: unknown lessons {[x for x in ls if x not in lessons]}")
    mode = _req(e, "mode", str, w, out)
    if mode == "choice":
        opts = _strs(e.get("options", []), f"{w}.options", out, allow_empty=False)
        corr = e.get("correct")
        if not isinstance(corr, list) or not corr or not all(isinstance(i, int) and not isinstance(i, bool)
                                                             and 0 <= i < len(opts) for i in corr):
            out.append(f"{w}: correct must be a non-empty list of option indices")
        fb = e.get("feedback", [])
        if not isinstance(fb, list) or len(fb) != len(opts) or not all(isinstance(x, str) and x for x in fb):
            out.append(f"{w}: feedback must give one explanation per option")
    elif mode == "numeric":
        ans = e.get("answer")
        if isinstance(ans, bool) or not isinstance(ans, (int, float)):
            out.append(f"{w}: numeric answer required")
        tol = e.get("tolerance")
        if isinstance(tol, bool) or not isinstance(tol, (int, float)) or tol < 0:
            out.append(f"{w}: tolerance must be a number >= 0 (absolute, in the answer's units)")
        if not isinstance(e.get("r_check"), str) or not e.get("r_check"):
            out.append(f"{w}: numeric exercises need r_check (native R reproduces the answer)")
    else:
        out.append(f"{w}: mode must be 'choice' or 'numeric'")
    allowed = {"id", "type", "prompt", "rationale", "objective", "lessons", "mode", "options", "correct", "feedback",
               "answer", "tolerance", "r_check", "hint", "data"}
    if set(e) - allowed:
        out.append(f"{w}: unknown fields {sorted(set(e) - allowed)}")
    out += forbidden_phrases({k: v for k, v in e.items() if k not in ("options", "feedback")}, w)
    return out


def validate_overlay(o: Any, cards: dict[str, dict[str, str]]) -> list[str]:
    """A versioned correction of rev1 card text: the rev1 text is kept (immutable) and shown with the correction."""
    out: list[str] = []
    if not isinstance(o, dict):
        return ["overlay entry is not an object"]
    w = f"overlay {o.get('id', '?')}"
    for k in ("id", "card", "field", "rev1_text", "corrected", "reason", "version", "reviewed"):
        if k not in o:
            out.append(f"{w}: missing {k}")
    c = cards.get(o.get("card"))
    if c is None:
        out.append(f"{w}: unknown rev1 card {o.get('card')!r}")
    elif o.get("field") not in c:
        out.append(f"{w}: card {o.get('card')} has no field {o.get('field')!r}")
    elif c[o["field"]] != o.get("rev1_text"):
        out.append(f"{w}: rev1_text does not equal the shipped rev1 card text (the overlay must quote it exactly)")
    return out
