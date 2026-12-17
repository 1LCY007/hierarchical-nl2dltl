# NL2dLTL tool specification

Implemented by [ToolBox](../tools.py). The
[Harness Loop](AGENTIC_HARNESS_DESIGN.md) registers and dispatches the
following operations according to the experiment condition.

## Interfaces

These are read-only contracts. Search accepts natural language and ranks
keyword or tag matches within the indicated collection. A vector service is
unnecessary. Each evidence item carries a source path, heading or record ID,
snapshot version and relevant text or fields. Empty results mean no matches.
Errors carry a code and concise diagnostic.

| Signature | Scope and result |
| --- | --- |
| `read_manual(section: string, query?: string)` | Resolve a known ID only. Return its section or focus on matching passages within it. |
| `search_knowledge(query: string, limit: integer = 5)` | Return ranked passages across theory and translation rules with source locations. |
| `search_examples(query: string, limit: integer = 3)` | Return relevant approved Few-shot Examples with provenance and tags. |
| `search_memory(query: string, limit: integer = 3)` | Return only human-approved historical cases and corrections with review metadata. |
| `lookup_duration(action: string, object: string)` | Match the action and object pair. Return value, unit, empirical or estimated origin and source. |
| `validate_formula(specification: object)` | Check the full JSON contract. Return valid, semantic_verified=false and errors with field path, message and token or character offset where available. |

For example, after a search for "then", the agent could read `chop` and
`until` together, then submit a draft for validation in a later turn. A
diagnostic at `local_fragments.psi_1` for a zero duration calls for revisiting
the evidence. Substituting an arbitrary positive integer would mask the issue.

## Dispatch and results

- Match each call ID to exactly one result. Enforce enabled names, required
  fields, nonempty string inputs and positive integer limits within the
  cap of 10. Use the [Knowledge Base catalog](../knowledge_base/README.md)
  for section IDs. Never accept arbitrary paths.
- For retrieval return `{call_id, status, items, truncated}`. Each item includes
  source, ID or heading, version and payload. Preserve source qualifications
  when clipping. Apply review filters before scoring and break ties by ID.
  A successful search with no hits returns an empty array.
- For validation return `{call_id, status, valid, semantic_verified, errors, duration_issues, truncated}`.
  Each error identifies a field, message and available offset. An invalid
  specification is a successful tool execution with `valid=false`.
  After structural success, check state hold citations and match each
  action's execution atom and duration against the local formulas used by
  the global formula. Report review issues independently
  of structural validity. The [agent CLI](../README.md) applies the same
  checks to the final answer.
- For execution errors return `{call_id, status: "error", code, message}`.
  Distinguish disabled tools, bad arguments, unknown sections and unavailable
  sources. Avoid leaking credentials or raw provider errors.
