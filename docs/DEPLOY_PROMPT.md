# Hierarchical NL2dLTL 本地部署

这是一套将自然语言机器人任务转成 dLTL 公式的本地演示系统。按下列步骤即可在自己的电脑上运行。启动和查看资料不需要模型密钥。实际翻译和提炼记忆需要你自己的模型服务。

## 1. 准备项目

- 安装 Python 3.10 或更高版本，推荐 3.11。需要联网安装依赖。Git、Bun 和 Codex 都是可选的。
- 如果收到了 ZIP，解压到可写目录。没有附件时可以[下载 GitHub 最新源码](https://github.com/1LCY007/hierarchical-nl2dltl/archive/refs/heads/main.zip)。
- 进入能看到 `requirements.txt`、`package.json`、`prompts` 和 `gui` 的目录，在这里打开 PowerShell 或终端。也可以继续阅读末尾的 Codex 部署提示词。

## 2. 首次启动

从项目根目录运行。下列命令假设 `python` 或 `python3` 指向支持的解释器。已有可用的 `.venv` 时可跳过第一行。

**Windows PowerShell**

```powershell
python -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
& .\.venv\Scripts\python.exe -m gui.server
```

**macOS 或 Linux**

```sh
python3 -m venv .venv
./.venv/bin/python -m pip install -r requirements.txt
./.venv/bin/python -m gui.server
```

安装了 Bun 时，可把最后一行换成 `bun run dev`。两种方式启动同一服务，选一种即可。打开 [本机 GUI](http://127.0.0.1:5173/)，在启动终端按 Ctrl+C 停止。

## 3. 配置模型并运行

1. 保持启动终端打开。浏览器访问 [http://127.0.0.1:5173/](http://127.0.0.1:5173/)，选择 `intent-indoor-room`，点击 **初始化环境**。正常会显示 4 个区域、3 台机器人和 6 项技能。
2. 打开右上角 **模型配置**，使用 **自定义 · OpenAI 兼容接口**。填写自己服务商的 HTTPS API Base URL、模型 ID 和 API Key。请使用支持 Chat Completions 和工具调用的模型。Base URL 填服务商提供的接口根地址，勿填完整的 `/chat/completions` 请求路径。
3. 点击 **完成**，输入下面的简短任务，点击 **开始翻译**。这会发送任务和场景信息并产生模型请求，可能计费。自定义密钥提交后清空。请勿把密钥发给他人或写入仓库。

> Clean the living room sofa for 12 seconds, then mop the living room floor. Use two separate task blocks.

观察依赖图、两组局部公式与全局公式。按顺序编号且能完成组合时，预期 φ 为 `(psi_1 CHOP psi_2)`。若界面提示待审核，展开对应 Group 查看原因。结果会随模型而变化。

## 4. 以后启动与常见问题

再次进入同一项目目录，在终端运行对应的一条命令。停止服务用 Ctrl+C。

| 系统 | 启动命令 |
|---|---|
| Windows PowerShell | `& .\.venv\Scripts\python.exe -m gui.server` |
| macOS / Linux | `./.venv/bin/python -m gui.server` |
| 已安装 Bun 并已安装 Python 依赖 | `bun run dev` |

- Windows 找不到 `python` 时，可试用 `py -3 -m venv .venv` 创建环境，然后继续运行后两行。
- 提示找不到 `gui.server` 时，确认终端所在目录能看到 `gui/server.py`。提示缺少 `yaml` 或 `openai` 时，用第 2 节中虚拟环境的解释器重新安装依赖。
- 端口占用时先访问本机网址，已有相同服务可以直接使用。不要结束其他应用的进程。
- 界面可以打开但无法翻译时，检查接口地址、模型 ID、密钥、余额和工具调用支持。默认安装包不附带他人的 DeepSeek 配置。GUI 不会自动加载 `.env`。
- 任务记录和审核保存在 `runs/`，场景记忆保存在 `datasets/scenes/<场景名>/memory/`。仅在自己的电脑上使用，不要转发运行后的整个目录。

## 发给 Codex 的提示词

```text
请在当前电脑上直接部署并启动当前目录中的 Hierarchical NL2dLTL 实时 GUI，完成本地验收。使用当前工作区的版本，保留已有文件、知识库、分块规则、数学语义和模型配置。不提交或推送 Git。

1. 先读 README.md、docs/MANAGER_INTEGRATION.md、requirements.txt、package.json 和 gui/start.js。检查 gui/server.py、prompts/README.md 列出的五份 YAML、nl2dltl_harness/prompts.py、hierarchy/composer.py、nl2dltl_harness/structured.py、nl2dltl_harness/knowledge_base/dltl/ 下的 manager.yaml、CORE_MANUAL.md、NL2dLTL_MANUAL.md、TRANSLATION_RULES.md、datasets/scenes/intent-indoor-room/scene.yaml、datasets/scenes/intent-indoor-room/prior.yaml、datasets/scenes/intent-indoor-room/duration_database.json 和 datasets/scenes/intent-indoor-room/examples.jsonl 是否齐全。若不齐全，报告缺失路径，不要用旧分支替换。

2. 识别操作系统和可用 Python，优先使用 Python 3.11，最低 3.10。在项目根目录创建或复用 .venv，用该环境的 python -m pip install -r requirements.txt 安装依赖。Windows 使用 .venv\Scripts\python.exe，macOS 或 Linux 使用 .venv/bin/python。无需激活环境。检查 import yaml, openai, hierarchy.pipeline, gui.server 是否成功。若 Python 启动器不可用，查找已安装的 Python 解释器绝对路径。不要修改系统安全策略。

3. 检查 127.0.0.1:5173 是否可用，不要终止其他程序。若已有 Bun，把当前会话的 NL2DLTL_PYTHON 设为虚拟环境中 Python 的绝对路径，然后从项目根目录运行 bun run dev。没有 Bun 时直接用虚拟环境的 Python 执行 -m gui.server。只在本机监听，保留服务运行。

4. 访问 http://127.0.0.1:5173/ ，检查 /info、/scene 和 /state，确认能加载 4 个区域、3 台机器人、技能和默认任务，并检查知识库、场景与示例、记忆库能打开。若有浏览器工具，也检查界面能初始化环境。不要提交任务、提炼记忆或运行计费测试。

5. 如果本机已有 llm_client/api_deepseek-flash_think.yaml，确认界面识别为本地配置。没有时使用右上角的自定义模型配置，让我在浏览器里自行填写支持工具调用的 OpenAI 兼容 Base URL、模型 ID 和 API Key。不要在聊天中索要或打印密钥，不要读取其他项目的凭据，不要使用 Mock。模型未配置时也请完成本地启动。

6. 汇报实际项目目录、Python 和依赖版本、访问链接、下次一条命令启动的方法、停止方法及检查结果。明确区分本地启动成功和真实 API 调用成功。若运行失败，排查路径、依赖、端口和配置后再报告具体阻塞。
```
