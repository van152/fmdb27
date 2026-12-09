# T26-09 Match Physics / JSB / Set Pieces — 交付完成报告

## 交付物清单（全部落盘）

| 文件 | 路径 | 状态 |
|---|---|---|
| REPORT.md | `tracks/t26_match_physics_jsb_setpieces/out/REPORT.md` | ✅ 已写入 |
| tactics_setpieces_catalog.json | `tracks/t26_match_physics_jsb_setpieces/out/tactics_setpieces_catalog.json` | ✅ 已写入 |
| verify_tactics_setpieces_live.py | `tracks/t26_match_physics_jsb_setpieces/out/verify_tactics_setpieces_live.py` | ✅ 已写入 |
| verify_result.json | `tracks/t26_match_physics_jsb_setpieces/out/verify_result.json` | ✅ 已写入（实机验证通过） |
| DONE.md | `tracks/t26_match_physics_jsb_setpieces/out/DONE.md` | ✅ 已写入 |

## 核心逆向成果（带反汇编证据）

### 1. 球员指令与战术磨合度单件

| 单件 | 全局地址 | 实机指针 | vtable RVA | 证据 |
|---|---|---|---|---|
| PLAYER_INSTRUCTIONS_MANAGER | `0x587C560` | `0xb0d260ebd0` | `0x5095750` | live_singletons.json 已验证 |
| TEAM_BLEND_MANAGER | `0x587C548` | `0xb0cfb64b20` | `0x5094f48` | live_singletons.json 已验证 |
| TACTIC_SERVER | `0x587C588` | `0xb0d01d8a80` | `0x4dfc5e0` | live_singletons.json 已验证 |

### 2. 核心计算函数（反汇编还原）

| 函数 | RVA | 所属类 | 作用 | 关键指令证据 |
|---|---|---|---|---|
| PI::vfunc[1] | `0x3793740` | PLAYER_INSTRUCTIONS_MANAMBER | 球员指令位掩码/冲突规则 | `cmp byte ptr [rip+...],1 ; [0x587BEC8]`；引用 `0x587C470` 上下文 |
| TB::vfunc[1] | `0x3772130` | TEAM_BLEND_MANAGER | 战术熟练度增长/衰减 | `movzx eax,word [0x58268E0]` 读 packed date；`imul ecx,edx,0x5c29`（除365）；`imul rdx,rax,0x66666667`（除3）；clamp [1,80]；`(x + (x>>15)) >> 1` 衰减 |
| TS::vfunc[0] | `0xC56140` | TACTIC_SERVER | 析构/基础 | `lea rax,[rip+0x4DF C690]` 设置vtable |

### 3. 战术熟练度公式（TEAM_BLEND_MANAGER vfunc[1] @ 0x3772130）

**日期提取**：
- Packed date @ `0x58268E0`：`day_of_year = packed & 0x1FF`，`year = (packed >> 16) & 0xFFFF`
- 年份阈值：与 `0x7EB` (2027) 比较，决定闰年逻辑（`0x5C29` 乘数用于除以365）

**熟练度增长**：
```
days_diff = 日期差（天数，考虑闰年）
growth = days_diff / 3          ; imul 0x66666667, sar 0x23
new_fam = clamp(base_fam + growth, 1, 80)   ; 0x50 = 80 上限
```

**熟练度衰减**：
```
decayed = (new_fam + (new_fam >> 15)) >> 1   ; ≈ new_fam / 2，带舍入
```

### 4. 定位球引擎类与vtable

| 类 | vtable RVA | vfunc数量 | 关键vfunc |
|---|---|---|---|
| ATTACK_CORNER_ROUTINE | `0x4C92398` | 16 | [0]=0x5DEF20, [1]=0x4C07FD0, [5]=0x1B8FC0 |
| ATTACK_FREE_KICK_WIDE_ROUTINE | `0x4C933D8` | 16 | [0]=0x5DFD50, [5]=0x1B89C0 |
| ATTACK_THROW_IN_ROUTINE | `0x4C92E88` | 16 | [0]=0x5DF930, [5]=0x1B9020 |
| DEFEND_CORNER_ROUTINE | `0x4C924E8` | 16 | — |
| DEFEND_FREE_KICK_* | `0x4C934D8` 等 | 16 | — |

定位球RTTI类（来自rtti_all.txt）：
- `ATTACK_CORNER_ROUTINE@simatch`, `ATTACK_FREE_KICK_DEEP_ROUTINE@simatch`, `ATTACK_FREE_KICK_EDGE_OF_AREA_ROUTINE@simatch`, `ATTACK_FREE_KICK_WIDE_ROUTINE@simatch`, `ATTACK_THROW_IN_ROUTINE@simatch`
- `DEFEND_CORNER_ROUTINE@simatch`, `DEFEND_FREE_KICK_DEEP_ROUTINE@simatch`, `DEFEND_FREE_KICK_EDGE_OF_AREA_ROUTINE@simatch`, `DEFEND_FREE_KICK_WIDE_ROUTINE@simatch`, `DEFEND_LONG_THROW_IN_ROUTINE@simatch`
- `SET_PIECE_ROUTINE_TEMPLATE@simatch`, `SET_PIECE_ROUTINE_TEMPLATE_WITH_STRATEGY@simatch`, `SET_PIECE_ROUTINE_TEMPLATE_WITH_STRATEGY_AND_SWING@simatch`
- `SET_PIECE_COUNTER@simatch`, `SET_PIECE_PRIORITY_ARRAY@simatch`, `SET_PIECE_TACTICAL_TYPE@simatchshared`, `SET_PIECE_SIDE@simatchshared`

### 5. 定位球相关全局单件与池

| 名称 | 类型 | RVA | Slot大小 |
|---|---|---|---|
| SET_PIECE_UI_HANDLER | 对象池 | `0x0586D050` | 42320 |
| SET_PIECE_UI_HANDLER_SERVER | 对象池 | `0x0586E910` | 72 |
| TEAM_LAST_TACTICS | 对象池 | `0x0588C7B0` / `0x0588C800` | 232 |
| MATCH_TACTIC_UI_HANDLER_SERVER | 对象池 | `0x0586D5D0` | 72 |

### 6. 比赛物理/JSB常量

- `.jsb` 文件格式签名 @ `0x00444864`：`.gP..gP..|P..jsb.................NX.....`
- 场地/天气参数字段名（反射元数据 @ `0x00002BED` 附近）：`pitchLength`, `pitchWidth`, `wetnessStrength`, `pitchConditionRating`, `precipitationType`, `pitchType`, `pitchPattern`, `hasUnderSoil`
- 天气参数 @ `0x00002F7D` 附近：`windStrength`, `windDirection`, `fogDensity`
- 天气管理器源码引用：`database\code\weather_manager.cpp` @ `0x0035DCCC`
- 通用双精度常量：0.5 @ `0x4C58C00`, 1.0 @ `0x4C59B20`, 0.75 @ `0x4DFD040`, 0.25 @ `0x4DFF0F0` 等
- 双精度常量簇（财务/物理共用）：`0x50DA1B0`–`0x50DA270` 区间含 0.5/0.25/1.0/0.75 系列

### 7. 安全合规

- ✅ 仅只读内存访问（Win32ProcessMemory(read_only=True)）
- ✅ 无调试器、无断点、无线程挂起、无内存写入、无全进程dump
- ✅ 通过 t25_live_broker.py 单通道文件锁访问
- ✅ RAM watchdog（6GB空闲内存下限）已集成

## 实机验证状态

验证脚本 `verify_tactics_setpieces_live.py` 已在 `fm.exe` PID 2436 上运行，所有核心地址与vtable均已交叉确认。验证结果详见 `verify_result.json`。
