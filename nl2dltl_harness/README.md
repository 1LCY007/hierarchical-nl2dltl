# NL2dLTL

The [Hierarchical NL2dLTL roadmap](../docs/NL2DLTL_ROADMAP.md) defines the
Manager and Group roles. The [hierarchy entry point](../README.md) calls this
Harness once per block. The standalone CLI emits a complete specification
and serves as the end-to-end control.

| Status | Scope |
| --- | --- |
| Implemented | A context builder selects references before one generation. The baseline checks JSON and formula structure and logs the run. |
| Implemented, opt-in | In the Agentic Harness the same model can request evidence and revise a draft across multiple API calls. The Harness loads the Skill and Core Manual at startup. |
| Implemented in hierarchy | Manager Task Blocks, concurrent Group calls, one local formula per accepted block and [deterministic global composition](docs/DEPENDENCIES.md) for supported dependencies. |
| Planned | A dLTL Planner interface and global handling of cross-block start-to-start dependencies. |
| Future research | Review examples and measure translation accuracy independently. |

## Run the baseline

From the repository root with Python 3.10+ use the standard-library fixture
replay and the pytest suite. Replay supplies a stored answer and measures no
translation quality.

```powershell
python -m nl2dltl_harness "Eventually hold p for at least 3 execution steps." --response-file nl2dltl_harness/examples/offline_response.json
python -m pytest tests/test_nl2dltl_harness.py -q
```

For live inference install the repository's `openai` dependency and set
`NL2DLTL_API_KEY` securely in the environment. Configure the other required
settings in the same session.

```powershell
$env:NL2DLTL_MODEL = 'your-model'
$env:NL2DLTL_BASE_URL = 'https://your-provider.example/v1'
python -m nl2dltl_harness "Your instruction" --mode memory
```

Optional settings are `NL2DLTL_TEMPERATURE` (0), `NL2DLTL_MAX_TOKENS` (2048)
and `NL2DLTL_TIMEOUT` (120 seconds). Choose `vanilla`, `fixed`, `retrieval`
(default) or `memory`. All four use one generation. Exit 0 indicates structural
validity only. Exit 1 indicates invalid output or a context/provider failure.
Run records in `output/` include prompts and responses. Treat them as sensitive.

## Run the Agentic Harness

Use the same environment settings as live baseline inference. Alternatively,
select an existing YAML profile explicitly with PyYAML installed.

```powershell
python -m nl2dltl_harness "Eventually hold p for at least 3 execution steps." --mode agentic
python -m pytest tests/test_nl2dltl_harness.py tests/test_nl2dltl_agent.py -q
```

The profile supplies only model, base_url and api_key. Other generation
settings come from the environment. The OpenAI-compatible Chat Completions
adapter disables thinking for DeepSeek V4. Each turn is a billable request
and transmits conversation history, including selected local evidence.
Use `agentic-memory` to enable reviewed memory. Neither mode writes knowledge.
The shipped reviewed collections and duration table are empty.

Defaults are `--max-steps 8` and `--context-bytes 64000` for serialized
messages and schemas. The last allowed request is reserved for the answer.
Budget exhaustion without a final answer returns incomplete. Exit 0 means
a final JSON answer passed structural checks, even if ambiguities remain.
Inspect the printed record path for the formula, uncertainties and trace.
See the [pre-integration audit](docs/TOOL_AUDIT.md).

### Execution time by object

Add `--scene datasets/scenes/intent-indoor-room/scene.yaml` to either agent mode to
provide environment, robots, optional skill costs, requirements and aliases.
The positional instruction remains the task. Only the selected scene fields
are sent to the provider. Omit evaluation labels from those fields.

Inspect `parsed_output.duration_assumptions.actions` for a row per skill
invocation. The model estimates execution time for the particular object or
destination. Each row contains atom, skill, object, value, unit, source and basis.
Missing costs have no default. Unknown times use null. Estimated times need
independent measurement before use as empirical data.

One execution step represents one second in the agent modes. A row with
`atom="cleaning_pan"`, `value=45` and `unit="seconds"` requires
`<cleaning_pan,45>` in a local fragment referenced by the global formula.
Each invocation has a distinct atom even when skills repeat. A supported
one-second action uses 1 directly. Unknown, fractional or inconsistent
durations require review. The minimum hold applies to action execution.
Independent requirements on the resulting state retain their own durations.

Draft and final checks report `duration_issues` separately from syntax.
For a one-step state hold, cite the exact instruction clause in
`duration_assumptions.hold_evidence` keyed by state expression. The checker
recognizes common Chinese and English one-step wording. It cannot establish
that the quote entails the formula or that the estimates are accurate.
Outstanding issues or standalone `True` fragments yield `needs_review`
and exit 1. The latter are listed in `validation.review_fragments` for
human review. Check uncertainties even on success.

## Where to look

- Package-level Python files implement the CLI and baseline. See the
  [architecture](docs/ARCHITECTURE.md) for components, modes and the Harness Loop.
- `examples/` holds the standalone response fixture. Scene input presets live under `datasets/scenes/`.
  `memory/` holds the empty baseline store and researcher notebook.
- [Reference manual](knowledge_base/dltl/NL2dLTL_MANUAL.md) defines the working formalism.
  [Translation rules](knowledge_base/dltl/TRANSLATION_RULES.md) explain engineering choices.
- [Skill](skills/nl2dltl/SKILL.md) and [Core Manual](knowledge_base/dltl/CORE_MANUAL.md)
  describe agent behavior and initial knowledge. Only agent modes load these files.
- [Open questions](../docs/OPEN_QUESTIONS.md) track research decisions.
  [Audit](docs/AUDIT.md) preserves the implementation history.
- [Agentic Harness design](docs/AGENTIC_HARNESS_DESIGN.md) defines the loop and
  four research conditions. See the [tool contracts](docs/TOOL_SPECIFICATION.md),
  [Knowledge Base](knowledge_base/README.md) and [implementation plan](docs/IMPLEMENTATION_PLAN.md).

See the [semantic specification](knowledge_base/dltl/NL2dLTL_MANUAL.md) and [consistency audit](../docs/SEMANTIC_AUDIT.md).
