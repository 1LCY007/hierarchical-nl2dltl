# Hierarchical NL2dLTL

The Manager converts task instructions and scene information into Task Blocks
and dependency references. A Group call translates each block into a local
dLTL formula. Group calls share the Agentic Harness, tools and cloud model.
The current command produces local syntax trees and preserves dependencies
for the future Global Tree stage. See the [research roadmap](docs/NL2DLTL_ROADMAP.md).

Install with `python -m pip install -r requirements.txt` in Python 3.10 or newer.
Set the variables listed in [.env.example](.env.example) in your shell.
The example file documents the variables. Python reads the environment directly.

```powershell
python -m hierarchy "Clean the living room floor." --scene datasets/scenes/intent-indoor-room.yaml
python -m nl2dltl_harness "Eventually hold p for at least 3 execution steps." --mode agentic
python -m pytest -q
```

Use `--workers 2` on the hierarchy command to translate up to two blocks
concurrently. The default is one. Each Group has its own conversation and
trace. The report keeps Manager order and the original dependency IDs.
Concurrency applies to translation only. Global scheduling and temporal
composition remain research questions.

The hierarchy command sends the instruction and selected scene facts to the
configured provider. Reports are in ignored `runs/`. `local_complete`
means every block returned one structurally checked local formula. Review
the logged uncertainties and estimates before using a result.

The [independent Harness](nl2dltl_harness/README.md) also supports single-call
baselines and fixture replay. See the [audit](docs/MIGRATION_AUDIT.md),
[plan](docs/MIGRATION_PLAN.md) and [report](docs/MIGRATION_REPORT.md).
