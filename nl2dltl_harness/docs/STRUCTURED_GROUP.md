# Structured Group 设计与实施计划

[Group 提示词与调用说明](../../prompts/README.md) 列出共享指令、阶段指令、条件段和实际模型输入。

## A 模块审计

原 hierarchy.pipeline.manager 已检查块引用和依赖环，保持分解逻辑和跨块依赖输出。translate_block 旧路径要求 psi_1 和全局包装。pipeline.run 单次基线与 agent.converse 多轮基线保持独立，后者只在最终 JSON 上调用 ToolBox.check，缺少阶段边界。复用 ChatAdapter.step 的 OpenAI 兼容工具协议、零 SDK 重试和 usage。复用 scene_context 的白名单、ToolBox 的版本化手册、审核样例、记忆及 action/object 时长检索。扩充前数据库为空，机器人能力分数及 skill_cost 均无秒单位。duration.action_issues 的正则和 validation.validate 的完整规约约束不适合单块局部输出。单片段用 Parser.parse('local')，整块使用 Parser.parse('block')。semantics.evaluate_block 只验证给定轨迹。原测试 60 项通过。仓库未找到 AGENTS.md。

## B 接口与实施顺序

1. group_contract.py 定义纯检查及证据选择。输入为 TaskBlock.to_dict、原指令、scene_context。阶段输出采用严格 JSON，对应提示模板。
2. structured.py 维护同一 Group 的 block、instruction、已通过的 stages、当前 stage、反馈和预算。每次重试用最新有效前缀重建消息，阶段内部保留工具对话。旧输出只留在 attempts。校验记录 valid、code、detail、rollback，未知来源进入 needs_review。回退到 k 清除所有 >=k 的产物。分阶段累计轮数及重试次数，单组限制工具和模型总调用。
3. hierarchy 加可选入口，保留原默认路径。记录每次尝试、来源快照、调用、usage 和最终结果。通过只标记形式检查 Verified，人工 Approved 才可正式检索。失败草稿为 Candidate，无自动写回。
4. 按更新后的需求仅使用真实 Flash 请求，覆盖协议、定向失效、空查询和语法修复。

依据 main.pdf §§1.2、2.1 和 Remark 1。执行动作采用 ceil(秒/步长) 作为最小连续窗口，不能推出精确结束。块内独立分支使用 AND，FS 阶段使用 CHOP，SS 在原块区间检查。跨块关系由 Manager 单独记录。详见 [依赖协议和验证](DEPENDENCIES.md)。

## C 运行与协议

在仓库根目录用 PowerShell 执行。以下两条命令都会产生 API 费用。

```powershell
python -m hierarchy --structured --api-file llm_client/api_deepseek-flash_think.yaml --step-seconds 0.5 "Clean the living room sofa for 3.2 seconds."
python -m pytest tests/test_structured_live.py -q -s
```

默认路径保留旧 Group。--api-file 从 manager 和 group 两个节点分别读取 model、base_url、api_key、timeout_s、max_tokens（上限 4096），temperature 为 0。结构化路径的 Manager 和 Group 均使用 ChatAdapter，Flash 请求关闭 thinking。无该参数则读取 NL2DLTL 环境变量。密钥文件和 runs 均由 Git 忽略。

每个块单独计数。--rounds 8 8 8 为三个阶段累计模型调用上限，省略时每阶段采用 --max-steps。--retries 2 2 2 按回退目标计数。--max-tools 20 包括确定性证据查询和模型工具调用。--max-calls 36 限制两类工具与模型调用之和，Manager 另计。最后一轮关闭工具。每次请求默认限 64000 UTF-8 字节。API 异常记录类型和 HTTP 状态并停止。未知原因或预算耗尽返回 needs_review。块内 FS 可以直接交付一条组合公式。无法组合时返回结构化审核请求，只有满足单条公式约定的结果才导出。详见[集成协议](../../docs/MANAGER_INTEGRATION.md)。

### 数据边界

* block.block_id 是局部命题命名空间。stages[0].actions 行含 proposition_id、skill、object、location，drop 和 pour 要求 target，同区多次取同一物品时用 source_fixture 区分来源，显式时间另带 duration_quote 原文。固定设施按区域和 interactions 核对，移动物品仅核对存在性。相同调用在回退后保留 ID。relations 仅保存实际依赖边，字段为 predecessor、successor、type。无先后约束返回 []。finish_to_start 和 start_to_start 表示有向约束，无法确定的约束转审核。
* stages[1].durative_propositions 每个 ID 一行，含 estimated_execution_time_s、duration_steps、source、basis。step_seconds 默认 1。依次采用原文引文、按技能、对象、区域和目标匹配的实测记录、同条件下的参考时长、场景顶层 skill_duration_s 映射、模型估计。数据库保留原始 origin、来源和版本，经验需显式给秒数。模型只提交 ID、秒数和简短依据，程序验证后补全来源和步数。η 是工程约定的最小连续步数。
* stages[2] 无 FS 时检查 local_formula 的独立 Eventually 和 SS 子式。有 FS 时检查 local_fragments 及 ss_constraints，再按 FS 偏序确定性组合并返回 local_formula 和 local_tree。所有尝试在 attempts 内按时间保存，包含输入、工具对话、验证及耗时。缺失 usage 时对应总数为 null。回退后旧数据仅留作审计，保留动作标识映射。
* 错误协议为 issue、detail。unknown_skill、unknown_object、missing_action、incorrect_relation、invalid_action、invalid_evidence 回第一阶段。missing_duration、invalid_duration 回第二阶段。invalid_syntax、invalid_operator、incorrect_translation 回第三阶段。未知错误不重试。run_structured 的 review(stage, inputs, result) 接收副本，可抛出 Issue 接入独立意图检查。
* 阶段一按需查 search_tasks、query_environment、query_skill。阶段二查 lookup_duration、query_skill_duration。阶段三预加载 Core 的语法和语义，按需查 read_manual、search_knowledge、evaluate_trace。不注入任务示范答案。有限迹只验证给定轨迹。强制检查由程序执行，模型不能跳过或自行声明通过。
* 启用 --memory 后，Manager 检索分块经验（阶段 0），Group 三阶段分别按需使用 search_memory，只返回对应阶段已发布的经验。GUI 可在记忆库试查，并在运行统计中查看实际检索记录。记忆不覆盖用户给定的时长、技能库或公式检查。

详见 [真实调用报告和已知限制](STRUCTURED_LIVE.md)。

知识扩充后的记录、审核策略及检索验证见 [清单](../../datasets/README.md) 和 [实测报告](KNOWLEDGE_LIVE.md)。
