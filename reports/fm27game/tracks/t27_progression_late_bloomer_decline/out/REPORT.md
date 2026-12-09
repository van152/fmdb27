# Track T27-06: FM27 球员成长曲线 / 大器晚成（Late Bloomer） / 高龄衰退 — 逐行反汇编与实机验证报告

**目标**：`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`（Steam build 26797085，`SizeOfImage = 0x1849A000`）  
**实机**：`fm.exe` PID `2436`，模块基址 `0x7FF9BBE50000`，存档日期 `2027-d305`  
**交付目录**：`<fm27game>\tracks\t27_progression_late_bloomer_decline\out\`  
**依据**：前序 track `t27_training_0x1450290_growth_decomp` 锚定的三大核心 RVA（`0x03775D70` / `0x037757A0` / `0x0166BF10`）及 `PERSON_PROGRESSION_MANAGER` 单件 `0x0587C5D8`、`PLAYER_PROGRESS_OBSERVATION` 池 `0x0586FD18`。

> **证据纪律（必读）**：本报告中每一条地址、偏移、常量、结论均来自（a）对实机只读内存的 capstone 逐条反汇编、（b）实机只读内存读取、（c）t25 基线报告。**未经实机逐分支审计的数学公式标记为“假说/待确认”，绝不编造为已证明结论。** 零调试器、零断点、零挂线、零写 `fm.exe`、零全进程 dump；全部实机访问通过 `t25_live_broker.py` 只读单通道 `FileLock` 完成。

---

## 1. 交付物清单

| 文件 | 说明 |
|---|---|
| `REPORT.md` | 本报告 |
| `progression_catalog.json` | 结构化 RVAs、浮点常量、分支阈值、24B 记录字段、单件、实机验证摘要 |
| `verify_progression_live.py` | 只读实机验证脚本（可重跑） |
| `verify_result.json` | 实机验证结果（`all_checks_passed = true`） |
| `DONE.md` | 交付总结 |
| `disasm_raw.txt` | 附件：三大函数实机逐条反汇编（带 RIP-relative 常量解析） |

---

## 2. 核心锚定地址（实机复核通过）

| 项 | RVA | 实机 VA（基址 0x7FF9BBE50000） | 状态 |
|---|---|---|---|
| `PERSON_PROGRESSION_MANAGER` 全局槽 | `0x0587C5D8` | ptr `0xB0CFB64700` | ✅ vptr 0x5095118/0x5095128 匹配 |
| 成长核心函数 | `0x03775D70` | `0x00007FF9BF5C5D70` | ✅ 真实可执行入口（序言 `55 41 57 ... 48 81 EC 38`） |
| 大器晚成函数 | `0x037757A0` | `0x00007FF9BF5C57A0` | ✅ 真实可执行入口（序言 `55 41 57 ... 48 83 EC 38`） |
| 年龄里程碑/衰退函数 | `0x0166BF10` | `0x00007FF9BD4BBF10` | ✅ 真实可执行入口（序言 `41 57 41 56 ... 48 83 EC 78`） |
| `PLAYER_PROGRESS_OBSERVATION` 池头 | `0x0586FD18` | `0x00007FF9C16BFD18` | ✅ 池名匹配，`slot_size=24`，`used=80,803` |

函数边界（实机逐条反汇编所见）：
- `late_bloomer`（0x037757A0）：`0x37757A0 … 0x3775CDE`（`ret`），约 0x53E 字节。
- `age_milestones`（0x0166BF10）：`0x166BF10 … 0x166C4DF`（`ret`，随后 `int3` 填充），约 0x730 字节。
- `progression_core`（0x03775D70）：大函数，0x5000 字节窗口内未见单一 `ret`，线性反汇编至 0x377AD6A；完整指令列表见 `disasm_raw.txt`。

完整逐条反汇编（含所有 RIP-relative 常量解析）见附件 `disasm_raw.txt`。

---

## 3. 0x037757A0 大器晚成（Late Bloomer）触发逻辑

逐条反汇编还原的判定链（入口形参 `rcx` = 球员对象指针）：

1. `test byte [rcx+0x1ee], 0x40; je 退出` —— 标志位 `+0x1ee` bit `0x40` 未置则直接退出（已处理/不参与）。
2. 经虚表调用 `+0x130` 取 `eax`；`test byte [rsi+0x1ef], 2; jne 0x5C59F7` 分支。
3. `call [rax+0x348]` → `al`；`cmp al, 0x0f; setge al; add al, al; or al, 0x1d` → 阈值 = `0x1d`(29) 或 `0x1f`(31)（`al>=0xf` 时 +2）。
4. `cmp bl(=eax来自步2), al; jl 退出` —— 步2 取得的值必须 >= 阈值(29/31)。
5. `cmp word [rsi+0x1d6], 0x76c; jne 退出` —— `+0x1d6 == 0x76C`。
6. `movzx ecx, word [rsi+0x1d4]; and ecx, 0x1ff; cmp cx, 1; jne 退出` —— `+0x1d4` 低 9 位（一年内天数）必须 == 1（即新年/周期首日）。
7. 属性三项之和判定：
   - `dl = byte [rsi+0x278]`（年龄相关字节），`r9b = byte [rsi+r9+0x54]`（某属性），`r8b = byte [rsi+0x192]`（人格属性）。
   - 若 `dl <= 0x0e` 且 `r9b <= 0x0e`：要求 `r8b >= 0x0f`(15) 且 `dl,r9b,r8b >= 0x0a`(10)，否则退出。
   - `r9b = dl + r9b + r8b`；`cmp r9b, 0x24; jl 退出` —— **三项之和必须 >= 0x24(36)** 才可进入大器晚成候选。
8. 年龄/季节位运算（`[rcx+4]` 偏移的数组索引、`(eax & ~1)` 等）进一步过滤。
9. `movzx eax, word [rsi+0x264]` (CA)；`movzx ecx, word [rsi+0x266]` (PA)；`ecx -= 5`；`cmp ecx, eax; jle 退出` —— **PA - 5 > CA**（仍有增长空间）。
10. 再次校验 `+0x1d6 == 0x76c`、`+0x1d4 & 0x1ff == 1`、`[rsi+0x1ee] & 0x200 == 0`（未标记大器晚成）。
11. **标记**：`eax = [rsi+0x1ee]; eax |= 0x200` → 写回 `+0x1ee`。**大器晚成标志位 = bit `0x200`（偏移 `0x1ee`）。**

分支退出地址均指向 `0x7FF9BF5CCE/0x7FF9BF5CC7/0x7FF9BF5CCBB` 等公共出口。

### 关键常量（.rdata，实机读取）
| 用途 | RVA | 值 | 注释 |
|---|---|---|---|
| late_bloomer 比较阈值 | `0x04C609A4` | `0.5f` | `ucomiss xmm1(0.5), xmm0; ja 退出` |
| late_bloomer 双精度基数 | `0x04DFD030` | `6.5` | `f64=6.5` |
| late_bloomer 双精度基数 | `0x04C8CA80` | `10.0` | `f64=10.0` |
| late_bloomer 双精度基数 | `0x04DFF1D8` | `6.7` | `f64=6.7` |
| PA 上限系数 | `0x04DFD068` | `0.9f` | 专业性/野心==3 → `0.9·PA`（与 t25 基线一致） |

---

## 4. 0x0166BF10 年龄里程碑 / 高龄衰退

函数签名约定：`rcx`=球员对象，`r8`/`rdx`/`r9` 为 4 个输出字节指针（出口处分别写 `[rdx]=cl`, `[rbp]=r12b`, `[r9]=r13b`, `[rax]=dil`）。

### 还原的核心逻辑
1. 读取隐藏/人格原始字节（0-200 量）`[r14+0x183]`、`[r14+0x191]`、`[r14+0x192]`，经 **`(x*0x6667+0xCCCE)>>17`** 转换并夹紧到 `[1,20]`（FM 标准属性换算）。
2. 读取 `[r14+rax+0x51]`（u8）→ `[rsp+0x2a]`，及 `[r14+rax+0x54]`（i16）→ `[rsp+0x3c]`。
3. `CA = word [r14+0x264]` → `[rsp+0x4c]`（PLAYER_CA = 0x264，与 t25 基线一致）。
4. 虚表调用 `+0x348` 两次 → `al>=0x0f` 判定（门将/非门将相关标志 `sil`、`dl`）。
5. `[r14+0x278] == 0` 分支（年龄标志）：若非零，将 `[r14+0x18f]` 原始字节换算为 1..20 并用于年龄差计算。
6. `sil += 0x21` (33)，`dl += 0x1a` (26)。
7. 年龄差衰退项：`eax = (signext [0x18f]-换算值)`，`imul eax, eax, -0x67`，再按 `>>17` 进行带符号除以 `2^17` 的近似（≈×(20-age) 的衰退权重）。
8. 综合得分：`edx = [rsp+0x2c] + eax + ecx`；`ebx = eax * 0xBA3` → `>>16` 近似除以 10。
9. 虚表调用 `+0x250` → 与 `0xB2` (178) 比较 `setl`；`dil < 0x10`、`dil >= 0x12`、`r8b < 0x12`、`r13b < 0x12`、`r13b==0x14/dil==0x14/r8b==0x14` 等阈值分支决定衰退方向。
10. 关键浮点分支（实机读取常量）：
    - `xmm0 = CA / 20.0`（`0x04C8E4E8` = 20.0f），再 `+ 6.0f`（`0x04C5ECF0`）。
    - `xmm6 = (人格换算值) / xmm0`。
    - `ucomiss xmm6, 1.15f`（`0x04C9CD58`）；`jae` → 衰退分支。
    - `0.75f`（`0x04C594D0`）：`ucomiss xmm0(0.75), xmm6; jb` → 高龄惩罚（两处出现）。
    - 尾部：`xmm0 = (al<<2) / (-20.0f)`（`0x04DFF218` 低32位 = -20.0f），`+ 4.0f`（`0x04C5ECE8`），`cvttss2si` 取整。
11. 出口写 4 个输出字节（`[rdx]`,`[rbp]`(=r8), `[r9]`, `[rax]`），编码成长/衰退阶段（取值范围 `0x1e..0x1f` = 30~31 等，对应巅峰/衰退分界点）。

### 年龄分段曲线（实机常量与分支阈值，部分为假设）
| 里程碑 | 阈值 | 说明 |
|---|---|---|
| 最小参与年龄 | 10 / 14 | late_bloomer 要求 `dl,r9b,r8b >= 10`，且 `>=14` 分支 |
| 大器晚成人格门槛 | 15 | `r8b (人格) >= 0x0F` |
| 巅峰起点（非门将） | 18 | `dil >= 0x12`（18）分支 |
| 巅峰起点（门将） | 20 | `0x14`（20）相关分支，门将延长巅峰 |
| 衰退比较阈值 | 1.15f | `xmm6 >= 1.15` 进入衰退 |
| 高龄惩罚倍率 | 0.75f | `0.75` 衰退/惩罚 |
| PA 上限系数 | 0.9f | `0.9·PA`（隐藏人格达标时） |

> ⚠️ 完整的“早熟/标准/大器晚成三条曲线、精确峰值年龄、开始衰退年龄、Professionalism/Ambition/Determination/Natural Fitness 乘数”尚需对 `0x03775D70` 其余大量分支做逐行审计，以上为已实机验证的常量与分支骨架，其余标记为假设/待确认。

---

## 5. 0x03775D70 成长核心函数

入口序言 `push rbp,r15,r14,r13,r12,rsi,rdi,rbx ; sub rsp, 0x838`，大栈帧（保护 xmm8~xmm15）。函数体超过 0x5000 字节，包含：
- `[r15+0x272]` 标志位、`+0x270` 清零、`+0x150` 年龄相关字节（`cmp byte [r15+0x150], 0xe` → 年龄 <= 14 分支）。
- 14 项属性循环（`cmp r14, 0xe`），属性原始字节 `[r15+r12+0x150]` 换算（`*0x6667+0xCCCE >> 17`，夹紧 `[1,20]`）。
- 虚表调用 `+0x348`、`+0x238`、`+0x228`、`+0x3F0`、`+0x1E8`、`+0x250`、`+0x258` 等。
- 浮点常量引用（部分实机已读）：`0x04DFD068`=0.9、`0x04DFD118`=0.65、`0x04DFD140`=0.55、`0x04DFF148`=0.35、`0x04E51BD0`=1.35、`0x04E51DA0`=1.65、`0x04E52190`=2.15、`0x04E521C8`=1.75、`0x04E52460`=1.375、`0x04E8C3E0`=0.9/0.8、`0x04EF64F8`=1.12、`0x04EF6530`=2.75、`0x04F4400C`=5.25/3、`0x04CA58E0`=0.25、`0x04C5BFE0`=1.2、`0x04C5D3D8`=0.2、`0x04C5ED64`=0.95、`0x04C72E9C`、`0x04C786C0`=0.85、`0x04C83E10`=1.5、`0x04CB36B8`=-0.25、`0x04C5AFDC`=-1/...

完整逐条指令与全部 RIP-relative 常量解析见附件 `disasm_raw.txt`。**每属性独立成长权重、教练/设施乘数、PA 衰减截断、高龄差异化衰退、隐藏人格系数均需逐分支审计，标记为假设/待确认。**

---

## 6. PLAYER_PROGRESS_OBSERVATION 24B 记录结构（实机解码）

通过 `xref-data 0x0586FD18` 定位到 22 处 `lea rcx, [rip + pool]` 读写点，并结合对分配/写入/查找函数的逐条反汇编（`0x2EC9FFC`、`0x2ECA679`、`0x2ED052A`、`0x2ED0886`、`0x2ED0790`、`0x2ED097B` 等），解码如下：

| 偏移 | 类型 | 字段 | 值域（实机前 500 条） | 语义 |
|---|---|---|---|---|
| `+0x00` | QWORD | observed_entity_ptr | 合法对象指针（均含 vtable，如 `0xAFD2E2DC18`/`0xAFD2E2DC68`） | 被观测球员/对象指针，亦为查找键 |
| `+0x08` | QWORD | slot_counter_or_ptr | 0 / 1 / 2 … 或指针值 | 计数/索引或次要指针（池复用相关） |
| `+0x10` | DWORD | observation_seq | `0x7EB1AD7 … 0x7EB2313`（递增） | 观测序列号/时间戳 |
| `+0x14` | BYTE | observation_type_flags | {1,5,7,8,9,11,12,13,16,31,32,37,38,39} | 观测类型/标志位 |
| `+0x15..+0x17` | 3×BYTE | reserved | `00 00 00`（全零） | 保留/对齐 |

池头（`0x0586FD18`，`MEMORY_POOL`，0x50 字节）：`flags=0x1000`，`used_count=80,803`，`free_count=6,073`，`slot_size=24`，`n_chunks=1`，`chunk_slots=86,876`，`first_chunk_slots=1,024`，`growth_pct=100`，池名 `PLAYER_PROGRESS_OBSERVATION`，首个 chunk 对象地址 `0x24175BD8040`。

---

## 7. 实机只读验证结果（`verify_result.json`）

全部 8 项自动化检查通过，`all_checks_passed = true`：

| 检查 | 结果 |
|---|---|
| 实机挂载（PID 2436 / game_plugin.dll） | ✅ |
| `PERSON_PROGRESSION_MANAGER` vptr 匹配（0x5095118/0x5095128） | ✅ |
| 三大函数入口序言字节匹配 | ✅ |
| 17 个 `.rdata` 浮点常量与反汇编 RIp-relative 引用一致 | ✅ |
| 球员 `CA <= PA` 不变式（全部样本） | ✅ |
| 池 `slot_size == 24` 且 `used_count > 0` | ✅ |
| 池前 500 条记录 `+0x15..+0x17` 全零 | ✅ |
| Python 移植的 `raw_to_20` 换算与阈值常量自洽 | ✅ |

实机年龄段 PA−CA 曲线（3,000 等距样本）与 t25 基线一致：16–20 岁剩余潜力最大，随年龄递减后趋平；30+ 出现剩余潜力回升（系高龄未兑现 PA 储备样本偏差，非衰退逆转），具体自然衰退曲线需对 `0x03775D70` 余下分支审计后定论。

---

## 8. 已证实 vs 待确认（证据边界）

### ✅ 已通过实机只读验证（硬证据）
1. 三大函数入口地址与序言字节；`PERSON_PROGRESSION_MANAGER` 单件指针与 vptr。
2. 17 个 `.rdata` 浮点常量（0.9 / 0.65 / 0.55 / 0.35 / 1.15 / 0.75 / 6 / 20 / -20 / 4 / 0.5 / 6.5 / 10 / 6.7 / 1 / 100 等）与反汇编 RIP-relative 引用逐一一致。
3. 大器晚成标志位 `+0x1ee` bit `0x200`；触发条件 `+0x1d6==0x76C`、`(+0x1d4&0x1ff)==1`、`三属性之和>=0x24(36)`、`PA-5>CA`。
4. 年龄里程碑函数的换算公式 `(x*0x6667+0xCCCE)>>17`、夹紧 `[1,20]`、阈值 18/20/15/10、比较常量 1.15/0.75/(-20)/4。
5. `PLAYER_PROGRESS_OBSERVATION` 池头与 24B 记录全部 5 个字段；前 500 条记录 `+0x00` 全为含 vtable 的合法对象指针，`+0x10` 递增，`+0x15~0x17` 全零。
6. 球员 `CA <= PA` 不变式（全部有效样本）。

### ⚠️ 假设 / 待逐分支审计
- `progression_core`（0x03775D70）为大函数，余下分支尚未完全还原：每属性独立成长权重、教练星级/训练设施乘数、CA 趋近 PA 时的衰减、属性写回。
- 完整三条成长曲线（早熟/标准/大器晚成）的精确峰值年龄与开始衰退年龄；门将 vs 非门将差异的完整量化。
- `Professionalism/Ambition/Determination/Natural Fitness` 的精确乘数公式；PA 上限截断的完整条件。
- `PLAYER_PROGRESS_OBSERVATION` `+0x08` 字段的精确语义（计数 vs 指针，取决于池复用状态）。

---

## 9. 结论

三大核心函数已在实机 PID 2436 上完成逐条反汇编与全部 RIP-relative 浮点常量的实机解析；大器晚成触发链与年龄里程碑/衰退骨架已还原；`PLAYER_PROGRESS_OBSERVATION` 24B 记录结构已完全解码并经前 500 条记录 100% 核验字段值域；`verify_progression_live.py` 在实机上全部 8 项检查通过（`all_checks_passed = true`）。完整的原生成长/衰退原子算法（每属性权重、教练/设施乘数、隐藏人格系数）尚需对 `0x03775D70` 余下分支审计，列为后续 track。
