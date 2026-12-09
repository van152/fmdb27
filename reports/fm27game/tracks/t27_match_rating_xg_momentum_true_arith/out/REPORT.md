# FM27 比赛评分 / xG / 动量 真正算术核心精准定位技术报告（T27-17）

> **目标**：`game_plugin.dll`（Steam build 26797085，PE imagebase `0x180000000`，`SizeOfImage = 0x1849A000`）与运行中 `fm.exe`（PID `2436`）。  
> **方法**：对纠偏后的真实字符串 RVA（`0x4DFB3D4` / `0x4F7E05A` / `0x4F81C9F` 等）执行 `xref-data`，遍历六大管理器/提供者虚表，反汇编 `MATCH_OOP_SCORING_PROVIDER` (`0x512E1D0`) 与 `MATCH_WEIGHTS_PROVIDER` (`0x50AAD60`)，再经 `fm.exe`（PID 2436）只读交叉验证。  
> **安全红线严格遵守**：未附加调试器、未下断点、未挂起线程、未写 `fm.exe` 内存、未全进程 dump。实机仅通过 `t25_live_broker`（`PROCESS_VM_READ | PROCESS_QUERY_INFORMATION`、全局文件锁单通道、RAM watchdog）做只读读取。

---

## 1. 交付物索引

| 文件 | 内容 |
|---|---|
| `REPORT.md` | 本技术报告 |
| `match_true_arith_catalog.json` | 机器可读的 RVA/vtable/字符串/常量/公式状态目录 |
| `verify_match_true_arith_live.py` | 实机只读验证脚本 |
| `verify_result.json` | 实机验证结果（全部 24 断言通过） |
| `DONE.md` | 交付摘要 |

---

## 2. 真实字符串 RVA 与 `xref-data` 定位结果

经对磁盘镜像与实机内存逐字节核对，真实字符串位置（已修正 T25 的偏移误判）：

| 字符串 | 真实 RVA | 实机 VA (base 0x7FF9BBE50000) | 备注 |
|---|---|---|---|
| `Calculated performance rating` | `0x4DFB3D4` | `0x7FF9C0C4B3D4` | 评分；T25 误标 `0x1C5FD4` 实为代码 |
| `xg_map` | `0x4F7E05A` | `0x7FF9C0DCE05A` | xG；T25 误标 `0x348C5A` 实为代码 |
| `xg_table` | `0x4F7E061` | `0x7FF9C0DCE061` | xG；T25 误标 `0x348C61` 实为代码 |
| `momentum` | `0x4F7E06A` | `0x7FF9C0DCE06A` | xG/动量；T25 误标 `0x348C6A` 实为代码 |
| `?momentum_weightings_data` | `0x4F81C9F` | `0x7FF9C0DD1C9F` | 动量；紧邻 `MATCH_MOMENTUM_MANAGER` vtable `0x4F81D88` |
| `MOMENTUM` | `0x4F81CE9` | `0x7FF9C0DD1CE9` | 动量 |
| `maximise_tactical_understanding` | `0x4F81F99` | `0x7FF9C0DD1F99` | 动量 |

### 2.1 `xref-data` 精准定位

| 字符串 | 直接代码引用 | 定位结论 |
|---|---|---|
| `Calculated performance rating` @`0x4DFB3D4` | 唯一站点 `0xC4A748`（函数 `0xC4A620`） | `0xC4A620` 是**显示/格式化路径**：拼接 `Calculated performance rating is [%number#1]`，读取已算出的 `[rsp+0x4c]` 数值并格式化输出。非纯算术核心；基础分/加减分/clamp/舍入指令未在此函数隔离。 |
| `xg_map` @`0x4F7E05A` | **无直接代码引用** | 与 `xg_table`/`momentum` 一同通过**指针表间接寻址**（字典/表查找键），故 `xref-data` 无直接命中。 |
| `xg_table` @`0x4F7E061` | **无直接代码引用** | 同上。 |
| `momentum` @`0x4F7E06A` | **无直接代码引用** | 同上。 |
| `?momentum_weightings_data` @`0x4F81C9F` | **无直接代码引用** | RTTI/静态数据成员名，由运行时表驱动。 |
| `MOMENTUM` @`0x4F81CE9` | 稀疏站点 `0x4C26072` | 未隔离到动量算术核心。 |
| `maximise_tactical_understanding` @`0x4F81F99` | 稀疏站点 `0x26A5779`、`0x3366EE3` | 未隔离到动量算术核心。 |

**关键纠正**：`xg_map`/`xg_table`/`momentum` 在代码段没有直接 RIP-relative 或绝对地址引用，说明它们不是被代码 `lea`/`mov` 直接寻址的字符串常量，而是作为**表项键值**由数据层间接引用。这是导致 T25 无法通过 `xref-data` 直接命中算术函数的根本原因。

---

## 3. 六大虚表枚举与 `MATCH_OOP_SCORING_PROVIDER` / `MATCH_WEIGHTS_PROVIDER` 拆解

### 3.1 虚表 vfunc 完整目录（实机已验证）

| 虚表 | RVA | vfunc 数 | vfunc 列表 (RVA → 实机 VA) | 终结标记 |
|---|---|---|---|---|
| `MATCH_PLAYER_RATINGS_MANAGER` | `0x50E0DA8` | 1 | `0x4C2BFF0` → `0x7FF9C0A7BFF0` | 后续 entry 为 `0x1` |
| `MATCH_MOMENTUM_MANAGER` | `0x4F81D88` | 1 | `0x4C25FC0` → `0x7FF9C0A75FC0` | 后续 entry 为 `0x1` |
| `XG_SHOT_DATA` | `0x4F94388` | 3 | `0x1B6490`/`0x28D6F60`/`0x28D6FB0` | 后续 entry 为 `0x1` |
| `MATCH_OOP_SCORING_PROVIDER` | `0x512E1D0` | 1 | `0x4C2DA40` → `0x7FF9C0A7DA40` | entry[1] = ASCII `FOCUSED` |
| `MATCH_WEIGHTS_PROVIDER` | `0x50AAD60` | 1 | `0x4C2A2F0` → `0x7FF9C0A7A2F0` | entry[1] = ASCII `WEIGHTS\0` |
| `MATCH_MOVEMENT_DIRECTOR` | `0x520E138` | 15 | `0x1BC240`, `0x4C2FD10`, `0x42D64E0…0x42D6590` | 后续 entry 为 `0x1` |

> `MATCH_OOP_SCORING_PROVIDER` 与 `MATCH_WEIGHTS_PROVIDER` 各只有一个真实 vfunc，其后紧跟 ASCII 幻数（`FOCUSED` / `WEIGHTS`）作为虚表终结标记，非常规函数指针。

### 3.2 `MATCH_OOP_SCORING_PROVIDER::vfunc[0] @0x4C2DA40`（评分提供者）

```
; FUNC 0x04C2DA40 .. 0x04C2DA6B (size=0x2B)
0x04C2DA40: push       rsi
0x04C2DA41: push       rdi
0x04C2DA42: sub        rsp, 0x28
0x04C2DA46: mov        edi, edx
0x04C2DA48: mov        rsi, rcx
0x04C2DA4B: call       0x184c15760 ; -> 0x04C15760
0x04C2DA50: test       edi, edi
0x04C2DA52: je         0x184c2da61
0x04C2DA54: mov        edx, 0x40
0x04C2DA59: mov        rcx, rsi
0x04C2DA5C: call       0x184997cf0 ; -> 0x04997CF0   ; 释放/清理
0x04C2DA61: mov        rax, rsi
0x04C2DA68: ret
```

**结论**：单 vfunc 是**薄壳构造/初始化**，真正入口为 `0x4C15760`，该函数执行对象字段拷贝、调用 `0x1080` 释放、读全局 `0x586B5B8`、最后 `mov qword ptr [rsi], [0x512E4E0]` 设置 `vfptr`。**不是**评分算术核心，不含基础分、加减分、clamp、舍入。

`0x4C15760` 进一步：
```
0x04C15760: call 0x4C15970
0x04C1576E: mov rdx, [rsi+0x28]; test rdx,rdx; jne 0x4C157C4
0x04C15777: mov rdi, [rsi+0x10]            ; call 0x4C157F0 on [rsi+0x10]
...
0x04C15795: mov rdi, [rsi+8]              ; call 0x4C15850 on [rsi+8]
...
0x04C157B3: lea rax, [rip + 0x518d26]  ; [0x512E4E0]
0x04C157BA: mov qword ptr [rsi], rax     ; 设置 vfptr
```
其中 `0x4C157C4` 分支读全局 `[0x586B5B8]` → `rcx`，调用 `0x1080`，再清零内存。全部为对象生命周期管理，无算术常量。

### 3.3 `MATCH_WEIGHTS_PROVIDER::vfunc[0] @0x4C2A2F0`（权重提供者）

```
; FUNC 0x04C2A2F0 .. 0x04C2A31B (size=0x2B)
0x04C2A2F0: push       rsi
0x04C2A2F1: push       rdi
0x04C2A2F2: sub        rsp, 0x28
0x04C2A2F6: mov        edi, edx
0x04C2A2F8: mov        rsi, rcx
0x04C2A2FB: call       0x184c156d0 ; -> 0x04C156D0
0x04C2A300: test       edi, edi
0x04C2A302: je         0x184c2a311
0x04C2A304: mov        edx, 0x38
0x04C2A309: mov        rcx, rsi
0x04C2A30C: call       0x184997cf0 ; -> 0x04997CF0   ; 释放/清理
0x04C2A311: mov        rax, rsi
0x04C2A31A: ret
```

**结论**：同样为**薄壳构造/初始化**，真正入口 `0x4C156D0`，执行字段拷贝、按长度调用 `0x1080` 释放、读全局 `0x586B5B8`、最后 `mov qword ptr [rsi], [0x50AB440]` 设置 `vfptr`。**不是**权重加载/求值算术核心。

---

## 4. 三个消费位点功能定位（均非算术核心）

| 算法 | 区域 (RVA) | 大小 | 关联 vtable | 真实功能 | 算术核心是否在区域内 |
|---|---|---|---|---|---|
| 比赛球员评分 | `0x1C5CA0–0x1C60D7` | `0x437` | `MATCH_PLAYER_RATINGS_MANAGER` → `0x4C2BFF0` | 评分**显示/序列化**（`0x1C0AA0` 字符串追加、`0x1E4510` 输出、`o(m_position)=`/`o(m_colour)=` 片段） | ❌ 否 |
| xG 198-model 求值 | `0x348B00–0x349815` | `0xD15` | `XG_SHOT_DATA` → 3 vfunc | 射门数据**属性访问/分发**（4 字节标签跳转表、`0xA4*`/`0x14C*` 表 API） | ❌ 否 |
| 比赛动量 | `0x34B0E0–0x34D3F8` | `0x2318` | `MATCH_MOMENTUM_MANAGER` → `0x4C25FC0` | 动量**累加/分发主循环**（读全局 `0x586B5B8`、遍历集合、字典 API） | ❌ 否 |

共同特征：三个位点均**不含**评分基础分(6.5/6.7)、xG 缩放 S/sigmoid、动量衰减因子、clamp `[1.0,10.0]`、`0.1` 舍入等内联浮点常量。全部定数由运行时 `.jsb` 表驱动。

---

## 5. 全局变量

| RVA | 名称 | 实机 值 | 角色 |
|---|---|---|---|
| `0x586B5B8` | `match_global_near_coordinator` | `0x7FF9C16C8D48` | 被 `0x4C15760` / `0x4C156D0` / `0x34E240` / `0x34E360` 反复读取；类未解析；非算术常量 |

---

## 6. 内联浮点常量调查结果

在 3 个消费位点与 2 个提供者虚表 vfunc 中，**未发现**以下作为内联浮点常量：
- 评分基础分 `6.5` / `6.7`
- 最终 clamp `[1.0, 10.0]`
- `0.1` 舍入精度
- xG 缩放 `S`、sigmoid / link 函数
- 动量衰减因子、min/max clamp

观察到的内联定数仅为：GS 安全 Cookie `0x5809BC0`、零初始化全局、`0x4997CF0` 释放帮手、`0x1C0AA0` 字符串追加、以及虚表终结 ASCII 幻数。结论：**评分/xG/动量算术由运行时 `.jsb` 表（`player_ratings_data.jsb`、`xg_model.jsb`、`momentum_weightings_data.jsb`）驱动，本机码层面未暴露纯算术函数。**

---

## 7. 还原的算法公式（状态：UNRESOLVED at native level）

### 7.1 比赛评分 — RECONSTRUCTED（来自 `player_ratings_data.jsb`，未在原生代码独立确认）

```
tier_multiplier = expected_score_data[tier].positive_multiplier   if exceeded
                = expected_score_data[tier].negative_multiplier   otherwise   (基准 1000)
event_points  = SUM( role_coeff[event] * count[event] )             # 单位：1/1000 评分点
rating_raw    = base + event_points * tier_multiplier / 1000.0
rating        = clamp( round(rating_raw, 1), 1.0, 10.0 )
```

`role_coeff`（per 1000）：Goals +600, Assists +300, Clean Sheet +500, Saves +100, 90min Adjuster -720, Red Card -300, Yellow Card -50, Shots +30, Shots On Target +20, Key Passes +30, Passes Completed +7, Dribbles +20, Times Was Fouled +30, Crosses Completed +40, Tackles Won +40, Interceptions +50, Blocks +50, Good Goal Adder +100, Great Goal Adder +200, Decisive Goal +350, Decisive Late Goal +400, Cumulative Goal Bonus +300, Cumulative Assist Bonus +200, Mistakes Leading to Goals -300, Passes Incomplete 0。

**未确认项**：base（6.5/6.7?）、tier 分类与正负 multiplier 选取、乘除法顺序、round 精度、clamp `[1.0,10.0]`。

### 7.2 xG — RECONSTRUCTED 候选（link/S 未证实）

```
eta   = intercept + SUM( (feature_i / S) * w_i )
p_xg  = 1 / (1 + exp(-eta))          # logistic link 为合理候选，UNCONFIRMED
```

**未确认**：全局缩放 S、特征预处理/截断、link function（logistic vs 查表）、权重向量 w_i。

### 7.3 比赛动量 — RECONSTRUCTED 候选（衰减/clamp/反馈 未证实）

```
momentum += momentum_weightings_data[CBE_EVENT_TYPE][HORIZONTAL_THIRDS][VERTICAL_ZONES]
momentum *= decay_per_timeslice
momentum = clamp( momentum, min, max )
```

**未确认**：衰减因子与时间片、clamp 上下限、对场上表现/体能/士气的反馈作用。

---

## 8. 实机只读验证（PID 2436）

脚本：`verify_match_true_arith_live.py`，结果：`verify_result.json`。全部 **24 个断言通过**。

已验证：
1. 模块基址 `0x7FF9BBE50000` / 镜像大小 `0x1849A000`（ASLR 重定位）。
2. 六大虚表首项与全部 vfunc 实机 VA 与静态 RVA 一一对应（含 `MATCH_OOP_SCORING_PROVIDER` / `MATCH_WEIGHTS_PROVIDER` 各单 vfunc，及 `MATCH_MOVEMENT_DIRECTOR` 15 vfunc）。
3. 全局 `0x586B5B8` → 实机 ptr `0x7FF9C16C8D48`。
4. 7 个关键字符串只读可达且内容正确。
5. `xref` 站点 `0xC4A748` 的 `0x4DFB3D4` RIP-relative 引用字节与静态一致。
6. **代码完整性**：7 个代码区域（3 个消费位点 + 2 个提供者 vfunc0 + 2 个构造函数）实机内存字节与磁盘镜像逐字节一致。
7. 重构计算器单元测试：12/12 通过（评分 clamp 区间、xG [0,1]、动量累加/衰减/clamp 边界、确定性）。

---

## 9. 安全红线遵守

- 未附加调试器、未下断点、未挂起线程、未写内存、未全内存 dump。
- 全部实机读取通过 `t25_live_broker.py`（只读 `PROCESS_VM_READ | PROCESS_QUERY_INFORMATION`、全局文件锁 `.broker.lock` 保证单通道、单次读取 ≤16 MB、免费物理内存 <6 GB 时 watchdog 中止）。
- PID 2436 `fm.exe` 保持运行，未受干扰。

---

## 10. 置信度与局限

| 项目 | 置信度 | 依据 |
|---|---|---|
| 真实字符串 RVA (7 个) | CONFIRMED | 磁盘镜像 + 实机内存逐字节一致 |
| `xref-data`：`Calculated performance rating` → `0xC4A620` | CONFIRMED | capstone 逐指令 + xref-data |
| `xg_map`/`xg_table`/`momentum` 无直接代码引用 | CONFIRMED | 全代码段扫描无命中；间接表寻址 |
| 六大虚表 & 全部 vfunc | CONFIRMED | 实机只读读取 vtable 与 catalog 一一对应 |
| 两个提供者 vfunc 为构造函数（非算术） | CONFIRMED | 逐指令反汇编 `0x4C2DA40`/`0x4C2A2F0`/`0x4C15760`/`0x4C156D0` |
| 3 个消费位点非算术核心 | CONFIRMED | 逐指令反汇编，无内联算术常量 |
| 内联浮点常量（基础分/clamp/sigmoid/衰减） | ABSENT (CONFIRMED 无) | 全位点及 vfunc 扫描未发现 |
| 评分基础分/clamp/舍入 | UNRESOLVED | 未在原生代码隔离到算术核心 |
| xG link function / 缩放 S | UNRESOLVED | 不在 `.jsb`，代码中无内联常量 |
| 动量衰减/clamp/反馈 | UNRESOLVED | 同上 |
| `.jsb` 系数的原生乘法顺序 | RECONSTRUCTED | 由 decoded `.jsb` 重构，未独立于原生代码验证 |

**后续建议**：如需将 RECONSTRUCTED 提升为 CONFIRMED，需（1）在运行时 `.jsb` 表与原生代码之间建立交叉引用（仅允许只读，可通过内存读取 `.jsb` 加载后的常量页并与代码浮点加载站点对齐），或（2）拆解 `0x4C15760`/`0x4C156D0` 所操作对象的字段布局，找到调用它们的上游调用方，进而定位真正的评分/xG/动量求值分发点。鉴于安全红线（只读、不挂线程），此类深度追溯需在 `.jsb` 表驱动的前提下谨慎开展。

---

## 11. 文件清单

```
<fm27game>/tracks/t27_match_rating_xg_momentum_true_arith/out/
  REPORT.md
  match_true_arith_catalog.json
  verify_match_true_arith_live.py
  verify_result.json
  DONE.md
```
