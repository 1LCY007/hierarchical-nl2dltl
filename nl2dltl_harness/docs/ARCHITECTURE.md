# NL2dLTL architecture

The [research roadmap](../../docs/NL2DLTL_ROADMAP.md) owns the target
hierarchy. This page describes the executable Phase 1 component.

## Implemented baseline

`__main__.py` selects a mode and a client. `pipeline.py` builds context once,
calls `generate(messages)` once, parses the raw JSON, validates it and writes
one run record. There is no retry, repair, Tool Calling or automatic memory write.

| Mode | What context.py sends with the complete instruction |
| --- | --- |
| A - vanilla | Nothing else |
| B - fixed | Inline CORE prompt v0.3 and first four eligible examples at most |
| C - retrieval | CORE, up to four ranked sections of the [manual](../../docs/NL2dLTL_MANUAL.md) and up to four ranked eligible examples |
| D - memory | C plus up to four relevant eligible memory records |

`retrieval.py` ranks positive word overlap with serialized records, breaking
ties by ID. Missing selected examples trigger a warning outside vanilla.
The baseline accepts `human_approved` or `formally_validated` with provenance.

- `examples/library.json` is an array of records with `id`, `natural_language`,
  `atomic_propositions`, `duration_information`, `local_fragments`,
  `global_formula`, `explanation`, `tags` and `validation_status`.
  Keep the library frozen for fixed-mode comparisons.
- `MemoryStore.add` explicitly appends to `memory/cases.jsonl`. Records carry
  `id`, `kind` (case, correction, semantic_error or convention), `content`,
  `tags`, `validation_status`, `provenance` and a default UTC `created_at`.
  Approval metadata relies on the caller. Writes assume one process.
  `memory/rules.md` is an unqueried notebook.

`llm.py` configures an OpenAI-compatible client. Offline replay substitutes a
file for its response. `validation.py` checks schema, identifiers, references,
operator levels, positive integer durations and agreement between both copies
of the specification. Logs include run ID, UTC timestamp, public settings,
messages, prompt version, retrieved IDs and headings, raw and parsed output,
validation, warnings, errors, inference latency and available usage. Configuration
omits endpoint and key. The writer redacts literal key matches.

## Agentic Harness - implemented in agent.py and tools.py

One general-purpose cloud LLM reads the whole instruction, identifies actions,
objects and temporal relations, assesses durations, chooses evidence and writes
one complete specification. Each invocation has its own conversation.
The standalone path operates without a Manager or planning dependencies.

The [hierarchy pipeline](../../hierarchy/pipeline.py) validates Manager
block IDs, area references and dependency cycles. Each Group runs
`translate_block` in its own conversation. A local result requires exactly
one fragment named `psi_1` and `global_formula` equal to that name. This
field wraps the local output for compatibility. The block ID scopes each
fragment. The parser builds the Local Tree and the report includes atom
meanings, duration assumptions, uncertainties and a trace reference.

The worker pool limits simultaneous calls. Results follow Manager order.
An exception in a Group records an incomplete block and allows the other
results to be collected. Inspect `global_dependencies` separately. Global
formula construction awaits verified relation semantics.

The Harness initializes the conversation, executes local tools, maintains
history, enforces budgets, validates the final answer and records the experiment.
The model can use zero or more retrieval turns. Human review follows the run.

`Whole instruction -> Skill + Core Manual + enabled tools -> one LLM -> final JSON -> structural check -> human review`

During generation, the LLM may request tools repeatedly. The Harness returns
each result to that same conversation. Select `agentic` or `agentic-memory` explicitly. The default remains retrieval.

| Design responsibility | Authoritative document |
| --- | --- |
| Agent behavior and output constraints | [Skill](../skills/nl2dltl/SKILL.md) and [Core Manual](../knowledge_base/core/CORE_MANUAL.md) |
| Provider adapter, loop, context and experimental comparison | [Agentic Harness design](AGENTIC_HARNESS_DESIGN.md) |
| Dispatch contracts and errors | [Tool specification](TOOL_SPECIFICATION.md) |
| Section catalog, data sources and review states | [Knowledge Base](../knowledge_base/README.md) |
| Implementation order and acceptance checks | [Implementation plan](IMPLEMENTATION_PLAN.md) |

## Future research

Use [open questions](../../docs/OPEN_QUESTIONS.md) to plan semantic evaluation
and controlled comparisons. Neither replay nor a successful structural check
establishes translation accuracy.
