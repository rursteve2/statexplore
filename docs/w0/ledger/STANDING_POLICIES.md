# Standing development policies (owner-approved 2026-11-30, directive SX-REV4-W0W1-02 §1.1)

These four policies bind all StatExplore development from 2026-11-30 on, not only W0 / Alpha.3. They take precedence
over any model-specific assignment in the Rev4 handoff (including its `CLAUDE.md` / `AGENTS.md` / agent templates),
earlier addenda, repository ledgers and developer memory. Where those name a particular model or vendor (for example
"Fable audit", "Opus response" columns in the W0 ledgers), read it as the role it stands for: *independent internal
audit* or *implementation*. The ledger column names are kept so that historical records stay comparable.

| Policy | Binding decision | Operational requirement |
|---|---|---|
| DP-01 | Model-agnostic development | The developer chooses models and tooling. Implementation and independent internal audit stay separate roles for every phase. Review uses the actual candidate commit, the original contracts, raw evidence and, where possible, a separate checkout and context. No agent self-authorizes a gate. An internal reviewer never substitutes for external verification or owner approval. |
| DP-02 | Continue unaffected A+B work | A further narrow W0 controller defect does not pause unrelated W1 work on its isolated branch. Pause dependent work only if a shared material blocker undermines its validity; record and escalate the dependency. |
| DP-03 | Consolidated W0 delivery | Resolve all known outstanding corrections, complete applicable testing and independent internal re-audits, and deliver one internally qualified W0 candidate. Do not publish an update after every defect. Persistent blockers are still reported promptly. |
| DP-04 | Checkpoint-based progress reporting | W1 progress is reported at W0 delivery and at the designated acceptance checkpoints. Per-group ledgers and audits are kept continuously; no routine owner-facing report after each group. Material blockers and scope decisions are escalated when needed. |

Precedence: owner directive SX-REV4-W0W1-02 rev 1.1 (and these policies) > SX-REV4-W0W1-01 > Rev4 handoff > earlier
addenda. All other Rev4 requirements (40 decisions, 28 PDS, seven gates, zero open P0–P2 at acceptance, permanent
regressions, Q01 / Q03 / Q04) are unchanged.

Developer note on review scheduling: the owner's earlier instruction to keep the expensive whole-change review for
large revisions (one pass over the cumulative change) is applied as a scheduling rule within DP-01. It never removes
the independent audit of a correction: every corrective commit in a W0 candidate is independently audited before the
candidate is declared internally qualified.
