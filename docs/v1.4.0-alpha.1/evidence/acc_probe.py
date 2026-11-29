"""Controlled runner probes (no R): silent case, missing / duplicate / unexpected check, unknown / empty request,
crash, wrong fixture hash, substituted kit manifest, changed-after-preflight, clean targeted run."""
import hashlib, json, sys, tempfile
from pathlib import Path
sys.path.insert(0, r"C:\Users\Stephen\Desktop\My stuff\statexplore")
from unittest.mock import patch
from statexplore import acceptance as A
from statexplore.acceptance import contract

with tempfile.TemporaryDirectory(dir="E:/sx_tmp") as td:
    p = Path(td); fx = p / "fixtures"; fx.mkdir()
    (fx / "a.csv").write_bytes(b"x\n1\n"); pins = {"a.csv": hashlib.sha256(b"x\n1\n").hexdigest()}
    inv = {"D": ["D.one"], "55": ["55.a", "55.b"]}
    def good_d(ctx): ctx.fx("a.csv"); ctx.check("D.one", "one", 1, 1)
    def silent(ctx): pass
    def two(ctx): ctx.check("55.a", "a", 1, 1); ctx.check("55.b", "b", 1, 1)
    def missing(ctx): ctx.check("55.a", "a", 1, 1)
    def dup(ctx): ctx.check("55.a", "a", 1, 1); ctx.check("55.a", "a", 1, 1); ctx.check("55.b", "b", 1, 1)
    def extra(ctx): two(ctx); ctx.check("55.zzz", "z", 1, 1)
    def crash(ctx): raise ZeroDivisionError("boom")
    env = {"statexplore": "t", "build": "controlled", "frozen": False}
    res = {}
    def go(label, fns, only=None, pins_=pins):
        with patch.object(contract, "INVENTORY", inv), patch.object(contract, "MEASUREMENTS", {}), \
             patch.object(contract, "CASE_ORDER", ["D", "55"]), patch.object(A, "environment", lambda ctx, start_r=True: dict(env)):
            z, v = A.run(fx, p / "out" / label, only, pins=pins_, cases_list=fns)
        res[label] = (v["overall"], v["mode"], (v["errors"] + v["coverage_errors"])[:2])
        print(label, res[label])
    go("silent_case", [("D", good_d), ("55", silent)])
    go("missing_one", [("D", good_d), ("55", missing)])
    go("duplicate", [("D", good_d), ("55", dup)])
    go("unexpected", [("D", good_d), ("55", extra)])
    go("crash", [("D", good_d), ("55", crash)])
    go("unknown_case", [("D", good_d), ("55", two)], only={"99"})
    go("empty_request", [("D", good_d), ("55", two)], only={"<empty>"})
    go("targeted_ok", [("D", good_d), ("55", two)], only={"D"})
    go("full_ok", [("D", good_d), ("55", two)])
    go("wrong_hash", [("D", good_d), ("55", two)], pins_={"a.csv": "0" * 64})
    (p / "fixtures_SHA256SUMS.txt").write_text("0" * 64 + "  a.csv\n")
    go("substituted_kit_manifest", [("D", good_d), ("55", two)])
    (p / "fixtures_SHA256SUMS.txt").unlink()
    def tamper_after(ctx):
        st = ctx.staged["a.csv"]; st.write_bytes(b"x\n2\n"); ctx.fx("a.csv")
    go("changed_after_preflight", [("D", tamper_after), ("55", two)])
    (fx / "a.csv").write_bytes(b"x\n2\n")
    go("same_size_change", [("D", good_d), ("55", two)])
    (fx / "a.csv").unlink()
    go("missing_fixture", [("D", good_d), ("55", two)])
