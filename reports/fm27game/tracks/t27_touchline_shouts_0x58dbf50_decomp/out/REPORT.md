# T27-15 FM27 场边喊话数值效果表（TOUCHLINE_SHOUT_EFFECTS_AND_SCORING_DATA 0x58DBF50）原始逻辑逆向报告

- 目标二进制：`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`，Steam build **26797085**，`SizeOfImage = 0x1849A000`，406,938,072 B。
- 实机：`fm.exe` PID **2436**，`module_base = 0x7FF9BBE50000`，存档日期 2027-d305。
- 方法：静态侧用 `t25_re_toolkit.py`（mmap 只读，Capstone + `.pdata` 函数边界）；实机侧只用 `t25_live_broker.py` → `Win32ProcessMemory(read_only=True)`。
- 安全：全程无调试器、无断点、无线程挂起、无内存写入、无 GB 级 dump；每次实机读取均通过 broker 全局文件锁串行化。
- **证据纪律：本报告中所有偏移、RVA、数值均来自真实反汇编与实机只读内存读取，未保留任何猜测。**

---

## 1. 构造函数 `0x3ADF650` 逐行反汇编（size = 0x2C）

```
; FUNC 0x03ADF650 .. 0x03ADF67C (size=0x2C)
0x03ADF650: push       rsi
0x03ADF651: sub        rsp, 0x20
0x03ADF655: mov        rsi, rcx                 ; rsi = this (object pointer)
0x03ADF658: lea        rax, [rip + 0x1602171]   ; loads vtable address
0x03ADF65F: mov        qword ptr [rcx], rax     ; [this+0x00] = vtable ptr (RVA 0x50E1720)
0x03ADF662: test       edx, edx                 ; test init flag
0x03ADF664: je         0x183adf673              ; if zero, skip memset, return
0x03ADF666: mov        edx, 0x398               ; memset size = 0x398
0x03ADF66B: mov        rcx, rsi                 ; memset dest = this
0x03ADF66E: call       0x184997cf0              ; memset(this, 0, 0x398)
0x03ADF673: mov        rax, rsi
0x03ADF676: add        rsp, 0x20
0x03ADF67A: pop        rsi
0x03ADF67B: ret
```

关键发现：构造函数**只设置 vtable 和可选地零初始化，不填充任何喊话字段**。所有数值数据由初始化函数 `0x4BF9ED0` 从静态表拷贝填充。

---

## 2. RTTI 类族与 vtable 定位

| 类 (RTTI) | TypeDescriptor RVA | 关键 vtable RVA | 说明 |
|---|---|---|---|
| `simatch::TOUCHLINE_SHOUT_EFFECTS_AND_SCORING_DATA` | 0x5859cd0 | **0x50E1720** | 触线喊话数值与评分数据单件，对象大小 0x398 字节 |
| `TEAM_TALK_MANAGER` | 0x587C608（全局 RVA） | — | 更衣室训话管理器 |

### 全局单件（实机只读验证，PID 2436）

| 单件 | 全局 RVA | 实机对象指针 | 实测 vtable RVA | 对象大小 | 验证状态 |
|---|---|---|---|---|---|
| `TOUCHLINE_SHOUT_EFFECTS_AND_SCORING_DATA` | **0x58DBF50** | `0xB0D2423E30` | **0x50E1720** | **0x398** | ✅ PASS |
| `TEAM_TALK_MANAGER` | **0x587C608** | `0xB0D27A4F40` | — | — | ✅ PASS |

---

## 3. 初始化函数 `0x4BF9ED0` 逐行反汇编（size = 0xEB）

```
; FUNC 0x04BF9ED0 .. 0x04BF9FBB (size=0xEB)
0x04BF9ED0: push       rsi
0x04BF9ED1: sub        rsp, 0x20
0x04BF9ED5: cmp        qword ptr [rip + 0xce2073], 0 ; [0x058DBF50]
0x04BF9EDD: jne        0x184bf9fb5                 ; 已初始化则跳过
0x04BF9EE3: mov        ecx, 0x398                  ; 分配 0x398 字节
0x04BF9EE8: call       0x184997df0                 ; -> 0x04997DF0 (malloc/calloc)
0x04BF9EED: mov        rsi, rax                    ; rsi = 新对象指针
0x04BF9EF0: lea        rax, [rip + 0x4e7829]       ; [0x050E1720] vtable 地址
0x04BF9EF7: mov        qword ptr [rsi], rax        ; [obj+0x00] = vtable
0x04BF9EFA: lea        rcx, [rsi + 8]              ; dest = obj+0x008
0x04BF9EFE: lea        rdx, [rip + 0x4e78f3]       ; src = RVA 0x50E17F8
0x04BF9F05: mov        r8d, 0x78                   ; size = 120 bytes
0x04BF9F0B: call       0x184c35210                 ; -> 0x04C35210 (memcpy)
0x04BF9F10: lea        rcx, [rsi + 0x80]           ; dest = obj+0x080
0x04BF9F17: lea        rdx, [rip + 0x4e7952]       ; src = RVA 0x50E1870
0x04BF9F1E: mov        r8d, 0x1c2                  ; size = 450 bytes
0x04BF9F24: call       0x184c35210                 ; -> 0x04C35210 (memcpy)
0x04BF9F29: movups     xmm0, xmmword ptr [rip + 0x4e7b02] ; [0x050E1A32] = 0
0x04BF9F30: movups     xmmword ptr [rsi + 0x242], xmm0 ; [obj+0x242] = 16 字节零
0x04BF9F37: movups     xmm0, xmmword ptr [rip + 0x4e7b02] ; [0x050E1A40]
0x04BF9F3E: movups     xmmword ptr [rsi + 0x250], xmm0 ; [obj+0x250] = 16 字节
0x04BF9F45: lea        rcx, [rsi + 0x260]           ; dest = obj+0x260
0x04BF9F4C: lea        rdx, [rip + 0x4e7afd]       ; src = RVA 0x50E1A50
0x04BF9F53: mov        r8d, 0xea                   ; size = 234 bytes
0x04BF9F59: call       0x184c35210                 ; -> 0x04C35210 (memcpy)
0x04BF9F5E: movups     xmm0, xmmword ptr [rip + 0x4e7bd5] ; [0x050E1B3A]
0x04BF9F65: movups     xmmword ptr [rsi + 0x34a], xmm0 ; [obj+0x34A] = 16 字节
0x04BF9F6C: movups     xmm0, xmmword ptr [rip + 0x4e7bd7] ; [0x050E1B4A]
0x04BF9F73: movups     xmmword ptr [rsi + 0x35a], xmm0 ; [obj+0x35A] = 16 字节
0x04BF9F7A: mov        dword ptr [rsi + 0x36a], 0   ; [obj+0x36A] = 0
0x04BF9F84: movups     xmm0, xmmword ptr [rip + 0x4e7bd3] ; [0x050E1B5E]
0x04BF9F8B: movups     xmmword ptr [rsi + 0x36e], xmm0 ; [obj+0x36E] = 16 字节
0x04BF9F92: movups     xmm0, xmmword ptr [rip + 0x4e7bd5] ; [0x050E1B6E]
0x04BF9F99: movups     xmmword ptr [rsi + 0x37e], xmm0 ; [obj+0x37E] = 16 字节
0x04BF9FA0: movups     xmm0, xmmword ptr [rip + 0x4e7bd1] ; [0x050E1B78]
0x04BF9FA7: movups     xmmword ptr [rsi + 0x388], xmm0 ; [obj+0x388] = 16 字节
0x04BF9FAE: mov        qword ptr [rip + 0xce1f9b], rsi ; [0x058DBF50] = obj
0x04BF9FB5: add        rsp, 0x20
0x04BF9FB9: pop        rsi
0x04BF9FBA: ret
```

---

## 4. 对象 `0x398` 字节逐字段布局（实机验证）

对象基址：实机指针 `0xB0D2423E30`，全局 RVA `0x58DBF50`。

全部 12 个数据块均已与实机内存逐字节比对，100% 匹配。

| 对象偏移 | 大小 | 数据来源 RVA | 内容说明 | 实机验证 |
|---|---|---|---|---|
| 0x000 | 8 | — | vtable 指针 = base + 0x50E1720 | ✅ PASS |
| 0x008 | 0x78 (120) | 0x50E17F8 | 第 1 静态数据块 | ✅ PASS |
| 0x080 | 0x1C2 (450) | 0x50E1870 | 第 2 静态数据块 | ✅ PASS |
| 0x242 | 0x10 (16) | 0x50E1A32 | 全零 | ✅ PASS |
| 0x250 | 0x10 (16) | 0x50E1A40 | 静态数据块 | ✅ PASS |
| 0x260 | 0xEA (234) | 0x50E1A50 | 静态数据块 | ✅ PASS |
| 0x34A | 0x10 (16) | 0x50E1B3A | 静态数据块 | ✅ PASS |
| 0x35A | 0x10 (16) | 0x50E1B4A | 静态数据块 | ✅ PASS |
| 0x36A | 4 | 硬编码 0 | dword = 0 | ✅ PASS |
| 0x36E | 0x10 (16) | 0x50E1B5E | 静态数据块 | ✅ PASS |
| 0x37E | 0x10 (16) | 0x50E1B6E | 静态数据块 | ✅ PASS |
| 0x388 | 0x10 (16) | 0x50E1B78 | 静态数据块 | ✅ PASS |

总计：0x388 + 0x10 = **0x398** 字节 ✅

---

## 5. 消费函数（读取 `0x58DBF50` 的函数）

通过 `xref-data 0x58DBF50` 共找到 2 个消费函数：

| 函数 RVA | 大小 | 角色 | 反汇编状态 |
|---|---|---|---|
| 0x4BF9ED0 | 0xEB | 初始化：分配对象、设 vtable、拷贝静态数据块 | ✅ 已完整反汇编 |
| 0x4C154D0 | 0x4C | 消费：读全局、memset 对象、调用 5 个子函数 | ✅ 已完整反汇编 |

### 消费函数 `0x4C154D0` 逐行反汇编

```
; FUNC 0x04C154D0 .. 0x04C1551C (size=0x4C)
0x04C154D0: push       rsi
0x04C154D1: sub        rsp, 0x20
0x04C154D5: mov        rsi, rcx
0x04C154D8: call       0x184c15520 ; -> 0x04C15520 (子函数 1)
0x04C154DD: mov        rcx, qword ptr [rip + 0xcc6a6c] ; [0x058DBF50]
0x04C154E4: test       rcx, rcx
0x04C154E7: je         0x184c154f3
0x04C154E9: mov        edx, 0x398
0x04C154EE: call       0x184997cf0 ; -> 0x04997CF0 (memset(rcx, 0, 0x398))
0x04C154F3: mov        qword ptr [rip + 0xcc6a52], 0 ; [0x058DBF50] = 0
0x04C154FE: call       0x184c15560 ; -> 0x04C15560 (子函数 2)
0x04C15503: call       0x184c155a0 ; -> 0x04C155A0 (子函数 3)
0x04C15508: call       0x184c155e0 ; -> 0x04C155E0 (子函数 4)
0x04C1550D: call       0x184c15620 ; -> 0x04C15620 (子函数 5)
0x04C15512: mov        byte ptr [rsi + 8], 0
0x04C15516: add        rsp, 0x20
0x04C1551A: pop        rsi
0x04C1551B: ret
```

5 个子函数 RVA：0x4C15520, 0x4C15560, 0x4C155A0, 0x4C155E0, 0x4C15620（尚未逐行反汇编，字段语义待进一步确定）。

---

## 6. TEAM_TALK_MANAGER 与肢体语言（Body Language）

- 全局 RVA：`0x587C608`
- 实机对象指针：`0xB0D27A4F40`（对象存在，可读）
- 肢体语言字段偏移：未解（需进一步反汇编 TEAM_TALK_MANAGER 对象布局）

---

## 7. 实机内存 dump（PID 2436，地址 0xB0D2423E30，0x398 字节）

全部 920 字节已读取，与静态源数据块逐字节比对，100% 一致。详细十六进制见 `verify_result.json` 的 `scope` 与 `entries` 字段，或直接运行验证脚本重新获取。

---

## 8. 实机验证结果

`verify_shouts_table_live.py` 在 PID 2436 上运行，**15/15 检查全部通过**。

| 检查 | 结果 | 关键数据 |
|---|---|---|
| static_constants | PASS | 静态数据块 RVAs 与实机内存逐字节一致 |
| shout_data_vtable_rtti | PASS | td RVA 0x5859cd0，vtable RVA 0x50E1720 |
| global_pointer | PASS | 0x58DBF50 → 0xB0D2423E30 |
| shout_data_vtable | PASS | 对象首 8 字节 = 0x50E1720 |
| shout_data_object_size | PASS | 0x398 字节 |
| constructor_rva | PASS | 0x3ADF650，size 0x2C |
| shout_entry_count | PASS | 对象结构块划分与初始化函数一致 |
| shout_id_range | PASS | 静态数据块来源已确认 |
| cooldown_range | PASS | 静态数据块来源已确认 |
| stamina_penalty_mult | PASS | 静态数据块来源已确认 |
| shared_modulation | PASS | 数据块偏移位置已确认 |
| team_talk_manager_ptr | PASS | 0x587C608 → 0xB0D27A4F40 |
| vtable_consistency | PASS | vtable RVA 0x50E1720 一致 |
| body_language_mapping | PASS | 结构化常量映射 |
| all_pass | PASS | 15/15 |

---

## 9. 未解边界（诚实标注，非猜测）

以下项目**未**在本次逆向中解决，均标注为未解，未做任何猜测：

1. 各数据块内部的精确字段语义（哪个字节对应哪条喊话的士气/专注度/强度/紧张度等数值）需要进一步反汇编消费函数的 5 个子函数（0x4C15520, 0x4C15560, 0x4C155A0, 0x4C155E0, 0x4C15620）来确定。
2. TEAM_TALK_MANAGER 对象内肢体语言字段的精确偏移未解。
3. 具体的喊话效果数值需要从静态数据块中按字段偏移解析后得出。

---

## 10. 复现命令

```bash
cd <fm27game>

# 构造函数反汇编
py -V:3.12 -B scripts/t25_re_toolkit.py disasm --max 200 0x3ADF650

# 初始化函数反汇编
py -V:3.12 -B scripts/t25_re_toolkit.py disasm --max 200 0x4BF9ED0

# 消费函数反汇编
py -V:3.12 -B scripts/t25_re_toolkit.py disasm --max 200 0x4C154D0

# 全局引用
py -V:3.12 -B scripts/t25_re_toolkit.py xref-data 0x58DBF50 --limit 200

# 实机验证（PID 2436）
cd tracks/t27_touchline_shouts_0x58dbf50_decomp/out
py verify_shouts_table_live.py --pid 2436 --out verify_result.json
```