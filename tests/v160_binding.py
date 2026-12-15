"""v1.6.0 historical test binding (docs/v1.6.0/HISTORICAL_TEST_BINDING.md; precedent docs/v1.5.1/HISTORICAL_TEST_BINDING.md).

Some inherited tests verify the PUBLISHED v1.5.1 records (docs/v1.5.1 registers rebuilt from the live code, the recorded
src_digest of the v1.5.1 build). They stay unchanged and run where they are true: on the v1.5.1 build tree
(src/statexplore identical to the build 2d8f5fd, also the v1.5.1 records trees up to e475285). The condition is COMPUTED
from the source tree itself (the build's src_digest rule, tools/sx_provenance.tree_digest), never a blanket skip: on the
v1.5.1 tree the tests run unchanged; on any other tree they are declared skips naming the reason, and the fail-closed
counterparts in tests/test_v160_ifix_docs.py run instead.
"""
from __future__ import annotations

import functools

import pytest

from tests.v151_binding import ROOT, src_digest

# src_digest of the v1.5.1 build 2d8f5fd (docs/v1.5.1/make_registers.py IDENTITY["src_digest"], 368 files)
V151_BUILD_SRC_DIGEST = "cb880f618bd19314ed3865b13a67145bf314d8658618703e484990c145e54542"


@functools.lru_cache(maxsize=1)
def on_v151_build() -> bool:
    return src_digest(ROOT) == V151_BUILD_SRC_DIGEST


V151_BUILD_ONLY = pytest.mark.skipif(
    not on_v151_build(), reason="historical v1.5.1 records: bound to the v1.5.1 build source (src_digest cb880f61...; "
                                "verified on records tree e475285; see docs/v1.6.0/HISTORICAL_TEST_BINDING.md)")
