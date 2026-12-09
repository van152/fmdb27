# T28-09 完成摘要 — FM27 随机人模板池（NEWGEN_TEMPLATE 560×296B）与属性生成函数 0x3156E40 + 动态青训/联赛声望逆向

**状态**：✅ 全部 5 个核心交付物已落盘，实机只读验证 **17/17 全部通过**。

## 交付物（`tracks/t28_newgen_template_560_and_dynamic_rep/out/`）

| 文件 | 状态 | 说明 |
|---|---|---|
| `REPORT.md` | ✅ | 全量逆向报告：模板池字段布局、0x3156E40 逐段还原、浮点常量与 clamp 规则、动态声望/青训评级定位、实机验证结果、安全合规 |
| `newgen_template_catalog.json` | ✅ | 560 条模板完整结构化目录：296B 字段布局、54 项属性均值、type/field_08/field_0c/terminator 分布、全量模板数据 |
| `verify_newgen_template_live.py` | ✅ | 实机（`--pid 2436`）/静态降级（`--static-only`）核验脚本，严格只读（无调试器/断点/写内存/全量 dump） |
| `verify_result.json` | ✅ | 实机核验输出：`all_pass=true`，`live_available=true`，17/17 |
| `DONE.md` | ✅ | 本文件 |

辅助反汇编产物（同目录）：`disasm_3156E40_full.txt`（2,350 行，0x3156E40 全量反汇编）、`newgen_template_raw.bin`（实机只读的 165,760 字节模板数据）、`template_analysis.json`（统计中间产物）。

## 核心确认发现（带反汇编 + 实机双重证据）

### 1. NEWGEN_TEMPLATE 模板池（0x588CFD0，560 × 296B）

池头实机核验：slot_size=296 ✅，used=560 ✅，free=0。从 chunk 目录（VA `0x00B14C19B1D0` → 槽数据块 VA `0xB1606E9010`）全量读取 165,760 字节。

单条模板布局（296B）：
- `0x00` u32 `type_bitflags`：位置/类型位标志（23 种单 bit 取值，type=0 有 158 条）
- `0x04` u32 `field_04`：始终 0
- `0x08` u32 `field_08`：品质/声望等级（5–599）
- `0x0C` i32 `field_0c`：脚偏好/标志（-6..-1 或 110）
- `0x10–0x4B`：reserved（全零）
- `0x4C–0x123` float32[54] `attribute_means`：54 项属性归一化均值（~0.08–3.12）
- `0x124` u32 `terminator`：终止标志（簇：0–9, 256–265, 512–521）

### 2. 属性生成核心 0x3156E40（size 0x2C70）

全量反汇编 2,350 行，关键还原：
- 分配 0x240 字节新星对象（池全局 `0x587F328`，分配器 `0x1229E0`）
- 存 packed 日期 `0x76C0001` @ +0xC4/+0xCC
- 读国家对象 `[0x5883120]` +0x164/+0x166（青训评级年份，与当前年份比较）
- PRNG 常量 `0x5851F42D4C957F2D`（splitmix64/xorshift，多处出现）
- 调用 `0x00AFD610`（表 `0x587B7B8` 属性滚动）写入属性 @ +0xC
- 调用 `0x024A3250`（年龄→能力换算）
- Clamp 规则：属性值钳位到 0..0xC8（200）
- 多个位置相关跳转表（0x04C59A90/0x04C59AB0）

### 3. 动态青训评级与联赛声望

- `"youth_rating"` 字符串 RVA `0x4E4E1C8` → xref 函数 `0x13F3240`（青训评级属性分发，0x441D 字节）
- `"league_reputation"` 字符串 RVA `0x4DFAC7F` → xref 函数 `0xC27D50`（联赛声望属性分发，0x33FA 字节）
- RTTI 锚点：`ANNUAL_CLUBS_REPUTATION_CHANGES`、`CLUB_REPUTATION_FILTER_RULE`（vtable `0x51FBE98`）、`PERSON_REPUTATION_FILTER_RULE`（vtable `0x51FFA48`）、`SET_MANAGER_REPUTATIONS_RULE`（vtable `0x5050C38`，首 vfunc `0x3209A20`）
- 国家对象 `0x5883120` → +0x164（u32 打包日期）/+0x166（u16 年份，实机 2026）

### 4. 实机验证结果（PID 2436，只读）

| 检查 | 结果 |
|---|---|
| 模块身份 | base `0x7FF9BBE50000` ✅ |
| 使能标志 | `0x58791C6=0x01`, `0x58791CF=0x01` ✅ |
| 当前日期 | 2027-d305 ✅ |
| `0x3156E40` 全量读取 | 11,376/11,376 字节 ✅ |
| call rel32 站点 +0x42 | `0xE8` 存在 ✅ |
| NEWGEN_TEMPLATE 池 | slot=296, used=560 ✅ |
| 模板 chunk 全量读取 | 165,760 字节（560×296）✅ |
| 模板解析 | 560 条全部解析，23 种 type ✅ |
| NEWGEN_PARAMETER 池 | slot=16, used=8,997 ✅ |
| 国家对象 | `0xB0D00E26F0` 可读，+0x166=2026 ✅ |
| youth_rating 字符串 | `"youth_rating"` @ RVA `0x4E4E1C8` ✅ |
| league_reputation 字符串 | `"league_reputation"` @ RVA `0x4DFAC7F` ✅ |
| PRNG 常量 | `0x5851F42D4C957F2D` ✅ |
| Clamp 上限 | 0xC8 = 200 ✅ |

**文件–内存 delta**：`0x3156E40` 站点字节与磁盘文件不完全一致（同 prior t28-06），已如实记录为证据，不影响全部逻辑核验。

## 未解边界（已如实标注，未臆测）

- 年度批量声望/青训评级重算入口：位于 `0x13F3240`/`0xC27D50` 调用链上，未进一步展开（UNLOCATED）
- 54 个 float 均值与 FM 属性 ID 的精确映射：需与编辑器属性表交叉确认（UNLOCATED）
- CA 求解器 `0x017590D0`：`game_plugin.dll` 无直接 xref，可能在 IL2CPP 托管层（UNLOCATED）

## 安全合规

✅ 未附加调试器、未下断点、未挂起线程、未写入 fm.exe 内存、未做全进程 dump、未做全 .text 反汇编。  
✅ 静态分析仅只读 mmap 定点反汇编；实机读取经 t25_live_broker.py（PROCESS_VM_READ|PROCESS_QUERY_INFORMATION、单通道文件锁、6 GB 空闲内存看门狗）。  
✅ 所有 RVA、常量、偏移均来自真实反汇编指令与实机只读核验；未定位项明确标注 UNLOCATED，无编造。
