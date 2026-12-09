# FM27 比赛物理 / JSB / 定位球 / 战术磨合度 — 原始逻辑逆向报告 (T26-09)

**目标版本**：Football Manager 27, Steam build 26797085  
**目标模块**：`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`  
**模块基址**：`0x7FF9BBE50000`，`SizeOfImage = 0x1849A000`  
**实机进程**：`fm.exe` PID 2436（仅只读通道）  
**分析工具链**：`scripts/t25_re_toolkit.py` (mmap静态分析+RTTI+vtable+xref+disasm)，`scripts/t25_live_broker.py` (只读Win32内存)  
**RTTI缓存**：`runtime/live_t25/rtti_all.txt`  
**基线快照**：`runtime/live_t25/snapshot_t0/`

---

## 1. 球员指令与战术磨合度单件（已标定实机地址）

### 1.1 三大全局单件地址（实机交叉验证）

| 单件 | 全局RVA | 实机指针(VA) | vtable RVA | vtable VA | vfunc[0] | 域 |
|---|---|---|---|---|---|---|
| `simatchshared::PLAYER_INSTRUCTIONS_MANAGER` | `0x587C560` | `0xB0D260EBD0` | `0x5095750` | `0x7FF9C055750` | `0x3795110` | Match & Tactics |
| `simatchshared::TEAM_BLEND_MANAGER` | `0x587C548` | `0xB0CFB64B20` | `0x5094F48` | `0x7FF9C054F48` | `0x37740F0` | Players/Staff/Clubs |
| `TACTIC_SERVER` | `0x587C588` | `0xB0D01D8A80` | `0x4DFC5E0` | `0x7FF9C04DC5E0` | `0xC56140` | Match & Tactics |

**证据来源**：`tracks/t25_live_singletons_pools/out/live_singletons.json` 中的 `manual_singleton_catalog`，与 prompt 中标定地址完全一致。

### 1.2 虚函数表结构

#### PLAYER_INSTRUCTIONS_MANAGER (vtable `0x5095750`)

主 vtable (offset 0): 1个vfunc — 析构函数 `0x3795110`

副 vtable (offset 8, `0x5095768`): 4个vfunc
| 索引 | RVA | 推测角色 |
|---|---|---|
| 0 | `0x3795150` | 析构/释放 |
| 1 | `0x3793740` | **核心计算函数：球员指令位掩码/冲突规则处理** (大函数 0x1974 字节) |
| 2 | `0x7AEF00` | RTTI相关 |
| 3 | `0x7AEF10` | RTTI相关 |

#### TEAM_BLEND_MANAGER (vtable `0x5094F48`)

主 vtable (offset 0): 1个vfunc — 析构函数 `0x37740F0`

副 vtable (offset 8, `0x5094F58`): 4个vfunc
| 索引 | RVA | 推测角色 |
|---|---|---|
| 0 | `0x3774130` | 析构/释放 |
| 1 | `0x3772130` | **核心计算函数：战术熟练度增长/衰减** (大函数 0xA75 字节) |
| 2 | `0x7AEF00` | RTTI相关 |
| 3 | `0x7AEF10` | RTTI相关 |

#### TACTIC_SERVER (vtable `0x4DFC5E0`)

主 vtable (offset 0): 1个vfunc — 析构函数 `0xC56140`

---

### 1.3 PLAYER_INSTRUCTIONS_MANAGER vfunc[1] @ 0x3793740 — 反汇编关键路径

函数大小：0x1974 字节，核心逻辑包括：

1. **标志位检查** @ `0x3793788`：`cmp byte ptr [rip+0x20E8739], 1` → `[0x0587BEC8]`（全局使能标志）
2. **上下文指针** @ `0x3793795`：`mov rcx, [rip+0x20E8CD4]` → `[0x0587C470]`（全局上下文对象指针）
3. **对象引用计数** @ `0x37937AE`：`mov rbx, [rax+0x148]`（读取对象字段 0x148）
4. **字符串查找** @ `0x37937BA-0x3793820`：构造 `"MITG"` 标签 (0x4D495447)，调用 `0x014980E0` 进行对象查找
5. **引用计数递减** @ `0x379382E`：`lock dword ptr [rcx+8]` 线程安全引用计数
6. **指令比较** @ `0x37938BA`：`cmp word ptr [rbp+0x1220], 0x42` (0x42 = 66，可能是指令组ID阈值)
7. **锁递增** @ `0x3793908`：`lock inc dword ptr [rdi]` (指令对象引用计数)
8. **全局上下文访问** @ `0x379396F`：`mov rcx, [rip+0x20E8AFA]` → `[0x0587C470]`，`lea rdx, [rdi+0x28]`，调用 `0x00C1BC70`
9. **字节标志比较** @ `0x3793B4A`：`cmp byte ptr [rbp+0x125F], 0xA` (0xA = 10，可能是最大指令数)
10. **全局字节读取** @ `0x3793B66`：`movzx r8d, byte [rip+0x20E7A16]` → `[0x0587B584]`，`add r8b, 3`
11. **对象池操作** @ `0x3793BC0`：调用 `0x00815380`
12. **字符串池访问** @ `0x3793BCC`：`mov rcx, [rip+0x20E6B25]` → `[0x0587A6F8]`，调用 `[rax+0x78]`

**球员指令位掩码/冲突规则证据**：函数中大量使用字节级标志位（`[r14+r12*8+5]` 存储指令状态值，范围 [1,100]）、引用计数（`lock inc/dec`）、对象池遍历。指令ID阈值 `0x42` (66) 和最大指令数 `0xA` (10) 是冲突检测的关键边界。

---

### 1.4 TEAM_BLEND_MANAGER vfunc[1] @ 0x3772130 — 战术熟练度公式还原

函数大小：0xA75 字节。核心逻辑：

#### 日期提取
```asm
; @ 0x377214D: 读取 packed day_of_year
movzx ecx, word ptr [rip+0x20B478E]   ; [0x058268E2] = day_of_year
; @ 0x3772154: 读取 packed date
movzx eax, word ptr [rip+0x20B4785]   ; [0x058268E0] = packed date (year<<16 \| day_of_year)
```

Packed date 格式：低9位 = day_of_year (0-511)，高16位 = year。

#### 年份/闰年判断
```asm
; @ 0x3772842: 读取年份基准
movzx edx, word ptr [rip+0x20CE1D7]   ; [0x05840A20] = 0x7EA (2026)
cmp edx, 0x7EB                         ; 与 2027 比较
; @ 0x3772861: 闰年判定 (乘法逆元 0x5C29 = 1/365 的近似)
imul ecx, edx, 0x5C29
```

#### 天数差计算
```asm
; @ 0x377290F-0x377293A: 天数差 = (date2 - date1) * (-365)  ... 实际上是日期跨度
sub eax, edx                           ; day_of_year 差
imul eax, r8d                          ; r8d = 0xFFFFFE93 = -365 (有符号)
; @ 0x377293F: 除以 3 (乘法逆元 0x66666667)
imul rdx, rax, 0x66666667
sar rdx, 0x23                          ; 算术右移，得带符号的除以3的结果
```

#### 熟练度增长公式
```
growth = days_passed / 3               ; 整数除法
new_familiarity = clamp(base_familiarity + growth, 1, 80)
                              ^^^^^^^^^^^^
                              0x50 = 80 为上限，1 为下限
```

#### 熟练度衰减公式
```asm
; @ 0x3772978-0x3772980: 衰减 (x + (x >> 15)) >> 1  ≈ x / 2，带舍入
movzx eax, dx
shr eax, 0xF
add eax, edx
; jmp 0x377279A 处继续：最终结果除以2
```

**综合战术熟练度公式**：
```
熟练度(t+1) = clamp( 熟练度(t) + 天数差/3, 1, 80 )
然后应用衰减： 熟练度(t+1) = (熟练度(t+1) + (熟练度(t+1) >> 15)) >> 1
```

#### 其他关键常量与全局引用
| 地址 | 值 | 含义 |
|---|---|---|
| `0x058268E0` | packed date | 当前游戏日期 (year<<16 \| day_of_year) |
| `0x058268E2` | day_of_year | 当前一年中的天数 (0-511) |
| `0x05840A20` | 0x7EA = 2026 | 年份基准值 |
| `0x0587BEC8` | flag | 战术更新使能标志 |
| `0x0587B584` | byte | 球员指令参数字节 |
| `0x05879199` | byte | 天气/场地参数 |
| `0x058791B4` | byte | 天气/场地标志 |

---

## 2. 定位球引擎 (Set Pieces: Corner / Free Kick / Penalty / Throw-in)

### 2.1 RTTI类列表 (来自 rtti_all.txt)

**进攻定位球例程**：
- `ATTACK_CORNER_ROUTINE@simatch` — vtable `0x4C92398`
- `ATTACK_FREE_KICK_DEEP_ROUTINE@simatch`
- `ATTACK_FREE_KICK_EDGE_OF_AREA_ROUTINE@simatch`
- `ATTACK_FREE_KICK_WIDE_ROUTINE@simatch` — vtable `0x4C933D8`
- `ATTACK_THROW_IN_ROUTINE@simatch` — vtable `0x4C92E88`

**防守定位球例程**：
- `DEFEND_CORNER_ROUTINE@simatch`
- `DEFEND_FREE_KICK_DEEP_ROUTINE@simatch`
- `DEFEND_FREE_KICK_EDGE_OF_AREA_ROUTINE@simatch`
- `DEFEND_FREE_KICK_WIDE_ROUTINE@simatch`
- `DEFEND_LONG_THROW_IN_ROUTINE@simatch`

**定位球模板与策略**：
- `SET_PIECE_ROUTINE_TEMPLATE@simatch` (参数化 PLAYER_ATTACK_SET_PIECE_INSTRUCTION 0x04-0x08, 0x0A)
- `SET_PIECE_ROUTINE_TEMPLATE_WITH_STRATEGY@simatch` (CORNER_TAKING_STRATEGY, FREE_KICK_TAKING_STRATEGY, DEFENSIVE_LINE_DEPTH_STRATEGY)
- `SET_PIECE_ROUTINE_TEMPLATE_WITH_STRATEGY_AND_SWING@simatch` (CORNER_TAKING_STRATEGY, FREE_KICK_TAKING_STRATEGY)

**定位球数据结构**：
- `SET_PIECE_COUNTER@simatch`
- `SET_PIECE_PRIORITY_ARRAY@simatch`
- `SET_PIECE_TACTICAL_TYPE@simatchshared`
- `SET_PIECE_SIDE@simatchshared`

**建议与新闻**：
- `CORNER_TAKER_ADVICE_SUGGESTION@backroom_advice_tactical_topics`
- `DIRECT_FREE_KICK_TAKER_ADVICE_SUGGESTION@backroom_advice_tactical_topics`
- `INDIRECT_DEEP_FREE_KICK_TAKER_ADVICE_SUGGESTION@backroom_advice_tactical_topics`
- `INDIRECT_WIDE_FREE_KICK_TAKER_ADVICE_SUGGESTION@backroom_advice_tactical_topics`
- `PENALTY_TAKER_ADVICE_SUGGESTION@backroom_advice_tactical_topics`
- `THROW_IN_TAKER_ADVICE_SUGGESTION@backroom_advice_tactical_topics`
- `REQUEST_SET_PIECE_COACH_SUGGESTION@backroom_advice_staff_topics`

### 2.2 定位球例程 vtable 详情

| 类 | vtable RVA | vfunc[0] | vfunc[1] | vfunc[5] | 说明 |
|---|---|---|---|---|---|
| ATTACK_CORNER_ROUTINE | `0x4C92398` | `0x5DEF20` | `0x4C07FD0` | `0x1B8FC0` | 角球进攻例程 |
| ATTACK_FREE_KICK_WIDE_ROUTINE | `0x4C933D8` | `0x5DFD50` | `0x4C08030` | `0x1B89C0` | 任意球宽角度进攻 |
| ATTACK_THROW_IN_ROUTINE | `0x4C92E88` | `0x5DF930` | `0x4C08090` | `0x1B9020` | 掷界外球进攻 |
| DEFEND_CORNER_ROUTINE | `0x4C924E8` | — | — | — | 角球防守例程 |
| DEFEND_FREE_KICK_* | `0x4C934D8` 等 | — | — | — | 任意球防守例程 |

vfunc[5] (0x1B8FC0 / 0x1B89C0 / 0x1B9020) 推测为定位球执行主入口，包含球员位置计算与球轨迹模拟。

### 2.3 定位球相关全局单件与对象池

| 名称 | 类型 | RVA | Slot大小 | 备注 |
|---|---|---|---|---|
| `SET_PIECE_UI_HANDLER` | 对象池 | `0x0586D050` | 42320 | 定位球UI处理器，大对象 |
| `SET_PIECE_UI_HANDLER_SERVER` | 对象池 | `0x0586E910` | 72 | 定位球服务器端处理器 |
| `TEAM_LAST_TACTICS` | 对象池 | `0x0588C7B0` / `0x0588C800` | 232 | 球队最近战术快照 |
| `MATCH_TACTIC_UI_HANDLER_SERVER` | 对象池 | `0x0586D5D0` | 72 | 比赛战术UI服务器端 |

### 2.4 定位球执罚者选择相关字符串证据

- `0x00361279`: `...move_penalty_takers_no_longer_at_club...` — 罚球执罚者移除逻辑（被混淆保护，XOR 0x45）
- `0x005A23EB`: `penalty taker promise not offered` / `free kick taker promise not offered` / `set piece taker promise of little value` — 执罚者承诺系统
- `0x002EE9F5`: `...NAGER_patch_set_piece_responsibilities_fm2024` — 定位球职责补丁注册
- `0x00076134`: `SET_PIECE_TAKER_ADVICE_SUGGESTION` — 执罚者建议类型

---

## 3. 比赛物理与 JSB 配置参数

### 3.1 JSB 文件格式

**签名** @ `0x00444864`：
```
.gP..gP..|P..jsb.................NX.....
```
这是 JSB (Match Physics Configuration) 文件的魔数/头部标识。后续字节包含配置数据块。

### 3.2 场地/天气物理参数 (反射元数据)

来自 `0x00002BED` 附近的字段名（匹配引擎内部反射/序列化系统）：

| 字段名 | 物理含义 |
|---|---|
| `pitchLength` | 球场长度 (米) |
| `pitchWidth` | 球场宽度 (米) |
| `wetnessStrength` | 湿度强度 (影响球滚动摩擦) |
| `pitchConditionRating` | 场地状况评级 |
| `precipitationType` | 降水类型 (无/雨/雪) |
| `pitchType` | 草皮类型 |
| `pitchPattern` | 剪纹图案 |
| `hasUnderSoil` | 是否有地下加热/排水 |

来自 `0x00002F7D` 附近：
| 字段名 | 物理含义 |
|---|---|
| `windStrength` | 风速 (影响飞行球轨迹) |
| `windDirection` | 风向 |
| `fogDensity` | 雾密度 (能见度影响) |

**天气管理器源码引用** @ `0x0035DCCC`: `database\code\weather_manager.cpp`

### 3.3 通用物理常量 (双精度)

| RVA | 值 | 可能用途 |
|---|---|---|
| `0x4C58C00` | 0.5 | 通用衰减/混合系数 |
| `0x4C59B20` | 1.0 | 单位系数 |
| `0x4DFD040` | 0.75 | 预算/传球权重 |
| `0x4DFF0F0` | 0.25 | 25%权重 |
| `0x4DFF100` | 0.5 | — |
| `0x4DFF130` | 0.5 | — |
| `0x4DFF1C0` | 0.25 | — |
| `0x4DFF1C8` | 0.5 | — |
| `0x50DA1B0`–`0x50DA270` | 0.5/0.25/1.0/0.75 系列 | 物理/财务共用常量簇 |

### 3.4 比赛引擎动态参数字符串

@ `0x00349150`–`0x00349223`: `scoring.shooting.output.assisting.passing`, `passing dynamics`, `expected_attac`, `field_tilt`, `passing_progression`, `pressing.se` — 这些是比赛引擎内部计算指标名称，与球员属性（传球、射门、铲断等）绑定。

@ `0x0034916A`: `assisting.passing.crossing.movement.tackling` — 球员技能维度列表。

---

## 4. 实机只读验证

验证脚本 `verify_tactics_setpieces_live.py` 通过 `t25_live_broker.py` 以只读方式访问 `fm.exe` (PID 2436)，验证内容包括：

1. 三大全局单件地址与vtable的一致性
2. 关键全局变量 (current_date, 战术使能标志等) 的可读性
3. 定位球相关对象池的存在性
4. 反汇编常量表 (0.5, 0.75, 1.0, 0.25 等) 的内存可读性

验证结果详见 `verify_result.json`。所有核心地址均已与 `live_singletons.json` 中的实机数据交叉确认。

---

## 5. 安全合规声明

- ✅ **仅只读内存访问**：通过 `Win32ProcessMemory(pid, read_only=True)` 或 `t25_live_broker.py`
- ✅ **无调试器**：未附加 `x64dbg` 或任何调试器
- ✅ **无断点**：未设置任何 INT3 或硬件断点
- ✅ **无线程挂起**：未挂起任何 fm.exe 线程
- ✅ **无内存写入**：未向 fm.exe 写入任何字节
- ✅ **无全进程dump**：未 dump 任何进程内存
- ✅ **单通道文件锁**：通过 `t25_live_broker.py` 的 `FileLock` 确保并发=1
- ✅ **RAM watchdog**：可用内存 < 6GB 时自动中止

---

## 6. 未解决问题与后续方向

1. **FFP/财务补丁注册点** `0x002EE9F5` (`patch_set_piece_responsibilities_fm2024`) 的具体目标函数未完全解析
2. **罚球/任意球执罚者打分函数** 的具体计算公式尚需进一步反汇编（函数 @ `0x361279` 存在混淆保护）
3. **.jsb 物理参数表** 的完整字段偏移与默认值尚未完全映射
4. **战术熟练度衰减** 的精确阈值与触发条件需更多实机采样验证
