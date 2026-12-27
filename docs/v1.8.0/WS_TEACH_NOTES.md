t is registered on dev/v180 now./
# Workstream teach: teaching, exports and R code views of the meta-analysis (package E)
t is registered on dev/v180 now./

t is registered on dev/v180 now./
Rules used: `tests/fixtures/v180/rules` MA-029, MA-030, MA-031 (code marks, refused exports) and MA-033.
t is registered on dev/v180 now./

t is registered on dev/v180 now./
## Interface for the page
t is registered on dev/v180 now./

t is registered on dev/v180 now./
| Need | Call |
t is registered on dev/v180 now./
|---|---|
t is registered on dev/v180 now./
| Explanation, three levels | `analysis.meta.teaching.explain(contract, level, status)`; `status` = `state.result_status(...)`, an out-of-date result says so first. `trace(...)` gives the contract path of every number |
t is registered on dev/v180 now./
| Export preview | `export.meta_export.preview(project, result, fields=..., include_data=...)`: files, fields with their state, excluded rows. It builds the real files in memory |
t is registered on dev/v180 now./
| Export | `export.meta_export.export_publication(project, result_id, folder, fields=..., include_data=...)`. `ExportError` when the result is out of date |
t is registered on dev/v180 now./
| Selected fields | `export.meta_fields`: `FIELDS`, `default_fields()`, `fields_of(project)`, `set_fields(project, fields)`. Stored in `project.settings`; the page must mark the project as changed |
t is registered on dev/v180 now./
| Five R views | `export.code_views.result_views(result, dataset, project)`, as for other results |
t is registered on dev/v180 now./
| Lesson | `gui.integration.SURFACE_ROUTES["Meta-analysis"]`; the page title must be exactly "Meta-analysis" (also used by the assistant) |
t is registered on dev/v180 now./

t is registered on dev/v180 now./
**Figures:** `meta_export.figures` calls `forest`, `funnel`, `bubble` and `leave_one_out` of `statexplore.viz.meta_plots` with the redacted
t is registered on dev/v180 now./
contract and uses `ok`, `pages`, `render(format, page)` and `render_pdf()` of the returned plot. Without the module the export has no figures and `versions.json` says so.
t is registered on dev/v180 now./

t is registered on dev/v180 now./
## Decisions
t is registered on dev/v180 now./

t is registered on dev/v180 now./
- **One way out.** Every exported file is made from a contract that holds only the selected fields (`meta_fields.redact`). This includes the
t is registered on dev/v180 now./
  Reports export (Excel, Word, PDF, R), the analysis history and the list of variable changes. First choice: study names, moderator, question and
t is registered on dev/v180 now./
  reasons are selected; identifiers, notes and the other columns are not. Without study names a study is "Row n" everywhere.
t is registered on dev/v180 now./
- Without the moderator field the whole moderator analysis stays out, and the methods text says so. Its values are needed by the code, so it cannot be half exported.
t is registered on dev/v180 now./
- **Complete code** is one file with the study numbers in it. It does not read the session's data file, so it has no path and runs in an empty folder. It is
t is registered on dev/v180 now./
  rebuilt from the contract and compared with the recorded script (all code, column names set aside). If they differ, there is no view.
t is registered on dev/v180 now./
- **Short code** ends with a comparison with the stored numbers (1e-6) and stops if they differ. It is written for up to 200 studies.
t is registered on dev/v180 now./
- Package functions are called as `metafor::...`; the package is never attached. The installed version has an attach hook and no load hook, so loading alone starts no
t is registered on dev/v180 now./
  version check. `Sys.setenv` is therefore not needed (the safety check of short code forbids it).
t is registered on dev/v180 now./
- Entered numbers (counts, means, SDs) and code are written only with the user's consent (`include_data`).
t is registered on dev/v180 now./
- No references of studies are written; the text says that they are missing.
t is registered on dev/v180 now./
- The general "reproducibility bundle" of the code window is refused for this kind of result, because it would skip the field selection.
t is registered on dev/v180 now./

t is registered on dev/v180 now./
## Teaching library
t is registered on dev/v180 now./

t is registered on dev/v180 now./
New lesson `method.META01`, example `ex.META01` on `ds.meta_training_restraint` (the approved invented table), reference by
t is registered on dev/v180 now./
`tools/teach180/meta_example_reference.py` (no StatExplore, no R; equal to the approved handoff values). `unsupported.meta_analysis` now covers only what is still not
t is registered on dev/v180 now./
offered. Glossary, group H exercises, references and manifest changed together. Assistant: new rule set `v180-1` in its own tab; the three older rule sets are unchanged.
t is registered on dev/v180 now./

t is registered on dev/v180 now./
Named successor edits of inherited tests: `test_v150_teach_examples.py` (accepted surface "meta"; 12 study rows), `test_v160_ifix_teach.py` (the v1.8.0 registry adds
t is registered on dev/v180 now./
one dataset and one example), `test_v170_integ_assistant.py` (the meta-analysis tab follows the CFA / SEM tab).
t is registered on dev/v180 now./

t is registered on dev/v180 now./
## Open

- The Interpret step of the page has no export button yet. It should show `preview`, store the choice with `set_fields` and call `export_publication`.
t is registered on dev/v180 now./

t is registered on dev/v180 now./
- **The acceptance contract pins the digest of the teaching manifest.** It must be derived again with the v1.8.0 contract (as in v1.6.0 and v1.7.0). Until then the
t is registered on dev/v180 now./
  kit tests that compare the pin fail; they were not edited.
t is registered on dev/v180 now./
- The PDF report is checked through the HTML it is printed from. Offscreen there are no fonts, so the text of the PDF file itself was not searched. A search of a real PDF
t is registered on dev/v180 now./
  belongs to the check of the built program.
t is registered on dev/v180 now./
- MA-033 checks 1 (connection monitor), 6 (another computer) and 7 (temporary files) need the built program. The scripts were run here with `--vanilla` in an empty folder
t is registered on dev/v180 now./
  and with the proxy set to a closed port.
t is registered on dev/v180 now./
- The assistant tab and `SURFACE_ROUTES` need the page "Meta-analysis".
