"""Teaching Studio 2.0 structured teaching library (v1.5.0, T01-T09; owner decisions OD01, OD04, OD25).

A versioned, offline library shipped as JSON data files in ``teaching_library/data``:

    data/manifest.json          schema id, library version, reviewed date, SHA-256 of every content file
    data/lessons/*.json         one lesson per file (schema.validate_lesson)
    data/references/*.json      citation id -> reference (primary sources, guidelines, software documentation)
    data/glossary.json          glossary terms with synonyms and linked lessons
    data/formula.json           R model-formula operator reference
    data/exercises/*.json       optional exercises (schema.validate_exercise)
    data/overlay_rev1.json      versioned corrections of the rev1 library cards (rev1 text kept verbatim)

The library preserves the approved Teaching and Reporting Library rev1 cards (``analysis.teaching_cards``, unchanged)
and its supplement S1 (``analysis.teaching_supplement``); a lesson names its rev1 card and the renderer shows that
card's text with any overlay correction as a read-time notice. ``load()`` validates everything and refuses (raises
LibraryError) a library with any defect: an invalid, unreviewed or tampered lesson is never shown.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from functools import lru_cache
from importlib import resources
from typing import Any

from . import schema as S

LIBRARY_VERSION = "2.0.0"


class LibraryError(RuntimeError):
    """The shipped library is missing, malformed, tampered with or fails validation."""


def _data_dir():
    return resources.files(__package__) / "data"


def _read_json(path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def file_digest(path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def content_files() -> list[str]:
    """Relative paths (posix) of every content file of the library (all but the manifest)."""
    root = _data_dir()
    out: list[str] = []
    for top in sorted(root.iterdir(), key=lambda p: p.name):
        if top.name == "manifest.json":
            continue
        if top.is_dir():
            out += [f"{top.name}/{p.name}" for p in sorted(top.iterdir(), key=lambda p: p.name)
                    if p.name.endswith(".json")]
        elif top.name.endswith(".json"):
            out.append(top.name)
    return out


@dataclass
class Library:
    manifest: dict[str, Any]
    lessons: dict[str, dict[str, Any]]
    references: dict[str, dict[str, Any]]
    glossary: list[dict[str, Any]]
    formula: list[dict[str, Any]]
    exercises: dict[str, dict[str, Any]]
    overlay: list[dict[str, Any]]
    route_index: dict[str, list[str]] = field(default_factory=dict)

    @property
    def version(self) -> str:
        return str(self.manifest.get("library_version"))

    def lesson(self, lesson_id: str) -> dict[str, Any]:
        try:
            return self.lessons[lesson_id]
        except KeyError:
            raise LibraryError(f"unknown lesson {lesson_id!r}") from None

    def lessons_for_route(self, route: str) -> list[dict[str, Any]]:
        return [self.lessons[i] for i in self.route_index.get(route, [])]

    def overlay_for(self, card: str | None) -> list[dict[str, Any]]:
        return [o for o in self.overlay if o.get("card") == card] if card else []


def rev1_cards() -> dict[str, dict[str, str]]:
    from ..analysis.teaching_cards import CARDS
    from ..analysis.teaching_supplement import SUPPLEMENT_CARDS

    cards = dict(CARDS)
    cards.update({f"S1:{k}": v for k, v in SUPPLEMENT_CARDS.items()})
    return cards


def validate_all(lib: Library, *, strict_links: bool = True) -> list[str]:
    """Every problem of a loaded library (empty = valid). ``strict_links`` checks example / exercise ids too."""
    from .routes import all_routes

    out: list[str] = []
    routes = set(all_routes())
    refs = set(lib.references)
    for rid, ref in lib.references.items():
        out += S.validate_reference(rid, ref)
    lids = set(lib.lessons)
    cards = rev1_cards()
    exs = exrs = None
    if strict_links:
        from . import examples as _ex

        exs, exrs = set(_ex.example_ids()), set(lib.exercises)
    for les in lib.lessons.values():
        out += S.validate_lesson(les, routes=routes, refs=refs, lessons=lids, examples=exs, exercises=exrs,
                                 cards=set(cards))
    for e in lib.glossary:
        out += S.validate_glossary_entry(e, lids)
    for e in lib.formula:
        out += S.validate_formula_entry(e)
    for e in lib.exercises.values():
        out += S.validate_exercise(e, lids)
    for o in lib.overlay:
        out += S.validate_overlay(o, cards)
    return out


def load_unchecked(verify_manifest: bool = True) -> Library:
    """Read the data files (manifest digests checked unless ``verify_manifest`` is False -- authoring tools only)."""
    root = _data_dir()
    if not root.is_dir():
        raise LibraryError("the teaching library data folder is missing from this installation")
    present = content_files()
    manifest = _read_json(root / "manifest.json") if (root / "manifest.json").is_file() else {}
    if verify_manifest:
        if manifest.get("schema") != S.SCHEMA:
            raise LibraryError(f"teaching library schema {manifest.get('schema')!r} is not {S.SCHEMA!r}")
        listed = manifest.get("files") or {}
        if sorted(listed) != present:
            raise LibraryError("teaching library files differ from the manifest: unlisted "
                               f"{sorted(set(present) - set(listed))}, missing {sorted(set(listed) - set(present))}")
        for rel, sha in listed.items():
            if file_digest(root.joinpath(*rel.split("/"))) != sha:
                raise LibraryError(f"teaching library file {rel} does not match its manifest digest")
    lessons: dict[str, dict[str, Any]] = {}
    references: dict[str, dict[str, Any]] = {}
    exercises: dict[str, dict[str, Any]] = {}
    for rel in present:
        data = _read_json(root.joinpath(*rel.split("/")))
        if rel.startswith("lessons/"):
            if data.get("id") in lessons:
                raise LibraryError(f"duplicate lesson id {data.get('id')}")
            lessons[data.get("id")] = data
        elif rel.startswith("references/"):
            for k, v in data.items():
                if k in references and references[k] != v:
                    raise LibraryError(f"reference {k} defined twice with different content")
                references[k] = v
        elif rel.startswith("exercises/"):
            for e in data:
                if e.get("id") in exercises:
                    raise LibraryError(f"duplicate exercise id {e.get('id')}")
                exercises[e.get("id")] = e
    glossary = _read_json(root / "glossary.json") if (root / "glossary.json").is_file() else []
    formula = _read_json(root / "formula.json") if (root / "formula.json").is_file() else []
    overlay = _read_json(root / "overlay_rev1.json") if (root / "overlay_rev1.json").is_file() else []
    idx: dict[str, list[str]] = {}
    for lid in sorted(lessons):
        for r in lessons[lid].get("routes", []):
            idx.setdefault(r, []).append(lid)
    return Library(manifest, lessons, references, glossary, formula, exercises, overlay, idx)


@lru_cache(maxsize=1)
def load() -> Library:
    """The validated shipped library (cached). Raises LibraryError on any defect."""
    lib = load_unchecked()
    problems = validate_all(lib)
    if problems:
        raise LibraryError(f"teaching library failed validation ({len(problems)} problem(s)); first: {problems[0]}")
    return lib


# ---- search / browse ------------------------------------------------------------------------------------------------

_WORD = re.compile(r"[a-z0-9]+")


def _norm(text: str) -> list[str]:
    return _WORD.findall(text.lower().replace("-", " "))


def search(query: str, lib: Library | None = None, limit: int = 50) -> list[tuple[str, str]]:
    """(kind, id) hits for a query over lesson titles, synonyms, summaries, matrix ids, glossary terms and synonyms.
    Every query word must match a word (exact or prefix); exact title / synonym hits rank first. ``kind`` is "lesson"
    or "glossary"."""
    lib = lib or load()
    words = _norm(query)
    if not words:
        return []
    scored: list[tuple[int, str, str, str]] = []

    def score(fields: list[tuple[str, int]]) -> int:
        total = 0
        for w in words:
            best = 0
            for text, weight in fields:
                toks = _norm(text)
                if w in toks:
                    best = max(best, weight * 2)
                elif any(t.startswith(w) for t in toks):
                    best = max(best, weight)
            if best == 0:
                return 0
            total += best
        return total

    for lid, les in lib.lessons.items():
        s = score([(les["title"], 5), (" ".join(les.get("synonyms", [])), 4), (les.get("summary", ""), 1),
                   (" ".join(les.get("matrix_ids", [])), 3)])
        if s:
            scored.append((-s, les["title"].lower(), "lesson", lid))
    for g in lib.glossary:
        s = score([(g["term"], 5), (" ".join(g.get("synonyms", [])), 4)])
        if s:
            scored.append((-s, g["term"].lower(), "glossary", g["term"]))
    scored.sort()
    return [(k, i) for _s, _t, k, i in scored[:limit]]


def browse(facet: str, value: str, lib: Library | None = None) -> list[str]:
    """Lesson ids whose browse facet (objective / variables / design / family) includes ``value``."""
    lib = lib or load()
    out = []
    for lid, les in sorted(lib.lessons.items(), key=lambda kv: kv[1]["title"].lower()):
        v = les["browse"].get(facet)
        if (isinstance(v, list) and value in v) or v == value:
            out.append(lid)
    return out


def families(lib: Library | None = None) -> list[str]:
    lib = lib or load()
    return sorted({les["browse"]["family"] for les in lib.lessons.values()})


# ---- coverage (T02): every production route has a lesson or an explicit, reasoned exception -------------------------

# route id -> reason. Empty: every enumerated production route currently has an applicable lesson. An entry here needs
# an owner-approved reason (spec 04 section 6: "zero supported endpoints lacking applicable lesson ... or explicit
# owner-approved exception").
EXCEPTIONS: dict[str, str] = {}


def uncovered_routes(lib: Library | None = None, routes: tuple[str, ...] | None = None) -> list[str]:
    """Production routes without a lesson and without an explicit exception (the coverage test requires none)."""
    from .routes import all_routes

    lib = lib or load()
    return [r for r in (routes if routes is not None else all_routes())
            if r not in lib.route_index and r not in EXCEPTIONS]
