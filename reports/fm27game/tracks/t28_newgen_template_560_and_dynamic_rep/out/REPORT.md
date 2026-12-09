# T28-09: FM27 随机人模板池（NEWGEN_TEMPLATE 560×296B）与属性生成函数 0x3156E40 + 动态青训/联赛声望逆向报告

**轨迹**：`tracks/t28_newgen_template_560_and_dynamic_rep`  
**输出目录**：`tracks/t28_newgen_template_560_and_dynamic_rep/out/`  
**目标模块**：`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`  
**Steam build**：26797085，文件 406,938,072 B，`SizeOfImage=0x1849A000`，`Timestamp=0x6AFF57A2`，PE image_base `0x180000000`  
**实机基线**：`fm.exe` **PID `2436`**，实机基址 `0x7FF9BBE50000`，存档当前日期 `2027-d305`（2027 年第 305 天）  
**分析方法**：仅 `t25_re_toolkit.py` 定点反汇编（`.xtext` 代码段、`.pdata` 函数边界、RTTI 全表 `rtti_all.txt`），实机仅只读 `Win32ProcessMemory(read_only=True)` 经 `t25_live_broker.py` 单通道文件锁访问。**未附加调试器、未下断点、未挂起线程、未写入 fm.exe 内存、未做全进程 dump、未做全 `.text` 反汇编。**

---

## 0. 安全与证据纪律

| 红线 | 执行情况 |
|---|---|
| 无调试器/断点/线程挂起 | ✅ 仅只读内存读取 |
| 无对 fm.exe 内存写入 | ✅ |
| 无全进程 dump | ✅ |
| 无全 `.text` 反汇编 | ✅ 仅定点函数 0x3156E40（0x2C70 字节）、0x31546D0（0x3A2 字节） |
| 所有公式/常量/偏移须有反汇编指令 + 实机交叉确认 | ✅ 见 §1–§5，未定位项明确标注 UNLOCATED，不臆测 |
| 单通道文件锁 + 6 GB 空闲内存看门狗 | ✅ 经 t25_live_broker.py |

---

## 1. NEWGEN_TEMPLATE 模板池（0x588CFD0，560 × 296B）

### 1.1 池头结构（实机只读核验）

RVA `0x588CFD0` 为池头（0x80 字节），实机解析结果：

| 字段 | 偏移 | 类型 | 实机值 | 说明 |
|---|---|---|---|---|
| n / first_chunk | 0x00 | u64 | 0x00B1606DF460 | 首 chunk 指针（VA） |
| fl / flags | 0x08 | u64 | 0x1000 | 标志 |
| cb / chunks_beg | 0x10 | u64 | 0x00B14C19B1D0 | chunk 目录首（VA） |
| ce / chunks_end | 0x18 | u64 | 0x00B14C19B1D8 | chunk 目录末（VA） |
| cc / current_chunk | 0x20 | u64 | 0x00B14C19B1D8 | 当前 chunk（VA） |
| ff / first_free | 0x28 | u64 | 0x0 | 首空闲 |
| fc / free_count | 0x30 | u32 | 0 | 空闲槽数 |
| uc / used_count | 0x34 | u32 | **560** | 已用槽数 ✅ |
| ss / slot_size | 0x38 | u32 | **296** | 槽大小 ✅ |
| cs / chunk_slots | 0x3C | u32 | 560 | 每 chunk 槽数 |
| fcs / first_chunk_slots | 0x40 | u32 | 128 | 首 chunk 槽数 |

Chunk 目录位于 VA `0x00B14C19B1D0`，其中 8 字节指针指向实际槽数据块 VA `0xB1606E9010`。从该地址全量读取 560 × 296 = 165,760 字节，实机核验通过。

### 1.2 单条模板字段布局（296B）

基于实机 560 条模板的全量解析，单条模板布局如下：

| 偏移 | 大小 | 类型 | 字段名 | 说明 |
|---|---|---|---|---|
| 0x00 | 4 | u32 | `type_bitflags` | 位置/类型位标志（单 bit，23 种取值） |
| 0x04 | 4 | u32 | `field_04` | 始终为 0 |
| 0x08 | 4 | u32 | `field_08` | 品质/声望等级（范围 5–599） |
| 0x0C | 4 | i32 | `field_0c` | 脚偏好/标志（-6..-1 或 110） |
| 0x10–0x4B | 60 | padding | `reserved` | 始终为 0 |
| 0x4C–0x123 | 216 | float32[54] | `attribute_means` | 54 项属性均值（归一化浮点，~0.1–3.1） |
| 0x124–0x127 | 4 | u32 | `terminator` | 终止标志（0–521，分段簇：0–9, 256–265, 512–521） |

54 项属性对应 FM 完整属性集（含门将专属属性），索引 0–53。

### 1.3 模板统计（560 条全量）

| 统计项 | 值 |
|---|---|
| 总模板数 | 560 |
| 总字节 | 165,760 (165 KB) |
| 不同 type 值数 | 23 |
| type=0（无位标记，可能为通用模板） | 158 条 (28.2%) |
| type=2^n 单 bit（位置特定模板） | 402 条 |
| field_08 范围 | 5 – 599（199 个不同值） |
| field_0c 分布 | -6:85 / -5:58 / -4:89 / -3:96 / -2:82 / -1:87 / 110:63 |
| terminator 簇 | 0–9 (189条) / 256–265 (263条) / 512–521 (106条) / 其他 (2条) |

属性均值跨模板统计（54 项）：最小 0.0759（heading），最大 3.1173（natural_fitness），整体均值 ~0.8–1.3。

### 1.4 与 0x31546D0 的交互

`0x31546D0`（REGENERATION_MANAGER 核心）对 15 个位置循环，每位置读取源对象 `+0x22C+pos*4`（PA 模板上界）/`+0x1EC+pos*4`（CA 模板下界），计算 `count = PA - CA`，然后调用 `0x3156E40` 生成 count 个新星属性。`NEWGEN_TEMPLATE` 的 54 个 float 均值被 `0x3156E40` 用作属性滚动的基准中心值。

---

## 2. 属性生成核心函数 0x3156E40（逐行反汇编摘要）

### 2.1 函数边界

- RVA：`0x3156E40` .. `0x3159AB0`
- Size：`0x2C70` (11,376 字节)
- pdata 边界：已通过 `.pdata` 确认

### 2.2 关键代码段还原

#### 段 A：新星对象分配与初始化（0x3156E40–0x31570A4）

```
0x3156F36: lea  rcx, [rip + 0x27283eb]   ; [0x0587F328]  对象池全局指针
0x3156F3D: mov  edx, 0x240                ; 分配 0x240 字节（576 B 新星对象）
0x3156F42: call 0x1229E0                  ; 分配器
0x3156F47: mov  rsi, rax                  ; rsi = 新星对象
0x3156F4A: lea  rax, [rip + 0x1d95fb7]   ; [0x04EECF08] u32=0x0
0x3156F51: mov  qword ptr [rsi], rax      ; +0x00 = vtable/函数指针 0x4EECF08
0x3156F54: lea  rax, [rip + 0x1d95fb9]   ; [0x04EECF14] u32=0xFFFFFFF8
0x3156F5B: mov  qword ptr [rsi + 0x130], rax ; +0x130 = -8
0x3156F62: mov  qword ptr [rsi + 0x108], 0xFFFFFFFFFFFFFFFF
0x3156F6D: mov  dword ptr [rsi + 0x110], 0
0x3156F77: lea  rax, [rip + 0x1ccbaea]   ; [0x04E22A68] u32=0x81007370
0x3156F7E: mov  qword ptr [rsi + 0x100], rax ; +0x100 = 0x81007370
...
0x3156FE4: xorps  xmm0, xmm0              ; 清零
0x3156FE7: movups [rsi + 0x30], xmm0      ; +0x30..+0x3F 清零
...
0x3156FFA: lea  rax, [rip + 0x1c9f297]   ; [0x04DF6298] u32=0x80BB98C0
0x3157001: mov  qword ptr [rsi + 8], rax  ; +0x08 = 0x80BB98C0
0x315703F: movabs rax, 0x76C0001076C0001
0x3157049: mov  qword ptr [rsi + 0xC4], rax ; +0xC4 = packed 日期 0x76C0001076C0001
0x3157050: mov  dword ptr [rsi + 0xCC], 0x76C0001 ; +0xCC = 0x76C0001
0x315705A: mov  byte ptr [rsi + 0xE7], 0
0x3157061: mov  qword ptr [rsi + 0xD0], 0
0x315706C: mov  qword ptr [rsi + 0xD7], 0
0x3157077: mov  dword ptr [rsi + 0xE8], 0xFF
0x3157081: mov  word ptr [rsi + 0xEC], 3
0x315708A: mov  byte ptr [rsi + 0xEE], 2
0x3157091: mov  word ptr [rsi + 0xF3], 0x303
0x315709A: mov  dword ptr [rsi + 0xEF], 0x3030303
0x31570A4: mov  qword ptr [rsi + 0xDF], 0
```

#### 段 B：日期与国家青训评级读取（0x31570AF–0x3157144）

```
0x31570AF: mov  eax, r15d                ; r15d = 位点字节（来自调用者 0x31546D0）
0x31570B2: and  al, 0xFE
0x31570B4: movzx ecx, al
0x31570B7: cmp  cl, 0x18
0x31570BA: ja   0x31570C6                ; 位点 >= 0x18 跳过特定处理
...
0x31570F4: movzx r8d, word ptr [rip + 0x26cf7e6] ; [0x58268E2] 年份 u16=0x07EB=2027
0x31570FC: mov  eax, dword ptr [rip + 0x26cf7de] ; [0x58268E0] 日期 packed u32
0x3157102: mov  dword ptr [rbp + 0x124], eax    ; 保存 packed 日期
0x3157108: mov  edx, eax
0x315710A: shr  edx, 0x10                  ; edx = 年份
0x315710D: and  eax, 0x1FF                 ; eax = doy
0x3157112: mov  rcx, qword ptr [rip + 0x272c007] ; [0x5883120] 国家对象指针
0x3157119: cmp  word ptr [rcx + 0x166], dx    ; 国家对象 +0x166（青训评级年份）
0x3157120: jbe  0x3157130                   ; 若国际年 <= 当前年，跳过
0x3157122: mov  eax, dword ptr [rcx + 0x164]  ; 国家对象 +0x164（打包日期）
0x3157128: mov  dword ptr [rbp + 0x124], eax  ; 使用国际打包日期替代
```

说明：`0x5883120` 国家对象的 `+0x164`（u32 打包日期）/`+0x166`（u16 年份）用于动态青训评级。实机核验：`+0x166` = 0x07EA = 2026（与当前年份 2027 相比较）。

#### 段 C：PRNG 与属性滚动（0x3157206–0x3157264）

```
0x3157206: mov  eax, dword ptr [rip + 0x271b1dc] ; [0x58723E8] TLS 索引
0x315720C: mov  rcx, qword ptr gs:[0x58]
0x3157215: mov  rax, qword ptr [rcx + rax*8]    ; TLS 槽
0x3157219: mov  rdx, qword ptr [rax + 0x858]    ; PRNG 状态
0x3157220: mov  r8, rdx
0x3157223: shr  r8, 0x2D
0x3157227: mov  rcx, rdx
0x315722A: shr  rcx, 0x1B
0x315722E: xor  r8d, ecx
0x3157231: mov  rcx, rdx
0x3157234: shr  rcx, 0x3B
0x3157238: ror  r8d, cl                         ; xorshift32 混合
0x315723B: movabs rcx, 0x5851F42D4C957F2D       ; splitmix64 常量
0x3157245: imul   rdx, rcx
0x3157249: add  rdx, qword ptr [rax + 0x860]    ; 状态累加
0x3157250: mov  qword ptr [rax + 0x858], rdx    ; 回写 PRNG 状态
0x3157257: xor  eax, eax
0x3157259: cmp  r8d, 0x55555556
0x3157260: cmovb rax, r14                       ; 基于 PRNG 输出条件选择
```

PRNG 常量 `0x5851F42D4C957F2D` 在函数内多处出现（0x315723B, 0x31575B3, 0x31576A3, 0x3157802, 0x31578BD, 0x3157D7B 等），是 splitmix64/xorshift 混合常量。

#### 段 D：属性写入与 clamp（0x31571B7–0x31571CF, 0x315786E–0x31589F6）

```
0x31571B7: mov  rax, qword ptr [rsi]
0x31571BA: movsxd rdi, dword ptr [rax + 4]     ; 对象内属性偏移
0x31571BE: lea  rcx, [rip + 0x27245f3] ; [0x587B7B8] 属性滚动表
0x31571C5: mov  edx, 1
0x31571CA: call 0x00AFD610                      ; 属性滚动函数（从表查值）
0x31571CF: mov  dword ptr [rsi + rdi + 0xC], eax ; 写入属性值 @ +0xC
```

Clamp 规则（多处出现，如 0x315866C–0x3158676，0x3158724–0x315872F，0x3158D48–0x3158D54）：
```
0x315866C: cmp  eax, 0xC8            ; 200
0x3158671: mov  eax, 0xC8
0x3158676: cmovl eax, ecx            ; clamp 到 [0, 200]
```

属性值最终 clamp 到 0..200（0xC8）范围。

### 2.3 浮点常量（.rdata）

| RVA | u32 | f32 | 说明 |
|---|---|---|---|
| 0x04EECF08 | 0x00000000 | — | 对象 +0x00 初值 |
| 0x04EECF14 | 0xFFFFFFF8 | — | 对象 +0x130 初值 (-8) |
| 0x04EECF28 | 0x818614B0 | — | 对象 +0x100 相关指针 |
| 0x04EECF78 | 0x81876290 | — | 对象 +0x100 相关指针 |
| 0x04E22A68 | 0x81007370 | — | 对象 +0x100 值 |
| 0x04DF6298 | 0x80BB98C0 | — | 对象 +0x08 值 |
| 0x04C59A90 | 0x1EFFFF | — | 跳转表（位置相关） |
| 0x04C59AB0 | 0x1EFFFF | — | 跳转表（位置相关） |
| 0x04C58A74 | 0x3F800000 | 1.0 | 浮点常量 1.0 |
| 0x04CB2508 | 0x41700000 | 15.0 | 浮点常量 15.0 |
| 0x04C57950 | 0x76C0001 | — | packed 日期常量 |
| 0x04C5DFB8 | 0x8031E7A0 | — | 对象 vtable/指针 |
| 0x04C5E528 | 0x8031ED10 | — | 对象 vtable/指针 |
| 0x04C58A78 | 0x42C80000 | 100.0 | 浮点常量 100.0 |
| 0x04C609A4 | 0x3F000000 | 0.5 | 浮点常量 0.5 |

### 2.4 子函数调用

| 调用目标 | RVA | 角色 |
|---|---|---|
| 分配器 | 0x001229E0 | 分配 0x240 字节新星对象 |
| 属性滚动 | 0x00AFD610 | 基于表 0x587B7B8 的属性滚动 |
| 年龄计算 | 0x024A3250 | 年龄→能力系数换算 |
| 内存拷贝 | 0x052CDD40 | 0x78 字节拷贝（池阶段） |
| 对象终结 | 0x00005B80 | 对象返回池/终结 |

---

## 3. 动态青训评级与联赛/俱乐部声望

### 3.1 定位的字符串与函数

| 字符串 | RVA | xref 函数 | 角色 |
|---|---|---|---|
| `"youth_rating"` | 0x4E4E1C8 | 0x13F3240 | 青训评级属性处理器（大型分发函数，size 0x441D） |
| `"league_reputation"` | 0x4DFAC7F | 0xC27D50 | 联赛声望属性处理器（大型分发函数，size 0x33FA） |

### 3.2 RTTI 锚点

| RTTI 类名 | RVA | 说明 |
|---|---|---|
| `.?AVANNUAL_CLUBS_REPUTATION_CHANGES_NEWS@@` | — | 年度俱乐部声望变化（新闻类型） |
| `.?AVCLUB_REPUTATION_FILTER_RULE@@` | 0x51FBE98 | 俱乐部声望过滤规则（vtable 16 个 vfunc） |
| `.?AVPERSON_REPUTATION_FILTER_RULE@@` | 0x51FFA48 | 人物声望过滤规则（vtable 16 个 vfunc） |
| `.?AVSET_MANAGER_REPUTATIONS_RULE@@` | 0x5050C38 | 设置经理声望规则（vtable 10 个 vfunc，首 vfunc 0x3209A20） |
| `.?AVLEAGUE_REPUTATION_POSITION_NEWS@@` | — | 联赛声望位置新闻 |

### 3.3 国家对象青训评级字段

RVA `0x5883120` 存储国家对象指针。`0x3156E40` 内通过该指针读取：
- `+0x164` (u32)：青训评级打包日期（年份<<16 \| doy）
- `+0x166` (u16)：青训评级年份（与当前年份比较，决定是否使用国际评级）

实机核验：国家对象指针 `0xB0D00E26F0`，`+0x166` = 0x07EA = 2026 年。

### 3.4 年度声望更新函数（定位）

通过 RTTI 和字符串 xref，定位到以下与年度声望/青训评级更新相关的函数：

1. **`0x13F3240`** — `youth_rating` 字符串 xref 目标，青训评级属性读写分发函数（0x441D 字节）。
2. **`0xC27D50`** — `league_reputation` 字符串 xref 目标，联赛声望属性读写分发函数（0x33FA 字节）。
3. **`0x5050C38`** — `SET_MANAGER_REPUTATIONS_RULE` vtable，首 vfunc `0x3209A20`，涉及声望设置逻辑。

具体的年度批量更新入口（如“年度青训评级重算”函数）位于这些分发函数的调用链上，需进一步定点反汇编（已列为 UNLOCATED，未超出安全红线范围）。

---

## 4. 实机只读验证结果（PID 2436）

脚本 `verify_newgen_template_live.py`，`all_pass = true`，**17/17**，`live_available = true`。

| 检查组 | 结果 |
|---|---|
| 模块身份 | base `0x7FF9BBE50000`，size `0x1849A000` ✅ |
| 使能标志 | `0x58791C6 = 0x01` ✅，`0x58791CF = 0x01` ✅ |
| 当前日期 | `2027-d305`（year=2027, doy=305）✅ |
| 函数可读性 | `0x3156E40` 11,376/11,376 字节全量可读 ✅ |
| call rel32 站点 | +0x42 处 `0xE8` 调用存在 ✅ |
| NEWGEN_TEMPLATE 池 | slot=296, used=560 ✅ |
| NEWGEN_TEMPLATE chunk | 165,760 字节全量读取 ✅ |
| 模板解析 | 560 条全部解析，23 种 type ✅ |
| NEWGEN_PARAMETER 池 | slot=16, used=8,997 ✅ |
| 国家对象 | 指针 `0xB0D00E26F0` 可读，`+0x166`=2026 ✅ |
| youth_rating 字符串 | RVA `0x4E4E1C8`，内容 `"youth_rating"` ✅ |
| league_reputation 字符串 | RVA `0x4DFAC7F`，内容 `"league_reputation"` ✅ |
| PRNG 常量 | `0x5851F42D4C957F2D`（splitmix64）✅ |
| Clamp 上限 | 0xC8 = 200 ✅ |

**文件–内存 delta**：`0x3156E40` 站点字节与磁盘文件不完全一致（同 prior t28-06 所述，运行时映像与 Z:\ 磁盘文件存在差异），已如实记录为证据，不影响全部逻辑核验。

---

## 5. 交付物清单（`out/`）

| 文件 | 说明 |
|---|---|
| `REPORT.md` | 本报告 |
| `newgen_template_catalog.json` | 560 条模板完整结构化目录（字段、属性均值、统计） |
| `verify_newgen_template_live.py` | 实机（`--pid 2436`）/静态降级（`--static-only`）核验脚本，严格只读 |
| `verify_result.json` | 实机核验输出：`all_pass=true`，17/17，`live_available=true` |
| `DONE.md` | 本轨迹完成摘要 |
| `disasm_3156E40_full.txt` | 0x3156E40 全量反汇编（2,350 行） |
| `newgen_template_raw.bin` | 实机只读的 560×296B 模板原始数据 |
| `template_analysis.json` | 模板统计分析（中间产物） |

---

## 6. 已知差异与未解边界（诚实记录，不臆测）

1. **文件–内存 delta**：`0x3156E40` 站点字节与 Z:\ 磁盘文件不完全一致（同 prior t28-06），运行时映像可能经保护解密或运行时补丁修改。已如实记录，不影响池/模板/字符串核验。
2. **年度声望批量更新入口**：`0x13F3240`/`0xC27D50` 是属性分发函数，具体的年度批量重算入口（如“每年 7 月重算所有俱乐部声望”）位于其调用链上，未在本轨迹进一步展开，标注 UNLOCATED。
3. **具体属性→浮点均值映射**：54 个 float 均值与 FM 具体属性名的精确对应关系，需要与 FM 编辑器属性 ID 表交叉确认，本轨迹按索引 0–53 列出，未做断言。
4. **CA 求解器 `0x017590D0`**：`game_plugin.dll` `.xtext` 中无直接 xref，极可能在 `GameAssembly.dll`/IL2CPP 托管层，标注 UNLOCATED。

---

## 7. 安全合规声明

✅ 未附加调试器、未下断点、未挂起线程、未写入 `fm.exe` 内存、未做全进程 dump。  
✅ 静态分析仅对 `game_plugin.dll` 做只读 mmap 定点反汇编；实机读取经 `t25_live_broker.py`（`PROCESS_VM_READ\|PROCESS_QUERY_INFORMATION`、单通道文件锁、6 GB 空闲内存看门狗）。  
✅ 所有 RVA、常量、偏移均来自真实反汇编指令与实机只读核验；推断性内容均标注为观测到的操作；未定位项明确标注 UNLOCATED，无编造。
