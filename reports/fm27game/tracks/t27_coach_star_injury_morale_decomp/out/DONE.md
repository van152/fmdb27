# DONE: t27_coach_star_injury_morale_decomp (Track T27-10)

## 状态
**全部 5 个交付物已落盘**，实机只读验证通过，PID `2436`，20,719 职员 / 32,881 球员。

## 交付物清单（`tracks/t27_coach_star_injury_morale_decomp/out/`）

| 文件 | 状态 | 说明 |
|---|---|---|
| `REPORT.md` | ✅ | 完整逆向报告：4 大主函数逐行反汇编、精确常量表、字段偏移、代数公式、实机验证 |
| `coach_injury_morale_catalog.json` | ✅ | 结构化目录（RVA、常量、偏移、单例、RTTI、9 类星级基分） |
| `verify_coach_injury_morale_live.py` | ✅ | 实机（`--pid 2436`）/静态降级（`--static-only`）核验脚本，严格只读 |
| `verify_result.json` | ✅ | 实机核验输出（`all_pass=true`，23/23 检查通过） |
| `DONE.md` | ✅ | 本文件 |
| `disasm/*.txt` | ✅ | 4 大函数完整逐行反汇编（capstone） |
| `constant_catalog.json` | ✅ | 常量/字段/RIP-relative 读取目录 |

## 已确认的关键发现（带实机证据）

### 1. 教练训练星级 — `0x3E6C070`
- 类 `TRAINING_CATEGORY_DESCRIPTION_COACH_FORMATTER`，vtable `0x512BC48`，vfunc[5]，大小 `0x4AB`。
- 跳转表 `0x0512BD9C`（9 项 int32）分入 9 个训练科目；基分：3003 / 3011 / 3019 / 3023 / 3027 / 3031 / 3035 / 3039 / 3303（`0xBBB..0xCE7`）。
- 输入：`staff+0x10` 类别选择器、`0x10-0x2B` 28 个 coaching attribute bytes、`0x2C/0x2D` JPA/JPP、`0xDA/0xDC` CA/PA。
- 星级经 `0x00B37740` 二分阈值表（条目 `+0x0C` u32 阈值、`+0x20` u8 星级）写回 `staff+0x20`。
- 实机星级分布：1★:46, 2★:189, 3★:447, 4★:298, 5★:20。

### 2. 伤病引擎 — `0x2F09910`
- `INJURY_MANAGER`，全局 `0x586F868` → 实机 `0xAFD28921D0`，vtable `0x5035848`。
- 精确 f32 常量：0.4（负荷/概率）、20.0（严重度基值）、0.8（恢复速度）。
- 伤病倾向 `player+0x18F`（u8）。

### 3. 士气更新 — `0x2511CF0`
- `MORALE_MANAGER`，全局 `0x587C6D8` → 实机 `0xB0D27A5700`，vtable `0x4F6CBB8`，大小 `0x851F`。
- 士气字节 `player+0x26C`（u8，0–100）。
- 精确 f64 常量：100.0 / 0.3 / 0.1 / 0.5 / 6.5 / 90.0 / 0.2；启用标志 `0x58791CF`，模式 `0x5879199`。
- 每日向基准值回归，clamp 0..100。

### 4. 退役判定 — `0x2F6DDE0`
- `RETIREMENT_MANAGER`，全局 `0x586F870` → 实机 `0xAFD2F6A880`，vtable `0x5036CF0`，大小 `0x7923`。
- 最大年龄 76（`0x4C`）；日期基年 `0x76C`（1900）、天/年 `0x16D`（365）、魔数 `0x5C29`、年龄阈值 `0xB2`（178 天）。
- 跳过标志：`byte[player+0x14] & 4`、`byte[player+0x16] > 4`；退役记录 `0x58` 字节，分配器 `0x000C62B0`。

## 实机统计（只读，PID 2436）

| 指标 | 值 |
|---|---|
| 职员总数 | 20,719 |
| 球员总数 | 32,881 |
| 职员采样 | 1,000 |
| 球员采样 | 1,028 |
| 星级分布 | 1★:46, 2★:189, 3★:447, 4★:298, 5★:20 |
| 伤病倾向 0–100 | 1,028/1,028 |
| 士气 0–100 | 1,028/1,028 |
| CA ≤ PA | 1,028/1,028 |
| PA > 0 | 1,028/1,028 |

## 验证结果（23/23 PASS）

所有检查通过：
- module_identity ✅
- staff_array_count ✅
- staff_field_offsets_all_verified ✅
- coaching_attr_bytes_1_20 ✅
- staff_vtables_known ✅
- star_distribution_sane ✅
- coach_star_score_reconstruction ✅
- player_array_count ✅
- injury_proneness_valid ✅
- morale_0_100 ✅
- ca_le_pa ✅
- pa_gt_0 ✅
- singleton_TRAINING_MANAGER ✅
- singleton_INJURY_MANAGER ✅
- singleton_REGENERATION_MANAGER ✅
- singleton_MORALE_MANAGER ✅
- singleton_SCOUT_MANAGER ✅
- injury_constants_live_dll_crosscheck ✅
- morale_constants_live_dll_crosscheck ✅
- retirement_constants_live_dll_crosscheck ✅
- rtti_anchors_present_in_dll ✅
- coach_formatter_vfunc5_in_dll ✅

## 安全合规

- ❌ 未附加调试器、未下断点、未挂起线程、未写入 fm.exe 内存、未做全进程 dump
- ✅ 全部读取为只读 mmap（静态）或 `Win32ProcessMemory(read_only=True)`（实机）
- ✅ 单通道文件锁，并发 = 1；6 GB RAM 看门狗未触发
- ✅ 实机运行时空闲 RAM ~39 GB，远高于 6 GB 看门狗

## 未解边界（不臆测）

1. 教练星级各分支的逐属性权重（DDM 修正 exact algebra）与阈值表全部 924 条逐条数值：结构与基分完全还原。
2. 伤病每公式项（概率/严重度/恢复天数）的逐项系数：全部浮点常量已提取。
3. 士气 Δ 的逐分支代数组合：全部 f64 常量已提取。
4. 退役 helper `0x25956E0` 规则表的逐段权重：最大年龄 76 与日期魔数已确认。

## 复现命令

```bash
# 实机只读验证（fm.exe PID 2436 运行时）
cd <fm27game>/tracks/t27_coach_star_injury_morale_decomp/out
python verify_coach_injury_morale_live.py --pid 2436

# 纯静态降级验证（无需 fm.exe）
python verify_coach_injury_morale_live.py --static-only
```

预期输出：`all_pass=true`, 检查 23/23。

## 后续

如需更深的公式系数，可进一步消耗 `0x3E6C070`/`0x2F09910`/`0x2511CF0`/`0x2F6DDE0`/`0x25956E0` 的调用链，并读取运行时阈值数组（数组对象 `0xb0aee66f30`，924 条，条目 `+0x0C` 阈值/`+0x20` 星级）。
