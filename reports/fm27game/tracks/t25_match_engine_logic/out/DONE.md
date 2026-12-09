# T25 交付摘要 — FM27 比赛引擎核心逻辑逆向

## 目标达成情况

| 交付物 | 路径 | 状态 |
|---|---|---|
| 1. 完整技术报告 | `out/REPORT.md` | ✅ 已交付 |
| 2. 核心类/函数/.jsb 绑定映射 | `out/match_engine_map.json` | ✅ 已交付 |
| 3. 实机只读验证脚本 | `out/verify_tactics_live.py` | ✅ 已交付 |
| 3b. 实机验证结果 | `out/verify_result.json` | ✅ 已生成 |
| 4. 交付摘要 | `out/DONE.md` | ✅ 本文 |

## 核心结论

### TACTICS_MANAGER（已实机验证）
- 全局 RVA `0x586F940` → 实机 ptr `0xB0CFA66F90`
- vtable VA `0x7FF9C0E869F8` → RVA `0x50369F8`（与静态 RTTI `.?AVTACTICS_MANAGER@@` / TD `0x584D740` 一致）
- 多重继承 3 个 vtable：`0x50369F8`(off0), `0x5036A08`(off8), `0x5036A38`(off24)
- 对象布局已从 `snapshot_t0/singleton_tactics_manager.bin` 抽样并对齐 fmrte `[tactics]` 双阶段（IP @`0x118` / OOP @`0x438`）战术结构

### 球员战术熟悉度（Tactical Understanding）
- 球员 `+0x100` = tactical familiarity record 指针（u64），实机抽样 25 名球员全部可读，其中 12 人持有非空 record，13 人为空（正常，尚未产生熟悉度记录）
- record 内：6 个 area 列表（step `0x20`，area_index u8 @列表头 `+0x18`），shapes 列表 @`+0xC0`
- 字符串定位：`Tactical Understanding IP 0x2574BC`、`OOP 0x2574D6`、`base 0x2574F1`

### .jsb → 原生消费函数映射
| 参数表 | 原生位点 | 置信度 |
|---|---|---|
| player_ratings_data (评分) | `0x1C5CA0–0x1C60D7`（含 `Calculated performance rating is @0x1C5FD4`）| LOCATED（计算入口待进一步反汇编） |
| momentum_weightings_data (动量) | `0x34B0E0–0x34D3F8`（引用 `?momentum_weightings_data @0x34C89F`、`MOMENTUM`、`maximise_tactical_understanding`）| LOCATED |
| xG 198 模型 | `XG_SHOT_DATA` vtable `0x4F94388`；`0x348B00–0x349815`（`xg_map`/`xg_table`） | LOCATED（link function/缩放 S 未在 JSB 给出） |

### 比赛核心类 vtable 地图
已产出 TACTICS_MANAGER、MATCH_MANAGER (`0x4F84A98`)、MATCH_PLAYER (`0x4F9FD08`)、MATCH_TEAM_SELECTOR (`0x5202418`)、MATCH_COORDINATOR (`0x4E1D4E0`)、MATCHDAY_MANAGER (`0x4DFD180`)、PLAY_FIXTURE_MANAGER (`0x4E0C5B0`)、MATCH_MOMENTUM_MANAGER (`0x4F81D88`)、MATCH_PLAYER_RATINGS_MANAGER (`0x50E0DA8`)、XG_SHOT_DATA (`0x4F94388`)、TACTICAL_ROLE (`0x4C5E6E8`)、GAME_MATCH_PLAYER_STATS (`0x4E17268`)，并标注各 vfunc RVA。

### 主循环推断
`MATCHDAY_MANAGER` → `PLAY_FIXTURE_MANAGER` → `MATCH_COORDINATOR` → `MATCH::setup_match_data (0x35E5B0)` → `MATCH::play (0x35E646)` → 赛后评分/动量 → `MATCH_MANAGER::load_tactics (0x34FA25)` / `select_eleven_players_ip (0x34F770)`。

## 安全红线遵守
- 未附加调试器、未下断点、未挂起线程、未写入内存、未全内存 dump。
- 全部实机读取通过 `t25_live_broker.py`（只读 `PROCESS_VM_READ | PROCESS_QUERY_INFORMATION`、全局文件锁、RAM watchdog）。

## 后续建议（T26+）
1. 对 `0x34B0E0`、`0x348B00`、`0x1C5CA0` 三个消费函数区域做逐指令反汇编，确认参数传递与 `.jsb` 表索引方式，将 LOCATED 提升为 CONFIRMED。
2. 隔离体能/疲劳（`fatigue 0x257399`、`Stamina 0x257ACC`）精确计算入口。
3. 确认 xG link function 与特征缩放 S（不在 JSB 中，需在原生代码中定位）。
4. 基于本地图深入比赛 AI 决策树（`MATCH_PLAYER` 决策、`MATCH_TEAM_SELECTOR` 选人逻辑）。

## 文件清单
```
<fm27game>/tracks/t25_match_engine_logic/out/
  REPORT.md
  match_engine_map.json
  verify_tactics_live.py
  verify_result.json
  DONE.md
```
