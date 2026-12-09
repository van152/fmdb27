# T26-03 完成说明

**Track**: FM27 AI 主教练排阵、轮换、体能保护、临场换人与转会竞价 AI 逻辑逆向 (`t26_ai_manager_squad_tactics`)  
**输出目录**: `<fm27game>\tracks\t26_ai_manager_squad_tactics\out\`  
**完成时间**: 2026-12-04  
**实机目标**: `fm.exe` PID 2436, `game_plugin.dll` 基址 `0x7FF9BBE50000`, build Steam 26797085, `current_date = 2027-d305 (0x7EB0131)`

## 已落盘的 5 个交付物

| # | 文件 | 内容摘要 | 状态 |
|---|---|---|---|
| 1 | `REPORT.md` | 完整逆向报告：单件/RTTI/vtable 定位、TSF 排阵评分器 0x1200F0 与 40 因子表 0x50AB468、换人/轮换/转会定位线索、证据等级（VERIFIED/LOCATED/UNRESOLVED）、未决项清单 | ✅ |
| 2 | `ai_manager_catalog.json` | 结构化目录：RTTI 类、vtable 与 vfunc 入口、14 个全局单件（实机 vtable 均一致）、关键字符串 RVA、函数角色与证据、TSF 因子语义、live_verification 摘要、unresolved 清单 | ✅ |
| 3 | `verify_ai_manager_live.py` | 只读实机验证脚本（Win32ProcessMemory read_only、文件锁、RAM watchdog）：验证 current_date、14 单件 vtable、TSF 表 40 项、db::CLUB 数组 19,064 家/50 采样，输出 `verify_result.json` | ✅ |
| 4 | `verify_result.json` | 实机只读验证结果，`all_pass = true`：current_date pass (2027-d305)、14/14 单件 vtable pass、TSF 表 pass (40 项, entry[0..3]=TEAM_PICKING_STYLE::TPS_*)、CLUB 数组 pass (50/50 vtable 0x4E3C1C8) | ✅ |
| 5 | `DONE.md` | 本文件 | ✅ |

## 核心逆向成果（已交叉验证）

- **首发排阵评分入口**：`0x1200F0`（TSF，大小 0x789），读取 `WEIGHTS` 表 (`0x588FF88` / `0x50AAD69`)，遍历因子表 `0x50AB468`（qword[40]），40 个 `simatchshared::TSF_*` 因子（CA / Condition / Match Fitness / Morale / Form / Reputation / Agreed Playing Time / Rest Promises / Human Selection / Position Ability …）。实机读取 `0x50AB468` entry[0..3] 均为 `TEAM_PICKING_STYLE::TPS_*` 字符串，与静态一致。
- **相关字符串 RVA**：`TEAM_PICKING_STYLE 0x50AAE28`、`TEAM_SELECTION 0x4F96E6D`、`SQUAD_SELECTION 0x4C5D4FB`、`SUBSTITUTION 0x520FF71`、`ROTATION 0x4F87FF5`、`CONDITION 0x4DFBB85`、`AGREED_PLAYING_TIME 0x50AB23E`、`current_date RVA 0x58268E0`、`db::CLUB 数组 RVA 0x587BA70`。
- **单件 vtable（实机 14/14 一致）**：`MANAGER_MANAGER 0x587C6E8→0x4F240E8`、`TACTICS_MANAGER 0x586F940→0x50369F8`、`TACTIC_SERVER 0x587C588→0x4DFC5E0`、`TRANSFER_MANAGER 0x586B520/0x586CA40→0x4DFF2F8/0x4DFF338`、`MATCHDAY_MANAGER 0x586B518→0x4DFD180`、`FINANCE_MANAGER 0x587C600→0x4EF65F0`、`PLAYER_INSTRUCTIONS_MANAGER 0x587C560→0x5095750`、`TEAM_BLEND_MANAGER 0x587C548→0x5094F48`、`SCOUT/AGENT/CONTRACT/MORALE/INJURY` 等。
- **CLUB 对象 vtable**：实机 50 家采样均为 `0x4E3C1C8`（与 db::CLUB 静态 vtable 一致），CLUB 数组实机 19,064 家。

## 未决项（UNRESOLVED，未编造，已在 REPORT.md / catalog 列出定位线索）

- 首发综合评分精确公式与权重/阈值（常量表 `0x50AB080`–`0x50AB468` 待解）
- 临场换人触发阈值（体能下降、比赛分钟、黄牌/评分、比分落后追分）
- 轮换与体能保护阈值
- AI 转会目标筛选与报价评估（位置补强/预算/年龄/CA/声望过滤常量）
- `MANAGER` / `TACTIC` / `SQUAD` 对象内部字段偏移（RTTI 无直接类型描述符）

## 运行验证命令（可重复）

```powershell
Set-Location "<fm27game>"
python tracks\t26_ai_manager_squad_tactics\verify_ai_manager_live.py --pid 2436 --clubs 50 --out tracks\t26_ai_manager_squad_tactics\out\verify_result.json
```
预期：`all_pass = true`。

## 安全红线遵守情况

- 仅读取内存（`Win32ProcessMemory(read_only=True)` 经 `t25_live_broker.py` 单通道文件锁），未附加调试器、未下断点、未挂起线程、未写入 fm.exe 内存、未全进程 dump；空闲 RAM >= 6 GB 看门狗正常。

## 后续建议

对 `0x1200F0` TSF 评分器、常量表 `0x50AB080`–`0x50AB468`、`MATCHDAY_MANAGER` vfunc (`0x4C28620`/`0x2F5BBA0`)、`TRANSFER_MANAGER` 30 vfunc (`0xDE5270` 开始) 做深层反汇编，可将 UNRESOLVED 项转为 VERIFIED。
