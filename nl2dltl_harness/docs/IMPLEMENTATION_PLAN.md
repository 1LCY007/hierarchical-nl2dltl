# Phase 1 implementation plan

Follow the [five research phases](../../docs/NL2DLTL_ROADMAP.md).
The original engineering milestones for the conversation adapter, tools,
logging and live API pilot all contribute to Phase 1. Later research phases
remain pending. Preserve the [four single-call modes](ARCHITECTURE.md)
and both independent agent modes.

## Current audit

- The adapter supports multiple turns, batched calls and a final answer budget.
  Tool support is tested by the provider request itself.
- The [six tool contracts](TOOL_SPECIFICATION.md) have local implementations.
  The default agent enables five. Memory mode adds approved memory retrieval.
  Empty reviewed files currently limit what live retrieval can demonstrate.
- The validator parses local expressions inside complete JSON. A valid
  global reference alone cannot guarantee a single local expression,
  coverage of every clause or a usable Local Tree.
- Logs preserve calls, evidence, versions, timings and available usage.
  Existing scripted tests cover regression cases. Use the live API for
  translation trials.

## Next local translation checks

1. Supply one block by hand without Manager integration. Ask for exactly
   one named fragment with the global field equal to its name. Repeat the
   [compound example](../../docs/NL2DLTL_ROADMAP.md) and vary negation,
   duration provenance and ambiguous ordering.
2. Define an opt-in local result carrying the block ID, local formula,
   atom meanings, duration sources, uncertainties and trace ID. Reuse
   local grammar checks. Flag extra fragments, global operators inside a
   local expression, placeholders and unrepresentable requirements.
3. Record a human comparison of the original clauses and the result.
   Separate unsupported relations from parser and provider failures.
   Review the contract before advancing to global composition. The standalone hierarchy now exercises it through the migrated Manager.

Run `python -m pytest tests/test_nl2dltl_harness.py tests/test_nl2dltl_agent.py -q` and the
[offline replay](../README.md) after each stage. Keep the agent path opt-in.
Defer semantic evaluation software until the [paper semantics](../../docs/OPEN_QUESTIONS.md)
have been verified.
