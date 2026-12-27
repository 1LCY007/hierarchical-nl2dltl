# NL2dLTL translation rules

The [manual](NL2dLTL_MANUAL.md) records the Paper Definitions.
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

## Structured Group dependency rules

These engineering mappings assume one contiguous execution per ID in the block,
at least its specified duration. Review pending. Finite-trace checks are in
[the dependency report](../../docs/DEPENDENCIES.md). Use the Group contract for output.

### independent

Both actions are required. No inequality links their starts or ends. This is
the default for unrelated actions, including when order is unspecified.
Use local `((True U <a,2>) AND (True U <b,1>))` for two isolated actions.
Each has its own witness. For durations 2 and 1, [b,a,a] and [ab,a] pass,
[a,b] fails. A shared interval does not force simultaneous starts or forbid
overlap. Do not use for unknown dependencies. Paper §2.1.2, Example 2,
manual §§4–6 and 12. Engineering candidate, human review pending.

### start_to_start

Once A starts, B may start. start(B) >= start(A), equality allowed. Local
template `(not <b,1> U (<a,2> AND (True U <b,3>)))` for dA=2 and dB=3.
Replace IDs and execution durations only. The negative guard always uses
one step. Strong Until forbids any B before the A witness. B can start at
the witness or later. For these durations [ab,ab,b] and [a,a,{},b,b,b]
pass. [b,ab,ab] fails. Requires one continuous execution per ID within
the original block. Multiple runs or truncated prefixes break the
first-start interpretation. No mandatory overlap or completion condition.
Paper §2.1.2, Remark 1, manual §§4–6. Engineering candidate, human review pending.

### finish_to_start

B may start only after A finishes, start(B) >= end(A), exclusive end.
Within a Task Block use `((True U <a,2>) CHOP (True U <b,1>))`.
Return the two plain local leaves keyed by ID. The Group builds one block
formula from the FS graph using CHOP between phases and AND across independent
branches. This abbreviates the paper's composition over fragment references.
Only dependencies across separate goals are passed to the deterministic global composer.
For these durations [a,a,b] admits a cut, [a,ab] does not. [a,a,ab] admits
a cut despite actual overlap. A planner must bind whole executions to the
assigned intervals and enforce the inequality. Never turn independent
branches into a sequence. Keep SS constraints on the original interval.
Paper §2.1, Definition 2, Remark 1, manual §§7–8. Human review pending.
