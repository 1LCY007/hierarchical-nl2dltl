# dLTL Manager 与 Group 系统集成审计

**结构化入口已接入确定性全局组合。** 当前一个块对应一个完整 ψ。下文的 21 动作室内任务与[旧版演示](demo.html)中的 19 动作任务是历史记录，原始输出保留当时的编号。详见 [FS、SS 与全局组合推导](../nl2dltl_harness/docs/DEPENDENCIES.md)。

## 输入和输出

```text
用户指令 + 场景 YAML
  → Manager    按目标分块，提取跨块关系、原文依据和未决问题
  → 每块 Group  动作和块内关系 → 时长与步数 → 一条局部公式及其语法树
  → 确定性组合器  每块一个 ψ、完整任务区间上的约束、全局语法树与审核状态
  → hierarchy.json + 各 Group 的独立 JSON 日志
```

- **输入**为自然语言任务和[场景文件](../datasets/scenes/intent-indoor-room/scene.yaml)。当前默认任务来自[独立示例文件](../datasets/scenes/intent-indoor-room/examples.jsonl)，命令行指令可覆盖它。场景提供区域、物品、初态、设施交互和机器人技能。Manager 还会收到由场景导出的可放置设施与区域映射。知识库由程序和工具读取，API 配置只用于调用模型。默认每步 1 秒，可用 `--step-seconds` 修改。
- **终端**打印 status 和 record。record 指向汇总文件，`local_complete` 表示所有块交付公式且未触发已知复核项。遇到 `needs_review` 仍可检查已完成的块。
- **汇总文件**中 `task_blocks` 是目标，`global_dependencies` 是带证据的跨块边，`unresolved` 是未决项。逐块查看 `local_results` 下的 atoms、relations、duration_assumptions、formula、local_tree、metrics 和 trace。trace 是同目录下的日志文件名。失败块可查看 review_request。
- **系统边界**为分层 dLTL 规约生成。机器人分配、规划轨迹、执行时间表和真实区间验证由外部系统负责。API 耗时与动作预计执行时间是两种不同的数据。

## 分组与界面约定

采用方案 A。Manager 提交 N 个 Task Block，对应 N 个独立的 Group Agent。每个 Group 只翻译一个块，独立维护三阶段上下文、知识查询、重试和日志。完成的块提供一条局部公式。汇总按 Manager 顺序保留结果，失败块也保留身份。无需额外分组或分配模型。

- `local_results[i].group_id` 按本次运行的 Manager 顺序取 G1、G2 等，与 `block_id`、`trace` 一起定位。它标识逻辑调用，线程复用和机器人数量均不影响归属。
- 结构化入口默认提交所有块并允许 N 个 Group 同时翻译。显式 `--workers K` 只限制同时运行的数量。报告中 `workers` 是本次可用的并发槽位数，实际开始时刻仍受调度与服务限流影响。FS 和 SS 约束机器人动作。它们不会阻塞 Group 翻译。
- GUI 先初始化场景并接收任务，随后显示 Manager 的全局依赖图。每个任务块显示一张 Group 卡片，包含任务描述和对应的局部 dLTL。动作明细默认折叠。全部 Group 返回后，在下方显示全局公式和可展开的 Ψ。若有失败，展示对应 Group 与组合状态，保留其他成功结果。

## 实时审核与运行统计

在仓库根目录运行 `bun run dev`，打开 [本地 GUI](http://127.0.0.1:5173/)。初始化后提交任务。每次生成都会调用所选模型。每个 Group 的三阶段指示随服务器事件刷新，短阶段可能在两次刷新间完成。

- 右侧「运行统计与检索」列出本轮耗时、调用量、输入输出 Token、阶段耗时及重试。展开 Manager 知识和各 Group 工具条目可查看实际参数、返回内容及来源。Manager 直接加载的专用知识单列，Group 程序查询时长计入工具调用。并发耗时不应直接相加。
- 「人工审核」可选择整体任务或单块，可选填 1–5 分评价，选择待确认、通过、需修改或不通过。整体审核逐条记录对未决项的判断。保存审核不会调用模型。每次保存追加到原运行目录的 `reviews.jsonl`。单独保存时，评分与备注仅在本地留档，机器审核状态、原始报告及记忆库保持原样。
- 「保存并重跑全部」把修改后的完整指令交给 Manager。将已确认条件明确写入指令，评分和意见不发给模型。「保存并重跑某块」只修改块描述，重新运行该 Group 的三阶段和全局组合。其他块从原运行复用，计数不重复累加。涉及分块、共享对象、依赖或用户指定时间的变化，选择整体重跑。
- 每次生成写入新目录。查看 `gui.json` 的 `parent_record`、`review_id` 可追溯审核来源，`reused_from` 指向复用块的原报告。首页可以继续审核最近一次已完成的 GUI 运行。快照、任务和审核意见保存在本机，请勿在输入文本中填写密钥。

### 编辑知识和提炼记忆

**从整项或单块审核生成记忆**

1. 在「人工审核」填写意见和修订建议。选择「保存并预览记忆材料」。若同一范围最新的审核内容完全一致，直接沿用原记录。
2. 核对并按需删减意见和材料。整体审核含分块、依赖与未决项判断，单块审核含该块的动作、关系、时长及公式。两种范围都包含任务、评分、判断和有变化的修订文本。此时尚未调用模型。
3. 点击「交给 Agent 生成记忆草稿」后，系统把预览的材料交给当前 Group 模型，调用一次可能产生费用。模型从反馈中提炼一条英文经验。材料不足时可补充具体做法再试。任务和公式不变。
4. 在「审核记忆草稿」核对原审核，编辑适用阶段、关键词、条件、建议和例外。可保存后稍后继续。填写审核人，点击「审核通过并发布」后该场景的对应阶段才可检索。
5. 从原审核再次打开会直接显示关联的草稿或已发布记忆，不会再次调用模型。关联用的运行路径、审核时间和目标保存在本地的 `review_ref`，不会随结构化检索发给模型。

**其他材料入口**

打开右上角「记忆库」。选择「手动新增」可直接写经验，选择「历史任务 / 人工提醒 → 总结」可粘贴提醒，或按日期和任务摘要选择以前的运行。支持追加原指令、分块与依赖、单块动作与时长、全局公式和单条审核。知识条目也可作为材料。点击「发送并保存为草稿」才会把提醒和预览的材料发给 Group 模型。单纯保存审核、编辑资料和发布均不调用模型。

1. 核对适用阶段、关键词、适用条件、建议与例外。关键词建议包含场景中准确的物品和技能名称。模型给出的时长和规则仍需人工核对。
2. 草稿存放在本机 `datasets/scenes/<scene_id>/memory/drafts.jsonl`，关闭窗口后可继续编辑。填写审核人并明确发布后才进入 `datasets/scenes/<scene_id>/memory/approved_cases.jsonl`。保存修订草稿会保留旧版的检索资格，发布修订会替换旧版，撤回后后续任务不再检索。同 ID 以正式记录为准。
3. 选择「试查已发布记忆」，填写阶段和关键词即可在本地检查命中结果。试查与正式检索共用匹配逻辑，无需调用模型。未生成公式的历史任务仍可选取失败原因、已提取的动作和依赖作为参考材料。
4. 勾选「下次翻译允许 Manager 和 Group 检索已审核记忆」。默认关闭，刷新页面需重新勾选。Manager 按指令检索分块经验，Group 各阶段可以按需检索本阶段的已发布内容。未标阶段的旧经验沿用阶段 3。可在「运行统计与检索」查看检索次数和返回的记忆标题。命中只表示模型获得了参考材料。
5. 「知识库」管理通用规则、任务、技能和纠错。「场景与示例」按 [scene_id](../datasets/README.md) 隔离场景描述、先验、参考时长和示例。在「场景时长」选择技能和物品，填写参考秒数并保存。下一次翻译或重跑该块时阶段 2 自动读取。原文件自动备份到 `runs/library-backups/`。翻译期间暂缓写入，多个窗口之间通过版本校验防止覆盖。

### 任务图与全局公式

Manager 在 `global_dependencies` 里记录两个块之间的关系、原话和理由。图上的箭头用于追溯，不能生成额外的命题、局部公式或全局操作数。每块对应一个 ψ，块内可以使用 CHOP。

例如 B1 清洁沙发，B2 拖地，前者完成后才能开始后者。全局公式为 `(psi_1 CHOP psi_2)`。若 B3 可以独立进行，公式为 `((psi_1 CHOP psi_2) AND psi_3)`。CHOP 划分满足区间，执行时仍需规划器确保每个完整动作落在所属区间。跨块 SS 和不适合串并分解的 FS 保留在依赖图中，等待审核。

点击箭头查看原文，点击全局 CHOP 定位对应 FS，展开 Ψ 后点击命题查看动作。GUI 打开旧版记录时，在内存中使用原始分块和依赖重新组合，不回写旧日志。

## 全局输出与回放

`--structured` 自动写入 hierarchy.json 的 composition 字段。顶层 status 保留局部阶段的兼容约定。消费规约时检查 composition.status。CLI 只在成功时返回 0。

| composition.status | 输出与使用条件 |
|---|---|
| composed | 从 `specification.complete_specification` 读取 phi 与 Psi。完整 specification 可用原结构校验器 validate 检查 |
| needs_review | 先查看 review_reasons。依赖无法完整表达时只保留 local_fragments 和 global_dependencies。其他未决项可有 candidate 供审查 |
| blocked | 没有可交付公式。查看 code、detail 和各块的 review_request，修复输入后重新组合 |

正式规约与候选仅含 `phi` 与 `Psi`。前者只引用 Ψ 中的块名，后者保存每个块的完整公式。block_map 记录块对应的 ψ 名及动作 ID。action_bindings 记录技能参数。duration_assumptions.by_block 保留每个动作的估时来源和步数。global_tree 为二叉语法树。validation.valid 仅表示结构通过，semantic_verified 始终保留为 false。

已有结构化日志可单独重组。以下命令不读取 API 配置，不调用模型，不覆盖输入。在新的运行目录写出独立 composition.json，内容与流水线的 composition 字段相同。

```powershell
python -m hierarchy --compose-from runs/integration/82a1338f17344853a91057accbc434da/hierarchy.json --output-dir runs/composed
```

### 当前规则复查

用下表旧记录重新组合后，独立任务使用 AND，FS 为 `(psi_1 CHOP psi_2)`，跨块 SS 进入待审，室内任务保留五条 ψ 和一条 FS，候选为 `((((psi_1 CHOP psi_2) AND psi_3) AND psi_4) AND psi_5)`。此次仅重新组合，未调模型。

### 旧版全局组合实测（历史数据）

DeepSeek Flash 生成 Manager 与 Group 结果。组合过程不增加模型或工具调用。数据来自各自的完整运行，耗时包含并发等待。

| 任务 | 组合状态 | API / 工具 | 输入 / 输出 Token | 端到端秒 | 组合毫秒 | 本机日志 |
|---|---|---:|---:|---:|---:|---|
| 独立 | composed | 10 / 9 | 16950 / 530 | 13.31 | 0.63 | [d1e3617a](../runs/integration/d1e3617a157a4879981cb852da5b5949/hierarchy.json) |
| FS | composed | 11 / 10 | 19516 / 703 | 10.09 | 0.54 | [61650c9c](../runs/integration/61650c9c8c244cae84d0236fffecd877/hierarchy.json) |
| SS | composed | 10 / 9 | 18220 / 607 | 10.00 | 0.77 | [82a1338f](../runs/integration/82a1338f17344853a91057accbc434da/hierarchy.json) |
| 室内完整指令 | needs_review | 26 / 50 | 66696 / 3857 | 24.15 | 3.17 | [54162e4e](../runs/global/54162e4ec4cf4c30a778df55106adeee/hierarchy.json) |

室内任务保留 B1 收拾客厅 → B2 布置 UNO 的 FS。五块分别有 5、2、6、2、6 次技能调用。候选 Ψ 含 20 个块内片段和 1 条跨块约束。仍需确认共用茶几、Bob 食品适用性和咖啡供应。另有 B3 语义风险，模型把盘子和苹果派分别放到厨房台面，再取盘子送至茶几。动作日志无法证明派随盘送达。该问题由人工阅读日志发现，未计入 Manager 的三项未决要求。

对上述四次运行及原 19 动作记录重新组合。按依赖拓扑序拼接各动作的最小连续窗口，长度分别为 66、66、66、167 和 163 步，五条正例均满足。保持块内动作顺序并倒置块次序时仅独立用例通过。截去末步后五条均被拒绝。轨迹由程序构造，用于检查公式，不代表机器人真实运行。少量记录不支持效果或效率结论。

## 局部翻译历史实测（GUI 的 19 动作案例）

[本机汇总](../runs/block_chop/7522bb4c42374b9ab85a840c78e94635/hierarchy.json) 使用 DeepSeek Flash，四个并发槽位。Manager 先读取 core、delivery、cleanup 和 phase，用时 4.40 秒。总计 25 次 API、48 次工具，输入 62,211、输出 3,634 Token，实际端到端 19.00 秒。含 Manager 的一次模型调用。时长记录全部来自 prior_estimation。以下只报告这一轮的结果。

```mermaid
flowchart LR
    B1["B1 收拾客厅"] -->|FS| B2["B2 布置 UNO"]
    B3["B3 Alice 的苹果派"]
    B4["B4 Bob 的密封食品"]
    B5["B5 Carl 的咖啡"]
```

原文 “clean up the living room, then get the table ready” 产生 B1 → B2。B1 与 B2 的 Group 都收到该边。B2 只保留取牌和放牌。B1 内取书完成后可以放书、擦桌，这两者之间没有再加 FS。B3 至 B5 没有记录整块顺序。若桌面清洁只约束最终放置，还需要设计跨块动作级约束，不能据此要求所有备餐都等客厅清洁完成。

| 块 | 动作数 | 块内 FS | Stage 1 / 2 / 3 秒 | API / 工具 |
|---|---:|---:|---|---|
| B1 | 5 | 2 | 3.98 / 1.74 / 3.10 | 5 / 12 |
| B2 | 2 | 1 | 3.64 / 1.83 / 3.00 | 5 / 7 |
| B3 | 4 | 2 | 4.27 / 1.91 / 1.36 | 4 / 9 |
| B4 | 2 | 1 | 3.69 / 1.83 / 2.75 | 5 / 7 |
| B5 | 6 | 5 | 4.17 / 1.66 / 1.19 | 5 / 13 |

每块的实际局部公式如下。内部的 CHOP 只在对应块的区间内切分。

```text
B1  ((((True U <g1_p1,3>) CHOP ((True U <g1_p2,4>) AND (True U <g1_p3,18>))) AND (True U <g1_p4,30>)) AND (True U <g1_p5,45>))
B2  ((True U <g2_p1,4>) CHOP (True U <g2_p2,4>))
B3  (((True U <g3_p1,4>) CHOP (True U <g3_p2,5>)) AND ((True U <g3_p3,6>) CHOP (True U <g3_p4,6>)))
B4  ((True U <g4_p1,3>) CHOP (True U <g4_p2,3>))
B5  ((((((True U <g5_p1,4>) CHOP (True U <g5_p2,4>)) AND (True U <g5_p3,2>)) CHOP (True U <g5_p4,9>)) CHOP (True U <g5_p5,4>)) CHOP (True U <g5_p6,5>))
```

**审核项。** Manager 将客厅茶几作为共同目的地，将密封罐分配给 Bob，并假设咖啡机能供给咖啡。仍需确认这些假设及过敏相关的隔离条件。另有一项语义差距，B3 的公式只要求盘子和派都送到茶几，无法证明派放在盘子上。未发现重复动作标记。所有公式均通过结构检查，未验证实际执行。

前几轮调试日志保留在 `runs/block_chop`。fc1d 开头的运行有终点偏差和咖啡块轮次耗尽，ab32 的运行重复分配了盘子，b523 的运行遗漏茶几指代。随后补充了目标设施、库存和初态信息。以上问题仍需复核，不能由一次运行推断准确率。

### 回放核对

15 项确定性测试通过。另将演示中的四份摘要与本机原始日志逐项比对，检查公式、边、命题、时长和调用统计，并确认每个 Group 的 global_context 只包含与该块相连的全局边。对室内任务的五条公式，按依赖拓扑序为每个动作构造长度恰好等于估计步数的连续窗口。五条正例均满足，截去末步或将整条轨迹倒序均不满足。这些是有限迹检查，不能证明自然语言等价或规划可行。

在 Chrome 中检查四个示例的切换、咖啡块的六个动作、文件导入和错误恢复。示意时间线中 A 的区间为 [2,7)，B 在 1 秒开始时两条约束都不满足，在 2 或 4 秒开始时只满足 SS，在 7 或 8 秒开始时两者都满足。

### 简例与演示

演示页仅含四次真实运行的展示字段，可导入本地结构化 `hierarchy.json`。无需服务器和 API 密钥。选择 FS、SS 或独立，对比相同的两个动作如何改变全局边。拖动时间线可改变示意起点，不会修改日志。再选室内任务并点 B2 或 B5，查看取放与多步制备如何分别进入一条局部公式。

| 简例 | 全局边 | API / 工具 | 输入 / 输出 Token | 秒 | runs/integration 下的日志 |
|---|---|---|---|---|---|
| Independent | 无 | 10 / 9 | 16987 / 585 | 13.20 | 57e7e4fd4b6e464b85966d7ac0dd47de |
| FS | finish_to_start | 9 / 7 | 14869 / 530 | 8.17 | 68f09111e28349c0849b59f9fe64e581 |
| SS | start_to_start | 10 / 7 | 16920 / 568 | 7.22 | 843e53ad5034412c903554a53a564392 |

三个 Manager 简例均通过。另有两项真实单块测试通过，纯 FS 和混合 FS/SS 日志分别为 `runs/live/e8e153f42cf4410eaf96a0572bc7e292.json`、`runs/live/379f056027df41f3a3df21695fc7393f.json`。

## 接口及边界

- 基线使用 [Manager](../prompts/manager/system.yaml) 的通用指令和 baseline 输出段。depends_on 要求前驱完成。[解析器](../hierarchy/task_blocks.py) 校验引用，manager 检查环，translate 汇总为按块索引的字典。两个入口都通过线程池按块翻译。[调用说明](../prompts/README.md) 列出各阶段的数据来源和条件段。
- `--structured` 使用 [Manager 提示](../prompts/manager/system.yaml)、[单一专用知识文件](../nl2dltl_harness/knowledge_base/manager.yaml) 和 [分块校验](../hierarchy/structured_manager.py)。必读 core。按 scene_id 读取与 Group 阶段 1 共享的场景常识。输入预设只用于填写任务，不注入示范答案。传入原始任务、区域、初态、放置设施映射和技能集合，不传场景 intent_truth。Manager 采用一次生成，格式或分块检查失败最多纠正一次。顺序词本身不触发拆块。
- Manager 输出 task_blocks、global_dependencies、unresolved 三个数组。每条边含 predecessor、successor、type、evidence、basis、reason。evidence 必须是原文连续片段，basis 为 explicit 或 inferred。程序核对证据存在性、端点、重复边和环，语义归因仍需审查。独立块无需列边。模糊、超范围或无法满足的约束保留原文和原因，阻止总状态成为 local_complete。不能只看空边表来判断独立。
- 只有 finish_to_start 投影到 TaskBlock.depends_on。start_to_start 允许起点相同或后继更晚，不能假设前驱产物已经可用。[分层入口](../hierarchy/pipeline.py) 给每个 Group 传入原指令、当前块、其他块范围和相关边 global_context。翻译并发不代表实际执行并发。
- 只有单条通过局部 AST 检查的公式才导出。按 Manager 序号 i 分配 psi_i 和 g{i}_ 前缀，统一替换公式、动作、时长、关系引用并重新解析。原始 ID 通过 id_map 回溯。唯一性只在当前任务内保证。Group 在块内组合 CHOP 和 AND，只有无法保留原偏序或其他检查失败时才请求审核。其他异常通过状态、错误原因和 trace 定位。
- `local_complete` 仅代表本次局部输出齐全且未触发已知复核条件。原执行假设仍为一技能调用对应一连续执行命题，步长默认 1 秒。估计秒数按配置向上取整为最小保持步数。执行正确性、自然语言等价性与全局可组合性均未由语法检查证明。

## 历史验证（下文至后续全局组合问题之前为旧版细粒度分块记录）

使用同一组本机 Flash 配置，Manager 和 Group 的模型均为 deepseek-flash，temperature 0。工作区日志根目录为 `runs/integration/`，各 ID 目录含 hierarchy.json 及每块的 trace。原始调用、消息、检索条目和工具结果可从 manager.messages、manager.knowledge 和 Group attempts 追溯。程序检索 Manager 核心和示例不计作模型工具调用。Group 工具计数包括程序查询时长。elapsed_seconds 从流水线入口到汇总结束，含并发等待，不含 CLI 启动与最终汇总文件写盘。

先验证两个独立目标、FS、SS，再运行完整场景。下表为收紧示例匹配后的简单任务复测。原始指令见各日志。每次均为两个块，客厅沙发清洁和厨房拖地分别得到 `(True U <g1_p1,30>)` 和 `(True U <g2_p1,36>)`。SS 没有写入 depends_on，也没有被转换为 AND。

| 关系 | 检索项 | API / 工具 | 输入 / 输出 Token | 秒 | 日志目录 |
|---|---|---|---|---|---|
| Independent，无边 | core, parallel, cleanup | 10 / 8 | 15606 / 549 | 7.55 | f8a3ddaccb11454a9c40abbd49c38d49 |
| B1 FS B2 | core, phase | 10 / 8 | 16042 / 615 | 6.76 | 0fccd550d3f94c9ab6e02e3b1c873803 |
| B1 SS B2 | core, release, phase | 10 / 8 | 16248 / 626 | 7.24 | 04e64c3729c24767863ac712cb517e67 |

## 历史完整任务（旧版 15 块）

最终运行目录为 `0b3ffd74756d4cdbab710e03cc3ce9b8`。层级输出见 hierarchy.json。保留原始输出，另存 reviewed_locals.json 对照复核。Manager 读取了 core、delivery、cleanup、phase，耗时 7.34 秒，1 / 0 次 API / 工具，2529 / 2448 输入 / 输出 Token。四个并发翻译线程共用 26.52 秒端到端时间，包含 Manager。全链路合计 62 次 API、53 次工具、127842 输入和 5424 输出 Token。所有导出动作均使用参考估计，未产生实测记录。

### 实际分块与依赖图

每条箭头代表 FS，实线为模型标注 explicit，虚线为 inferred。B2 是原始输出中唯一未能交付单条局部公式的块。箭头表示原始记录，下面单独讨论可能的过度约束。

```mermaid
flowchart LR
    B1["B1 拿起茶几上的书"]
    B2["B2 书归架、擦茶几"]
    B3["B3 清沙发、拖客厅地面"]
    B4["B4 从储藏区取 UNO"]
    B5["B5 UNO 放到茶几"]
    B6["B6 取苹果派和盘子"]
    B7["B7 给 Alice 放好派和盘子"]
    B8["B8 取无苹果罐头"]
    B9["B9 给 Bob 放好罐头"]
    B10["B10 拿空杯"]
    B11["B11 放杯到水吧台面"]
    B12["B12 打开咖啡机"]
    B13["B13 倒咖啡"]
    B14["B14 拿满杯"]
    B15["B15 给 Carl 放好咖啡"]
    B1 -.-> B2
    B2 -.-> B5
    B2 -.-> B7
    B2 -.-> B9
    B2 -.-> B15
    B3 --> B5
    B3 --> B7
    B3 --> B9
    B3 --> B15
    B4 -.-> B5
    B6 -.-> B7
    B8 -.-> B9
    B10 -.-> B11
    B11 -.-> B13
    B12 -.-> B13
    B13 -.-> B14
    B14 -.-> B15
    style B2 fill:#fff1cd,stroke:#986900,color:#302000
```

### 局部输出与阶段耗时

各行时间依次为任务理解、时长估计和形式转换的累计秒数。并发时间不能相加作为墙钟耗时。末行是对同一块的独立补充运行，未并入上述 62 次调用。

| 块 | 目标 | Local Formula | API / 工具 | 输入 / 输出 Token | 阶段 1 / 2 / 3 秒 |
|---|---|---|---|---|---|
| B1 | 拿起茶几上的书 | `(True U <g1_p1,3>)` | 4 / 3 | 7658 / 164 | 2.56 / 1.29 / 1.06 |
| B2 | 书归架、擦茶几 | 内部 FS 需审核 | 4 / 5 | 9504 / 307 | 2.57 / 1.39 / 1.33 |
| B3 | 清沙发、拖客厅地面 | `((True U <g3_p1,30>) AND (True U <g3_p2,45>))` | 4 / 5 | 9022 / 268 | 2.52 / 1.30 / 1.41 |
| B4 | 从储藏区取 UNO | `(True U <g4_p1,4>)` | 4 / 3 | 7507 / 160 | 2.43 / 1.35 / 1.03 |
| B5 | UNO 放到茶几 | `(True U <g5_p1,4>)` | 4 / 3 | 8171 / 169 | 1.97 / 1.04 / 1.40 |
| B6 | 取苹果派和盘子 | `((True U <g6_p1,6>) AND (True U <g6_p2,4>))` | 4 / 4 | 8029 / 222 | 2.34 / 1.06 / 1.19 |
| B7 | 给 Alice 放好派和盘子 | `((True U <g7_p1,6>) AND (True U <g7_p2,5>))` | 5 / 6 | 12346 / 340 | 2.61 / 1.13 / 2.17 |
| B8 | 取无苹果罐头 | `(True U <g8_p1,3>)` | 4 / 3 | 7597 / 166 | 2.38 / 1.19 / 1.02 |
| B9 | 给 Bob 放好罐头 | `(True U <g9_p1,3>)` | 4 / 3 | 8199 / 178 | 2.11 / 1.23 / 0.95 |
| B10 | 拿空杯 | `(True U <g10_p1,4>)` | 4 / 3 | 7630 / 163 | 2.09 / 1.10 / 0.86 |
| B11 | 放杯到水吧台面 | `(True U <g11_p1,4>)` | 4 / 3 | 7877 / 164 | 2.60 / 1.43 / 0.94 |
| B12 | 打开咖啡机 | `(True U <g12_p1,2>)` | 4 / 3 | 7610 / 165 | 2.49 / 1.31 / 1.12 |
| B13 | 倒咖啡 | `(True U <g13_p1,9>)` | 4 / 3 | 8130 / 174 | 2.05 / 0.89 / 0.98 |
| B14 | 拿满杯 | `(True U <g14_p1,4>)` | 4 / 3 | 7846 / 163 | 2.43 / 1.86 / 0.93 |
| B15 | 给 Carl 放好咖啡 | `(True U <g15_p1,5>)` | 4 / 3 | 8187 / 173 | 2.21 / 1.08 / 1.02 |
| B2 复核 | 书归架、擦茶几 | `((True U <g2_p1,4>) AND (True U <g2_p2,18>))` | 5 / 5 | 11847 / 363 | 6.70 / 1.24 / 1.14 |

### 审核结论

1. B1 已使书离开茶几。B2 初次推断“书归架完成才能擦桌”，缺乏原文或明确物理前提。单独加强通用提示后仍出现该边，见 recheck/99f1547d3fa2425abe7d6853a5c1f98f.json（4 次 API，5 次工具，9574 / 315 Token，5.30 秒）。随后在 review 回调明确给出本次审计判断，要求两项独立，触发 incorrect_relation 和 C15，阶段顺序 1→1→2→3。模型重新生成合取，见 review/19073fb1d4424b7fae486874456e89e9.json（9.09 秒）。这是带外部反馈的结果，未经人工批准，没有自动重分块。保留原 Manager 结构。B2 也可在后续审查中重新考虑书归架是否应阻塞所有摆放。
2. B3 清洁沙发和拖地，B2 完成桌面整理。两者共同约束 B5 的 UNO 布置，符合“清理客厅，然后准备桌子”的一种解释。取 UNO 不受清洁约束。B3→B7、B9、B15 被标为 explicit，但原文没有逐项指定上餐顺序。只有在“准备桌子”涵盖三项摆放时才有这层约束，建议复核这些边的范围和归因。B2 前置的桌面可用性也依赖服务地点假设。厨房准备和水吧工作没有整条串行化。完整任务没有明确 SS。
3. B6、B7 对应 Alice 的苹果派和盘子，最终公式只保证两项放置。是否要求先摆盘、是否必须放在盘上仍待确认。B8、B9 保留给 Bob 的无苹果罐头方案。过敏原约束在原文和 unresolved 中保留，技能名称或物品 ID 无法证明饮食适用性与隔离。B10 与 B14 的动作签名相同，前者从架上取空杯，后者在 B11 放杯、B12 开机和 B13 倒咖啡之后取得满杯。保留两个不同 ID。动作签名忽略物品状态和具体来源，重复告警需结合阶段解释。
4. 总状态保留三项 Manager 未决问题。共同服务桌是否就是客厅茶几、Bob 的餐食适用性和隔离要求、满足所有人是否还需额外物品。未添加额外状态命题。复核版 15 个块的动作、时长、关系和公式 ID 对齐。每个局部公式均通过一条满足迹与一条空赋值反例，未执行全局等价验证。B2 修正后未观察到方向相反的块内依赖。

### 开发过程与调用范围

首轮完整任务 286a5d8badb5475dafce2e510fea51de 的 5 块均包含内部 FS，且遗漏拖地和开机。第二轮 3414d8c0e14641feb0943c15132858a9 有 8 块，其中 3 条公式通过，出现夹具名误作区域及服务终点偏差。第三轮 8de87d66398f451cb095bb8b2026f40b 有 17 块，16 条公式通过，甜点中转新增了块内 FS。随后采用可直接交付的食品与餐具默认直送的规则。以上为不同提示版本的排错记录，不比较模型效果。含两组三种简单关系、四轮完整任务和两次 B2 单独调用，本轮日志合计 279 次 API、292 次工具、564586 输入和 24405 输出 Token。未调用 Mock。未将日志或候选模型输出写入审核知识库。

## 后续全局组合问题

- 将动作活动的首末步与外部规划器区间绑定，并核对实际等待、移动和执行对边界的影响。
- 处理只约束某次放置的跨块条件、跨块物品身份、不可分解的块内偏序与明确的重复调用。
- 独立验证自然语言意图覆盖、GST、DTA 和多机器人规划可行性。

## 复现

第一条命令覆盖块内组合、依赖协议和有限迹回归。后两条命令会产生真实 API 费用。完整任务允许返回 needs_review，此时 CLI 返回非零并保留日志。

```powershell
python -m pytest -q tests/test_global_composer.py tests/test_block_chop.py tests/test_manager_protocol.py tests/check_relation_semantics.py
python -m pytest -q -s tests/test_manager_live.py
python -m hierarchy --structured --api-file llm_client/api_deepseek-flash_think.yaml --workers 4 --output-dir runs/block_chop "Guests will be arriving soon to play UNO. Please clean up the living room, then get the table ready. Alice and Bob are hungry. Alice wants some apple pie, but Bob is allergic to apples. Carl is sleepy and would like a cup of coffee. Make sure everyone is satisfied."
```
