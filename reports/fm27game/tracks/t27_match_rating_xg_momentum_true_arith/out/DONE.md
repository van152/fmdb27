# T27-17 交付摘要 — FM27 比赛评分 / xG / 动量 真正算术核心精准定位

## 目标达成情况

| 交付物 | 路径 | 状态 |
|---|---|---|
| 1. 完整技术报告 | `out/REPORT.md` | ✅ 已交付 |
| 2. 机器可读目录 | `out/match_true_arith_catalog.json` | ✅ 已交付 |
| 3. 实机只读验证脚本 | `out/verify_match_true_arith_live.py` | ✅ 已交付 |
| 3b. 实机验证结果 | `out/verify_result.json` | ✅ 已生成（全部 24 断言通过） |
| 4. 交付摘要 | `out/DONE.md` | ✅ 本文 |

## 核心结论

### 已确认的精确入口（纠偏后真实字符串 RVA）
| 字符串 | 真实 RVA | 实机 VA | 定位依据 |
|---|---|---|---|
| `Calculated performance rating` | `0x4DFB3D4` | `0x7FF9C0C4B3D4` | xref-data → 唯一站点 `0xC4A748`（func `0xC4A620`） |
| `xg_map` | `0x4F7E05A` | `0x7FF9C0DCE05A` | 代码段无直接引用（间接表寻址） |
| `xg_table` | `0x4F7E061` | `0x7FF9C0DCE061` | 同上 |
| `momentum` | `0x4F7E06A` | `0x7FF9C0DCE06A` | 同上 |
| `?momentum_weightings_data` | `0x4F81C9F` | `0x7FF9C0DD1C9F` | 紧邻 MATCH_MOMENTUM_MANAGER vtable `0x4F81D88` |
| `MOMENTUM` | `0x4F81CE9` | `0x7FF9C0DD1CE9` | 稀疏站点 `0x4C26072` |
| `maximise_tactical_understanding` | `0x4F81F99` | `0x7FF9C0DD1F99` | 稀疏站点 `0x26A5779` / `0x3366EE3` |

### 虚表（实机 2436 只读验证全部通过）
| 虚表 | RVA | vfunc | 实机首 vfunc VA |
|---|---|---|---|
| `MATCH_PLAYER_RATINGS_MANAGER` | `0x50E0DA8` | 1 | `0x4C2BFF0` → `0x7FF9C0A7BFF0` |
| `MATCH_MOMENTUM_MANAGER` | `0x4F81D88` | 1 | `0x4C25FC0` → `0x7FF9C0A75FC0` |
| `XG_SHOT_DATA` | `0x4F94388` | 3 | `0x1B6490`/`0x28D6F60`/`0x28D6FB0` |
| `MATCH_OOP_SCORING_PROVIDER` | `0x512E1D0` | 1 | `0x4C2DA40` → `0x7FF9C0A7DA40` |
| `MATCH_WEIGHTS_PROVIDER` | `0x50AAD60` | 1 | `0x4C2A2F0` → `0x7FF9C0A7A2F0` |
| `MATCH_MOVEMENT_DIRECTOR` | `0x520E138` | 15 | `0x1BC240` → `0x7FF9BC00C240` |

### 关键发现（反汇编证实）
1. **`Calculated performance rating` 仅被显示/格式化函数 `0xC4A620` 引用**，非算术核心；评分基础分/加减分/clamp/舍入未在该位点隔离。
2. **`xg_map`/`xg_table`/`momentum` 在代码段无直接引用**，通过指针表间接寻址（字典/表查找键），故 xref-data 无直接命中。
3. **`MATCH_OOP_SCORING_PROVIDER` / `MATCH_WEIGHTS_PROVIDER` 各只有一个真实 vfunc**（其后为 ASCII 幻数 `FOCUSED` / `WEIGHTS` 终结），且均为**构造/初始化薄壳**（`0x4C2DA40`→`0x4C15760`、`0x4C2A2F0`→`0x4C156D0`），**不是**评分/权重算术核心。两者均读全局 `0x586B5B8` 并设置 `vfptr`。
4. **三个消费位点（评分 `0x1C5CA0-0x1C60D7`、xG `0x348B00-0x349815`、动量 `0x34B0E0-0x34D3F8`）均不含**评分基础分(6.5/6.7)、xG 缩放 S/sigmoid、动量衰减因子、clamp `[1.0,10.0]`、`0.1` 舍入等内联浮点常量。算术由运行时 `.jsb` 表驱动。

### 评估等级
- **CONFIRMED**：7 个真实字符串 RVA、`xref-data` 定位、6 个虚表 & 全部 vfunc、全局 `0x586B5B8`、2 个提供者 vfunc 为构造函数、3 个位点非算术核心、内联浮点常量缺失、代码完整性（实机==磁盘）。
- **UNRESOLVED at native level / table-driven**：评分基础分/clamp/舍入、xG link function/缩放 S、动量衰减/clamp/反馈。公式仅为基于 decoded `.jsb` 的 RECONSTRUCTED 候选，未在原生代码独立确认。

### 实机只读验证（`verify_match_true_arith_live.py`）
全部 **24 个断言通过**：模块基址/大小、6 个虚表首项与全部 vfunc、全局 `0x586B5B8`、7 个关键字符串、`xref` 站点字节、7 个代码区域实机内存==磁盘、重构计算器单元测试 12/12。

## 安全红线遵守
- 未附加调试器、未下断点、未挂起线程、未写 `fm.exe` 内存、未全内存 dump。
- 全部实机读取通过 `t25_live_broker.py`（只读 `PROCESS_VM_READ | PROCESS_QUERY_INFORMATION`、全局文件锁单通道、RAM watchdog <6 GB 中止）。
- PID 2436 `fm.exe` 保持运行，未受干扰。

## 文件清单
```
<fm27game>/tracks/t27_match_rating_xg_momentum_true_arith/out/
  REPORT.md
  match_true_arith_catalog.json
  verify_match_true_arith_live.py
  verify_result.json
  DONE.md
```
