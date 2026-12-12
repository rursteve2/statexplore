"""Optional exercises (T07, owner decision OD20): deterministic answer checking with feedback and rationale.

No grading stakes, no account, no stored score: an answer is checked, feedback explains why each choice is right or
wrong, the correct answer can be revealed and the exercise reset. Numeric answers are verified against native R by
tests/test_v150_teach_library.py (r_check); a numeric answer outside the stated absolute tolerance, a non-number or a
non-finite value is never accepted as correct.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Any

from . import Library, load


@dataclass
class Feedback:
    exercise_id: str
    correct: bool
    message: str
    rationale: str
    per_option: list[str] = field(default_factory=list)
    accepted: bool = True          # False: the answer was not a valid answer at all (e.g. text for a numeric item)


_NUM = re.compile(r"^\s*[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?\s*$")


def check(exercise_id: str, answer: Any, lib: Library | None = None) -> Feedback:
    """Check one answer. Choice exercises take a list (or set) of option indices; numeric ones a number or numeric
    text (comma decimal separators are refused, not guessed)."""
    lib = lib or load()
    e = lib.exercises[exercise_id]
    if e["mode"] == "choice":
        if isinstance(answer, int) and not isinstance(answer, bool):
            answer = [answer]
        if not isinstance(answer, (list, tuple, set)) or not answer or not all(
                isinstance(i, int) and not isinstance(i, bool) and 0 <= i < len(e["options"]) for i in answer):
            return Feedback(exercise_id, False, "Choose at least one of the listed options.", "", [], accepted=False)
        chosen, right = sorted(set(answer)), sorted(set(e["correct"]))
        ok = chosen == right
        fb = [e["feedback"][i] for i in chosen]
        msg = "Correct." if ok else ("Not quite." if set(chosen) & set(right) else "Not correct.")
        return Feedback(exercise_id, ok, msg, e["rationale"], fb)
    # numeric
    if isinstance(answer, bool) or answer is None:
        return Feedback(exercise_id, False, "Enter a number.", "", accepted=False)
    if isinstance(answer, str):
        if not _NUM.match(answer):
            return Feedback(exercise_id, False, "Enter a number using a decimal point (for example 2.05).", "",
                            accepted=False)
        answer = float(answer)
    if not isinstance(answer, (int, float)) or not math.isfinite(float(answer)):
        return Feedback(exercise_id, False, "Enter a finite number.", "", accepted=False)
    ok = abs(float(answer) - float(e["answer"])) <= float(e["tolerance"])
    return Feedback(exercise_id, ok, "Correct." if ok else "Not correct; check the hint and try again.",
                    e["rationale"])


def reveal(exercise_id: str, lib: Library | None = None) -> str:
    lib = lib or load()
    e = lib.exercises[exercise_id]
    if e["mode"] == "choice":
        ans = "; ".join(e["options"][i] for i in e["correct"])
    else:
        ans = f"{e['answer']} (accepted within ±{e['tolerance']})"
    return f"Answer: {ans}\n\n{e['rationale']}"


def for_lesson(lesson_id: str, lib: Library | None = None) -> list[dict[str, Any]]:
    lib = lib or load()
    les = lib.lesson(lesson_id)
    ids = list(les.get("exercises", []))
    ids += [k for k, e in sorted(lib.exercises.items()) if lesson_id in e["lessons"] and k not in ids]
    return [lib.exercises[i] for i in ids if i in lib.exercises]
