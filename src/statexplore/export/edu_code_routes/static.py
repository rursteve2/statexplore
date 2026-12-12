"""Static safety scan of generated educational R code (contract 05 §3).

Rules (checked on the CODE part, i.e. outside comments and string literals, and on string literals separately):
no StatExplore internals (sx_ helpers, the worker's `dat` / `sx_d` frames, sx_names), no eval / parse of text, no
source() / system calls, no package installation or network access, no absolute or user-specific paths, balanced
syntax delimiters. Used by `edu_code._from_script` (fail closed: offending code is never shown) and by the tests.
"""
from __future__ import annotations

import re

_FORBIDDEN_CALLS = ("eval", "evalq", "parse", "source", "sys.source", "system", "system2", "shell", "shell.exec",
                    "install.packages", "download.file", "url", "curl", "socketConnection", "Sys.setenv",
                    "remove.packages", "update.packages", "setwd", "unlink", "file.remove", "q", "quit", "assign",
                    "get", "do.call", "browseURL", "library.dynam", "dyn.load", "Rscript")
_CALL = re.compile(r"(?<![A-Za-z0-9._$@])(" + "|".join(re.escape(c) for c in _FORBIDDEN_CALLS) + r")\s*\(")
_INTERNAL = re.compile(r"(?<![A-Za-z0-9._`])(sx_[A-Za-z0-9_.]*|sx_names|statexplore)\b")
_WORKER_FRAME = re.compile(r"(?<![A-Za-z0-9._`])(dat|sx_d)\$")
_ABS_PATH = re.compile(r"^(?:[A-Za-z]:[\\/]|/|~[\\/]|\\\\)|[\\/](?:Users|home)[\\/]", re.I)
_PKG_COLON = re.compile(r"(?<![A-Za-z0-9._])([A-Za-z][A-Za-z0-9.]*):::")


def split(code: str) -> tuple[str, list[str]]:
    """(code with comments removed and strings blanked, list of string-literal contents). Backticked names count as
    code (blanked contents) so a name such as `log(x)` is never read as a call."""
    out, strings, i, n = [], [], 0, len(code)
    while i < n:
        ch = code[i]
        if ch in "\"'`":
            j, buf = i + 1, []
            while j < n and code[j] != ch:
                if code[j] == "\\" and ch != "`":
                    buf.append(code[j:j + 2])
                    j += 2
                    continue
                if code[j] == "\\" and ch == "`":
                    buf.append(code[j:j + 2])
                    j += 2
                    continue
                buf.append(code[j])
                j += 1
            if ch != "`":
                strings.append("".join(buf))
            out.append(ch + "_" * max(0, len("".join(buf))) + ch)
            i = j + 1
        elif ch == "#":
            while i < n and code[i] != "\n":
                i += 1
        else:
            out.append(ch)
            i += 1
    return "".join(out), strings


def check(code: str) -> list[str]:
    problems: list[str] = []
    body, strings = split(code)
    for m in _CALL.finditer(body):
        problems.append(f"forbidden call {m.group(1)}()")
    for m in _INTERNAL.finditer(body):
        problems.append(f"StatExplore internal identifier {m.group(1)}")
    for m in _WORKER_FRAME.finditer(body):
        problems.append(f"worker data frame {m.group(1)}")
    for m in _PKG_COLON.finditer(body):
        problems.append(f"private package internals {m.group(1)}:::")
    for s in strings:
        if _ABS_PATH.search(s):
            problems.append("absolute or user-specific path in a string")
        if re.search(r"https?://", s):
            problems.append("network address in a string")
    for a, b in ("()", "[]", "{}"):
        if body.count(a) != body.count(b):
            problems.append(f"unbalanced {a}{b}")
    return sorted(set(problems))
