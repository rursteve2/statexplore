"""Regenerate src/statexplore/teaching_library/data/manifest.json (schema, library version, reviewed date, SHA-256 of
every content file, CRLF-normalised). Run after a reviewed content change: python tools/teach_library_manifest.py"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from statexplore import teaching_library as TL  # noqa: E402
from statexplore.teaching_library import schema as S  # noqa: E402

root = Path(TL.__file__).parent / "data"
files = {rel: TL.file_digest(root.joinpath(*rel.split("/"))) for rel in TL.content_files()}
man = {"schema": S.SCHEMA, "library_version": TL.LIBRARY_VERSION, "reviewed": "2026-12-11",
       "note": "Content files are validated by statexplore.teaching_library.validate_all and checked against native R "
               "by tests/test_v150_teach_library.py; a file whose digest differs from this manifest is refused.",
       "files": files}
(root / "manifest.json").write_bytes((json.dumps(man, indent=2, sort_keys=True) + "\n").encode("utf-8"))
lib = TL.load_unchecked()
problems = TL.validate_all(lib)
print(f"{len(files)} files; {len(lib.lessons)} lessons; problems: {len(problems)}")
for p in problems[:40]:
    print(" ", p)
