"""v1.7.1 KIT: the two freeze tools behind "native R" and "fixture history" of the owner's acceptance list. native_v171.R runs plain
lavaan (bundled packages, no StatExplore code) on the AUD170 inputs; its judge refuses a missing second part and wrong numbers."""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
from pathlib import Path

import pytest

from tests.v170_rlib import need_sem_r, sem_library

ROOT = Path(__file__).resolve().parents[1]
NUM = ROOT / "tests" / "fixtures" / "v171" / "num"


def _load(rel: str):
    spec = importlib.util.spec_from_file_location("_sx171_" + Path(rel).stem, ROOT / rel)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


C, H = _load("tools/integ171/check_native_v171.py"), _load("tools/provenance171/fixture_history.py")


@pytest.mark.r
def test_NATIVE171_engine_justifies_the_preflight_answers(tmp_path, capsys):
    need_sem_r()
    from statexplore.rbridge import locate

    libs = os.pathsep.join(str(p) for p in dict.fromkeys([sem_library(), *locate.r_library_extras(), locate.r_library()]) if p)
    merged = (NUM / "inputs").is_dir()                                     # the inputs of group num, once merged
    out = tmp_path / "native.json"
    p = subprocess.run([str(locate.find_rscript()), "--vanilla", str(ROOT / "tools/integ171/native_v171.R"),
                        str(ROOT / "tests/fixtures/v170/inputs/continuous.csv"), str(NUM / "inputs") if merged else "-", str(out)],
                       capture_output=True, text=True, timeout=600, env={**os.environ, "R_LIBS": libs, "R_LIBS_USER": libs})
    assert p.returncode == 0, p.stderr[-2000:]
    d = json.loads(out.read_text(encoding="utf-8"))
    assert C.aud170(d["aud170"]) == []
    assert not any(d["aud170"][k]["usable"] for k in ("absent_in_A", "absent_in_B", "times_1e200", "times_1e_200", "genuine_dependency"))
    rc = C.main([str(out), str(NUM / "expected") if merged else "-"])
    assert rc == (0 if merged else 1), capsys.readouterr().out                # without part 2 the step is NOT RUN, never a pass
    bad = json.loads(json.dumps(d["aud170"])); bad["absent_in_A"]["usable"] = True
    assert "would not be justified" in C.aud170(bad)[0]
    bad = json.loads(json.dumps(d["aud170"])); bad["times_10"]["measures"]["chisq"] *= 1.0001
    assert "another chi-square" in C.aud170(bad)[0]


def test_NATIVE171_judge_of_the_numerical_references(tmp_path):
    fit = {"npar": 50, "df": 16, "chisq": 31.0, "chisq.scaled": 48.0}
    (tmp_path / "wls_num_ordinal.json").write_text(json.dumps({p: {"steps": {"configural": {"fit": fit}}} for p in ("delta", "theta")}))
    ml = {part: {k: 0.5 for k in keys} for part, keys in C.FIML_KEYS.items()}
    (tmp_path / "ml_num_fiml.json").write_text(json.dumps({"configural": ml}))
    got = {"num_fiml_mlr": {"measures": {k: 0.5 for keys in C.FIML_KEYS.values() for k in keys}},
           "num_ordinal_delta": {"measures": dict(fit)}, "num_ordinal_theta": {"measures": dict(fit)}}
    assert C.numbers(got, tmp_path) == []
    got["num_ordinal_theta"]["measures"]["chisq"] = 31.01
    got["num_fiml_mlr"]["measures"]["cfi"] = 0.50001
    del got["num_ordinal_delta"]["measures"]["df"]
    assert [b.split(":")[0] for b in C.numbers(got, tmp_path)] == ["num_fiml MLR cfi", "num_ordinal delta df", "num_ordinal theta chisq"]


def test_FIXHIST171_history_and_red_controls(tmp_path):
    f = tmp_path / "tests/fixtures/v171/a.csv"; f.parent.mkdir(parents=True); f.write_text("1\n")
    log = "\0" + "a" * 40 + "\t2026-12-25\tnew inputs\n\nA\ttests/fixtures/v171/a.csv\n\0" + "b" * 40 + "\t2026-12-26\tmore\n\nM\ttests/fixtures/v171/a.csv\n"
    r = H.history(H.parse(log), tmp_path)
    assert r["verdict"] == "PASS" and [e["status"] for e in r["files"][0]["events"]] == ["A", "M"] and len(r["files"][0]["sha256"]) == 64
    for extra, word in (("M\ttests/fixtures/v170/old.csv", "older fixture"), ("D\ttests/fixtures/v170/old.csv", "older fixture"),
                        ("A\ttests/fixtures/new.csv", "outside"), ("A\ttests/fixtures/v171/absent.csv", "does not match")):
        r = H.history(H.parse(log + extra + "\n"), tmp_path)
        assert r["verdict"] == "REVIEW" and any(word in p for p in r["problems"]), extra
    assert H.history(H.parse(""), tmp_path)["verdict"] == "REVIEW"
    (tmp_path / "log.txt").write_text(log, encoding="utf-8")
    assert H.main([str(tmp_path / "log.txt"), str(tmp_path), str(tmp_path / "o.json"), "--csv", str(tmp_path / "o.csv")]) == 0
    assert (tmp_path / "o.csv").read_text(encoding="utf-8").count("\n") == 3
