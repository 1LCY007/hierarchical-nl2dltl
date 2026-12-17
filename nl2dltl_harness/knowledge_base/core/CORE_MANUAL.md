# Core Manual for NL2dLTL

Translate the full instruction into D=(phi,Psi). Psi names local formulas.
The global formula phi composes those names. Describe each Boolean atom as
execution, completion or persistent state where appropriate.

## Essential concrete notation

```text
state  ::= True | atom | not state | (state AND state) | (state OR state)
local  ::= True | <state,n> | not local | (local AND local) | (local U local)
global ::= local_id | (global AND global) | (global CHOP global)
```

A durative proposition requires a continuous minimum hold of n positive
integer execution steps. Under the robot-action convention one second is
one step. Set n directly from the explicit, observed or estimated execution
time. For example, a 45-second cleaning action with atom `cleaning_pan`
gives `<cleaning_pan,45>`. The atom means the robot is cleaning the pan.
The duration says nothing about how long the pan stays clean afterwards.
Never replace a known action duration with True. Never default an unknown
duration to 1, round a fractional measurement or emit a literal variable n.
For a one-step action the corresponding action row supplies the evidence.
For a one-step state hold, include `duration_assumptions.hold_evidence` mapping
the exact state expression to the verbatim clause specifying one step.
Expand eventuality as
`(True U local)`. Until constrains evaluation positions. Global AND shares
an interval without requiring simultaneous starts. CHOP composes intervals
sequentially. Parenthesize binary operations.

## Return one JSON object

- `atomic_propositions` maps identifiers to descriptions.
- `duration_assumptions` records sources, units, conversions and gaps as an object.
- `local_fragments` maps identifiers to local formula strings.
- `global_formula` is a string referencing declared local names.
- `complete_specification` repeats the global string as `phi` and the fragment
  map as `Psi` exactly.
- `explanation` and `uncertainties` are arrays of strings.

Use nonempty atom and fragment maps with disjoint identifiers matching
`[A-Za-z_][A-Za-z_0-9]*`. Avoid operator names, True, F, G and X.

Consult the Extended Manual or search the Knowledge Base for unclear scope,
duration or composition. Endpoint counting, Until witness bounds and Chop
boundaries remain provisional. Report affected interpretations. For an
unresolved local requirement use the experimental `True` placeholder and
identify the omission in `uncertainties`. Such a translation is incomplete.
Structural validity alone establishes no semantic guarantee.
