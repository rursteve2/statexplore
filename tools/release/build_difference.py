"""Explains the byte differences between two built StatExplore folders of one commit (MA-043). It only reads.

    <venv python> tools/release/build_difference.py <first StatExplore folder> <second StatExplore folder> [--out REPORT.json]

Exit status 0 when both folders hold the same files and every difference is one of two known, harmless classes:
  _internal/base_library.zip  the same members with the same bytes and metadata, in another order
  StatExplore.exe             PE link time (file header and debug directory) and the checksum that follows from it
1 otherwise. Needs pefile (a dependency of PyInstaller on Windows)."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import zipfile
from pathlib import Path


def tree(root: Path) -> dict[str, str]:
    out = {}
    for p in root.rglob("*"):
        if p.is_file():
            with open(p, "rb") as fh:
                h = hashlib.sha256()
                while block := fh.read(1 << 20):
                    h.update(block)
            out[p.relative_to(root).as_posix()] = h.hexdigest()
    return out


def zip_difference(a: Path, b: Path) -> dict:
    def read(p):
        with zipfile.ZipFile(p) as z:
            return [(i.filename, i.date_time, i.compress_type, i.external_attr, i.create_system, i.extra, z.read(i))
                    for i in z.infolist()], z.comment
    (x, cx), (y, cy) = read(a), read(b)
    changed = sorted({m[0] for m in set(x) ^ set(y)})
    return {"members": len(x), "members_with_other_content_or_metadata": changed,
            "positions_with_another_member": sum(m[0] != n[0] for m, n in zip(x, y)),
            "explained": not changed and len(x) == len(y) and cx == cy}


def exe_difference(a: Path, b: Path) -> dict:
    import pefile
    x, y = a.read_bytes(), b.read_bytes()

    def neutral(data):
        pe = pefile.PE(data=data)
        info = {"link_time": pe.FILE_HEADER.TimeDateStamp, "checksum": pe.OPTIONAL_HEADER.CheckSum}
        pe.FILE_HEADER.TimeDateStamp = pe.OPTIONAL_HEADER.CheckSum = 0
        for e in getattr(pe, "DIRECTORY_ENTRY_DEBUG", []):
            e.struct.TimeDateStamp = 0
        return info, bytes(pe.write())
    (ix, nx), (iy, ny) = neutral(x), neutral(y)
    return {"size": [len(x), len(y)], "offsets_of_other_bytes": [hex(i) for i, (p, q) in enumerate(zip(x, y)) if p != q][:64],
            "first": ix, "second": iy, "explained": nx == ny}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("first"); ap.add_argument("second"); ap.add_argument("--out")
    a = ap.parse_args(argv)
    ra, rb = Path(a.first), Path(a.second)
    ta, tb = tree(ra), tree(rb)
    rep = {"files": [len(ta), len(tb)], "only_in_one": sorted(set(ta) ^ set(tb)), "other_bytes": {}}
    for n in sorted(k for k in set(ta) & set(tb) if ta[k] != tb[k]):
        how = {"_internal/base_library.zip": zip_difference, "StatExplore.exe": exe_difference}.get(n)
        rep["other_bytes"][n] = {"sha256": [ta[n], tb[n]], **(how(ra / n, rb / n) if how else {"explained": False})}
    rep["ok"] = bool(ta) and not rep["only_in_one"] and all(d["explained"] for d in rep["other_bytes"].values())
    text = json.dumps(rep, indent=1)
    if a.out:
        Path(a.out).write_text(text, encoding="utf-8")
    print(text)
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
