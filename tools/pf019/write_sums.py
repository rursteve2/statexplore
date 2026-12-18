"""Write <folder>/SHA256SUMS.txt (sorted "sha256  relative/path" lines, LF) for a v1.6.1 campaign folder.
Usage: python -I tools/pf019/write_sums.py <folder> [...]"""
import hashlib
import sys
from pathlib import Path

for a in sys.argv[1:]:
    d = Path(a)
    files = sorted(p for p in d.rglob("*") if p.is_file() and p.name != "SHA256SUMS.txt" and "__pycache__" not in p.parts)
    (d / "SHA256SUMS.txt").write_bytes("".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  "
                                               f"{p.relative_to(d).as_posix()}\n" for p in files).encode("utf-8"))
    print(f"{d}: {len(files)} files")
