# Scene folders

Each scene has one directory under `datasets/scenes/`. The directory name, the
`scene_id` in the scene file and the `id` in its prior must match. Use English
for scene descriptions, guidance, example text and memory summaries. The GUI
accepts instructions and reviewer comments in other languages.

## Indoor scene

| File | Purpose |
|---|---|
| [scene.yaml](scenes/intent-indoor-room/scene.yaml) | A description, four areas, three robots, capabilities and initial state. Evaluation labels are excluded from model inputs. |
| [prior.yaml](scenes/intent-indoor-room/prior.yaml) | Customary locations and uses shared by the Manager and Group Stage 1. Explicit requests and observed facts take precedence. |
| [duration_database.json](scenes/intent-indoor-room/duration_database.json) | 25 editable timing references. Each skill and object pair has one positive value in seconds. |
| [examples.jsonl](scenes/intent-indoor-room/examples.jsonl) | One input preset, **UNO game night**. It fills the task field and supplies the CLI default. It has no approved model answer. |
| [memory/](scenes/intent-indoor-room/memory/) | Private drafts in `drafts.jsonl` and published revisions in `approved_cases.jsonl`. Only explicitly approved entries for the selected scene and stage can be retrieved. |

Shared rules, skill definitions and correction guidance remain in the
[general knowledge base](../nl2dltl_harness/knowledge_base/README.md).
An absent scene file for a particular type of reference supplies no matches.
The system never substitutes another scene's examples, timing data or memories.

## Adjust reference times

In the GUI, open **场景与示例 → 场景时长**. Add or edit a row and select **保存并供 Agent 使用**.
The next translation or rerun of the affected block retrieves the matching row in Stage 2.
Past results and reused blocks retain their original times. Saving alone makes no API call.

Each record has exactly three fields, such as `{"skill":"pick","object":"book","seconds":3}`.
For mopping, the area ID serves as the object. The two original mug placement references
(4 and 5 seconds) now share a 4.5-second default. These references are estimates.
The harness records `prior_estimation` at retrieval time. A user-specified time or applicable
measured execution takes precedence. The step count is rounded up after dividing by the step length.

## Add a scene

1. Create a folder such as `datasets/scenes/warehouse-01/`. Use letters, digits,
   hyphens and underscores, starting with a letter or digit.
2. Create `scene.yaml` with `scene_id: warehouse-01`, an English description,
   environment and robots. Follow the indoor scene's field structure.
3. Write a brief `prior.yaml` with `id` matching the folder and an English `description`.
   Describe usual storage locations and room uses. Keep current object positions in the scene file.
4. Start `duration_database.json` with an empty array if no relevant timing data exists.
   In `examples.jsonl`, use one JSON line with `id` set to `default`, a `name` and
   an `instruction`. An empty memory directory is sufficient. The GUI creates draft and approved files on first use.
5. Restart the GUI and select the new scene. For the CLI, pass
   `--scene datasets/scenes/warehouse-01/scene.yaml`. A submitted translation calls the configured model.

Drafts and approved memories stay local and are excluded from Git.
Legacy runs without scene IDs appear under the original indoor scene only.
