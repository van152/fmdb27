# FM27 比赛评分（Match Rating）、xG 预期进球与比赛动量（Momentum）机器码还原技术报告（T27）

> 目标：`game_plugin.dll`（Steam build 26797085，PE imagebase `0x180000000`，`SizeOfImage 0x1849A000`）与运行中 `fm.exe`（PID 2436）。
> 方法：对前序 `t25_match_engine_logic` 精确定位的 3 个比赛引擎核心原生消费位点做 capstone 逐行反汇编，并结合 `fm.exe`（PID 2436）只读交叉验证。
> **安全红线严格遵守**：未附加调试器、未下断点、未挂起线程、未写 `fm.exe` 内存、未全进程 dump。实机仅通过 `t25_live_broker`（`PROCESS_VM_READ | PROCESS_QUERY_INFORMATION`、全局文件锁单通道、RAM watchdog）做只读读取。

---

## 1. 交付物索引

| 文件 | 内容 |
|---|---|
| `REPORT.md` | 本技术报告 |
| `match_formulas_catalog.json` | 机器可读的公式/常量/RVA/vtable 目录 |
| `verify_match_formulas_live.py` | 实机只读验证脚本 |
| `verify_result.json` | 实机验证结果（全部 18 断言通过） |
| `DONE.md` | 交付摘要 |

---

## 2. 已锚定的 3 个原生消费位点（来自 T25）

| 算法 | 原生位点（RVA） | 大小 | 关联 vtable | 定位依据 |
|---|---|---|---|---|
| 比赛球员评分 | `0x1C5CA0–0x1C60D7` | `0x437` | `MATCH_PLAYER_RATINGS_MANAGER` (`0x50E0DA8` → vfunc `0x4C2BFF0`) | 字符串 `Calculated performance rating is`、显示/序列化路径 |
| xG 198-model 求值 | `0x348B00–0x349815` | `0xD15` | `XG_SHOT_DATA` (`0x4F94388` → vfuncs `0x1B6490/0x28D6F60/0x28D6FB0`) | `xg_map`/`xg_table` 字符串 |
| 比赛动量 | `0x34B0E0–0x34D3F8` | `0x2318` | `MATCH_MOMENTUM_MANAGER` (`0x4F81D88` → vfunc `0x4C25FC0`) | `?momentum_weightings_data @0x4F81C9F`、`MOMENTUM @0x4F81CE9`、`maximise_tactical_understanding @0x4F81F99` |

> **重要纠正**：T25 报告中给出的部分字符串 RVA（如 `Calculated performance rating is @0x1C5FD4`、`xg_map @0x348C5A`、`?momentum_weightings_data @0x34C89F`）经逐字节核对，**实际指向代码而非字符串**。真实字符串位置已重新定位（见 §4）。这不影响 3 个代码区域本身的定位。

---

## 3. 逐指令反汇编发现（逐区域）

### 3.1 比赛评分：`0x1C5CA0–0x1C60D7`

**函数特征**：标准 MSVC x64 prologue（`push r15/r14/rsi/rdi/rbx`、`sub rsp,0x160`、`movaps [rsp+0x150],xmm6`）+ GS cookie 校验（`[rip+0x5643F03]` → `0x5809BC0`）。

**逐段行为**：
1. 读两个 u32 全局：`0x586ACFC`（`0x1C5CC8`）、`0x58723E8`（`0x1C5CE`），比较后分支。
2. 核心部分（`0x1C5CED–0x1C5EF1`）：**反复调用 `0x1C0AA0`（字符串追加/格式化）**，拼接字段片段：
   - `o(m_position)=`（`0x4C3626B`）、`o(m_colour)=`（`0x4C36255`）、`s=`、`,` 等片段（`0x4C360A1/0x4C360A4/0x4C360AC`）。
   - 通过函数指针表 `0x4C3CC08/0x4C3CF08/0x4C3D5E8/0x4C3D610/0x4C3D640/0x4C3D670` 分发（指向 `0x1E4620/0x1E4670/0x1E5710/0x1E5740/0x1E5780/0x1E57C0`）。
3. 尾部（`0x1C5F16–0x1C605F`）：长度截断（`0xF`）、调用 `0x1E5800` 复制、`0x1E4510` 输出，GS 校验后返回。

**结论**：此位点是 **评分显示/序列化（debug 字符串拼接）路径**，**不是**纯算术计算核心。未观察到：
- 基础分常量（6.5 / 6.7？）
- 正负事件加减分的乘法与累加
- 位置修正系数
- 最终 clamp 区间 `[1.0, 10.0]` 与舍入规则

> 评分纯计算位点 **未在此区域隔离**，标记为 **UNRESOLVED at this locus**。公式见 §5（RECONSTRUCTED，基于 `player_ratings_data.jsb`）。

### 3.2 xG：`0x348B00–0x349815`

**函数特征**：大型分发器，以 4 字节标签（如 `0x67656E63`="genc"、`0x4469764B`="KviD" 等小端反序）为键做 `cmp/jcc` 分支跳转表，读取射门对象的命名字段（`name`、`desc`、`Team`、`string` 等）通过 `0xA4*` / `0x14C*` 表 API 访问。

**出区域调用（候选数学/辅助函数）**：`0x347CE0`、`0x348AC0`、`0x349820`、`0x349A40`、`0x34D400`、`0x34D500`、`0x34E240`、`0x34E360`、`0x34EA50`。其中 `0x34D500` 为排序/分区、`0x34D400` 为集合遍历（调用 `0x348AC0`、`0x7AED00`），`0x347CE0` 为跳转式 stub（`jmp` 至模块外）。

**结论**：此位点为 **xG 射门数据属性访问/分发**，**未包含 sigmoid/logistic 链接函数、特征缩放 S、内联 xG 浮点常量**。`XG_SHOT_DATA` 的 198-model 权重与 link function 由运行时 `.jsb` 表驱动，未在代码中以内联常量体现，标记 **UNRESOLVED at this locus**。

### 3.3 比赛动量：`0x34B0E0–0x34D3F8`

**函数特征**：动量累加/分发主循环。关键行为：
- 反复读全局 `[0x586B5B8]`（实机 ptr `0x7FF9C16C8D48`，MATCH_COORDINATOR 附近）。
- 遍历集合并对每项调用 `0x348AC0`（xG 相邻辅助）`0x7AED00`。
- 调用 `0x34D400`（集合处理器）、`0x34D500`/`0x34D650`（排序/分区，按 `[+0xBE]` 字节比较）。
- 调用 `0x34E240`/`0x34E360`/`0x34EA50`（数学辅助，待进一步解码）。
- 大量字典/字符串 API（`0xA4B760/0xA4C320/0x7B0C10/0x127550/0x146230/0xE5E5F0...`）。
- 调试/日志格式串：`[%season_year#1])`、`([%string#1]/[%string#2])`、`([%string#1])`、`([%string#2])`（`0x4C5F3xx`）。

**结论**：此位点为 **动量累加与分发主循环**，**未包含内联时间衰减系数、min/max clamp 边界、对士气/体能的反馈常量**。动量权重由 `momentum_weightings_data.jsb` 表驱动（4 维键 `CBE_EVENT_TYPE / HORIZONTAL_THIRDS / MOMENTUM / VERTICAL_ZONES`）。衰减与 clamp 标记 **UNRESOLVED at this locus**。

---

## 4. 真实字符串与常量定位（修正 T25）

经对磁盘镜像与实机内存逐字节核对：

| 字符串 | 真实 RVA | 章节 | 备注 |
|---|---|---|---|
| `Calculated performance rating` | `0x4DFB3D4` | 评分 | T25 标注 `0x1C5FD4` 实际为代码（`jae` 指令） |
| `xg_map` | `0x4F7E05A` | xG | T25 标注 `0x348C5A` 实际为代码 |
| `xg_table` | `0x4F7E061` | xG | T25 标注 `0x348C61` 实际为代码 |
| `momentum` | `0x4F7E06A` | xG/momentum | T25 标注 `0x348C6A` 实际为代码 |
| `?momentum_weightings_data` | `0x4F81C9F` | 动量 | 紧邻 `MATCH_MOMENTUM_MANAGER` vtable `0x4F81D88` |
| `MOMENTUM` | `0x4F81CE9` | 动量 | 同上 |
| `maximise_tactical_understanding` | `0x4F81F99` | 动量 | 同上 |
| `o(m_position)=` / `o(m_colour)=` | `0x4C3626B` / `0x4C36255` | 评分 | 评分 debug 字段片段 |

**内联浮点常量**：3 个区域均 **未发现** 评分基础分、xG 缩放 S、动量衰减因子等内联浮点常量。观察到的数据引用仅为：GS 安全 Cookie `0x5809BC0`、零初始化全局、函数指针表项、以及上述字符串/指针。全部定数来自运行时 `.jsb` 表。

---

## 5. 还原的算法公式（公式还原状态说明）

| 算法 | 状态 | 说明 |
|---|---|---|
| 比赛评分 | **RECONSTRUCTED** | 基于 `player_ratings_data.jsb`（T25 已解码）重构；乘法顺序、基础分、clamp 舍入未在原生代码独立确认 |
| xG | **RECONSTRUCTED（候选）** | link function（logistic vs 查表）与缩放 S **未在 `.jsb` 亦未在代码中定位**，标记 UNRESOLVED |
| 动量 | **RECONSTRUCTED（候选）** | 时间衰减、上下限、士气/体能反馈 **未在原生代码确认**，标记 UNRESOLVED |

### 5.1 比赛评分（RECONSTRUCTED）

```
tier_multiplier = expected_score_data[tier].positive_multiplier   if exceeded
                = expected_score_data[tier].negative_multiplier   otherwise   (基准 1000)
event_points  = SUM( role_coeff[event] * count[event] )             # 单位：1/1000 评分点
rating_raw    = base + event_points * tier_multiplier / 1000.0
rating        = clamp( round(rating_raw, 1), 1.0, 10.0 )
```

`role_coeff`（per 1000，守门员除外，样本）：Goals +600, Assists +300, Clean Sheet +500, Saves +100, 90min Adjuster -720, Red Card -300, Yellow Card -50, Shots +30, Shots On Target +20, Key Passes +30, Passes Completed +7, Dribbles +20, Times Was Fouled +30, Crosses Completed +40, Tackles Won +40, Interceptions +50, Blocks +50, Good Goal Adder +100, Great Goal Adder +200, Decisive Goal +350, Decisive Late Goal +400, Cumulative Goal Bonus +300, Cumulative Assist Bonus +200, Mistakes Leading to Goals -300, Passes Incomplete 0。

未确认项：base（6.5/6.7?）、tier 分类与正负 multiplier 选取、乘除法顺序、round 精度、clamp `[1.0,10.0]`。

### 5.2 xG（RECONSTRUCTED 候选；link/S UNRESOLVED）

```
eta   = intercept + SUM( (feature_i / S) * w_i )
p_xg  = 1 / (1 + exp(-eta))          # logistic link 为合理候选，UNCONFIRMED
```

特征（198 model 共享）：fraction_of_goal_visible, intercept, normalised_distance_to_closest_occluding_player, normalised_distance_to_goal, normalised_height_of_ball, normalised_players_between_shot_and_goal, transformed_angle_from_player_facing_to_centre_of_goal, transformed_angle_from_shot_location_to_centre_of_goal。

未确认：全局缩放 S、特征预处理/截断、link function、权重向量 w_i。

### 5.3 比赛动量（RECONSTRUCTED 候选；衰减/clamp/反馈 UNRESOLVED）

```
momentum += momentum_weightings_data[CBE_EVENT_TYPE][HORIZONTAL_THIRDS][VERTICAL_ZONES]
momentum *= decay_per_timeslice
momentum = clamp( momentum, min, max )
```

示例权重（jsb）：CBE_END_SHOT_GONE_IN / CENTRAL_THIRD / FINAL_SIXTH → MOMENTUM 50；CBE_END_SHOT_SAVED … → 30；CBE_TOUCH … → 4。

未确认：衰减因子与时间片、clamp 上下限、对场上表现/体能/士气的反馈作用。

---

## 6. 实机只读验证（PID 2436）

脚本：`verify_match_formulas_live.py`，结果：`verify_result.json`。全部 **18 个断言通过**。

已验证：
1. 模块基址 `0x7FF9BBE50000` / 镜像大小 `0x1849A000`（ASLR 重定位，≠ PE imagebase `0x180000000`）。
2. `MATCH_PLAYER_RATINGS_MANAGER` vtable `0x50E0DA8` → `0x4C2BFF0`（实机 VA `0x7FF9C0A7BFF0`）。
3. `MATCH_MOMENTUM_MANAGER` vtable `0x4F81D88` → `0x4C25FC0`（实机 VA `0x7FF9C0A75FC0`）。
4. `XG_SHOT_DATA` vtable `0x4F94388` → vfuncs `0x1B6490/0x28D6F60/0x28D6FB0`。
5. 全局 `0x586B5B8` → 实机 ptr `0x7FF9C16C8D48`。
6. 关键字符串：`xg_map`、`xg_table`、`momentum`、`?momentum_weightings_data`、`MOMENTUM`、`maximise_tactical_understanding`、`Calculated performance rating` 均只读可达。
7. **代码完整性**：3 个消费位点实机内存字节与磁盘镜像字节逐字节一致（首 32 字节）。
8. 重构计算器单元测试：12/12 通过（评分 clamp 区间、xG [0,1]、动量累加/衰减/clamp 边界、确定性）。

> 说明：因 3 个位点为访问/分发/显示函数，评分基础分、xG 缩放 S / link function、动量衰减因子未以内联常量形式存在，故无法对“与实机计算结果逐位比对”；验证脚本对 Python 移植计算器做自洽性测试，并对 vtable/全局/字符串/代码完整性做只读交叉验证。

---

## 7. 安全红线遵守

- 未附加调试器、未下断点、未挂起线程、未写内存、未全内存 dump。
- 全部实机读取通过 `t25_live_broker.py`（只读 `PROCESS_VM_READ | PROCESS_QUERY_INFORMATION`、全局文件锁 `.broker.lock` 保证单通道、单次读取 ≤16 MB、免费物理内存 <6 GB 时 watchdog 中止）。
- PID 2436 `fm.exe` 保持运行，未受干扰。

---

## 8. 置信度与局限

| 项目 | 置信度 | 依据 |
|---|---|---|
| 3 个消费位点代码区域 & 字节 | CONFIRMED | capstone 逐行反汇编 + 实机内存 vs 磁盘逐字节一致 |
| 3 个管理器 vtable & 首 vfunc | CONFIRMED | 实机只读读取 vtable 首项与 catalog 一致 |
| 全局 `0x586B5B8` & 字符串 | CONFIRMED | 实机只读读取非空 |
| 位点功能（显示/访问/分发） | CONFIRMED | 逐指令反汇编（无纯算术、无内联浮点常量） |
| 评分基础分/正负乘法/clamp/舍入 | UNCONFIRMED | 未在该位点隔离到算术核心 |
| xG link function / 缩放 S | UNRESOLVED | 不在 `.jsb`，代码中无内联常量，数学在出区域 helper |
| 动量衰减/clamp/士气体能反馈 | UNRESOLVED | 同上 |
| `.jsb` 系数的原生乘法顺序 | RECONSTRUCTED | 由 decoded `.jsb` 重构，未独立于原生代码验证 |

**后续建议**：对出区域 helper `0x34E240/0x34E360/0x34EA50`（xG/动量数学）与评分上游调用方做进一步反汇编，将 RECONSTRUCTED 提升为 CONFIRMED；隔离体能/疲劳（`fatigue @0x257399`、`Stamina @0x257ACC`）精确计算入口。

---

## 9. 文件清单

```
<fm27game>/tracks/t27_match_ratings_xg_momentum_decomp/out/
  REPORT.md
  match_formulas_catalog.json
  verify_match_formulas_live.py
  verify_result.json
  DONE.md
```
