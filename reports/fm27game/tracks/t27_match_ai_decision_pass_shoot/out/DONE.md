# T27-05 交付摘要 — FM27 场上 AI 决策与属性映射逆向

## 交付物（全部落盘 `tracks/t27_match_ai_decision_pass_shoot/out/`）

| 文件 | 状态 | 内容 |
|---|---|---|
| `REPORT.md` | ✅ | 全技术报告：RTTI 类族、虚表、核心函数机器码还原、属性映射、实机验证、置信度/局限 |
| `match_ai_catalog.json` | ✅ | 机器可读类族目录（17 类 + 事件结构体）、vtable/vfunc、属性名表（真实 RVA）、核心函数、字段偏移、全局单例 |
| `verify_match_ai_live.py` | ✅ | 实机只读验证脚本（OpenProcess VM_READ|QUERY，文件锁单通道，≤16 MB 单次读） |
| `verify_result.json` | ✅ | 实机验证结果：**39/39 全部通过** |
| `DONE.md` | ✅ | 本摘要 |

## 目标模块

- `game_plugin.dll`（Steam build 26797085），base `0x7FF9BBE50000`，`SizeOfImage 0x1849A000`
- `fm.exe` PID 2436（运行中，仅只读访问）

## 核心结论

### 1. RTTI 类族（来自 `rtti_all.txt`，6307 条签名，真实反汇编解析）

已确认并列出的决策相关类（含 vtable RVA / TypeDescriptor RVA / 首 vfunc）：

| 类 | vtable RVA | 首 vfunc RVA | 单例全局 RVA | 实机验证 |
|---|---|---|---|---|
| `simatch::MATCH_PLAYER` | `0x4F9FD08` | `0x2B087A0` | — | vtable 首 vfunc 入执行区 ✅ |
| `simatch::MATCH_MANAGER` | `0x4F84A98` | `0x153CE0` | — | ✅ |
| `simatch::MATCH_COORDINATOR` | `0x4E1D4E0` | `0xECC870` | `0x586B690` | ptr→vtable RVA 一致 ✅ |
| `simatch::MATCH_DECISION_PROVIDER` | —（无标准 vtable） | — | — | TypeDescriptor 存在 |
| `scoring@simatchshared::MATCH_OOP_SCORING_PROVIDER` | `0x512E1D0` | `0x4C2DA40` | — | ✅ |
| `weighted@simatch::MATCH_WEIGHTS_PROVIDER` | `0x50AAD60` | `0x4C2A2F0` | — | ✅ |
| `simatch::MATCH_MOVEMENT_DIRECTOR` | `0x520E138` | `0x1BC240` | — | ✅ |
| `simatch::FOCAL_POINT_MANAGER` | `0x50E9488` | `0x3B6E980` | — | ✅ |
| `simatchshared::TACTICAL_ROLE` | `0x4C5E6E8` | `0x323F70` | — | ✅ |
| `simatchshared::XG_SHOT_DATA` | `0x4F94388` | `0x1B6490` | — | ✅ |
| `simatch::MATCH_MOMENTUM_MANAGER` | `0x4F81D88` | `0x4C25FC0` | — | ✅ |
| `simatch::MATCH_PLAYER_RATINGS_MANAGER` | `0x50E0DA8` | `0x4C2BFF0` | — | ✅ |
| `simatchshared::MATCH_PLAYER_STATS` | `0x4E172F8` | `0x11CB40` | — | ✅ |
| `simatch::MATCH_SYSTEM` | `0x50E1640` | `0x4C2D2D0` | — | ✅ |
| `simatch::MATCH_TEAM_SELECTOR` | `0x5202418` | `0x1BC0A0` | — | ✅ |
| `simatch::MATCH` | 无独立 vtable | — | — | `play @0x35E646` |

完整 vfunc 列表见 `match_ai_catalog.json`。

### 2. 请求的类不作为独立 RTTI 存在

`MATCH_ACTION`、`PASS`、`SHOOT`、`DRIBBLE`、`TACKLE`、`CROSS`、`INTERCEPT` 在 `rtti_all.txt` 中**不存在独立的 `.?AV/.?AU` 条目**。在 FM27 simatch 中，传球/射门/盘带/抢断/拦截表现为 `MATCH_PLAYER` 内的动作枚举/决策分支以及 `MATCH_DECISION_PROVIDER` / `MATCH_WEIGHTS_PROVIDER` 内联逻辑；动作类型通过 `BALL_KICK_SAMPLE_DATA` / `PLAYER_TICK_DATA` 事件结构体携带。本目录已将最接近的决策相关类全部列出，如实标注“不存在为独立 RTTI 类”，**未做猜测性补全**。

### 3. 已还原的核心函数机器码逻辑

**`MATCH_PLAYER::accumulate_position_distance`（vtable `0x4F9FD08` vfunc[1]，RVA `0x1B6640`）— 体能/距离消耗**
```
mov rax,[rcx+0x280]          ; 状态/动作分支
movsd xmm0,[rcx+0x140]       ; 自身位置 float3
subps xmm0,xmm1              ; 与参数位置做向量差
mulps xmm0,xmm0              ; 分量平方
movshdup/addss               ; 横向归约
sqrtss xmm0,xmm1             ; 欧氏距离
mov rax,[rcx+0x1E20]
addss xmm0,[rax+0x68]        ; 累加旧距离 f32 @ +0x68
movss [rax+0x68],xmm0        ; 写回
```
还原：`dist = sqrt(Σ(pos_this−pos_arg)²)`；`stats_accumulator[this+0x1E20].distance_f32@0x68 += dist`。  
置信度 CONFIRMED（逐指令还原），static-only（需活跃比赛实例）。

**`MATCH_PLAYER::get_dword_field_0x22F0`（vfunc[4]，RVA `0x19D0`）**
```
mov eax,[rcx+0x22F0]; mov [rdx],eax; ret
```
还原：`out = this->dword_at_0x22F0`。已证实字段偏移 +0x22F0。CONFIRMED，static-only。

**动量/战术熟悉度消费（RVA `0x34B0E0`）与 xG 查表（RVA `0x348B00`）**
- 读全局 `[0x586B5B8]`（实机读到 `0x00007FF9C16C8D48`，MATCH_COORDINATOR 邻域指针）
- four-char-key switch 分派；引用 `?momentum_weightings_data` / `MOMENTUM` / `maximise_tactical_understanding` / `xg_map` / `xg_table`
- 标记 LOCATED / RECONSTRUCTED（乘法顺序、舍入、xG link function/缩放 S 未独立验证）

### 4. `MATCH_PLAYER` 属性缓存布局（已证实字段偏移）

`db::PLAYER` 属性块用属性 ID `0x0F–0x44`（0–100 内部标度）；`MATCH_MANAGER::select_eleven_players_ip @0x34F770` / `load_tactics @0x34FA25` 负责映射/拷贝。已证实偏移：
`0x00` vtable、`0x94/0x98` 统计、`0xA0/0xA8` 指针数组、`0x1278/0x1350` flags、`0x140` 位置 float3、`0x1FE8` 索引、`0x2008` bit0、`0x21F8/0x2210` 字段、`0x22F0` DWORD 属性访问器、`0x280/0x288` 子对象指针、`0x1E20(+0x68)` 累计距离 f32。

### 5. 属性名字符串表（真实 RVA，实机扫描确认）

`0x4E8Cxxx` 簇：Conditioning `0x4E8CC2D`、Acceleration `0x4E8CD2D`、Agility `0x4E8CD52`、Crossing `0x4E8CDAD`、Decisions `0x4E8CDB6`、Dribbling `0x4E8CDC0`、Composure `0x4E8CD95`、Finishing `0x4E8CDD7`、First Touch `0x4E8CDE1`、Long Shots `0x4E8CE3C`、Stamina `0x4E8CECC`、Technique `0x4E8CEEF`、Vision `0x4E8CF02`、Passing Style `0x4E8C835`。  
引擎内部计算用属性 ID，不通过字符串指针；字符串表仅供 UI/序列化。

### 6. 实机只读验证（39/39 通过）

- DLL 基址 `0x7FF9BBE50000` 与静态一致 ✅
- MATCH_COORDINATOR `0x586B690` → ptr `0xAFD2EE39C0` → vtable RVA `0x4E1D4E0` ✅
- TACTICS_MANAGER `0x586F940` → ptr `0xB0CFA66F90` → vtable RVA `0x50369F8` ✅
- MATCHDAY_MANAGER、`PLAY_FIXTURE_MANAGER` 单例 vtable 一致 ✅
- 15 个 vtable 首 vfunc 均落入 DLL 执行区 ✅
- 14 个 .rdata 属性字符串可读 ✅
- 4 个核心函数入口签名匹配 ✅
- 全局 `[0x586B5B8]` 可读 ✅

## 安全红线

未附加调试器、未下断点、未挂起线程、未写 `fm.exe` 内存、未全进程 dump。所有实机访问为 `PROCESS_VM_READ|PROCESS_QUERY_INFORMATION` 只读通道，单通道文件锁。

## 局限（如实标注，未猜测）

- `MATCH_PLAYER` 属性映射活验证与 `0x1B6640` 实例读取：当前 `fm.exe` 无活跃比赛，无实例可只读 → static-only。
- `xG` link function/特征缩放 `S`、`oop_attributes_scoring` 精确消费函数、每时片体能消耗速率常量：未隔离 → UNRESOLVED/RECONSTRUCTED。
- `MATCH_ACTION/PASS/SHOOT/DRIBBLE/TACKLE/CROSS/INTERCEPT`：非独立 RTTI 类。
