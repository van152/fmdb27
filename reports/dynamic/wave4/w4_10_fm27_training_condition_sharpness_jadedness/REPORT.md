# W4-10｜FM27 训练课表权重、9 字节训练累加器 (`+0x1F4..+0x1FC`)、体能/锐度/疲惫与伤病概率全解析

> 目标版本：FM27 Steam build `26797085`，`bin/game_plugin.dll`，406,938,072 B，ImageBase `0x180000000`，`.xtext` VA `0x1000..0x4C36000`（raw `0x400..`）。
> 数据源：`captures/wave1/live_snapshot`、`captures/wave2_dynamic/clean_snap_t0|t1|t30`、`captures/wave4_fm27/snap_t0|snap_t_hook10|snap_t_d243`，共 **7 个快照 / 92,717 名 shift0 实机球员 / 834,453 个累加器字节样本**。
> 证据分级：`[L4-真机动态实锤]` / `[L3-静态反汇编确认]` / `[已证伪旧结论]` / `[待进一步动态验证]`。所有未闭环路径在 `reimpl_training_medical_engine.py` 中以 `NotImplementedError` fail-closed。

---

## 0. 结论速览

| # | 结论 | 证据 |
|---|---|---|
| 1 | `player+0x1F4..+0x1FC` 确为 **9×int8 训练类别累加器**，钳位 `[-100, 50]`；834,453 个实机字节样本 **0 个越界**，`-100` 与 `50` 两端点均被真实占用 | [L4] + [已证伪旧结论] |
| 2 | 9 类映射（继承 T25 布局名并由实机门控验证）：`cat0_physical / cat1_goalkeeping / cat2_def_tactical / cat3_def_technical / cat4_poss_tactical / cat5_poss_technical / cat6_att_tactical / cat7_att_technical / cat8_set_pieces`；**cat1 仅被 GK 激活**：`pos0<14` 的 83,530 人中 0 人 cat1 活动，`pos0>=20` 的 9,187 人中 8,221 人活动（89.49%） | [L4] |
| 3 | `0x16DB2A0` = 训练核心求解器：读 `+0x25A` jadedness、逐类别调用 `0x170BA00` 目标解算器、`cap=0x32(50)`，把 9 字节增量写回 `+0x1F4..+0x1FC`（`0x16DC3D9`/`0x16DC3E3`）；日更入口 `0x2F1F1A0` 在 `0x2F1F3A3` 直接 `call 0x16DB2A0` | [L3] |
| 4 | jadedness 乘数精确式 `f = 1.4 - 0.0016 × min(j,500)`，**仅当 `j >= 0xFB(251)` 时启用**；`j=500` 时降到 `0.6`（训练收益 -40%）。注：比较指令 `3d fb 00 00 00` 是无符号 imm32 **251**，不是旧解读的 `-5` | [L3] |
| 5 | 星级归一化 `stars(x)=clamp(floor(x/5+0.4),2,20)`（`imul 0x6667; add 0xCCCE; sar 0x11; clamp[2,20]`）；医疗队医分 `clamp(((4*stars(physio@+0x30)+stars(people@+0x2E))*ca_half(CA@+0xDA))/100, 2, 70)` | [L3] |
| 6 | Condition block：`i16 sharpness@+0x258` / `i16 jadedness@+0x25A` / `u16 condition@+0x25C`，均为 `/100` 显示刻度（实测 sharpness 3500..10000、jadedness -500..577、condition 1..10000） | [L3]+[L4] |
| 7 | 伤病链只闭合到“局部医疗因子 + PCG RNG + 时间 helper”；**新伤触发概率、复发、设施/负荷系数与货币 ROI 未闭合**，按铁律 fail-closed | [待进一步动态验证] |
| 8 | 教练星级 DDM（纪律/决心/激励）专项权重、负载惩罚、设施与训练强度乘数**未取得完整机器码闭环**；仅确认共享 `stars()` 归一化与一个 `score∈[21,30] → penalty -75 / 否则 -50` 的阈值分支（`0x16DB952..0x16DB964`） | [待进一步动态验证] |

---

## 1. 数据口径与验证方法

### 1.1 快照清单（shift0 球员数）

| 快照 | 日期 | shift0 球员 | 备注 |
|---|---|---:|---|
| `wave1/live_snapshot` | 2026-d099 | 12,769 | 12,815 语料中的 shift0 集 |
| `wave2_dynamic/clean_snap_t0` | 2026-d210 | 13,324 | 8d/46d 双腿起点 |
| `wave2_dynamic/clean_snap_t1` | 2026-d218 | 13,324 | +8d |
| `wave2_dynamic/clean_snap_t30` | 2026-d256 | 13,328 | +46d |
| `wave4_fm27/snap_t0` | 2026-d210 | 13,324 | 同档长周期起点 |
| `wave4_fm27/snap_t_hook10` | 2026-d226 | 13,324 | +16d |
| `wave4_fm27/snap_t_d243` | 2026-d243 | 13,324 | +33d |

匹配键为球员对象 `ptr`（`players_sample.json` 的 `ptr`/`bin_offset`），`shift!=0` 的镜像记录剔除；`PLAYER_LEN=0x3C8` 覆盖全部目标字段。所有统计由 `verify_w4_10.py` 从原始 `.bin` 重算，不信任生产 JSON 的截断样本。

### 1.2 静态扫描方法

用 `pefile` 读取 `.xtext/.text` 原始字节，对每个目标位移 `d∈{0x1F3..0x1FC,0x258,0x25A,0x25C}` 搜索小端 4 字节 `struct.pack('<I',d)`，在命中点前后 12 字节窗口内用 `capstone` 反汇编，只保留 **内存操作数 `disp==d` 且基址寄存器非 rsp/rip** 的指令（排除栈帧与 `adc/sbb` 未对齐伪影）；再用 `.pdata` 异常表（144,876 个函数区间）把指令聚类到函数，按“单函数触及的不同累加器位移数”排序。结果落盘 `accumulator_funcs.json`。

---

## 2. `player+0x1F4..+0x1FC` 完整解码

### 2.1 类别映射与钳位（L4）

| 偏移 | 类别名 | i8 范围 | `=-100` 人数(w2_t0) | `=50` 人数(w2_t0) | 8d 变化人数 | 语义 |
|---|---|---|---:|---:|---:|---|
| `+0x1F4` | cat0_physical | [-100,50] | 2,056 | 455 | 4,279 | 体能 |
| `+0x1F5` | **cat1_goalkeeping** | [-100,50] | 12,129 | 130 | 349 | **门将专属**，外场恒 `-100` |
| `+0x1F6` | cat2_def_tactical | [-100,50] | 3,178 | 453 | 3,885 | 防守战术 |
| `+0x1F7` | cat3_def_technical | [-100,50] | 3,199 | 456 | 3,893 | 防守技术 |
| `+0x1F8` | cat4_poss_tactical | [-100,50] | 3,149 | 809 | 3,738 | 控球战术 |
| `+0x1F9` | cat5_poss_technical | [-100,50] | 3,153 | 772 | 3,742 | 控球技术 |
| `+0x1FA` | cat6_att_tactical | [-100,50] | 3,166 | 582 | 3,796 | 进攻战术 |
| `+0x1FB` | cat7_att_technical | [-100,50] | 3,209 | 353 | 3,894 | 进攻技术 |
| `+0x1FC` | cat8_set_pieces | [-100,50] | 3,271 | 2 | 3,993 | 定位球 |

全 7 快照合计 **834,453 字节样本，min=-100、max=50、越界 0**。`-100` 是“该类别未训练”哨兵，`50` 是硬上限；两端点高度吸收（8d/16d 双快照合计：`+50→+50` 6,355/8,024 = 79.2%，`-100→-100` 72,464/73,020 = 99.2%）。

**GK 门控铁证（L4）**：`pos0 = u8@+0x150`（GK 熟练度）。
- `pos0 < 14` 共 83,530 人（跨 7 快照），cat1 活动数 **0**；
- `pos0 >= 20` 共 9,187 人，cat1 活动 8,221 人（89.49%），余者即 W2-D1 已记录的“未训练 GK”。
即 **byte1 只有在球员具备门将能力时才可能被激活**，外场球员恒写 `-100`；这正是旧结论把四字节并排增量误读成 `0x06060006` 身价跳变的原因。

### 2.2 周增量量化（L4）

8 天 clean leg（13,324 人）逐字节增量众数全为 `0`，但非零增量集中在 `+5/+6` 及其倍数：典型 9 字节向量为

```
(6,0,5,5,6,6,6,6,5)  ×128 人     (6,0,6,6,6,6,6,5,5) ×103 人
(-7,0,-7,-7,-7,-7,-7,-7,-7) ×82人  (5,0,4,4,5,5,5,5,4) ×69 人
```

cat1 的 8d 变化仅 349 人（2.62%），其余 8 类各 3,7xx–4,0xx 人（28–30%），差一个数量级。`0x06060006` 纯属 4 个 i8 并排的算术伪影——已在 W2-D1 与本波双重证伪。**每类别精确的目标值/步长仍取决于教练与设施上下文，属 `[待进一步动态验证]`，本波不编码为公式。**

### 2.3 静态读写链（L3）

| RVA | 指令（原始字节） | 作用 |
|---|---|---|
| `0x16DB2A0` | `push rbp…sub rsp,0x318` | 训练核心函数入口（18,179 B） |
| `0x16DB785` | `ff 90 58 02 00 00` `call qword [rax+0x258]` | 训练管理器虚调用 |
| `0x16DB78B` | `41 0f bf 87 5a 02 00 00` `movsx eax,word [r15+0x25A]` | 读 jadedness |
| `0x16DB793` | `3d fb 00 00 00` `cmp eax,0xFB` | 阈值 251 |
| `0x16DB79D` | `81 f9 f4 01 00 00` `cmp ecx,0x1F4` | 上限 500 |
| `0x16DB7AE` | `05 06 ff ff ff` `add eax,-250` | 乘数分子 |
| `0x16DB7B7` | `f3 0f 5e 35 65 65 77 03` `divss xmm6,[0x4E51D24]` | `÷ -250.0f` |
| `0x16DB7BF` | `f3 0f 59 35 c1 ea 6f 03` `mulss xmm6,[0x4DDA288]` | `× 0.4f` |
| `0x16DB7C7` | `f3 0f 58 35 a5 d2 57 03` | `+ 1.0f` |
| `0x16DB7CF` | `49 8d b7 f4 01 00 00` `lea rsi,[r15+0x1F4]` | 累加器基址 |
| `0x16DB884` | `41 b1 32` `mov r9b,0x32` | cap = 50 |
| `0x16DB889` | `43 2a 84 37 f4 01 00 00` `sub al,[r15+r14+0x1F4]` | 逐类别增量 |
| `0x16DB891` | `42 88 84 35 c0 01 00 00` `mov [rbp+r14+0x1C0],al` | 栈上 9B 增量数组 |
| `0x16DC3D9` | `88 41 08` `mov [rcx+8],al` | 写 cat8 |
| `0x16DC3E3` | `48 89 01` `mov [rcx],rax` | 写 cat0..cat7（8B 一次） |
| `0x170BA00` | — | 类别目标解算器；`test cl,cl; je → mov al,0x9C`（-100 哨兵），12 路跳转表 `0x4E91F60`，逐类读取玩家属性 `+0x161..+0x194` |
| `0x2F1F3A3` | `e8 f8 be 7b fe` `call 0x16DB2A0` | 日更入口直调训练核心 |

`0x170BA00` 中的关键乘数常量（均由 RIP 相对引用读出）：`100.0f@0x4C58A78`、`0.5f@0x4C609A4`、`0.6f@0x4CBDC80`、`0.7f@0x4C609AC`、`1.3f@0x4C9CD54`、`25.0f@0x4DDA234`、`5.0f@0x4C5ECEC`、`-5.0f@0x4E18F78`、`0.05f@0x4C5BFDC`、`-0.05f@0x4CBDC94`、`-0.1f@0x4E1DF74`。`clamp`/饱和点 `0x9C(-100)` 与 `0x32(50)` 在调用链两端出现。

### 2.4 与属性涨跌 / CA 分配的衔接（部分闭合）

- `[L4]`（继承 W2-D1 全量重算）46 天 CA 变化 4,763 人（`-1:1505, -2:720, +1:783, +2:482`，极值 `-8..+17`）；PA 46 天 **0 人变化**；属性层面仅 `versatility(+0x190)`、`consistency(+0x18B)` 净正，pace/stamina/agility 等净负。
- `[L4]` 内存扰动因果（n=2/组）：把 CA 改到 >PA，8d 保留、46d 被钳回 `CA=PA`；把双足改满 100，每周结算把其余属性均匀下调 `-3/-4`（合计 -89/-120）以“偿还双足 CA 成本”，CA 不变。说明累加器驱动的结算是在 **CA 预算守恒** 下再分配，而非凭空涨点。
- `[待进一步动态验证]` “每个类别的累加值 → 具体哪几项属性 +几点”的逐属性映射没有动态断点证据，本波不编造。

---

## 3. 教练星级与训练效率（部分闭合）

### 3.1 已确认的共享星级归一化（L3）

在 `0x2F37019..0x2F37054`（医疗）与 `0x16DB91D..0x16DB941`（训练）两处独立出现同一段机器码：

```
imul  reg, src, 0x6667      ; 67 66 00 00 形式
add   reg, 0xCCCE           ; ce cc 00 00
shr   tmp, 0x1f             ; 符号修正
sar   reg, 0x11
cmp   reg, 2 ; cmovl 1
cmp   reg, 20 ; cmovge 20
```

代数：`0x6667 / 2^17 ≈ 0.1999969 ≈ 1/5`，`0xCCCE / 2^17 ≈ 0.4`，故

```
stars(x) = clamp( floor(x/5 + 0.4), 2, 20 )
```

注意 `x` 是 **signed i8**：`raw_to_stars(200)` 先经 `s8` 变成 `-56`，结果为 2；验证脚本全部测试向量均落在 i8 域。10/10 向量通过。

### 3.2 训练效率中的阈值分支（L3）

`0x16DB8BF..0x16DB964` 每类别重复一次：

```
cmp   byte [r15+0x278], 0        ; 符号标志
movzx ecx, byte [r15+0x17C]      ; attr@+0x17C (= attrs54[29])
... stars(ecx) ...
movsx r8d, dl                    ; 经字段表 [r15+idx+0x54] 取到的属性
add   ecx, r8d
cmp   ecx, 0x1E                  ; 30
jg    -> r8b = 0xCE (-50)
cmp   ecx, 0x15                  ; 21
cmovge r8d, 0xB5 (-75)
```

即综合分落入 `[21,30]` 时向类别解算器传入 `-75`，否则 `-50`；该值作为惩罚/负载参数进入 `0x170BA00`（栈参数 `[rsp+0x20]`，来自 `r8b`）。此外 `[rsp+0x28]` 传入 §2.3 的 jadedness 乘数 `[rsp+0x30]` 传入球员、`[rsp+0x38]=1` 为标志。

### 3.3 未闭合项（fail-closed）

`full_coach_star(category, staff, facilities)` 显式抛 `NotImplementedError`：
- DDM（纪律 Discipline + 决心 Determination + 激励 Motivation）三项在教练对象上的**确切偏移**未取得可复核的机器码证据；
- 专项属性权重表、负载惩罚曲线、设施与训练强度乘数只确认了上述 `-50/-75` 阈值片段，不足以还原完整公式。

W2-D1 的邻位旁证：`i8@+0x1F3 club_intensity∈{-2,-1,0,1,2}`，但 cat0 增量与该强度无单调关系（`-2` 组均值 +2.98 / 55%，`-1` 组 +1.48 / 14%），故**禁止**把训练强度直接外推成线性乘数。

---

## 4. Condition / Sharpness / Fatigue / Jadedness 与伤病链

### 4.1 字段位置与刻度（L3+L4）

| 字段 | 偏移 | 宽度 | 实测范围（全快照） | 显示刻度 |
|---|---|---|---|---|
| Match Sharpness | `+0x258` | i16 | 3500 .. 10000 | /100（如 8050 = 80.50） |
| Jadedness | `+0x25A` | i16 | -500 .. 577 | /100（众数 0 占 7,651/13,324） |
| Condition | `+0x25C` | u16 | 1 .. 10000 | /100（10000 = 满） |
| club_intensity | `+0x1F3` | i8 | -2..2 | 训练强度档 |
| load_count | `+0x1FE` | u8 | 0..12 | 周负载计数（W2-D1） |
| injury_proneness | `+0x18F` | u8 | 众数 40/25/35 | attrs54[48] |
| natural_fitness | `+0x191` | u8 | 众数 60/65/70 | attrs54[50] |
| determination | `+0x192` | u8 | 众数 60/65/55 | attrs54[51] |

`condition` 与 `sharpness` 的 10000 上限与 `W2-D1` 的 `+300` 周增量众数一致（即 +3.00），但并非所有值都是 100 的整数倍（sharpness 仅 5,016/13,324 整百），说明内部刻度细于 1%。

### 4.2 jadedness → 训练效率（L3，已精确复现）

```
if raw_jadedness < 251:   multiplier = 1.0   (分支不进入)
else:
    jc = min(raw_jadedness, 500)
    multiplier = 1.0 + (jc - 250) / (-250) * 0.4
               = 1.4 - 0.0016 * jc
```

`j=251 → 0.9984`，`j=300 → 0.92`，`j=400 → 0.76`，`j=500 → 0.6`；`j>=500` 饱和。该乘数直接乘进类别训练目标（`0x16DB871 movss [rsp+0x28],xmm6`），这是 **jadedness 抑制训练收益** 的机器级闭环。注意 `-500` 是常见哨兵（1,447/13,324），此时乘数分支不进入。

### 4.3 每日恢复 / 比赛消耗曲线（未闭合）

`[L3]` 日更入口 `0x2F1F1A0` 调用训练核心 `0x16DB2A0`（`0x2F1F3A3`），并在 `0x2F1F4EE`、`0x2F3712D` 使用 PCG 乘数 `movabs 0x5851F42D4C957F2D`（与 W3-A5 的 PCG 结论一致）。但“condition 每日 +X / 比赛消耗 -Y”的具体曲线未在本次反汇编中定位到可复核的成对指令；`daily_condition_tick()` 因此 fail-closed。**Natural Fitness 的系数、Injury Proneness 的概率权重不编造。**

### 4.4 医疗队医分与恢复上下文（L3，衔接 W1-08）

`0x2F36F40` 的实际机器码（已逐条核对）：

```
0x2F37007  movzx edx, word [r14+0xDA]        ; staff CA
0x2F3700F  mov   r8d, edx; shr r8d,0xf; add r8d,edx   ; 符号修正
0x2F37019  movsx edx, byte [r14+0x30]         ; physio
0x2F3701E  imul  r9d, edx, 0x6667; add 0xCCCE; sar 0x11; clamp[2,20]
0x2F37056  movsx r11d,byte [r14+0x2E]         ; people management
0x2F3705B  ... 同样的 stars() ... clamp[2,20]
0x2F3708C  lea   r9d,[r11 + r9*4]             ; 4*stars(physio)+stars(people)
0x2F37090  sar   r8d,1                        ; ca_half = signed(CA)/2
0x2F37097  imul  r9d, r8d
0x2F3709E  imul  r8, r8, 0x51EB851F; sar 0x25  ; /100
0x2F370B3  cmp r8d,2 ; cmovl ->2 ; cmp r8d,0x46(70) ; 上限 70
0x2F370C8  mov r8b,0x64; sub r8b,dl            ; 100 - score (float)
```

即

```
physio_score = clamp( trunc(((4*stars(physio) + stars(people_mgmt)) * ca_half(CA)) / 100), 2, 70 )
local_component = 100 - physio_score
ca_half(CA) = s16((u16_CA + (u16_CA >> 15)) >> 1)
```

局部恢复上下文继承 W1-08：`((100-CA_scaled)/100)*0.15 + 0.9`（`0.15f@0x4C5ED60`、`0.9f@0x4DFD068`）。函数后半段按伤病类型跳分支，读取球员 `+0x18F`(injury proneness)、`+0x191`(natural fitness) 的 stars，并用 PCG 输出做持续时间抽样（如 `imul rdx,r8,0x46; shr 0x10; and 0x7F0000; add 0x1E0000` 形成 `[30,70)` 型区间）。**这些是局部组件，不能外推成“队医降低伤病率 X%”或完整康复天数**；W1-08 已证伪此类外推。

桥接结论：医疗池 head `PLAYER_AND_MATCH_INJURY.used=129`、`PLAYER_INJURY.used=130`（`captures/wave1/injuries_pool_live.json`），但 `players_sample.json` 无可证实的伤病指针字段，`status_ptr` 不得未经语义验证当作 injury pointer；故无法给出“球员伤病关联率”或“20 vs 10 队医疗效 ROI”。

---

## 5. 旧结论纠偏表

| 旧结论 | 本波裁决 | 证据 |
|---|---|---|
| `player+0x1F4` 是 `int32` 市场身价（R²=0.20、MAE 474 万、大量负值） | **证伪**：实为 9×i8 训练累加器；`i32@+0x1F4` 负值 52,587/92,717 是字节并排伪影；真身价 `i32@+0x234`（7,613 个 300M/-1 哨兵，max 300,000,000） | [已证伪旧结论]+[L4] |
| `0x06060006` = 身价周跳变 | **证伪**：4 个 i8 同增 `+6/+5` 的整数并排；`(6,0,6,6)` 中 cat1 恒 0 | [已证伪旧结论]+[L4] |
| jadedness 比较阈值 `0xFB = -5` | **纠正**：`3d fb 00 00 00` 是 `cmp eax, imm32`，即 **251**，不是 -5 | [L3] |
| `stars()` 是 `x/20` | **纠正**：`0x6667/2^17≈1/5`，实际是 `floor(x/5+0.4)` 钳 `[2,20]` | [L3] |
| 医疗选择器排序分数 = 队医降低伤病率 | **证伪**：只是局部候选排序；无 outcome-label，不许报 MAE/ROI | [已证伪旧结论]（继承 W1-08） |
| 伤病池 used 数 = 球员伤病人数 | **证伪**：池槽计数不等于关联球员数 | [已证伪旧结论]（继承 W1-08） |

---

## 6. 交付、复现与验收

### 6.1 文件（全部位于本任务独立输出目录）

| 文件 | 说明 |
|---|---|
| `reimpl_training_medical_engine.py` | 机器码级重实现：`decode_player`/`raw_to_stars`/`physio_score`/`jadedness_training_multiplier` 等；未闭合函数显式 `NotImplementedError` |
| `verify_w4_10.py` | 13 项断言，从 7 个快照原始 bin 全量重算并写出 `verification.json` |
| `verification.json` | 真实跑出：`all_pass=true`，13/13，92,717 球员、834,453 字节样本 |
| `snapshot_stats.json` / `accumulator_dynamics.json` | 分布与跨快照动态统计中间产物 |
| `scan_accumulator.py` / `accumulator_funcs.json` / `f_16db2a0.asm` / `f_170ba00.asm` / `f_medical.asm` | 静态反汇编扫描器与证据留存 |

### 6.2 复现命令

```
cd <fm-dynamic>\wave4\w4_10_fm27_training_condition_sharpness_jadedness
python verify_w4_10.py
```

实测输出：`all_pass=True  13/13 checks passed`，exit 0。

### 6.3 未闭环清单（铁律）

1. `[待进一步动态验证]` 教练 DDM 权重、负载惩罚曲线、设施/训练强度完整乘数；
2. `[待进一步动态验证]` 9 类累加值 → 具体属性点/CA 分配的逐项结算表；
3. `[待进一步动态验证]` condition/sharpness 每日恢复与比赛消耗曲线、Natural Fitness / Injury Proneness 概率系数；
4. `[待进一步动态验证]` 新伤 RNG 触发、严重度/类型映射、复发、康复天数与货币 ROI；
5. `[待进一步动态验证]` `+0x1FE` 负载计数如何进入训练强度、队医 roster 反事实。

以上路径在重实现中**不提供伪造数值**，待授权实机只读断点（日更 `0x2F1F1A0`、医疗 `0x2F36F40`、类别解算 `0x170BA00`）取得参数寄存器与返回上下文后方可闭合。
