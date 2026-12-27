# 通用知识清单

| 文件 | 内容 | 状态 |
|---|---|---|
| [manager.yaml](dltl/manager.yaml) | Manager 通用分块和依赖规则 | 工程规则 |
| [tasks.jsonl](tasks.jsonl) | 4 条可跨场景复用的参考任务 | draft |
| [skills.jsonl](skills.jsonl) | 6 条技能参数、适用条件与别名 | draft，需由实际机器人能力过滤 |
| [corrections.jsonl](corrections.jsonl) | 18 条错误修正建议 | engineering_draft |
| [duration/duration_database.json](duration/duration_database.json) | 跨场景时长记录 | 初始为空，只在有适用依据时新增 |
| [核心手册](dltl/CORE_MANUAL.md) | Stage 3 默认加载的语法和语义节选 | 沿用项目规范 |
| [数学规范](dltl/NL2dLTL_MANUAL.md) | Stage 3 按章节检索数学定义、推导与例子 | 保留论文定义和工程约定的区分 |
| [转换规则](dltl/TRANSLATION_RULES.md) | 局部公式映射和三类依赖 | 依赖映射待人工审核 |

场景资料、独立示例及来源见[场景目录说明](../../datasets/README.md)。未匹配场景时仅使用通用资料。
