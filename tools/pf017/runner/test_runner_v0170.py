"""Unit tests of run_fixtures_v0170.py on synthetic archives (no R). Run: python test_runner_v0170.py"""
import hashlib
import json
import sys
import tempfile
import types
import unittest
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_fixtures_v0170 as rf  # noqa: E402

REAL_PROTO = HERE.parent.parent / "PF055_085" / "runner" / "run_fixtures.py"
STUB_PROTO = b"JOBS=[('PF042_048',list(range(42,49)),'review')]\n" \
             b"def available_jobs(rel):\n return [dict(name='PF042_048',campaigns=list(range(42,49)),adapter='review',folder='PF042_048')]\n" \
             b"def execute(*a):\n return 'REVIEW','stub'\n"
MAKE = """import sys
from pathlib import Path
here = Path(__file__).parent
mode = sys.argv[1]
if mode == 'same': (here / 'out.csv').write_bytes(b'k,v\\na,1.5\\n')
elif mode == 'near': (here / 'out.csv').write_bytes(b'k,v\\na,1.5000000000001\\n')
elif mode == 'far': (here / 'out.csv').write_bytes(b'k,v\\na,1.6\\n')
elif mode == 'gen': (Path(sys.argv[2]) / 'CASEX').mkdir(parents=True); (Path(sys.argv[2]) / 'CASEX' / 'out.csv').write_bytes(b'k,v\\na,1.5\\n')
elif mode == 'genextra': (Path(sys.argv[2]) / 'other.txt').write_bytes(b'x')
"""


def spec(mode, rule="exact", kind="oracle"):
    gen = kind == "generator_fresh"
    step = {"kind": kind, "commands": [["python", "{V150}/CASEX/make.py", mode] + (["{GEN}"] if gen else [])],
            "compare": "all" if gen else [["CASEX/out.csv", rule]]}
    return {"layout": [["CASEX", "PF086_104/PF900_CASEX"]],
            "cases": [{"pf": "PF900", "num": 900, "folder": "PF086_104/PF900_CASEX", "steps": ["s"]},
                      {"pf": "PF901", "num": 901, "folder": "PF086_104/PF901", "steps": [], "not_run_reason": "contract"}],
            "steps": {"s": step}}


def pack(d, sp, proto=None, tamper=False):
    files = {"PF086_104/PF900_CASEX/out.csv": b"k,v\na,1.5\n", "PF086_104/PF900_CASEX/make.py": MAKE.encode(),
             "PF086_104/PF900_CASEX/README_PF900.md": b"readme", rf.CASES_SPEC: json.dumps(sp).encode(),
             rf.SX009: b"sx009", rf.PROTOTYPE: proto or (REAL_PROTO.read_bytes() if REAL_PROTO.is_file() else STUB_PROTO)}
    man = "".join(f"{hashlib.sha256(v).hexdigest()}  {k}\n" for k, v in sorted(files.items()))
    if tamper:
        files["PF086_104/PF900_CASEX/out.csv"] = b"k,v\na,9\n"
    p = Path(d) / "lib.zip"
    with zipfile.ZipFile(p, "w") as z:
        for k, v in files.items():
            z.writestr("root/" + k, v)
        z.writestr("root/SHA256SUMS_v0170.txt", man)
    return p


def env(out):
    a = types.SimpleNamespace(rscript="Rscript", python=sys.executable, applib="", reflib_r="", reflib_py="", timeout=120)
    return rf.Env(a, out)


class Test(unittest.TestCase):
    def run_case(self, sp):
        with tempfile.TemporaryDirectory() as d:
            arc = rf.Archive(pack(d, sp))
            arc.verify()
            res, rows = rf.run_step(arc, sp, "s", env(Path(d) / "out"))
            return res, rows

    def test_manifest_and_jobs(self):
        with tempfile.TemporaryDirectory() as d:
            arc = rf.Archive(pack(d, spec("same")))
            self.assertEqual(arc.verify()[1], 6)
            proto = rf.load_prototype(arc)
            sp = spec("same")
            jobs = rf.build_jobs(proto, sp)
            self.assertEqual(jobs[:len(proto.JOBS)], list(proto.JOBS))      # prototype table carried unchanged
            self.assertEqual(jobs[-2:], [("PF900", [900], "v0170_oracle"), ("PF901", [901], "v0170_oracle")])
            self.assertEqual([j["name"] for j in rf.select(rf.available(arc, proto, sp), [900])], ["PF900"])
            self.assertEqual(rf.main([str(arc.path), "--campaigns", "900"]), 0)    # inspect only

    def test_tampered_archive(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertRaises(ValueError, rf.Archive(pack(d, spec("same"), tamper=True)).verify)

    def test_release_filter(self):
        ids = rf.release_ids("1.5.0", None)
        self.assertIn(86, ids)
        self.assertIn(104, ids)
        self.assertNotIn(45, ids)
        self.assertNotIn(86, rf.release_ids("1.4.0", None))

    def test_reproduced_bytes(self):
        res, rows = self.run_case(spec("same"))
        self.assertEqual(res["status"], "PASS")
        self.assertEqual(rows[0]["mode"], "bytes")

    def test_tolerance(self):
        self.assertEqual(self.run_case(spec("near", {"rel": 1e-12, "abs": 0}))[0]["status"], "PASS")
        self.assertEqual(self.run_case(spec("near", "exact"))[0]["status"], "FAIL")
        self.assertEqual(self.run_case(spec("far", {"rel": 1e-9, "abs": 0}))[0]["status"], "FAIL")

    def test_missing_output_fails_closed(self):
        res, rows = self.run_case(spec("nothing"))
        self.assertEqual(res["status"], "FAIL")
        self.assertEqual(rows[0]["mode"], "missing")

    def test_generator_fresh(self):
        self.assertEqual(self.run_case(spec("gen", kind="generator_fresh"))[0]["status"], "PASS")
        res, rows = self.run_case(spec("genextra", kind="generator_fresh"))
        self.assertEqual(res["status"], "FAIL")
        self.assertEqual(rows[0]["mode"], "unexpected")

    def test_info_not_gating(self):
        r = rf.compare_file("x.log", b"a", b"b", "info")
        self.assertEqual(r["status"], "INFO_DIFF")

    def test_json_compare(self):
        a, b = b'{"x": [1.0, "s"], "y": 2}', b'{"x": [1.0000000000000002, "s"], "y": 2}'
        self.assertEqual(rf.compare_file("f.json", a, b, {"rel": 1e-12, "abs": 0})["status"], "PASS")
        self.assertEqual(rf.compare_file("f.json", a, b, "exact")["status"], "FAIL")
        self.assertEqual(rf.compare_file("f.json", a, b'{"x": [1.0, "t"], "y": 2}', {"rel": 1, "abs": 1})["status"], "FAIL")

    def test_sanitize(self):
        e = env(Path("E:/w/out"))
        e.applib = "E:/lib/r"
        profile = "C:\\" + "Us" + "ers\\someone\\x"           # built at run time: no profile path in the file
        t = e.sanitize("read E:\\w\\out\\x and E:/lib/r/mice from " + profile)
        self.assertNotIn("someone", t)
        self.assertIn("<OUT>", t)
        self.assertIn("<APPLIB>", t)


if __name__ == "__main__":
    unittest.main(verbosity=2)
