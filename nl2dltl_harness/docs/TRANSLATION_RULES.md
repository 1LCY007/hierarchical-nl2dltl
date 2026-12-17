# NL2dLTL translation rules

The [reference manual](../../docs/NL2dLTL_MANUAL.md) owns the inherited
definitions and their provisional status. The rules below are engineering
conventions. No new interpretation has been verified against the paper.
The baseline retrieves the manual directly. This page guides researchers
and serves as a source for the Extended Manual.

## From instruction to specification

- Each invocation of a robot skill is a separate atomic action. Estimate
  execution time per target using object condition, quantity, robot and
  surroundings. Treat `skill_cost` as optional reference data and skill
  levels as capability data. Leave unsupported execution times null.
  The Agentic Harness uses one second per execution step. Bind each action
  to a distinct execution atom and put its duration directly into the local
  formula. A 45-second estimate for washing a pan gives `<washing_pan,45>`.
  This encodes a minimum continuous execution interval. It specifies neither
  an exact completion instant nor how long the resulting state persists.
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
  endpoint counting, witness bounds or shared Chop boundaries.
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
