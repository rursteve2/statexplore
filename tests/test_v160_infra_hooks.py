"""v1.6.0 registration hooks (statexplore.extensions) and typed schema 0.12 (core.typed_result).

Oracles: explicit expected collections written here; the v1.5.1 baseline source of core/typed_result.py (git object
of dev/v160 e475285, read with `git show` when available) for the older-app-refuses-0.12 rule."""
from __future__ import annotations

import ast
import json
import subprocess
import sys
import types
from pathlib import Path

import pytest

from statexplore import extensions as ext
from statexplore.core import refusals as rf
from statexplore.core import registry as reg
from statexplore.core import typed_result as tr
from statexplore.core.schema import AnalysisResult, EngineInfo, Status, Table

ROOT = Path(__file__).resolve().parents[1]


def _mod(name: str, **hooks) -> types.ModuleType:
    m = types.ModuleType(f"statexplore.extensions.{name}")
    for k, v in hooks.items():
        setattr(m, k, v)
    return m


@pytest.fixture
def fake_modules(monkeypatch):
    def install(*mods):
        monkeypatch.setattr(ext, "_MODULES", list(mods))
        for obj, attr in ((reg, "_REGISTRY"), (reg, "_TYPED_TABLE"), (tr, "_EXT_KINDS"), (rf, "_DEFS")):
            monkeypatch.setattr(obj, attr, None)
    yield install
    for obj, attr in ((reg, "_REGISTRY"), (reg, "_TYPED_TABLE"), (tr, "_EXT_KINDS"), (rf, "_DEFS")):
        setattr(obj, attr, None)


def test_HOOKS_discovery_finds_ws_modules_sorted():
    ext.reset_for_tests()
    names = [m.__name__.rsplit(".", 1)[-1] for m in ext.modules()]
    assert "ws_infra" in names and names == sorted(names) and all(n.startswith("ws_") for n in names)


def test_HOOKS_dict_and_list_merge_refuse_collisions(fake_modules):
    fake_modules(_mod("ws_a", UI_REFUSALS={"UI-A": "a"}, SIM_IDS=("SIM20",)),
                 _mod("ws_b", UI_REFUSALS={"UI-B": "b"}, SIM_IDS=("SIM21",)))
    assert ext.extend_dict("UI_REFUSALS", {"UI-X": "x"}) == {"UI-X": "x", "UI-A": "a", "UI-B": "b"}
    assert ext.extend_list("SIM_IDS", ("SIM01",)) == ["SIM01", "SIM20", "SIM21"]
    with pytest.raises(ext.ExtensionError, match="collides with inherited"):
        ext.extend_dict("UI_REFUSALS", {"UI-A": "inherited"})
    fake_modules(_mod("ws_a", SIM_IDS=("SIM20",)), _mod("ws_b", SIM_IDS=("SIM20",)))
    with pytest.raises(ext.ExtensionError, match="collides with ws_a"):
        ext.extend_list("SIM_IDS", ())


def test_HOOKS_import_time_hooks_refuse_callables_and_unknown_hooks(fake_modules):
    fake_modules(_mod("ws_a", NEW_KEYS=lambda: {"k"}))
    with pytest.raises(ext.ExtensionError, match="plain data"):
        ext.extend_list("NEW_KEYS", ())
    fake_modules(_mod("ws_a", ANALYSIS_SPECS=lambda: ["x"]))
    assert ext.extend_list("ANALYSIS_SPECS", []) == ["x"]      # non-import-time hooks may be callables
    ext.reset_for_tests()
    m = _mod("ws_typo", ANALYSIS_SPEC=[])
    sys.modules["statexplore.extensions.ws_typo"] = m
    try:
        orig = ext.pkgutil.iter_modules
        ext.pkgutil.iter_modules = lambda p: list(orig(p)) + [types.SimpleNamespace(name="ws_typo")]
        with pytest.raises(ext.ExtensionError, match="unknown hook attribute"):
            ext.modules()
    finally:
        ext.pkgutil.iter_modules = orig
        del sys.modules["statexplore.extensions.ws_typo"]
        ext.reset_for_tests()


def test_HOOKS_gui_sections_insert_after_anchor(fake_modules):
    P = ext.PageEntry
    fake_modules(_mod("ws_a", GUI_PAGES=[P("Scale A", "x:y", "Analysis Builder"), P("Scale B", "x:y", "Analysis Builder")]),
                 _mod("ws_b", GUI_PAGES=[P("Other", "x:y", "Reports")]))
    base = ["Dashboard", "Analysis Builder", "Reports", "Settings"]
    assert ext.sections(base) == ["Dashboard", "Analysis Builder", "Scale A", "Scale B", "Reports", "Other", "Settings"]
    fake_modules(_mod("ws_a", GUI_PAGES=[P("Reports", "x:y", "Dashboard")]))
    with pytest.raises(ext.ExtensionError, match="collides"):
        ext.sections(base)
    fake_modules(_mod("ws_a", GUI_PAGES=[P("New", "x:y", "Nowhere")]))
    with pytest.raises(ext.ExtensionError, match="unknown section"):
        ext.sections(base)


def test_HOOKS_gui_page_may_anchor_after_a_page_of_a_later_module(fake_modules):
    # integration (v16/long + v16/mixed): ws_long anchors after ws_mixed's page although ws_long is discovered first
    P = ext.PageEntry
    fake_modules(_mod("ws_a", GUI_PAGES=[P("Child", "x:y", "Parent")]),
                 _mod("ws_b", GUI_PAGES=[P("Parent", "x:y", "Analysis Builder")]))
    base = ["Dashboard", "Analysis Builder", "Reports"]
    assert ext.sections(base) == ["Dashboard", "Analysis Builder", "Parent", "Child", "Reports"]
    fake_modules(_mod("ws_a", GUI_PAGES=[P("X", "x:y", "Y")]), _mod("ws_b", GUI_PAGES=[P("Y", "x:y", "X")]))
    with pytest.raises(ext.ExtensionError, match="unknown section"):
        ext.sections(base)                        # a cycle is never placed


def test_HOOKS_real_consumers_include_extension_refusals():
    # every D01-D04 refusal / flag id of the roster (workstream A) is declared and resolvable through the registry
    import csv
    roster = ROOT / "docs/v1.6.0/binding/ROUTE_ROSTER.csv"
    ids = {r["refusal_or_flag_id"] for r in csv.DictReader(roster.open(encoding="utf-8"))
           if r["workstream"] == "A" and r["refusal_or_flag_id"] and r["family_id"].startswith("D")}
    # 20 roster D-ids + the 6 ids infra introduced, appended to the roster by infra2 (docs/v1.6.0/WS_INFRA2_NOTES.md)
    added = {"d01.derive.unknown_source", "d01.derive.cancelled", "d02.score.invalid_definition",
             "d02.score.inconsistent_scoring", "d02.score.all_missing_item", "d03.reshape.invalid_spec"}
    assert len(ids) == 26 and added <= ids
    for rid in ids:
        assert reg.refusal_id(rid) == rf.lookup(rid).reason and rf.lookup(rid).alternative
    with pytest.raises(reg.RegistryError):
        reg.refusal_id("d99.not.declared")
    e = rf.Refused("d01.derive.cycle", "A -> B -> A")
    assert e.rid == "d01.derive.cycle" and "[d01.derive.cycle]" in str(e) and "Supported alternative" in str(e)
    with pytest.raises(KeyError):
        rf.Refused("d99.unknown")


def test_HOOKS_ws_modules_are_import_light():
    """A ws module is imported while shared modules load: importing all of them must not import the GUI, the analysis
    layer or Qt (fresh interpreter)."""
    code = ("import sys; from statexplore import extensions as e; e.modules(); "
            "bad = [m for m in sys.modules if m.startswith(('statexplore.analysis', 'statexplore.gui', 'PySide6'))]; "
            "print(bad)")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True).stdout.strip()
    assert out == "[]"


# ---- typed schema 0.12 ----------------------------------------------------------------------------------------------

def _fake_kind_setup(fake_modules, monkeypatch):
    from statexplore.analysis import builders
    from statexplore.analysis.framework import AnalysisSpec, Option, Slot

    spec = AnalysisSpec("sx_fake012", "Fake", "Fake 0.12 kind", "test only", [Slot("y", "Y", "continuous")],
                        [Option("conf", "Confidence", "float", 0.95, min=0.5, max=0.999)], ["stats"], lambda ctx: "")
    monkeypatch.setattr(builders, "SPECS", builders.SPECS + [spec])
    monkeypatch.setattr(builders, "BY_KEY", {**builders.BY_KEY, spec.key: spec})
    cap = reg.Capability("T012", "sx_fake012", reg.FeatureStatus.IMPLEMENTED_UNVERIFIED, "Fake",
                         alternatives=("two.sided",), estimand="mean of y", limitations=("test only",))

    def adapter(result, cap, opts):
        (row,) = result.tables[0].rows
        return {"estimand": {"quantity": cap.estimand, "confidence_level": opts.get("conf", 0.95)},
                "descriptives": {"mean": row[0], "n": result.n_used}}

    fake_modules(_mod("ws_fake", CAPABILITIES=lambda: {"sx_fake012": cap},
                      TYPED_KINDS=lambda: {"sx_fake012": tr.TypedKind(adapter, {"estimand": ("quantity",)})}))


def _result(kind="sx_fake012", mean=1.5):
    from statexplore.core.identity import IDENTITY_SCHEMA
    return AnalysisResult(kind, "t", EngineInfo("R", "R 4.6.2"), "", {"options": {"conf": 0.9}, "variables": {}},
                          Status.OK, 10, tables=[Table("Mean", ["mean"], [[mean]])],
                          values={"analysis_provenance": {"view_id": "v", "content_id": "c",
                                                          "identity_schema": IDENTITY_SCHEMA}})


def test_SCHEMA012_new_kind_writes_and_verifies_012(fake_modules, monkeypatch):
    _fake_kind_setup(fake_modules, monkeypatch)
    res = _result()
    assert tr.typeable("sx_fake012")
    rec = tr.typed_record(res, origin="at_fit")
    assert rec["schema"] == tr.SCHEMA_012 == "sx-typed-result/0.12"
    assert rec["descriptives"] == {"mean": 1.5, "n": 10} and rec["hypotheses"] == [] and rec["capability_id"] == "T012"
    stored = json.loads(json.dumps(rec))
    assert tr.verify_stored(stored, res)["descriptives"]["mean"] == 1.5
    # wording (declared metadata) may change; facts may not
    assert tr.verify_stored({**stored, "estimand": {**stored["estimand"], "quantity": "reworded"}}, res)
    with pytest.raises(tr.TypedResultError, match="differs"):
        tr.verify_stored({**stored, "descriptives": {"mean": 9.0, "n": 10}}, res)
    # an older-schema label on a 0.12 kind, and a 0.12 label on an inherited kind, are refused
    with pytest.raises(tr.TypedResultError, match="0.12 records exist only"):
        tr.verify_stored({**stored, "schema": tr.TYPED_SCHEMA}, res)
    other = _result(kind="t_one_sample")
    with pytest.raises(tr.TypedResultError):
        tr.verify_stored({**stored, "production_key": "t_one_sample", "result_id": other.id}, other)


def test_SCHEMA012_inherited_kinds_keep_011_label():
    assert tr.TYPED_SCHEMA == "sx-typed-result/0.11-provisional"
    assert tr.READABLE_SCHEMAS[:3] == (tr.TYPED_SCHEMA, tr.SCHEMA_010, tr.SCHEMA_09)
    assert tr.READABLE_SCHEMAS[-1] == tr.SCHEMA_012 and len(set(tr.READABLE_SCHEMAS)) == len(tr.READABLE_SCHEMAS)


def test_SCHEMA012_v151_app_cannot_read_012():
    """Older-app-refuses-newer: the v1.5.1 READABLE_SCHEMAS (baseline source) lacks 0.12, and its verify_stored
    refuses any schema outside that tuple."""
    try:
        src = subprocess.run(["git", "-C", str(ROOT), "show", "e475285:src/statexplore/core/typed_result.py"],
                             capture_output=True, text=True, check=True, encoding="utf-8").stdout
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("baseline commit not reachable from this checkout")
    tree = ast.parse(src)
    consts = {t.id: n.value.value for n in tree.body if isinstance(n, ast.Assign) for t in n.targets
              if isinstance(t, ast.Name) and isinstance(n.value, ast.Constant)}
    readable = next(n.value for n in tree.body if isinstance(n, ast.Assign)
                    and getattr(n.targets[0], "id", "") == "READABLE_SCHEMAS")
    names = [e.id for e in readable.elts]
    assert tr.SCHEMA_012 not in [consts[n] for n in names]
    assert "if schema not in READABLE_SCHEMAS:" in src
