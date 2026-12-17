# NL2dLTL translation rules

The [manual](../../docs/NL2dLTL_MANUAL.md) records the Paper Definitions.
These Engineering Conventions govern serialization and grounding.

## From instruction to specification

- Each invocation of a robot skill is a separate atomic action. Estimate
  execution time per target using object condition, quantity, robot and
  surroundings. Treat `skill_cost` as optional reference data and skill
  levels as capability data. Leave unsupported execution times null.
  The experimental one-second step is a project setting. Treat estimated
  action times as hypotheses. Record justification and uncertainty for
  each adopted minimum. An execution hold imposes no postcondition duration.
- Preserve explicit predicates and constraints. Describe each atom so a reader
  can distinguish an ongoing action, a completion event and a persistent state.
  "Finished cleaning" alone gives no holding time for "floor stays clean".
- Record value, unit, source and any authorized conversion in
  `duration_assumptions`. Distinguish explicit, empirical and estimated values.
  Use positive integer durations. Never default to one step or silently round.
  Preserve separate state holds independently of action times.
- Check the scope of negation. Denying a three-step hold of p uses `not <p,3>`.
  Requiring a three-step hold of its negation uses `<not p,3>`.
- Expand eventuality as `(True U psi)`. Avoid inferring completion before start
  from Until. Use global `AND` for shared-interval requirements. Record strict
  simultaneity separately if the chosen formulas cannot express it.
- Use `CHOP` for intended sequential interval composition. If "then" might
  refer only to event order, describe the ambiguity. Flag any reliance on
  extra timing assumptions beyond the two consecutive nonempty intervals.
- Emit one JSON object per manual section 11. Parenthesize binary operations,
  keep atom and fragment names disjoint, and copy both parts exactly into
  `complete_specification`. List assumptions concisely in `explanation`.

## Incomplete translations

Use the experimental local `True` placeholder for an unresolved requirement.
Identify the omitted constraint and missing evidence in `uncertainties`.
Preserve the remaining supported constraints. If even the required atom map
cannot be grounded, report the limitation without fabricating atoms to pass
validation. Refer incomplete cases for review even when structurally valid.
Illustrations cannot resolve a disputed definition or override the instruction.
