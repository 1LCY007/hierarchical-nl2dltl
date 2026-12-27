# Agentic Harness design

See the [hierarchical roadmap](../../docs/NL2DLTL_ROADMAP.md) for the
system boundary. This loop describes one translation call. The Group
adapter shares the model configuration across blocks. Each call creates
a new conversation and tool executor. Each executor caches sources on first
use. Freeze knowledge files for the duration of a comparison. Cross-block composition belongs outside the loop.

The [implemented baseline](ARCHITECTURE.md) performs one
generation. The implemented Harness Loop lets the same model acquire evidence
across turns while retaining one task and one final specification.

## Initialization and provider boundary

A cloud API has no automatic access to local files. At task start the Harness
reads the instruction body of [SKILL.md](../skills/nl2dltl/SKILL.md) and the
[Core Manual](../knowledge_base/dltl/CORE_MANUAL.md) into system instructions.
Register the enabled subset of the six [tool schemas](TOOL_SPECIFICATION.md)
with the [section catalog](../knowledge_base/README.md). Append the
unchanged user instruction. Pin these inputs for the task. Keep the complete
Extended Manual local.

Use one adapter operation `step(history, tools)` returning assistant
content, ordered calls with IDs, names and arguments, completion status and
optional usage. The adapter maps provider roles, argument encodings, call IDs,
result envelopes and finish reasons. Settings are bound at adapter construction. The first API request tests tool support. Provider failures stop the run with the exception class and available HTTP status. Count one API
attempt per step, including failed attempts.

## Harness Loop

```text
initialize history, tools, run record and positive max_steps
for step in 1..max_steps:
    if pinned context and required history cannot fit: finish incomplete(context_limit)
    response = adapter.step(history, [] if step == max_steps else tools)
    record timing, usage and completion status
    append assistant message including all requested calls
    if response has calls:
        for call in response order:
            result = checked_dispatch(call)
            record evidence and tool latency
            append bounded result with matching call ID
        continue
    if response is a completed final answer:
        parse JSON and independently validate structure
        finish with raw answer, parsed output if available and validation report
    finish incomplete(unexpected_stop)
finish incomplete(step_limit)
```

Reserve the last allowed API request for final output with Tool Calling
disabled. A one-step budget permits only direct generation. On earlier turns
calls take precedence over accompanying draft text. All results in a batch
precede the next model turn. A subsequent query may depend on any earlier
result. A final answer on the last step is accepted. A call-only last step
ends incomplete. A malformed final answer is recorded as invalid without
silent repair. Draft validation never substitutes for the final check.

Reject unknown tools, invalid arguments and out-of-range limits before access.
Return a linked error for a recoverable tool failure so the model may revise
its request within budget. Abort on missing initialization files, broken call
correlation, provider timeout or fatal protocol error. Every exit saves status,
reason and partial history with secrets removed. Never score an interrupted
draft as a completed translation.

## Context and experimental records

Pin the original instruction and system content. Append each assistant call
and its corresponding tool result once. Cap results at 8,000 characters and omit items that exceed the budget,
retain source IDs and mark truncation so a narrower query can recover detail.
The byte budget is a local guard, not a provider token count. Configure it to leave output headroom. Keep the full ordered trace locally even
when passages are clipped for the model.

The following are reporting targets for controlled trials. Extend baseline records with Skill, Core Manual and Knowledge Base versions,
provider adapter, budgets, per-turn call IDs and arguments, returned evidence,
retrieved document locations, truncation flags, errors and concise decision
summaries. Exclude private reasoning. Record per-call input/output tokens
and latency, tool times and wall-clock total. Mark missing usage as unknown
and totals as partial. Include final structural status and unresolved
ambiguities separately from any later human judgment.

## Experimental comparison

These conditions vary knowledge access. The roadmap separately varies
end-to-end versus hierarchical task understanding.

The following are research conditions, separate from the four existing CLI
modes. Freeze a single task set, reference snapshot, model, generation settings
and scoring rubric before comparison. Keep held-out tasks and their corrections
out of all retrieval sources. Use the same structural check after every run.

| Condition | Knowledge available to the model | Baseline relationship |
| --- | --- | --- |
| Vanilla LLM | Original instruction alone | Existing `vanilla` |
| Static Harness | Fixed core instructions, fixed manual passages and fixed Few-shot Examples, one call | Planned control. Existing `fixed` omits manual passages and `retrieval` varies them by input. |
| Agentic Harness | Skill, Core Manual and all tools except `search_memory` | `agentic`. Disable memory in both registration and dispatch. |
| Agentic + Memory | Same agent plus `search_memory` over a frozen human-approved snapshot | `agentic-memory`. Existing `memory` retrieves before generation. |

For the static condition, freeze passage and example IDs across tasks. Share
the output contract and essential instructions across assisted conditions.
Hold agent step limits and context budgets constant across the two agent
conditions. Keep memory out of general knowledge search. Record actual usage
even when an agent requests no evidence.

### Run record and analysis

Store one record per task, condition and trial. Include the original instruction,
model and public configuration, ordered calls and results, retrieved IDs and
versions, input and output tokens, total latency, final formula and structural
report. Count API attempts separately from individual tool invocations. One
response requesting two tools adds one API attempt and two tool requests.
Record rejected requests separately from executed invocations. Exclude the
automatic final structural check from model-requested tool counts.

Attach human semantic evaluation by run ID with review status, reviewer,
rubric version, judgment and concise rationale. Leave unreviewed outcomes
pending. Keep experiment judgments separate from approval for reuse.
Compare paired results on the same tasks, reporting incomplete runs, structural
validity, human-rated fidelity, review coverage, latency and token costs.
Evaluate whether autonomous retrieval helps and whether approved memory adds
value. Either may increase cost or reduce accuracy.
