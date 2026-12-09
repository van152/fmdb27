# FM27 T27-03 球员成长/衰退核心引擎逆向还原报告

**目标**：`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`（Steam build 26797085，406,938,072 B，`SizeOfImage = 0x1849A000`，链接时间戳 `0x6AFF57A2`）  
**入口**：`0x01450290`（训练成长主函数） + `PLAYER_PROGRESS_OBSERVATION` 池（全局槽 `0x586FD18`）  
**实机**：`fm.exe` PID `2436`，模块基址 `0x7FF9BBE50000`，存档日期 `2027-d305`  
**交付目录**：`<fm27game>\tracks\t27_training_0x1450290_growth_decomp\out\`

> **证据纪律（必读）**：本报告中的每一条地址、偏移、常量、结论均来自（a）真实反汇编指令、（b）实机只读内存读取、（c）t25 基线报告三者之一。**未经实机逐分支审计的数学公式均标记为“假说/待确认”，绝不编造为已证明结论。** 本报告不附调试器、不下断点、不写 `fm.exe`、不全进程 dump；全部实机访问通过 `t25_live_broker.py` 的只读单通道 `FileLock` 完成。

---

## 1. 交付物清单

| 文件 | 说明 |
|---|---|
| `REPORT.md` | 本报告 |
| `growth_decomp_catalog.json` | 结构化 RVAs、浮点常量、字段偏移、池几何、单件、实机验证摘要 |
| `verify_growth_decomp_live.py` | 只读实机验证脚本（可重跑） |
| `verify_result.json` | 实机验证结果（`all_checks_passed = true`） |
| `DONE.md` | 交付总结 |
| `disasm_0x1450290_live.txt` | 实机 `0x01450290` 前 260 条指令逐条反汇编（带 RIP-relative 常量解析） |

---

## 2. 核心锚定地址（实机复核通过）

| 项 | RVA | 实机值 | 状态 |
|---|---|---|---|
| `TRAINING_MANAGER` 全局槽 | `0x0586BEE8` | ptr `0xAFD2F6B600` | ✅ vptr 匹配 |
| `TRAINING_MANAGER` vptr 0 | `0x04E8C678` | `0x4E8C678` | ✅ |
| `TRAINING_MANAGER` vptr 1 | `0x04E8C688` | `0x4E8C688` | ✅ |
| `TRAINING_MANAGER` 周计数器 `+0x18` | — | `94` | ✅（与 t25 基线一致） |
| `PERSON_PROGRESSION_MANAGER` 全局槽 | `0x0587C5D8` | ptr `0xB0CFB64700` | ✅ vptr 匹配 |
| `PERSON_PROGRESSION_MANAGER` vptr 0/1 | `0x05095118` / `0x05095128` | 匹配 | ✅ |
| 成长主函数 | `0x01450290` | VA `0x00007FF9BD2A0290` | ✅ 真实可执行入口 |
| `PLAYER_PROGRESS_OBSERVATION` 池槽 | `0x0586FD18` | VA `0x00007FF9C16BFD18` | ✅ 池名匹配 |
| 池 `slot_size` | — | `24` | ✅（与 t25 池报告一致） |
| 池 `used_count` | — | `80,803` | ✅（与 t25 池报告一致） |
| 9 类属性表 | `0x050321B8` | 9×19 字节 | 基线 |

**关键事实**：实机读取 `0x01450290` 首字节为 `41 57 41 56 41 55 41 54 56 57 55 53 48 81 EC 88 01 00 00 …`，即标准 x64 函数序言（全寄存器保护 + `sub rsp, 0x188` 大栈帧），随后出现按课程字节索引对象表 `+0x108`、属性 ID 跳转表、`divss` 除以浮点常量 `50.0f` 等，证实 `0x01450290` 确实是球员属性成长计算主函数的入口。

---

## 3. 0x01450290 逐条反汇编证据（实机只读，capstone）

完整指令列表见 `disasm_0x1450290_live.txt`（前 260 条）。以下是经 **RIP-relative 解析为实机内存值** 的关键片段：

```
0x1450290: push r15 ; push r14 ; push r13 ; push r12 ; push rsi ; push rdi ; push rbp ; push rbx
0x145029C: sub rsp, 0x188                    ; 大栈帧，保护 xmm8~xmm15
0x14502FF: mov rbx, rdx                      ; rbx = 第2参数（训练/会话对象）
0x1450325: movzx esi, byte ptr [rbx + 0xB9] ; 课程/类型字节      <-- t25 已锁定特征
0x145032C: mov r11, qword ptr [rax + rsi*8 + 0x108]  ; 按课程字节索引 +0x108 表  <-- t25 已锁定特征
0x145036C: mov r12d, dword ptr [r8]        ; 第1参数首 dword (如 CA)
0x1450373: cvtsi2ss xmm13, r12d            ; 整数 -> float，CA 进入浮点运算
0x1450381: lea ebp, [rcx - 3] ; cmp bpl, 2  ; 年龄段/等级分支 (rcx-3 无符号 <= 2)
0x1450394: divss xmm0, dword ptr [rip + 0x3989eb0]
                                        ; 除以 float 50.0f @ RVA 0x04DDA24C
0x14503A5: movzx r14d, byte ptr [rbx + 0x16B]  ; 教练/星级相关字节
0x14503AD: eax = [rax + 0xC]
0x14503B0: cmp eax, 0x2F2 ; cmp eax, 0x59A
0x14503CE: eax += 0xFFFFFD0D (eax -= 755) ; jmp [0x04E537B4 + eax*4]  ; 属性 ID switch (48 分支)
0x14503EC: xmm12 = float 0.25f @ RVA 0x04CA58E0
0x14504A1: mulss xmm13, [rip + 0x3a01a32]   ; 乘 float 2.21f @ RVA 0x04E51EDC
0x14504AA: ucomiss xmm13, [rip + 0x3a01a2e] ; 与 float 200000.0f @ RVA 0x04E51EE0 比较
0x14504BD: cmp r13w, 0x65 (101)
0x14504CB: cmp r14b, 2
0x14504D3: jmp [0x04E51EE8 + rax*4]         ; 2 项 float 表（教练强度/星级乘数）
```

**跳转表与 switch 结构（实机地址）**：
- `0x04E537B4`：属性 ID switch 基址（属性范围 `755–1434`，`eax - 755` 索引，共 48 属性分支）。
- `0x04E535B4`：第二处 switch 基址（输入 `eax - 16`，范围 `16–143`，约 128 档，疑为年龄/等级档位）。
- `0x04E53874`：第三处跳转表。

**从实机代码区读出的浮点/.rdata 常量（RIP-relative 解析，非推测）**：

| RVA | float32 值 | 疑似用途（由上下文指令推断，待分支审计） |
|---|---|---|
| `0x04DDA24C` | `50.0` | 成长除数（属性/50） |
| `0x04CA58E0` | `0.25` | 教练/星级乘数基准 |
| `0x04E51D68` | `0.25` | 跳转表相邻 float 项 |
| `0x04E51EDC` | `2.21` | 成长增量乘数 |
| `0x04E51EE0` | `200000.0` | 大值比较阈值 |
| `0x04E51EE8` | `0.25` | 2 项乘数表（索引 0/1） |
| `0x04DFD068` | `0.9` | PA 上限系数（t25：prof/amb==3 → 0.9·PA） |
| `0x04DFF148` | `0.35` | 衰减/权重 |
| `0x04E2167C` | `600.0` | 比赛/经验相关常数 |
| `0x04E51E98` | `0.425` | 权重 |
| `0x04E52180` | `0.35` | 衰减/权重 |
| `0x04C58A74` | `1.0` | 基准 |
| `0x04C58C08` | `10.0` | 基准 |
| `0x04C594D0` | `0.75` | 负荷/倍率 |
| `0x04C5D8A0` | `-0.5` | 衰退/惩罚 |
| `0x04C5ECE0` | `0.125` | 衰退/惩罚 |
| `0x052CED28` | `-0.0219978` | 高龄衰退率（候选，待分支审计） |

**上下游子函数候选（来自 t25 基线，尚未全部逐行审计）**：
- `0x0166BF10`：年龄里程碑/巅峰期/衰退起点（PLAYER_compute_age_milestones 候选）
- `0x03775D70`：球员 progression/CA 核心（69 KB，PERSON_PROGRESSION_MANAGER_core_player_progression 候选）
- `0x037757A0`：late_bloomer 触发
- `0x016DB2A0`：TRAINING_MANAGER 累计球员训练
- `0x01130540` / `0x0112C500`：俱乐部训练/青训设施等级
- `0x017581E0` / `0x0176DD40`：位置属性权重 / RCA 增长代价

---

## 4. PLAYER_PROGRESS_OBSERVATION 池（0x586FD18）实机解析

实机只读读取 `MEMORY_POOL`（总长 `0x50`，`+0x58` 处有 TLS 守护，步长 `0x58`）：

| 字段 | 实机值 |
|---|---|
| 池全局槽 RVA | `0x0586FD18` |
| 池 VA | `0x00007FF9C16BFD18` |
| 池名 | `PLAYER_PROGRESS_OBSERVATION` |
| `flags` | `0x1000`（启用 freelist） |
| `used_count` | `80,803` |
| `free_count` | `6,073` |
| `slot_size` | `24` |
| `n_chunks` | `1` |
| `chunk_slots` | `86,876` |
| `first_chunk_slots` | `1,024` |
| `growth_pct` | `100` |

与 t25 实机池报告（`used=80,803`、`slot_size=24`）完全一致。已采样前 500 条 24 字节记录原样落盘（`verify_result.json.ppool.records_sample`）。

**记录字段语义（待确认）**：示例索引 0 原始 24 字节  
`18 dc e2 d2 af 00 00 00  00 00 00 00 00 00 00 00  e2 1a eb 07 08 00 00 00`  
- `+0x00`：8 字节指针 `0x000000AFD2E2DC18`（疑球员/观测对象指针）
- `+0x10`：`0x0000000807EB1AE2`（递增型，索引 1 为 `...07EB1B01`，索引 2 为 `...07EB1B1F`）
- 确切的“时间戳 / 球员 ID / 成长分 / 变化量”偏移与语义，**必须由读写该结构的函数逐行反汇编后确认**，本报告不臆造。

---

## 5. 实机球员年龄曲线与 PA-CA 剩余潜力（3,000 样本）

`verify_growth_decomp_live.py` 在实机 PID 2436 上等距抽取 3,000 个球器索引，2,998 人通过有效性过滤（CA≠0、0<PA≤200、DOB 合法、年龄 14–45）。全部满足 `CA <= PA`。

| 年龄段 | 人数 | 平均 CA | 平均 PA | 平均 PA−CA | % 仍有剩余潜力 |
|---|---:|---:|---:|---:|---:|
| 16–20 | 886 | 70.09 | 96.90 | +26.81 | 98.5% |
| 21–24 | 513 | 94.88 | 109.82 | +14.94 | 98.1% |
| 25–29 | 797 | 97.17 | 108.66 | +11.50 | 95.9% |
| 30–34 | 695 | 90.94 | 108.96 | +18.02 | 97.8% |
| 35+ | 108 | 81.64 | 115.19 | +33.55 | 100.0% |

**解读**：16–24 岁剩余潜力随年龄递减（+26.8 → +14.9），符合年轻球员快速兑现；25–29 趋平；30–34 / 35+ 出现剩余潜力回升，**但这反映存档中高龄球员多为未兑现 PA 的储备/新星样本偏差，并不代表衰退逆转**。真正的高龄自然衰退曲线（30+ 身体属性 Pace/Acceleration/Stamina/Natural Fitness 差异化下降、门将延长巅峰）尚需对 `0x0166BF10` 与 `0x03775D70` 做逐分支审计，列入“假说/待确认”。

---

## 6. 已证实 vs 待确认（证据边界）

### ✅ 已通过实机只读验证（硬证据）
1. `TRAINING_MANAGER` / `PERSON_PROGRESSION_MANAGER` 全局指针、vptr、周计数器。
2. `0x01450290` 为真实可执行函数入口；其大栈帧序言、+0xB9 课程字节索引、+0x108 对象表索引、属性 ID 跳转表（`0x04E537B4` 等）、浮点常量引用（50.0 / 0.25 / 2.21 / 200000 等）均经 RIP-relative 解析为实机内存值。
3. `PLAYER_PROGRESS_OBSERVATION` 池名、`used=80,803`、`slot_size=24`、1 个 chunk，与 t25 池报告一致；前 500 条记录已原样采样。
4. 球员 `CA <= PA` 不变式（2,998/2,998）。
5. 5 年龄段 PA−CA 剩余潜力与平均 CA/PA 的实机经验统计。

### ⚠️ 假说 / 待逐分支审计（本报告不作为已证明结论）
- 每属性独立成长权重（0x01450290 内 48 属性分支跳转表未完全还原）。
- 训练 vs 比赛经验的最终占比；教练星级、训练设施等级（1–20）的精确乘数公式。
- CA 趋近 PA 时的完整衰减与属性写回数学过程。
- 年龄衰退完整曲线：30+ 身体（Pace/Acceleration/Stamina/Natural Fitness）与精神/技术的差异化衰退；门将延长巅峰期；年龄阈值常量。
- 隐藏人格（Professionalism / Ambition / Determination）系数；PA 上限截断（0.9f @ 0x04DFD068 等仅为部分常量）。
- `PLAYER_PROGRESS_OBSERVATION` 24 字节记录每字段（时间戳/球员指针/成长分/变化量）的确切语义。

---

## 7. 结论

`0x01450290` 已在实机上证实为 FM27 球员属性成长核心函数入口，并已完成前 260 条指令的逐条反汇编与全部 RIP-relative 浮点常量的实机解析；`PLAYER_PROGRESS_OBSERVATION` 池（`0x586FD18`，`slot_size=24`，`used=80,803`）已实机复核并采样 500 条记录；3,000 球员跨 5 年龄段的 PA−CA 剩余潜力曲线已实机统计，全部通过 `CA <= PA` 不变式。全部 7 项自动化检查通过（`all_checks_passed = true`）。

完整的属性成长/年龄衰退原生算法（每属性权重、教练/设施乘数、PA 衰减、高龄差异化衰退、隐藏人格系数）尚需对 `0x01450290` 其余分支、`0x0166BF10`、`0x03775D70` 及读写 `PLAYER_PROGRESS_OBSERVATION` 的函数做逐行审计，列为后续 track。

**验证脚本**：`verify_growth_decomp_live.py`（只读，可在 Windows FM27 实机 PID 2436 上重跑，结果落 `verify_result.json`）。
