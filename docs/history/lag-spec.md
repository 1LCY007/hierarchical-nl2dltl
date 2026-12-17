> Archived OpenGRAIL reference. Relative paths below refer to the original checkout.

# OpenGRAIL：新增 LAG 算法及 Benchmark 集成

## 1. Objective

在 OpenGRAIL 现有 Benchmark 框架下新增一种任务规划算法：

**LAG — Learning-based Adaptive Grouping**

LAG 的核心思想是使用预训练语言编码模型 MiniLM 和支持在线学习的 River 分类器，替代 SAG 中由大语言模型完成的 Task Grouping 阶段。

保留原有 Task Decomposition 和 Group Agent 的工作机制，仅修改 Task Grouping 部分，以减少大模型调用次数、分组耗时及随机性，并使系统具备从历史任务经验中持续学习的能力。

整体流程：

```text
Natural Language Instruction
            ↓
      LLM Manager
   Task Decomposition
            ↓
       Task Blocks
            ↓
    Feature Extraction
  ┌─────────┴─────────┐
 MiniLM          Structured Features
  └─────────┬─────────┘
            ↓
     River Classifier
            ↓
   Task Affinity Matrix
            ↓
     Grouping Solver
            ↓
     Groups + Confidence
            ↓
       Group Agents
            ↓
     Existing Planner
```

## 2. Existing System Inspection

首先阅读现有代码、Benchmark 配置、SAG 算法实现、Manager Prompt、Task Blocks 数据结构以及实验结果保存方式。

重点确认：

- DG、MR、SAG 的实际执行流程及算法注册方式。
- SAG 的 Task Decomposition 和 Task Grouping 接口。
- Task Blocks 当前包含的字段。
- 历史实验是否保存了完整的 Task Blocks、Groups、Subtasks 和评价结果。
- 当前 Benchmark 的计时、Token 统计及语义 IA 评估方式。

尽可能复用现有模块，不要修改或破坏已有算法及实验数据。

## 3. Task Block Representation

LAG 使用 Manager 生成的结构化 Task Blocks 作为输入。

每个 Task Block 应尽可能包含：

```json
{
  "block_id": "B1",
  "description": "Heat water for brewing tea",
  "required_areas": ["kitchen"],
  "objects": ["water", "kettle"],
  "goal": "prepare tea",
  "depends_on": []
}
```

以上为参考数据结构，优先兼容项目现有 Schema。

如果目前缺少 objects、goal 或 depends_on 等字段，可以对 LAG 使用的 Manager Prompt 进行必要扩展，但应遵循以下原则：

- 不增加额外的 LLM 调用。
- 不要求 Manager 提前完成任务分组。
- 不让 Manager 提前生成完整的原子子任务。
- 区域和物品信息应与当前环境保持一致。
- 缺失字段应进行合理处理，不得凭空生成信息。

如果修改了 Manager 的输出格式，需要额外记录其对 TD 耗时和 Token 消耗的影响。

## 4. MiniLM Semantic Encoder

使用预训练模型：

```text
sentence-transformers/all-MiniLM-L6-v2
```

依赖：

```bash
pip install sentence-transformers river
```

要求：

- 默认使用 CPU 本地推理。
- 冻结 MiniLM 全部参数，不进行微调。
- 将 Task Block description 编码为 384 维语义向量。
- 对同一批 Task Blocks 进行批量编码。
- 模型只初始化一次，避免每次任务重复加载。
- 支持本地模型缓存和离线运行。
- 记录模型初始化耗时与正常推理耗时。

MiniLM 仅负责提供预训练语义特征，不直接承担分组决策。

## 5. Pairwise Feature Extraction

对于任意两个 Task Blocks，构建一个对称的任务关联特征向量。

第一版至少考虑以下特征：

| Feature | Description |
|---|---|
| semantic_similarity | Task Block 描述的余弦相似度 |
| area_overlap | 涉及区域的重合程度 |
| object_overlap | 涉及物品的重合程度 |
| goal_similarity | 两个任务的目标关联程度 |
| dependency_relation | 是否存在直接或间接依赖 |
| workload_similarity | 可选，任务复杂度的相似程度 |

区域和物品重合程度可使用 Jaccard Similarity。

目标关联程度可以使用 MiniLM 或已有结构化目标信息计算。

不要将缺失字段直接解释为不存在关联。对于缺失信息，应采用合理的默认处理或缺失标识。

所有特征提取过程均在本地完成，不调用生成式大语言模型。

## 6. River Online Classifier

使用 River 实现轻量级任务关联分类器。

第一版优先使用：

```python
from river import linear_model

classifier = linear_model.LogisticRegression()
```

分类器的输入为两个 Task Blocks 的关联特征，输出两者属于同一个 Group 的预测概率：

```text
P(Bi, Bj belong to the same group)
```

对于 N 个 Task Blocks，计算所有不同任务对的关联概率，并构建一个 N × N 的对称 Task Affinity Matrix。

示例：

```text
      B1    B2    B3    B4
B1   1.00  0.92  0.15  0.21
B2   0.92  1.00  0.18  0.12
B3   0.15  0.18  1.00  0.89
B4   0.21  0.12  0.89  1.00
```

River 分类器应支持：

- 概率预测；
- 增量学习；
- 模型参数保存与恢复；
- 历史样本训练；
- 模型版本管理；
- 特征权重查看。

注意：River 的 Logistic Regression 没有预训练的任务分组知识，必须设计合理的冷启动机制。

## 7. Cold Start and Historical Experience

检查现有 Benchmark 中保存的历史实验记录。

如果历史记录包含 Task Blocks 与对应的 Groups，则可以构建成对分类训练样本。

标签定义：

```text
Same Group      → 1
Different Group → 0
```

优先使用经过人工校验或具有可靠质量评价的历史分组结果。

不要直接将所有 LLM 输出视为正确标签，也不要仅凭整个任务执行成功就认定分组正确。

需要注意：

- 按完整任务场景划分训练集、验证集和测试集，而不是随机划分任务对。
- 同一条指令的重复实验不能同时出现在训练集和测试集。
- 不使用当前测试任务的参考分组或评价结果提前训练分类器。
- 检查正负样本比例、场景覆盖程度和标签质量。
- 如果历史数据不足，应明确报告，不得虚构训练样本或实验结果。

如果暂时无法获得足够的可信训练数据，可以使用基于人工权重的关联评分作为冷启动基线，但必须与训练后的 LAG 明确区分。

## 8. Grouping Solver

根据 Task Affinity Matrix 生成完整的分组方案。

分类器只负责预测任务之间的关联程度，最终分组由独立的 Grouping Solver 完成。

第一版可以采用约束凝聚式聚类或贪心图合并方法，避免引入过于复杂的优化框架。

分组过程需要综合考虑：

- 组内任务关联程度；
- 组间任务关联程度；
- Group Agent 的预计任务负载；
- Group 数量；
- 跨组依赖关系；
- 下游并行分解的可行性。

硬约束：

1. 每个 Task Block 必须且只能属于一个 Group。
2. 不允许遗漏或重复分配 Task Blocks。
3. Group 数量不得超过现有 max_groups 限制。
4. max_groups 是上限，而不是必须达到的目标。
5. Group 的 required_areas 由所属 Task Blocks 的区域并集得到。
6. 保留原有必要依赖关系。
7. 如果现有系统要求 Group 之间按照 DAG 执行，必须确保分组后的依赖图无环。

不要仅根据语义相似度或区域信息进行分类。

避免出现过多只包含少量简单任务的 Group，也避免将大量任务集中到一个 Group 中。

分组阈值、负载均衡权重等参数应可通过配置文件调整，不要硬编码。

## 9. Grouping Confidence

LAG 除了输出 Groups，还应输出分组可信度相关信息。

第一版可以综合：

- 分类器的同组预测概率；
- 组内关联一致性；
- 组间区分程度；
- 分组约束检查结果；
- 候选分组方案之间的评分差距（如果能够获得）。

输出参考：

```json
{
  "groups": [
    {
      "group_id": "G1",
      "block_ids": ["B1", "B2"],
      "required_areas": ["kitchen"],
      "depends_on": []
    },
    {
      "group_id": "G2",
      "block_ids": ["B3", "B4"],
      "required_areas": ["living_room"],
      "depends_on": []
    }
  ],
  "grouping_confidence": 0.91,
  "constraints_satisfied": true,
  "fallback_required": false
}
```

以上数值仅为格式示例。

第一版 grouping_confidence 应定义为分组一致性评分，而非未经校准的实际成功概率。

预留后续置信度校准与 LLM Fallback 接口，但默认 Benchmark 实验中关闭 LLM Fallback，以独立验证 LAG 的分组能力。

## 10. Continual Learning

建立独立的 Experience Pool，用于保存系统运行过程中产生的历史经验。

建议记录：

- Original user instruction
- Task Blocks
- Pairwise features
- Predicted affinity matrix
- Generated grouping plan
- Grouping confidence
- Atomic subtasks
- Intent Accuracy
- Task matching quality
- Workload distribution
- Planning latency
- Dependency validity
- User correction or verified grouping feedback
- Model version

River 应支持利用新获得的可靠标签进行增量学习：

```python
classifier.learn_one(features, label)
```

预留两种运行模式：

### Frozen Mode

使用固定的已训练分类器进行预测，不在 Benchmark 测试过程中更新模型。

用于公平比较 LAG 与 DG、MR、SAG。

### Online Learning Mode

根据时间顺序处理新任务。

先预测，再评价，最后根据经过验证的反馈更新模型。

不得直接将 LAG 自己预测的分组结果作为正确标签进行自我训练。

对于只有整体 IA、耗时等评价指标，而没有可靠任务对标签的情况，先保存经验，暂不直接更新分类器。

后续可以研究如何通过多个候选分组及下游评价结果获得新的监督信号。

## 11. Benchmark Integration

将 LAG 注册为与 DG、MR、SAG 并列的新算法。

保持现有 Benchmark 的实验环境、任务输入、机器人能力、Group Agent 模型和下游规划器不变。

继续沿用现有评价指标，包括：

- TD
- TG
- SAR_MIN
- SAR_MAX
- Total
- Agents
- Tasks Min/Max
- Total Subtasks
- IA
- Extra Tasks
- Quality F1
- Tokens

额外记录以下 LAG 专属指标：

- MiniLM Encoding Time
- Feature Extraction Time
- River Inference Time
- Grouping Solver Time
- Grouping Confidence
- Model Initialization Time
- Online Learning Time
- Training Sample Count
- Model Version
- Constraint Violation Count
- Grouping LLM Invocation Count

TG 应包含完成一次分组所需的全部实际计算开销，而不是仅统计分类器推理时间。

如果在线学习发生在任务处理过程中，应单独记录学习成本，并说明其是否计入端到端耗时。

为了验证分组算法本身的效果，额外提供一种固定 Task Blocks 的对照实验，使 SAG 和 LAG 使用完全相同的 Task Blocks 输入。

保留所有有效运行的原始结果，不要默认使用 P20–P80 筛选，以便分析 LAG 对延迟稳定性的改善。

## 12. Implementation and Validation

按照以下优先级完成：

1. 阅读并理解现有 Benchmark 架构。
2. 新增 LAG 算法及独立配置。
3. 实现 MiniLM 本地语义编码。
4. 实现结构化任务特征提取。
5. 实现 River 分类器及历史数据训练接口。
6. 实现 Grouping Solver 和约束验证。
7. 接入现有 Group Agents 和 Benchmark。
8. 建立经验记录与在线学习接口。
9. 执行最小规模端到端测试。
10. 在具备可信训练数据后，执行小规模 SAG 与 LAG 对照实验。

不要为了实现 LAG 而大规模重构现有系统。

优先完成一个真正能够运行、能够评价、能够复现实验的 MVP。

## 13. Deliverables

最终提供：

- 新增及修改的文件列表；
- LAG 算法的整体架构；
- 新增依赖及模型下载方式；
- 历史训练数据的来源和质量分析；
- 冷启动策略；
- 分类器训练及保存方式；
- Benchmark 运行命令；
- 实际测试结果；
- 尚未解决的问题；
- 后续优化建议。

请直接在现有代码库中实施，而不仅仅提供设计方案。

对于尚未完成的功能、未获得的实验结果及未经验证的性能提升，必须明确标注，不得将其描述为已完成。

核心目标：

**利用预训练 MiniLM 提供语言语义理解能力，利用 River 学习 OpenGRAIL 特有的任务关联规律，通过约束分组算法替代重复的大模型分组推理，并为未来的经验驱动持续学习建立基础。**


## Additional Requirements: Goal Representation and Seed Dataset

1. 在 LAG 的 Task Block Schema 中增加 goal 和 objects 字段。其中 goal 表示当前 Task Block 服务的功能性目的，而不是预先指定的 Group ID。Manager 不应通过 goal 字段提前完成分组。
2. MiniLM 分别编码 description 和 goal，提取 description_similarity 和 goal_similarity。将这两项特征与区域重合度、物品重合度及依赖关系共同输入 River 分类器。
3. 新建独立的 LAG Seed Dataset 生成及训练模块。首先检查已有 Benchmark 数据是否可以复用，优先提取具有可信参考分组的历史 Task Blocks。
4. 如果现有数据不足，设计一个包含约100个独立任务场景的初始数据集，覆盖清洁、搬运、整理、食品制作、聚会准备、多房间任务及复杂综合任务。优先保证任务多样性，而不是重复生成同一场景。
5. 使用现有 Manager 生成 Task Blocks，并利用 SAG 生成候选分组。通过约束检查、人工抽查及下游任务质量评价筛选参考分组，不得默认所有 LLM 分组结果均正确。
6. 自动将 Task Blocks 与参考分组转换为 Pairwise Classification Dataset，用于 River 分类器冷启动。
7. 按独立任务场景划分训练集、验证集和测试集，避免重复场景或相似模板造成数据泄漏。保存原始任务场景、参考分组、特征、标签及数据来源。
8. 保存初始 River 模型，并支持后续从历史经验中进行增量学习。正式 Benchmark 中默认冻结模型参数。
9. 增加训练数据规模的对照实验，例如使用10、20、50、100个独立场景进行训练，观察分组质量、泛化能力和置信度随经验增加的变化。
10. 先完成小规模 MVP，再扩展数据集。不得虚构训练数据质量、分类准确率或 Benchmark 结果。
