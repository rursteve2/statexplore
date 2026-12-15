"""v1.6.0 fail-closed counterparts of the historical v1.5.1 records tests (docs/v1.6.0/HISTORICAL_TEST_BINDING.md).

Bound to the v1.5.1 build tree (tests/v160_binding.py): test_v151_docs.py::test_V151_docs_registers_are_reproducible,
::test_V151_docs_src_digest_is_the_candidate_build, ::test_V151_docs_capability_register_has_every_live_id_and_carries_v150
and test_v150_docs.py::test_V151_docs_v150_registers_are_history_not_regenerated. On every later tree:
  - the published v1.5.1 capability register bytes are unchanged (pinned SHA-256 as at the records tree e475285);
  - rebuilding with the v1.5.1 generator changes ONLY the capability register and ONLY by added rows, and the added ids
    are exactly the live ids missing from the published register (nothing removed or altered);
  - the v1.5.0 generator likewise differs only by the two v1.5.1 ids plus exactly those post-v1.5.1 ids;
  - the recorded v1.5.1 identity is untouched and this tree is NOT the v1.5.1 build (src_digest differs).
"""
from __future__ import annotations

import csv
import hashlib
import importlib.util
import io
from pathlib import Path

import pytest

from tests.v160_binding import V151_BUILD_SRC_DIGEST, on_v151_build

ROOT = Path(__file__).resolve().parents[1]
D151, D150 = ROOT / "docs" / "v1.5.1", ROOT / "docs" / "v1.5.0"
V151_CAPABILITY_REGISTER_SHA256 = "480e3903e925ce9853d88af1c3e8884079c881f47bbedf4e36ec9f86b9082abe"   # as at e475285
V151_NEW_LIVE_IDS = {"mi.option.group_imputed", "mi.option.posthoc_tukey"}

pytestmark = pytest.mark.skipif(on_v151_build(), reason="this tree is the v1.5.1 build: the historical tests apply")


def _gen(d: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, d / "make_registers.py")
    g = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(g)
    return g


@pytest.fixture(scope="module")
def g151():
    return _gen(D151, "make_registers_v151_ifix")


@pytest.fixture(scope="module")
def g150():
    return _gen(D150, "make_registers_v150_ifix")


def _ids(text: str) -> list[str]:
    return [r["id"] for r in csv.DictReader(io.StringIO(text))]


def _live() -> set[str]:
    from statexplore.core import registry as R
    from statexplore.export import edu_code_routes as E
    from statexplore.mi.capabilities import MI_CAPABILITIES
    from statexplore.mi.route_capabilities import METRIC_REFUSALS, ROUTE_IDS, ROUTE_REFUSAL_IDS

    return (set(R.UI_REFUSALS) | set(MI_CAPABILITIES) | set(METRIC_REFUSALS) | set(ROUTE_IDS.values())
            | set(ROUTE_REFUSAL_IDS.values()) | {f"mi_pool:{k}" for k in R.registry()}
            | {r.route_id for r in E.routes().values() if r.status == "NOT_AVAILABLE"})


# OWN-160-10 (2026-12-14, implemented in the prefreeze workstream): 7 education-code routes that were NOT_AVAILABLE in
# v1.5.x have a verified concise route in v1.6.0
OWN16010_ROUTES = {"edu.mixed.mblogit", "edu.other.mixed_comparison", "edu.other.model_comparison",
                   "edu.other.approach_comparison", "edu.other.count", "edu.eda.eda_plot", "edu.other.teaching_plot"}


def _post_v151_ids() -> set[str]:
    pub = set(_ids((D151 / "capability_register_v1.5.1.csv").read_text(encoding="utf-8")))
    return _live() - pub


def test_V160_docs_v151_identity_recorded_and_this_tree_is_not_the_v151_build(g151):
    from tests.v151_binding import src_digest

    assert g151.IDENTITY["src_digest"] == V151_BUILD_SRC_DIGEST
    assert g151.IDENTITY["candidate_commit"] == "2d8f5fde6b77167f9be5a8b39fc6eef6650d5e15"
    assert src_digest(ROOT) != V151_BUILD_SRC_DIGEST


def test_V160_docs_v151_registers_are_history_not_regenerated(g151):
    cap = "capability_register_v1.5.1.csv"
    assert hashlib.sha256((D151 / cap).read_bytes()).hexdigest() == V151_CAPABILITY_REGISTER_SHA256
    built = g151.build()
    differs = sorted(n for n in built if (D151 / n).read_text(encoding="utf-8") != built[n])
    assert differs == [cap], differs
    old = (D151 / cap).read_text(encoding="utf-8").splitlines()
    new = built[cap].splitlines()
    # no published row removed or altered, except the rows of the 7 education-code routes that OWN-160-10 made
    # available in v1.6.0 (a v1.5.x register built from the live code no longer lists them as NOT_AVAILABLE)
    assert sorted(x.split(",", 1)[0].strip('"') for x in old if x not in new) == sorted(OWN16010_ROUTES)
    added = sorted(_ids("\n".join([new[0], *[x for x in new if x not in old]])))
    post = _post_v151_ids()
    assert post and added == sorted(post | OWN16010_ROUTES), (added, sorted(post))   # the 7 rows re-stated live
    assert any(i.startswith("mi_pool:agree_") for i in post)          # positive control: v1.6.0 keys are among them


def test_V160_docs_v150_registers_differ_by_v151_and_post_v151_ids_only(g150):
    cap = "capability_register_v1.5.0.csv"
    built = g150.build()
    differs = sorted(n for n in built if (D150 / n).read_text(encoding="utf-8") != built[n])
    assert differs == [cap], differs
    old = (D150 / cap).read_text(encoding="utf-8").splitlines()
    new = built[cap].splitlines()
    assert sorted(x.split(",", 1)[0].strip('"') for x in old if x not in new) == sorted(OWN16010_ROUTES)   # see above
    added = sorted(x.split(",", 1)[0].strip('"') for x in new if x not in old)
    assert added == sorted(V151_NEW_LIVE_IDS | _post_v151_ids()), added


def test_V160_docs_binding_predicate_is_computed_not_blanket(tmp_path):
    """Adverse control: a tree with one changed source byte has a different digest (the predicate is not constant)."""
    from tests.v151_binding import src_digest

    src = ROOT / "src" / "statexplore"
    dst = tmp_path / "src" / "statexplore"
    files = [p for p in src.rglob("*") if p.is_file() and "__pycache__" not in p.parts]
    for p in files:
        q = dst / p.relative_to(src)
        q.parent.mkdir(parents=True, exist_ok=True)
        q.write_bytes(p.read_bytes())
    tools = tmp_path / "tools"
    tools.mkdir()
    (tools / "sx_provenance.py").write_bytes((ROOT / "tools" / "sx_provenance.py").read_bytes())
    a = src_digest(tmp_path)
    assert a == src_digest(ROOT)
    f = dst / "__init__.py"
    f.write_bytes(f.read_bytes() + b"\n")
    assert src_digest(tmp_path) != a
