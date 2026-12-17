# Migration audit

Source branch feature/nl2dltl-harness at 93f25d8 had a clean worktree.
The original checkout is the historical reference.

| Area | Decision |
| --- | --- |
| nl2dltl_harness | Migrate the baseline, real cloud adapter, agent loop, six tools, knowledge and validation. |
| manager_benchmark | Extract TaskBlock schema and Manager prompts. The frontend imports planner types and benchmark candidate infrastructure. Replace that wiring with the Harness provider client. |
| Group | Preserve decomposition prompts and one-call-per-block intent. Route local translation through the current agent loop. Existing Group emits AtomicSubtask records. |
| Logic | Preserve dLTL grammar and checks. Existing parser checks syntax but exposes no Local Tree. Extend it to emit a syntax tree. No separate general LTL implementation was found on the active or dLTL branches. |
| Tests and data | Retain the two NL2dLTL suites, selected scene fixtures and the historical TaskBlock example. Benchmark integration tests import excluded dependencies. |
| Historical | Preserve benchmark documentation and selected archived inputs. LAG, MiniLM, River, comparison algorithms and their results remain in the source checkout. |
| Excluded | Planning baselines, MILP, VRP, allocation, simulation, execution, ROS, GUI and unrelated environments. |

## Configuration and remaining research

Treat all source provider settings and historical versions as sensitive.
No source API YAML, Git objects, cached output, experiment logs or env files
enter the allowlist. Use environment credentials. Only selected synthetic
inputs will be sent to the existing configured provider for verification.

Global Tree composition, Planner integration, semantic validation and
research adjudication remain open. Knowledge collections are empty at the
source revision and retain their approval boundaries.

A content scan inspected 279 revision blobs at configuration paths across
local refs. Twenty-one contained credential indicators. The current API YAML
and model presets also contain credential fields. None are in the migration
allowlist. Historical findings stay documented without values.
