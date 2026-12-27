# Manager 和 Group 提示词

GUI 和 `python -m hierarchy` 共用五份英文 YAML。程序按块并发运行，每个 Group 按顺序执行三个阶段。阶段内的模型可以多次请求工具。程序负责调用工具、校验输出和决定回退位置。

## 编辑入口

修改每次都要发送的指令时，直接编辑 `content`。只有在特定条件下才发送的文本放在 `sections` 中。两者会按下表组装，不会因为多写一段就多调用一次模型。编辑 YAML 时直接保存正文，去掉从聊天窗口复制的 Markdown 代码围栏。

技能参数和适用条件维护在[技能库](../nl2dltl_harness/knowledge_base/skills.jsonl)。房间习惯、物品常见位置和参考时长按[场景目录](../datasets/README.md)分别维护，避免把具体场景的假设写入通用提示词。

| 文件 | 常驻内容 | 按条件追加的内容 |
|---|---|---|
| [manager/system.yaml](manager/system.yaml) | Manager 职责、分块和一致性检查 | 开启记忆时加 `memory`。格式或分块校验失败时用 `correction` 生成纠正消息 |
| [group/system.yaml](group/system.yaml) | 块作用域、工具使用和问题反馈 | 只有当前阶段可调用 `search_memory` 才加 `memory` |
| [group/stage1_action_refinement.yaml](group/stage1_action_refinement.yaml) | 动作、技能和关系提取 | 块含 `global_context` 字段时加同名段，包括空列表 |
| [group/stage2_duration_estimation.yaml](group/stage2_duration_estimation.yaml) | 已知时长的使用方式、缺失时的估计方法和返回字段 | 程序向用户消息写入每个动作的证据和时间步长 |
| [group/stage3_dltl_generation.yaml](group/stage3_dltl_generation.yaml) | 持续命题和关系转换 | 追加核心手册节选，再按块内 FS 选择 `fragments` 或 `formula`，两者互斥 |

[load_prompt](../nl2dltl_harness/prompts.py) 按文件 ID 定位项目根目录下的 YAML。每次组装从磁盘读取，工作目录不影响路径。保留 `id`，用字符串填写 `version` 和 `description`。只有 `content` 和启用的 `sections` 正文进入消息。配置缺失或指定段为空时加载器会报错。请在任务之间编辑，避免同一任务不同阶段读到不同版本。

## 模型收到的消息

[Manager](../hierarchy/structured_manager.py) 把 `content`、[分块知识](../nl2dltl_harness/knowledge_base/dltl/manager.yaml)和场景先验放入系统消息。用户消息包含原始指令、区域、初态、技能、可放置设施映射和可用的场景描述。开启记忆后程序按指令检索至多三条 Manager 记忆。Manager 不接收工具定义。返回的 JSON 必须同时包含以下三个数组。

| 字段 | 何时返回 `[]` |
|---|---|
| `task_blocks` | 无法形成任何可执行的任务块，必须在 `unresolved` 记录原文及原因 |
| `global_dependencies` | 没有已确认的整块 FS 或 SS 依赖。存疑的关系仍须列入 `unresolved` |
| `unresolved` | 无需审核的目标或约束 |

三个数组不能同时为空。报告中的 `depends_on` 由程序根据 FS 计算，Manager 不生成该字段。

[流水线](../hierarchy/pipeline.py) 传递当前块、其他块摘要和相关全局依赖。[Group.prepare](../nl2dltl_harness/structured.py) 将共享指令和当前阶段指令组装为系统消息。共享段的 `{issue_codes}` 来自 [ROUTES](../nl2dltl_harness/group_contract.py)。用户消息始终包含 `block`、`instruction`、`stages` 和 `feedback`。各阶段仅继承已通过校验的结构化结果。阶段内部保留工具调用与返回值。

| 阶段 | 补充输入 | 模型可用工具 | 正常返回 |
|---|---|---|---|
| 1 | 场景描述、先验、区域、物品、技能、相关初态和重试时可复用的 ID | `search_tasks`、`query_environment`、`query_skill` | `actions` 和 `relations` |
| 2 | `step_seconds`、`evidence` 和未命中时的纠错规则 | `lookup_duration`、`query_skill_duration` | `durative_propositions` 中的 ID、秒数和依据。程序计算步数 |
| 3 | `allowed_holds`、`plan`、`rule_sections` 和[核心手册](../nl2dltl_harness/knowledge_base/dltl/CORE_MANUAL.md)节选 | `read_manual`、`search_knowledge`、`evaluate_trace` | 有块内 FS 时给出 `local_fragments`、`ss_constraints`，其余返回 `local_formula` |

启用记忆后各阶段额外开放 `search_memory`。最后一轮关闭工具。权限由 [GroupTools](../nl2dltl_harness/group_tools.py) 控制。场景任务预设只填写输入，工具不检索任务示范答案。公式规则、任务知识和已审核记忆仍独立可用。

[校验与块内组合](../nl2dltl_harness/group_contract.py) 生成每块的一个 ψ，允许内部 CHOP。[全局组合](../hierarchy/composer.py) 仅使用块名和允许的算子。依赖不生成额外命题。跨块 SS 仍需审核。

## 核对实际请求

打开 `runs/<运行ID>/hierarchy.json` 查看 `manager.messages`。再按 `local_results[].trace` 打开 Group 记录，核对 `attempts[].messages`、`lookups`、`validation` 和 `enabled_tools`。复用的块查看原运行目录。日志含原始任务，请妥善保管。

从项目根目录运行 `python -m pytest -q tests/test_prompts.py tests/test_scene_data.py` 可检查模板、动态输入和分支权限，不访问模型服务。
