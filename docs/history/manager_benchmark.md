> Archived OpenGRAIL reference. Relative paths below refer to the original checkout.

# manager_benchmark

LAG 的运行方式、固定任务块对照、种子数据与实际验证结果见 [LAG 实验与复现](lag/README.md)。

OpenGRAIL Manager 架构对比实验：比较“Intent → task blocks → groups → 每组原子
subtasks”的不同 Manager/Group 前端架构。纯 Python，无 ROS/Gazebo/GUI。

**范围止于 Manager/Group 层**：不构建任务图（TaskGraph）、不做候选池分配、不跑
VRP/MILP 调度，因此没有 makespan / planning 指标，也不需要 Gurobi。

- 启动方式（解释器、依赖、命令、排错）：[`STARTUP.md`](STARTUP.md)
- 场景直接来自 `scene/`：默认 `scene/Intent/intent-indoor-room.yaml`，用
  `--scene` 传其他 YAML（相对仓库根或绝对路径），可一次传多个；`--task`
  只做一次性任务覆盖。中间没有 cases 层。

## 目录结构

```
manager_benchmark/
  prompts/                    # 按候选（算法）分目录
    single/{system,user}.yaml               # single：groups + 内联 subtasks
    single-atomic/{system,user}.yaml        # single-atomic：扁平原子任务
    one-to-group/{system,user}.yaml         # one-to-group：任务块+分组一次出
    two-to-group/                           # two-to-group 两步 Manager
      task_blocks_{system,user}.yaml        #   第 1 步：任务块
      grouping_{system,user}.yaml           #   第 2 步：任务块分组
    lag/task_blocks_system.yaml             # LAG：任务块 system prompt
    group/{system,user}.yaml                # Group 层：扁平原子 subtasks
    judge/{system,user}.yaml                # IA 判官
  candidates/                 # 每个候选一个文件；__init__ 维护槽位目录
    base.py
    single.py                             # MR
    one_to_group.py                       # DG
    two_to_group.py                       # SAG
    single_atomic.py                      # SA（单次调用基线）
    two_to_group_blockwise.py             # 实验候选（未进主表）
    lag.py                                # LAG
  lag/                        # LAG：MiniLM 编码 + River 在线学习分组
    engine.py                 # pair 特征、亲和度模型、贪心分组
    train.py                  # 标签 -> 模型训练 / 学习曲线
    seed.py                   # 用 Manager + SAG 生成候选分组及任务块
    label.py                  # 人工/助理标注与标签校验
    reviews/                  # 已标注数据集（jsonl）与决策记录
    examples/                 # 固定 task blocks 对照样例、种子数据
    README.md                 # LAG 方法、数据、训练与复现
  model.py                    # TaskBlock / AtomicSubtask 数据模型（严格 + 宽松解析）
  intent.py                   # Intent-Truth 覆盖率（IA）计算
  frontend.py                 # prompt 组装、Manager/Group 编排、组间并行
  contract.py                 # 场景路径解析 + output/LLM 输出文件读写
  metrics.py                  # 指标定义与聚合
  recording.py                # LLM 调用记录（内存中，不落盘）
  config.py                   # 默认场景、候选、重复次数、prompt 路径
  runner.py                   # 实验编排（唯一入口，不实现算法）
  run.py / __main__.py        # CLI
  STARTUP.md                  # 启动方式与排错说明
```

## 已实现候选与方法映射

`python -m manager_benchmark --list-candidates` 可随时查看。方法缩写对应如下：

| 缩写 | 候选 | 全称 | Manager 流程 | Group 层 |
| --- | --- | --- | --- | --- |
| SA | `single-atomic` | Single-Agent | 1 次调用直接输出扁平原子任务 + 依赖，不建 group | 无 |
| MR | `single` | Monolithic Reasoning | 1 次调用同时输出 groups + 每组内联原子 subtasks | 无 |
| DG | `one-to-group` | Direct Grouping | 1 次 Manager 调用同时输出 task blocks + groups | 组小模型逐组分解 |
| SAG | `two-to-group` | Structure-Aware Grouping | 2 次 Manager 调用：先任务块，再分组 | 组小模型逐组分解 |
| LAG | `lag` | Learning-based Adaptive Grouping | Manager 出任务块，本地 MiniLM + River 分组 | 组小模型逐组分解 |

不传 `--candidates` 时默认跑 MR / DG / SAG / LAG（见 `config.py`）；SA 是
单次调用基线，需显式指定：

```powershell
python -m manager_benchmark --candidates single-atomic --n 3
```

LAG 的编码器、训练数据、离线/在线模型与复现方式见 [lag/README.md](lag/README.md)。

另有 1 个**已实现但未进主表**的实验候选 `two-to-group-blockwise`：TD + TG 后按
task block 逐块调用 Group 层，对照“按块分解 vs 按组分解”的粒度差异。其余 3 个
`planned` 槽位（`single_call_self_repair`、`decompose_then_group`、
`two-to-group-batch-group`）只是候选矩阵占位，**没有实现、CLI 会拒绝运行**。

## 输入

标准输入就是一个场景 YAML（`scene/.../*.yaml`），里面已有 `task_description`
与机器人能力；`--task` 只在本次运行临时覆盖任务文本。候选实际拿到的 prompt
输入只有：场景 common prompt、任务描述、区域信息（area_id + 语义标签 + 家具/
物品）、各自的 System Prompt、机器人技能表（skill → 能力值）。
机器人位置/速度、技能成本都不进入 prompt，也**不保存输入快照**。

## 输出

每次 (scene, candidate, repeat) 的目录
`manager_benchmark/output/<batch_id>/<scene_stem>/<candidate>/run_XX/`
（`<scene_stem>` 如 `intent-indoor`）：

| 文件 | 作用 |
| --- | --- |
| `output.json` | **任务描述 + 全部指标**：`task`、`metrics`（含 validation、success；失败时含 `errors`）、scene/scene_label/candidate/run_index/timestamp |
| `llm_output_manager.json` | Manager 层模型输出：`{"calls": [{"call_index", "stage", "response"}]}`，按调用顺序；没有 Manager 调用则不生成 |
| `llm_output_group.json` | Group 层模型输出：同结构，各组输出合并；没有 Group 层则不生成 |

`stage` 标注这次调用产出什么：`task_blocks`、`groups`、`task_blocks+groups`、
`subtasks`（解析失败时为 `raw_text`）。模型返回的 markdown ```json 围栏会被剥掉，
按 JSON 对象保存，不再是一整段转义字符串。输出不含 model / prompt / 延迟等
元数据；这些指标在 `output.json.metrics` 里。

`output.json` 的三项校验是 `candidate_ok` / `groups_parsed` / `subtasks_parsed`
（候选未抛错、groups 非空、每组至少一个原子 subtask）。

批次目录顶层是 `batch_summary.json`（scene × candidate 聚合）和 `summary.md`
（同内容表格），字段见下一节。`manager_benchmark/output/` 的批次清单、分析产物
位置和真值版本说明见 [`output/README.md`](output/README.md)，定稿数字入口是
[`output/COMPARISON_TABLES/INDEX.md`](output/COMPARISON_TABLES/INDEX.md)。

## 批量启动

支持：一条命令跑完 `scene × candidate × repeat` 的组合，结果落在同一个批次目录
并自动汇总。

```powershell
# 默认：默认场景 × 全部候选（3 个）× repeats（3 次）= 9 次运行
python -m manager_benchmark

# 只跑一个场景、一个候选、一次（冒烟）
python -m manager_benchmark --scene scene/Intent/intent-indoor.yaml --candidates single --n 1 --batch-id smoke

# 多个场景 / 候选 / 重复次数 / 批次名
python -m manager_benchmark --scene scene/Intent/intent-indoor.yaml,scene/Intent/intent-indoor-room.yaml --candidates single,two-to-group --n 2 --batch-id mbench_1120

# 临时覆盖任务文本
python -m manager_benchmark --scene scene/Intent/intent-indoor.yaml --task "把客厅收拾干净" --n 1
```

行为：

- **串行执行**：批次内按 scene → candidate → repeat 顺序跑；只有 Group 层内部按组
  并行。
- **失败不中断**：某次运行失败只写进该 run 的 `output.json.metrics.errors`，
  继续跑后面的组合，并计入该候选的 `success_rate`。
- **自动汇总**：批次根目录的 `batch_summary.json` 含 `by_scene`
  （每个 scene 下各候选的聚合）与 `by_candidate`（每个候选跨 scene 的聚合），
  另有固定 `metric_spec`；`summary.md` 是同样内容的可读表格；每个聚合含 `n`、
  `success_count`、`success_rate`、`avg_*`、`std_*`（总体标准差，n=1 时为 0）
  指标与 `errors`。

暂不支持：

- **断点续跑**：中断后重跑会新建批次（同名 `--batch-id` 会复用目录并覆盖同名
  `run_XX`）；
- **按候选单独设置 repeats / 预算**：`--n` 与 `--time-budget` 对整个批次生效；
- **多进程并行**：批次内没有 worker 池，串行执行（避免 API 限流与计时干扰）。

## 指标

缩写见上方候选表。

| 字段 | 含义 |
| --- | --- |
| `td_think_s` | TD：Manager 任务分解调用耗时（仅 two-to-group；single/DG 为 null） |
| `tg_think_s` | TG：Manager 分组调用耗时（DG 为唯一 Manager 调用；single 为 null） |
| `sar_min_s` / `sar_max_s` | SAR：单次 run 内最快/最慢 subagent（group）的调用耗时 |
| `sar_total_s` | 所有 subagent 调用耗时之和（并行，可能大于墙钟） |
| `total_llm_s` | TD + TG + 最慢一个 SAR（Group 并行，只加 max 不加 sum；LLM 关键路径，不是墙钟） |
| `num_sub_agents` | subagent 数：MR 恒为 1，DG/SAG 为 group 数 |
| `tasks_min` / `tasks_max` | 单个 subagent 分到的原子任务数的最小/最大值（MR 为 null） |
| `ia_percent` | Intent Alignment：产出原子任务对场景 `intent_truth` 的覆盖率（%） |
| `tokens_prompt` / `tokens_completion` / `tokens_total` | 该 run 全部 LLM 调用的 token 用量（来自 `response.usage`） |
| `time_to_result_s` | Intent → task blocks → groups → 原子 subtasks 的墙钟时间 |
| `setup_s` | 加载场景/任务/机器人的时间（不计入前端） |
| `group_think_s` | 每个 group 的 Group 段耗时 `{group_id: 秒}`（保留在 JSON，不单独进表） |

`ia_percent` 默认由 LLM 判官给出：把场景 `intent_truth` 与本次产出的原子任务
一起交给 judge 模型，逐条判定 covered 与否，返回 `matched_ids` / `missing_ids`
与百分比；判官输出必须通过严格 schema 校验，判官调用失败时 `ia_percent=null`
（不会折算成低分）。判官调用发生在墙钟停止之后，**不计入
`time_to_result_s` / `total_llm_s` / token 统计**。`--no-judge` 可关闭判官。
`intent.py` 里保留了一份确定性的 skill/area/object 匹配实现，仅供离线测试与
复核，写进 run 指标的是判官口径。`intent_truth` 只用于评分，不进入 Manager /
Group 的任何 prompt。

`subtask = 一个 skill + 一个 area`；`subtask_counts` 保留每组计数。
批次汇总里每个聚合含 `avg_*` 与 `std_*`（总体标准差，n=1 时为 0）。

## 版本与真值指纹

`benchmark_version`（`config.py`）表示“这批数字用的是哪套真值和指标口径”。
**只要 `intent_truth` 或指标定义变了就必须 bump**，旧批次保留原版本号。

`batch_summary.json` 同时记录每个场景文件的 `sha256`（`scene_fingerprint`，
逐场景另见 `by_scene.<label>.scene_sha256`），因此同名版本号下也不可能悄悄
换真值；对比新旧批次时先对齐版本号 + 指纹。

## 新增候选

1. 在 `candidates/` 新建类，继承 `Candidate`，实现 `run(ctx) -> CandidateResult`；
2. 在 `candidates/__init__.py` 的 `CANDIDATE_CATALOG` / `CANDIDATES` 登记；
3. 在 `config.py` 的 `_PROMPT_FILES` 与 `BENCHMARK["candidate_prompts"]` 登记它读的 prompt；
4. 跑 `python -m pytest tests/test_manager_benchmark_contract.py -q`，再跑一次真实冒烟。

## 约束

- 不复制现有分配/调度算法：本 benchmark 只实现 Manager/Group 两层编排
  （`frontend.py`），停在任务图之前；
- 不启用 Validator-G：原生 `run_og_pipeline` 仍保持原行为；
- 成功率按固定成功口径（`candidate_ok` / `groups_parsed` / `subtasks_parsed`）
  全部通过统计，结论使用多轮均值；
- 失败运行同样落盘（`output.json.metrics.errors`），不丢弃样本。
