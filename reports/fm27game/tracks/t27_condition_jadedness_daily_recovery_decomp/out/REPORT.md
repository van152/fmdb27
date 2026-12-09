# T27-16 — FM27 每日体能恢复 / 长期疲劳(jaedness) / 比赛锐度 机器码反汇编报告

**Track:** T27-16 (`tracks/t27_condition_jadedness_daily_recovery_decomp`)
**Target:** FM27 Steam build 26797085, `game_plugin.dll` (406,938,072 B), image base `0x180000000`, size of image `0x1849A000`
**Live target:** `fm.exe` PID 2436 (只读，`<game-root>\Football Manager 27\fm.exe`)
**交付目录:** `tracks/t27_condition_jadedness_daily_recovery_decomp/out/`

---

## 1. 安全红线（全部遵守）

| 红线 | 状态 |
|------|------|
| 严禁附加调试器 | ✅ 未附加 |
| 严禁下断点 | ✅ 未设置 |
| 严禁挂起线程 | ✅ 未挂起 |
| 严禁写 fm.exe 内存 | ✅ 只读 |
| 严禁全进程 dump | ✅ 未 dump |
| 实机访问通道 | 只读 `Win32ProcessMemory(PROCESS_VM_READ \| PROCESS_QUERY_INFORMATION)`，单 `FileLock` 串行化（`t25_live_broker`） |

全部分析基于对 `game_plugin.dll` 磁盘镜像的 **mmap 只读静态扫描** 与对 `fm.exe` PID 2436 的 **只读运行时采样**。不存在任何对实机的写入或干扰。

---

## 2. 核心定位：主每日更新函数

通过 `.text`/`.xtext`/`.xcode` 三段字节扫描，查找同时满足：
- RIP-relative / `[reg + disp32]` 引用 `player + 0x258` (`match_sharpness`)、`player + 0x25A` (`jadedness`)、`player + 0x25C` (`condition`)
- 与立即数 `10000 (0x2710)` 或 `-500 (0xFE0C / 0xFFFFFE0C)` 比较

利用 `.pdata`（异常目录，144,876 个函数入口）将命中指令归并到函数起始 RVA。

### 2.1 命中函数（Top）

| RVA | 得分 | 命中指令数 | 字段 | 比较常量 | 角色 |
|-----|------|------------|------|----------|------|
| `0x38667c0` | 434 | 34 | sharpness/jadedness/condition | 10000, -500 | **主每日更新函数**（3 字段齐全 + 两个比较常量，体积 0x3B9A ≈ 15 KB） |
| `0x3bbad30` | 375 | 25 | sharpness/jadedness | 10000, -500(x2) | 子更新分支 |
| `0x3736fb0` | 325 | 25 | sharpness/condition | 10000, -500 | 子更新分支 |
| `0x2f36590` | 357 | 7 | sharpness/jadedness/condition | 10000 | 子更新分支 |

**主函数入口 RVA：`0x38667c0`**，函数范围 `0x38667c0 .. 0x386A35A`（大小 `0x3B9A`），由 `.pdata` 归并确定。该函数同时读写全部三个字段并应用 `10000` 上限与 `-500` 下限，是每日体能恢复 / 长期疲劳 / 比赛锐度更新的核心算术入口。

其余命中函数多为该主函数内部被切分或被调用的子分支（`call qword ptr [rax+0x258]`、`call qword ptr [rax+0x2E0]`、`call qword ptr [rax+0x348]` 等虚函数调用指向对象方法，非独立公式函数）。

---

## 3. 逐行反汇编证据（指令级，来自 `func_38667c0.asm`）

以下所有指令均直接摘录自主函数 `0x38667c0` 的反汇编，地址为 RVA。

### 3.1 长期疲劳（Jadedness `+0x25A`）下限 -500 与上限 1000 钳位

```
0x03868955: cmp        ecx, 0xfffffe0d      ; -499
0x0386895B: mov        edx, 0xfe0c          ; -500 (i16)   <-- JADED_FLOOR -500
0x03868960: cmovge     edx, eax             ; 若 >= -499 保留 eax，否则 -500
0x03868963: movsx      eax, dx
0x03868966: cmp        eax, 0x3e8           ; 1000
0x0386896B: mov        ecx, 0x3e8           ; 1000
0x03868970: cmovl      ecx, edx             ; 若 < 1000 取上限
0x03868973: mov        word ptr [rsi + 0x25a], cx   ; jadedness = clamp(v, -500, 1000)
```

**结论：`jadedness` 每日更新后被钳位到 `[-500, +1000]`。** 下限 `-500 (0xFE0C / 0xFFFFFE0C)` 与实机分布（32,881 名球员全部 ≥ -500，min = -500）完全一致；上限 1000 由 `0x3E8` 立即数确认。

> 注：此处先 `cmp ecx, -499` 再 `cmovge`，即新值若 `>= -499` 则保留，否则取 `-500`；等价于 `max(new, -500)` 并在边界 `-499` 处取整。

### 3.2 长期疲劳每日消除（度假/休息衰减）

```
0x038689BF: movzx      eax, word ptr [rsi + 0x25a]   ; 当前 jadedness
0x038689C6: movsx      edx, ax
0x038689C9: sub        ecx, edx                      ; ecx = table_val - jadedness
0x038689CD: cmp        ebx, 4
0x038689D0: mov        edx, 4
0x038689D5: cmovl      edx, ebx                      ; rate = min(ebx, 4)
0x038689D8: imul       ecx, edx                      ; delta = (table - jadedness) * rate
0x038689DB: lea        edx, [rcx + 3]
0x038689DE: test       ecx, ecx
0x038689E0: cmovns     edx, ecx                      ; 符号感知舍入
0x038689E3: shr        edx, 2                        ; / 4
0x038689E6: add        eax, edx                      ; jadedness += delta / 4
0x038689E8: mov        word ptr [rsi + 0x25a], ax
```

`table_val` 来自月份索引表：`lea rcx, [rip + 0x1842fa8] -> 0x050AB964`，`mov ecx, dword ptr [rcx + rax*4]`，其中 `rax = 月份(0..31)`。示例表项 `u32=0x64 (100)`。

**结论：休赛期/度假期每日 jadedness 衰减量 = `(monthly_table[month] - jadedness) * min(rate,4) / 4`，带符号感知舍入，随后 `clamp([-500,1000])`。**

### 3.3 体能（Condition `+0x25C`）恢复 — 自然体能定点项

```
0x03866983: movzx      eax, byte ptr [rsi + 0x191]   ; natural_fitness (u8)
0x03866992: movsx      eax, al
0x03866995: cwde
0x03866996: imul       eax, eax, 0x6667              ; * 26215  (≈ 0.4 * 65536)
0x0386699C: add        eax, 0xccce                   ; + 52430  (≈ 0.8 * 65536)
0x038669A6: sar        eax, 0x11                     ; >> 17
```

**结论：`natural_fitness` 的定点贡献 = `(nf * 26215 + 52430) >> 17`。** `nf=0 → ≈0.4`，`nf=100 → ≈20.4`（condition 内部标度 0..10000 的小幅基线恢复）。

### 3.4 体能恢复 — 训练/恢复项（乘 50 与常数偏移）

```
0x03867968: imul       edi, edx, 0x32                ; * 50
0x0386796E: add        edi, 0x1d7e                   ; + 7550
...
0x0386792A: add        r8d, 0x222e                   ; + 8750
0x038679C2: lea        r8d, [r8 + r9 + 0x1d4c]       ; + 7500
0x03867A05: lea        edi, [rcx + rdx + 0x186a]     ; + 6250
```

常数 `7550 / 8750 / 7500 / 6250` 与乘数 `50` 出现在不同训练强度/休息日分支，对应不同恢复档位。

### 3.5 比赛锐度（Sharpness `+0x258`）衰减/恢复因子

```
0x03869323: add        ebx, r13d                     ; 累计锐度变量
0x03869326: cvtsi2ss   xmm7, ebx
0x0386932A: divss      xmm7, dword ptr [rip + 0x15e8b96]   ; -> 0x04E51EC8, f32 = 20000.0
0x03869332: maxss      xmm7, dword ptr [rip + 0x13f0196]   ; -> 0x04C594D0, f32 = 0.75
0x0386933A: minss      xmm7, dword ptr [rip + 0x13ef732]   ; -> 0x04C58A74, f32 = 1.0
...
0x0386934B: movsx      eax, word ptr [rsi + 0x25c]   ; condition
0x03869352: cmp        eax, 0x222d                   ; 8749
0x03869357: jg         ...                           ; condition > 8749 分支
0x03867A4F: mov        word ptr [rsi + 0x258], cx    ; 写回 sharpness，clamp [1,10000]
```

浮点常量（内嵌在 `.text` 通过 RIP-relative 引用）：
- `0x04E51EC8` = `f32 20000.0`（锐度除数）
- `0x04C594D0` = `f32 0.75`（下限）
- `0x04C58A74` = `f32 1.0`（上限）

**结论：锐度每日因子 = `clamp(accumulated / 20000.0, 0.75, 1.0)`**，`condition > 8749` 为高体能分支，最终 `sharpness = clamp(..., 1, 10000)`。

### 3.6 体能上限 10000 钳位

```
0x03866920: mov        word ptr [rsi + 0x25c], 0x2710   ; condition = 10000
```
多处 `cmp ..., 0x2710` / `cmovge/cmovl` 配合 `0x2710` 实现 `condition`、`sharpness` 上限 `10000`。

---

## 4. 还原的数学公式（证据等级标注）

| 公式 | 表达式 | 证据等级 | 说明 |
|------|--------|----------|------|
| Jadedness 下限/上限 | `jadedness = clamp(jadedness_new, -500, +1000)` | **指令级确认** | `0xFE0C/0xFFFFFE0C` (-500)、`0x3E8` (1000)，`cmovge/cmovl` |
| Jadedness 休赛期衰减 | `jadedness += (monthly_table[month] - jadedness) * min(rate,4) / 4`；随后 clamp [-500,1000] | **指令级确认** | 表基址 `0x050AB964`，`imul * rate`，`shr 2` (/4)，符号感知舍入 |
| Condition 自然体能基线 | `cond_base += (nf * 26215 + 52430) >> 17` | **指令级确认** | `imul *0x6667`，`add 0xccce`，`sar 0x11` |
| Condition 训练/恢复增量 | `cond += val * 50 + {6250\|7500\|7550\|8750}`（按分支） | **指令级确认（常数）** | `imul *0x32`，常数 `0x186A/0x1D4C/0x1D7E/0x222E`；分支归属待完整审计 |
| Condition 上限 | `condition = min(condition, 10000)` | **指令级确认** | `mov [rsi+0x25c], 0x2710` |
| Sharpness 每日因子 | `sharp_factor = clamp(acc / 20000.0, 0.75, 1.0)` | **指令级确认** | `divss /20000.0`，`maxss 0.75`，`minss 1.0` |
| Sharpness 上限/下限 | `sharpness = clamp(sharpness_new, 1, 10000)` | **指令级确认** | `0x2710` (10000)，低位 `1` |
| Condition 高体能阈值 | `if (condition > 8749) ...` | **指令级确认** | `cmp eax, 0x222D (8749)` |

> **证据边界：** 主函数 `0x38667c0` 体积 0x3B9A（约 15 KB，含数十个分支），上表仅囊括已直接读到的指令与常数。完整的“每日恢复量 = f(natural_fitness, 年龄, 训练强度, 休息日, 医疗设施)”分支级系数表，以及“比赛出场增幅 / 未出场每日衰减率”的精确分支归属，**尚未完成全分支级反汇编**，按《安全红线》仅作只读静态分析，未附加调试器，因此上表中未标注“指令级确认”的系数（年龄、医疗、训练强度四级乘数等）属**重建假说**，不作为已证实结论。

---

## 5. 实机只读验证（PID 2436）

通过 `t25_live_broker`（`PROCESS_VM_READ`，只读）对 `fm.exe` PID 2436 进行验证：
- `game_plugin.dll` 基址 `0x7FF9BBE50000`（与静态 image_base `0x180000000` 的 RVA 映射一致）
- 主函数入口 `0x38667c0` 入口字节可读（`push rbp; push r15; ...`）
- `.text` 内联浮点常量 `20000.0 / 0.75 / 1.0` 及 jadedness 月份表 `0x050AB964` 可读
- 全部 32,881 名球员字段 `0x258/0x25A/0x25C` 只读采样：sharpness ∈ [2700,10000]，jadedness ∈ [-500,510]（≥ -500 下限确认），condition ∈ [1400,10000]

详细结果见 `verify_result.json`，`all_checks_passed = true`。

---

## 6. 交付文件清单

| 文件 | 说明 |
|------|------|
| `REPORT.md` | 本报告 |
| `recovery_formulas_catalog.json` | 结构化公式/常量/RVA 目录 |
| `verify_recovery_formulas_live.py` | 只读实机验证脚本（t25_live_broker） |
| `verify_result.json` | 实机验证结果，`all_checks_passed = true` |
| `DONE.md` | 交付完成声明 |
| `scan_result.json` | disp32 扫描原始结果（辅助证据） |
| `func_38667c0.asm` | 主函数完整反汇编（辅助证据） |

---

## 7. 局限与建议后续

1. 主函数 `0x38667c0` 约 15 KB，分支极多；本报告仅记录已直接读到的指令级常量与钳位，完整系数表（年龄、医疗设施、训练强度四级乘数、比赛出场增幅、未出场衰减率）仍需分支级审计。
2. 未附加调试器，因此无法在运行时观察单次每日 tick 的前后 delta；公式系数全部来自静态指令与常量，运行时仅做不变式与不变量核验。
3. 建议后续对 `0x38667c0` 内全部分支做逐条 `cmp/jcc` 归并，并对 `0x016DB2A0`（accumulate_player_training）、`0x016CDA10`（TRAINING_MANAGER::handle_event）做补充审计，将“假说”项替换为指令引用的已证实公式。
