"""v1.7.1 (tool fix after the build): the generic e-mail rule of the evidence sanitizer refused the evidence because the R scripts of the
new fitting method contain slot expressions such as `lavmodel@ceq.JAC`. Only the exact listed tokens are exempt. Application bytes unchanged."""
from __future__ import annotations

import pytest
from test_v170_register_sanitizer import MAIL, REPO, scanner, sev  # noqa: F401  (fixtures)

SEM = REPO / "src" / "statexplore" / "analysis" / "sem"
OWN = b"tests/test_v170_register_sanitizer.py::test_FRZ170_real_looking_addresses_stay_hits["


def test_every_exempt_token_is_code_of_the_application(sev):  # noqa: F811
    src = b"\n".join(p.read_bytes() for p in sorted(SEM.rglob("*")) if p.suffix in (".py", ".R"))
    assert len(sev.R_CODE_TOKENS) == len(set(sev.R_CODE_TOKENS)) == 18          # 17 of v1.7.1 + lavmodel@cin.function (v1.8.0)
    assert [t for t in sev.R_CODE_TOKENS if t not in src] == []


def test_exempt_tokens_pass_in_a_script(sev, scanner):  # noqa: F811
    text = b"\n".join(b"x <- " + t + b"[1]" for t in sev.R_CODE_TOKENS)
    assert sev.EMAIL.search(text) and scanner.hits(text, "executed.R") == []
    assert scanner.hits(OWN + b"x@Model@evil.com]\n" + OWN + b"reach me at someone@example-mail.org]", "roster.json") == []


NEAR = [b"am@ceq.JAC", b"m@ceq.jac", b"M@ceq.JAC", b"lavmodel@ceq.JAC.com", b"lavmodel@mail.org", b"ss@missing.flags", b"m-m@ceq.rhs",
        b"x@Model@evil.com", b"someone@example-mail.org", OWN + b"a] someone@example-mail.org", OWN + b"a\nsomeone@example-mail.org]"]


@pytest.mark.parametrize("n", range(len(NEAR)))
def test_near_misses_stay_hits(scanner, n):  # noqa: F811
    assert scanner.hits(b"see " + NEAR[n] + b" now", "a.R") == ["a.R: e-mail address"], NEAR[n]


def test_identity_is_still_found_beside_an_exempt_token(sev, scanner):  # noqa: F811
    for t in sev.R_CODE_TOKENS:
        assert scanner.hits(t + b" " + MAIL.encode(), "a.R")
        assert scanner.hits(t + b" C:\\Users\\Qzxuserx\\x", "a.R")
