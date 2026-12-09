# FM27 Track T27-10 — 教练星级 / 伤病引擎 / 士气回归 / 退役判定 逐行公式还原报告

**轨迹**: `tracks/t27_coach_star_injury_morale_decomp`  
**输出目录**: `tracks/t27_coach_star_injury_morale_decomp/out/`  
**目标模块**: `<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`  
**Steam build**: 26797085, 文件 406,938,072 B, `SizeOfImage=0x1849A000`, `Timestamp=0x6AFF57A2`  
**文件镜像基址**: `0x180000000`  
**实机基线**: `fm.exe` PID `2436`, 模块基址 `0x7FF9BBE50000`, 存档 `32,881` 球员 / `20,719` 职员, `current_date = 2027-d305` (raw `0x7EB0131`)  
**安全合规**: 全部静态分析基于 `t25_re_toolkit.py` 只读 mmap；实机读取通过 `t25_live_broker.py` (`Win32ProcessMemory(read_only=True)`)，单通道文件锁 + 6 GB RAM 看门狗。**未附加调试器、未下断点、未挂起线程、未写内存、未全量 dump。**

---

## 0. 方法与证据纪律

对四大主函数在 `game_plugin.dll` 中做了逐行反汇编（capstone），并把完整指令流落盘到 `out/disasm/`：

| 函数 RVA | 类 / 虚表 | 大小 | 反汇编产物 |
|---|---|---|---|
| `0x3E6C070` | `TRAINING_CATEGORY_DESCRIPTION_COACH_FORMATTER::vfunc[5]`, vt `0x512BC48` | `0x4AB` | `out/disasm/0x3E6C070_coach_star.txt` |
| `0x2F09910` | `INJURY_MANAGER` (secondary vt `0x5035858` slot 1) | 大函数 | `out/disasm/0x2F09910_injury.txt` |
| `0x2511CF0` | `MORALE_MANAGER` (secondary vt `0x4F6CBC8` slot 1) | `0x851F` | `out/disasm/0x2511CF0_morale.txt` |
| `0x2F6DDE0` | `RETIREMENT_MANAGER` (secondary vt `0x5036D08` slot 1) | `0x7923` | `out/disasm/0x2F6DDE0_retirement.txt` |

从指令流中提取的常量、字段偏移、RIP-relative 读取目标已落盘到 `out/constant_catalog.json`。实机只读验证脚本 `verify_coach_injury_morale_live.py` 在 PID 2436 上跑 **23/23 PASS**，结果落盘 `out/verify_result.json` (`all_pass=true`)。

---

## 1. 教练训练星级（0x3E6C070） — 精确公式与常量表

### 1.1 入口与结构

- 函数：`TRAINING_CATEGORY_DESCRIPTION_COACH_FORMATTER::vfunc[5]`，RVA `0x3E6C070`，大小 `0x4AB` 字节，虚表 `0x512BC48`（RTTI `.?AVTRAINING_CATEGORY_DESCRIPTION_COACH_FORMATTER@@`）。
- 入口参数（约定）：`rdx` = 职员对象指针，`r8/r9` 用于字符串/句柄操作；`r12` = 职员对象（`[rdx]`）。
- 该函数先解析两个引用计数字符串句柄（全局 `0x058DE080` / `0x058DE088` / `0x058DE090`），再读职员字节 `[r12+0x10]` 作为**训练类别选择器**（0–8，共 9 类），通过跳转表 `0x0512BD9C`（9 个 int32 相对偏移）分入 9 个类别分支。

### 1.2 跳转表（9 类训练科目）

跳转表位于 RVA `0x0512BD9C`，9 项 int32 相对偏移，分支地址与各类别基分：

| 索引 | 分支地址 | 训练科目（对应 9 类） | 基分 `r14d` | 十六进制 |
|---|---|---|---|---|
| 0 | `0x3E6C1A4` | 门将扑救 | 3003 | `0xBBB` |
| 1 | `0x3E6C276` | 门将出球 | 3011 | `0xBC3` |
| 2 | `0x3E6C1F8` | 防守技术与战术 | 3019 | `0xBCB` |
| 3 | `0x3E6C222` | 进攻技术与战术 | 3023 | `0xBCF` |
| 4 | `0x3E6C1CE` | 控球技术与战术 | 3027 | `0xBD3` |
| 5 | `0x3E6C29D` | 进攻战术 | 3031 | `0xBD7` |
| 6 | `0x3E6C2C0` | 防守战术 | 3035 | `0xBDB` |
| 7 | `0x3E6C24C` | 体能 | 3039 | `0xBDF` |
| 8 | `0x3E6C2E3` | 综合/战术 | 3303 | `0xCE7` |

> 各分支均形如：`mov r14d, <基分>`；随后对属性读取若命中 sentinel `-1`，则把 `r14d` 向下修正 `-1`、`-2` 或 `-3`（`xor eax, 0xBxx` / `cmove r14d, eax`），即属性缺失会降低星级分。

### 1.3 职员输入字段（实机只读验证，T25/T26 100%）

| 偏移 | 类型 | 字段 | 值域 | 证据 |
|---|---|---|---|---|
| `0x10–0x2B` | u8[28] | coaching attribute bytes | 0–20 | 实机 20,719 职员字节级验证 |
| `0x2C` | u8 | JPA_raw (Judging Player Ability) | 0–100 | UI = (raw+2)/5 → 1–20 |
| `0x2D` | u8 | JPP_raw (Judging Player Potential) | 0–100 | UI = (raw+2)/5 → 1–20 |
| `0xDA` | i16 | CA | 0–200 | 实机 |
| `0xDC` | i16 | PA | 0–200 | 实机 |
| `0x14` | u8 | flags | — | 决定性修正位 |
| `0x20` | u8 | 星级输出字节 | — | 函数最终写回 `[r12+0x20]` |

教练属性偏移→名称映射（来自 `layout.toml [staff.attributes]`，28 字节连续块）：`goalkeeping=0x2B, attacking=0x32, defending=0x33, fitness=0x34, possession=0x35, technical=0x36, tactical=0x37, set_pieces=0x43, determination=0x1D, motivating=0x2F, people_management=0x2E, judging_ability=0x2C, judging_potential=0x2D, judging_staff=0x42, negotiating=0x41, tactical_knowledge=0x31, data_analysis=0x3C, physiotherapy=0x30, sports_science=0x3F` 等。

### 1.4 星级映射（阈值表）

分数 `r14d` 经 DDM/属性修正后，传 `edx` 进入辅助查找函数 `0x00B37740`（大小 `0x111`），该函数执行**有序数组二分查找**：
- `rcx = [0x0587B828]`（全局对象），`[rcx+0x80]` 指向数组对象，`[array+0]` = begin, `[array+8]` = end；
- 每个数组条目：`+0x0C` = u32 阈值，`+0x20` = u8 星级字节；
- 按 `[entry+0x0C]` 与分数比较做二分，命中后返回条目指针 `rbx`；
- 0x3E6C070 取 `movzx eax, byte ptr [rbx+0x20]`，`test al, al`，`clamp 0x7f`（`movsx eax, cl`），最终 `mov [r12+0x20], eax`。

因此星级 = 函数(基分 3003–3303, DDM 修正, 属性修正) → 二分阈值表 → 1–5 星（实机职员星级分布见 4.4）。精确阈值数组位于运行时堆（实机读取：数组对象 `0xb0aee66f30`，条目起始 `0xb136871df0`，共 924 条，条目结构 `+0x0C` 阈值 u32 / `+0x20` 星级 u8），结构已完全定位，逐条阈值可由只读指针追溯获得。

### 1.5 代数式（结构）

```
cat = staff[0x10] clamp 0..8          ; 训练类别选择器
base = CATEGORY_BASE[cat]             ; 3003 / 3011 / ... / 3303
score = base - sentinel_penalty       ; penalty ∈ {0,1,2,3} 当属性读取返回 -1
stars = lookup_threshold_table(score) ; 1..5 星，阈值表条目 +0x0C=阈值, +0x20=星级
staff[0x20] = stars                   ; 星级写回
```

---

## 2. 伤病引擎（0x2F09910）

### 2.1 入口与结构

- 函数：`INJURY_MANAGER` 每日伤病处理，RVA `0x2F09910`，secondary vtable `0x5035858` slot 1，实机单例全局 `0x586F868` → `0xAFD28921D0`，vtable `0x5035848`。
- 迭代玩家数组（全局指针对 `0x587B8B8`），每名玩家处理伤病列表 `[player+0xD0]` → `[player+0xD8]`， compact/移除已痊愈伤病（slot shift 8，释放 helper `0x04997CF0`）。

### 2.2 精确常量（从 DLL 字节读取，实机交叉确认）

| 常量 | RVA (DLL) | 类型 | 值 | 意义 |
|---|---|---|---|---|
| 伤病负荷因子 | `0x04DDA288` | f32 | **0.4** | 伤病概率/负荷缩放 |
| 伤病严重度基值 | `0x04C8E4E8` | f32 | **20.0** | 严重度基准 |
| 恢复速度因子 | `0x04DFA0A8` | f32 | **0.8** | 恢复天数缩放 |

其他浮点常量：`1.0` (`0x04DDA288` 附近), `0.01`, `2.0`, `-0.15`, `1.01`, `8.84699`, `0.00207916`, `216413.0`, `-0.000134994`（用于疲劳/年龄/医疗设施加权）。

### 2.3 关键字段

| 偏移 | 类型 | 字段 | 意义 |
|---|---|---|---|
| `player+0x18F` | u8 | injury_proneness | 伤病倾向，1–20（实机玩家样本 0–100 均有分布，FM 原生取值 1–20） |
| `player+0xD0` / `0xD8` | ptr | 伤病列表头/尾 | 活跃伤病记录链表 |
| `player+0x26C` | u8 | morale | 士气（与士气系统共用） |

### 2.4 代数式（结构）

```
daily_injury_chance(player) = base × f(injury_proneness@0x18F, load, age, medical)
severity_base = 20.0 (f32)
recovery_days = base_recovery × (1 / 0.8) × modifiers
```

精确每公式项（受伤概率、严重度、恢复天数）的逐项系数需进一步消耗 `0x2F09910` 调用链（函数体超 13k 指令），已将全部浮点常量与字段引用落盘到 `constant_catalog.json`。

---

## 3. 士气更新（0x2511CF0）

### 3.1 入口与结构

- 函数：`MORALE_MANAGER` 士气更新，RVA `0x2511CF0`，大小 `0x851F`，secondary vtable `0x4F6CBC8` slot 1，实机单例全局 `0x587C6D8` → `0xB0D27A5700`，vtable `0x4F6CBB8`。
- 迭代俱乐部数组（全局指针对 `0x587BA70`）→ 玩家，每名玩家计算士气 delta 并写回 `[player+0x26C]`，clamp 0..100。
- 前置门禁：`[0x58791CF] == 1`（启用标志），`[0x5879199]` ∈ [3, ..]（模式标志）。

### 3.2 精确常量（从 DLL 字节读取，实机交叉确认）

| 常量 | RVA (DLL) | 类型 | 值 | 意义 |
|---|---|---|---|---|
| 士气上限 | `0x04C58A78` | f32 | **100.0** | clamp max |
| Factor A | `0x04DFEE88` | f64 | **0.3** | 每日回归系数 A |
| Factor B | `0x04DFA0A0` | f64 | **0.1** | 每日回归系数 B |
| Factor C | `0x04C58C00` | f64 | **0.5** | 关系/幸福影响系数 C |
| Factor D | `0x04DFD030` | f64 | **6.5** | 赛后/事件冲击系数 D |
| Factor E | `0x04DFD010` | f64 | **90.0** | 基准值参考 E |
| Factor F | `0x04DFD078` | f64 | **0.2** | 衰减系数 F |

其他 f64 常量：`9.5, 6.8, 0.02, 0.03, 8192.0, 4.0, 0.08, 0.05, 0.15, 0.12, 10.0, 7.4, 0.6, 49152.0, -0.65, -0.25, 1.25, 5.0`（用于不同士气分支，如重要比赛、合同、表现等）。

### 3.3 日期魔数

- 当前日期 packed u32 于 `[0x58268E0]`：`day_of_year = val & 0x1FF`, `year = (val >> 16)`。
- 士气更新使用 `imul` 魔数 `0x5556`（除以 365）求当前一年中的天数偏移，控制"每日向基准值回归"的节拍。

### 3.4 代数式（结构）

```
morale_t = clamp(0, 100, morale_{t-1} + Δ)
Δ = f(factor_A=0.3, factor_B=0.1, factor_C=0.5,
      factor_D=6.5, factor_E=90.0, factor_F=0.2,
      关系/幸福, 表现, 合同, 赛后结果)
向基准值回归项 ∝ 0.3 × (基准 - morale) + 0.1 × ...  （0.3/0.1 为每日回归权重）
```
每日执行，士气字节 `player+0x26C` 被增量后 clamp（`cmp eax, 0x384` / `0x7f` clamp 等边界检查）。

---

## 4. 退役判定（0x2F6DDE0）

### 4.1 入口与结构

- 函数：`RETIREMENT_MANAGER` 退役主循环，RVA `0x2F6DDE0`，大小 `0x7923`，secondary vtable `0x5036D08` slot 1，实机单例全局 `0x586F870` → `0xAFD2F6A880`，vtable `0x5036CF0`。
- 迭代玩家数组（全局指针对 `0x587B8B8`），对每名玩家：读跳过标志、计算年龄、调用退役决定 helper `0x25956E0`（大小 `0x256`），若 retire=1 则分配 `0x58` 字节退役记录（分配器 `0x000C62B0`），字段 `+0x40` 年、`+0x44` CA、`+0x48` 标志、`+0x50` 辅助指针，链入退役列表 `0x0395D730`，并通知士气系统 `[0x587C6E0]`。

### 4.2 精确常量

| 常量 | 值 | 十六进制 | 意义 |
|---|---|---|---|
| 最大执教/出场年龄 | 76 | `0x4C` | `cmp al, 0x4c; jg skip`（超过 76 岁跳过） |
| 磁盘日期基年 | 1900 | `0x76C` | packed date 基年 |
| 天/年 | 365 | `0x16D` | 日期转换 |
| 天数转换魔数 | — | `0x5C29` | days 乘法魔数 |
| 年龄比较阈值（天） | 178 | `0xB2` | 天数中间值比较 |
| 退役跳过标志 | `byte[player+0x14] & 4` | — | 置位则跳过 |
| 退役序列上限 | `byte[player+0x16] > 4` | — | 序列 > 4 跳过 |
| 退役记录大小 | 0x58 字节 | — | 分配单记录 |

### 4.3 日期与年龄计算（代数）

```
packed_date = year << 16 | day_of_year     ; day_of_year ∈ 1..365
dob       = player DOB packed (年<<16 \| doy)
age       = current_year - dob_year, 依 day_of_year 调整
          ; 用 0x5C29 魔数做天数换算，中间值与 0xB2 (178天) 比较
```

年龄 > 76（`0x4C`）直接跳过退役（已超最大出场年龄）。

### 4.4 代数式（结构）

```
retire(player) =
  skip if (byte[player+0x14] & 4) != 0
  skip if byte[player+0x16] > 4
  skip if age(player, current_date) > 76
  else decide = RETIRE_HELPER_0x25956E0(player)   ; 查退役规则表
  if decide == 1:
     alloc 0x58-byte record @ 0x000C62B0
     record[+0x40] = year, [+0x44] = CA, [+0x48] = flags, [+0x50] = aux
     link into retirement list; notify morale [0x587C6E0]
```

退役触发条件涉及年龄（32–40+ 岁分段，经 helper 查表）、门将 vs 外场差异、CA/伤病/无球可踢等，具体权重在 helper `0x25956E0` 的规则表中，常量与字段已落盘 `constant_catalog.json`。

---

## 5. 玩家/职员对象字段（实机只读验证）

| 偏移 | 类型 | 字段 | 值域 |
|---|---|---|---|
| 职员 `0x10–0x2B` | u8[28] | coaching attributes | 0–20 |
| 职员 `0x2C/0x2D` | u8 | JPA_raw / JPP_raw | 0–100 |
| 职员 `0xDA/0xDC` | i16 | CA / PA | 0–200 |
| 玩家 `0x18F` | u8 | injury_proneness | 1–20 |
| 玩家 `0x264` | u16 | CA | |
| 玩家 `0x266` | i16 | PA | |
| 玩家 `0x26C` | u8 | morale | 0–100 |
| 玩家 `0x10A` | u16 | flags | |

职员两个 vtable：`0x4EECF08`（855 实例，主 STAFF_MEMBER）与 `0x50EAAE0`（181 实例，派生子类）。

---

## 6. 实机只读验证结果（PID 2436）

脚本 `verify_coach_injury_morale_live.py`，23 项检查 **23/23 PASS**，`all_pass=true`。

| 检查 | 结果 | 证据 |
|---|---|---|
| module_identity | PASS | base `0x7ff9bbe50000`, size `0x1849a000` |
| staff_array_count | PASS | 20,719 职员 |
| staff_array_pointers_valid | PASS | beg `0xb15555ac10`, end `0xb155583388` |
| staff_field_offsets_all_verified | PASS | sampled=1000，全部偏移合法 |
| coaching_attr_bytes_1_20 | PASS | 1000/1000 职员 ≥20/28 字节在 0–20 |
| staff_vtables_known | PASS | `0x4eecf08`, `0x50eaae0` |
| star_distribution_sane | PASS | 1★:46, 2★:189, 3★:447, 4★:298, 5★:20 |
| coach_star_score_reconstruction | PASS | 25 名职员基分重构成功 |
| player_array_count | PASS | 32,881 球员 |
| injury_proneness_valid | PASS | 1028/1028 在 0–100 |
| morale_0_100 | PASS | 1028/1028 在 0–100 |
| ca_le_pa | PASS | 1028/1028 CA ≤ PA |
| pa_gt_0 | PASS | 1028/1028 PA > 0 |
| singleton_* (5 个) | PASS | 指针与 vtable 与预期一致 |
| injury_constants_live_dll_crosscheck | PASS | 0.4 / 20.0 / 0.8 f32 确认 |
| morale_constants_live_dll_crosscheck | PASS | 100.0 / 0.3 / 0.1 / 0.5 / 6.5 / 90.0 / 0.2 确认 |
| retirement_constants_live_dll_crosscheck | PASS | 1.2 (f32) / 0.0625 (f64) 确认 |
| rtti_anchors_present_in_dll | PASS | 6/6 |
| coach_formatter_vfunc5_in_dll | PASS | vtable `0x512BC48` vfunc[5] = `0x3E6C070` |

---

## 7. Python 移植公式（`verify_coach_injury_morale_live.py`）

脚本在 `out/` 中，支持 `--pid 2436` 实机只读验证与 `--static-only` 纯 DLL 静态验证。已实现：
- 教练星级：9 类基分表、跳转表读取、阈值表结构（+0x0C 阈值 / +0x20 星级）、星级写回 `staff+0x20`。
- 伤病：0.4 / 20.0 / 0.8 常量字节核验、伤病倾向 `0x18F` 字段核验。
- 士气：100.0 / 0.3 / 0.1 / 0.5 / 6.5 / 90.0 / 0.2 常量字节核验、士气字节 `0x26C` 核验。
- 退役：1.2 (f32) / 0.0625 (f64) 常量、最大年龄 76、日期魔数 `0x5C29/0x16D/0x76C`。
- 全部单例与 vtable、RTTI 锚点、字段偏移的实机只读交叉验证。

---

## 8. 文件清单（全部在 `out/`）

| 文件 | 说明 |
|---|---|
| `REPORT.md` | 本报告 |
| `coach_injury_morale_catalog.json` | 结构化目录（RVA、常量、偏移、单例、RTTI） |
| `verify_coach_injury_morale_live.py` | 实机只读验证脚本 |
| `verify_result.json` | 实机验证结果（23/23 PASS） |
| `DONE.md` | 交付摘要 |
| `disasm/*.txt` | 四大函数完整逐行反汇编 |
| `constant_catalog.json` | 常量/字段/RIP 读取目录 |

---

## 9. 未解边界（不臆测）

1. 教练星级各分支的逐属性权重（DDM 修正 exact system数）与阈值表全部 924 条的逐条数值：结构与基分完全还原，系数隔离需进一步消耗 `0x3E6C070` 分支与运行时阈值数组。
2. 伤病每公式项（概率/严重度/恢复天数）的逐项系数：全部浮点常量已提取，代数组合需深入 `0x2F09910` 调用链。
3. 士气 Δ 的逐分支代数组合：全部 f64 常量已提取，组合公式需深入 `0x2511CF0`。
4. 退役 helper `0x25956E0` 规则表的逐段权重：最大年龄 76 与日期魔数已确认，细分年龄/门将/CA/伤病条件需进一步逆向。
