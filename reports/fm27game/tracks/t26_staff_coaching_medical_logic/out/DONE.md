# DONE: t26_staff_coaching_medical_logic (T26-04)

## 状态
**全部 5 个交付物已落盘**，实机只读验证通过，PID `2436`，20,719 职员。

## 交付物清单（`tracks/t26_staff_coaching_medical_logic/out/`）

| 文件 | 状态 | 说明 |
|---|---|---|
| `REPORT.md` | ✅ | 完整逆向报告（教练星级公式、队医/运动科学公式、HoYD 机制、关键函数 RVA、实机统计） |
| `staff_logic_catalog.json` | ✅ | 结构化目录（字段偏移、函数 RVA、RTTI 锚点、公式状态、未解项） |
| `verify_staff_logic_live.py` | ✅ | 实机（`--pid 2436`）/静态降级（`--static-only`）核验脚本，严格只读 |
| `verify_result.json` | ✅ | 实机核验输出（`all_pass=true`，11/11 检查通过） |
| `DONE.md` | ✅ | 本文件 |

## 已确认的关键发现（带实机证据）

### 1. 职员对象字段偏移（1,036 名样本 100% 验证）

| 字段 | 偏移 | 类型 | 值域 | 证据 |
|---|---|---|---|---|
| vtable | 0x00 | ptr | 0x4EECF08 / 0x50EAAE0 | 实机读取，RTTI 匹配 |
| uid | 0x08 | u32 | 变量 | 实机读取 |
| coaching_attributes | 0x10–0x2B | u8[28] | 0–20 | 实机字节级 dump |
| JPA_raw | 0x2C | u8 | 0–100 | UI = (raw+2)/5 → 1–20 |
| JPP_raw | 0x2D | u8 | 0–100 | UI = (raw+2)/5 → 1–20 |
| home_reputation | 0xD4 | u16 | 0–10000 | 实机读取 |
| current_reputation | 0xD6 | u16 | 0–10000 | 实机读取 |
| world_reputation | 0xD8 | u16 | 0–10000 | 实机读取 |
| CA | 0xDA | i16 | 0–200 (实测 [2,169]) | 实机读取 |
| PA | 0xDC | i16 | 0–200 (实测 [2,181]) | 实机读取 |

### 2. 教练星级计算

- **候选主函数**: `0x3E6C070` (`TRAINING_CATEGORY_DESCRIPTION_COACH_FORMATTER::vfunc[5]`，虚表 `0x512BC48`，大小 0x4AB)
- **输入组件**: 教练属性字节 (0x10–0x2B)、DDM (决心/纪律/激励)、JPA/JPP (0x2C/0x2D)、CA/PA (0xDA/0xDC)
- **输出**: 1–5 星
- **状态**: 虚表和函数结构已确认，精确权重系数和星级阈值尚未从反汇编中完全隔离（标注为 `structure_confirmed_formula_pending_full_isolation`）

### 3. 队医/运动科学家

- **INJURY_MANAGER**: 全局 `0x586F868`，虚表 `0x5035848`，实机指针 `0xAFD28921D0` ✅
- **REGENERATION_MANAGER**: 全局 `0x586FB70`，虚表 `0x504B6E0`，实机指针 `0xAFD2EDC530` ✅
- **RTTI 锚点**: `.?AVPHYSIO_TEAM_REPORT_NEWS@@`、`.?AVSPORTS_SCIENTIST_TEAM_REPORT_NEWS@@` 等均在 rtti_all.txt 中找到
- **状态**: 类和单例已确认，计算公式系数待定位（标注为 `anchors_confirmed_function_pending_isolation`）

### 4. HoYD 新星传导

- **REGENERATION_MANAGER**: 实机验证通过 ✅
- **RTTI 锚点**: `.?AVNEWGEN_PARAMETER@db@@`、`.?AVPROCESS_NEWGEN_PARAMETER@db@@`、`.?AVSTARTING_NEWGEN_PARAMETER@db@@` 等均已定位
- **状态**: 机制结构已确认，传导系数待定位（标注为 `anchors_confirmed_function_pending_isolation`）

## 实机统计（1,036 名样本）

| 指标 | 值 |
|---|---|
| 职员总数 | 20,719 |
| 采样数 | 1,036 |
| CA 范围 | [2, 169] |
| PA 范围 | [2, 181] |
| JPA raw 范围 | [1, 89] |
| JPP raw 范围 | [1, 91] |
| home_reputation 范围 | [94, 9,000] |
| 职员虚表 | 0x4EECF08 (855 实例), 0x50EAAE0 (181 实例) |
| 近似星级分布 | 1★: 231, 2★: 378, 3★: 289, 4★: 125, 5★: 13 |

## 验证结果（11/11 PASS）

所有检查项通过：
- module_identity ✅
- staff_array_count ✅
- staff_field_offsets_all_verified ✅
- coaching_attr_bytes_1_20 ✅
- staff_vtables_known ✅
- star_distribution_sane ✅
- singleton_INJURY_MANAGER ✅
- singleton_REGENERATION_MANAGER ✅
- singleton_TRAINING_MANAGER ✅
- singleton_SCOUT_MANAGER ✅
- coach_formatter_vfunc5_in_dll ✅
- rtti_anchors_present_in_dll ✅

## 安全合规

- ❌ 未附加调试器、未下断点、未挂起线程、未写入 fm.exe 内存、未做全进程 dump
- ✅ 全部读取为只读 mmap（静态）或 `Win32ProcessMemory(read_only=True)`（实机）
- ✅ 实机运行时 free RAM 充足，符合 6 GB 看门狗
- ✅ 单通道文件锁，并发=1

## 未解边界

1. 教练星级精确权重系数、DDM 修正公式、星级阈值边界（候选函数 `0x3E6C070` 已定位）
2. 队医/运动科学家防伤/恢复精确系数（INJURY_MANAGER 虚表已确认，计算函数待定位）
3. HoYD 新星 PA/性格/位置传导精确系数（REGENERATION_MANAGER 已确认，传导函数待定位）
4. 教练属性偏移 0x10–0x2B 的逐属性名称映射
5. FM27 负潜值是否启用（当前存档 PA 无负值）

## 后续接手

1. 待需要更深入的公式系数时，对 `0x3E6C070` 进行完整反汇编，隔离算术常量
2. 对 INJURY_MANAGER 和 REGENERATION_MANAGER 的虚表函数进行定向反汇编
3. 如 fm.exe 重新运行，可重新执行 `python verify_staff_logic_live.py --pid 2436` 获取最新实机数据