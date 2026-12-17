# Migration report

Independent checkout `hierarchical-nl2dltl` uses `main` and the requested
GitHub origin. The source branch is `feature/nl2dltl-harness` at `93f25d8`.
The source worktree, refs and repository history were left intact.

| Directory | Contents |
| --- | --- |
| hierarchy/ | Manager TaskBlock extraction, prompt assets, Group orchestration and CLI |
| nl2dltl_harness/ | Standalone baseline, real API adapter, agent loop, knowledge, duration checks and dLTL parser |
| datasets/ | One Intent scene and an archived TaskBlock example |
| tests/ | Original NL2dLTL suites and standalone contracts |
| docs/ | Roadmap, manual, open questions, migration documents and historical references |

The legacy grouping and Group-action prompts are preserved for reference.
The active Group translates each block through the Agentic Harness. Outputs
include local formula strings, Local Trees, duration assumptions and dependency
references. The full Global Tree construction, general LTL parser, semantic
verification and Planner integration remain open. Existing state/local/global
syntax checks and the independent end-to-end baseline remain available.

The [audit](MIGRATION_AUDIT.md) lists exclusions. Solver, allocation,
execution, simulator, ROS, GUI and legacy learning code were left in the
source repository. Historical experiment results remain there. The copied
historical Markdown retains the original source references.

## Verification

- Ran the tests from the standalone checkout with 56 passing.
- Ran baseline fixture replay with structural validation.
- Exercised the Manager and Group CLI with a synthetic two-block scene using
  the existing DeepSeek V4 Flash profile through environment variables.
  The Manager produced B1 and B2. The Group produced
  `<cleaning_cup_kitchen,5>` and `<cleaning_table_hall,12>`.
  Both local trees were recorded under run `d88b04c4a30447339b15361e66380ccd`.
- Exercised the independent Agentic Harness with the same provider. Four
  API calls and five tool invocations produced structurally valid output.
- Active document links resolve inside the standalone checkout. Run logs
  are local artifacts excluded from version control.
- Audited source configuration indicators and checked the staged files and
  new history against source credential values and recognizable secret formats.
  The origin does not inherit objects or commits from the source repository.

The live trials establish structural validity and API integration. Semantic
evaluation and reviewed retrieval corpora are pending.
