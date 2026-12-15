# Registering v1.6.0 analyses, kinds, refusals, routes and workspaces

Workstreams B–J add their features through **their own registry module**, `src/statexplore/extensions/ws_<name>.py`
(e.g. `ws_reliability.py`, `ws_agreement.py`, `ws_factor.py`, `ws_mixed.py`). The module is discovered automatically
(`statexplore.extensions.modules()`, sorted by name). You do **not** edit the shared lists (`builders.SPECS`,
`registry.NEW_KEYS` / `PREDICTION_KEYS` / `UI_REFUSALS`, `typed_adapters.ADAPTERS`, `viz.payload._ADAPT`,
`teaching_library.schema.SIM_IDS`, `teaching_library.routes.all_routes`, `export.edu_code_routes._routes`,
`gui.main_window.SECTIONS`), so parallel branches do not conflict on the same lines.

## Hooks

Define any of these module attributes (all optional). Unknown upper-case attributes are refused (typo guard).

| Hook | Value | Merged into | Import-time (plain data only) |
|---|---|---|---|
| `ANALYSIS_SPECS` | list of `analysis.framework.AnalysisSpec` | `analysis.builders.SPECS` / `BY_KEY` | no |
| `CAPABILITIES` | `{key: core.registry.Capability}` (typed configuration; `production_key == key`, declare `alternatives`, e.g. `("two.sided",)`) | registry typed table (`_typed_table()`) | no |
| `NEW_KEYS`, `PREDICTION_KEYS` | set of production keys | `registry.NEW_KEYS`, `registry.PREDICTION_KEYS` | **yes** |
| `TYPED_KINDS` | `{kind: core.typed_result.TypedKind(adapter, metadata)}` | typed records, schema `sx-typed-result/0.12` | no |
| `VIZ_ADAPTERS` | `{panel_type: fit_fn(payload, panel)}` | `viz.payload._adapters()` | no |
| `SIM_IDS` | tuple of `SIMnn` | `teaching_library.schema.SIM_IDS` | **yes** |
| `TEACHING_ROUTES` | list of route ids (`registry:…`, `mixed:…`, new prefixes) | `teaching_library.routes.all_routes()` | no |
| `EDU_CODE_ROUTES` | `callable(Route) -> list[Route]` | `export.edu_code_routes.routes()` | no (always a callable) |
| `REFUSALS` | `{id: (reason, alternative)}` — roster `refusal_or_flag_id`s | `core.refusals` (+ `registry.refusal_id`) | **yes** |
| `UI_REFUSALS` | `{UI-id: what is refused}` | `registry.UI_REFUSALS` | **yes** |
| `GUI_PAGES` | list of `extensions.PageEntry(title, "module:Factory", after="<section>", panel=None)` | `gui.main_window.SECTIONS`, pages, `PANEL_PAGES` | **yes** |

A non-import-time hook may be the data or a **zero-argument callable** returning it; use a callable whenever the value
needs application modules (AnalysisSpec, Capability, adapters), and import those modules **inside** the callable.
The module's top-level imports must stay light (standard library, `statexplore.extensions`, `statexplore.core.refusals`):
`tests/test_v160_infra_hooks.py::test_HOOKS_ws_modules_are_import_light` checks that discovery never imports the GUI,
the analysis layer or Qt.

Every key/id/title must be **new**: a repeat of an inherited entry or of another workstream's entry raises
`ExtensionError` at start-up (fail closed, nothing is replaced). A module that fails to import raises.

## Example

```python
# src/statexplore/extensions/ws_reliability.py
from statexplore.extensions import PageEntry

NEW_KEYS = {"rel_alpha_ci"}
REFUSALS = {"r01.alpha.unstable_bootstrap": ("more than 5 % of bootstrap replicates were invalid",
                                             "use the Feldt interval or increase B")}
GUI_PAGES = [PageEntry("Reliability", "statexplore.gui.pages.reliability:ReliabilityPage", after="Analysis Builder")]

def ANALYSIS_SPECS():
    from statexplore.analysis.reliability import specs
    return specs()

def CAPABILITIES():
    from statexplore.analysis.reliability import capabilities
    return capabilities()

def TYPED_KINDS():
    from statexplore.core.typed_result import TypedKind
    from statexplore.analysis.reliability import typed_alpha
    return {"rel_alpha_ci": TypedKind(typed_alpha, metadata={"estimand": ("quantity",)})}

def EDU_CODE_ROUTES(Route):
    from statexplore.export.edu_code_routes.reliability import alpha_code
    return [Route("rel_alpha_ci", ("R01",), "EXACT_EQUIVALENT", alpha_code, "R01")]
```

## Typed results: schema 0.12

- New kinds are written **only** as `sx-typed-result/0.12`. The inherited kinds keep `0.11-provisional` (their layout
  did not change, so a v1.5.1 app still reads them); `TYPED_SCHEMA` therefore still names 0.11.
- A v1.5.1 app refuses every 0.12 record (`READABLE_SCHEMAS` lacks it). This version refuses a 0.12 record of an
  inherited kind and an older-schema record of a 0.12 kind.
- `TypedKind.adapter(result, cap, opts) -> dict` returns the record body. It may not set header keys (`schema`,
  `origin`, `result_id`, `config_id`, `test_id`, …). Missing standard keys get defaults (`hypotheses: []`,
  `effects: []`, `diagnostics: []`, `assessment: []`, `sample/estimand/contrast/descriptives: None`), so existing
  displays and exports keep working. Build numbers from the numeric table cells, never from display strings; raise
  `TypedResultError` for anything you cannot type exactly.
- `TypedKind.metadata` = `{dotted.path: (keys…)}` of registry wording that is not a fact. Everything else is compared
  exactly when a stored record is verified against a fresh derivation (`verify_stored`).
- The kind also needs a `CAPABILITIES` entry (feature status, estimand, limitations) and an `ANALYSIS_SPECS` entry.

## Refusals and flags

Declare every roster id in `REFUSALS` (reason + supported alternative). Raise `core.refusals.Refused(id, detail)`; it
formats "reason: detail [id]. Supported alternative: …" and carries `.rid/.reason/.alternative/.detail`. A flag (an
IMPLEMENT roster row with an id) is `core.refusals.Flag(id, detail)` attached to the result, never a refusal.
`registry.refusal_id(id)` resolves GUI ids, MI ids and these ids (unknown: `RegistryError`).

## Workspaces

`PageEntry.factory` is called with the `AppState`. The page appears in the sidebar and Go menu after its anchor;
`SECTIONS.index(title)` works as for built-in pages. Pages follow the inherited patterns: capture
`AppState.context()` at request time and drop stale completions; disabled controls show `refusal_note` lines with ids.
The GUI inventory is versioned (INT-160-02): `tests/test_v160_infra2_gui_inventory.py` requires the inherited 19
sections unchanged and in order plus exactly the GUI_PAGES titles at their anchors, so a registered page needs no
test edit. Do not anchor right after "Dataset Explorer" (an inherited test pins "Guided Assistant" directly after it).
Registered so far: "Scale Development" (infra, after "Exploratory Data Analysis"). Every page sits in the main stack,
so its minimum width counts for the window: run `tests/test_a6_gui.py` (window must fit 1093 x 614 at 125 %).

## Still shared (coordinate through the integrator)

- `analysis/mixed.py` `MixedSpec`: a dataclass; add fields with defaults in the owning workstream (E) only.
- `teaching_library/data/manifest.json`: lesson files are one-per-lesson, but the manifest lists every file's SHA-256;
  regenerate it at merge time with the library's authoring tool instead of hand-merging.
- `teaching_library/simulate.py` `CATALOG`: SIM ids come from the hook; the simulation implementations still live in
  the catalog (owner: J/H).

## Teaching simulation ids (allocation, integration 2026-12-15)

`SIM_IDS` of the registry modules must be unique (start-up refuses a repeat) and follow this allocation; a new
simulation takes the next free id and adds a row here. Checked by
`tests/test_v160_ifix_registry.py::test_INT_sim_id_allocation_table_is_unique_and_matches_the_hooks`.

| SIM id | Workstream | Simulation | Module |
|---|---|---|---|
| SIM12 | rel (B) | alpha and omega: items, loadings, multidimensionality | `teaching_library/sim_reliability.py` |
| SIM13 | agree (C) | ICC / variance components | `teaching_library/sim_agreement.py` |
| SIM14 | mixed (E) | random intercept / slope trajectories and covariance | `teaching_library/sim_mixed.py` |
| SIM15 | efa (D) | factor extraction / rotation, pattern vs structure | `teaching_library/sim_factor.py` |
| SIM16 | long (F) | within / between effects with sign reversal | `teaching_library/sim_long.py` |
| SIM17 | power (H) | refitted power: cluster RCT with visits, REML boundary | `teaching_library/sim_power.py` |
