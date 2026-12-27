# 任务依赖、块内局部公式与全局组合

2026-12-18。三类关系均为项目工程约定。数学定义沿用 [原规范](../knowledge_base/dltl/NL2dLTL_MANUAL.md)。[规则](../knowledge_base/dltl/TRANSLATION_RULES.md#structured-group-dependency-rules) 可用 read_manual 的 independent、finish_to_start、start_to_start 三个 section 分别查阅。状态均为待人工审核。

## FS、SS 和独立关系怎么读

把 A 当成前一个动作，B 当成后一个动作。箭头 A → B 回答“B 最早什么时候可以开始”。同一套定义也用于两个 Task Block。

| 关系 | 原文与中文 | 约束 | 若 A 在第 2 秒开始、第 7 秒结束 |
|---|---|---|---|
| FS | Finish-to-Start，完成后才能开始 | `start(B) ≥ end(A)` | B 最早第 7 秒开始，可以更晚 |
| SS | Start-to-Start，开始后即可开始 | `start(B) ≥ start(A)` | B 可在第 2、4、7 秒或更晚开始 |
| Independent | 无先后要求 | 无时间不等式 | B 也能在第 2 秒之前开始 |

```text
时间（秒）    0 1 2 3 4 5 6 7 8 9
A             · · █ █ █ █ █ · · ·
FS 的一种 B   · · · · · · · █ █ ·
SS 的一种 B   · · · · █ █ · · · ·
独立的一种 B  █ █ · · · · · · · ·
```

三行 B 是不同情景。FS 允许无缝接续，也允许中间等待。SS 允许同起点，既不强制同步，也不强制重叠。第 7 秒开始的 B 同时满足两条不等式，单凭一次执行时间无法反推用户要求的是哪一种。Stage 2 只估计动作自身时长。

- **块内**“取出 UNO，再放到桌上”是同一布置目标的两个动作。Group 用 FS 和 CHOP 表达它们的先后。
- **跨块**“收拾完客厅再布置桌面”约束两个完整目标。Manager 保留 B1 → B2 的 FS。
- **跨块 SS**“一开始收拾客厅，就可以准备饮料”允许饮料准备与清洁并行，也可以等清洁结束才准备。此时保留 SS 边，不能用 AND 或 CHOP 替代。

未指定顺序时不添加无依据的边。遇到“必须同时开始”等超出三类的明确要求时，保留原文并请求审核。输入、输出和真实例子见[系统集成说明](../../docs/MANAGER_INTEGRATION.md)。

## 协议

同一 TaskBlock 内的每个 proposition_id 对应一次连续技能调用。ID 在块内唯一，跨块用 block_id 和 proposition_id 联合定位。设执行区间为 [s,e)，e 为第一个不执行的时间步。Stage 1 输出 actions 和稀疏 relations。所有动作均必需，空数组表示未要求先后。若有依赖路径，未直接列出的两点也可能受传递约束。无需枚举独立边。显式 independent 在检查冲突后归一为空缺边。

```json
{
  "relations": [
    {"predecessor":"p1","successor":"p2","type":"start_to_start"},
    {"predecessor":"p1","successor":"p3","type":"finish_to_start"}
  ]
}
```

上例还有一个无边的 p4。动作声明顺序不影响关系。检查端点、自环、重复边和冲突。依赖环进入审核，纯 SS 环可能要求同起点，当前不自动处理。未知关系或无法确定含义时，模型应报告 unresolved，状态 needs_review，review_request 保存原指令、块、阶段和问题。结构检查无法保证已识别自然语言里所有隐含条件。

Stage 2 仍只对动作估计时长，按 ceil(秒/步长) 取最小持续步数，不估计等待。Stage 3 按边选择局部规则。无 FS 时，SS 每条边贡献一个子式，每个未连接 SS 的动作贡献一个 Eventually，顶层取合取。局部 AST 检查允许外层合取重排，严格核对每个子式、方向、ID、时长和 SS 的单步否定。共享端点在不同 SS 子式中重复引用同一调用。

## SS 的适用条件

设 W_A 为区间中满足 A 的最小窗口的所有起点，W_B 同理。候选式为
`(not <b,1> U (<a,2> AND (True U <b,1>)))`，此例 dA=2、dB=1。
Strong Until 要求存在 i∈W_A，i 之前 B 从未执行，且 W_B 至少有一个起点不早于 i。等价于两个窗口集合非空且 min W_A 不晚于 B 第一次为真的位置。见证可以在区间首步。否定部分始终检查单步 B，即便 dB 大于 1。

若每个 ID 在区间内恰好连续执行一次、长度至少等于标注时长，且区间未截断动作，min W_A 等于实际起点，故得到 sB ≥ sA。允许相等、重叠或完全错开。任意布尔迹上不能直接作此推断。例如 [a,b,a,a] 中 A 的首段过短，SS 式为假，虽然第一次出现 a 早于 b。多次执行需要独立命题或进一步建模。

## 块内 FS 和分块粒度

**一个目标对应一个 Task Block，一块交付一条局部公式。** 例如把 UNO 放到桌上包含取牌和放牌两个动作，不能因为取牌必须先完成就拆成两个块。若要求先收拾客厅再布置游戏桌，两个目标之间保留一条全局 FS。Manager 把与本块相连的边传给 Group 作为 global_context。Group 不把其他块的动作或跨块边复制进本块公式。

工程协议规定一个 Task Block 对应一个完整的 ψ。ψ 内部可以用 AND 和 CHOP 组合多个阶段，沿用已有区间语义。Parser.parse('block') 解析整个 ψ。parse('local') 仅处理基础子表达式，Until 和否定内部仍不允许 CHOP。

有块内 FS 时，Stage 3 的模型返回每个动作的 local_fragments 和按边排列的 ss_constraints。程序检查 ID、步数和子式，再按 FS 传递闭包分解偏序。相互独立的分支用 AND，共同的前后阶段用 CHOP。SS 守卫在整块区间合取。结果写入 local_formula 和 local_tree，层级导出时只做命题重命名和复检。

| 块内依赖 | 一条局部公式的结构 |
|---|---|
| 取牌 a 后放牌 b | `((True U <a,4>) CHOP (True U <b,4>))` |
| 取书 a 后可放书 b 和擦桌 c，拖地 d 独立 | `((A CHOP (B AND C)) AND D)` |
| a FS b，a SS c | `(((A CHOP B) AND C) AND SS(a,c))` |

大写字母代表完整 Eventually 片段，SS(a,c) 代表上文的守卫式。若仅有 a→c、b→c、b→d 三条 FS，强行写成 (A AND B) CHOP (C AND D) 会额外要求 a→d。当前算法要求每个动作在 FS 树中只出现一次，无法如此分解时报告 unresolved，进入 needs_review，保留原图，不改变 Manager 分块。

CHOP 在 [s,e) 中选 s < k < e，使两侧在 [s,k)、[k,e) 分别满足。它切分的是满足窗口。实际动作可能持续更久，仍需规划器保证完整动作落在对应区间并检查 eA ≤ sB。块内组合不会创建跨块公式，也不会把全局 SS 改写成 AND。

[块内回归](../../tests/test_block_chop.py) 覆盖单一取放目标、逆序和重叠反例、分支、混合 SS、不可串并分解的偏序，以及与命名片段组合的有限迹对照。最新完整室内运行见[集成审计](../../docs/MANAGER_INTEGRATION.md)。

## 全局组合协议

[组合器](../../hierarchy/composer.py) 仅消费结构化报告。它复核有向边、原文证据、依赖环、FS 与 depends_on 的一致性、块覆盖、动作 ID、时间步长、持续时间和局部公式。只支持约束整个块的跨块边。缺失块、重复命题、非法边或不一致的公式阻止组合。原文未决、动作疑似重复或上游待审时只保留候选。

### 每个任务块对应一个 ψ

组合器按 Manager 顺序将第 i 个任务块的完整 Group 公式命名为 psi_i。块内 CHOP、AND、SS 约束和括号保持原样。ϕ 中的 CHOP 仅组合不同块，块内切分只在该 ψ 获得的区间内求值。

```text
B1 → B2     FS
ϕ           (psi_1 CHOP psi_2)
Ψ           psi_1 = ((F a CHOP F b) AND F c)
            psi_2 = (F d AND F e)
```

F a 简写保留原执行步数的 Eventually。完整规约只含 φ 与 Ψ。全局式只使用各任务块的 ψ 名、AND、CHOP 和括号。依赖证据保存在 global_dependencies，禁止在公式中添加依赖名、辅助命题或额外约束表。旧报告可用 --compose-from 重新组合。

### 跨块组合边界

1. 独立分支用 AND。FS 偏序按传递闭包递归分解，可比图不连通的分支用 AND，不可比图不连通的阶段按偏序用 CHOP。每个 ψ 在全局树中只出现一次。
2. 跨块 SS 保留原始关系并报告 cross_block_ss。AND 允许逆序，CHOP 强制划分前后阶段，两者都无法单独表达开始时间下界。块内 SS 仍按局部规则处理。
3. 只有 A→C、B→C、B→D 时，强行按两阶段组合会错误增加 A→D。无法串并分解时报告 non_series_parallel_fs。上述两种待审情况均保留所有局部公式与依赖，不发出全局公式或候选。
4. CHOP 只判断是否存在满足两侧公式的连续区间。允许重复活动的迹可能在切分前就出现后继动作。一次技能调用的完整区间约束仍由执行层负责。

[组合测试](../../tests/test_global_composer.py) 覆盖块内嵌套 CHOP、独立与 FS 的有限迹、菱形偏序、跨块 SS、无法串并分解的偏序以及非法额外操作数。

## 有限迹验证

先执行 `python -m pytest -q -s tests/check_relation_semantics.py`。使用现有 evaluate_local 和 evaluate_global，分别检查独立合取、SS 和两个 Eventually 片段的全局 CHOP。枚举长度 1–5 的所有两命题轨迹，dA、dB 各 1–3 共 12,276 组，均符合窗口判据。1,439 组两动作各有一个连续有效区间，同时核对 SS 实际起点。CHOP 判据为存在完整 A 窗口在完整 B 窗口之前，仅当两动作恰好各执行一次且长度等于各自窗口时，测试另外断言与实际 FS 一致。

每格表示一步，ab 表示同时为真，∅ 表示空。以下 dA=2、dB=1。

| 迹 | Independent | SS | CHOP | 说明 |
|---|---|---|---|---|
| ab a | 真 | 真 | 假 | 同起点 |
| a ab | 真 | 真 | 假 | B 在 A 执行期间开始 |
| a a b | 真 | 真 | 真 | 恰好衔接 |
| a a ∅ b | 真 | 真 | 真 | 允许间隔 |
| b a a | 真 | 假 | 假 | 反序 |
| a b | 假 | 假 | 假 | A 窗口不足 |
| a a ab | 真 | 真 | 真 | 切分后 A 仍在执行，实际 FS 失败 |
| b a a b | 真 | 假 | 真 | CHOP 无法排除左段先出现 B |

另用 dB=2 检查 [b,a,ab,b]，即使开头的 B 不足两步，单步守卫仍会拒绝。复查 7 条 Stage 3 候选 E3-1、2、3、8、9、11、12，均为独立执行形式，AST、逆序放置完整窗口的正例和末尾截短一拍的反例均通过。没有 SS 或 FS 任务示例获得人工批准。三条规则读取及示例核验计入最终 3 项确定性测试。

## 历史 DeepSeek Flash 记录（旧版 FS 交接协议）

执行 `python -m pytest -q -s tests/test_structured_live.py -k dependencies`，5 项通过，25.02 秒。直接用原 TaskBlock 接口，确保每个输入都在块内检查，不依赖 Manager 恰好怎样拆分。默认步长 1 秒。p1 清洁客厅茶几 18 步，p2 拖客厅地面 45 步。混合任务另有 p3 清洁沙发 30 步、p4 拖厨房地面 36 步。均为数据库参考时长。表内 ID 对应本地 runs/live/<ID>.json，工具数包含程序时长查询。

| 用例 | 提取与结果 | 模型 / 工具 | 输入 / 输出 Token | 日志 ID |
|---|---|---|---|---|
| 顺序不限 | 无边，局部合取 | 4 / 5 | 6034 / 263 | ebcd768eeee64713aea8f29a6736adc1 |
| 完成后才能开始 | p1 FS p2，待组合 | 5 / 6 | 8445 / 371 | 11717de36c3d4ebf9dbe17e13669b1b8 |
| 开始后即可开始 | p1 SS p2，局部守卫式 | 5 / 6 | 8424 / 330 | e9027175558340b584091ddff9ff3be1 |
| 四动作 | p1 SS p2、p1 FS p3，p4 无边，待组合 | 5 / 10 | 10692 / 642 | c33ed0f6a3ae4bbdbd3ecfeb96f81486 |
| 未指定顺序 | 无边，局部合取 | 4 / 5 | 6014 / 268 | d8803271c88544a6aeeb5ccb00f9fd41 |

独立两例直接输出 `((True U <p1,18>) AND (True U <p2,45>))`，未主动查规则。FS 与 SS 用例分别查到对应章节。SS 输出 `(not <p2,1> U (<p1,18> AND (True U <p2,45>)))`。混合初测查到两条有向规则。补充对孤立动作的检索提示后，混合复测 610f81a17d2546dd94678d2479298512 命中三条规则，5 次模型、11 次工具，11008 / 689 Token。额外同起点用例 0f3a9f4ac71f41d08bec195ccf761dbb 在第一阶段转审核，保留原文，2 次模型、2 次工具，2793 / 154 Token。两项复测通过，8.66 秒。结果仅验证这些输入的行为。
