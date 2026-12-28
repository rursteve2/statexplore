# v1.8.0 workstream gui: the Meta-analysis page

Code `src/statexplore/gui/meta/`, registered by `extensions/ws_meta.py`; tests `tests/test_v180_meta_gui.py`.

| Module | Content |
|---|---|
| `controller.py` | the only owner of changes, check, run and result state (`MetaController`) |
| `page.py` | saved syntheses, guided steps, advanced view, saving of typed text (`form_state`) |
| `define.py`, `map_step.py`, `check_step.py`, `specify.py`, `run_step.py`, `results.py`, `plots.py` | one panel per step, and the plot tab |
| `decisions.py` | the choices for each finding and their consequence (no Qt) |
| `wording.py` | texts, formulas of one row, column suggestions (no Qt) |
| `export_dialog.py` | "Export for a publication…": fields, consent, preview, folder, progress and Stop |
| `adapters.py` | the only link to `viz.meta_plots` and `analysis.meta.teaching`; says so while a part is missing |
| `tables.py`, `parts.py` | tables (model / view), labels |

## Decisions

- **One set of panels.** The advanced view moves the same panels to another place, so switching views cannot change a setting.
- **Nothing is confirmed by the program.** Suggestions are assigned only with the button; direction, interval kind, independence and
  the other confirmations are separate. A change that makes a confirmation wrong withdraws it (`decisions.changed`).
- **Consequence first.** A choice builds a proposed definition; the same check runs on it, and the difference is shown. Only then
  can it be confirmed. Typing a reason runs no check.
- **Check once.** One check per definition and data state; question texts and notes do not repeat it. Hidden panels are not refreshed.
- **Runs.** A run gets a copy of the data and a number. After Stop, another project or a newer run its answer is dropped. If the
  definition or the data changed meanwhile, the answer is kept as an earlier result and shown as out of date.
- **History.** Each result stores the id of its synthesis in `values["meta_synthesis_id"]`; earlier results stay selectable.
- **Without a result** the studies are shown from the check. Above 1,000 studies the plots show them without a pooled value.
- **Moved studies.** Exclusions store the study name. If the row holds another study, the person moves, renews or deletes the exclusion.
- A project without a synthesis gets no entry from this page.
- An undo or a change back makes an earlier result current again if definition, data and engine are identical.
- A damaged result shows only the reason (`state.readable`). A synthesis that cannot be read is listed read-only and is deleted only after
  a question.
- Results in texts have the number format of the forest plot; tables and the calculation of one study keep more digits.
- **Garbage collection.** Python's collector can run on any thread and then destroys Qt objects there, which crashed the program. `main`
  switches it off; `gui_gc` collects on the GUI thread by Python's own counters, every 200 ms at most and after each background task.
  Full collections take at most 2 % of the time. Every Qt model of the page has a parent. The acceptance case P180
  and the tests of the page do the same (`tests/v180_gc.py`); without it one run of the suite of record ended with an access violation.
- Plots are drawn in the background, one page at a time, at the resolution of the view; after a resize they are drawn again. Keys: up and down select a study, Enter shows its calculation, Escape clears
  the selection, page up and page down turn the page, plus and minus zoom, 0 resets the view.

## Open

- Real display, Narrator, Windows high contrast and text size 150 % (MA-039, MA-040) are not checked; only offscreen pictures.
- MA-035 limits need the frozen build on an idle computer.
- Stop discards a whole run, also leave-one-out refits that were ready (MA-034 row 3 allows this).
