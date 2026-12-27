# Hierarchical NL2dLTL

将自然语言机器人任务翻译为可追溯的 dLTL 规约。Manager 划分任务块并提取依赖，多个 Group 并发生成局部公式，程序再组合全局公式。通过本地浏览器可以从全局 φ 追溯到每个 ψ、原子动作和时长依据。

**[下载源码 ZIP](https://github.com/1LCY007/hierarchical-nl2dltl/archive/refs/heads/main.zip)** · **[部署说明与 Codex 提示词](docs/DEPLOY_PROMPT.md)** · [系统集成与审核](docs/MANAGER_INTEGRATION.md) · [提示词](prompts/README.md) · [场景数据](datasets/README.md)

## 快速启动

使用 Python 3.10 或更高版本，推荐 3.11。下载并解压 ZIP，或运行以下命令获取项目。请在包含 `requirements.txt`、`gui/` 和 `prompts/` 的目录打开终端。

```sh
git clone https://github.com/1LCY007/hierarchical-nl2dltl.git
cd hierarchical-nl2dltl
```

**Windows PowerShell**

```powershell
python -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
& .\.venv\Scripts\python.exe -m gui.server
```

**macOS / Linux**

```sh
python3 -m venv .venv
./.venv/bin/python -m pip install -r requirements.txt
./.venv/bin/python -m gui.server
```

打开 [http://127.0.0.1:5173/](http://127.0.0.1:5173/)，保持终端运行。以后启动只需执行对应的最后一行。已安装 Bun 时也可以运行 `bun run dev`，可通过 `NL2DLTL_PYTHON` 指定解释器。等待任务完成后按 Ctrl+C 停止服务。

## 第一次翻译

1. 点击 **初始化环境**。默认室内场景包含 4 个区域、3 台机器人、6 项技能。初始化和浏览资料不需要 API Key。
2. 打开右上角 **模型配置**，选 **自定义 · OpenAI 兼容接口**。填写自己的 API Base URL、模型 ID 和 API Key。模型需支持 Chat Completions 和工具调用。Manager 与 Group 共用该配置。提交后密钥框会清空。
3. 输入下方任务，点击 **开始翻译**。程序会向所选服务发送任务和场景信息，可能产生费用。
4. 查看任务依赖图，展开 Group 检查动作、时间步和局部公式。点击全局公式中的 ψ 或展开定义中的动作 ID 可追溯到对应结果。**运行统计与检索**显示各阶段耗时、调用和 Token 用量。

> Clean the living room sofa for 12 seconds, then mop the living room floor. Use two separate task blocks.

一次 DeepSeek Flash 运行得到以下结果。模型可能使用不同的块名和命题 ID。

| 部分 | 输出 | 依据 |
|---|---|---|
| ψ₁ | `(True U <g1_clean_sofa_1,12>)` | 用户指定 12 秒 |
| ψ₂ | `(True U <g2_mop_living_room_floor,45>)` | 当前场景参考值 45 秒 |
| φ | `(psi_1 CHOP psi_2)` | 先完成清洁，再开始拖地 |

默认每步 1 秒。执行步数为 `ceil(预计秒数 / 每步秒数)`。参考值是估计，不能当作实测数据。

## 系统如何工作

```mermaid
flowchart LR
    I[任务与场景] --> M[Manager]
    M --> B[Task Blocks]
    M --> D[全局依赖]
    B --> S1
    subgraph G[每块一个 Group，各组并发翻译]
      S1[1 动作与依赖] --> S2[2 时长估计] --> S3[3 局部 dLTL]
    end
    K[(知识与已审核记忆)] -.-> M
    K -.-> G
    S3 --> L[每块一个 ψ]
    L --> C[确定性组合器]
    D --> C
    C --> F[全局 φ 或待审核原因]
```

- Manager 按目标分块。每块对应一个 Group 和一个 ψ。**并发翻译**与机器人实际执行顺序分开处理。
- Group 的三个阶段依次执行。每个原子动作对应一次技能调用。时长依次参考用户指定值、适用实测、参考数据和模型估计。工具调用、确定性校验和错误回退由程序控制。
- 独立目标可用 AND。FS 表示后继开始不得早于前驱完成，块内和块间均可按适用条件组合 CHOP。SS 表示后继开始不得早于前驱开始，不要求同步或重叠。依赖不会被添加为额外命题。
- 组合器只使用块名和许可的全局算子。跨块 SS 或无法无损组合的 FS 会保留依赖并提示审核。本项目输出规约，实际调度、轨迹规划和执行由外部系统负责。

### 知识与示例

在 GUI 的**知识库**中可以查看 [dLTL 资料](nl2dltl_harness/knowledge_base/dltl/)。Manager 读取分块规则，Group 第三阶段自动接收核心手册节选，并可检索数学规范和转换规则。具体章节见[检索说明](nl2dltl_harness/knowledge_base/README.md#dltl-sources)。运行时无需原始论文 PDF。

**场景与示例**中的 [examples.jsonl](datasets/scenes/intent-indoor-room/examples.jsonl) 用于填写任务。GUI 发送你最终提交的文字。CLI 优先使用命令行任务，其次是场景的 `task_description`，最后读取示例中 `id` 为 `default` 的指令。Manager 和 Group 不能检索其他场景示例或示范答案。

### 如何读结果

以 `hierarchy.json` 中的 `composition.status` 为准。仅凭 `local_complete` 不能判断完整规约可交付。

| 状态 | 处理方式 |
|---|---|
| `composed` | 读取 `composition.specification.complete_specification` 中的 `phi` 和 `Psi`。结构检查不保证自然语言语义等价或规划可行性 |
| `needs_review` | 检查未决要求、依赖、重复动作或候选公式。部分情况没有全局候选 |
| `blocked` | 查看错误码和对应 Group 的反馈，修复后重新生成 |

## 审核、修改与记忆

- **保存审核**保留整项或单块的评分、判断和意见。只保存不调用模型。局部措辞调整可以重跑单块，其他块及全局依赖会复用。涉及目标、对象、时长要求或跨块约束的变化请重跑全部。
- **保存并预览记忆材料 → 交给 Agent 生成记忆草稿** 会在确认发送后调用一次 Group 模型。编辑英文草稿，填写审核人并选择 **审核通过并发布**。再次打开同一审核可继续查看关联记忆。
- 在 **记忆库** 中启用检索，后续任务才能查询本场景对应阶段的已发布记忆。草稿与已撤回条目不会命中。可在 **场景与示例 → 场景时长** 修改参考秒数。
- 运行记录位于 `runs/<运行 ID>/`。从 `hierarchy.json` 查看 Manager 请求和各块结果，从 `local_results[].trace` 定位 Group 消息。审核保存在 `reviews.jsonl`。重启后可继续审核最近一次 GUI 运行。

**分享项目请使用 Git 下载包。** 本地工作目录可能包含 API 配置、任务原文、个人记忆、审核与备份。请勿上传这些内容。GUI 仅监听本机，适合在可信的单用户电脑上使用。

## 命令行与开发

以下命令使用已安装依赖的 Python。CLI 从当前终端读取 [.env.example](.env.example) 列出的环境变量，也可用 `--api-file` 指向自己的本地配置。GUI 的自定义配置仅用于当前页面。

```sh
python -m hierarchy --workers 2 "Clean the living room sofa for 12 seconds."
python -m hierarchy --scene datasets/scenes/intent-indoor-room/scene.yaml --step-seconds 1
```

不传任务时使用场景默认指令。CLI 和 GUI 共用同一条流程。Manager 分块后，所有 Group 默认并发翻译，每个 Group 依次完成三个阶段，最后由程序组合全局公式。旧命令中的 `--structured` 仍可使用，省略它也会执行完整流程。

- `--workers` 限制同时翻译的 Group 数量。`--max-steps` 设置各阶段的默认模型调用轮数上限，`--rounds 8 4 6` 可分别设置三个阶段的上限。
- `--step-seconds` 指定一个离散时间步的秒数，默认值为 1。动作步数等于执行秒数除以步长后向上取整。
- 命令结束后，查看 `composition_status` 和 `record` 指向的报告。已有报告可用 `python -m hierarchy --compose-from runs/<运行ID>/hierarchy.json` 重新组合，替换实际路径后执行，不调用模型。

安装 pytest 后可单独执行以下回归检查。**`test_manager_live.py` 和 `test_structured_live.py` 在本地存在 Flash 配置时会发送计费请求。**

```sh
python -m pytest -q tests/test_prompts.py tests/test_scene_data.py tests/test_global_composer.py tests/test_block_chop.py tests/test_manager_protocol.py tests/check_relation_semantics.py
```

| 需要了解的内容 | 入口 |
|---|---|
| 五份英文提示词、动态上下文和工具权限 | [Prompt 调用说明](prompts/README.md) |
| 场景 YAML、先验、时长、输入预设和记忆 | [场景目录](datasets/README.md) |
| 三阶段、校验与回退 | [Structured Group](nl2dltl_harness/docs/STRUCTURED_GROUP.md) · [知识库](nl2dltl_harness/knowledge_base/README.md) |
| 数学语义与组合边界 | [dLTL 手册](nl2dltl_harness/knowledge_base/dltl/NL2dLTL_MANUAL.md) · [依赖协议](nl2dltl_harness/docs/DEPENDENCIES.md) |
| 真实运行记录与待解决问题 | [系统集成报告](docs/MANAGER_INTEGRATION.md) · [开发计划](docs/NL2DLTL_ROADMAP.md#未来开发方案) |
