"""OWN-160-14 sanitized replacement fixtures (append-only, new ids): StatExplore_Test50S_Reproducibility.sxp and
StatExplore_Test52S_Persistence.sxp, derived from the v1.3.4 fixtures tests/fixtures/v134/StatExplore_Test50_*.sxp /
StatExplore_Test52D_*.sxp (kept unchanged for the acceptance-kit pins until the kit workstream switches the kit).

    python make_sanitized.py <identity.json> [--key allowed_folders]

The only change: the user-folder prefix of the stored import path (meta 'source' JSON, "path") is replaced by a
neutral folder, generically (C:\\Users\\<any>\\OneDrive\\Documents\\ -> C:\\StatExplore\\fixtures\\); file names, every
other byte of meta and every other table row stay identical. The copy is VACUUMed so no old page keeps the replaced
text. The identifier is never written here: it is read from the private identity file only to verify (positive control
on each parent, 0 hits in each child, with tools/v160_closeout/scan_identifier.py). Writes the two fixtures,
SANITIZATION_LEDGER.csv and SHA256SUMS.txt (bytes, LF)."""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import re
import shutil
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
SRC = REPO / "tests" / "fixtures" / "v134"
PAIRS = [("StatExplore_Test50_Reproducibility.sxp", "StatExplore_Test50S_Reproducibility.sxp"),
         ("StatExplore_Test52D_Persistence.sxp", "StatExplore_Test52S_Persistence.sxp")]
PREFIX = re.compile(r'("path": "C:\\\\Users\\\\)[^\\"]+(\\\\OneDrive\\\\Documents\\\\)')
NEUTRAL = r'"path": "C:\\StatExplore\\fixtures\\'   # JSON text: one escaped backslash each


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def tables(path: Path) -> dict[str, list[tuple]]:
    con = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    try:
        names = [r[0] for r in con.execute("select name from sqlite_master where type='table' order by name")]
        return {n: con.execute(f"select * from '{n}' order by rowid").fetchall() for n in names}
    finally:
        con.close()


def sanitize(src: Path, dst: Path) -> str:
    shutil.copyfile(src, dst)
    con = sqlite3.connect(dst)
    try:
        (old,) = con.execute("select value from meta where key = 'source'").fetchone()
        new, n = PREFIX.subn(lambda m: NEUTRAL, old, count=1)
        if n != 1:
            raise SystemExit(f"{src.name}: expected exactly one user-folder import path in meta.source")
        con.execute("update meta set value = ? where key = 'source'", (new,))
        con.commit()
        con.execute("vacuum")
    finally:
        con.close()
    return new


def verify(src: Path, dst: Path, scanner_mod, token: str) -> None:
    a, b = tables(src), tables(dst)
    assert list(a) == list(b), "table set changed"
    for t in a:
        if t != "meta":
            assert a[t] == b[t], f"table {t} changed"
    ma, mb = dict(a["meta"]), dict(b["meta"])
    assert set(ma) == set(mb) and all(ma[k] == mb[k] for k in ma if k != "source"), "meta changed beyond source"
    assert PREFIX.sub(lambda m: NEUTRAL, ma["source"], count=1) == mb["source"]
    pos = scanner_mod.Scanner(token)
    pos.dispatch(src.read_bytes(), src.name)
    assert pos.hits, f"positive control: the identifier is not found in the parent {src.name} (check invalid)"
    neg = scanner_mod.Scanner(token)
    neg.dispatch(dst.read_bytes(), dst.name)
    assert not neg.hits, f"{dst.name}: identifier still present"


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("identity_file")
    ap.add_argument("--key", default="allowed_folders")
    a = ap.parse_args(argv)
    sys.path.insert(0, str(REPO / "tools" / "v160_closeout"))
    import scan_identifier as S

    token = S.load_token(a.identity_file, a.key)
    rows = []
    for parent, child in PAIRS:
        src, dst = SRC / parent, HERE / child
        sanitize(src, dst)
        verify(src, dst, S, token)
        rows.append({"parent": f"tests/fixtures/v134/{parent}", "parent_sha256": sha(src.read_bytes()),
                     "child": f"tests/fixtures/v160/OWN160_14_sanitized/{child}", "child_sha256": sha(dst.read_bytes()),
                     "change": "meta.source path: user-folder prefix C:\\Users\\<withheld>\\OneDrive\\Documents\\ "
                               "-> C:\\StatExplore\\fixtures\\ (file name kept); VACUUM",
                     "verification": "all other tables / meta keys identical; identifier scan: parent >= 1 hit "
                                     "(positive control), child 0 hits", "sqlite": sqlite3.sqlite_version})
    buf = io.StringIO()
    w = csv.DictWriter(buf, list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    (HERE / "SANITIZATION_LEDGER.csv").write_bytes(buf.getvalue().encode("utf-8"))
    (HERE / "SHA256SUMS.txt").write_bytes("".join(f"{r['child_sha256']}  ./{Path(r['child']).name}\n"
                                                  for r in rows).encode("utf-8"))
    for r in rows:
        print(Path(r["child"]).name, r["child_sha256"])


if __name__ == "__main__":
    main()
