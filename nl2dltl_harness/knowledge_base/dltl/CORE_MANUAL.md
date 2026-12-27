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

## Paper Definition · main.pdf §§1.2 and 2.1

Use a nonempty finite trace and integer interval [s,e), 0 <= s < e <= length.
Evaluate local formulas at s <= t < e. A global leaf starts at s.
`<state,n>` requires n positive consecutive steps from t with t+n <= e.
A longer hold also qualifies. Overflow makes the proposition false.
A bare Boolean state abbreviates a one-step test. Emit the explicit syntax.

Strong A U B requires a witness i in [t,e) satisfying B and A at each j
in [t,i). Evaluate both on the original interval. Emit Eventually A as
`(True U A)` and Always A as `not (True U not A)`. Expand local OR by
De Morgan. Global AND shares an interval. CHOP chooses s < b < e with
children [s,b) and [b,e). Expand positive repetition by successive CHOP.

## Mathematical Derivation · Remark 1

An Until window may cross its witness. Negating a hold can succeed on a
short interval. Always holding for more than one step fails at the last
position. Shared intervals permit different witnesses.

## Engineering Convention

Parenthesize binary operators. Preserve separate evidence for action
estimates and state requirements. Use a duration as a minimum only with
an explicit requirement or documented modeling assumption. Record units
and conversions. Never fill gaps with 1. For a one-step state hold cite
the exact user clause in duration_assumptions.hold_evidence keyed by state.
Leave GST, DTA and planning to deterministic tools.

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
duration or composition. For an
unresolved local requirement use the experimental `True` placeholder and
identify the omission in `uncertainties`. Such a translation is incomplete.
Structural validity alone establishes no semantic guarantee.
