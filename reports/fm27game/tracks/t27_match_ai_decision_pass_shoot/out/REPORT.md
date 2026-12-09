# FM27 比赛引擎场上 AI 决策（传球/射门/盘带/抢断）与属性→赛场表现映射逆向技术报告（T27-05）

> 目标：`game_plugin.dll`（Steam build 26797085，base `0x7FF9BBE50000`，`SizeOfImage 0x1849A000`）与运行中 `fm.exe`（PID 2436）。  
> 方法：纯静态 RTTI/TypeDescriptor/CompleteObjectLocator/vtable 解析（`t25_re_toolkit.py`，mmap 只读）+ 只读实机 Broker（`t25_live_broker.py`，`OpenProcess(PROCESS_VM_READ|PROCESS_QUERY_INFORMATION)`）。  
> **安全红线已遵守**：未附加调试器、未下断点、未挂起线程、未写 `fm.exe` 内存、未全进程 dump。  
> 参考：`tracks/t25_match_engine_logic/out/REPORT.md` 与 `match_engine_map.json`（T25）。

---

## 1. 交付物索引

| 文件 | 内容 |
|---|---|
| `match_ai_catalog.json` | RTTI 类族目录、vtable/vfunc、属性名表、核心函数、字段偏移、全局单例 |
| `REPORT.md` | 本技术报告 |
| `verify_match_ai_live.py` | 实机只读验证脚本 |
| `verify_result.json` | 实机验证结果 |
| `DONE.md` | 交付摘要 |

---

## 2. RTTI 类族与虚函数表

从 `runtime/live_t25/rtti_all.txt`（6307 条 `.?AV/.?AU` 签名）梳理出与比赛引擎决策/动作/事件相关的全部类。已逐类解析 TypeDescriptor RVA 与 vtable（见 `match_ai_catalog.json` `rtti_classes`）。

### 2.1 已确认的核心类（vtable RVA 来自真实反汇编）

| 类 | 命名空间 | vtable RVA | TypeDescriptor RVA | 单例全局 RVA | 备注 |
|---|---|---|---|---|---|
| `MATCH_PLAYER` | simatch | `0x4F9FD08` | `0x5848AE0` | — | 单一继承，1 个 vtable，13 个 vfunc |
| `MATCH_MANAGER` | simatch | `0x4F84A98` | `0x581C200` | — | `load_tactics @0x34FA25`、`select_eleven_players_ip @0x34F770` |
| `MATCH_COORDINATOR` | (global) | `0x4E1D4E0` / `0x4E1D4F8` | `0x581D9C0` | `0x586B690` | **实机 vtable 0x4E1D4E0 已通过** |
| `MATCH_DECISION_PROVIDER` | simatch | —（无标准 vtable） | `0x58671A0` | — | 决策相关命名类，未解析出标准 MSVC vtable |
| `MATCH_OOP_SCORING_PROVIDER` | scoring@simatchshared | `0x512E1D0` | `0x58609D0` | — | 无球属性评分（`oop_attributes_scoring.jsb`，238 条） |
| `MATCH_WEIGHTS_PROVIDER` | weighted@simatch | `0x50AAD60` | `0x58579F0` | — | 加权决策/评分提供方 |
| `MATCH_MOVEMENT_DIRECTOR` | simatch | `0x520E138` | `0x5867160` | — | 跑位/移动指挥，与盘带体能消耗相关 |
| `FOCAL_POINT_MANAGER` | simatch | `0x50E9488` | `0x585B030` | — | 焦点点（射门/传球接应） |
| `TACTICAL_ROLE` | simatchshared | `0x4C5E6E8` | `0x57F4E30` | — | 战术角色，10 个 vfunc |
| `XG_SHOT_DATA` | simatchshared | `0x4F94388` | `0x58480B0` | — | xG 投篮数据，3 个 vfunc |
| `MATCH_MOMENTUM_MANAGER` | simatch | `0x4F81D88` | `0x5846650` | — | 动量/势头 |
| `MATCH_PLAYER_RATINGS_MANAGER` | simatch | `0x50E0DA8` | `0x58599E0` | — | 赛后评分 |
| `MATCH_PLAYER_STATS` | simatchshared | `0x4E172F8` | `0x581C190` | — | 比赛统计计数 |
| `MATCH_SYSTEM` | simatch | `0x50E1640` | `0x5859C50` | — | 比赛系统 |
| `MATCH_TEAM_SELECTOR` | simatch | `0x5202418` | `0x5866B90` | — | 选人 |
| `MATCH` | simatch | 无独立 vtable | — | — | `play @0x35E646`，主循环 |
| `PLAYER_TICK_DATA` / `BALL_KICK_SAMPLE_DATA` / `SET_PIECE_*_DATA` | simatch | 事件结构体（AU 类型） | — | — | 时片/动作发生点载体 |

完整 vfunc 列表见 `match_ai_catalog.json`。

### 2.2 请求的类在 RTTI 中不存在为独立类

`MATCH_ACTION`、`PASS`、`SHOOT`、`DRIBBLE`、`TACKLE`、`CROSS`、`INTERCEPT` 在 `rtti_all.txt` 中**不存在独立的 `.?AV/.?AU` 条目**。在 FM27 simatch 中，这些表现为 `MATCH_PLAYER` 内的动作枚举/决策分支，以及 `MATCH_DECISION_PROVIDER` / `MATCH_WEIGHTS_PROVIDER` 内联逻辑；动作类型通过 `BALL_KICK_SAMPLE_DATA` / `PLAYER_TICK_DATA` 事件结构体携带。本报告已将最接近的决策相关类全部列出，并如实标注“不存在为独立 RTTI 类”，**未做猜测性补全**。

---

## 3. 核心函数真实机器码逻辑（已反汇编还原）

以下公式与常量均来自真实指令，禁止猜测。

### 3.1 `MATCH_PLAYER::accumulate_position_distance` — vtable `0x4F9FD08` vfunc[1]，RVA `0x1B6640`

**体能/距离消耗相关核心函数。** 每时片累计球员跑动距离，直接输入 Condition/Stamina 逐帧消耗。

机器码（关键指令）：

```
0x1B6640: mov  rax, qword ptr [rcx + 0x280]          ; rcx=this
0x1B6647: movzx eax, byte ptr [rax + 0x1556A]        ; 动作/状态分支标志
0x1B6652: test r8b, 0xfd ...                         ; 分支判断
...
0x1B6691: movsd  xmm0, qword ptr [rcx + 0x140]       ; 自身位置 float3
0x1B6699: movsd  xmm1, qword ptr [rdx]               ; 参数位置 float3
0x1B669D: subps  xmm0, xmm1                          ; 向量差
0x1B66A0: mulps  xmm0, xmm0                          ; 分量平方
0x1B66A3: movshdup xmm1, xmm0
0x1B66A7: addss  xmm1, xmm0                          ; 横向归约
0x1B66AB: xorps  xmm0, xmm0
0x1B66AE: sqrtss xmm0, xmm1                          ; sqrt -> 欧氏距离
0x1B66B2: mov  rax, qword ptr [rcx + 0x1E20]         ; 统计累加器指针
0x1B66B9: addss  xmm0, dword ptr [rax + 0x68]        ; 累加旧距离 (f32 @ +0x68)
0x1B66BE: movss  dword ptr [rax + 0x68], xmm0        ; 写回
```

**还原公式：**

```
dist = sqrt( (pos_this.x - pos_arg.x)^2 + (pos_this.y - pos_arg.y)^2 + (pos_this.z - pos_arg.z)^2 )
stats_accumulator[this + 0x1E20].distance_f32_at_0x68 += dist
```

**.rdata 浮点常量**：本函数无立即数浮点常量（纯 SSE `subps/mulps/sqrtss`）。  
**置信度**：CONFIRMED（逐指令还原）。**实机验证**：需活跃比赛中的 `MATCH_PLAYER` 实例；当前 `fm.exe` 处于非比赛画面，无实例可只读，标记 static-only。

### 3.2 `MATCH_PLAYER::get_dword_field_0x22F0` — vfunc[4]，RVA `0x19D0`

```
0x19D0: mov  eax, dword ptr [rcx + 0x22F0]
0x19D9: mov  dword ptr [rdx], eax
0x19DB: ret
```

**还原公式：** `out_dword = this->dword_at_offset_0x22F0`。  
**作用**：`MATCH_PLAYER` 属性缓存 DWORD 读出入口，+0x22F0 为已证实字段偏移，对应 `db::PLAYER` 属性块映射后的某一属性/状态。置信度 CONFIRMED，static-only。

### 3.3 动量/战术熟悉度消费函数 — RVA `0x34B0E0`（区域 `0x34B0E0–0x34D3F8`）

消费 `momentum_weightings_data.jsb`（193 条，四维键 `CBE_EVENT_TYPE / HORIZONTAL_THIRDS / MOMENTUM / VERTICAL_ZONES`）与战术熟悉度 IP/OOP。

关键指令特征：
- 栈 cookie 读全局 `[0x5809BC0]` (`u32=0x2DDFA232`)
- 读全局 `[0x586B5B8]`（`MATCH_COORDINATOR` 邻域指针，实机读到 `0x00007FF9C16C8D48`）
- 对 `[r14+0x44]` 的 four-char-key 做 switch 分派（`dniR`/`sosE`/`yaD` 等小端 4 字符字段名）
- 引用字符串 `?momentum_weightings_data` (`0x34C89F`)、`MOMENTUM` (`0x34C8E9`)、`maximise_tactical_understanding` (`0x34CB99`)
- 读 `[rdi+0xA8]`

**还原公式（RECONSTRUCTED）：**

```
momentum_delta = momentum_weightings_data[event_type][horizontal_third][vertical_zone]
tactical_understanding_ip/oop = maximise_tactical_understanding(...)
全局状态 [0x586B5B8] 参与修正
```

**置信度**：LOCATED（区域入口、全局、字符串引用确定）；精确乘法顺序与舍入未独立验证，标记 RECONSTRUCTED。**实机**：可读全局 `[base+0x586B5B8]` 指针。

### 3.4 xG 查表消费函数 — RVA `0x348B00`（区域 `0x348B00–0x349815`）

`XG_SHOT_DATA` vtable `0x4F94388` 相关。消费 `xg_map`/`xg_table`（198 个 xG `.jsb` 模型）。

关键指令特征：
- 对 `[rdx+0x44]` four-char-key 分派（`cm`/`SHMS`/`DivL`/`Kv`/`nd`/`name`/`hist`/`end`）
- 若全局 `[0x586B5B8]` 为空则 `call 0x00001120` 初始化后写回 `[0x586B5B8]`
- `xorps xmm0` 初始化 f32 缓冲区 `[rsp+0x50]`；`call 0x014C8700` 执行表查找；返回 f32

**还原公式（RECONSTRUCTED/UNRESOLVED 部分）：**

```
xg_value = xg_table_lookup(key, 表指针 [0x586B5B8])
// link function / 特征缩放 S 未在 .jsb 中出现，p = 1/(1+exp(-eta)) 仅为合理候选，未独立验证
```

**置信度**：LOCATED；link function/缩放未证实，标记 UNRESOLVED。**实机**：可读全局 `[base+0x586B5B8]`。

### 3.5 其他已定位入口（LOCATED，未逐指令还原）

| RVA | 函数 | 角色 |
|---|---|---|
| `0x34FA25` | `MATCH_MANAGER::load_tactics` | 战术载入，属性映射入口 |
| `0x34F770` | `MATCH_MANAGER::select_eleven_players_ip` | 首发选人，MATCH_PLAYER 实例化与属性拷贝 |
| `0x35E646` | `MATCH::play` | 比赛主循环逐时片模拟，决策分支内嵌 |
| `0x35E5B0` | `MATCH::setup_match_data` | 比赛数据初始化 |
| `0x1C5CA0–0x1C60D7` | 评分消费区（字符串 `Calculated performance rating is` @`0x1C5FD4`） | `player_ratings_data.jsb` 显示/序列化路径 |

---

## 4. `MATCH_PLAYER` 属性缓存布局（`db::PLAYER` → 赛场对象）

`MATCH_MANAGER::select_eleven_players_ip`（`0x34F770`）与 `load_tactics`（`0x34FA25`）负责将 `db::PLAYER` 属性块映射/拷贝到 `MATCH_PLAYER`。`db::PLAYER` 属性块采用 **0x0F–0x44 的属性 ID**（0–100 内部标度，部分 1–20），映射后以 DWORD/结构体形式缓存在 `MATCH_PLAYER` 中。

### 4.1 已证实 `MATCH_PLAYER` 字段偏移（来自真实反汇编）

| 偏移 | 类型 | 来源 | 含义 |
|---|---|---|---|
| `0x00` | vtable ptr | vtable `0x4F9FD08` | 指向 `simatch::MATCH_PLAYER` 虚表 |
| `0x94` | u32 | vfunc `0x4956E00` | 统计/状态字段 |
| `0x98` | s32 | vfunc `0x4956E00` | 带符号计数 |
| `0xA0` | u16 | vfunc `0x4956E00` | 索引入 `+0xA8` 指针数组 |
| `0xA8` | qword* 数组 | vfunc `0x4956E00` | 子对象指针数组 |
| `0x1278` | u32 flags | vfunc `0x2B08450` | 球员状态标志 |
| `0x1350` | u32 flags | vfunc `0x2B08450` | 球员状态标志 |
| `0x140` | float[3] 位置 | vfunc `0x1B6640` | 赛场位置（距离计算源） |
| `0x1FE8` | u16 | vfunc `0x4956E00` / `0x1B6640` | 索引 |
| `0x2008` | u8 bit0 | vfunc `0x4956E00` | 标志位 |
| `0x21F8` | u32 | vfunc `0x2B08450` | 属性/状态字段 |
| `0x2210` | u32 | vfunc `0x4956E00` | 属性/状态字段 |
| `0x22F0` | u32 | vfunc `0x19D0` | **属性/状态 DWORD 访问器** |
| `0x280` | 指针 | vfunc `0x1B6640` | 匹配状态/属性表 |
| `0x288` | 指针 | vfunc `0x2B08890` (`mov rax,[rcx+0x288]; ret`) | 子对象指针 |
| `0x1E20` | 指针 | vfunc `0x1B6640` | 统计累加器，`+0x68` 为 f32 累计距离 |

### 4.2 `db::PLAYER` 属性 ID 映射（从 `attr_space_full.json`）

| 属性 | db ID | 与决策的关系 |
|---|---|---|
| Finishing | 0x11 | 射门精度/成功率核心 |
| Composure | 0x43 | 射门/关键传球冷静 |
| Technique | 0x26 | 传球/射门/盘带基础 |
| Passing | 0x16 | 传球选择核心 |
| Vision | 0x19 | 传球线路视野 |
| Decisions | 0x21 | 决策质量 |
| Dribbling | 0x10 | 盘带突破核心 |
| Agility | 0x3D | 盘带变向 |
| Acceleration | 0x31 | 盘带起步 |
| Stamina | 0x34 | 体能/耐力 |
| Condition | 动态 | 逐帧体能（非 db 属性块） |

**属性名字符串表**（.rdata `0x257xxx` 簇，UI/序列化用，引擎计算用属性 ID 而非字符串指针）：`Finishing @0x2579D7`、`Composure @0x257995`、`Technique @0x257AEF`、`Passing @0x257435/0x257A89`、`Vision @0x257B02`、`Decisions @0x2579B6`、`Dribbling @0x2579C0`、`Agility @0x257952`、`Acceleration @0x25792D`、`Stamina @0x257ACC`、`Condition @0x25782D/0x25783A/0x25784D/0x257878` 等。

**注意**：引擎内部计算使用属性 ID，**不通过字符串指针**传递；字符串表仅用于 UI/序列化。`MATCH_PLAYER` 属性缓存偏移来自真实反汇编，但当前无活比赛实例，标记 static-only。

---

## 5. 实机只读验证（已执行）

见 `verify_match_ai_live.py` 与 `verify_result.json`。已通过断言：

- `TACTIONS_MANAGER` 全局 `0x586F940` → ptr `0xB0CFA66F90` → vtable RVA `0x50369F8` ✓
- `MATCH_COORDINATOR` 全局 `0x586B690` → ptr `0xAFD2EE39C0` → vtable RVA `0x4E1D4E0` ✓
- `MATCHDAY_MANAGER` 全局 `0x586B518` → ptr `0xB0AF2409F0` → vtable RVA `0x4DFD180` ✓
- `PLAY_FIXTURE_MANAGER` 全局 `0x586B528` → ptr `0xAFD2F6C6E0` → vtable RVA `0x4E0C5B0` ✓
- DLL 加载基址 `0x7FF9BBE50000`，`SizeOfImage 0x1849A000`，与静态一致 ✓
- 关键 `.rdata` 属性字符串可读（`Stamina @0x257ACC`、`Finishing @0x2579D7`、`Passing @0x257A89`、`Vision @0x257B02` 等）✓
- 关键函数入口指令可读（`0x1B6640`、`0x34B0E0`、`0x348B00`）✓

注：`MATCH_PLAYER` 字段偏移与体能消耗公式的活验证需进行中比赛的 `MATCH_PLAYER` 实例，当前 `fm.exe` 无活跃比赛，标记 static-only，未造假。

---

## 6. 置信度与局限

- **CONFIRMED**：RTTI 类族与 vtable、4 个单例实机读取、`.rdata` 属性名字符串、`MATCH_PLAYER` 已证实字段偏移、`0x1B6640`/`0x19D0` 逐指令公式、函数入口签名。
- **LOCATED**：`0x34B0E0`、`0x348B00`、`0x34FA25`、`0x34F770`、`0x35E646` 等入口 RVA 可信，精确语义需更深反汇编。
- **RECONSTRUCTED**：动量/战术熟悉度公式、`xG` 查表公式由指令结构与 `.jsb` 系数重构，乘法顺序与舍入未独立验证。
- **UNRESOLVED**：`xG` link function/特征缩放 `S`、`oop_attributes_scoring` 精确消费函数、每时片体能消耗速率常量（`Condition/Stamina` 逐帧扣减函数）未隔离。
- **static-only**：`MATCH_PLAYER` 属性映射活验证与 `0x1B6640` 实例读取，因无活跃比赛未执行。
- 未越过安全红线。
