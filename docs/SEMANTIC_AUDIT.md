# 论文与实现一致性审查

依据 [main.pdf](../nl2dltl_harness/main.pdf) 全文 pp.1–7，SHA-256
`06996BAE9A16293B2803C9A11754571291D76776FBF7C5176078719372041201`。
下表以独立仓库路径、修改前行号或函数定位。P 对应 Paper Definition，D 对应 Mathematical Derivation，E 对应 Engineering Convention，Q 对应 Open Question。定义和逐项正反例见[规范](NL2dLTL_MANUAL.md)。

## 语义核查

| 文件与位置 | 论文依据与判定 | 修正或后续验收 |
| --- | --- | --- |
| docs/NL2dLTL_MANUAL.md 原 §§4,6,8，context.py:13–14，tools.py:180，Core Manual:45–46 | P §1.2、§2.1.2、Remark 1 已固定端点与见证。旧版把这三点写作暂定 | 已更新手册和两个提示文本。单次提示版本升为 0.3，比较旧实验须一并记录手册快照 |
| nl2dltl_harness/skills/nl2dltl/SKILL.md:16–44，knowledge_base/core/CORE_MANUAL.md:15–25，docs/TRANSLATION_RULES.md:11–26 | P Def.1 只要求连续完整步。E 技能粒度、每秒一步和预计执行时间映射都需独立依据 | 已要求标明估计与假设，区分执行、事件、结果。避免把耗时当精确结束时间 |
| nl2dltl_harness/duration.py:28–73 action_issues | E 当前要求每行执行命题的直接窗口集合等于标注值，估计值同样强制。正则仅识别直接原子，复合条件和否定上下文需要额外判读 | **优先修正**。分别表示 execution estimate、required minimum、unit 与采用依据。用 AST 检查明确要求，保留估计为元数据。当前矛盾交人工复核 |
| duration.py:74 起 duration_issues | P Def.2 允许布尔状态单步缩写。E 一步引文检查和语言匹配是项目审核策略 | 将合法单步状态与缺失动作时长分开判定。补充中英文同义表述，避免把引文缺失判成语法错误 |
| validation.py Parser.expr、unary，RESERVED | P 式(1)属于 LTLf，式(2)(3)属于 dLTL。局部 U、全局 CHOP 分层正确。未发现 STL 实时区间、无限迹判据或原始 Next 混入 | E 状态 OR 是缩写。局部 OR、裸状态、◇、□ 和重复需先展开。当前二元链按左结合解析，要求生成显式括号。若增加缩写归一化，先验证展开前后等价 |
| validation.py validate，agent.py:101，hierarchy/pipeline.py:40–60 | P §2.1.2 需要具体迹。现有检查覆盖 JSON、引用、正整数和结构。True 在论文中恒真，项目也用它占位 | E 继续单列占位和不确定性。后续检查嵌套占位、遗漏块和跨块混入。不得据结构通过写入语义通过 |
| hierarchy/prompts/task_blocks_system.yaml §3、task_blocks_user.yaml，pipeline.py manager、translate | P §1.2、Example 3。前置关系只保存为 ID。全局 AND 共享区间，各分支切分可不同。普通顺序不足以推出 Chop | E 保留原文与关系证据。复核次序、同步、重叠和区间划分。grouping_* 与 group/*.yaml 是历史提示，当前 Group 调用 Skill |
| nl2dltl_harness/examples/library.json:1,24,46,66,90,114 | P Remark 1、Examples 1–3。六项依次覆盖原子、最终、整体否定、共享区间、连续两段、重复。parallel 标签未要求同步 | 六条均 pending。人工审核时核对首位置与最终、最小与精确时长。offline_response.json 仅供回放。批准库与记忆无自动写入 |
| hierarchy/pipeline.py:56、validation.py Parser.parse、tests/test_hierarchy_contract.py | P Def.3、7、8。local_tree 保存引用、窗口和运算符。DTA 需要宏字母、状态、转移和接受条件 | E AST 用于解释局部语法。LLM 交付局部和全局公式，外部确定性工具负责 GST、DTA 与规划。保留每次出现的独立区间 |
| nl2dltl_harness/knowledge_base/README.md、tools.py:12–18,86 | E 现有章节映射可覆盖完整规范。语义反例与人工批准的任务示例用途不同 | read_manual 的 special_cases 提供 §12 示例、宏迹与纠错规则，translation_rules 提供 §10。10 个 section 均可整段读取 |

## 独立有限迹验证

**E。** [semantics.py](../nl2dltl_harness/semantics.py) 复用现有 Parser 的显式语法。输入为非空集合序列，每个集合给出当步所有真命题。省略 atoms 时允许式内出现而全迹为假的原子。传入 atoms 可检查词汇表。区间、位置使用原迹绝对下标，默认全迹和区间首位置。非法区间抛 ValueError。布尔返回值仅描述指定迹。

```python
from nl2dltl_harness.semantics import evaluate_local, evaluate_global

trace = [{"p"}, {"p", "q"}, {"p"}]
assert evaluate_local("(<p,3> U <q,1>)", trace, (0, 3), 0)
assert not evaluate_global("(a CHOP b)", {"a": "<p,3>", "b": "<q,1>"}, trace)
```

**D。** 第一式在位置 1 有见证，左窗口使用完整区间。第二式的左段最长两步。测试另覆盖窗口恰好到末端、最后位置、否定、无见证、重编号、单步 Chop、重复引用和图 1。图 1 的 a 至 e 对应 ap₁ 至 ap₅，删除位置 8 的 ap₅ 构成反例。直接枚举切分适用于小迹，未接入生产路径。

运行 `python -m pytest tests/test_finite_semantics.py -q`。测试对照[论文规范](NL2dLTL_MANUAL.md)；完整套件还包含原有基线和层次接口检查。语法判定、具体迹真值和自然语言忠实度需要分别报告。

**Q。** 附录交叉引用、时间离散化、命题落地与全局关系的待决事项见[开放问题](OPEN_QUESTIONS.md)。
