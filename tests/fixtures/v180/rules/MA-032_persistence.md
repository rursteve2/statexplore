# MA-032 Projects

| # | Input, action | Expected |
|---|---|---|
| 1 | Project without a synthesis: open and save | the format number that 1.7.1 writes for the same content (2 to 5). Compare the logical content of all tables with a 1.7.1 save; if 1.7.1 writes identical bytes on repeated saves, compare bytes |
| 2 | Project with a synthesis | format 6; contains question, mapping, all rows with exclusions and reasons, choices, methods, versions, input and result digests, plot settings |
| 3 | Reopen 2 | identical inputs, choices and numbers (all digits); result current; no fit was started |
| 4 | Synthesis removed again, save | format as without a synthesis |
| 5 | Synthesis together with SEM models, imputation sets or derived variables | format 6; the other content unchanged |
| 6 | Old project (made by 1.5.x, 1.6.x, 1.7.0, 1.7.1), add a synthesis, save over it | a backup with the old bytes exists first (SHA-256 equal to the file before) |
| 7 | Open old projects only | source file bytes and modification time unchanged |
| 8 | Open a format-6 file with 1.7.1 | 1.7.1 refuses it and does not change it |
| 9 | Draft with unresolved rows (`Z01`, `Z08`) saved and reopened | same open questions; nothing was chosen |
| 10 | Program stopped while saving; disk full; target read-only | old file intact; clear message; recovery offers the last automatic copy; its content equals the last state |
| 11 | Damaged synthesis part (digest wrong, method unknown) | the synthesis is shown as not readable with the reason; other content opens; saving does not silently delete it |
| 12 | Unicode names, 1,000 studies, two syntheses | round trip exact |
