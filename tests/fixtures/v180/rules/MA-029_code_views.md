# MA-029 The five R views

| # | View | Expected |
|---|---|---|
| 1 | Complete | runs with `Rscript --vanilla`, pinned libraries, network off, from an empty folder, exit code 0. It contains the exact included rows and derived values. Its results are identical to the stored result (same printed 17 significant digits) |
| 2 | Educational | short code; result within 1e-6 × max(1, \|reference\|) of the stored one. Uses τ² threshold and interval method of the run. If equivalence was not verified: marked unavailable with the reason |
| 3 | Visualization | redraws from that fit; does not fit another model; positions follow MA-027 |
| 4 | Sensitivity | all refits that were selected, with study names, including a failed one |
| 5 | Design | states that it is not available for an observed synthesis. No placeholder code |

Run each for: restraints RR (REML, DL, common effect), `Z01` RR with 0.5 and with Mantel-Haenszel, `Z03` Mantel-Haenszel with the comparison, `continuous` g, `generic` with moderator and Egger, restraints by setting, a user-defined exclusion.

Also: I² in the code comes from Q, with the label; never the value of the package (32.82 % in the restraints example, approved: 31.77 %). For a withheld result the code view says why and contains no code that produces the withheld number. No `install.packages`, no absolute path, no user name in the code. Names with quotes, line breaks or a backslash survive the replay.
