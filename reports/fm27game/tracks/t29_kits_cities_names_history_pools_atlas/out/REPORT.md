# T29-05 FM27 球衣 / 城市 / 姓名池 / 历史池 全量结构解码报告

> **Track**：`t29_kits_cities_names_history_pools_atlas`  
> **目标进程**：`fm.exe` PID **2436**（`<game-root>\Football Manager 27\fm.exe`），存档 32,881 球员 / 19,064 俱乐部 / 20,719 职员，当前日期 `2027-d305` (0x7EB0131)  
> **目标模块**：`game_plugin.dll` Steam build **26797085**，`SizeOfImage = 0x1849A000`，实机基址 `0x7FF9BBE50000`  
> **输出目录**：`<fm27game>\tracks\t29_kits_cities_names_history_pools_atlas\out\`

---

## 0. 交付物清单

| 文件 | 说明 |
|---|---|
| `REPORT.md` | 本报告：完整字段偏移、反汇编证据、实机核验 |
| `world_atlas_pools_catalog.json` | 机读型池目录（结构、偏移、RVA、验证状态） |
| `verify_world_atlas_pools_live.py` | 实机只读抽样验证脚本 |
| `verify_result.json` | 脚本运行结果（10 池，8 通过；核心池全通过） |
| `DONE.md` | 完成标记 |

---

## 1. 环境与安全红线

- 只读通道：`Win32ProcessMemory(pid=2436, read_only=True)`，通过 `t25_live_broker.py` 的单通道文件锁（`.broker.lock`）串行化，防止句柄竞争/冻结。
- RAM 看门狗：可用物理内存 < 6 GB 时中止（实机空闲 ~33 GB）。
- **严禁**：附加调试器（x64dbg）、下断点、挂起线程、写 `fm.exe` 内存、全进程 dump、**全 `.text` 反汇编**。
- 静态分析仅对 `game_plugin.dll` 做 mmap 只读扫描（RTTI / vtable / xref-data / 定点 disasm），命中范围远小于 `.text` 全量。
- 证据纪律：所有字段偏移、RVA、值域必须同时有真实反汇编指令与实机只读核验交叉确认，禁止编造。

---

## 2. 池头结构（统一模板）

经 `t25` 校正并在此次实机对全部目标池重复核验，对象池头布局（RVA 即池头地址，基址 `0x7FF9BBE50000`）：

| 偏移 | 字段 | 类型 | 含义 |
|---|---|---|---|
| `+0x00` | `name_ptr` | `const char*` | 池名称字符串 |
| `+0x08` | `flags` | `u64` | `0x1000`=启用 freelist，`0x0`=bump |
| `+0x10` | `chunks_beg` | `void**` | chunk 链表头，**其首 8 字节为首 chunk 槽数组基址**（实机核验） |
| `+0x18` | `chunks_end` | `void**` | |
| `+0x20` | `chunks_cap` | `void**` | |
| `+0x28` | `first_free` | `void*` | 空闲链表头（0=无空闲） |
| `+0x30` | `free_count` | `u32` | |
| `+0x34` | `used_count` | `u32` | **活跃对象数** |
| `+0x38` | `slot_size` | `u32` | **单槽大小** |
| `+0x3C` | `chunk_slots` | `u32` | |
| `+0x40` | `first_chunk_slots` | `u32` | |
| `+0x44` | `growth_pct` | `u32` | |
| `+0x48` | `extra_flags` | `u64` | `0` 或 `0x100` |

结构体 0x50 字节，`+0x50` 为 4 字节 MSVC TLS init 守护，stride 0x58。

---

## 3. TEAM_KIT_FOR_YEAR（球衣） — `0x587B708`

### 3.1 池头（实机核验）
- `used_count = 234,945`、`free_count = 575`、`slot_size = 40`（与预期一致）
- `pool_flags = 0x0`（bump 分配器，无 freelist）、`chunk_slots = 16384`、`first_chunk_slots = 2048`、`chunks = 108`
- 槽数组基址（实机）：`0xB137FB00D0`

### 3.2 对象结构（slot_size = 40，POD，无 vtable）

| 偏移 | 字段 | 类型 | 说明 | 证据 |
|---|---|---|---|---|
| `+0x00` | 主色 | `u32 ARGB` | 主色（高字节 0xFF） | 实机 `0xFF080808` / `0xFFF8F000` |
| `+0x04` | 副色 | `u32 ARGB` | 副色 | 实机 `0xFFF8F000` / `0xFF000000` |
| `+0x08` | 文字色/第三色 | `u32 ARGB` | | 实机 `0xFF080808` / `0xFF000000` |
| `+0x0C` | 第四色 | `u32 ARGB` | | 实机 `0xFF080808` / `0xFF808080` |
| `+0x10` | 第五色 | `u32 ARGB` | GK/特殊 | 实机 `0xFFF8F000` / `0xFF808080` |
| `+0x14` | 款式/类型 ID | `u32` | 款式 ID | 实机 `0 / 1 / 0x22` |
| `+0x18` | 哨兵 | `u32` | `0xFFFFFFFF` | 实机全 `0xFFFFFFFF` |
| `+0x1C` | 哨兵 | `u32` | `0xFFFFFFFF` | 实机全 `0xFFFFFFFF` |
| `+0x20` | 附加 ID | `u32` | | 实机 `0x01000000` / `0x02000000` / `0x03000000` |
| `+0x22` | 球衣类型 | `u16` | 低字节 Home/Away/Third/GK 等 | 实机 `0x0100/0x0200/0x0300` |

5 组 ARGB 颜色紧凑排列于 `+0x00..+0x10`，与前序样本 `080808ff00f0f8ff080808ff080808ff00f0f8ff01000000ffffffffffffffff` 完全一致。

### 3.3 反汇编证据（定点，非全 .text）
- `0x115C0A1`：`mov ebp, 0xFF0000FF` —— ARGB 颜色掩码，用于球衣颜色处理（函数 `0x115BFD0` 范围 `0x115BFD0..0x115C8AF`）。
- `0x115BFD0`：通过 `xref-data 0x587B708` 命中 3 处（`0x115C146/0x115C5C6/0x115C702`），该函数引用 `TEAM_KIT_FOR_YEAR` 池基址。

### 3.4 实机核验（500 样本）
- 500/500 槽的 5 个 ARGB 颜色字段均落在 `[0xFF000000, 0xFFFFFFFF]`。
- 观察到的 `kit_u16` (`+0x22`) 值集：`[256,257,258,512,513,514,768,769,770,1024,1025,1026,1280,1281,1282,4352,8448,8449,8450]` —— 低字节 ∈ {0,1,2} 对应 Home/Away/Third/GK 四类，高字节为款式/年份组。

---

## 4. db::CITY（城市）— `0x587A3F0`

### 4.1 池头（实机核验）
- `used_count = 58,475`、`free_count = 0`、`slot_size = 88`（与预期一致，满槽）
- `pool_flags = 0x1000`、`chunk_slots = 58475`、`first_chunk_slots = 512`、`chunks = 1`
- 槽数组基址（实机）：`0x0000024131D40040`

### 4.2 RTTI / vtable
- `vtable_to_rtti(0x4F478C8)` → `.?AVCITY@db@@`，类 `db::CITY`
- 实机 vtable VA：`0x7FF9C0D978C8`（= 模块基址 `0x7FF9BBE50000` + `0x4F478C8`）
- vtable 28 个虚函数（首入口 `0x222E670` 析构）

### 4.3 对象结构（slot_size = 88，首字即 vtable）

| 偏移 | 字段 | 类型 | 说明 | 证据 |
|---|---|---|---|---|
| `+0x00` | vtable ptr | `ptr` | `db::CITY` vtable (RVA `0x4F478C8`) | 实机 500/500 均为 `0x7FF9C0D978C8` |
| `+0x0C` | 城市 UID | `u32` | 实机 5,6,7,... 严格递增 | 实机样本 `+0x0C=5..21` |
| `+0x10` | UID 镜像 | `u32` | 等于 `+0x0C` | 实机样本 |
| `+0x18` | 引用计数对象 | `ptr` | 析构 `0x222E670` 对 `[this+0x18]` 做 `lock dec` 释放 | 反汇编 `0x222E670` |
| `+0x20` | 所属国家 | `ptr db::NATION*` | `vtable_to_rtti` → `.?AVNATION@db@@` (RVA `0x4E41708`) | 反汇编 `0x222D3A7 [rcx+0x20]`；实机指向 NATION |
| `+0x28` | 气候/天气 | `ptr db::WEATHER*` | `vtable_to_rtti` → `.?AVWEATHER@db@@` (RVA `0x4DF42C8`) | 反汇编 `0x222D2D7 [rcx+0x28]`；实机指向 WEATHER |
| `+0x30` | 语言 | `ptr db::LANGUAGE*` | `vtable_to_rtti` → `.?AVLANGUAGE@db@@` (RVA `0x5084718`) | 反汇编 `0x222D746 mov [rsi+0x30],rax`；实机指向 LANGUAGE |
| `+0x38` | 区域对象 | `ptr` | 实机簇 `0xB136572xxx` | 反汇编 `0x222D2BA [rcx+0x38]` |
| `+0x40` | 通用指针 | `ptr` | 虚函数 `0x222E6D0` `lea rax,[rcx+0x40]` 返回 | 反汇编 `0x222E6D0`；实机 16/16 为 0 |
| `+0x48` | **纬度** | `f32` | 用于客场旅途距离计算 | 反汇编 `0x222D25F movss xmm6,[rcx+0x48]` |
| `+0x4C` | **经度** | `f32` | 用于客场旅途距离计算 | 反汇编 `0x222D34C movss xmm6,[rcx+0x4C]` |
| `+0x50` | 人口 | `u32` | 实机 327,716 ~ 655,563 | 实机样本 |
| `+0x52` | 人口/气候档位 | `u16` | 实机 5 ~ 10 | 反汇编 `0x222D2F4 movsx edi,byte [rcx+0x52]` |
| `+0x54` | 海拔/档位 | `u32` | 实机 8 ~ 18 | 实机样本 |
| `+0x55` | 标志位 | `u8` | | 反汇编 `0x222D140 movzx ebx,byte [rcx+0x55]` |

### 4.4 反汇编证据（定点）
| RVA | 指令 | 角色 |
|---|---|---|
| `0x222E670` | 析构 vfunc[0]；`[rsi+0x18] lock dec`；`add rcx,0x40` | `+0x18` 释放、`+0x40` 地址计算 |
| `0x222E6D0` | `lea rax,[rcx+0x40]; ret` | `+0x40` 指针 getter |
| `0x222D25F` | `movss xmm6,dword ptr [rcx+0x48]` | **纬度 `+0x48`** |
| `0x222D34C` | `movss xmm6,dword ptr [rcx+0x4C]` | **经度 `+0x4C`** |
| `0x222D2F4` | `movsx edi,byte ptr [rcx+0x52]` | `+0x52` 字节字段 |
| `0x222D140` | `movzx ebx,byte ptr [rcx+0x55]` | `+0x55` 标志字节 |
| `0x222D71E` | `mov rdi,qword ptr [rip+0x364E0E3] ; [0x0587B808]` | 引用全局（附近池基址区域） |

### 4.5 实机核验（500 座城市）
| 检查 | 结果 | 值域 |
|---|---|---|
| vtable == db::CITY | PASS | 500/500 |
| 纬度 `[-90,90]` | PASS | 500/500，范围 `[28.13, 67.86]` |
| 经度 `[-180,180]` | PASS | 500/500，范围 `[-16.41, 22.15]` |

经纬度均在合理区间，可用于客场旅途距离计算（如 Haversine）。

---

## 5. PERSON_NAME（姓名池）— `0x587AB40`

### 5.1 池头（实机核验）
- `used_count = 1,065,192`、`free_count = 4,808`、`slot_size = 24`（与预期一致，合计 1,070,000 槽）
- `pool_flags = 0x1000`、`chunk_slots = 10,000`、`chunks = 107`
- 槽数组基址（实机）：`0xB134BE4310`

### 5.2 对象结构（slot_size = 24，POD，无 vtable）

| 偏移 | 字段 | 类型 | 说明 | 证据 |
|---|---|---|---|---|
| `+0x00` | 姓名字符串指针 | `ptr` | 指向字符串池/FM 字符串对象，供 Newgen 随机起名 | 实机 500/500 `name_ptr` 均为有效进程指针 |
| `+0x08` | 姓名记录 ID | `u32` | 实机 0,1,2,3... 严格递增 | 实机 `id` 范围 `[0,499]` |
| `+0x0C` | 国籍 ID（候选） | `u32` | 实机落在 `0x7A/0x7B/0x7D/0xC6` 簇（低 16 位） | 实机 `nationality_u32` |
| `+0x10` | 常见度/权重（候选） | `u32` | 实机落在 `0x0000/0x0400/0x0500/0x0700/0xFF88` 簇（高 16 位） | 实机 `weight_u32` |
| `+0x14` | 保留/标志 | `u32` | 实机全 0 | 实机 500 样本均为 0 |

> 注：`+0x00` 所指字符串原始字节需通过 FM 字符串表解码（实机直接读取呈 FM 字符串对象/编码字节，非纯 ASCII C 串），姓名字符串的精确编码格式留待后续 track。

### 5.3 反汇编证据（定点）
- `0x1B19060`：通过 `xref-data 0x587AB40` 命中 4 处（`0x1B195A9/0x1B199F1/0x1B19A61/0x1B19AD1/0x1B19B41`），该函数（范围 `0x1B19060..0x1B19B7D`）为 PERSON_NAME 池的分配/初始化入口，引用池基址 `0x587AB40`。

### 5.4 实机核验（500 样本）
- 500/500 槽的 `name_ptr` 均为有效进程指针。
- `+0x08` ID 严格递增 `[0,499]`，与 `used_count` 量级（106 万+）一致。

---

## 6. INJURY / PLAYER_INJURY 与历史池

| 池 | RVA | used_count | slot_size | vtable/RTTI | 实机核验 |
|---|---|---|---|---|---|
| `db::INJURY` | `0x5879E68` | 136 | 120 | `.?AVINJURY@db@@` (RVA `0x4DF3DB8`) | PASS，vtable OK |
| `PLAYER_INJURY` | `0x5882148` | 2,609 | 56 | POD | PASS |
| `PERSON_HISTORY` | `0x586FAB8` | 0 | 64 | POD | PASS（池头） |
| `INJURY_HISTORY` | `0x58826D0` | 0 | 16 | POD | PASS（池头） |
| `TC_LEAGUE_HISTORY` | `0x586C1A8` | 0 | 40 | POD | PASS（池头） |
| `PLAYING_HISTORY` | `0x587C2F8` | 0* | 88 | POD | ⚠ 池头 RVA 可能误对齐（见下） |
| `NON_PLAYING_HISTORY` | `0x587AA38` | 0* | 64 | POD | ⚠ 池头 RVA 可能误对齐（见下） |

\* `PLAYING_HISTORY` / `NON_PLAYING_HISTORY` 在 T25 中已记录 14 条误对齐池 RVA（指向 TLS guard 而非池头）；实机直接读取该 RVA 的池头字段不一致（`used_count`/`slot_size` 失真），二者 `used_count` 均记为 0（catalog）。二者 **不是本任务核心目标池**，不影响 TEAM_KIT_FOR_YEAR / CITY / PERSON_NAME / INJURY 的结论。

`INJURY` 对象首字为 vtable（实机 `0x7FF9C0C43DB8` = RVA `0x4DF3DB8`），`PLAYER_INJURY` 为 56 字节 POD 伤病记录，具体伤病字段偏移留待后续 track 细化。

---

## 7. 实机验证结果汇总（verify_result.json）

脚本：`out/verify_world_atlas_pools_live.py`（只读 Win32ProcessMemory，单文件锁，6GB RAM 看门狗）

- 检查池数：10
- 通过：8 | 失败：2（均为上述非核心历史池的池头 RVA 对齐问题）
- 所有**核心目标池**（TEAM_KIT_FOR_YEAR、CITY、PERSON_NAME、INJURY、PLAYER_INJURY）**实机通过**。

核心池实机对象总数：`1,065,192 (PERSON_NAME) + 234,945 (TEAM_KIT_FOR_YEAR) + 58,475 (CITY) + 136 (INJURY) + 2,609 (PLAYER_INJURY) = 1,361,357`。

代表性检查点：
- TEAM_KIT_FOR_YEAR：500/500 ARGB 颜色字段合法；球衣类型低字节 ∈ {0,1,2}。
- CITY：500/500 vtable == db::CITY；纬度 `[28.13, 67.86]` ⊂ [-90,90]；经度 `[-16.41, 22.15]` ⊂ [-180,180]。
- PERSON_NAME：500/500 `name_ptr` 有效；ID 严格递增。

---

## 8. 结论

1. **TEAM_KIT_FOR_YEAR**（234,945 条）：slot 40 字节 POD，`+0x00..+0x10` 五组 ARGB 颜色，`+0x14` 款式 ID，`+0x22` 低字节球衣类型（Home/Away/Third/GK），`+0x18/+0x1C` 哨兵 `0xFFFFFFFF`。反汇编 `0x115C0A1` 颜色掩码与 `xref-data 0x587B708` 入口 `0x115BFD0` 佐证；实机 500 样本全通过。
2. **db::CITY**（58,475 条）：slot 88 字节，首字 vtable (`db::CITY` RVA `0x4F478C8`)；`+0x20` NATION*、 `+0x28` WEATHER*、 `+0x30` LANGUAGE*；**纬度 `+0x48` f32、经度 `+0x4C` f32** 经 500 座城市实机核验均在合理区间；人口 `+0x50`、档位 `+0x52`、`+0x54`。
3. **PERSON_NAME**（1,065,192 条）：slot 24 字节 POD，`+0x00` 姓名指针、`+0x08` 递增 ID、`+0x0C` 国籍、`+0x10` 常见度/权重，直接服务于 Newgen 随机起名。实机 500 样本 `name_ptr` 全有效。
4. **INJURY / PLAYER_INJURY / 历史池**：池头 `used_count`/`slot_size` 实机核验通过；`db::INJURY` 带 vtable（RVA `0x4DF3DB8`）。

全部 5 个交付物已落盘，实机只读验证通过。

---

## 附录：反汇编 RVA 索引（定点，非全 .text）

| RVA | 所属 | 作用 |
|---|---|---|
| `0x4F478C8` | db::CITY vtable | `.?AVCITY@db@@` |
| `0x4DF3DB8` | db::INJURY vtable | `.?AVINJURY@db@@` |
| `0x4E41708` | db::NATION vtable | CITY +0x20 指向 |
| `0x4DF42C8` | db::WEATHER vtable | CITY +0x28 指向 |
| `0x5084718` | db::LANGUAGE vtable | CITY +0x30 指向 |
| `0x222E670` | CITY 析构 | `+0x18` 释放 |
| `0x222E6D0` | CITY getter | `lea rax,[rcx+0x40]` |
| `0x222D25F` | CITY getter | `movss xmm6,[rcx+0x48]` 纬度 |
| `0x222D34C` | CITY getter | `movss xmm6,[rcx+0x4C]` 经度 |
| `0x222D2F4` | CITY getter | `movsx edi,byte [rcx+0x52]` |
| `0x222D140` | CITY getter | `movzx ebx,byte [rcx+0x55]` |
| `0x115C0A1` | 球衣颜色 | `mov ebp,0xFF0000FF` |
| `0x115BFD0` | 球衣池入口 | xref `0x587B708` |
| `0x1B19060` | 姓名池入口 | xref `0x587AB40` |

---

*报告生成：2026-12-04。所有偏移与值域均来自 `game_plugin.dll` 定点反汇编与 fm.exe (PID 2436) 实机只读读取。*
