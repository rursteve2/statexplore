# MA-031 When a result becomes out of date

Start: restraints, RR, REML, modified Knapp-Hartung, 95 %, valid result. After each action the old result is marked out of date at once, before a new run, and is kept in the history with its own settings and numbers.

| Changed | Out of date |
|---|---|
| a cell in a used column; a row added, removed or excluded; a filter | yes |
| study, cohort or report selection; study name | yes |
| mapping of a column; events against non-events; treatment and comparator swapped; event definition | yes |
| measure; model; τ² method; interval method; level | yes |
| sparse-data choice; confirmation of an exclusion withdrawn | yes |
| moderator, its centering, grouping, reference level | the moderator result yes; the pooled result without moderator no |
| SE source of a study: SE, variance, interval, level of the interval | yes |
| engine or package version differs from the stored one | yes, with the versions named |
| recorded question: population, outcome, time window, comparison | yes: the result belongs to a defined question |
| sorting, zoom, colors, plot size, teaching level, guided or advanced view | **no** |
| free notes, source location | no; the export shows the new note |
| a cell in a column that is not used | no if the program compares used columns; if it compares the whole table, yes. One of both, stated in the help |
| a value changed and changed back | current again only if the stored input digest is equal |

Further checks: export and code views of an out-of-date result are blocked or carry the mark on every page. Switching between two syntheses never shows the result of the other. Changing a setting during a run discards that run's result or stores it under the settings with which it started. Undo restores data and marks consistently.
