# NL2dLTL Knowledge Base

The [Core Manual](core/CORE_MANUAL.md) loads in both agent modes. The running
[baseline](../docs/ARCHITECTURE.md) still reads its original manual,
example library and memory store. No migration or trust upgrade has occurred.

## Runtime layout

Paths below are relative to `knowledge_base/`. Only `core/CORE_MANUAL.md`
is required at initialization. The following layout describes local sources.
Use Markdown for explanations and instructions, JSONL for independently
reviewed records and JSON for a small lookup table.

The Extended Manual is a section view of the canonical [manual](../../docs/NL2dLTL_MANUAL.md)
and [translation rules](../docs/TRANSLATION_RULES.md). ToolBox resolves the IDs directly from numbered headings and caches each file on first use. Preserve source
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
| special_cases | 12 and boundary rules in 4, 6, 8 |

- `examples/approved_examples.jsonl` holds researcher-prepared Few-shot Examples.
  Reuse the baseline example fields plus provenance. Exclude pending illustrations.
- `memory/approved_cases.jsonl` and `memory/correction_rules.md` hold Persistent
  Memory from reviewed runs. Keep candidate outputs in run logs. A human checks
  the interpretation, edits or rejects it, and explicitly publishes an approved
  record or rule with ID, source run, reviewer and date. Require human approval
  even for formally validated material. Filter before ranking. No inference tool
  writes to either collection.
- `duration/duration_database.json` holds Duration Knowledge as a list of
  records with ID, action, object, value, unit, origin and source. Preserve
  conflicting observations separately. Lookup provides action experience only.

Use one JSON object per line in the JSONL files. For corrections put one
JSON object in each fenced json block. Memory entries require nonempty
string fields `id`, `content`, `reviewer`, `date`, `source_run` and
`validation_status` equal to `human_approved`. Examples follow the baseline
approval gate. Each loaded file gets a SHA-256 digest of its decoded text.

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

[Extended Manual](../../docs/NL2dLTL_MANUAL.md) labels P (Paper Definition),
D (Mathematical Derivation), E (Engineering Convention) and Q (Open Question).
Read `special_cases` for the semantic examples and deterministic Correction
Rules in section 12. Read `translation_rules` for the GST/DTA boundary in
section 10. These rules are independent of the human-reviewed memory store.
The [audit](../../docs/SEMANTIC_AUDIT.md) lists remaining code and prompt work.
