# NL2dLTL Knowledge Base

## dLTL sources

All four runtime references live in [dltl/](dltl/). The GUI lists them under 知识库.
Only the Manager rules are editable in the GUI. The paper PDF is not a runtime dependency.

| File | Consumer | Selection |
| --- | --- | --- |
| [manager.yaml](dltl/manager.yaml) | Manager | The Harness injects `core` before decomposition. |
| [CORE_MANUAL.md](dltl/CORE_MANUAL.md) | Group Stage 3 | The system message includes the notation and semantics between `## Essential` and `## Engineering`. |
| [NL2dLTL_MANUAL.md](dltl/NL2dLTL_MANUAL.md) | Group Stage 3 | `read_manual` and `search_knowledge` return relevant sections of the mathematical specification. |
| [TRANSLATION_RULES.md](dltl/TRANSLATION_RULES.md) | Group Stage 3 | The same tools return engineering rules, including the dependency sections below. |

## Manager retrieval

The structured Manager reads [manager.yaml](dltl/manager.yaml) with the shared ToolBox.
The shared file contains only core rules. Scene priors and examples live in the
[dataset directories](../../datasets/README.md). The Manager and Group Stage 1 share the scene prior. Scene facts and available skills come directly from the selected
scene. The [integration report](../../docs/MANAGER_INTEGRATION.md) covers the protocol
and evidence recorded in each run.

## Structured Group retrieval

See [inventory and provenance](INVENTORY.md) and [live verification](../docs/KNOWLEDGE_LIVE.md).

- Stage 1 uses `search_tasks` for short keywords and `query_skill` for available skills or aliases.
  The JSONL task and skill files contain optional draft references. Check current scene objects,
  interactions, explicit constraints and block scope before using any suggestion.
- Stage 2 uses explicit user times first, then applicable measured observations, reference
  times and finally a model estimate. Each scene reference contains only `skill`, `object`
  and positive `seconds`. Edit it in the [scene library](../../datasets/README.md).
  Keep measured observations with their provenance in the shared duration database.
- Stage 3 can request `read_manual(section="independent_witnesses")` for the published
  semantics. The exact section selector takes precedence over free text.
- The scene's `examples.jsonl` supplies an input preset for the GUI and CLI.
  Only the submitted instruction reaches the Manager and Groups. Agents cannot search this file.
  Mathematical illustrations in the manual remain available to Stage 3.
- corrections.jsonl is an engineering checklist keyed by validation code and recovery stage.
  Matching draft guidance accompanies feedback or a duration miss. It grants no approval and
  never changes rollback decisions. The separate human-reviewed memory store remains opt-in.

## Runtime layout

The Extended Manual is a section view of the canonical [manual](dltl/NL2dLTL_MANUAL.md)
and [translation rules](dltl/TRANSLATION_RULES.md). ToolBox resolves the IDs directly from numbered headings and caches each file on first use. Preserve source
qualifications in every excerpt and avoid maintaining independent definitions.

| Section ID | Source sections |
| --- | --- |
| syntax | 3, 5, 7, 11 |
| semantics | 4, 6, 8 |
| durative_proposition | 4 |
| until | 5, 6 |
| chop | 7, 8 |
| negation_conjunction | 3, 6, 8 |
| local_global | 1, 5, 7, 11 |
| duration_modeling | TRANSLATION_RULES.md and 9 |
| translation_rules | 2, 10 and TRANSLATION_RULES.md |
| independent, finish_to_start, start_to_start | Matching subsection of TRANSLATION_RULES.md |
| independent_witnesses | Conjunction excerpt from section 12 |
| special_cases | 12 and boundary rules in 4, 6, 8 |

- Persistent memory is stored under `datasets/scenes/<scene_id>/memory/`.
  The GUI saves pending records in `drafts.jsonl` and reviewed records in `approved_cases.jsonl`.
  Only human-approved records from the current scene are eligible for opt-in retrieval.
  Stage 0 is the Manager and stages 1 through 3 belong to the Group.
  See the [GUI workflow](../../docs/MANAGER_INTEGRATION.md#编辑知识和提炼记忆).
- `duration/duration_database.json` holds Duration Knowledge as a list of
  records with ID, action, object, value, unit, origin and source. Preserve
  conflicting observations separately. Lookup provides action experience only.

Use one JSON object per line in the JSONL files. Memory entries require nonempty
string fields `id`, `content`, `reviewer`, `date`, `source_run` and
`validation_status` equal to `human_approved`. Each loaded file gets a SHA-256 digest of its decoded text.

## Review and retrieval policy

| State | Storage and visibility |
| --- | --- |
| Pending | Generated cases await human review in run records. Exclude them from retrieval. |
| Approved | A reviewer confirms the case or correction and records provenance. Publish it to the trusted collection. |
| Rejected | Keep the decision and reason for audit. Exclude unsuitable material from trusted retrieval. |

Only human review moves a pending case into approved or rejected status.
If approval is withdrawn, remove the item from subsequent trusted snapshots
and retain the review history. Record the snapshot version used by each run.
Keep corrections out of general theory search so experiments with memory
disabled cannot retrieve them through another tool. See the
[tool contracts](../docs/TOOL_SPECIFICATION.md) for access boundaries.


## Paper-grounded retrieval

[Extended Manual](dltl/NL2dLTL_MANUAL.md) labels P (Paper Definition),
D (Mathematical Derivation), E (Engineering Convention) and Q (Open Question).
Read `special_cases` for the semantic examples and deterministic Correction
Rules in section 12. Read `translation_rules` for the GST/DTA boundary in
section 10. These rules are independent of the human-reviewed memory store.
The [audit](../../docs/SEMANTIC_AUDIT.md) lists remaining code and prompt work.
