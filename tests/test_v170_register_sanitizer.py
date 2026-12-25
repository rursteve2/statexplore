"""v1.7.0 freeze (tool fix after the build, reviewed exception): the evidence sanitizer's generic e-mail check read the R S4
slot chain `sx_fit@Model@ceq.JAC`, which the application emits into every executed SEM script
(src/statexplore/analysis/sem/fit_blocks.py), as an address and refused the evidence derivative. Exactly the listed slot
tokens are exempt, and only inside a slot chain (`<identifier>@<token>`); identity values are checked first and
independently; every real-looking address is still a hit. Application bytes unchanged."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
TOOL = REPO / "tools" / "sanitize_evidence_v151.py"
MAIL = "qzx.mail@mailhost-test.net"
ENV = {"USERNAME": "Qzxuserx", "COMPUTERNAME": "WS-QZX12345", "USERPROFILE": "C:\\Users\\Qzxuserx"}


@pytest.fixture(scope="module")
def sev():
    spec = importlib.util.spec_from_file_location("sev_v170_freeze_test", TOOL)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["sev_v170_freeze_test"] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture()
def scanner(sev, tmp_path):
    f = tmp_path / "identity.json"
    f.write_text(json.dumps({"emails": [MAIL]}), encoding="utf-8")
    return sev.Scanner(sev.Identity.load(env=ENV, identity_file=str(f)))


def test_FRZ170_app_slot_chain_lines_pass(sev, scanner):
    src = (REPO / "src" / "statexplore" / "analysis" / "sem" / "fit_blocks.py").read_text(encoding="utf-8")
    lines = [ln for ln in src.splitlines() if "@Model@" in ln]
    assert lines, "fit_blocks.py no longer emits the slot chain (then the exception can be removed)"
    script = "\n".join(lines).encode()
    assert sev.EMAIL.search(script)                                       # red: the generic rule sees an address
    assert scanner.hits(script, "executed_ml_marker.R") == []             # green: the exact token inside a slot chain
    assert scanner.hits(b"sx_ceq <- tryCatch(sx_fit@Model@ceq.JAC, error = function(e) NULL)\n", "a.R") == []


@pytest.mark.parametrize("text", [b"contact user@ceq.JAC today", b"Model@ceq.JAC", b" @Model@ceq.JAC",
                                  b"x@Model@evil.com", b"x@Model@ceq.JAX", b"x@Modell@ceq.JAC", b"x@model@ceq.jac",
                                  b"reach me at someone@example-mail.org"])
def test_FRZ170_real_looking_addresses_stay_hits(scanner, text):
    assert scanner.hits(text, "a.R") == ["a.R: e-mail address"], text


def test_FRZ170_identity_values_are_checked_first(scanner):
    assert scanner.hits(b"sx_fit@Model@ceq.JAC " + MAIL.encode(), "a.R")          # the identity e-mail is still found
    assert scanner.hits(b"sx_fit@Model@ceq.JAC C:\\Users\\Qzxuserx\\x", "a.R")      # and the user path
