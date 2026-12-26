# Hierarchical NL2dLTL 研究路线

面向复杂、长程、多机器人任务，研究如何从完整自然语言指令构造可交给 dLTL Planner 的规约 `D=(φ, Ψ)`。研究重点是分块后能否保留原始意图、局部持续时间和跨块约束。保留端到端转换作为独立能力和实验对照。

**现状**　实时翻译、人工评分、修改和重跑已经打通。下一轮建议先解决两个交付问题。用户修改 B2 后，怎样确认 B1 仍适用？用户导出 φ 后，怎样确认所有人都能按同一份定义解释它？完成这两项再积累正式示例和记忆。

## 未来开发方案

本方案依据当前工作区代码、知识文件和已有运行记录。下文用运行 ID 前 8 位定位本机 `runs/<完整 ID>/`，该目录不进入 Git。最近的审核与重跑操作见[集成文档](MANAGER_INTEGRATION.md#实时审核与运行统计)。旧版基线和早期实验保留在本文后半部分。

### 1. 已有能力和未完成边界

| 环节 | 已有能力 | 仍缺什么 |
|---|---|---|
| 任务翻译 | Manager 读取分块知识并输出证据、FS、SS 和未决要求。每块一个并发 Group，三阶段生成一个完整 ψ，ψ 内允许 CHOP | 尚无独立方法保证用户目标覆盖、推断必要、动作可执行。按原决定暂缓 P0-2、P0-3 |
| 全局组合 | 确定性生成 φ、Ψ 和全局树，区分 composed、needs_review、blocked | 缺少输出版本、独立导出一致性检查及约定好的下游消费方式。结构通过不代表完成语义验证 |
| 人工审核 | 整体或单块评分、判断、备注、修改描述、定向重跑与整体重跑 | 目前只能继续最近一次 GUI 运行。缺少历史列表、父子对比、复用风险提示和按阶段重跑。修改的是自然语言输入，未提供动作或公式编辑器 |
| GUI | 实时阶段、检索结果、Token 与耗时侧栏、图与公式联动、LaTeX 和 JSON 导出 | 缺少任务中断后恢复、查询旧版本和稳定的 GUI 回归用例。当前单用户、一次一个任务，任务内 Group 并发 |
| 知识与记忆 | 可编辑知识、手工写记忆、从历史输出和人工反馈提炼草稿，支持发布、修订、撤回与分阶段检索 | 当前不注入 Few-shot，记忆冲突检查与效果评估尚未完成 |
| 模型、场景与时长 | DeepSeek Flash 已有真实记录，支持自定义兼容端点。CLI 支持场景和时间步参数 | GUI 仅提供一个室内 YAML，默认每步 1 秒。缺少多场景与分角色模型配置验证、真实时长数据 |
| 研究与执行 | 已有解析、有限迹求值和部分关系回归 | 自然语言意图评估、完整语义证明、GST、DTA、外部规划执行和正式对比实验仍未完成 |

### 2. 本轮核查证据

对本机 `runs/*/hierarchy.json` 按修改时间选取下列四份 DeepSeek Flash 报告，在内存中重新调用 [compose](../hierarchy/composer.py)。下表记录历史运行。当前版本按块名重新组合，跨块 SS 暂不产生全局公式。这只能说明相同输入可重组，不代表新的模型调用会给出同一分块。

| 记录 | 块数 / ψ 数 / 跨块约束数 | 状态 | 作为后续验收用例的原因 |
|---|---:|---|---|
| `5e9a7c86` 清洁沙发后拖地 | 2 / 2 / 1 | composed | FS 首次运行，9 次 API 调用 |
| `3bfff729` 单独修改 B2 | 2 / 2 / 1 | composed | 4 次 API 调用，B1 的 trace 位于父目录对应的原运行中，须沿 reused_from 查找 |
| `abf3d56b` 改为严格同时开始 | 2 / 2 / 1 | needs_review | 有 SS 边，仍保留严格同步未决项。仅有 SS 无法保证同一时刻启动 |
| `b1b9d1c4` UNO 室内任务 | 5 / 5 / 1 | needs_review | 19 个动作。共用桌子的指代和 Bob 的食品适用性均未确认 |

**检查到的具体缺口**

1. **导出需与依赖图一致。** 当前校验器拒绝额外依赖名和约束表，独立导入时还应核对 CHOP 方向与 Manager 的 FS。旧记录应从原始分块和局部结果重组。
2. **结果与输入缺少绑定。** 在 `3bfff729` 的内存副本中，仅将 B2 描述从拖地改成准备咖啡，保留原动作，组合器仍给出 composed。正常 GUI 单块修改会重跑 B2，此例说明重新导入旧报告时缺少输入一致性检查。两次检查都未修改原日志。
3. **定向重跑未检查关联块。** [流水线](../hierarchy/pipeline.py)按目标 ID 复用其余块。Group 原本读到的其他块描述、共用物品或 FS 前置结果可能已变化。服务端仅保存最新任务入口，整体重跑的来源字段在 `gui.json` 中，单看 `hierarchy.json` 可能找不到父任务。
4. **审核范围与数据质量。** [审核服务](../gui/server.py)按列表位置保存未决项判断。审核结果没有独立的问题 ID、审核人或测试标识字段。现有演示测试分数在备注中注明非人工标注，不能直接作为人工评价样本。
5. **工程回归缺口。** 本轮显式运行四份确定性测试，共 41 项通过。当前 Git 工作区有 4 份旧测试显示删除，包括 `tests/test_finite_semantics.py`，新测试、GUI 和组合器等仍有未跟踪文件。需先盘点可替代覆盖和交付范围，不自动恢复或删除旧文件。默认 pytest 可能在本机 API 文件存在时运行计费测试，且默认发现规则不会选中 `check_relation_semantics.py`。

### 3. 实施顺序和验收

#### 第一轮 · 修改后可追溯，导出后可核对

保持现有界面布局、模型、推理提示和数学语义。下列任务按依赖顺序实施。第 1、2 项完成后就可以先交付给日常审核使用。

| 顺序 | 改动位置与实施方式 | 完成条件 |
|---|---|---|
| 1. 统一运行与审核记录 | [流水线](../hierarchy/pipeline.py)、[GUI 服务](../gui/server.py)。给运行、审核和未决项分配稳定 ID，记录协议版本、父运行、变更范围、复用来源、场景和知识版本、每步秒数及非敏感模型配置。显式区分人工和测试数据 | 从任意子报告可追溯父报告、原意见、旧动作和日志。单块与整体重跑均有来源。缺失来源会提示。审核记录不覆盖原文，测试分数默认排除，密钥不落盘 |
| 2. 历史与对比 | [GUI](../gui/app.js) 增加只读历史入口和版本对比。展示指令、块描述、动作、时长、局部公式、全局边、审核及调用量差异。整项重新分块时不能仅靠 B1、B2 对齐 | 关闭并重启后可打开三次关联运行，区分新增、修改、复用和无法对齐的块。打开、对比、保存审核均不调用 LLM。旧版本修改生成新分支 |
| 3. 重跑范围判断 | 复用前比对原指令、场景、步长、块内输入、依赖边、共享物品和目标。先实现“仅本块 / 建议全量重跑”两种选择，给出依据。无法确定影响时保留待审，不静默沿用 | 单纯改写 B2 可以保留 B1。更换共用桌子、修改跨块顺序、用户时长或已被下游依赖的动作时，展示受影响块及原因。重跑失败可返回原结果 |
| 4. 导出一致性检查 | [组合器](../hierarchy/composer.py)、[校验器](../nl2dltl_harness/validation.py)、CLI 与 GUI 共用检查入口。按 Manager 次序核对块、Group、ψ 一一对应；由任务块和依赖重新构建期望的全局树。给每个 Group 保存生成时的输入摘要，与报告比对 | 正常报告可往返。添加额外操作数、反转 CHOP、错配 ψ、改描述却沿用旧动作或使用缺失 trace 时均有明确错误或待审提示。旧报告缺少元数据时显式标记，原文件保留 |
| 5. 失败恢复与回归 | 统一标明模型请求失败、工具空结果、局部表达失败、未决假设和组合失败。为 GUI 保存审核、过期提交、局部重跑、统计、断线恢复增加可重复的检查步骤。将确定性与真实计费入口明确分开 | 重复点击不重复收费，旧页面不能覆盖新结果，失败可定位到块和阶段。未调用的块不计入本轮消耗，Token 未提供时显示未知。原 41 项继续通过，新检查单独记录 |

**验收时保留三种独立判断。** 组合状态回答“是否构造出了结构完整的输出”，人工审核回答“是否认可该版本”，语义验证回答“已检查哪些执行性质”。任何一项都不能自动替代另外两项。输入摘要只能发现旧结果和输入不一致，不能证明动作已经满足自然语言目标。

#### 第二轮 · 让审核结果进入知识与记忆

先使用已有 [知识库](../nl2dltl_harness/knowledge_base/INVENTORY.md)、[场景先验与示例](../datasets/README.md) 和 [检索工具](../nl2dltl_harness/group_tools.py)，保留文件存储。当前有 1 条输入示例、4 条通用任务、6 条技能、18 条工程纠错规则和 25 条室内时长先验。正式 Few-shot、已审核记忆、实测时长均为 0 条。

1. **如恢复任务示范，先设计审核。** 给候选条目展示来源、适用条件、关联动作和公式，支持通过、驳回和撤回。Stage 3 逐条核对关系适用范围和有限迹正反例。用同一查询检查审核前未命中、批准后只在对应阶段命中、撤回后不再命中。未获人工批准时允许正式库保持为空。
2. **经验维护。** 已支持[从历史记录、审核与人工提醒提炼经验](MANAGER_INTEGRATION.md#编辑知识和提炼记忆)。后续补充相似条目检查、冲突提示和来源对照。
3. **最后完善时长。** 维护测量来源、机器人、物品、位置、距离和时间单位。复核场景 `skill_duration_s` 与数据库及模型估计的优先关系。用户明确时间始终优先，缺少适用测量时保留先验或模型估计。测试同物异地、不同步长、向上取整和未命中回退。模型响应时间不能当作技能执行时间。

#### 第三轮 · 跨模型、跨场景与研究验证

| 前置条件 | 工作 | 验收产物 |
|---|---|---|
| 运行来源与配置可追溯 | 分角色配置 Manager、Group，逐个验证 Kimi、GLM、Qwen、GPT 的工具调用、结构化返回、计量与失败提示。提供场景导入、能力预览和步长设置 | 每个实测模型保留成功或失败记录。第二个场景可检查区域、物品、机器人技能，切换时旧结果不会误用 |
| 决定恢复 P0-2、P0-3 后 | Manager 核查原文目标、约束、必要推断和可替换假设。Group 核查遗漏、冗余、物品交付与重复动作，详见[当前潜在问题](OPEN_QUESTIONS.md) | 原文到块、动作、公式的覆盖表。用 UNO 的桌子指代、过敏要求和实际送达做人工复核，不改变纯动作建模 |
| 确定下游消费方后 | 对照论文与规划器接口，确定块组合与分开传递工程依赖的边界。核对 SS、FS、混合 DAG、嵌套 CHOP、重复活动和单次连续技能绑定 | 书面接口决定、可解析样例、反例及不能完整表达的关系列表。跨块 SS 仍待确定表达方式 |
| 语义与接口稳定后 | 外部 GST、DTA、Planner 接入。再决定是否建设 Benchmark，开展 OpenGRAIL 对照、分层与知识检索消融、记忆和纠错、多模型及效率实验 | 分开报告结构有效性、任务意图覆盖、语义、可规划性、实际执行和开销。功能样例不用于推断性能提升 |

### 4. 复核入口

以下命令在仓库根目录执行。第一条运行确定性回归，第二条用已有日志重新组合并写出新文件，两者均不调用模型。第二条需替换为实际的完整运行 ID，候选结果会返回非零退出码。

```powershell
python -m pytest -q tests/test_global_composer.py tests/test_block_chop.py tests/test_manager_protocol.py tests/check_relation_semantics.py
python -m hierarchy --compose-from 'runs/<运行ID>/hierarchy.json'
```

本机本次采用 Python 3.11，需在安装了项目依赖和 pytest 的解释器中执行。真实模型测试另见 [Manager](../tests/test_manager_live.py) 和 [Group](../tests/test_structured_live.py)。

## 当前实验场景

默认使用 [intent-indoor-room](../datasets/scenes/intent-indoor-room/scene.yaml)，包含 4 个区域、3 台机器人。运行 `python -m hierarchy` 时读取该场景的默认示例。使用 `--structured` 启用知识引导的 Manager 和三阶段 Group。见[系统集成审计](MANAGER_INTEGRATION.md)。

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
    T --> D["全局规约 φ、Ψ"]
    P --> D
    D --> V["结构检查、语义验证与复核"]
    V -.-> A["外部 dLTL Planner（待接入）"]
    I -.-> E["独立端到端对照"]
    E -.-> D
```

图中各 Group Agent 表示独立的逻辑调用，可共享同一模型和实现。并行翻译只影响生成过程，不能据此推断机器人必须并行执行。

## 当前依据和模块边界

| 状态 | 依据及边界 |
| --- | --- |
| 已实现 | [单次调用与 Agentic 模式](../nl2dltl_harness/docs/ARCHITECTURE.md)均输出完整 JSON。已有局部语法解析、引用检查、动作时长一致性检查和实验日志。 |
| 已实现的分层入口 | [Manager 与 Group](../hierarchy/pipeline.py)生成 Task Blocks、保留依赖 ID、并发翻译并按块汇总。成功结果含局部 dLTL、Local Tree、命题含义、时长依据和调用记录。 |
| 设计已确定 | Manager 处理跨块意图，每块交给一次逻辑上的 Local Translation Agent 调用。局部转换复用 Harness。完整规约保留局部公式和全局组合。 |
| 已实现的结构化路径 | 逐块局部输出、全局唯一命题映射、跨块 FS 和 SS、证据及复核反馈。 |
| 已实现的全局组合 | [Composer](../hierarchy/composer.py) 保留每块完整 ψ 及其内部 CHOP，构建全局树，按跨块 FS 和 SS 生成全区间约束。 |
| 计划中 | 独立意图验证和 Planner 接口。 |
| 论文已核对 | [语义规范](NL2dLTL_MANUAL.md)覆盖区间、Until、Chop、重复及 GST 和 DTA。已有独立小迹求值。任务映射及规划器接口见[开放问题](OPEN_QUESTIONS.md)。 |

### Manager 与任务边界

两条路径共享 [TaskBlock / parse_task_blocks](../hierarchy/task_blocks.py)。结构化 Manager 在生成前加载分块知识，输出带依据的有向边和未决项。只有 FS 投影到 `depends_on`。结构检查无法证明原始约束已全部覆盖。

结构化入口采用方案 A。每个 Task Block 由一个独立的 Group Agent 翻译，一个 Group 只负责该块。默认允许所有 Group 同时运行，跨块 FS、SS 作为上下文交给 Group，并由 Composer 组合。详见[分组与界面约定](MANAGER_INTEGRATION.md#分组与界面约定)。

以下为未启用 `--structured` 的基线路径。

[原 OpenGRAIL 前端](history/manager_benchmark.md)按组并发，组内逐块输出 AtomicSubtask。当前系统按块分配 Group。五份[翻译提示词](../prompts/README.md)集中在项目根目录。CLI 基线使用单独的输出段，二次分组与旧子任务模板已移除。

Manager 校验区域、块标识和依赖环。每个 Group 收到原始任务、当前块和场景，使用独立会话。每块局部公式用 `psi_1` 命名，由 `block_id` 区分。内部使用 `global_formula = psi_1` 兼容完整规约校验。汇总时按 Manager 顺序写入 `local_results`，将块级依赖单独写入 `global_dependencies`。异常块保留失败状态。

### Local Translation Agent 与知识获取

一个 Task Block 对应一个可独立描述的目标和一条块级局部公式。取放、制备和送达等内部步骤保留在同一块，每次技能调用仍对应一个原子动作。Group 可以在该块唯一的 ψ 内部使用 CHOP 和 AND，Local Tree 记录整条块公式。只有约束整个目标的关系才作为跨块依赖。无法在保留原偏序的前提下组合时，Group 交回审核，不自行拆块。详见[块内转换](../nl2dltl_harness/docs/DEPENDENCIES.md)。

以下描述独立 Agentic 基线。每次调用由 Harness 显式注入 [Skill](../nl2dltl_harness/skills/nl2dltl/SKILL.md)、[Core Manual](../nl2dltl_harness/knowledge_base/core/CORE_MANUAL.md) 和工具定义。云端 LLM 自主决定何时读取 Extended Manual、查询 Duration Knowledge 或已审核的 Persistent Memory，以及何时检查草稿。各块隔离会话并记录来源。共享[知识库](../nl2dltl_harness/knowledge_base/README.md)使用 Markdown、JSON 和 JSONL。

**时长约定。** 区分用户明确要求、实测值和模型估计。当前 Agent 模式采用每秒一步的实验约定，只将已标注的正整数执行时长直接用于对应的执行命题。技能成本只作参考，缺值不补 1。估计值属于建模假设，不能自动升级为用户要求，也不能推出结果状态的保持时间。局部接口已保留来源、单位、假设和未决项，让全局构建与评测能区分硬约束和估计。

结构化 Group 的 Stage 1 细化动作并可查询环境、技能、任务与正式示例。Stage 2 按动作检索时长来源并计算向上取整的步数。Stage 3 构造完整 ψ，可按需检索手册、规则、正式示例和已启用的审核记忆。具体工具范围见 [GroupTools](../nl2dltl_harness/group_tools.py)。

### 全局公式构建

输入是按块标识关联的局部公式和带依据的跨块关系。LLM 交付公式，GST 和 DTA 由外部确定性工具构造。汇总时检查缺块、重复标识、命题名称冲突与未解析关系。关系不明确时保留原文并提交复核，禁止把任意 `depends_on` 直接映射为 CHOP。

对可串并分解的 FS 偏序，组合器使用 AND 和 CHOP 构建块间结构。每条跨块 FS、SS 均附加完整任务区间上的命名约束，直接检查动作活动时刻。不可串并分解时保留各块内部结构，跨块顺序完全由命名约束表达。详见[语义、适用条件和反例](../nl2dltl_harness/docs/DEPENDENCIES.md)。

## 实施顺序与验收

| 阶段 | 工作及进入下一阶段的依据 |
| --- | --- |
| 1 · Local NL2dLTL Harness | 对照[工具合同](../nl2dltl_harness/docs/TOOL_SPECIFICATION.md)验证真实调用。手工提供单块输入，核对原文覆盖、局部语法、执行时长来源、工具轨迹、Token 和延迟。记录失败及无法局部表达的情况。保留独立入口。 |
| 2 · Manager Global Task Understanding | 复用 Task Blocks，比较分块粒度。确定块与关系的接口，让每条原始要求可以追溯到块内公式或跨块关系。 |
| 3 · Hierarchical NL2dLTL Integration | 并发调用局部翻译，按块 ID 收集结果。仅对已确认语义的关系构建 Global Tree 和完整规约。失败或缺块时保留部分结果并明确标记。 |
| 4 · Verification and Evaluation | 扩展有限迹核验，完成独立意图评估和人工审核数据集。评估局部、全局和完整任务，比较端到端与分层误差。 |
| 5 · dLTL Planning Integration | 确定 Planner 输入协议，将完整规约直接交给 Planner，分别检查可满足性与多机器人规划可行性，再开展执行实验。 |

### 历史基线 API 记录

用独立 `agentic` 入口要求把一个复合块写成单个 `psi_1`。任务要求门最终连续打开至少 3 步，灯最终连续亮至少 2 步，两个窗口无需重叠。DeepSeek V4 Flash 返回：

```text
psi_1 = ((True U <door_open,3>) AND (True U <light_on,2>))
phi   = psi_1
```

独立仓库复测记录 `c43b72bcb8b54fbb9800fb85560de25e` 使用 4 次 API 请求和 5 次工具调用。

分层复测使用 `datasets/scenes/intent-indoor-room/scene.yaml` 和 `--workers 2`。指令明确要求把清洁厨房台面与客厅茶几分成两块，先完成前者。记录 `0c3e14c265404e22a866f053d429e34b` 中两个 Group 的运行窗口重叠。此例验证指定分块后的处理流程，自主选择分块粒度仍待评估。

| 块 | 前置块 | 局部公式 | Group API 请求 | 工具调用 |
| --- | --- | --- | --- | --- |
| B1 | 无 | `<cleaning_kitchen_counter,5>` | 4 | 5 |
| B2 | B1 | `<clean_living_room_coffee_table,12>` | 6 | 9 |

两次复测均通过结构检查，语义待独立验证。运行记录保存在本地忽略目录。早期方案见[Phase 1 实施计划](../nl2dltl_harness/docs/IMPLEMENTATION_PLAN.md)，后续顺序以本文[未来开发方案](#未来开发方案)为准。

## 实验设计与范围

分别控制两个维度。任务理解结构比较端到端和分层。知识使用方式比较 Vanilla LLM、Static Harness、Agentic Harness、Agentic Harness + Memory。固定输入、模型、生成参数、知识快照和评审规则。分别报告结构有效率、语义正确性、任务完整性、时长误差、全局关系准确率、Token、延迟、API 和工具调用次数。接入 Planner 后补充规划可行性。当前不建立完整基准。

原 OpenGRAIL 模块保存在历史仓库，主流程不引入 LAP/LAG、River、原 Grouping、DAG Task Graph、MILP、机器人分配或 ROS 执行。无需本地 7B 模型、微调、独立特征分类器、LTL 中间模型、强制关键词预处理、知识图谱或向量数据库。
