# Workstream teach: teaching, exports and R code views of the meta-analysis (package E)

Rules used: `tests/fixtures/v180/rules` MA-029, MA-030, MA-031 (code marks, refused exports) and MA-033.

## Interface for the page

| Need | Call |
|---|---|
| Explanation, three levels | `analysis.meta.teaching.explain(contract, level, status)`; `status` = `state.result_status(...)`, an out-of-date result says so first. `trace(...)` gives the contract path of every number |
| Export preview | `export.meta_export.preview(project, result, fields=..., include_data=...)`: files, fields with their state, excluded rows. It builds the real files in memory |
| Export | `export.meta_export.export_publication(project, result_id, folder, fields=..., include_data=...)`. `ExportError` when the result is out of date |
| Selected fields | `export.meta_fields`: `FIELDS`, `default_fields()`, `fields_of(project)`, `set_fields(project, fields)`. Stored in `project.settings`; the page must mark the project as changed |
| Five R views | `export.code_views.result_views(result, dataset, project)`, as for other results |
| Lesson | `gui.integration.SURFACE_ROUTES["Meta-analysis"]`; the page title must be exactly "Meta-analysis" (also used by the assistant) |

**Figures:** `meta_export.figures` calls `forest`, `funnel`, `bubble` and `leave_one_out` of `statexplore.viz.meta_plots` with the redacted
contract and uses `ok`, `pages`, `render(format, page)` and `render_pdf()` of the returned plot. Without the module the export has no figures and `versions.json` says so.

## Decisions

- **One way out.** Every exported file is made from a contract that holds only the selected fields (`meta_fields.redact`). This includes the
  Reports export (Excel, Word, PDF, R), the analysis history and the list of variable changes. First choice: study names, moderator, question and
  reasons are selected; identifiers, notes and the other columns are not. Without study names a study is "Row n" everywhere.
- Without the moderator field the whole moderator analysis stays out, and the methods text says so. Its values are needed by the code, so it cannot be half exported.
- **Complete code** is one file with the study numbers in it. It does not read the session's data file, so it has no path and runs in an empty folder. It is
  rebuilt from the contract and compared with the recorded script (all code, column names set aside). If they differ, there is no view.
- **Short code** ends with a comparison with the stored numbers (1e-6) and stops if they differ. It is written for up to 200 studies.
- Package functions are called as `metafor::...`; the package is never attached. The installed version has an attach hook and no load hook, so loading alone starts no
  version check. `Sys.setenv` is therefore not needed (the safety check of short code forbids it).
- Entered numbers (counts, means, SDs), also those in the arm columns of the forest plot, and code are written only with the user's consent (`include_data`).
- No references of studies are written; the text says that they are missing.
- The general "reproducibility bundle" of the code window is refused for this kind of result, because it would skip the field selection.

## Teaching library

New lesson `method.META01`, example `ex.META01` on `ds.meta_training_restraint` (the approved invented table), reference by
`tools/teach180/meta_example_reference.py` (no StatExplore, no R; equal to the approved handoff values). `unsupported.meta_analysis` now covers only what is still not
offered. Glossary, group H exercises, references and manifest changed together. Assistant: new rule set `v180-1` in its own tab; the three older rule sets are unchanged.

Named successor edits of inherited tests: `test_v150_teach_examples.py` (accepted surface "meta"; 12 study rows), `test_v160_ifix_teach.py` (the v1.8.0 registry adds
one dataset and one example), `test_v170_integ_assistant.py` (the meta-analysis tab follows the CFA / SEM tab).

## Export for a publication (page, `gui/meta/export_dialog.py`)

- `meta_export.plan` holds all text files and the names of all figures; `preview` returns it and `export_publication(prepared=plan)` writes it. The preview draws a
  figure only when its file is selected. The list includes `versions.json` and `bundle_inventory.json`, whose digests exist only at the end.
- All figures are drawn before the first file is written, so Stop, Close and errors leave nothing. The result is checked again after the drawing. The export makes a new
  folder each time; no existing file can be overwritten, so there is no question about it.
- The garbage collection is paused for the whole background job (`parts.no_collection`); the window collects on its own thread every eight pages.
- The choice of fields is stored with the project only when the person exports.
- Without consent the forest plot has no columns with the entered numbers (new option `entered` in `viz.meta_plots.ForestOptions`).
- 1,000 studies without leave-one-out: preview 0.6 s, 147 pages at 0.12 s, Stop after 0.4 s (one measurement, offscreen, shared computer).

## Open

- **The acceptance contract pins the digest of the teaching manifest.** It must be derived again with the v1.8.0 contract (as in v1.6.0 and v1.7.0). Until then the
  kit tests that compare the pin fail; they were not edited.
- The PDF report is checked through the HTML it is printed from. Offscreen there are no fonts, so the text of the PDF file itself was not searched. A search of a real PDF
  belongs to the check of the built program.
- MA-033 checks 1 (connection monitor), 6 (another computer) and 7 (temporary files) need the built program. The scripts were run here with `--vanilla` in an empty folder
  and with the proxy set to a closed port.
- The assistant tab and `SURFACE_ROUTES` use the page title "Meta-analysis", which is registered on dev/v180 now.
