# Open NL2dLTL research decisions

## 当前潜在问题 · Group 动作细化（P0-3，暂缓）

以下问题用于人工复核。本轮保持 Stage 1 的提示、依赖提取和审核规则不变。

| 风险 | 已有线索与下一步检查 |
|---|---|
| 动作遗漏、目标未交付 | [室内任务审计](MANAGER_INTEGRATION.md) 中曾出现盘子与苹果派分别放在厨房台面，后续只运走盘子的情况。沿物品 ID 核对每次取放和最终交付位置。 |
| 额外动作和人为顺序 | 清空桌面可能要先拿起书，但把书放回书架是否必要、是否一定要在擦桌前完成，分别查用户原文与技能前提。 |
| 跨块重复或冲突 | 前一块已移走障碍物时，复核后一块是否重复搬运。同名动作有时是重复取用，不能只凭技能名删除。 |
| 对象与技能适用性 | 逐项检查容器、支撑面、投放目标和机器人可用技能。合法的参数和公式无法单独证明现实任务可执行。 |
| 用户约束遗漏 | UNO 案例中食物标签、过敏限制和接收人分配需要分别确认。未能从场景证实的内容保留待审。 |
| 修改影响其他块 | 单块重跑保留其他块、全局边和场景，若修改改变共享物品、目标、时间或块边界，应编辑完整指令并整体重跑。 |

未来检查仍采用纯动作建模，一个动作对应一次技能调用。参考[未来开发方案](NL2DLTL_ROADMAP.md#未来开发方案)。

## Hierarchical translation

The [roadmap](NL2DLTL_ROADMAP.md) fixes the division of responsibilities.
The following choices remain open.

- How often does access to the full instruction cause a Group to duplicate
  another block's requirements? How should evaluators detect omissions and
  duplication when identical local identifiers occur across blocks?
- How should a single-block failure affect later composition? Which partial
  results can be reused when revising one block changes shared predicates?
- Which Task Block boundaries preserve temporal scope, shared objects and
  negation? When should a block be split again because its requirements
  cannot be expressed by a single local formula?
- Which original clauses and scene facts should accompany a block? How
  should the Manager distinguish precedence, interval composition, overlap,
  synchrony and resource constraints when a dependency ID alone is ambiguous?
- Def. 3 gives each reference a distinct leaf. What representation will
  preserve occurrence identity and shared atom bindings in the planner?
- Which global construction method best preserves evidence and exposes
  unsupported relations? Compare Manager output, deterministic construction
  and model assistance on adjudicated examples.
- When does an estimated execution duration warrant a hard constraint?
  How should estimates and explicit requirements be distinguished at the
  planner boundary when both have the same concrete syntax?

These questions qualify the [working manual](../nl2dltl_harness/knowledge_base/dltl/NL2dLTL_MANUAL.md) and guide
evaluation of the [baseline and Agentic Harness](../nl2dltl_harness/docs/ARCHITECTURE.md).

## Semantics and verification

**Paper Definition.** Sections 1.2 and 2.1.2 fix half-open boundaries,
complete window containment and strong Until. See the [extended rules](../nl2dltl_harness/knowledge_base/dltl/NL2dLTL_MANUAL.md).

**Open Question.** Appendix A.1.1 and Proposition 2 contain unresolved
“Prop. ??” references. Page 5 has an editorial note and A.3 has only
a heading. Confirm the intended cross-references and the planner interface
with the authors. The definitions and examples above stand on their own.

- How should candidate traces be grounded in observed robot states?
- Which trace tests, counterexamples and independent human judgments can
  establish semantic fidelity beyond the structural validator?

## Grounding and ambiguity

- How should domain evidence distinguish execution, completion and persistent
  state predicates? When does "then" require interval composition and when
  does "together" require overlap or simultaneous starts?
- Agent modes use one second per step for execution predicates. How should
  fractional measurements be represented? How sensitive are results to
  estimation errors when execution time becomes the minimum duration?
- How should we score unresolved constraints, abstentions and partial answers
  containing `True`? When should the system request clarification?

## Experiments

- Who reviews the pending illustrations and complex compositions? How should
  conflicting or stale Persistent Memory be retired and test leakage prevented?
- Which queries, multilingual tokenization and passage budgets yield useful
  evidence? How should relevance and unnecessary Tool Calling be measured?
- Can the configured live provider sustain the loop? Freeze inputs, model,
  generation settings and knowledge snapshots across modes. Which budgets
  and repeated trials give fair comparisons of semantic accuracy, structural
  validity, coverage, latency and token use?
