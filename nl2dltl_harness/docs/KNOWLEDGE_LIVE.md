# Structured Group 知识检索验证

2026-12-18，使用本地 DeepSeek Flash 配置和四区域场景。见 [知识清单、来源和待研究关系](../../datasets/README.md)。沿用三阶段 Group、原 Parser 与手册。没有调用规划器。

## 复现

在仓库根目录运行以下命令，会调用计费 API。缺少本机 Flash 配置时用例跳过。默认输出在 Git 忽略的 runs/live/。配置只从本地加载，检查日志未发现配置中的密钥或端点原值。

```powershell
python -m pytest -q -s tests/test_structured_live.py --tb=short
```

共四种任务。显式时长通过 Manager 分解，其他三种直接传入 TaskBlock 以保留块内关系。首轮真实请求四项通过，但工具日志显示 clean shelf 仅凭 clean 命中桌面和沙发，英文查询也漏掉第 12 节。增加 T19、限制泛动词匹配并提供手册精确节选入口后，完整重跑 **4 passed in 34.19s**。收紧 T18 的关系说明后又重跑两项涉及双动作的测试，**2 passed in 20.80s**。没有 Mock。

## 完整重跑

下表为 Group 调用，工具数含程序查询时长，修正规则随校验反馈提供，不另计为模型工具调用。第一行另有 Manager 一次，输入 1566、输出 136 Token。所有日志路径相对 runs/live/，文件名后加 .json。

| 任务 | 模型 / 工具次数 | 输入 / 输出 Token | Group 秒 | 结果 |
|---|---|---|---|---|
| 清洁沙发 3.2 秒，步长 0.5 秒 | 4 / 2 | 4933 / 167 | 4.59 | `(True U <p1,7>)` |
| 清洁厨房置物架，故障恢复 | 14 / 13 | 17740 / 743 | 14.81 | `(True U <p1,30>)` |
| 完成沙发清洁才能开始拖地 | 4 / 5 | 5913 / 288 | 4.93 | needs_review，无公式 |
| 沙发和地面均需清洁，顺序任意 | 6 / 9 | 11847 / 509 | 7.35 | `((True U <p1,30>) AND (True U <p2,45>))` |

1. f8fc66e6c53c4f0fa1ad9dd517d21f79/a26f2b84576e46aab00a76cdbdfc1244。模型查询 query_skill(clean) 和 search_tasks(clean sofa)，返回 S-clean、T05。程序识别原文 3.2 seconds，跳过该动作的数据库查询，未采用 D01 的 30 秒。仅一个动作。
2. fd8427a131c04a01be315ef1ed45c578。模型两次查 clean shelf 均命中 T19，查 clean 命中 S-clean。三次阶段二程序查询 kitchen_shelf 均空，反馈 C14，模型每次又查询 lookup_duration 和 query_skill_duration，结果均空，最终为 llm_estimation 30 秒。测试在真实模型输出后分别注入时长错误、动作遗漏和多余右括号。反馈依次命中 C2、C7、C10，阶段序列 1→2→3→2→3→1→2→3→3。最终只保留一个 clean。注入验证恢复能力，不能将这些故障统计为模型自然错误。
3. 98d9d5b335a3410c9330586eeceba0e3。search_tasks 和 query_skill 命中 T18、S-clean、S-mop。程序按区域和对象命中 D01、D08。第三阶段保留 finish_before_start，校验反馈 C13，未输出错误近似式。
4. a6eb902808b94da48af3b21b868384d3。第一阶段获取 T18 和上述两个技能。程序命中 D01、D08，分别为 30 和 45 秒。模型主动调用 read_manual(independent_witnesses)，获得规范第 12 节原论文 ψ₁ 示例，随后检索 until 和 syntax。search_examples 返回空数组。两项必要动作各出现一次，无其他动作。

## 补充复测及限制

- 3f525e1eb2034e2d8f634b4a248c96ab 的严格先后用例命中修订后的 T18 和 C13，仍无公式。Group 模型 / 工具为 10 / 17，输入 / 输出 37345 / 826 Token。出现多次相近的 search_knowledge 和空 search_examples 查询。后续可研究按同一关系合并查询和空结果缓存。当前依靠原预算限制。
- 7df50730fdf9476aae497136c81bbc70 的独立清洁用例调用 query_environment 和两次 query_skill，未主动查任务模板，手册命中论文示例。Group 模型 / 工具为 6 / 9，输入 / 输出 11838 / 492 Token，输出与完整重跑相同。
- 程序只在需要时查询相应文件，实际返回项含来源、条目 ID 和内容，文件型资源另带 SHA-256。工具对话在 attempts.messages，程序时间查询在 attempts.lookups，空值回退规则在 input.fallback_rules，校验建议在 validation.rules。每轮只传递有效阶段结果和反馈。
- 候选库不参与检索。人工正式示例为零，已验证空结果和论文示例访问，尚不能验证正式任务样例的非空命中。实测记录也为零，未验证真实测量和参考估计的竞争选择。需要审核任务、技能、估计、修正规则及候选示例后再作研究结论。少量输入和重复复测不能证明模型准确率或效率变化。
