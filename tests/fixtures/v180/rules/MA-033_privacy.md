# MA-033 Privacy

| # | Check | Expected |
|---|---|---|
| 1 | Full session (import, all models, plots, help, export) with a connection monitor on the program and its R processes | no connection attempt except on the local machine. Repeat with the network disabled: same results |
| 2 | Study table with marker texts in a study note, risk-of-bias rationale, source location, an unused column and an excluded row; user deselects them in the export preview | the markers are in no exported file. Search the unpacked files too: PDF, SVG, DOCX, XLSX, ZIP, R code, manifest, image metadata |
| 3 | Same, selected | the markers appear where the preview said |
| 4 | Export preview | lists every file and field before writing. Excluded studies are listed by their label; the user can replace labels by numbers, consistently in tables, plots and code |
| 5 | All exports, logs, project file | no Windows user name, computer name, absolute path or e-mail address |
| 6 | Replay package | runs on another computer without the original table (MA-029, view 1) |
| 7 | Temporary files | after the program closes none of its temporary files contains study data; also after Stop and after an ended R process |
| 8 | Missing citation | shown as missing; none is made up |
