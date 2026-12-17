# NL2dLTL reference manual, v0.1

This is the project's authoritative working reference for dLTL. Sections 1-8
preserve the inherited formalism and its interpretation. Sections 9-12 include
the baseline's engineering policies and serialization contract. The phrase
"one generation" describes the baseline. The Agentic Harness also emits one
specification but can take several turns to prepare it. The standalone
workflow in section 1 remains a baseline in the [hierarchical roadmap](NL2DLTL_ROADMAP.md).

See [translation conventions](../nl2dltl_harness/docs/TRANSLATION_RULES.md)
and [unresolved decisions](OPEN_QUESTIONS.md).

This draft follows the definitions supplied in the project brief for *Think on
Your Feet: Continual Planning for Long-horizon Collaborative Mission under
Durative Linear Temporal Logic*. It has not been checked against an available
copy of the paper. Resolve boundary conventions against the paper before claiming
formal conformance. Runtime retrieval selects individual sections.

Theory status: the inherited D=(phi,Psi), state/durative/local/global distinctions
and grammar below are retained as draft definitions, not certified transcriptions.
All semantic descriptions in sections 4, 6 and 8 are provisional until the original
paper is audited. No endpoint equations, Until witness bounds or Chop boundary
conventions are settled here. Concrete operator spellings, JSON fields, retrieval
policies and True placeholders are proposed engineering conventions, not paper
claims. The validator implements only that concrete syntax.

## 1. Overview of NL2dLTL
A specification is D=(phi,Psi), with Psi=(psi_1,...,psi_M). Translate the entire
instruction in one generation. The harness supplies reference material, not a
decomposition into multiple agents. Syntax validity does not prove translation accuracy.

## 2. Atomic Proposition Identification
Identify explicit Boolean conditions. Document whether an atom denotes action
execution, action completion, or persistent environmental state. These are different
interpretations: a robot cleaning, cleaning completed, and a floor remaining clean
must not be silently interchanged. Use identifier-to-description mappings.

## 3. Boolean State Formulas
A state condition varphi combines atoms using Boolean operations. Concrete syntax
uses True, not, AND, OR, and parentheses. Example: (p AND not q).
These are state-level operators; OR is not an added local or global operator.

## 4. Durative Propositions
dp=<varphi,eta>, where eta is a positive integer minimum holding duration in
execution steps. The state condition must hold continuously for eta steps and
window containment and exact endpoint counting require original-paper review.
For example <p,3> requires three consecutive steps of p. Do not infer a duration from an action name; boundary behavior is provisional.

## 5. Local dLTL Syntax
psi ::= True | dp | not psi | (psi AND psi) | (psi U psi).
Use <state,integer> for dp. Eventually psi is the abbreviation (True U psi);
emit expanded syntax. F, G, X, local OR, CHOP and local fragment references are
not accepted in the baseline local concrete syntax. Parenthesize binary formulas.

## 6. Local dLTL Semantics
True is unconditional truth; conjunction requires both local operands and
negation denies the entire operand. not <p,3> is not <not p,3>.
Until constrains evaluation positions: its right operand must be satisfied at
a witness position and its left operand at preceding evaluation positions.
The handling of a durative operand near an interval boundary is provisional.
Until does not by itself mean a preceding action's holding window completes
before a later action starts. Finite-trace endpoint conventions require paper review.

## 7. Global dLTL Syntax
phi ::= psi_i | (phi AND phi) | (phi CHOP phi).
References must name entries in Psi. There is no global U, negation, or raw dp
in this concrete syntax. Store local formulas separately from the global formula.

## 8. Conjunction and Chop Semantics
Global AND evaluates both requirements on the same interval. It does not require
their holding windows to start together or overlap. CHOP expresses sequential interval composition. Whether its subintervals may
be empty or share a boundary position must be checked against the original paper.
It composes complete interval requirements sequentially. Holding-window behavior at that boundary also remains provisional. A task dependency is not automatically CHOP.
Use CHOP for explicitly intended interval composition; record ambiguous dependencies
as uncertainties rather than inventing a fixed dependency-to-operator rule.

## 9. Duration Modeling
Minimum holding duration differs from estimated macro-action execution time,
measured execution time and action completion events. MacroTask.internal_duration
is not automatically a minimum holding duration. Seconds cannot become execution steps without an explicitly confirmed step
size and conversion convention. Positive integers exclude zero, fractions and
negative values. Missing durations must be reported, never defaulted to one.
For an unresolved requirement emit a True placeholder and explain the omission
in uncertainties; this is an incomplete translation, not a satisfied mission.

## 10. Natural Language Translation Guidelines
Preserve supplied atoms, durations and temporal constraints. Distinguish sequential
dependencies, parallel requirements and explicit interval composition. A same-interval
conjunction permits independently timed witnesses; it does not encode simultaneous
execution. Consult OPEN_QUESTIONS.md when a phrase requires an unconfirmed convention.
Retrieve only reviewed examples and relevant approved memories. Explain assumptions.

## 11. Output Specification
Emit JSON with atomic_propositions (identifier: description), duration_assumptions
(object recording sources, units, conversions and missing values), local_fragments
(identifier: formula string), global_formula (string), complete_specification
({"phi": global_formula, "Psi": local_fragments}), explanation and uncertainties
(lists of strings). Psi is represented by an insertion-ordered named mapping for
serialization; this does not change D=(phi,Psi). All identifiers must be distinct
and avoid operator names. The offline_response.json file demonstrates the interface.
Vanilla baseline deliberately receives none of this output contract.

## 12. Common Semantic Errors
Do not exchange negated durative and durative-negated conditions. Do not treat
minimum holds as exact action completion. Do not use Until as an automatic
completion-before-start relation. Do not assume a particular Chop boundary convention before paper review. Do not replace every dependency by CHOP or call shared-interval AND
simultaneity. Do not invent missing units, durations, propositions or requirements.
Parser approval establishes structure only; it does not validate these semantics.
