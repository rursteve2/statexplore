"""Forest, leave-one-out, funnel and bubble plots of a meta-analysis (v1.8.0 package E), drawn ONLY from the
contract `sx-meta-result/1`.

No statistic is calculated here. The only derived numbers are positions: page coordinates, the sampling limits of the
funnel (center +- z SE) and the line and band of the bubble plot from the stored coefficients and their covariance.

Each function returns a `MetaPlot`: the exact plotted data (`data`), an equivalent text table (`table`), alt text (`alt`)
and the pages. A page is drawn when it is asked for, so 10,000 studies need no more memory than one page. Without a
usable result there are no pages and `reason` says why.

Ratios are placed on the log scale (the analysis scale of the contract) and labelled in ratio units.
Rendering follows viz/sem_diagram.py: matplotlib, SVG with real text, PDF with embedded TrueType fonts, PNG; the same
contract and options give the same bytes.
"""
from __future__ import annotations

import io
import math
import re
import statistics
import threading
import unicodedata
from dataclasses import dataclass, field, fields
from functools import lru_cache
from typing import Any, Callable

from ..core import numfmt
from ..core.schema import Table
from . import style as st

SCHEMA = "sx-meta-result/1"
FORMATS = ("svg", "pdf", "png")
FONT = "DejaVu Sans"
FALLBACK = ("Segoe UI", "Microsoft YaHei", "Malgun Gothic", "Yu Gothic", "Nirmala UI", "Segoe UI Symbol")
BODY, SMALL, TITLE, SUB, KICKER = 10.5, 9.5, 20.0, 11.0, 9.5
MARGIN = 0.6                                  # inches, as all layout numbers below
ROW_H, GAP = 0.34, 0.25
SQUARE_PT, SQUARE_MIN_PT = 15.0, 2.2          # side of the heaviest study's square; smallest side that prints
BUBBLE_PT = 30.0                              # diameter of the heaviest study's bubble
MARKERS = ("o", "s", "^", "D", "v", "P")      # subgroups in the funnel plot: shape, not color
NAMES = {"RR": "Risk ratio", "OR": "Odds ratio", "RD": "Risk difference", "MD": "Mean difference",
         "SMD": "Standardized mean difference (Hedges g)", "GEN": "Published effect"}
SHORT = {"RR": "RR", "OR": "OR", "RD": "RD", "MD": "MD", "SMD": "g", "GEN": "Estimate"}
MODEL_TEXT = {"random": "Random effects", "common": "Common effect", "mh": "Common effect, Mantel-Haenszel"}
TEST_TEXT = {"adhoc": "Modified Knapp-Hartung", "knha": "Plain Knapp-Hartung", "z": "Normal limits"}
FILTERED, FEW_FILTERED = "meta.row.filtered", 5   # rows removed by the project's filters: listed only if there are few
# Refusals of the POOLED result whose own text offers the studies without pooling (OWN-180-07; Mantel-Haenszel). The
# studies are then shown as description, with the reason and without a pooled value.
DESCRIPTIVE = ("meta.fit.too_many", "meta.mh.not_estimable")
COLORS = {"ink": "#152c44", "mark": "#00695d", "line": "#163f74", "grey": "#445a6c", "band": "#dfecec",
          "rule": "#b8c2cb"}
GREYS = {"ink": "#111111", "mark": "#444444", "line": "#111111", "grey": "#555555", "band": "#e6e6e6",
         "rule": "#bbbbbb"}
_LOCK = threading.RLock()


class PlotUnavailable(ValueError):
    """There is nothing to draw; the text is the reason."""


# ---- options ----------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class _Common:
    title: str = ""                               # default: the outcome of the question
    tag: str = ""                                 # e.g. "SYNTHETIC TEACHING EXAMPLE"
    stale_reasons: tuple[str, ...] = ()           # the page passes them; the figure then says that it is out of date
    arms: tuple[str, str] | None = None           # names of the first and second arm as analysed
    grayscale: bool = False
    xlim: tuple[float, float] | None = None       # zoom; None = automatic (reset)

    def __post_init__(self) -> None:
        if self.xlim is not None:
            a, b = (float(v) for v in self.xlim)
            if not (math.isfinite(a) and math.isfinite(b) and a < b):
                raise ValueError("xlim: two finite numbers, the lower one first")
            object.__setattr__(self, "xlim", (a, b))


@dataclass(frozen=True)
class LeaveOneOutOptions(_Common):
    """`xlim` is on the reported scale (ratio units for ratios). `weight`: weight of the omitted study in the full result."""
    sort: str = "entered"                         # entered | effect | weight | label
    descending: bool = False
    page_height: float = 11.0

    def __post_init__(self) -> None:
        super().__post_init__()
        if self.sort not in ("entered", "effect", "weight", "label"):
            raise ValueError(f"unknown order {self.sort!r}")
        if not 8 <= self.page_height <= 40:
            raise ValueError("page_height must be between 8 and 40 inches")


@dataclass(frozen=True)
class ForestOptions(LeaveOneOutOptions):
    """As above; `weight` is the weight in the pooled result."""
    group: bool | None = None                     # by subgroup; None = when the moderator is a subgroup
    group_prediction: bool = False                # also the prediction interval of each subgroup that has one
    show_excluded: bool = False                   # also list excluded and held rows with their reasons
    entered: bool = True                          # the columns with the entered numbers of both arms


@dataclass(frozen=True)
class FunnelOptions(_Common):
    """`xlim` is on the analysis scale."""
    center: str = "pooled"                        # pooled | null
    limits: float | None = 0.95                   # level of the sampling limits; None = no limits
    include_tau2: bool = False
    group: bool | None = None                     # markers by subgroup; None = when the moderator is a subgroup

    def __post_init__(self) -> None:
        super().__post_init__()
        if self.center not in ("pooled", "null"):
            raise ValueError(f"unknown center {self.center!r}")
        if self.limits is not None and not 0.5 <= self.limits < 1:
            raise ValueError("limits must be at least 0.5 and below 1")


@dataclass(frozen=True)
class BubbleOptions(_Common):
    """`xlim` is on the scale of the moderator."""
    band: bool = True


def _options(cls, given: Any):
    if given is None:
        return cls()
    if isinstance(given, cls):
        return given
    unknown = set(given) - {f.name for f in fields(cls)}
    if unknown:
        raise ValueError(f"unknown plot options {sorted(unknown)}")
    return cls(**{k: tuple(v) if isinstance(v, list) else v for k, v in dict(given).items()})


# ---- text: cleaning, measuring, wrapping ------------------------------------------------------------------------------

def _clean(s: Any) -> str:
    """One line without control characters or lone surrogates (both make an SVG file unreadable)."""
    t = "".join("\ufffd" if unicodedata.category(c) == "Cs" or c in "\ufffe\uffff" else
                " " if unicodedata.category(c) == "Cc" else c for c in str(s if s is not None else ""))
    return re.sub(r"\s+", " ", t).strip()


@lru_cache(maxsize=2)
def _font(bold: bool):
    from matplotlib import font_manager as fm
    from matplotlib.ft2font import FT2Font

    f = FT2Font(fm.findfont(fm.FontProperties(family=FONT, weight="bold" if bold else "normal")))
    f.set_size(100, 72)
    return f


@lru_cache(maxsize=20000)
def _advance(ch: str, bold: bool) -> float:
    """Advance width in em. A character the main font lacks comes from a fallback font: one em is enough for it."""
    from matplotlib.ft2font import LoadFlags

    with _LOCK:
        f = _font(bold)
        if not f.get_char_index(ord(ch)):
            return 0.0 if unicodedata.combining(ch) else 1.05
        return f.load_char(ord(ch), flags=LoadFlags.NO_HINTING).linearHoriAdvance / 65536 / 100


def text_width(s: str, size: float = BODY, bold: bool = False) -> float:
    """Width of one line in inches (2 % reserve for hinting)."""
    return 1.02 * size / 72 * sum(_advance(c, bold) for c in s)


def _families(texts: list[str]) -> list[str]:
    """The main font; plus the installed fallback fonts only if a text needs them, so normal files stay identical on
    every computer."""
    with _LOCK:
        f = _font(False)
        if all(ord(c) < 0x250 or f.get_char_index(ord(c)) for t in texts for c in t):
            return [FONT]
    from matplotlib import font_manager as fm

    have = {x.name for x in fm.fontManager.ttflist}
    return [FONT, *(x for x in FALLBACK if x in have)]


def wrap(s: str, width: float, size: float = BODY, bold: bool = False, lines: int = 6, keep_end: bool = False
         ) -> tuple[list[str], bool]:
    """Lines that fit into `width` inches, and whether text was cut. The ellipsis stands at the end, or with `keep_end` in
    the last line before the last words, because long study names often differ only there."""
    out, cur = [], ""
    for word in s.split(" "):
        trial = f"{cur} {word}" if cur else word
        if text_width(trial, size, bold) <= width:
            cur = trial
            continue
        if cur:
            out.append(cur)
        cur = word
        while text_width(cur, size, bold) > width and len(cur) > 1:          # one word longer than the line
            n, w = 0, 0.0
            while n < len(cur) - 1 and w + text_width(cur[n], size, bold) <= width:
                w += text_width(cur[n], size, bold)
                n += 1
            n = max(1, n)
            out.append(cur[:n])
            cur = cur[n:]
            if len(out) > lines:
                break
        if len(out) > lines:
            break
    out.append(cur)
    if len(out) <= lines:
        return out, False
    if keep_end:
        tail = s[-200:]
        while len(tail) > 1 and text_width("\u2026" + tail, size, bold) > width:
            tail = tail[1:]
        return [*out[:lines - 1], "\u2026" + tail.lstrip()], True
    last = out[lines - 1]
    while last and text_width(last + "\u2026", size, bold) > width:
        last = last[:-1]
    return [*out[:lines - 1], last.rstrip() + "\u2026"], True


def _lh(size: float) -> float:
    return 1.27 * size / 72


# ---- numbers ----------------------------------------------------------------------------------------------------------

def _ok(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _fixed(v: float, d: int) -> str:
    t = f"{v:.{d}f}"
    return t[1:] if t.startswith("-") and float(t) == 0 else t


def ratio_text(y: Any, shown: Any) -> str:
    """A ratio as text: 2 decimals, 2 significant digits below 0.1. `y` is the log ratio: with it a ratio that cannot be
    written as a number is named, never shown as 0 or infinity."""
    if not _ok(y):
        return numfmt.MISSING
    if not _ok(shown) or shown <= 0:
        return "too large" if y > 0 else "too small"
    if shown < 0.001 or shown >= 1e5:
        return f"{shown:.1e}"
    if shown < 0.0995:
        return f"{shown:.{1 - math.floor(math.log10(shown))}f}"
    return f"{shown:.2f}"


def _difference_decimals(c: dict[str, Any]) -> int:
    """2 decimals; more when a typical standard error would otherwise be lost in the rounding."""
    se = [x["se"] for x in c["studies"] if x["state"] == "included" and _ok(x.get("se")) and x["se"] > 0]
    return min(8, max(2, math.ceil(-math.log10(2 * statistics.median(se))))) if se else 2


def difference_text(v: Any, d: int) -> str:
    return numfmt.MISSING if not _ok(v) else f"{v:.2e}" if abs(v) >= 1e6 else _fixed(v, d)


def _value(v: Any) -> str:
    """An entered number (mean, SD, count, moderator) in short form."""
    if not _ok(v):
        return numfmt.MISSING
    a = abs(v)
    if a >= 1e8 or 0 < a < 1e-3:
        return f"{v:.2e}"
    if float(v).is_integer():
        return str(int(v))
    return _fixed(v, 2 if a >= 0.1 else 1 - math.floor(math.log10(a)))


def _percent(w: Any) -> str:
    if not _ok(w):
        return numfmt.MISSING
    return "<0.1%" if 0 < w < 0.0005 else f"{100 * w:.1f}%"


def _step(span: float, n: int) -> float:
    raw = span / n
    m = 10.0 ** math.floor(math.log10(raw))
    return next(k * m for k in (1, 2, 5, 10) if k * m >= raw * (1 - 1e-9))


def _linear(lo: float, hi: float, n: int) -> list[tuple[float, str]]:
    s = _step(hi - lo, n)
    d = max(0, -math.floor(math.log10(s) + 1e-9))
    out = []
    for i in range(math.ceil(lo / s - 1e-9), math.floor(hi / s + 1e-9) + 1):
        v = i * s
        out.append((v, f"{v:.6g}" if d > 6 or abs(v) >= 1e6 else _fixed(v, d)))
    return out


def _fits(t: list[tuple[float, str]], scale: float, size: float) -> bool:
    return len({x[1] for x in t}) == len(t) and all(
        (b[0] - a[0]) * scale > (text_width(a[1], size) + text_width(b[1], size)) / 2 + 0.12 for a, b in zip(t, t[1:]))


def ticks(lo: float, hi: float, ratio: bool, length: float, size: float = SMALL) -> list[tuple[float, str]]:
    """(position on the analysis scale, label) of an axis `length` inches long. Ratios: log spacing, ratio labels, and 1
    whenever it is in view."""
    scale = length / (hi - lo)
    if not ratio:
        for n in range(8, 0, -1):
            t = _linear(lo, hi, n)
            if t and _fits(t, scale, size):
                return t
        return []
    t10, sets = math.log(10), []

    def inside(y: float) -> bool:
        return lo - 1e-12 <= y <= hi + 1e-12

    if hi - lo < 4.2 and max(abs(lo), abs(hi)) < 4.2:
        sets.append([(k * math.log(2), f"{2.0 ** k:g}") for k in range(-6, 7) if inside(k * math.log(2))])
    e0, e1 = math.floor(lo / t10), math.ceil(hi / t10)
    if e1 - e0 <= 12 and max(abs(e0), abs(e1)) < 300:
        sets += [[(e * t10 + math.log(m), f"{m * 10.0 ** e:g}") for e in range(e0, e1 + 1) for m in steps
                  if inside(e * t10 + math.log(m))] for steps in ((1, 2, 5), (1, 3))]
    for k in (1, 2, 3, 5, 10, 20, 50, 100, 200, 500):
        if (e1 - e0) / k < 40:
            sets.append([(e * t10, f"{10.0 ** e:g}" if abs(e) <= 4 else f"1e{e:+d}")
                         for e in range(math.ceil(e0 / k) * k, e1 + 1, k) if inside(e * t10)])
    good = [t for t in sets if len(t) >= 2 and _fits(t, scale, size)]
    for t in good:
        if len(t) >= 3:
            return t
    if max(abs(lo), abs(hi)) < 600:                          # a narrow axis: even steps of the ratio
        for n in range(6, 0, -1):
            t = [(math.log(v), s) for v, s in _linear(math.exp(lo), math.exp(hi), n) if v > 0]
            if t and _fits(t, scale, size) and (not inside(0.0) or any(float(s) == 1 for _v, s in t)):
                return t
    return good[0] if good else [(0.0, "1")] if inside(0.0) else []


# ---- reading the contract ---------------------------------------------------------------------------------------------

def _refusal_text(r: dict[str, Any]) -> str:
    return _clean(r.get("reason", "")) + (f": {_clean(r['detail'])}" if r.get("detail") else "")


def _gate(c: Any) -> tuple[str, str]:
    """(state, reason): fitted | single | descriptive (studies without pooling), or "" with the reason for no plot."""
    if not isinstance(c, dict) or c.get("schema") != SCHEMA:
        return "", "This is not a meta-analysis result that this version can draw."
    state = c.get("state")
    if state in ("fitted", "single"):
        return state, ""
    r = c.get("refusal") or {}
    why = _refusal_text(r) or "The analysis was not run"
    if state == "refused" and r.get("id") in DESCRIPTIVE and c.get("studies") and not [
            i for i in c.get("issues") or () if i.get("level") == "block" and i.get("id") not in DESCRIPTIVE]:
        return "descriptive", why
    return "", f"No plot: {why}."


def _syn(c: dict[str, Any], key: str, default: Any = "") -> Any:
    v = (c.get("synthesis") or {}).get(key)
    return default if v is None else v


def _measure(c: dict[str, Any]) -> tuple[str, str]:
    """(name, short name) of the effect on the reported scale."""
    m = _syn(c, "measure", "GEN")
    if m == "GEN" and c["ratio"]:
        return "Published ratio", "Ratio"
    return NAMES[m], SHORT[m]


def _low1(s: str) -> str:
    return s[0].lower() + s[1:]


def _log_name(c: dict[str, Any]) -> str:
    n = _measure(c)[0]
    return f"Log {_low1(n)}" if c["ratio"] else n


def arm_names(c: dict[str, Any], given: tuple[str, str] | None = None) -> tuple[str, str]:
    """Names of the analysed arms T and C. The question names the arms after `swap_arms`, so nothing is exchanged here."""
    if given:
        return _clean(given[0]) or "intervention", _clean(given[1]) or "comparator"
    q = _syn(c, "question", {})
    return _clean(q.get("intervention")) or "intervention", _clean(q.get("comparator")) or "comparator"


def _directions(c: dict[str, Any], arms: tuple[str, str]) -> tuple[str, str]:
    """Meaning of the left and of the right side of the null. "Favors" only if the user stated which side is better."""
    better = _syn(c, "question", {}).get("better")
    if better == "higher":
        return f"Favors {arms[1]}", f"Favors {arms[0]}"
    word = "Favors" if better == "lower" else "Lower with"
    return f"{word} {arms[0]}", f"{word} {arms[1]}"


def _pct(level: float) -> str:
    return f"{100 * level:.6g}%"


def _texts(c: dict[str, Any]) -> Callable[[dict[str, Any], str], str]:
    """Formatter of one number of a study or fit record: f(record, "estimate" | "low" | "high" | "yi")."""
    d = _difference_decimals(c)

    def one(x: dict[str, Any], key: str) -> str:
        if not c["ratio"]:
            return difference_text(x.get(key), d)
        return ratio_text(x.get(key), x.get("shown" if key == "yi" else f"{key}_shown"))
    return one


def _interval(f: Callable, x: dict[str, Any], est: str = "estimate") -> str:
    return f"{f(x, est)} [{f(x, 'low')}, {f(x, 'high')}]"


def _key(s: str) -> list[Any]:
    """Study 2 before Study 10."""
    return [(0, int(p), "") if p.isdecimal() else (1, 0, p) for p in re.split(r"(\d+)", s.casefold()) if p]


# ---- the returned object ----------------------------------------------------------------------------------------------

@dataclass
class MetaPlot:
    kind: str                                             # forest | leave_one_out | funnel | bubble
    reason: str = ""                                      # why there is no plot (then `pages` is 0)
    data: dict[str, Any] = field(default_factory=dict)    # exactly what is drawn
    table: Table | None = None
    alt: str = ""
    notes: list[str] = field(default_factory=list)        # the texts below the plot
    title: str = ""
    order: list[int] = field(default_factory=list)        # imported rows in reading order (keyboard navigation)
    sizes: list[tuple[float, float]] = field(default_factory=list)        # inches, one per page
    _draw: Callable[[int], Any] | None = field(default=None, repr=False)
    _hits: list[list[tuple[int, float, float, float, float]]] = field(default_factory=list, repr=False)
    _tips: dict[int, str] = field(default_factory=dict, repr=False)

    @property
    def ok(self) -> bool:
        return bool(self.sizes)

    @property
    def pages(self) -> int:
        return len(self.sizes)

    def draw(self, page: int = 0):
        """A new matplotlib Figure of one page (0-based). Nothing is kept."""
        if not self.ok:
            raise PlotUnavailable(self.reason)
        if not 0 <= page < self.pages:
            raise IndexError(f"page {page + 1} of {self.pages}")
        with _LOCK:
            return self._draw(page)

    # -- pointing: fractions of the page width and height, measured from the TOP left like screen coordinates
    def pick(self, page: int, fx: float, fy: float) -> int | None:
        """The imported row under a point, or None. Forest: the whole line; other plots: the nearest marker."""
        w, h = self.sizes[page]
        x, y = fx * w, fy * h
        best, dist = None, math.inf
        for row, x0, y0, x1, y1 in self._hits[page]:
            if x0 <= x <= x1 and y0 <= y <= y1:
                d = math.hypot(x - (x0 + x1) / 2, y - (y0 + y1) / 2)
                if d < dist:
                    best, dist = row, d
        return best

    def locate(self, row: int) -> tuple[int, tuple[float, float, float, float]] | None:
        """(page, (left, top, right, bottom) as page fractions) of a study, to highlight it from the table."""
        for p, hits in enumerate(self._hits):
            for r, x0, y0, x1, y1 in hits:
                if r == row:
                    w, h = self.sizes[p]
                    return p, (x0 / w, y0 / h, x1 / w, y1 / h)
        return None

    def tooltip(self, row: int) -> str:
        return self._tips.get(row, "")

    # -- files
    def render(self, fmt: str, page: int = 0, dpi: int | None = None) -> bytes:
        """One page as SVG, PDF or PNG. The same contract and options give the same bytes."""
        if fmt not in FORMATS:
            raise ValueError(f"unknown figure format {fmt!r}")
        return self._save(fmt, [page], dpi)

    def render_pdf(self, progress: Callable[[int, int], bool | None] | None = None) -> bytes:
        """All pages in one PDF, drawn one after the other. `progress(done, pages)` may return False to stop
        (InterruptedError; there is no partial file)."""
        return self._save("pdf", range(self.pages), None, progress)

    def _save(self, fmt: str, pages: Any, dpi: int | None, progress: Any = None) -> bytes:
        if not self.ok:
            raise PlotUnavailable(self.reason)
        import matplotlib

        meta = {"svg": {"Date": None, "Creator": "StatExplore", "Title": self.title, "Description": self.alt},
                "pdf": {"CreationDate": None, "ModDate": None, "Creator": "StatExplore", "Producer": "StatExplore",
                        "Title": self.title, "Subject": self.alt},
                "png": {"Software": "StatExplore", "Description": self.alt}}[fmt]
        rc = {"svg.hashsalt": f"statexplore-meta-{self.kind}", "svg.fonttype": "none", "pdf.fonttype": 42}
        buf = io.BytesIO()
        if fmt != "pdf":
            with _LOCK, matplotlib.rc_context(rc):
                self.draw(pages[0]).savefig(buf, format=fmt, dpi=(dpi or st.DEFAULTS["dpi"]) if fmt == "png" else 72,
                                            metadata=meta)
            return buf.getvalue()
        from matplotlib.backends.backend_pdf import PdfPages

        with matplotlib.rc_context(rc), PdfPages(buf, metadata=meta) as pdf:
            for i, p in enumerate(pages):
                with _LOCK:                                   # released between pages: the window can draw meanwhile
                    matplotlib.rcParams.update(rc)
                    pdf.savefig(self.draw(p))
                if progress is not None and progress(i + 1, len(pages)) is False:
                    raise InterruptedError("the export was stopped")
        return buf.getvalue()


# ---- the frame around every plot --------------------------------------------------------------------------------------

class _Frame:
    """Page size, heading and footer; everything is measured before anything is drawn."""

    def __init__(self, W: float, title: str, sub: str, o: _Common, foot: list[tuple[str, bool]]):
        self.W, self.o = W, o
        self.col = GREYS if o.grayscale else COLORS
        inner = W - 2 * MARGIN
        self.top: list[tuple[str, float, bool, str, float]] = []           # text, size, bold, color, top y
        y = 0.38 + _lh(KICKER) + 0.12
        if o.stale_reasons:
            t = "PREVIOUS RESULT, NOT CURRENT (" + "; ".join(_clean(x) for x in o.stale_reasons) + ")"
            for s in wrap(t, inner, BODY, True, 3)[0]:
                self.top.append((s, BODY, True, "ink", y))
                y += _lh(BODY)
            y += 0.06
        for text, size, bold, color, n in ((title, TITLE, True, "ink", 3), (sub, SUB, False, "grey", 4)):
            for s in wrap(text, inner, size, bold, n)[0] if text else []:
                self.top.append((s, size, bold, color, y))
                y += _lh(size)
            y += 0.08
        self.head_h = y + 0.1
        self.foot = [(s, b) for text, b in foot for s in wrap(text, inner, SMALL, b, 8)[0]]
        self.foot_h = 0.12 + _lh(SMALL) * 1.12 * len(self.foot) + 0.35
        self.texts = [title, sub, o.tag, *(t for t, _b in foot), *o.stale_reasons]

    def figure(self, H: float, page: int, pages: int, texts: list[str]):
        from matplotlib.figure import Figure

        self.H, self.fig = H, Figure(figsize=(self.W, H), facecolor="white")
        self.family = _families([*texts, *self.texts])
        y = H - 0.38 - _lh(KICKER) / 2
        brand = "STATEXPLORE  /  META-ANALYSIS"
        self.text(MARGIN, y, brand, KICKER, True, "mark")
        right = "     ".join(x for x in (_clean(self.o.tag), f"Page {page + 1} of {pages}" if pages > 1 else "") if x)
        if right:
            room = self.W - 2 * MARGIN - text_width(brand, KICKER, True) - GAP
            self.text(self.W - MARGIN, y, wrap(right, room, KICKER, True, 1)[0][0], KICKER, True, "mark", "right")
        for s, size, bold, color, top in self.top:
            self.text(MARGIN, H - top - _lh(size) / 2, s, size, bold, color)
        y = self.foot_h - 0.12 - _lh(SMALL) / 2
        for s, bold in self.foot:
            self.text(MARGIN, y, s, SMALL, bold, "ink" if bold else "grey")
            y -= _lh(SMALL) * 1.12
        return self.fig

    def text(self, x: float, y: float, s: str, size: float = BODY, bold: bool = False, color: str = "ink",
             ha: str = "left", box: bool = False, rotation: float = 0):
        family = [x for x in self.family if not (bold and x == "Segoe UI Symbol")]                # it has no bold face
        return self.fig.text(x / self.W, y / self.H, s, ha=ha, va="center", fontsize=size, family=family,
                             weight="bold" if bold else "normal", color=self.col[color], parse_math=False,
                             rotation=rotation, bbox={"fc": "white", "ec": "none", "pad": 1.5} if box else None)

    def axes(self, x: float, y: float, w: float, h: float, xlim: tuple[float, float], ylim: tuple[float, float]):
        ax = self.fig.add_axes((x / self.W, y / self.H, w / self.W, h / self.H), facecolor="none")
        ax.set_xlim(*xlim)
        ax.set_ylim(*ylim)
        ax.tick_params(length=3.5, width=0.8, color=self.col["grey"], labelsize=SMALL, labelcolor=self.col["grey"],
                       labelfontfamily=FONT)
        for side, sp in ax.spines.items():
            sp.set_visible(side in ("left", "bottom"))
            sp.set_color(self.col["grey"])
            sp.set_linewidth(0.8)
        return ax

    def legend(self, x: float, y: float, head: str, entries: list[tuple[str, dict[str, Any], str]]) -> None:
        """One row of (marker, scatter arguments, text); the size `s` is the squared diameter in points."""
        ax = self.axes(0, 0, self.W, self.H, (0, self.W), (0, self.H))
        ax.set_axis_off()
        ax.set_gid("sx-legend-axes")
        self.text(x, y, head, SMALL)
        x += text_width(head, SMALL) + 0.35
        for marker, kw, t in entries:
            ax.scatter([x], [y], marker=marker, gid="sx-legend", **kw)
            r = math.sqrt(kw["s"]) / 144 + 0.08
            self.text(x + r, y, t, SMALL)
            x += r + text_width(t, SMALL) + 0.35


def _set_ticks(ax, which: str, t: list[tuple[float, str]]) -> None:
    from matplotlib.ticker import FixedFormatter, FixedLocator, NullLocator

    axis = ax.xaxis if which == "x" else ax.yaxis
    axis.set_major_locator(FixedLocator([v for v, _s in t]))
    axis.set_major_formatter(FixedFormatter([s for _v, s in t]))
    axis.set_minor_locator(NullLocator())


def _title(c: dict[str, Any], o: _Common, default: str) -> str:
    return _clean(o.title) or _clean(_syn(c, "question", {}).get("outcome")) or default


def _turned(c: dict[str, Any]) -> list[tuple[str, bool]]:
    """The sentence that published effects were turned around, for the notes of every plot."""
    from ..analysis.meta.model import Synthesis

    if _syn(c, "kind") != "generic" or not _syn(c, "swap_arms", False):
        return []
    return [(Synthesis(kind="generic", measure="GEN", scale=_syn(c, "scale", "difference"), swap_arms=True).reversed_text, True)]


def _summary_line(c: dict[str, Any]) -> str:
    """The method line below a pooled result."""
    m, model = c["main"], _syn(c, "model")
    k = c["counts"]["k"]
    out = [f"{k} {'study' if k == 1 else 'studies'}", MODEL_TEXT.get(model, model)]
    if model == "random":
        out[-1] += " (REML)"
        out.append(TEST_TEXT.get(_syn(c, "test"), ""))
    if model != "mh" and _ok(m.get("I2")):
        out.append(f"I\u00b2 (from Q) = {m['I2']:.1f}%")
    if model == "random" and _ok(m.get("tau2")):
        t = m["tau2"]
        out.append("\u03c4\u00b2 = " + (f"{t:.1e}" if 0 < t < 0.0005 or t >= 1e6 else f"{t:.4f}")
                   + (" on the log scale" if c["ratio"] else ""))
    return "   \u2022   ".join(x for x in out if x)


# ---- forest plot ------------------------------------------------------------------------------------------------------

def _forest_limits(rows: list[dict[str, Any]], pooled: list[dict[str, Any]], preds: list[dict[str, Any]]
                   ) -> tuple[float, float]:
    """Automatic axis: the null, every pooled interval and the studies. A few extreme studies do not squeeze the others:
    their intervals leave the axis and get an arrow."""
    def cap(v: float) -> float:
        return min(1e100, max(-1e100, v))

    must = [0.0] + [cap(p[k]) for p in pooled for k in ("low", "high")]
    lo, hi = min(must), max(must)
    est = sorted(cap(r["y"]) for r in rows if r["y"] is not None)
    lims = [(cap(r["low"]), cap(r["high"])) for r in rows if r["low"] is not None]
    w = statistics.median(b - a for a, b in lims) if lims else 0.0
    if est:
        q = [est[int(f * (len(est) - 1))] for f in (0.25, 0.75)]
        near = [y for y in est if q[0] - 3 * (q[1] - q[0] + w) <= y <= q[1] + 3 * (q[1] - q[0] + w)]
        lo, hi = min([lo, *near]), max([hi, *near])
    if lims:
        lo = min(lo, max(min(a for a, _b in lims), lo - 1.2 * w))
        hi = max(hi, min(max(b for _a, b in lims), hi + 1.2 * w))
    span = hi - lo
    for p in preds:
        lo, hi = max(min(lo, cap(p["low"])), lo - span), min(max(hi, cap(p["high"])), hi + span)
    return _pad(lo, hi, 0.04)


def _pad(lo: float, hi: float, f: float) -> tuple[float, float]:
    d = hi - lo
    if not d > 1e-12 * max(1.0, abs(lo), abs(hi)):
        d = max(1.0, abs(lo))
        lo, hi = lo - d / 2, hi + d / 2
    return lo - f * d, hi + f * d


def _analysis_limits(o: LeaveOneOutOptions, ratio: bool) -> tuple[float, float] | None:
    """The chosen axis on the analysis scale; None = automatic."""
    if o.xlim is None or not ratio:
        return o.xlim
    if o.xlim[0] <= 0:
        raise ValueError("xlim: the limits of a ratio axis must be above zero")
    return math.log(o.xlim[0]), math.log(o.xlim[1])


def _mark_clipped(items: list[dict[str, Any]], xlim: tuple[float, float]) -> str:
    """Records what leaves the axis; returns the note about the arrows, if there are any."""
    for r in items:
        r["clipped"] = [r.get("low") is not None and r["low"] < xlim[0], r.get("high") is not None and r["high"] > xlim[1]]
        mid = r.get("y") if r["type"] == "study" else r.get("estimate")
        r["inside"] = mid is not None and xlim[0] <= mid <= xlim[1]
    off = any(r["y"] is not None and not r["inside"] for r in items if r["type"] == "study")
    if not off and not any(any(r["clipped"]) for r in items):
        return ""
    return ("Arrow: the interval" + (" or the effect" if off else "") + " continues outside the axis; the numbers on the "
            "right are complete.")


def _arm_text(c: dict[str, Any], x: dict[str, Any], arm: str) -> str:
    cells = x.get("cells") or {}
    if _syn(c, "kind") == "binary":
        a, n = cells.get(f"event_{arm}"), cells.get(f"total_{arm}")
        return f"{_value(a)} / {_value(n)}" if _ok(a) or _ok(n) else numfmt.MISSING
    m, s, n = (cells.get(f"{k}_{arm}") for k in ("mean", "sd", "n"))
    return f"{_value(m)} ({_value(s)}), {_value(n)}" if any(_ok(v) for v in (m, s, n)) else numfmt.MISSING


def _sorted(rows: list[dict[str, Any]], o: LeaveOneOutOptions) -> list[dict[str, Any]]:
    if o.sort == "entered":
        return rows[::-1] if o.descending else rows
    if o.sort == "label":
        return sorted(rows, key=lambda r: _key(r["label"]), reverse=o.descending)
    k = "y" if o.sort == "effect" else "weight"
    return sorted((r for r in rows if r[k] is not None), key=lambda r: r[k], reverse=o.descending) + [
        r for r in rows if r[k] is None]


_FIT_KEYS = ("estimate", "low", "high", "estimate_shown", "low_shown", "high_shown")


def _usable(f: Any) -> bool:
    return bool(f) and "withheld" not in f and all(_ok(f.get(k)) for k in ("low", "high"))


def _prediction_item(f: Callable, p: dict[str, Any], name: str, **kw: Any) -> dict[str, Any]:
    return {"type": "prediction", "name": name, "reason": "", "text": f"[{f(p, 'low')}, {f(p, 'high')}]",
            **{k: p.get(k) for k in _FIT_KEYS[1:3] + _FIT_KEYS[4:]}, **kw}


def _row_plot(kind: str, o: LeaveOneOutOptions, items: list[dict[str, Any]], xlim: tuple[float, float], *, ratio: bool,
              first: str, name: str, ci_head: str, sides: tuple[str, str], foot: list[tuple[str, bool]], title: str, sub: str,
              arms: tuple[str, ...] = (), unit: str = "", weights: bool = False, marker: str = "s",
              reference: dict[str, Any] | None = None) -> MetaPlot:
    """Pages of a table with one interval per line: the layout of the forest and of the leave-one-out plot. `arms`: names
    of the count columns. `reference`: a fit drawn as line and band behind all rows."""
    rows = [r for r in items if r["type"] == "study"]
    # -- columns (the same on all pages)
    eff_w = max(1.2, text_width(ci_head, BODY, True), *(text_width(r["text"], BODY, r["type"] != "study")
                                                        for r in items if r.get("text")))
    wt_w = max(text_width("Weight", BODY, True), text_width("100.0%")) if weights else 0.0
    arm_w = [max(max(text_width(r["arms"][i]) for r in rows), min(1.35, text_width(a[0].upper() + a[1:], BODY, True)),
                 text_width(unit, SMALL))
             for i, a in enumerate(arms)]
    want = min(3.2, max(1.2, text_width(first, BODY, True), max(text_width(r["name"]) for r in rows),
                        *(text_width(r["name"], BODY, True) for r in items if not arms and r["type"] in (
                            "summary", "pooled", "prediction"))))
    other = sum(arm_w) + eff_w + wt_w + GAP * (len(arm_w) + 2 + bool(weights)) + 0.05
    W = max(12.0, 2 * MARGIN + other + min(want, 2.4) + 3.0)
    label_w = min(want, W - 2 * MARGIN - other - 3.0)
    x, arm_x = MARGIN + label_w, []
    for w in arm_w:
        x += GAP + w
        arm_x.append(x)                                                   # right edge
    plot_x = x + GAP + 0.05
    wt_x = W - MARGIN
    eff_x = wt_x - (wt_w + GAP if weights else 0) - eff_w
    plot_w = eff_x - GAP - plot_x
    span_w = x - MARGIN                                                   # summary names may use the arm columns

    # -- line breaks and heights
    cut = False
    for r in items:
        study = r["type"] == "study"
        r["lines"], a = wrap(r["name"], label_w if study else span_w if r["type"] != "group" else W - 2 * MARGIN,
                             BODY, not study, 4, keep_end=True)
        r["why_lines"], b = wrap(r["reason"], W - MARGIN - plot_x - 0.1 - (wt_w + GAP if weights else 0), SMALL, False, 4
                                 ) if r.get("reason") else ([], False)
        cut = cut or a or b
        n = max(len(r["lines"]) * _lh(BODY), len(r["why_lines"]) * _lh(SMALL))
        r["h"] = max(ROW_H + (0.08 if r["type"] in ("pooled", "prediction") else 0), n + 0.12)

    if cut:
        foot.append(("\u2026: shortened; the full text is in the table.", False))

    fr = _Frame(W, title, sub, o, foot)

    # -- header, axis and direction labels
    heads = [wrap(a[0].upper() + a[1:], w, BODY, True, 3)[0] for a, w in zip(arms, arm_w)]
    name_lines = wrap(name, plot_w, BODY, True, 2)[0]
    head_h = max(len(name_lines), 1, *(len(h) + 1 for h in heads)) * _lh(BODY) + 0.16
    tick = ticks(*xlim, ratio, plot_w)
    dirs = [wrap(t, plot_w / 2 - 0.35, SMALL, False, 4)[0] for t in sides]
    axis_h = 0.34 + max(map(len, dirs)) * _lh(SMALL) + 0.26

    # -- pages
    room = max(o.page_height - fr.head_h - fr.foot_h - head_h - axis_h, 2.5, 2.2 * max(r["h"] for r in items))
    pages: list[list[dict[str, Any]]] = [[]]
    used, i = 0.0, 0
    while i < len(items):
        n = 2 if items[i]["type"] == "group" else 1                       # rows that stay together
        while i + n < len(items) and items[i + n]["type"] in ("summary", "pooled", "prediction"):
            n += 1
        block = items[i:i + n]
        h = sum(r["h"] for r in block)
        if used and used + h > room:
            pages.append([])
            used = 0.0
            if block[0].get("group") and block[0]["type"] != "group":     # repeat the heading of the subgroup
                t = f"{block[0]['group']} (continued)"
                pages[-1].append({"type": "group", "group": block[0]["group"], "name": t, "h": ROW_H, "why_lines": [],
                                  "clipped": [False, False], "inside": False,
                                  "lines": wrap(t, W - 2 * MARGIN, BODY, True, 1)[0]})
                used = ROW_H
        pages[-1] += block
        used += h
        i += n

    hits, sizes, placed = [], [], []
    for pg in pages:
        H = fr.head_h + head_h + sum(r["h"] for r in pg) + axis_h + fr.foot_h
        y, geo, hit = H - fr.head_h - head_h, [], []
        for r in pg:
            geo.append(y - r["h"] / 2)
            if r["type"] == "study":
                hit.append((r["row"], MARGIN - 0.1, H - y, W - MARGIN + 0.1, H - y + r["h"]))
            y -= r["h"]
        sizes.append((W, H))
        placed.append(geo)
        hits.append(hit)

    def draw(p: int):
        from matplotlib.collections import LineCollection
        from matplotlib.lines import Line2D
        from matplotlib.patches import Polygon

        H, pg, geo, col = sizes[p][1], pages[p], placed[p], fr.col
        fig = fr.figure(H, p, len(pages), [*(r["name"] for r in pg), *(r.get("reason") or "" for r in pg), *arms])
        yt, yb = H - fr.head_h - head_h, fr.foot_h + axis_h
        base = yt + 0.1 + _lh(BODY) / 2
        fr.text(MARGIN, base, first, BODY, True)
        for h, ax_x in zip(heads, arm_x):
            fr.text(ax_x, base, unit, SMALL, False, "grey", "right")
            for j, s in enumerate(reversed(h)):
                fr.text(ax_x, base + _lh(BODY) * (j + 1), s, BODY, True, "ink", "right")
        for j, s in enumerate(reversed(name_lines)):
            fr.text(plot_x + plot_w / 2, base + _lh(BODY) * j, s, BODY, True, "ink", "center")
        fr.text(eff_x, base, ci_head, BODY, True)
        if weights:
            fr.text(wt_x, base, "Weight", BODY, True, "ink", "right")
        fig.add_artist(Line2D([MARGIN / W, 1 - MARGIN / W], [yt / H, yt / H], color=col["rule"], lw=0.8))

        ax = fr.axes(plot_x, yb, plot_w, yt - yb, xlim, (yb, yt))
        ax.set_gid("sx-forest-axes")
        ax.spines["left"].set_visible(False)
        ax.set_yticks([])
        _set_ticks(ax, "x", tick)
        if reference:
            ax.fill_betweenx([yb, yt], reference["low"], reference["high"], color=col["band"], lw=0, zorder=0,
                             gid="sx-reference-band")
            ax.plot([reference["estimate"]] * 2, [yb, yt], color=col["mark"], lw=1.3, zorder=1, gid="sx-reference")
        if xlim[0] <= 0 <= xlim[1]:
            ax.plot([0, 0], [yb, yt], ls="--", lw=1, color=col["grey"], zorder=1, gid="sx-null")
        lines, over, sq, arrows = [], [], [], {"<": [], ">": []}
        px = 72 * plot_w / (xlim[1] - xlim[0])                            # points per unit
        for r, yc in zip(pg, geo):
            study = r["type"] == "study"
            color = "mark" if r["type"] == "pooled" else "ink"
            for j, s in enumerate(r["lines"]):
                fr.text(MARGIN, yc + _lh(BODY) * ((len(r["lines"]) - 1) / 2 - j), s, BODY, not study, color)
            for t, ax_x in zip(r.get("arms") or (), arm_x):
                if t:
                    fr.text(ax_x, yc, t, ha="right")
            for j, s in enumerate(r["why_lines"]):
                fr.text(plot_x + 0.05, yc + _lh(SMALL) * ((len(r["why_lines"]) - 1) / 2 - j), s, SMALL, color="grey",
                        box=True)
            if r.get("text"):
                fr.text(eff_x, yc, r["text"], BODY, not study, color)
            a = b = None
            if r.get("low") is not None:
                a, b = max(r["low"], xlim[0]), min(r["high"], xlim[1])
                for side, v, hit_ in (("<", xlim[0], r["clipped"][0]), (">", xlim[1], r["clipped"][1])):
                    if hit_:
                        arrows[side].append((v, yc))
            if study:
                if weights and r["weight"] is not None:
                    fr.text(wt_x, yc, _percent(r["weight"]), ha="right")
                if a is not None and a <= b:
                    lines.append([(a, yc), (b, yc)])
                if r["inside"]:
                    sq.append((r["y"], yc, r["side_pt"] ** 2))
                    if a is not None and (r["high"] - r["low"]) * px < r["side_pt"] * 1.15:
                        over.append([(r["low"], yc), (r["high"], yc)])    # the square would hide this interval
                elif r["y"] is not None and a is None:
                    arrows["<" if r["y"] < xlim[0] else ">"].append((xlim[0] if r["y"] < xlim[0] else xlim[1], yc))
            elif r["type"] in ("pooled", "summary") and r["text"]:
                hh, main = (0.13, True) if r["type"] == "pooled" else (0.1, False)
                ax.add_patch(Polygon([(r["low"], yc), (r["estimate"], yc + hh), (r["high"], yc), (r["estimate"], yc - hh)],
                                     closed=True, fc=col["mark"] if main else "white", ec=col["mark"],
                                     lw=0.8 if main else 1.3, zorder=4, gid=f"sx-{r['type']}"))
            elif r["type"] == "prediction" and a <= b:
                ax.plot([a, b], [yc, yc], lw=2, color=col["line"], zorder=3, solid_capstyle="butt", gid="sx-prediction")
                caps = [v for v, cl in ((a, r["clipped"][0]), (b, r["clipped"][1])) if not cl]
                if caps:
                    ax.scatter(caps, [yc] * len(caps), marker="|", s=110, color=col["line"], linewidths=1.8, zorder=3,
                               clip_on=False, gid="sx-prediction-caps")
        ax.add_collection(LineCollection(lines, colors=col["line"], linewidths=1.4, zorder=2, gid="sx-intervals"),
                          autolim=False)
        if sq:
            ax.scatter([s[0] for s in sq], [s[1] for s in sq], s=[s[2] for s in sq], marker=marker, color=col["mark"],
                       linewidths=0, zorder=3, clip_on=False, gid="sx-squares" if marker == "s" else "sx-estimates")
        if over:
            ax.add_collection(LineCollection(over, colors="white", linewidths=1.0, zorder=5, gid="sx-intervals-over"),
                              autolim=False)
        for side, pts in arrows.items():
            if pts:
                ax.scatter([q[0] for q in pts], [q[1] for q in pts], marker=side, s=34, color=col["line"], linewidths=0,
                           zorder=4, clip_on=False, gid=f"sx-arrow-{'left' if side == '<' else 'right'}")
        y0 = yb - 0.4 - _lh(SMALL) / 2
        for lns, x_, ha in ((dirs[0], plot_x, "left"), (dirs[1], plot_x + plot_w, "right")):
            for j, s in enumerate(lns):
                s = f"\u2190 {s}" if ha == "left" and j == 0 else f"{s} \u2192" if ha == "right" and s is lns[-1] else s
                fr.text(x_, y0 - _lh(SMALL) * j, s, SMALL, False, "ink", ha)
        return fig

    out = MetaPlot(kind, title=title, notes=[t for t, _b in foot], sizes=sizes, _draw=draw, _hits=hits)
    out.order = [r["row"] for r in rows]
    out.data = {"ratio": ratio, "xlim": list(xlim), "ticks": tick, "null": 0.0, "rows": rows, "axis_text": name,
                "directions": list(sides), "plot_area": [plot_x, plot_w],
                "columns": [first, *arms, name, ci_head, *(["Weight"] if weights else [])],
                "pages": [[{"type": r["type"], "row": r.get("row"), "name": r["name"], "y": yc}
                           for r, yc in zip(pg, geo)] for pg, geo in zip(pages, placed)]}
    return out


def forest(contract: dict[str, Any], options: ForestOptions | dict[str, Any] | None = None) -> MetaPlot:
    o, c = _options(ForestOptions, options), contract
    state, why = _gate(c)
    if not state:
        return MetaPlot("forest", why)
    f, lev, (name, short) = _texts(c), _pct(c["level"]), _measure(c)
    kind, arms, ratio, mh = _syn(c, "kind"), arm_names(c, o.arms), c["ratio"], _syn(c, "model") == "mh"
    has_arms = kind in ("binary", "continuous") and o.entered

    # -- the rows
    rows, hidden = [], 0
    filtered = sum(1 for x in c["studies"] if x.get("reason_id") == FILTERED)
    for x in c["studies"]:
        inc = x["state"] == "included"
        if x.get("reason_id") == FILTERED and filtered > FEW_FILTERED:
            continue
        if not (inc or x["state"] == "not contributing" or o.show_excluded):
            hidden += x.get("reason_id") != FILTERED
            continue
        y = x.get("yi") if inc and _ok(x.get("yi")) else None
        lim = y is not None and _ok(x.get("low")) and _ok(x.get("high"))
        why_not = ""
        if inc and y is None:
            why_not = "No interval of its own (zero cell); its counts enter the pooled result"
        elif not inc:
            why_not = f"{x['state'].capitalize()}: {_clean(x.get('reason'))}".rstrip(": ")
        rows.append({"type": "study", "row": x["row"], "label": _clean(x["label"]) or f"row {x['row']}", "y": y,
                     "low": x["low"] if lim else None, "high": x["high"] if lim else None,
                     "weight": x.get("weight") if inc and _ok(x.get("weight")) else None,
                     "arms": [_arm_text(c, x, a) if inc else "" for a in "tc"] if has_arms else [],
                     "text": _interval(f, x, "yi") if y is not None else "", "reason": why_not,
                     "corrected": bool(inc and x.get("corrected")), "moderator": x.get("moderator"),
                     "shown": x.get("shown") if y is not None else None,
                     "low_shown": x.get("low_shown") if lim else None,
                     "high_shown": x.get("high_shown") if lim else None})
    if not rows:
        return MetaPlot("forest", "No plot: there is no study to show.")
    heavy = max((r["weight"] or 0 for r in rows), default=0)
    weights = heavy > 0
    for r in rows:
        r["side_pt"] = None if r["y"] is None else (
            max(SQUARE_MIN_PT, SQUARE_PT * math.sqrt((r["weight"] or 0) / heavy)) if weights else 0.55 * SQUARE_PT)
        r["name"] = r["label"] + (" \u2020" if r["corrected"] else "")

    # -- summaries
    mod = c.get("moderator") or {}
    grouped = mod.get("kind") == "subgroup" and o.group is not False and bool(mod.get("groups"))
    items: list[dict[str, Any]] = []
    summaries: list[dict[str, Any]] = []
    preds: list[dict[str, Any]] = []
    if grouped:
        fits = {g["group"]: g for g in c.get("groups") or ()}
        parts = [(g, [r for r in rows if r["moderator"] == g]) for g in mod["groups"]]
        parts.append(("Without a subgroup value", [r for r in rows if r["moderator"] not in mod["groups"]]))
        for g, own in parts:
            if not own:
                continue
            gn = _clean(g)
            items.append({"type": "group", "name": gn, "group": gn})
            items += [dict(r, group=gn) for r in _sorted(own, o)]
            rec = fits.get(g)
            if rec is None:
                continue
            fit = rec["fit"]
            s = {"type": "summary", "group": gn, "name": f"{gn} (k = {rec['k']})", "text": "", "reason": ""}
            if _usable(fit) and _ok(fit.get("estimate")):
                s.update({k: fit.get(k) for k in _FIT_KEYS}, text=_interval(f, fit))
            elif "single" in fit:
                s["reason"] = "One study, not pooled"
            else:
                s["reason"] = "Not shown: " + _refusal_text(fit.get("withheld") or {})
            items.append(s)
            summaries.append(s)
            if o.group_prediction and _usable(fit.get("prediction")):
                preds.append(_prediction_item(f, fit["prediction"], f"{gn}, {lev} prediction interval", group=gn))
                items.append(preds[-1])
    else:
        items += _sorted(rows, o)
    pooled = pred = None
    if state == "fitted":
        m = c["main"]
        pooled = {"type": "pooled", "text": _interval(f, m), "reason": "", **{k: m.get(k) for k in _FIT_KEYS},
                  "name": f"Pooled {'estimate' if short in ('Estimate', 'Ratio') else short}  \u00b7  "
                          f"{MODEL_TEXT.get(_syn(c, 'model'), '')}"}
        items.append(pooled)
        if _usable(c.get("prediction")):
            pred = _prediction_item(f, c["prediction"], f"{lev} prediction interval")
            items.append(pred)
            preds.append(pred)
    drawn = [s for s in summaries if s["text"]]
    xlim = _analysis_limits(o, ratio) or _forest_limits(rows, drawn + ([pooled] if pooled else []), preds)
    arrow_note = _mark_clipped(items, xlim)

    # -- footer
    foot: list[tuple[str, bool]] = []
    if state == "fitted":
        foot.append((_summary_line(c), True))
    elif state == "single":
        foot.append(("One study: its own effect and interval. Nothing was pooled.", True))
    else:
        foot.append((f"Studies only, not pooled. {why}.", True))
    if grouped and state == "fitted":
        foot += [(t, False) for t in _subgroup_notes(c)]
    foot.append(((f"Square: study effect; its area shows the {'Mantel-Haenszel ' if mh else ''}weight. " if weights else
                  "Square: study effect. ") + f"Line: {lev} confidence interval."
                 + (f" {'Filled diamond' if drawn else 'Diamond'}: {lev} confidence interval of the pooled effect."
                    if pooled else "") + (" Open diamond: subgroup." if drawn else "")
                 + (" Capped bar: prediction interval, the range expected for the true effect in a new, similar study."
                    if preds else ""), False))
    if grouped and weights:
        foot.append(("The weights belong to the overall analysis.", False))
    held = (c.get("prediction") or {}).get("withheld")
    if pooled and held and _syn(c, "model") == "random":
        foot.append((f"{_refusal_text(held)}. {_clean(held.get('alternative')).capitalize()}.", False))
    if arrow_note:
        foot.append((arrow_note, False))
    if any(r["corrected"] for r in rows):
        foot.append(("\u2020 0.5 was added to all four cells for this calculation"
                     + ("; the entered counts are shown." if has_arms else "."), False))
    if ratio and any("too " in (r.get("text") or "") for r in items):
        foot.append(("\u201ctoo small\u201d or \u201ctoo large\u201d: this ratio cannot be written as a number.", False))
    if weights and any(r["side_pt"] == SQUARE_MIN_PT for r in rows):
        foot.append(("The smallest squares are drawn larger than their weight, so that they stay visible.", False))
    if o.sort != "entered" or o.descending:
        foot.append((f"Order: {'as entered' if o.sort == 'entered' else 'by ' + o.sort}"
                     f"{'' if not o.descending else ', reversed' if o.sort == 'entered' else ', descending'}. "
                     "The order does not change the analysis.", False))
    if hidden:
        foot.append((f"{hidden} excluded or held {'row is' if hidden == 1 else 'rows are'} not shown; see the list of "
                     "rows that are not in the analysis.", False))
    if filtered and (filtered > FEW_FILTERED or not o.show_excluded):
        foot.append((f"{filtered} {'row is' if filtered == 1 else 'rows are'} left out by the project's filters.", False))
    foot += _turned(c)
    title = _title(c, o, "Forest plot")
    sub = f"{name}{f' ({short})' if short in ('RR', 'OR', 'RD', 'MD') else ''}, {arms[0]} versus {arms[1]}."
    unit = "mean (SD), n" if kind == "continuous" else "events / total"
    out = _row_plot("forest", o, items, xlim, ratio=ratio, first="Study", name=name, ci_head=f"{short} [{lev} CI]",
                    sides=_directions(c, arms), foot=foot, title=title, sub=sub, arms=arms if has_arms else (), unit=unit,
                    weights=weights)
    out._tips = {r["row"]: _tip(r["label"], r["row"], [f"{short} {r['text']}" if r["text"] else r["reason"]]
                                + ([f"weight {_percent(r['weight'])}"] if r["weight"] is not None else [])) for r in rows}
    out.data |= {"state": state, "null_label": c["null"], "groups": summaries, "pooled": pooled, "prediction": pred,
                 "arms": list(arms)}
    cols = ["row", "study", *([f"{arms[0]}: {unit}", f"{arms[1]}: {unit}"] if has_arms else []), "estimate", "ci_low",
            "ci_high", "weight_percent", "shown", "remark"]
    pad, body = [None] * (2 if has_arms else 0), []
    for r in items:
        if r["type"] == "group":
            body.append([None, f"Subgroup: {r['name']}", *pad, None, None, None, None, "", ""])
        elif r["type"] == "study":
            body.append([r["row"], r["label"], *r["arms"], r["shown"], r["low_shown"], r["high_shown"],
                         100 * r["weight"] if r["weight"] is not None else None, r["text"],
                         r["reason"] or ("0.5 added" if r["corrected"] else "")])
        else:
            body.append([None, r["name"], *pad, r.get("estimate_shown"), r.get("low_shown"), r.get("high_shown"), None,
                         r["text"], r["reason"]])
    out.table = Table(f"Forest plot: {name}", cols, body, notes=" ".join(out.notes))
    out.alt = _forest_alt(c, state, rows, pooled, pred, summaries, name, arms, why, out.pages)
    return out


def _tip(label: str, row: int, parts: list[str]) -> str:
    return "\n".join([label, *parts, f"data row {row}"])


def _subgroup_notes(c: dict[str, Any]) -> list[str]:
    r = c.get("regression")
    if r and "withheld" not in r and r.get("omnibus"):
        q = r["omnibus"]
        test = (f"F({q['df1']:g}, {q['df2']:g}) = {q['stat']:.3g}" if q.get("df2") is not None else
                f"chi-square({q['df1']:g}) = {q['stat']:.3g}")
        return [f"Test of subgroup differences: {test}, {numfmt.p_phrase(q['p'])}; one shared between-study variance."]
    held = [r["withheld"]] if r and "withheld" in r else (c.get("moderator") or {}).get("withheld") or []
    return ["No test of subgroup differences: " + "; ".join(_refusal_text(w) for w in held) + "."] if held else []


def _forest_alt(c, state, rows, pooled, pred, summaries, name, arms, why, pages) -> str:
    n = sum(1 for r in rows if r["y"] is not None)
    rest = len(rows) - n
    t = [f"Forest plot of {n} {'study' if n == 1 else 'studies'}. {name}, {arms[0]} versus {arms[1]}; "
         f"{'log-spaced axis, ' if c['ratio'] else ''}no difference is {c['null']:g}."]
    if rest:
        t.append(f"{rest} {'row is' if rest == 1 else 'rows are'} listed without a marker.")
    if pooled:
        t.append(f"Pooled estimate of k = {c['counts']['k']} studies: {pooled['text']} ({_pct(c['level'])} confidence "
                 "interval).")
    elif state == "single":
        t.append("One study; nothing was pooled.")
    else:
        t.append(f"Nothing was pooled. {why}.")
    if pred:
        t.append(f"{_pct(c['level'])} prediction interval {pred['text']}.")
    t += [f"Subgroup {s['name']}: {s['text'] or s['reason']}." for s in summaries[:12]]
    if len(summaries) > 12:
        t.append(f"{len(summaries) - 12} more subgroups are in the table.")
    if pages > 1:
        t.append(f"{pages} pages.")
    return " ".join(t)


# ---- leave-one-out plot ----------------------------------------------------------------------------------------------

def leave_one_out(contract: dict[str, Any], options: LeaveOneOutOptions | dict[str, Any] | None = None) -> MetaPlot:
    """One row per omitted study with the result of the remaining studies; the full result as line and band. Pointing at a
    row selects the study; nothing is removed."""
    o, c, kind = _options(LeaveOneOutOptions, options), contract, "leave_one_out"
    state, why = _gate(c)
    if state == "single":
        return MetaPlot(kind, "No plot: leaving out the only study leaves nothing to analyse.")
    if state != "fitted":
        return MetaPlot(kind, f"No plot: {why}." if state else why)
    loo = c.get("leave_one_out")
    if loo and "withheld" in loo:
        return MetaPlot(kind, f"No plot: {_refusal_text(loo['withheld'])}.")
    if not loo or not loo.get("fits"):
        return MetaPlot(kind, "No plot: the leave-one-out analysis was not requested.")
    f, lev, (name, short), ratio = _texts(c), _pct(c["level"]), _measure(c), c["ratio"]
    arms, by = arm_names(c, o.arms), {x["row"]: x for x in c["studies"]}
    rows = []
    for x in loo["fits"]:
        fit, row = x["fit"], x["row"]
        ok = _usable(fit) and _ok(fit.get("estimate"))
        label = _clean(x["label"]) or f"row {row}"
        rows.append({"type": "study", "row": row, "label": label, "name": label, "arms": [], "corrected": False,
                     "y": fit["estimate"] if ok else None, "low": fit["low"] if ok else None,
                     "high": fit["high"] if ok else None, "text": _interval(f, fit) if ok else "",
                     "shown": fit.get("estimate_shown") if ok else None, "low_shown": fit.get("low_shown") if ok else None,
                     "high_shown": fit.get("high_shown") if ok else None, "k": fit.get("k"),
                     "weight": by.get(row, {}).get("weight"), "side_pt": 7.5,
                     "reason": "" if ok else "Not shown: " + (_refusal_text(fit.get("withheld") or {}) or "no result")})
    m, k, model = c["main"], c["counts"]["k"], MODEL_TEXT.get(_syn(c, "model"), "")
    full = {"type": "pooled", "name": f"All {k} studies  \u00b7  {model}", "text": _interval(f, m), "reason": "",
            **{q: m.get(q) for q in _FIT_KEYS}}
    items = [*_sorted(rows, o), full]
    xlim = _analysis_limits(o, ratio) or _forest_limits(rows, [full], [])
    arrow_note = _mark_clipped(items, xlim)
    foot = [(_summary_line(c), True),
            (f"Circle and line: pooled effect and {lev} confidence interval without the named study. Diamond, solid line and "
             "shading: the same for all studies. Dashed line: no difference.", False),
            ("Every row is a complete new analysis. A study that changes the result is not wrong for that reason, and nothing "
             "was removed.", False)]
    if arrow_note:
        foot.append((arrow_note, False))
    if ratio and any("too " in r["text"] for r in items):
        foot.append(("\u201ctoo small\u201d or \u201ctoo large\u201d: this ratio cannot be written as a number.", False))
    if o.sort != "entered" or o.descending:
        what = {"entered": "as entered", "weight": "by weight in the full result"}.get(o.sort, f"by {o.sort}")
        foot.append((f"Order: {what}{'' if not o.descending else ', reversed' if o.sort == 'entered' else ', descending'}.",
                     False))
    out = _row_plot(kind, o, items, xlim, ratio=ratio, first="Study left out", name=name, ci_head=f"{short} [{lev} CI]",
                    sides=_directions(c, arms), foot=foot + _turned(c), title=_title(c, o, "Leave-one-out"),
                    sub=f"Leave-one-out: {_low1(name)} without one study at a time, {arms[0]} versus {arms[1]}.",
                    marker="o", reference=full)
    out.data |= {"state": state, "null_label": c["null"], "pooled": full, "arms": list(arms)}
    out._tips = {r["row"]: _tip(f"Without {r['label']}", r["row"], [f"{short} {r['text']}" if r["text"] else r["reason"]])
                 for r in rows}
    out.table = Table(f"Leave-one-out: {name}", ["row", "study left out", "k", "estimate", "ci_low", "ci_high", "shown",
                                                 "remark"],
                      [[r.get("row"), r.get("label", r["name"]), r.get("k", k), r.get("shown", r.get("estimate_shown")),
                        r["low_shown"], r["high_shown"], r["text"], r["reason"]] for r in items], notes=" ".join(out.notes))
    used = [r for r in rows if r["y"] is not None]
    out.alt = (f"Leave-one-out plot of {_count(len(rows), 'analysis', 'analyses')}. {name}, {arms[0]} versus {arms[1]}; no "
               f"difference is {c['null']:g}. All k = {k} studies: {full['text']}. ")
    if used:
        a, b = min(used, key=lambda r: r["y"]), max(used, key=lambda r: r["y"])
        out.alt += (f"Lowest estimate {f(dict(a, estimate=a['y'], estimate_shown=a['shown']), 'estimate')} without "
                    f"{a['label']}, highest {f(dict(b, estimate=b['y'], estimate_shown=b['shown']), 'estimate')} without "
                    f"{b['label']}.")
    if len(used) < len(rows):
        out.alt += f" {_count(len(rows) - len(used), 'analysis has', 'analyses have')} no result."
    return out


# ---- funnel plot ------------------------------------------------------------------------------------------------------

def _drawable(vals: list[float]) -> bool:
    return max(abs(v) for v in vals) < 1e150


def _count(n: int, one: str, more: str) -> str:
    return f"{n} {one if n == 1 else more}"


def funnel(contract: dict[str, Any], options: FunnelOptions | dict[str, Any] | None = None) -> MetaPlot:
    o, c = _options(FunnelOptions, options), contract
    state, why = _gate(c)
    if not state:
        return MetaPlot("funnel", why)
    if state == "single":
        return MetaPlot("funnel", "No plot: a funnel plot needs at least two studies.")
    f, (name, short) = _texts(c), _measure(c)
    inc = [x for x in c["studies"] if x["state"] == "included"]
    pts = [{"row": x["row"], "label": _clean(x["label"]) or f"row {x['row']}", "x": x["yi"], "se": x["se"],
            "text": _interval(f, x, "yi"), "group": x.get("moderator")}
           for x in inc if _ok(x.get("yi")) and _ok(x.get("se")) and x["se"] > 0]
    if len(pts) < 2:
        return MetaPlot("funnel", "No plot: fewer than two studies have an estimate with a standard error.")
    if not _drawable([v for p in pts for v in (p["x"], p["se"])]):
        return MetaPlot("funnel", "No plot: an effect or standard error is too large for an axis.")
    # subgroups: markers of different shape, for as many as can be told apart
    mod = c.get("moderator") or {}
    names = [g for g in mod.get("groups") or () if any(p["group"] == g for p in pts)]
    if any(p["group"] not in names for p in pts):
        names.append(None)
    want = mod.get("kind") == "subgroup" and o.group is not False
    groups = names if want and 2 <= len(names) <= len(MARKERS) else []
    for p in pts:
        g = p["group"] if p["group"] in names else None
        p["group"] = (_clean(g) if g is not None else "no subgroup value") if groups else None
        p["marker"] = MARKERS[groups.index(g)] if groups else "o"
    center = None
    model = {"random": "random effects", "common": "common effect", "mh": "Mantel-Haenszel"}.get(_syn(c, "model"), "")
    if o.center == "null":
        center = {"id": "null", "x": 0.0, "name": "no difference"}
    elif state == "fitted":
        center = {"id": "pooled", "x": c["main"]["estimate"], "name": "pooled estimate"}
    tau2 = (c.get("main") or {}).get("tau2") if state == "fitted" else None
    top_se = max(p["se"] for p in pts) * 1.06
    lim, with_tau = None, o.include_tau2 and _ok(tau2)
    if center and o.limits:
        z = statistics.NormalDist().inv_cdf(0.5 + o.limits / 2)
        grid = [top_se * i / 100 for i in range(101)] if with_tau and tau2 > 0 else [0.0, top_se]
        half = [z * math.sqrt(s * s + (tau2 if with_tau else 0.0)) for s in grid]
        lim = {"level": o.limits, "tau2_included": with_tau, "se": grid, "low": [center["x"] - h for h in half],
               "high": [center["x"] + h for h in half]}
    if o.xlim:
        xlim = o.xlim
    else:
        xs = [p["x"] for p in pts] + [0.0] + ([center["x"]] if center else [])
        lo, hi = min(xs), max(xs)
        if lim:                                                           # the limits may use at most as much again
            d = max(hi - lo, 2 * top_se)
            lo, hi = max(min(lo, min(lim["low"])), lo - d), min(max(hi, max(lim["high"])), hi + d)
        xlim = _pad(lo, hi, 0.04)
    legend = []
    if center:
        legend.append(f"Solid line: {center['name']}" + (f" ({model})" if center["id"] == "pooled" else ""))
    if not center or center["id"] != "null":
        legend.append("Dotted line: no difference")
    if lim:
        legend.append(f"Dashed lines: {_pct(o.limits)} sampling limits around the {center['name']}")
    foot: list[tuple[str, bool]] = [("   \u2022   ".join(legend), True)]
    tau_note = ""
    if lim:
        tau_note = ("The limits include the estimated between-study variance (\u03c4\u00b2)." if with_tau else
                    "The limits show sampling error only; they leave out the between-study variance (\u03c4\u00b2).")
        foot.append((tau_note, False))
        if o.include_tau2 and not with_tau:
            foot.append(("This result has no \u03c4\u00b2, so it could not be included.", False))
    if state == "descriptive":
        foot.append((f"Studies only, not pooled. {why}.", False))
    if want and len(names) > len(MARKERS):
        foot.append((f"The {len(names)} subgroups are not marked: there are too many to tell apart.", False))
    foot.append(("Asymmetry can have many causes, for example real differences between small and large studies, or chance.",
                 False))
    left_out = len(inc) - len(pts)
    if left_out:
        foot.append((f"Not shown: {_count(left_out, 'included study', 'included studies')} without an own estimate and "
                     "standard error.", False))
    outside = sum(1 for p in pts if not xlim[0] <= p["x"] <= xlim[1])
    if outside:
        foot.append((f"Outside the chosen axis: {_count(outside, 'study', 'studies')}.", False))
    foot += _turned(c)
    title, axis = _title(c, o, "Funnel plot"), _log_name(c)
    fr = _Frame(11.0, title, f"Funnel plot: {_low1(axis)} against its standard error. Studies with small standard errors "
                "are at the top.", o, foot)
    x0, w, h = 1.45, 11.0 - 1.45 - MARGIN, 4.7
    rows_ = _legend_rows([_clean(g) if g is not None else "no subgroup value" for g in groups], w)
    leg_h = 0.3 * len(rows_) + (0.1 if rows_ else 0)
    y0 = fr.foot_h + 0.78 + leg_h
    H = fr.head_h + h + y0
    xt, yt = ticks(*xlim, False, w), ticks(0.0, top_se, False, h)
    many = len(pts) > 300
    size = 60 if len(pts) <= 60 else 14 if many else 34

    def draw(_p: int):
        fig = fr.figure(H, 0, 1, [t for r in rows_ for _i, t in r])
        col = fr.col
        ax = fr.axes(x0, y0, w, h, xlim, (top_se, 0.0))
        ax.set_gid("sx-funnel-axes")
        _set_ticks(ax, "x", xt)
        _set_ticks(ax, "y", yt)
        if lim:
            ax.fill_betweenx(lim["se"], lim["low"], lim["high"], color=col["band"], lw=0, zorder=0, gid="sx-limit-area")
            for k in ("low", "high"):
                ax.plot(lim[k], lim["se"], "--", color=col["mark"], lw=1.4, zorder=1, gid=f"sx-limit-{k}")
        if (not center or center["id"] != "null") and xlim[0] <= 0 <= xlim[1]:
            ax.plot([0, 0], [0, top_se], ls=":", color=col["grey"], lw=1.4, zorder=1, gid="sx-null")
        if center:
            ax.plot([center["x"]] * 2, [0, top_se], color=col["mark"], lw=1.5, zorder=1, gid="sx-center")
        look = {"s": size, "c": col["line"], "edgecolors": "white", "linewidths": 0.4 if many else 0.8}
        for m in MARKERS:
            own = [p for p in pts if p["marker"] == m]
            if own:
                ax.scatter([p["x"] for p in own], [p["se"] for p in own], marker=m, zorder=3, clip_on=o.xlim is not None,
                           gid="sx-points", **look)
        fr.text(x0 + w / 2, y0 - 0.55, axis, BODY, True, "ink", "center")
        fr.text(0.72, y0 + h / 2, "Standard error", BODY, True, "ink", "center", rotation=90)
        for j, r in enumerate(rows_):
            fr.legend(x0, y0 - 0.88 - 0.3 * j, "Subgroup:" if j == 0 else "",
                      [(MARKERS[i], dict(look, s=60, linewidths=0.8), t) for i, t in r])
        return fig

    r_ = max(0.09, math.sqrt(size) / 72)
    hits = _hit_boxes(((p["row"], x0 + (p["x"] - xlim[0]) / (xlim[1] - xlim[0]) * w, H - y0 - h + p["se"] / top_se * h, r_)
                       for p in pts if xlim[0] <= p["x"] <= xlim[1]))
    out = MetaPlot("funnel", title=title, notes=[t for t, _b in foot], sizes=[(11.0, H)], _draw=draw, _hits=[hits])
    out.order = [p["row"] for p in sorted(pts, key=lambda p: (p["se"], p["row"]))]
    out._tips = {p["row"]: _tip(p["label"], p["row"], [f"{short} {p['text']}", f"standard error {_value(p['se'])}"]
                                + ([f"subgroup {p['group']}"] if p["group"] else [])) for p in pts}
    out.data = {"state": state, "points": pts, "center": center, "limits": lim, "xlim": list(xlim),
                "ylim": [top_se, 0.0], "xticks": xt, "yticks": yt, "null": 0.0, "xlabel": axis, "ylabel": "Standard error"}
    out.table = Table(f"Funnel plot: {axis}", ["row", "study", "effect (analysis scale)", "standard_error", "shown",
                                              "subgroup"],
                      [[p["row"], p["label"], p["x"], p["se"], p["text"], p["group"] or ""] for p in pts],
                      notes=" ".join(out.notes))
    pooled = f"pooled estimate of k = {c['counts']['k']} studies: {_interval(f, c['main'])}. " if state == "fitted" else ""
    out.alt = (f"Funnel plot of {len(pts)} studies: {_low1(axis)} against its standard error, small standard errors at the "
               f"top. {name}, {pooled or 'nothing was pooled. '}"
               + (f"Center line: {center['name']}. " if center else "No center line. ")
               + (tau_note or "No sampling limits are drawn."))
    return out


def _legend_rows(names: list[str], width: float) -> list[list[tuple[int, str]]]:
    rows: list[list[tuple[int, str]]] = []
    x = math.inf
    for i, s in enumerate(names):
        t = wrap(s, 2.6, SMALL, False, 1)[0][0]
        need = text_width(t, SMALL) + 0.55
        if x + need > width:
            rows.append([])
            x = text_width("Subgroup:", SMALL) + 0.35
        rows[-1].append((i, t))
        x += need
    return rows


def _hit_boxes(points: Any) -> list[tuple[int, float, float, float, float]]:
    return [(row, x - r, y - r, x + r, y + r) for row, x, y, r in points]


# ---- bubble plot ------------------------------------------------------------------------------------------------------

def _band(c: dict[str, Any], line: dict[str, Any], center: float) -> str:
    """Adds `low` and `high` to the line, from `regression.vcov` (it contains the interval factor) and the quantile of the
    interval method. Returns the reason if that is not possible."""
    r = c["regression"]
    v = r.get("vcov")
    if v is None:
        return "The confidence band is not shown: the result does not contain the covariance of the coefficients."
    try:
        v = [[float(x) for x in row] for row in v]
        same = (len(v) == 2 and all(len(row) == 2 and all(math.isfinite(x) for x in row) for row in v)
                and math.isclose(v[0][1], v[1][0], rel_tol=1e-6, abs_tol=1e-9 * math.sqrt(abs(v[0][0] * v[1][1])))
                and all(math.isclose(math.sqrt(v[i][i]), r["se"][i], rel_tol=1e-6) for i in (0, 1)))
    except (TypeError, ValueError):
        same = False
    if not same:
        return "The confidence band is not shown: the covariance of the coefficients does not match their standard errors."
    q = 0.5 + c["level"] / 2
    if _syn(c, "test") == "z":
        crit = statistics.NormalDist().inv_cdf(q)
    else:
        from scipy.stats import t

        crit = float(t.ppf(q, r["df"]))
    half = [crit * math.sqrt(max(0.0, v[0][0] + 2 * (x - center) * v[0][1] + (x - center) ** 2 * v[1][1]))
            for x in line["x"]]
    line["low"] = [y - h for y, h in zip(line["y"], half)]
    line["high"] = [y + h for y, h in zip(line["y"], half)]
    return ""


def _legend_weights(top: float, least: float) -> list[float]:
    """Up to three round weights in the range of the studies."""
    out: list[float] = []
    for t in (top, top / 4, top / 16):
        m = 10.0 ** math.floor(math.log10(t))
        v = next(k * m for k in (5, 2, 1) if k * m <= t * (1 + 1e-9))
        if not out or least * 0.5 < v < out[-1] * 0.7:
            out.append(v)
    return out[::-1]


def bubble(contract: dict[str, Any], options: BubbleOptions | dict[str, Any] | None = None) -> MetaPlot:
    o, c = _options(BubbleOptions, options), contract
    state, why = _gate(c)
    if not state:
        return MetaPlot("bubble", why)
    mod = c.get("moderator") or {}
    if mod.get("kind") != "continuous":
        return MetaPlot("bubble", "No plot: a bubble plot needs a continuous moderator.")
    f, (name, short), ratio = _texts(c), _measure(c), c["ratio"]
    label = _clean(_syn(c, "columns", {}).get("moderator")) or "Moderator"
    inc = [x for x in c["studies"] if x["state"] == "included"]
    pts = [{"row": x["row"], "label": _clean(x["label"]) or f"row {x['row']}", "x": float(x["moderator"]), "y": x["yi"],
            "weight": x["weight"] if _ok(x.get("weight")) else None, "text": _interval(f, x, "yi"),
            "shown": x.get("shown")} for x in inc if _ok(x.get("yi")) and _ok(x.get("moderator"))]
    if not pts:
        return MetaPlot("bubble", "No plot: no study has both an estimate and a moderator value.")
    if not _drawable([v for p in pts for v in (p["x"], p["y"])]):
        return MetaPlot("bubble", "No plot: an effect or moderator value is too large for an axis.")
    heavy = max(p["weight"] or 0 for p in pts)
    for p in pts:
        p["diameter_pt"] = max(3.0, BUBBLE_PT * math.sqrt((p["weight"] or 0) / heavy)) if heavy else 8.0
    lo, hi = min(p["x"] for p in pts), max(p["x"] for p in pts)
    r, line, no_line, no_band = c.get("regression"), None, "", ""
    if state != "fitted":
        no_line = why if state == "descriptive" else "One study: nothing was pooled"
    elif not r or "withheld" in r:
        held = [r["withheld"]] if r else mod.get("withheld") or []
        no_line = "; ".join(_refusal_text(w) for w in held) or "The regression was not run"
    if not no_line:
        ctr = float(_syn(c, "moderator_center", 0.0))
        xs = [lo + (hi - lo) * i / 100 for i in range(100)] + [hi]
        line = {"x": xs, "y": [r["b"][0] + r["b"][1] * (x - ctr) for x in xs], "center": ctr}
        no_band = _band(c, line, ctr) if o.band else ""
    xlim = o.xlim or _pad(lo, hi, 0.07)
    ys = [p["y"] for p in pts] + (line["y"] if line else [])
    y_lo, y_hi = min(ys), max(ys)
    d = y_hi - y_lo
    if line and "low" in line:                                            # the band may use at most as much again
        y_lo, y_hi = max(min(y_lo, *line["low"]), y_lo - d), min(max(y_hi, *line["high"]), y_hi + d)
    if 0 < y_lo < d:                                                      # show the null when it is near
        y_lo = 0.0
    if 0 < -y_hi < d:
        y_hi = 0.0
    ylim = _pad(y_lo, y_hi, 0.09)
    null_in = ylim[0] <= 0 <= ylim[1]
    lev = _pct(c["level"])
    parts = ["Circle: study"] + (["Solid line: fitted line"] if line else []) + (
        [f"Shading: {lev} confidence band of the line"] if line and "low" in line else []) + (
        ["Dotted line: no difference"] if null_in else [])
    foot: list[tuple[str, bool]] = [("   \u2022   ".join(parts), True)]
    if line:
        main_note = (f"The line covers the observed range only. Slope {_value(r['b'][1])}"
                     f"{' on the log scale' if ratio else ''} per unit of {label} ({lev} CI {_value(r['lb'][1])} to "
                     f"{_value(r['ub'][1])}).")
    else:
        main_note = f"No fitted line. {no_line}."
    foot.append((main_note, False))
    if no_band:
        foot.append((no_band, False))
    if line:
        foot.append(("Differences between studies are associations; they do not show a cause and do not apply to individual "
                     "persons.", False))
    n_no = len(inc) - len(pts)
    if n_no:
        foot.append((f"Not shown: {_count(n_no, 'included study', 'included studies')} without a moderator value or an own "
                     "estimate.", False))
    outside = sum(1 for p in pts if not xlim[0] <= p["x"] <= xlim[1])
    if outside:
        foot.append((f"Outside the chosen axis: {_count(outside, 'study', 'studies')}.", False))
    foot += _turned(c)
    title = _title(c, o, "Bubble plot")
    fr = _Frame(11.0, title, f"Bubble plot: {_low1(name)} by {label}" + (", log-spaced axis." if ratio else "."), o, foot)
    x_lab = wrap(label, 8.0, BODY, True, 2)[0]
    x0, w, h = 1.45, 11.0 - 1.45 - MARGIN, 4.7
    leg = _legend_weights(heavy, min(p["weight"] or 0 for p in pts)) if heavy else []
    leg_h = 0.55 if leg else 0.0
    yb = fr.foot_h + 0.6 + _lh(BODY) * len(x_lab) + leg_h
    H = fr.head_h + h + yb
    xt, yt = ticks(*xlim, False, w), ticks(*ylim, ratio, 2 * h)

    def draw(_p: int):
        fig = fr.figure(H, 0, 1, [label])
        col = fr.col
        look = {"facecolors": col["line"] + "66", "edgecolors": col["line"], "linewidths": 0.9}
        ax = fr.axes(x0, yb, w, h, xlim, ylim)
        ax.set_gid("sx-bubble-axes")
        _set_ticks(ax, "x", xt)
        _set_ticks(ax, "y", yt)
        if null_in:
            ax.plot(xlim, [0, 0], ls=":", color=col["grey"], lw=1.4, zorder=1, gid="sx-null")
        if line:
            if "low" in line:
                ax.fill_between(line["x"], line["low"], line["high"], color=col["band"], lw=0, zorder=0, gid="sx-band")
            ax.plot(line["x"], line["y"], color=col["mark"], lw=1.8, zorder=3, gid="sx-line")
        big = sorted(pts, key=lambda p: -p["diameter_pt"])                # small circles stay on top
        ax.scatter([p["x"] for p in big], [p["y"] for p in big], s=[p["diameter_pt"] ** 2 for p in big], zorder=2,
                   clip_on=o.xlim is not None, gid="sx-points", **look)
        for j, s in enumerate(x_lab):
            fr.text(x0 + w / 2, yb - 0.5 - _lh(BODY) * j, s, BODY, True, "ink", "center")
        fr.text(0.72, yb + h / 2, wrap(name, h, BODY, True, 1)[0][0], BODY, True, "ink", "center", rotation=90)
        if leg:
            fr.legend(x0, fr.foot_h + leg_h / 2 + 0.02, "Weight in the pooled result:",
                      [("o", dict(look, s=max(9.0, BUBBLE_PT ** 2 * v / heavy)), f"{100 * v:.2g}%") for v in leg])
        return fig

    hits = _hit_boxes((p["row"], x0 + (p["x"] - xlim[0]) / (xlim[1] - xlim[0]) * w,
                       H - yb - (p["y"] - ylim[0]) / (ylim[1] - ylim[0]) * h, max(0.09, p["diameter_pt"] / 144))
                      for p in pts if xlim[0] <= p["x"] <= xlim[1])
    out = MetaPlot("bubble", title=title, notes=[t for t, _b in foot], sizes=[(11.0, H)], _draw=draw, _hits=[hits])
    out.order = [p["row"] for p in sorted(pts, key=lambda p: (p["x"], p["row"]))]
    out._tips = {p["row"]: _tip(p["label"], p["row"], [f"{short} {p['text']}", f"{label} {_value(p['x'])}"]
                                + ([f"weight {_percent(p['weight'])}"] if p["weight"] is not None else [])) for p in pts}
    out.data = {"state": state, "ratio": ratio, "points": pts, "line": line, "no_line": no_line, "no_band": no_band,
                "xlim": list(xlim), "ylim": list(ylim), "xticks": xt, "yticks": yt, "null": 0.0, "legend": leg,
                "xlabel": label, "ylabel": name}
    out.table = Table(f"Bubble plot: {name} by {label}", ["row", "study", "moderator", "estimate", "weight_percent", "shown"],
                      [[p["row"], p["label"], p["x"], p["shown"], 100 * p["weight"] if p["weight"] is not None else None,
                        p["text"]] for p in pts], notes=" ".join(out.notes))
    pooled = f"Pooled estimate of k = {c['counts']['k']} studies: {_interval(f, c['main'])}. " if state == "fitted" else ""
    out.alt = (f"Bubble plot of {_count(len(pts), 'study', 'studies')}: {_low1(name)} by {label}, observed from "
               f"{_value(lo)} to {_value(hi)}. {pooled}{main_note}")
    return out
