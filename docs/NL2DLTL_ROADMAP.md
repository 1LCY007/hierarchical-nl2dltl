# Hierarchical NL2dLTL 研究路线

面向复杂、长程、多机器人任务，研究如何从完整自然语言指令构造可交给 dLTL Planner 的规约 `D=(φ, Ψ)`。研究重点是分块后能否保留原始意图、局部持续时间和跨块约束。保留端到端转换作为独立能力和实验对照。

**当前处于 Phase 1。** [Agentic Harness](../nl2dltl_harness/README.md) 已能通过真实云端 API 完成多轮转换。下一项工作是稳定验证单个复合任务块能否产生可独立使用的局部公式。迁移版已接通 Manager 到逐块局部翻译。完整实验与全局构建仍按原路线推进。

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
| 已有可复用能力 | [Manager 实验前端](../hierarchy/pipeline.py)可生成 Task Blocks。现有 Group 阶段输出原子子任务，尚未输出局部 dLTL。 |
| 设计已确定 | Manager 处理跨块意图，每块交给一次逻辑上的 Local Translation Agent 调用。局部转换复用 Harness。完整规约保留局部公式和全局组合。 |
| 计划中 | 局部输出接口、跨块关系表示、并发汇总、全局构建、独立验证和 Planner 接口。 |
| 理论待确认 | 区间边界、Until 见证位置、Chop 切分、重复引用和树的组合语义。见[开放问题](OPEN_QUESTIONS.md)。 |

### Manager 与任务边界

独立项目通过 `manager` 函数复用原提示词和 [TaskBlock / parse_task_blocks](../hierarchy/task_blocks.py)。保留 `block_id`、`description`、`required_areas`、`depends_on` 及可用的物品、动作和位置线索。现有解析器检查区域和依赖引用等结构条件，无法证明原始约束已全部覆盖。

[原规划器的直接分组](history/manager_benchmark.md)使用 `group_id`。已有 `run_group_stage_blockwise` 仍依赖分组并生成 AtomicSubtask。第一版只借鉴逐块调用方式，保持原有接口不变。Manager 负责理解完整指令、划分相对独立的复合任务、保留跨块关系及其依据。局部公式由 Group 层生成。

### Local Translation Agent 与知识获取

一个 Task Block 可以包含多个技能调用。一次技能执行对应一个原子动作。把自然语言块翻译为局部公式 ψ 是需要验证的转换，Local Tree 是 ψ 的树形表示。若块内关系超出局部语法，例如必须组合完整区间，记录原因并交回分块或全局构建阶段，避免把全局 CHOP 写进局部公式。

每次调用由 Harness 显式注入 [Skill](../nl2dltl_harness/skills/nl2dltl/SKILL.md)、[Core Manual](../nl2dltl_harness/knowledge_base/core/CORE_MANUAL.md) 和工具定义。云端 LLM 自主决定何时读取 Extended Manual、搜索 Few-shot Examples、查询 Duration Knowledge 或已审核的 Persistent Memory，以及何时检查草稿。各块隔离会话并记录来源。共享[知识库](../nl2dltl_harness/knowledge_base/README.md)使用 Markdown、JSON 和 JSONL。

**时长约定。** 区分用户明确要求、实测值和模型估计。当前 Agent 模式采用每秒一步的实验约定，只将已标注的正整数执行时长直接用于对应的执行命题。技能成本只作参考，缺值不补 1。估计值属于建模假设，不能自动升级为用户要求，也不能推出结果状态的保持时间。未来局部接口须保留来源、单位、假设和未决项，让全局构建与评测能区分硬约束和估计。

### 全局公式构建

输入是按块标识关联的局部公式和带依据的跨块关系。汇总时检查缺块、重复标识、命题名称冲突与未解析关系。关系不明确时保留原文并提交复核，禁止把任意 `depends_on` 直接映射为 CHOP。

例如，只有明确要求将任务区间分为两段，前段共同评价 ψ₁、ψ₂，后段评价 ψ₃ 时，才考虑候选组合 `((psi_1 AND psi_2) CHOP psi_3)`。普通先后、重叠和同步需要分别研究。全局构建由 Manager、确定性程序或 LLM 辅助完成仍待实验决定。

## 实施顺序与验收

| 阶段 | 工作及进入下一阶段的依据 |
| --- | --- |
| **1 · Local NL2dLTL Harness，当前** | 对照[工具合同](../nl2dltl_harness/docs/TOOL_SPECIFICATION.md)验证真实调用。手工提供单块输入，核对原文覆盖、局部语法、执行时长来源、工具轨迹、Token 和延迟。记录失败及无法局部表达的情况。保留独立入口。 |
| 2 · Manager Global Task Understanding | 复用 Task Blocks，比较分块粒度。确定块与关系的接口，让每条原始要求可以追溯到块内公式或跨块关系。 |
| 3 · Hierarchical NL2dLTL Integration | 并发调用局部翻译，按块 ID 收集结果。仅对已确认语义的关系构建 Global Tree 和完整规约。失败或缺块时保留部分结果并明确标记。 |
| 4 · Verification and Evaluation | 核对原始论文，完成独立语义验证和人工审核数据集。评估局部、全局和完整任务，比较端到端与分层误差。 |
| 5 · dLTL Planning Integration | 确定 Planner 输入协议，将完整规约直接交给 Planner，分别检查可满足性与多机器人规划可行性，再开展执行实验。 |

### Phase 1 真实 API 记录

用独立 `agentic` 入口要求把一个复合块写成单个 `psi_1`。任务要求门最终连续打开至少 3 步，灯最终连续亮至少 2 步，两个窗口无需重叠。DeepSeek V4 Flash 返回：

```text
psi_1 = ((True U <door_open,3>) AND (True U <light_on,2>))
phi   = psi_1
```

本地记录 `183aa71754294c2ab16724f5ad4d8540` 使用 4 次 API 请求、5 次工具调用，输入 12,946、输出 1,436 Token，总耗时约 10.39 秒。结构检查通过，语义尚未独立验证。这里用现有完整规约封装承载一个局部公式，单次成功不能证明已有通用局部接口。下一步见[Phase 1 实施计划](../nl2dltl_harness/docs/IMPLEMENTATION_PLAN.md)。

## 实验设计与范围

分别控制两个维度。任务理解结构比较端到端和分层。知识使用方式比较 Vanilla LLM、Static Harness、Agentic Harness、Agentic Harness + Memory。固定输入、模型、生成参数、知识快照和评审规则。分别报告结构有效率、语义正确性、任务完整性、时长误差、全局关系准确率、Token、延迟、API 和工具调用次数。接入 Planner 后补充规划可行性。当前不建立完整基准。

当前保留原 OpenGRAIL 模块，主流程不引入 LAP/LAG、River、原 Grouping、DAG Task Graph、MILP、机器人分配或 ROS 执行。无需本地 7B 模型、微调、独立特征分类器、LTL 中间模型、强制关键词预处理、知识图谱或向量数据库。
