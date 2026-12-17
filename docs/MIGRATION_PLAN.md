# Migration plan

Copy from the clean source worktree into a sibling repository using this
allowlist. Paths on both sides are relative to the repository root.

| Source | Destination and adaptation |
| --- | --- |
| nl2dltl_harness/*.py, README.md, docs/*.md, skills/nl2dltl/SKILL.md | Same paths. Adapt CLI, parser and documentation for standalone use. |
| nl2dltl_harness/examples/*, memory/*, knowledge_base/**/* | Same paths. Include only the existing Markdown and JSON/JSONL research assets. |
| docs/NL2DLTL_ROADMAP.md, NL2dLTL_MANUAL.md, OPEN_QUESTIONS.md | Same paths. Amend status and links. |
| manager_benchmark/model.py | hierarchy/task_blocks.py, retaining TaskBlock and its parsing helpers. |
| manager_benchmark/prompts/two-to-group/{task_blocks_system,task_blocks_user,grouping_system,grouping_user}.yaml | hierarchy/prompts/ with identical filenames. The task block pair is active. |
| manager_benchmark/prompts/group/{system,user}.yaml | hierarchy/prompts/group/ as references for action grounding. |
| manager_benchmark/README.md, docs/lag-spec.md | docs/history/{manager_benchmark,lag-spec}.md as historical references. |
| manager_benchmark/lag/examples/intent-indoor-room-blocks.json | datasets/historical/intent-indoor-room-blocks.json. |
| scene/Intent/intent-indoor-room.yaml | datasets/scenes/intent-indoor-room.yaml. Keep labels for evaluation and project out runtime inputs. |
| tests/test_nl2dltl_agent.py, tests/test_nl2dltl_harness.py | Same paths. |

Add hierarchy pipeline and CLI, independent requirements, ignore rules, an
environment example and a root README. Reuse the provider adapter and
validation. Model responses must yield one local formula per successful
block. Report incomplete blocks and keep dependency IDs opaque. After tests,
live API verification and secret scans, create the first commit and verify
its history. Publish to the requested origin after the checks pass.
