# Implementation and acceptance plan — proposed

## Stage gates (all pending)

| Gate | Required evidence | Completion rule |
|---|---|---|
| ATA-G0 | Accepted v1.3.6 source/build, owner decision, inherited/audit register, source diff and pinned dependencies | No implementation against unaccepted baseline |
| ATA-G1 | Complete pilot case contracts, reviewed output mappings and independent sample identities; existing reference contracts resolved | Every case has explicit estimand/engine and exact oracle; no guessed mappings |
| ATA-G2 | Controller, worker, extraction and comparison unit tests including negative controls | All applicable controls pass; mocked tests labeled and excluded from app execution gates |
| ATA-G3 | Fresh A1 real R/app run, raw outputs and independent review | Every selected required check passes, no unexplained warnings, missing metrics or identity mismatch |
| ATA-G4 | A2 workflows and inherited AUD135/AUD134/55–61 coverage trace | Dedicated real execution tests; existing v1.3.6 gate evidence remains authoritative and is not replaced |
| ATA-G5 | Windows launcher, selected A3 Qt installed-path workflows, A4 offline/performance evidence | Actual Windows/installed runs; no source-only substitute; unresolved clean-machine gate tracked |
| ATA-G6 | Versioned developer/independent handoff, owner approval, reproducible one-run evidence archive | Accepted scope stated, gaps and limitations documented, no automatic baseline overwrite |

G0 is a hard prerequisite for implementation. G1–G6 are proposed follow-on work, not additions to the active corrective patch. Pilot cases do not cover all existing functionality. Map every supported method and relevant inherited requirement to a dedicated case or gap before broader release automation; retain full existing regression suite and owner gates.

## Seven corrective-risk workflow anchors for future regression reuse

| Case family | Required observable evidence | Independent check / negative control |
|---|---|---|
| ATA-W01 / AUD135-01 | Typed verifier results and exact row/term/candidate identities | Finite vs signed infinity vs invalid text; mutated p/IDs must fail |
| ATA-W02 / AUD135-02 | Bootstrap draw manifests, realized sizes, trace, coefficient/prediction/stability summaries | Independently recompute from draws and declared candidate universe; mutate one summary value while preserving row count; failed and empty-valid draws |
| ATA-W03 / AUD135-03 | Export transaction and consent logs, folder inventory, hashes | Reuse directory containing old data; consent off, interrupted export, stale unrelated files must not be treated as current or leak data |
| ATA-W04 / AUD135-04 | Planned/attempted/committed validation IDs, status and exported replay | Cancel/timeout at boundaries; replay committed scope only, no false full completion |
| ATA-W05 / AUD135-05 | Candidate universe, exact fit budget and counters | Below/exactly/above budget; cache reuse and resume; exact final eligible fit must not be marked partial solely by cap |
| ATA-W06 / AUD135-06 | Imported content identity, worksheets, fit/cache/history/resume lineage | Two worksheets in same XLSX, equal file hash but different contents; same vs different content; reject wrong historical binding |
| ATA-W07 / AUD135-07 | Historical ordinary result, original analysis view and consent, actual Reports/CodeDialog export and R replay | 20-score fixture, holdout 25%, seeds 1/2: same n=15 but original mean 9.7 vs changed mean 10.3; reproduce original or explicitly refuse, retain report-only export |

Use exact synthetic data and expected values from the original audit evidence/master prompt when binding W07, not a recreated substitute. Inherit all named audit tests, not only these anchors. Preserve v1.3.6 master prompt precedence.

## Additional workflow families

- AMD: independent enumeration for declared family/terms/interaction hierarchy and ordered predictor pool; exact candidate IDs, eligibility, model/test counts, p/log-p, BH/Holm adjustment universe, ranking/highlighting and intervals on correct scale. Compare fit budgets and stop conditions, cache/resume and deterministic candidate ordering. Check proposed vs actual support for each family rather than force all PF029 families into current build.
- Validation: grouped/time splits with independent row/cluster IDs, no leakage, preprocessing learned within training, procedure versus fixed-model validation distinguished; bootstrap/holdout/fold metrics and uncertainty, failed fits/denominators and saved artifacts.
- Project/history: reopen project, compare immutable saved result and analysis-view identity, migration/refusal behavior, new source/re-import, treatment/filter/derive/holdout changes, same n with different rows, multiple results with distinct views, absent provenance and safe reproduction refusal.
- Reporting: original result vs persisted/raw/exported values, report-only consent, portable R execution in relocated Unicode/space path; compare plots via underlying numerical data/axes/scale/interval semantics, not screenshot similarity alone. UI text formatting and warnings are separate from raw numerical correctness.
- Performance: small baseline, large-space budget/cancel and 100k sorting/performance from existing tests 55–61 as applicable; record hardware, repeated timing, memory/worker limits and case configurations; investigate >20% deterioration against comparable baseline under existing PDS, not arbitrary time thresholds. Clean-machine offline installation evidence cannot be inferred from a developer machine.

## Negative-control matrix for the harness itself

Required before first acceptance; no tests below are claimed executed by this design.

| ID | Injected fault | Required result |
|---|---|---|
| NC01 | Change coefficient while keeping rows and claimed PASS | FAIL recomputed value |
| NC02 | Wrong p-value near zero / zero without log-p evidence | FAIL appropriate probability policy |
| NC03 | Invalid numeric text, NaN, signed infinity, integer/string/boolean collision | FAIL or exact declared exceptional policy, no coercion |
| NC04 | Drop, add or duplicate required semantic key | FAIL inventory |
| NC05 | Swap factor direction, class, coefficient row or prediction grid order | FAIL semantic identity; no abs/sign masking |
| NC06 | Change data/view/worksheet with same sample size | FAIL provenance |
| NC07 | Tamper raw file, manifest or archive hash | Reject integrity |
| NC08 | Recompute manifest after tampering raw values / claimed summary | Reject by independent comparison |
| NC09 | Corrective case fails; older evidence passes | FAIL; never fall back |
| NC10 | Reference replay or mocked R labeled fresh app run | Reject mode/provenance |
| NC11 | Missing package, process timeout or crash | BLOCKED/FAIL with raw logs, no substituted pass |
| NC12 | Expected status refusal but actual fit executes | FAIL refusal and side effects |
| NC13 | Unexpected warning, singular or nonconverged result with plausible numbers | REVIEW/FAIL per explicit contract |
| NC14 | App returns incomplete bootstrap or validation scope as complete | FAIL manifest/count/identity |
| NC15 | Missing displayed metric but fitted object contains it | FAIL display/report scope; no recomputation substitute |
| NC16 | Native covariance or GEE convention different from expected | BLOCKED/REVIEW until compatible oracle established |
| NC17 | Stale outputs from previous run, repeated output directory | Refuse or isolate; no mixed evidence |
| NC18 | Unsafe ZIP paths, aliases/collisions, symlinks, traversal | Reject before extraction |
| NC19 | Oracle accessible in app worker / raw values sourced from oracle | Reject architecture test; enforce separate execution-only case |
| NC20 | Unimplemented supported method labeled NOT_APPLICABLE | FAIL release coverage/eligibility gate |
| NC21 | GUI result sorted/rounded; raw correct but displayed value/wiring wrong | FAIL A3 separately, keep A1 verdict |
| NC22 | Returned archive omits failed, cancelled or blocked planned cases | Reject complete-run claim |

## Owner workload and acceptance

Use one combined developer runner and independent review before requesting owner Windows testing. Prefer targeted app integration cases plus a small installed UI suite, rather than manual re-entry of all 85 PF campaigns. The permanent fixture library is a source of answer keys, not a count of required app tests. Manual owner tests still cover usability, readability, education, accessibility, interactions and unexpected discrepancies. Provide explicit PASS/FAIL/BLOCKED and next actions, preserve raw evidence and only delete superseded files after verified archival backup.
