"""Safe R text for educational code (contract 05 §2, R05): names, strings, comments and formulas.

Nothing user-supplied is ever pasted into R code as code. Variable names become
- a bare symbol when the name is already a syntactic R name (``age``),
- a backtick-quoted symbol when it is printable ASCII without a backtick or backslash (`` `score (pre)` ``,
  `` `log(x)` `` -- a NAME, never the expression log(x)),
- otherwise an explicit alias column (``col_3``) that the data block renames from the exact original name, written
  as an escaped R string literal (Unicode, quotes, backticks, newlines and control characters all survive).
Free text (labels, filter descriptions, file names) only appears in comments through ``comment_text`` (no line break
or control character can end a comment) or inside string literals through ``r_str``.
"""
from __future__ import annotations

import re
import unicodedata

from ...rbridge.codegen import r_num, r_str  # noqa: F401  (re-exported: the one string-literal writer)

_SYNTACTIC = re.compile(r"^(?:[A-Za-z][A-Za-z0-9._]*|\.(?:[A-Za-z._][A-Za-z0-9._]*)?)$")
_RESERVED = frozenset({"if", "else", "repeat", "while", "function", "for", "next", "break", "TRUE", "FALSE", "NULL",
                       "Inf", "NaN", "NA", "NA_integer_", "NA_real_", "NA_character_", "NA_complex_", "in", "T", "F"})


def is_syntactic(name: str) -> bool:
    return bool(_SYNTACTIC.match(name)) and name not in _RESERVED and not re.match(r"^\.\.\d*$", name) \
        and not re.match(r"^\.\d", name)


def backtick_ok(name: str) -> bool:
    """Printable ASCII without ` and \\ : safe between backticks with no escape processing."""
    return bool(name) and all(32 <= ord(c) < 127 for c in name) and "`" not in name and "\\" not in name


def symbol(name: str) -> str | None:
    """The R symbol for a column name, or None when the name needs an alias column."""
    if is_syntactic(name):
        return name
    if backtick_ok(name):
        return f"`{name}`"
    return None


def comment_text(text: object, limit: int = 160) -> str:
    """Text safe inside an R comment: one line, no control / line-separator characters (escaped as \\uXXXX), printable
    Unicode letters kept readable, truncated with an ellipsis."""
    out = []
    for ch in str(text):
        o = ord(ch)
        cat = unicodedata.category(ch)
        if o < 32 or 0x7F <= o < 0xA0 or cat in ("Zl", "Zp", "Cc", "Cf", "Cs", "Co", "Cn"):
            out.append(f"\\u{o:04x}" if o <= 0xFFFF else f"\\U{o:08x}")
        else:
            out.append(ch)
    s = "".join(out)
    return s if len(s) <= limit else s[: limit - 1] + "…"


# Column names mice uses for its own long-format / plotting data (complete(action = "long"), as.mids, densityplot ...):
# a user column with one of these names breaks mice (SX150-AUD-021 review: densityplot failed with "factor level [3]
# is duplicated"), so scripts for mice give it an alias like any non-syntactic name.
MICE_RESERVED = frozenset({".imp", ".id"})


class Names:
    """R column names for the original variable names of one script (stable, collision-free aliases)."""

    def __init__(self, names: list[str], *, syntactic_only: bool = False):
        self.syntactic_only = syntactic_only     # packages that build formulas from column names (mice)
        self.original: list[str] = []
        self.r: dict[str, str] = {}        # original name -> R column name (as used in data frames)
        self.sym: dict[str, str] = {}      # original name -> R symbol (bare or backticked)
        taken = {n for n in names if self._sym(n) is not None}
        for n in names:
            self.add(n, taken)

    def add(self, name: str, taken: set[str] | None = None) -> None:
        if name in self.r:
            return
        taken = taken if taken is not None else set(self.r.values())
        s = self._sym(name)
        if s is not None:
            self.r[name], self.sym[name] = name, s
        else:
            base = re.sub(r"[^A-Za-z0-9]+", "_", unicodedata.normalize("NFKD", name).encode("ascii", "ignore")
                          .decode()).strip("_").lower()[:24] or "var"
            base = base if re.match(r"^[a-z]", base) else f"v_{base}"
            k, cand = 1, f"{base}_col"
            while cand in taken or cand in self.r.values():
                k += 1
                cand = f"{base}_col{k}"
            self.r[name], self.sym[name] = cand, cand
        self.original.append(name)
        taken.add(self.r[name])

    def _sym(self, name: str) -> str | None:
        if self.syntactic_only:
            return name if is_syntactic(name) and name not in MICE_RESERVED else None
        return symbol(name)

    @property
    def aliased(self) -> list[tuple[str, str]]:
        return [(n, self.r[n]) for n in self.original if self.r[n] != n]

    def s(self, name: str) -> str:
        """Symbol for formulas / $ access."""
        return self.sym[name]

    def q(self, name: str) -> str:
        """String literal of the R column name (for data[["..."]] and c(...))."""
        return r_str(self.r[name])

    def dollar(self, frame: str, name: str) -> str:
        return f"{frame}${self.sym[name]}"


def rvec_str(items) -> str:
    return "c(" + ", ".join(r_str(x) for x in items) + ")"


def r_number(x) -> str:
    """A number written for reading: integers without '.0', otherwise the shortest round-trip repr."""
    f = float(x)
    if f.is_integer() and abs(f) < 1e15:
        return str(int(f))
    return r_num(f)
