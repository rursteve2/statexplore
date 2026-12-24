"""Task 1: regenerate the owner fixtures with generate.py in a NEW EMPTY directory and compare bytes.

Usage: python tools/oracle170/regen_fixtures.py [empty_dir]   (default: regen170 in the system temp folder)
The delivered folder (with generate.py) is given by SX170_FIXTURES.
The delivered files remain the reference whatever the outcome.
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import fixture_dir, provenance, sha256_file, write_json  # noqa: E402

FILES = ["population_cov.csv", "continuous.csv", "missing.csv", "ordinal.csv", "ordinal_shift.csv", "paths.csv"]


def main():
    target = Path(sys.argv[1] if len(sys.argv) > 1 else Path(tempfile.gettempdir()) / "regen170")
    src = fixture_dir()
    if target.exists() and any(p.name != "generate.py" for p in target.iterdir()):
        raise SystemExit(f"{target} is not empty")
    target.mkdir(parents=True, exist_ok=True)
    gen_copy = target.parent / "regen170_generate.py"
    shutil.copyfile(src / "generate.py", gen_copy)   # script kept outside the output dir
    r = subprocess.run([sys.executable, "-I", str(gen_copy)], cwd=target, capture_output=True, text=True)
    results = []
    for f in FILES:
        a, b = src / f, target / f
        same = b.is_file() and a.read_bytes() == b.read_bytes()
        results.append({"file": f, "delivered_sha256": sha256_file(a),
                        "regenerated_sha256": sha256_file(b) if b.is_file() else None,
                        "bytes_identical": same})
    out = {
        "case": "fixture_regeneration",
        "provenance": provenance(__file__, {f: src / f for f in FILES + ["generate.py", "README.md"]}),
        "method": "generate.py copied byte-for-byte, run with the app venv Python (-I) with cwd = a new empty "
                  "directory; outputs compared byte-for-byte with the delivered files",
        "generator_returncode": r.returncode,
        "generator_internal_asserts": "passed" if r.returncode == 0 else r.stderr[-2000:],
        "files": results,
        "all_identical": all(x["bytes_identical"] for x in results),
        "reference_policy": "delivered files remain the exact input reference",
    }
    write_json("fixture_regeneration.json", out)


if __name__ == "__main__":
    main()
