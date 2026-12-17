# Open NL2dLTL research decisions

## Hierarchical translation

The [roadmap](NL2DLTL_ROADMAP.md) fixes the division of responsibilities.
The following choices remain open.

- Which Task Block boundaries preserve temporal scope, shared objects and
  negation? When should a block be split again because its requirements
  cannot be expressed by a single local formula?
- Which original clauses and scene facts should accompany a block? How
  should the Manager distinguish precedence, interval composition, overlap,
  synchrony and resource constraints when a dependency ID alone is ambiguous?
- Does repeating a local reference require distinct witnesses or allow reuse?
  How should Global Tree leaves bind to Local Trees and shared predicates?
  Which intervals govern conjuncts in each case?
- Which global construction method best preserves evidence and exposes
  unsupported relations? Compare Manager output, deterministic construction
  and model assistance on adjudicated examples.
- When does an estimated execution duration warrant a hard constraint?
  How should estimates and explicit requirements be distinguished at the
  planner boundary when both have the same concrete syntax?

These questions qualify the [working manual](NL2dLTL_MANUAL.md) and guide
evaluation of the [baseline and Agentic Harness](../nl2dltl_harness/docs/ARCHITECTURE.md).

## Semantics and verification

- Which finite interval endpoints count toward a hold? Must its entire window
  fit within the interval? Which Until witnesses are admissible near the end?
- Can Chop operands use empty intervals or share the split position? How do
  holds crossing the split affect satisfaction? Check all cases against the paper.
- Which trace tests, counterexamples and independent human judgments can
  establish semantic fidelity beyond the structural validator?

## Grounding and ambiguity

- How should domain evidence distinguish execution, completion and persistent
  state predicates? When does "then" require interval composition and when
  does "together" require overlap or simultaneous starts?
- Agent modes use one second per step for execution predicates. How should
  fractional measurements be represented? How sensitive are results to
  estimation errors when execution time becomes the minimum duration?
- How should we score unresolved constraints, abstentions and partial answers
  containing `True`? When should the system request clarification?

## Experiments

- Who reviews the pending illustrations and complex compositions? How should
  conflicting or stale Persistent Memory be retired and test leakage prevented?
- Which queries, multilingual tokenization and passage budgets yield useful
  evidence? How should relevance and unnecessary Tool Calling be measured?
- Can the configured live provider sustain the loop? Freeze inputs, model,
  generation settings and knowledge snapshots across modes. Which budgets
  and repeated trials give fair comparisons of semantic accuracy, structural
  validity, coverage, latency and token use?
