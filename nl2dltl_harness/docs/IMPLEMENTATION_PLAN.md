# Phase 1 implementation plan

Follow the [five research phases](../../docs/NL2DLTL_ROADMAP.md).
The original engineering milestones for the conversation adapter, tools,
logging and live API pilot all contribute to Phase 1. The Manager and concurrent Group integration are already
available for pilot runs. Phase 1 remains focused on local fidelity. Preserve the [four single-call modes](ARCHITECTURE.md)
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
2. Exercise the existing `translate_block` contract with multiple blocks.
   Check for task leakage between blocks, missing clauses, placeholders,
   unsupported relations and naming collisions. Compare worker counts
   using the same block descriptions. A native local JSON contract remains
   a future option.
3. Record a human comparison of the original clauses and the result.
   Separate unsupported relations from parser and provider failures.
   Review the contract before advancing to global composition. The standalone hierarchy now exercises it through the migrated Manager.

Run `python -m pytest tests/test_nl2dltl_harness.py tests/test_nl2dltl_agent.py -q` and the
[offline replay](../README.md) after each stage. Keep the agent path opt-in.
Run the [finite-trace checks](../../tests/test_finite_semantics.py) separately
from intent evaluation. See the [paper audit](../../docs/SEMANTIC_AUDIT.md).
