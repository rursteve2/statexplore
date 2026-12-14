"""v1.5.1 historical test binding (docs/v1.5.1/HISTORICAL_TEST_BINDING.md, docs/v1.5.1/SUPERSEDED_TESTS.md).

Some inherited tests verify the PUBLISHED v1.5.0 records (docs/v1.5.0 registers rebuilt from the live code) or assert a
v1.5.0 behaviour that a v1.5.1 correction intentionally changed. They stay unchanged and run where they are true: on
the v1.5.0 build tree (src/statexplore identical to the build 241076d, also the records commit 6cb4473). The condition
is COMPUTED from the source tree itself (the build's src_digest rule, tools/sx_provenance.tree_digest), never a blanket
skip: on the v1.5.0 tree the tests run unchanged; on any other tree they are declared skips naming the reason, and a
fail-closed counterpart / a v1.5.1 test asserting the corrected behaviour runs instead.
"""
from __future__ import annotations

import functools
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
# src_digest of the v1.5.0 build 241076d (_build.json: 367 files; docs/v1.5.0/make_registers.py QUAL["BUILD"])
V150_BUILD_SRC_DIGEST = "ac6b466d08d6543df29f604a00820e9133c504a1d710f1098d56045b190f5711"


def src_digest(root: Path = ROOT) -> str:
    """tree_digest of root/src/statexplore (files on disk; the rule ignores caches), as the build records it."""
    spec = importlib.util.spec_from_file_location("sx_provenance_v151_binding", root / "tools" / "sx_provenance.py")
    prov = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(prov)
    src = root / "src" / "statexplore"
    files = [(p.relative_to(root).as_posix(), p.read_bytes()) for p in src.rglob("*") if p.is_file()]
    return prov.tree_digest(files)[0]


@functools.lru_cache(maxsize=1)
def on_v150_build() -> bool:
    return src_digest() == V150_BUILD_SRC_DIGEST


V150_BUILD_ONLY = pytest.mark.skipif(
    not on_v150_build(), reason="historical v1.5.0 records: bound to the v1.5.0 build source (src_digest ac6b466d...; "
                                "verified on records tree 6cb4473; see docs/v1.5.1/HISTORICAL_TEST_BINDING.md)")


def superseded_v151(finding: str, replacement: str):
    """The v1.5.0 assertion of this test was intentionally changed by the v1.5.1 correction `finding`; it runs only on
    the v1.5.0 build tree, and `replacement` (a v1.5.1 test) asserts the corrected behaviour on every later tree."""
    return pytest.mark.skipif(
        not on_v150_build(), reason=f"superseded by the v1.5.1 correction {finding}: runs on the v1.5.0 build tree only; "
                                    f"corrected behaviour asserted by {replacement} (docs/v1.5.1/SUPERSEDED_TESTS.md)")
