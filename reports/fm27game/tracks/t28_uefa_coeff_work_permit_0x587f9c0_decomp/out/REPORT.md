# Track T28-08 — FM27 UEFA 俱乐部/国家系数 (0x587F9C0) 与劳工证豁免/积分规则 (0x58850C0) 定点反汇编

**交付目录**：`tracks/t28_uefa_coeff_work_permit_0x587f9c0_decomp/out/`  
**目标模块**：`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`（Steam build 26797085，406,938,072 B，明文 x64 代码）  
**实机**：`fm.exe` PID 2436，`game_plugin.dll` 基址 `0x7FF9BBE50000`（与 T25/T27 基线一致）  
**分析方式**：定点静态反汇编（capstone）+ 实机只读内存读取（`OpenProcess(VM_READ|QUERY_INFORMATION)`）。  
**严格遵守红线**：未附加调试器、未下断点、未挂起线程、未写 `fm.exe` 内存、未全进程 dump、未全 `.text` 反汇编。  
**证据纪律**：所有 RVA、偏移、常量、公式片段均来自真实反汇编指令与实机只读核验。**未验证项明确标注，不编造。**

---

## 1. 已锚定对象池（控制块）

| 池名 | RVA | slot | 实机状态 |
|---|---|---|---|
| `NATION` | `0x587A8C8` | 512 | readable（T27） |
| `NATIONAL_TEAM` | `0x587B640` | 264 | readable（T27） |
| `DAYS_AT_CLUB_OR_NATION` | `0x588F600` | 16 | verified（T27，用计数 low31=585） |
| `UEFA_TEAM_COEFFICIENT` | `0x587F9C0` | **76 (0x4C)** | **chunk 非空，实机核验通过** |
| `WORK_PERMIT_EXEMPTION_INFO` | `0x58850C0` | **32 (0x20)** | **控制块全 0（本存档未初始化）** |

### 1.1 `UEFA_TEAM_COEFFICIENT` 控制块（RVA `0x587F9C0`）

反汇编 `0x1170190`（巨型 hash-switch 分发器，`0xDDC6` 字节）中的站点 `0x11709C9`：

```
0x11709C9: lea  rcx, [rip + 0x470eff0] ; [0x0587F9C0]   <- UEFA 池描述符
0x11709D0: mov  edx, 0x4c                              <- slot size = 76
0x11709D5: call 0x1801229e0                            -> 0x001229E0  (通用池分配器)
```

实机读取控制块（`ReadProcessMachine` 只读）：

| 偏移 | 字段 | 实机值 | 说明 |
|---|---|---|---|
| `+0x00` | u64 `chunk_base` | `0x000000B137EAA990` | 池数据块首地址 |
| `+0x08` | u64 | `0` | （保留） |
| `+0x10`~`+0x27` | u64×3 | 堆指针 | 链表/游标指针 |
| `+0x34` | u32 `used` | `1297` | 已用槽数 |
| `+0x38` | u32 `slot_size` | `0x4C = 76` | **与 RTTI/catalog 一致** |
| `+0x3C` | u32 `capacity` | `1297` | 总容量 |

### 1.2 `UEFA_TEAM_COEFFICIENT` 数据槽（76 字节）—— 已解码字段

从分配后续块 `0x1176D53` 与分配零初始化（`0x11709DA~0x1170A21`）解码：

| 偏移 | 字段 | 来源 |
|---|---|---|
| `+0x00` | u8 类型标记 | 分配时写 `0x0A`；槽 0 保留名字符串 `"UEFA_TEAM_COEFFICIENT"` |
| `+0x28` | u32 | 分配时清零 |
| `+0x3C` | u32 定点系数 | 写入为 `(float) * 1000.0f` 后 `cvttss2si` |
| `+0x40` | u32 定点系数 | 写入为 `(float) * 1000.0f` 后 `cvttss2si` |
| `+0x48` | u16 | 分配时清零 |

关键常量（实机 + 磁盘逐字节一致）：
- 定点放大常量 `f32 = 1000.0`，`0x447A0000`，数据 RVA `0x04C91078`；用于 `0x1176DFA`（→`+0x3C`）与 `0x1176E1F`（→`+0x40`）。

实机读取前 400 槽并按 `+0x3C` 定点系数（`/1000`）降序产出 **Top 15**（见 `verify_result.json` `uefa_top15`），系数范围约 `0 ~ 2,281,959`（raw，即 `/1000` 后约 `0 ~ 2282`）。`0xFFFFFFFF` 槽视为空闲/未初始化标记（同 T27 `DAYS` 池惯例），已排除在排名之外。

> **未确认（不编造）**：5 年滚动赛季积分数组的精确槽偏移、胜/平/晋级各场加分常量、20% 国家系数保底常量。上述字段 `+0x3C/+0x40` 已确认为定点系数写入目标，但其对应的“5 年窗口”“本赛季积分”语义尚未在定点反汇编范围内完全解码，需进一步定点追踪（受禁止全 `.text` 反汇编约束）。

### 1.3 `WORK_PERMIT_EXEMPTION_INFO` 控制块（RVA `0x58850C0`）

反汇编 `0x1D7CB40`（池初始化函数）：
- `0x1D6343E`：`lea rcx,[0x58850C0]; mov edx,0x20`（slot=32）→ `call 0x1229E0` 分配；初始函数指针存 `0x1D7CB40`。
- 控制块全局：`0x58850C8`（状态/标志，`and 0xFFF000`、`cmp 0x2001`），`0x58850D0/0x58850D8`（范围游标），`0x58850E8`（chunk_base），`0x58850F0/0x58850F4`（用/空闲计数），`0x5885109`（init 字节，`cmp 1`），`0x5885110`（init 状态 dword）。

**实机该控制块全 0（chunk_base = 0）**：本存档未初始化劳工证豁免池，无 slot 级实机样本可读。这是合理的（取决于存档是否涉及劳工证/豁免对象）。

> **未确认（不编造）**：`WORK_PERMIT_EXEMPTION_INFO` 32 字节完整字段语义、GBE/ESC/积分制劳工证判定阈值与判定函数 RVA。RTTI 仅命中 `WORK_PERMIT_EXEMPTION_INFO@db`、`APPLY_FOR_WORK_PERMIT_*`、`PERSON_HAS_WORK_PERMIT_*` 等类名，未命中 `GBE`/`BREXIT`/`POINTS_BASED` 明确类名。

---

## 2. 与前序 T27 的衔接

`DAYS_AT_CLUB_OR_NATION`（`0x588F600`，slot 16，`days` u16 @`+0x08`，钳位 `0x7530`=30000）已在 T27 解码并实机核验。本 track 未在定点反汇编范围内定位到读取 `+0x08` 并与 `1095 (0x447)` / `1825 (0x721)` 比较的归化/青训判定函数 RVA。

> **未确认（不编造）**：1095 天归化判定函数 RVA、连续居住标志精确语义。

---

## 3. 实机只读验证结果

脚本 `verify_uefa_wp_live.py` 对 PID 2436 做只读 `ReadProcessMemory`，全部 **7/7 检查通过**：

| 检查项 | 结果 |
|---|---|
| `module_base_matches_baseline` (`0x7FF9BBE50000`) | PASS |
| `uefa_chunk_base_nonzero` | PASS (`0xB137EAA990`) |
| `uefa_slot_size_matches_76` | PASS (`0x4C`) |
| `uefa_scaler_constant_1000` (`0x447A0000` @ `0x4C91078`) | PASS (live == disk == f32 1000.0) |
| `uefa_alloc_site_integrity` (`0x11709C9` live vs disk) | PASS |
| `uefa_scaler_site_integrity` (`0x1176DFA/0x1176E1F` live vs disk) | PASS |
| `wp_control_block_readable` (`0x58850C0`) | PASS (全 0，可读) |

代码完整性：实机映射代码字节与 on-disk `game_plugin.dll` 在 `0x11709C9` / `0x1176DFA` / `0x1176E1F` / `0x1D7CB40` 处逐字节一致，未被运行期修改。

实机读取的 UEFA 前 400 槽已输出 Top 15（`verify_result.json.uefa_top15`）；`WORK_PERMIT_EXEMPTION_INFO` 因本存档未初始化，报告控制块全 0 且无样本（不视为失败）。

---

## 4. 安全红线与证据纪律

- 未附加调试器、未下断点、未挂起线程、未写 `fm.exe` 内存、未全进程 dump。
- 未全 `.text` 反汇编；仅对 xref 命中的若干函数与站点做定点反汇编（`0x1170190`、`0x1176D53`、`0x111BDD0`、`0x1D7CB40`、`0x1D633A0` 等）。
- 所有偏移、RVA、常量（slot 76/32、定点 ×1000、`+0x3C/+0x40`、控制块布局）均来自真实指令与实机只读核验。
- 胜/平/晋级加分、20% 国家保底、5 年数组偏移、劳工证 GBE/ESC 阈值、1095 天判定函数 RVA **未在本 track 确认**，已在本报告与 `uefa_wp_catalog.json` 中列为 `not_confirmed_do_not_fabricate`，不作为已确认结论。

---

## 5. 交付物清单

| 文件 | 说明 |
|---|---|
| `REPORT.md` | 本报告 |
| `uefa_wp_catalog.json` | 机读型锚点/池/偏移/RVA/验证目录 |
| `verify_uefa_wp_live.py` | 实机只读验证脚本 |
| `verify_result.json` | 7/7 检查通过 |
| `DONE.md` | 交付完成标记 |
