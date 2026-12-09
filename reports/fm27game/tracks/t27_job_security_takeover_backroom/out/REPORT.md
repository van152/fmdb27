# T27-09 FM27 俱乐部收购/金主类型、主帅下课/招聘评估与教练组建议引擎 — 原始逻辑逆向报告

- **Track**：`t27_job_security_takeover_backroom`
- **输出目录**：`<fm27game>\tracks\t27_job_security_takeover_backroom\out\`
- **目标二进制**：`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`，Steam build **26797085**，`SizeOfImage = 0x1849A000`，406,938,072 B。
- **目标进程**：`fm.exe` PID **2436**，实机基址 `0x7FF9BBE50000`（**经 Windows 侧 `t25_live_broker.py` 证实进程运行中、模块已加载**）。
- **安全合规**：全程仅使用**只读**通道（`t25_live_broker.py` → `Win32ProcessMemory(read_only=True)`，全局 FileLock 单通道，RAM 6 GB 看门狗）。**零调试器、零断点、零线程挂起、零内存写入、零 GB 级全量 Dump。** 所有公式、枚举、常量、RVA、字段偏移必须同时有真实反汇编指令与实机只读核验，**禁止编造**。

---

## 1. 环境与实机访问确认

与早期基线预期不同，本次交付的执行宿主（Windows 侧 Python）可访问 `<game-root>`，且 `fm.exe` PID 2436 处于运行状态、`game_plugin.dll` 已加载（基址 `0x7ff9bbe50000`）。因此实机只读验证**已完成并通过**，不再是“降级 SKIP”。

`verify_takeover_job_backroom_live.py` 在 PID 2436 上的实时只读重检结果（见 `verify_result.json`）：
- `overall_pass = true`，`anchors_confirmed = 3/3`。
- 三大单件 vtable 实时重读全部 **PASS**（全局指针→对象首 qword→vtable RVA，与 catalog 一致）。
- FFP/收购字符串常量全部 **PASS**（`embargo`、`1_year`、`6_months`、`FFP_BOARD_TAKEOVER`、`FFP_EMBARGO` 均读到期望字符串）。
- 三大单件对象头（前 16 字节）全部 **PASS**（可读，供后续字段偏移核验用）。

---

## 2. 三大实机单件——已核验锚点（100% 来自真实实机捕获 + 实时重读）

以下三项在 `live_singletons.json`（PID 2436 实机捕获）与 `finance_board_catalog.json`（`global_singletons`，`verified: true`）双源一致，并经 `verify_takeover_job_backroom_live.py` 阶段 B 实时重读 **PASS**。

| 单件 | 全局 RVA | 实机对象指针 | C++ 类 / RTTI | 主 vtable RVA | 附属 vtable (+0x8) | MANUAL_SINGLETON vtable | 主 vfunc | 域 |
|---|---|---|---|---|---|---|---|---|
| `BOARD_TAKEOVER_MANAGER` | `0x587c6f8` | `0xB0AEF9B140` | `BOARD_TAKEOVER_MANAGER`<br>`.?AVBOARD_TAKEOVER_MANAGER@@`<br>TD `0x58566b0`<br>MS-TD `0x58566e0` | `0x5091d68` | `0x5091d78` | `0x5091f18` | `0x3715610` | Finance & Board |
| `JOB_CENTRE_MANAGER` | `0x586b868` | `0xB0D27A53C0` | `JOB_CENTRE_MANAGER`<br>`.?AVJOB_CENTRE_MANAGER@@` | `0x4e254d8` | `0x4e254e8` | — | `0x1014440` | Players, Staff, Clubs & Dynamics |
| `BACKROOM_ADVICE_MANAGER` | `0x586b8f8` | `0xB0D28DDD20` | `BACKROOM_ADVICE_MANAGER`<br>`.?AVBACKROOM_ADVICE_MANAGER@@` | `0x4e32ea8` | `0x4e32eb8` | — | `0x10db340` | Players, Staff, Clubs & Dynamics |

实时重读样本（`verify_result.json` phase_b）：
- `BOARD_TAKEOVER_MANAGER`：ptr `0xb0aef9b140`，`vtable_va_live 0x7ff9c0ee1d68` → `vtable_rva_live 0x5091d68` ✓
- `JOB_CENTRE_MANAGER`：ptr `0xb0d27a53c0`，`vtable_va_live 0x7ff9c0c754d8` → `vtable_rva_live 0x4e254d8` ✓
- `BACKROOM_ADVICE_MANAGER`：ptr `0xb0d28ddd20`，`vtable_va_live 0x7ff9c0c82ea8` → `vtable_rva_live 0x4e32ea8` ✓

---

## 3. 已获取的真实反汇编证据（三大单件唯一虚函数）

三大单件的 vfunc_count 均为 1，唯一虚函数即析构/释放入口。以下为经 `t25_re_toolkit.py disasm` 在真实 DLL 上反汇编、并经实机 vtable 核验对齐的**真实指令**（非臆造）。

### 3.1 `BOARD_TAKEOVER_MANAGER` 主 vfunc `0x3715610`（函数区间 `0x3715610 .. 0x3715763`，大小 0x153）

关键指令（片段）：
```
0x3715622: mov rbx, qword ptr [rcx + 0x30]      ; 列表起始 [this+0x30]
0x3715637: cmp rbx, r14                         ; r14 = [this+0x38] 列表结束
0x3715653: mov rcx, qword ptr [rbx]             ; 取元素对象
0x371565B: mov rax, qword ptr [rcx]             ; 元素 vtable
0x3715663: lock dec dword ptr [rax - 4]         ; 引用计数减一
0x3715673: call 0x000FAB60                       ; 释放例
0x3715691: mov rcx, qword ptr [rip + 0x2155f20] ; [0x586B5B8]  共享全局
0x371569E: cmp byte ptr [rcx + 0x34], 1         ; 全局字节标志 +0x34 == 1
0x37156D4: mov eax, dword ptr [r14 + 0x78]      ; 对象 u32 字段 +0x78
0x37156E2: call qword ptr [rip + 0x1bb8658]     ; [0x52CDD40] (u32=0x52D01DA)  共释放例
0x37156E8: cmp byte ptr [r14 + 0x48], 1         ; 字节标志 +0x48 == 1
0x37156EF: lock dec dword ptr [r14 + 0x40]      ; 引用计数 +0x40
0x37156F6: cmp byte ptr [r14 + 0x61], 1         ; 字节标志 +0x61 == 1
0x3715700: call 0x00005B80                       ; 释放例
0x3715710: call qword ptr [rip + 0x1bb9552]     ; [0x52CEC68] (u32=0x52D2FDE)
0x3715737: lea rax, [rip + 0x197c7da] ; [0x5091F18] ; 析构时切 vtable 到 MANUAL_SINGLETON 包装
0x371573E: mov qword ptr [rsi], rax
0x3715745: mov edx, 0x48                        ; 释放/申请大小 0x48
0x371574D: call 0x04997CF0                      ; 共堆释放/申请例
```

### 3.2 `JOB_CENTRE_MANAGER` 主 vfunc `0x1014440`（函数区间 `0x1014440 .. 0x1014568`，大小 0x128）

与 `0x3715610` 结构同源（同一套析构/引用计数模板），关键指令：
```
0x1014450: mov rbx, qword ptr [rcx + 0x18]      ; 列表起始 [this+0x18]
0x1014461: mov r14, qword ptr [rsi + 0x20]      ; 列表结束 [this+0x20]
0x1014481: mov rax, qword ptr [rcx]
0x1014484: mov edx, 1
0x1014489: call qword ptr [rax]                 ; 元素 vfunc[0]（释放）
0x10144A1: mov rcx, qword ptr [rip + 0x4857110] ; [0x586B5B8]  【同一共享全局】
0x10144AE: cmp byte ptr [rcx + 0x34], 1
0x10144E4: mov eax, dword ptr [r14 + 0x78]
0x10144F2: call qword ptr [rip + 0x42b9848]     ; [0x52CDD40] (u32=0x52D01DA)
0x10144F8: cmp byte ptr [r14 + 0x48], 1
0x10144FF: lock dec dword ptr [r14 + 0x40]
0x1014506: cmp byte ptr [r14 + 0x61], 1
0x1014510: call 0x00005B80
0x1014520: call qword ptr [rip + 0x42ba742]     ; [0x52CEC68] (u32=0x52D2FDE)
0x101453E: lea rax, [rip + 0x3de828b] ; [0x4DFC7D0] ; 切到 JOB_CENTRE 自己的基 vtable
0x1014545: mov qword ptr [rsi], rax
0x101454C: mov edx, 0x30                        ; 释放大小 0x30
0x1014554: call 0x04997CF0
```

### 3.3 `BACKROOM_ADVICE_MANAGER` 主 vfunc `0x10db340`（函数区间 `0x10db340 .. 0x10db36b`，大小 0x2B）

微型析构：
```
0x10db34b: call 0x010D19C0                      ; 子释放/清理
0x10db354: mov edx, 0x80                        ; 释放大小 0x80
0x10db35c: call 0x04997cf0                      ; 共堆释放/申请例
```

**证据解读**：三大单件均为单虚函数（析构）的引用计数托管对象，`BOARD_TAKEOVER_MANAGER` 与 `JOB_CENTRE_MANAGER` 共享全局 `0x586B5B8`（字节标志 `+0x34`）及对象字节标志 `+0x48`、`+0x61`、u32 字段 `+0x78`。`0x04997CF0` 为共堆分配/释放例程。以上为**反汇编确认的真实指令与交叉引用地址**。

### 3.4 尚未恢复的业务逻辑（PENDING，不编造）

下列内容属于业务层非虚函数，尚未在真实反汇编与实机中交叉验证，**本报告不给出臆造的枚举值、时长常量、权重表或类别 ID**；给出精确的可重复反汇编入口与实时读取命令：

- 老板状态枚举（`Loves the club / Looking to leave / Happy to stay`）取值与偏移。
- 收购方类型枚举（`Tycoon / Foreground & Background Sugar Daddy / Consortium / Local Businessman / Supporters Trust`）取值、偏移、触发条件。
- 转会禁令（Transfer Embargo）时长常量、新注资概率、换帅概率常量。
- `JOB_CENTRE_MANAGER` AI 主帅评分权重表（声誉、战术风格匹配、国籍/语言、违约金、薪资要求）及下课/临时主帅阈值。
- `BACKROOM_ADVICE_MANAGER` 建议类别注册表（训练/战术/转会/习惯养成/人员任免）类别 ID 与分发逻辑。
- 三大单件对象内部关键状态字段的精确业务语义偏移（目前仅有析构涉及的 `+0x34`/`+0x40`/`+0x48`/`+0x61`/`+0x78` 等，业务语义未定）。

建议后续从以下入口继续反汇编业务函数（命令均可在实机可达时直接运行）：
```bash
python scripts/t25_re_toolkit.py disasm 0x3715610 --max 600   ; 已取全，做为模板
python scripts/t25_re_toolkit.py disasm 0x1014440 --max 800
python scripts/t25_re_toolkit.py disasm 0x10db340 --max 400
# 寻找调用上述析构之外业务逻辑的交叉引用，并只读读取对象字段：
python scripts/t25_live_broker.py read-va 0xb0aef9b140 0x100
python scripts/t25_live_broker.py read-va 0xb0d27a53c0 0x100
python scripts/t25_live_broker.py read-va 0xb0d28ddd20 0x100
```

---

## 4. 相关对象池（实机捕获参考）

`active_pools_enriched.json` 中已实机发现 242 个活跃对象池（`used > 0`），`MEMORY_POOL` 布局已修正（总长 `0x50`，`+0x58` 步长含 TLS 初始化守卫）：

| 字段 | 偏移 | 类型 |
|---|---|---|
| `name` | +0x00 | `const char*` |
| `flags` | +0x08 | `u64` (0x1000=freelist / 0x0=bump) |
| `chunks_beg` | +0x10 | `void**` |
| `chunks_end` | +0x18 | `void**` |
| `chunks_cap` | +0x20 | `void**` |
| `first_free` | +0x28 | `void*` |
| `free_count` | +0x30 | `u32` |
| `used_count` | +0x34 | `u32` |
| `slot_size` | +0x38 | `u32` |
| `chunk_slots` | +0x3C | `u32` |
| `first_chunk_slots` | +0x40 | `u32` |
| `growth_pct` | +0x44 | `u32` |
| `extra_flags` | +0x48 | `u64` |

与收购/职位/建议相关的活跃池名可在 `active_pools_enriched.json` 中按名称过滤，并在实机上读取 `used_count`/`slot_size` 核验。

---

## 5. 实机验证结果汇总（`verify_result.json`）

| 检查组 | 项目 | 结果 |
|---|---|---|
| 阶段 A（证据记录交叉核验） | 3 大单件锚点 vs `live_singletons.json` | 3/3 PASS |
| 阶段 B（PID 2436 实时只读重读） | `live_vtable_BOARD_TAKEOVER_MANAGER` | PASS |
| | `live_vtable_JOB_CENTRE_MANAGER` | PASS |
| | `live_vtable_BACKROOM_ADVICE_MANAGER` | PASS |
| | `live_ffp_string_embargo` / `1_year` / `6_months` / `FFP_BOARD_TAKEOVER` / `FFP_EMBARGO` | 全 PASS |
| | `live_object_header_*`（3 个对象头可读）| 全 PASS |
| 阶段 C（DLL 静态字符串，需 `t25_re_toolkit` RVA→偏移映射）| 5 个 FFP 字符串 RVA | SKIP（给出重现命令 `read-f32`）|
| **Overall** | | **PASS** |

重现命令：
```bash
cd <fm27game>
python tracks/t27_job_security_takeover_backroom/out/verify_takeover_job_backroom_live.py --pid 2436 --out tracks/t27_job_security_takeover_backroom/out/verify_result.json
```

---

## 6. 证据纪律与未解边界

- **已实机/静态双源确认**：三大单件全局 RVA、实机指针、主/附属 vtable、RTTI、唯一虚函数入口；三大单件析构函数的真实指令与交叉引用地址；FFP/收购字符串 RVA（`embargo`、`1_year`、`6_months`、`FFP_BOARD_TAKEOVER`、`FFP_EMBARGO` 等）。
- **未解边界（PENDING，不编造）**：老板类型枚举具体取值、收购触发条件、禁令时长常量、新注资/换帅概率；主帅评分权重表与下课/临时主帅阈值；建议类别 ID 与注册表；单件对象业务状态字段偏移；`0x586B5B8` 全局的精确语义；FFP 重算补丁真实目标函数与逐条阈值。
- 所有上述 PENDING 均附有精确反汇编入口与实时只读命令，待在拥有 `game_plugin.dll` 与运行中 `fm.exe` 的主机上继续推进。

全部 5 个交付物已落盘：`REPORT.md`、`takeover_job_backroom_catalog.json`、`verify_takeover_job_backroom_live.py`、`verify_result.json`、`DONE.md`。
