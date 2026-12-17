# Hierarchical NL2dLTL 研究路线

面向复杂、长程、多机器人任务，研究如何从完整自然语言指令构造可交给 dLTL Planner 的规约 `D=(φ, Ψ)`。研究重点是分块后能否保留原始意图、局部持续时间和跨块约束。保留端到端转换作为独立能力和实验对照。

**当前研究重点是 Phase 1 的局部翻译质量。** 独立仓库已经跑通 Manager 分块、逐块 Group 翻译、Local Tree 解析与并发汇总，覆盖 Phase 2 和 Phase 3 的部分工程任务。分层入口的交付物是带依赖信息的局部结果集合。全局规约构建和 Planner 接入仍待研究。

## 当前实验场景

默认使用 [intent-indoor](../datasets/scenes/intent-indoor.yaml) 全屋场景，包含 6 个区域、5 台机器人。运行 `python -m hierarchy` 时读取场景原始任务描述。下方 room 版本的测试结果保留为历史记录。

## 目标架构

```mermaid
flowchart TD
    I["完整指令及场景信息"] --> M["Manager Agent"]
    M --> B["Task Blocks"]
    M --> R["Global Dependencies 及原文依据"]
    B --> L1["Group Agent 1 · Local Harness"]
    B --> L2["Group Agent 2 · Local Harness"]
    B --> LN["Group Agent n · Local Harness"]
    K["共享 Skill、知识库、云端模型"] -.-> L1
    K -.-> L2
    K -.-> LN
    L1 --> P["局部公式集合 Ψ 及 Local Trees"]
    L2 --> P
    LN --> P
    R --> G["全局公式构建"]
    P --> G
    G --> T["Global Formula φ 及 Global Tree"]
    T --> D["完整规约 D = (φ, Ψ)"]
    P --> D
    D --> V["结构检查、语义验证与复核"]
    V --> A["dLTL Planner"]
    I -.-> E["独立端到端对照"]
    E -.-> D
```

图中各 Group Agent 表示独立的逻辑调用，可共享同一模型和实现。并行翻译只影响生成过程，不能据此推断机器人必须并行执行。

## 当前依据和模块边界

| 状态 | 依据及边界 |
| --- | --- |
| 已实现 | [单次调用与 Agentic 模式](../nl2dltl_harness/docs/ARCHITECTURE.md)均输出完整 JSON。已有局部语法解析、引用检查、动作时长一致性检查和实验日志。迁移版已能输出局部语法树。Global Tree 的构建待研究。 |
| 已实现的分层入口 | [Manager 与 Group](../hierarchy/pipeline.py)生成 Task Blocks、保留依赖 ID、并发翻译并按块汇总。成功结果含局部 dLTL、Local Tree、命题含义、时长依据和调用记录。 |
| 设计已确定 | Manager 处理跨块意图，每块交给一次逻辑上的 Local Translation Agent 调用。局部转换复用 Harness。完整规约保留局部公式和全局组合。 |
| 计划中 | 原生局部输出格式、跨块关系类型与原文证据、全局构建、独立验证和 Planner 接口。 |
| 论文已核对 | [语义规范](NL2dLTL_MANUAL.md)覆盖区间、Until、Chop、重复及 GST 和 DTA。已有独立小迹求值。任务映射及规划器接口见[开放问题](OPEN_QUESTIONS.md)。 |

### Manager 与任务边界

独立项目通过 `manager` 函数复用原提示词和 [TaskBlock / parse_task_blocks](../hierarchy/task_blocks.py)。保留 `block_id`、`description`、`required_areas`、`depends_on` 及可用的物品、动作和位置线索。现有解析器检查区域和依赖引用等结构条件，无法证明原始约束已全部覆盖。

[原 OpenGRAIL 前端](history/manager_benchmark.md)的 `run_group_stage_blockwise` 按组并发，组内逐块输出 AtomicSubtask。独立仓库将每个块交给一次 Group 调用，复用线程池并发模式。六份提示词与原仓库内容一致，当前加载 `task_blocks_system.yaml` 和 `task_blocks_user.yaml`。其余分组和原子子任务提示词作为参考。

Manager 校验区域、块标识和依赖环。每个 Group 收到原始任务、当前块和场景，使用独立会话。每块局部公式用 `psi_1` 命名，由 `block_id` 区分。内部使用 `global_formula = psi_1` 兼容完整规约校验。汇总时按 Manager 顺序写入 `local_results`，将块级依赖单独写入 `global_dependencies`。异常块保留失败状态。

### Local Translation Agent 与知识获取

一个 Task Block 可以包含多个技能调用。一次技能执行对应一个原子动作。把自然语言块翻译为局部公式 ψ 是需要验证的转换，Local Tree 是 ψ 的树形表示。若块内关系超出局部语法，例如必须组合完整区间，记录原因并交回分块或全局构建阶段，避免把全局 CHOP 写进局部公式。

每次调用由 Harness 显式注入 [Skill](../nl2dltl_harness/skills/nl2dltl/SKILL.md)、[Core Manual](../nl2dltl_harness/knowledge_base/core/CORE_MANUAL.md) 和工具定义。云端 LLM 自主决定何时读取 Extended Manual、搜索 Few-shot Examples、查询 Duration Knowledge 或已审核的 Persistent Memory，以及何时检查草稿。各块隔离会话并记录来源。共享[知识库](../nl2dltl_harness/knowledge_base/README.md)使用 Markdown、JSON 和 JSONL。

**时长约定。** 区分用户明确要求、实测值和模型估计。当前 Agent 模式采用每秒一步的实验约定，只将已标注的正整数执行时长直接用于对应的执行命题。技能成本只作参考，缺值不补 1。估计值属于建模假设，不能自动升级为用户要求，也不能推出结果状态的保持时间。局部接口已保留来源、单位、假设和未决项，让全局构建与评测能区分硬约束和估计。

### 全局公式构建

输入是按块标识关联的局部公式和带依据的跨块关系。LLM 交付公式，GST 和 DTA 由外部确定性工具构造。汇总时检查缺块、重复标识、命题名称冲突与未解析关系。关系不明确时保留原文并提交复核，禁止把任意 `depends_on` 直接映射为 CHOP。

例如，只有明确要求将任务区间分为两段，前段共同评价 ψ₁、ψ₂，后段评价 ψ₃ 时，才考虑候选组合 `((psi_1 AND psi_2) CHOP psi_3)`。普通先后、重叠和同步需要分别研究。全局构建由 Manager、确定性程序或 LLM 辅助完成仍待实验决定。

## 实施顺序与验收

| 阶段 | 工作及进入下一阶段的依据 |
| --- | --- |
| **1 · Local NL2dLTL Harness，当前** | 对照[工具合同](../nl2dltl_harness/docs/TOOL_SPECIFICATION.md)验证真实调用。手工提供单块输入，核对原文覆盖、局部语法、执行时长来源、工具轨迹、Token 和延迟。记录失败及无法局部表达的情况。保留独立入口。 |
| 2 · Manager Global Task Understanding | 复用 Task Blocks，比较分块粒度。确定块与关系的接口，让每条原始要求可以追溯到块内公式或跨块关系。 |
| 3 · Hierarchical NL2dLTL Integration | 并发调用局部翻译，按块 ID 收集结果。仅对已确认语义的关系构建 Global Tree 和完整规约。失败或缺块时保留部分结果并明确标记。 |
| 4 · Verification and Evaluation | 扩展有限迹核验，完成独立意图评估和人工审核数据集。评估局部、全局和完整任务，比较端到端与分层误差。 |
| 5 · dLTL Planning Integration | 确定 Planner 输入协议，将完整规约直接交给 Planner，分别检查可满足性与多机器人规划可行性，再开展执行实验。 |

### 真实 API 记录

用独立 `agentic` 入口要求把一个复合块写成单个 `psi_1`。任务要求门最终连续打开至少 3 步，灯最终连续亮至少 2 步，两个窗口无需重叠。DeepSeek V4 Flash 返回：

```text
psi_1 = ((True U <door_open,3>) AND (True U <light_on,2>))
phi   = psi_1
```

独立仓库复测记录 `c43b72bcb8b54fbb9800fb85560de25e` 使用 4 次 API 请求和 5 次工具调用。

分层复测使用 `datasets/scenes/intent-indoor-room.yaml` 和 `--workers 2`。指令明确要求把清洁厨房台面与客厅茶几分成两块，先完成前者。记录 `0c3e14c265404e22a866f053d429e34b` 中两个 Group 的运行窗口重叠。此例验证指定分块后的处理流程，自主选择分块粒度仍待评估。

| 块 | 前置块 | 局部公式 | Group API 请求 | 工具调用 |
| --- | --- | --- | --- | --- |
| B1 | 无 | `<cleaning_kitchen_counter,5>` | 4 | 5 |
| B2 | B1 | `<clean_living_room_coffee_table,12>` | 6 | 9 |

两次复测均通过结构检查，语义待独立验证。运行记录保存在本地忽略目录。后续安排见[Phase 1 实施计划](../nl2dltl_harness/docs/IMPLEMENTATION_PLAN.md)。

## 实验设计与范围

分别控制两个维度。任务理解结构比较端到端和分层。知识使用方式比较 Vanilla LLM、Static Harness、Agentic Harness、Agentic Harness + Memory。固定输入、模型、生成参数、知识快照和评审规则。分别报告结构有效率、语义正确性、任务完整性、时长误差、全局关系准确率、Token、延迟、API 和工具调用次数。接入 Planner 后补充规划可行性。当前不建立完整基准。

原 OpenGRAIL 模块保存在历史仓库，主流程不引入 LAP/LAG、River、原 Grouping、DAG Task Graph、MILP、机器人分配或 ROS 执行。无需本地 7B 模型、微调、独立特征分类器、LTL 中间模型、强制关键词预处理、知识图谱或向量数据库。
