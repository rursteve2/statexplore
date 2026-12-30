# Changes to the meta-analysis interface in 1.8.1

Additions to [META_API.md](../v1.8.0/META_API.md) of 1.8.0; everything else there is unchanged.

- `Synthesis.local_arms`: `LocalArm(name, reason, studies)`. The name (`check.arm_key`) is compared inside its row only, for the studies named in the statement.
- `Synthesis.ci_decimals` can only add zeros: decimals that are visible in an entry stay.
- `Synthesis.ci_decimals_confirmed`: the entered numbers show all published decimals. Both fields are written only when they are used, so the text and hash of
  every 1.8.0 definition stay the same.
- New finding ids: `meta.dep.arm`, `meta.dep.same_arm`, `meta.row.ci_precision` (block), `meta.map.log_once`, `meta.dep.arm_similar`, `meta.dep.arm_one_side` (note). `meta.dep.control` keeps its meaning: one name twice on the same side.
- `check.Row.digits`, `digits_from` (`data`, `stated`, `confirmed`, `assumed`) are part of the result record.
- `core.cell_decimals`: written decimals per column in `source.options["cell_decimals"]`, bound to the values by a digest; not part of the dataset identity.
- `state.held_now(definition, dataset, view_id)`: why the present input check stops an analysis; used by every status of a result.
