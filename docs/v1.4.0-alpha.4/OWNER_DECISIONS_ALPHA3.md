# Alpha.3 recommendations approved by the owner (2026-12-03)

Source: owner directive of 2026-12-03 authorizing Milestones C + D (v1.4.0-alpha.4) without formal Alpha.3 acceptance:
"I approve the eight outstanding Alpha.3 reviewer recommendations, including the qualified statistical, privacy and
presentation decisions." The eight items are those listed as open in `docs/v1.4.0-alpha.3/W1_STOP_REPORT.md` §2–§4.

| # | Item | Kind | Approved disposition | Code change in alpha.4 |
|---|---|---|---|---|
| 1 | AUD10-06 (P2) η² interval display | statistical / presentation | Show the C05 η² interval with the one-way ANOVA result, outside the frozen ATA-003 tables; the 13 other intervals remain typed "unavailable" with reasons | Yes: `gui/result_view.eta2_interval_text` (tested against an independent SciPy inversion) |
| 2 | AUD10-07 prediction-interval assumptions | statistical | Labelling suffices; no automatic check or switching | No |
| 3 | AUD19-04 raw polynomial calendar time | statistical | Keep raw polynomial time; intervals withheld above the conditioning threshold with advice to centre / rescale | No |
| 4 | F-04 GLM precision | statistical | Ratify IRLS control epsilon 1e-11, maxit 200 | No |
| 5 | AUD21-02 neutral refusal note | presentation | Ratify the note in both states | No |
| 6 | QUAL-04 adapter may accept a QA build without the R uninstall log | privacy / test tool | Ratified | No |
| 7 | CSV / clipboard spreadsheet-formula prefix | privacy / security | Keep ON by default | No |
| 8 | Text time levels in alphabetical order | presentation | Keep the order; warn when the default alphabetical order of a text time variable is in use | Yes: `analysis/mixed.text_time_order_warning` |

With these dispositions the defect register has no unresolved P0–P2 item. The P3 findings of ALPHA3-AUD23
(AUD23-01..05) stay OPEN and are consolidated for correction before beta qualification, as the directive allows.
