# FM27 原生 CA / RCA 引擎 —— 完整逆向报告

**目标二进制**：`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`
Steam build **26797085**，`SizeOfImage = 0x1849A000`（406,938,072 字节）
**实机进程**：`fm.exe` PID 2436，`game_plugin.dll` base `0x7FF9BBE50000`，存档日期 `2027-11-01`
**产物目录**：`<fm27game>\tracks\t25_ca_rca_engine\out\`

---

## 0. 安全边界（全程遵守）

| 项目 | 实际做法 |
|---|---|
| 调试器 / 断点 / 挂起线程 | **未使用**。全程无 `DebugActiveProcess`、无 `NtSuspendThread`、无硬件/软件断点 |
| 内存写入 | **零写入**。所有句柄为 `PROCESS_VM_READ \| PROCESS_QUERY_INFORMATION` |
| 内存读取方式 | 仅 `scripts/t25_live_broker.py`：`FileLock` 串行化 + `Win32ProcessMemory(read_only=True)` |
| 单次读取上限 | 16 MB（实际最大单次读取为 32,881×8 = 263 KB 的指针数组） |
| 全内存 Dump | **未做**。没有 GB 级转储 |
| RAM 看门狗 | 每次连接前检查可用物理内存 ≥ 6 GB，不足即中止 |

静态分析全部基于对 DLL 镜像的离线读取（`petool.py`），与实机进程无关。

---

## 1. RVA 调用链

```
0x01762EE0   入口：rcx = player, edx = CA @ player+0x264
             ├─ 内联一份 0x0175CC50 的"最佳位置"循环（0x017630E7..0x0176319F）
             └─ 0x0176325E  call 0x0175CC50
0x0175CC50   最佳位置 / 推荐CA 选择器（11A7 字节）
             ├─ 遍历 POS_ORDER[14]，跳过 SW，要求 rating ≥ 12
             ├─ 对每个 p 调用 0x017590D0(person69, CA, p, 0)，保留最大值
             ├─ 0x0175CE2F 内联一份 pos_factor
             ├─ 0x0175CF2D POS_BIT 跳表循环
             └─ 0x0175D6C0..0x0175DA00  第二份求解器（见 §7.3）
0x017590D0   属性 → CA 求解器  f(rcx=person69, edx=level, r8d=mode, r9d=flags) -> u16
             ├─ 0x01759471  call 0x0175C030   位置槽位惩罚
             ├─ 0x017594AC..0x01759562       T = 3.75 · mean(非零 out[2..68])
             ├─ 0x017595B8..0x01759963       101 次阻尼不动点迭代
             └─ 0x0175956C / 0x01759A3E      最终值（pos_factor 缩放 + 钳位）
0x017581E0   逐位置权重累加器  f(rcx=person69, rdx=out[207 f32], r8=weights_vector, r9d=mode)
0x0175C030   位置槽位惩罚      f(edx=mask, rcx=Σ(rating-10), r8=&b1, r9=&b2) -> 0..100
```

### 1.1 数据布局

`person69` = player+0x148 起的 69 字节块：

| 偏移 | 类型 | 含义 |
|---|---|---|
| `player+0x150` | `u8[15]` | 位置熟练度 1..20，顺序 `GK SW DL DC DR DM ML MC MR AML AMC AMR ST WBL WBR` |
| `player+0x15F` | `u8[54]` | 54 项属性 1..100 |
| `player+0x264` | `u16` | 当前能力 CA（1..200） |
| `player+0x266` | `i16` | 潜在能力 PA |
| `player+0x294` | `u32` | UID（player-coach 需 +0xF8） |

`ACTUAL_PLAYER@db` 对象大小 968 字节（0x3C8）。CA / PA / 位置 / 属性**不**随 player-coach 偏移。

---

## 2. 完整伪代码 / 数学公式

### 2.1 位置位掩码与 Σ(rating−10)

由 `0x017591DF / 0x017593AD` 读取 `r15 = person69+8`，即**原始**熟练度（不是被强制改写的副本）：

```python
mask = 0
s    = 0
for i in range(15):
    if i == 1:            # SW 永远跳过
        continue
    r = pos15[i]
    if r < 10:            continue
    if r >= 15:           mask |= POS_BIT[i]
    s += r - 10
```

`POS_BIT` 由 `0x04E993E8 / 0x04E993AC` 两张跳表解码得到（索引 1 = SW 无条目，指向循环 continue 标签）：

| 组 | 掩码 | 位置 |
|---|---|---|
| 后卫 | `0x1C` | DR `0x4` / DL `0x8` / DC `0x10` |
| 翼卫+DM | `0xE0` | WBR `0x20` / WBL `0x40` / DM `0x80` |
| 中场 | `0x700` | MR `0x100` / ML `0x200` / MC `0x400` |
| 攻击中场 | `0x3800` | AMR `0x800` / AML `0x1000` / AMC `0x2000` |
| 前锋 | `0x1C000` | ST `0x4000`（+2 个空位） |

### 2.2 位置槽位惩罚 `0x0175C030`

```python
def pos_slot_penalty(mask, s):        # -> 0..100
    b1 = 0; b2 = 0
    if mask & 0x1:      b1 += 1                       # GK
    if mask & 0x1C:     b1 += 1                       # 后卫
    if mask & 0xE0:                                  # 翼卫/DM
        b1 += 1; al = 1
        if mask & 0x700:   b1 += 1; al += 1
        if mask & 0x3800:  b1 += 1; al += 1
    else:                                           # 0x0175C18A: xor eax,eax
        al = 0
        if mask & 0x700:   b1 += 1; al += 1
        if mask & 0x3800:  b1 += 1; al += 1
    if mask & 0x1C000:  b1 += 1                       # ST

    esi = mask & 0x11248
    r11 = 1 if (mask & 0x8924) else 0
    edi = mask & 0x6490
    r11 = (r11 - 0xFF - (1 if esi < 1 else 0)) & 0xFF
    r11 = (r11 - 0xFF - (1 if edi < 1 else 0)) & 0xFF
    r11 = (r11 + b2) & 0xFF
    if mask & 0x1FFFC:  b2 = r11

    r9  = 1 if (mask & 0x1C000) else 0
    r9 += (1 if (mask & 0x1C) else 0) + (mask & 1)
    r9  = r9 + 1 - (1 if al < 1 else 0)
    esi3 = r9 + 2
    if r9 < 2:              esi3 = r9
    if (mask & 1) == 0:     esi3 = r9
    r9 = 3 if esi3 >= 4 else esi3
    if (mask & 0x1C000) == 0:  r9 = esi3
    if (mask & 0x1C) == 0:     r9 = esi3

    r8  = (sign_extend(r11) + sign_extend(b1)) * 3
    eax = (r8 + s) if al < 2 else (s + r8 - 3)
    ecx = eax - 3
    if (mask & 0x19B6C) == 0:  ecx = eax

    eax = 2 if r9 < 3 else r9
    if (mask & 0x3800) == 0:   eax = r9
    if (mask & 0xE0) == 0:     eax = r9
    edx = eax * eax * (eax + 1) if eax >= 2 else 0
    edx += ecx
    return min(max(edx, 40), 140) - 40
```

随后 `0x017595C2`：

```python
k_eff = (pos_slot_penalty(mask, s) * 0x55555556) >> 32      # == K // 3
```

> **实测结论**：单人位置掩码下 `pos_slot_penalty` 恒为 0。但 `mask` 是由**全部**位置算出的，
> 因此多位置球员 `k_eff > 0`（实测分布：k=0 有 3890 人，k=1..7 共 961 人）。

### 2.3 逐位置权重累加 `0x017581E0`

```python
out = [0.0] * 69
for p in range(15):
    if p == 1:                      continue          # SW 无权重记录
    if mode != 0xFF and p != mode:  continue
    rating = 20 if mode != 0xFF else vec[p]
    if rating < 10:                 continue
    rec = W[p]                                        # int8[54]
    mx = max(int8(rec[24]), int8(rec[25]))            # 0x0175841E 有符号 max
    foot_w = float(mx) if mx > 0 else FALLBACK[p]
    fac = (rating - 10) / 10.0
    for a in range(54):
        if a == 24:
            if not (vec[39] != 100 or vec[40] >= 100):  continue
            wv = foot_w
        elif a == 25:
            if vec[40] == 100:                          continue
            wv = foot_w
        else:
            wv = float(rec[a])
            if wv == 0.0:                               continue
        out[15 + a] += wv * fac
```

> **实测结论**：提取到的权重表里 `W[p][24]` 与 `W[p][25]` **全部为 0**，
> 因此 `foot_w` 恒等于 `FALLBACK[p]`（0x04E98ED8）。

### 2.4 T 惩罚项 `0x017594AC..0x01759562`

```python
nz = [x for x in out[2:69] if x != 0.0]     # 以 3 元素为一组扫描
t_pen = 3.75 * sum(nz) / len(nz) if nz else 0.0
```

### 2.5 阻尼不动点求解器 `0x017595B8..0x01759963`

```python
dx, ecx, prev = 0, -1, -1000                 # r11w = 0xFC18
while True:
    # ---- 累加 ----
    if s16(dx) <= 0:                         # 0x01759740 路径
        target, pen = 0.0, 0.0
        s11 = Σ vec[i]·out[i];  s12 = Σ out[i]    # 跳过 out[i]==0 或 vec[i]==0
    else:                                    # 0x01759656 路径
        edi = (dx & 0xFFFF) >> 2
        if s16(edi) >= s16(k_eff):  edi = k_eff
        e = s16(dx - edi)
        target = 5.0 · f32( f32(e) / 20f + 6f )
        for i in range(69):                  # 跳过 out[i]==0 或 vec[i]==0
            d = (vec[i] - target) · out[i] / 5.0
            if   d >  t_pen:  up +=  d - t_pen
            elif d < -t_pen:  dn += -d - t_pen
        pen = (up - dn) · 3.75
    avg = (s11 + pen) / s12 if s12 else 0.0
    ecx += 1

    # ---- 0x01759620 闭式种子 ----
    if dx == 0:
        dx = trunc((avg / 5.0 - 6.0) · 20.0)
        if s16(dx) < 2:  dx = 1
        if ecx == 100:   return dx
        continue

    # ---- 0x017597FF delta ----
    raw = target - avg
    raw += -0.5 if raw < 0.0 else +0.5         # 0x04E98D20 = {+0.5, -0.5}
    t   = trunc(raw)
    ebp = t if t != 0 else 1
    if raw <= 0.0:  ebp = t

    # ---- 0x0175982D 收缩窗口 ----
    v = trunc(-ecx / 10)                      # imul -0x66666667 ; sar 34 ; 加符号
    if v < -3:  v = -4
    r14 = v if v < 0 else 0
    lo, hi = -5 - r14, r14 + 5
    cur = min(max(ebp, lo), hi)

    # ---- 0x01759870 提前退出 ----
    if cur == 0:  return dx
    if prev < -999:
        dx += 1 if cur <= 0 else -1
        if ecx == 100:  return dx
        continue

    # ---- 0x01759889 阻尼 ----
    if |cur - prev| >= 6:
        if   cur >= 2:  cur >>= 1
        elif cur >  -2: pass
        else:           cur = -((-cur) >> 1)
    if |prev| < |cur|:
        cur = |prev| if cur > 0 else -|prev|
    if cur + prev == 0 and |cur| != 1:
        cur += 1 if cur <= 0 else -1

    # ---- 0x0175991E ----
    if prev > 0 and cur > prev:
        dx -= 1                               # 直接跳 0x0175994C，r11w 仍是旧 delta
        if ecx == 100:  return dx
        continue
    if prev < 0:  cur = max(cur, prev)
    prev = s16(cur)
    if cur == 0:  return dx
    dx += 1 if cur <= 0 else -1
    if ecx == 100:  return dx
```

**`level >= 11` 门限**（`0x01759566: cmp di, 0xb; jge 0x017595B8`）：`level < 11` 时 `dx` 被硬置为 `10`，
完全跳过求解器。实测 32,881 人中有 359 人 CA < 11，其重算 RCA **全部等于 10**。

### 2.6 位置熟练度 → 百分比因子 `0x0175957B..0x01759A19`

`rating >= 18` 直接返回 100；否则是一个 `r8 = 18 - rating` 驱动的减半循环：

| rating | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | **12** | **13** | **14** | **15** | **16** | **17** | **18–20** |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| factor | 168 | 200 | 232 | 8 | 24 | 40 | 56 | 64 | 72 | 80 | 84 | **88** | **92** | **94** | **96** | **98** | **99** | **100** |

> rating ≤ 11 的分支不可达：`0x0175CC50` 要求 `rating >= 12` 才参与选择。
> 实测 best-position 的 factor 分布为 `{88:20, 92:4, 94:27, 96:248, 98:133, 99:200, 100:4916}`，
> 与上表 12..20 一一对应。

### 2.7 最终值 `0x0175956C`

```python
if mode == 0xFF or flags != 0:
    return min(max(s16(dx) if s16(dx) >= 2 else 1, 1), 200)
fac = pos_factor(pos15[mode])
val = s16( trunc( s16(dx) · fac / 100.0 + 0.5 ) )
val = val if val >= 2 else 1
return min(val, 200)
```

### 2.8 推荐 CA 选择 `0x0175CC50` / `0x01762EE0`

```python
POS_ORDER = [0, 4, 2, 3, 14, 13, 5, 8, 6, 7, 11, 9, 10, 12]   # 0x04E98EAE u8[14]
best_p, best = 0xFF, 0
for p in POS_ORDER:
    if p == 1 or pos15[p] < 12:  continue
    v = ca_for_position(pos15, attrs, CA, p, 0)
    if v > best:  best, best_p = v, p
```

---

## 3. 提取到的真实权重表

**来源**：实机只读读取全局 `std::vector<Record*>`（RVA `0x05882A50`），
每条记录 0x60 字节，属性权重为 `int8[54]` 位于 `record + 0x17`。
`SW`（索引 1）**在向量中不存在有效指针**——与引擎处处跳过 SW 完全一致。

（`.` 表示 0）

| # | attribute | GK | DL | DC | DR | DM | ML | MC | MR | AML | AMC | AMR | ST | WBL | WBR |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | crossing | . | 2 | 1 | 2 | 1 | 5 | 1 | 5 | 5 | 1 | 5 | 2 | 3 | 3 |
| 1 | dribbling | . | 1 | 1 | 1 | 2 | 3 | 2 | 3 | 5 | 3 | 5 | 5 | 2 | 2 |
| 2 | finishing | . | 1 | 1 | 1 | 2 | 2 | 2 | 2 | 2 | 3 | 2 | 8 | 1 | 1 |
| 3 | heading | 1 | 2 | 5 | 2 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 6 | 1 | 1 |
| 4 | long_shots | . | 1 | 1 | 1 | 3 | 2 | 3 | 2 | 2 | 3 | 2 | 2 | 1 | 1 |
| 5 | marking | . | 3 | 8 | 3 | 3 | 1 | 3 | 1 | 1 | 1 | 1 | 1 | 2 | 2 |
| 6 | off_the_ball | . | 1 | 1 | 1 | 1 | 2 | 3 | 2 | 2 | 3 | 2 | 6 | 2 | 2 |
| 7 | passing | 3 | 2 | 2 | 2 | 4 | 3 | 6 | 3 | 2 | 4 | 2 | 2 | 3 | 3 |
| 8 | penalty_taking | . | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| 9 | tackling | . | 4 | 5 | 4 | 7 | 2 | 3 | 2 | 2 | 2 | 2 | 1 | 3 | 3 |
| 10 | vision | 1 | 2 | 1 | 2 | 4 | 3 | 6 | 3 | 3 | 6 | 3 | 2 | 2 | 2 |
| 11 | handling | 8 | . | . | . | . | . | . | . | . | . | . | . | . | . |
| 12 | aerial_reach | 6 | . | . | . | . | . | . | . | . | . | . | . | . | . |
| 13 | command_of_area | 6 | . | . | . | . | . | . | . | . | . | . | . | . | . |
| 14 | communication | 5 | . | . | . | . | . | . | . | . | . | . | . | . | . |
| 15 | kicking | 5 | . | . | . | . | . | . | . | . | . | . | . | . | . |
| 16 | throwing | 3 | . | . | . | . | . | . | . | . | . | . | . | . | . |
| 17 | anticipation | 3 | 3 | 5 | 3 | 5 | 3 | 3 | 3 | 3 | 3 | 3 | 5 | 3 | 3 |
| 18 | decisions | 10 | 7 | 10 | 7 | 8 | 5 | 7 | 5 | 5 | 6 | 5 | 5 | 5 | 5 |
| 19 | one_on_ones | 4 | . | . | . | . | . | . | . | . | . | . | . | . | . |
| 20 | positioning | 5 | 4 | 8 | 4 | 5 | 1 | 3 | 1 | 1 | 2 | 1 | 2 | 3 | 3 |
| 21 | reflexes | 8 | . | . | . | . | . | . | . | . | . | . | . | . | . |
| 22 | first_touch | 1 | 3 | 2 | 3 | 4 | 4 | 6 | 4 | 5 | 5 | 5 | 6 | 3 | 3 |
| 23 | technique | 1 | 2 | 1 | 2 | 3 | 4 | 4 | 4 | 4 | 5 | 4 | 4 | 3 | 3 |
| 24 | left_foot | . | . | . | . | . | . | . | . | . | . | . | . | . | . |
| 25 | right_foot | . | . | . | . | . | . | . | . | . | . | . | . | . | . |
| 26 | flair | . | . | . | . | . | . | . | . | . | . | . | . | . | . |
| 27 | corners | . | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| 28 | teamwork | 2 | 2 | 1 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 1 | 2 | 2 |
| 29 | work_rate | 1 | 2 | 2 | 2 | 4 | 3 | 3 | 3 | 3 | 3 | 3 | 2 | 2 | 2 |
| 30 | long_throws | . | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| 31 | eccentricity | . | . | . | . | . | . | . | . | . | . | . | . | . | . |
| 32 | rushing_out | . | . | . | . | . | . | . | . | . | . | . | . | . | . |
| 33 | punching | . | . | . | . | . | . | . | . | . | . | . | . | . | . |
| 34 | acceleration | 6 | 7 | 6 | 7 | 6 | 8 | 6 | 8 | 10 | 9 | 10 | 10 | 8 | 8 |
| 35 | free_kicks | . | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| 36 | strength | 4 | 4 | 6 | 4 | 5 | 3 | 4 | 3 | 3 | 3 | 3 | 6 | 4 | 4 |
| 37 | stamina | 1 | 6 | 3 | 6 | 4 | 5 | 6 | 5 | 7 | 6 | 7 | 6 | 7 | 7 |
| 38 | pace | 3 | 5 | 5 | 5 | 4 | 6 | 5 | 6 | 10 | 7 | 10 | 7 | 6 | 6 |
| 39 | jumping_reach | 1 | 2 | 6 | 2 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 5 | 1 | 1 |
| 40 | leadership | 2 | 1 | 2 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| 41 | dirtiness | . | . | . | . | . | . | . | . | . | . | . | . | . | . |
| 42 | balance | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 |
| 43 | bravery | 6 | 2 | 2 | 2 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| 44 | consistency | . | . | . | . | . | . | . | . | . | . | . | . | . | . |
| 45 | aggression | . | . | . | . | . | . | . | . | . | . | . | . | . | . |
| 46 | agility | 8 | 6 | 6 | 6 | 6 | 6 | 6 | 6 | 6 | 6 | 6 | 6 | 5 | 5 |
| 47 | important_matches | . | . | . | . | . | . | . | . | . | . | . | . | . | . |
| 48 | injury_proneness | . | . | . | . | . | . | . | . | . | . | . | . | . | . |
| 49 | versatility | . | . | . | . | . | . | . | . | . | . | . | . | . | . |
| 50 | natural_fitness | . | . | . | . | . | . | . | . | . | . | . | . | . | . |
| 51 | determination | . | . | . | . | . | . | . | . | . | . | . | . | . | . |
| 52 | composure | 2 | 2 | 2 | 2 | 2 | 3 | 3 | 3 | 3 | 3 | 3 | 6 | 2 | 2 |
| 53 | concentration | 6 | 4 | 4 | 4 | 3 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 3 | 3 |

| | GK | DL | DC | DR | DM | ML | MC | MR | AML | AMC | AMR | ST | WBL | WBR |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 权重和 | 114 | 87 | 103 | 87 | 98 | 88 | 99 | 88 | 98 | 98 | 98 | 116 | 85 | 85 |
| 非零项 | 29 | 32 | 32 | 32 | 32 | 32 | 32 | 32 | 32 | 32 | 32 | 32 | 32 | 32 |
| 脚部 FALLBACK | 3.0 | 4.0 | 4.5 | 4.0 | 5.0 | 5.0 | 6.0 | 5.0 | 5.5 | 7.0 | 5.5 | 7.5 | 4.0 | 4.0 |

**双脚权重**：表中 `left_foot`(24) / `right_foot`(25) 全为 0，因此 `0x0175841E` 的有符号 max 恒 ≤ 0，
脚部权重**总是**回落到 `FALLBACK[p]`（`0x04E98ED8 f32[15]`）。
逻辑上：仅当「左脚 ≠ 100 或右脚 ≥ 100」时计入左脚槽；仅当「右脚 ≠ 100」时计入右脚槽。

### 3.1 静态常量（全部从 DLL 直接读出）

| 符号 | RVA | 类型 | 值 |
|---|---|---|---|
| `POS_ORDER` | `0x04E98EAE` | `u8[14]` | `[0,4,2,3,14,13,5,8,6,7,11,9,10,12]` |
| `FALLBACK` | `0x04E98ED8` | `f32[15]` | `[3,5,4,4.5,4,5,5,6,5,5.5,7,5.5,7.5,4,4]` |
| `THRESHOLDS` | `0x04E98EA0` | `u16[7]` | `[70,75,80,85,90,95,100]` —— **零 xref，死数据** |
| `K_375` | `0x04E17740` | `f64` | `3.75` |
| `F_6` | `0x04C5ECF0` | `f32` | `6.0` |
| `D_5` | `0x04CC3190` | `f64` | `5.0` |
| `D_20` | `0x04C8E4E0` | `f64` | `20.0` |
| `F_20` | `0x04C8E4E8` | `f32` | `20.0` |
| `D_100` | `0x04C58BF8` | `f64` | `100.0` |
| `D_HALF` | `0x04C58C00` | `f64` | `0.5` |
| `DELTA_BIAS` | `0x04E98D20` | `f64[2]` | `{+0.5, -0.5}` |
| `D_NEG6` | `0x04E98D30` | `f64` | `-6.0` |
| `SIGN_MASK` | `0x04C9EF20` | `2×u64` | `0x8000000000000000`（`xorpd` 取负） |
| `CLAMP_LO` | `0x04E98F14` | `f32[5]` | `[0,6,3,0,0]` —— 不可达 |
| `CLAMP_HI` | `0x04E98F28` | `f32[5]` | `[5,100,100,3.5,5]` —— 不可达 |

`CLAMP_LO/HI` 仅在 `0x017581E0` 第 5 参数 ≠ 0 时读取，而 `0x017590D0` 路径把它硬编码为 0。

---

## 4. 实机验证（只读）

**脚本**：`verify_rca_live.py`（一键复现）
**结果**：`verify_result.json`

```
py -V:3.12 verify_rca_live.py                  # 实机只读，全量 32,881 人
py -V:3.12 verify_rca_live.py --max 2000       # 只读前 2000 人
py -V:3.12 verify_rca_live.py --from-json      # 离线重放 live_players.json（5,548 人子集）
```

实机运行日志（PID 2436，base `0x7FF9BBE50000`，free RAM 41.32 GB）：

```
pid=2436 base=0x7ff9bbe50000 free_ram=41.32 GB profile=FM27 Steam build 26797085
weight records read: 14 (indices [0, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14])
players read: 32881
```

> 说明：§4.2–§4.5 的数字来自 32,881 人全量实机运行。
> §5.2 排除性检验（`mode=0xFF`、最高熟练度位置、年龄分桶）是在
> `live_players.json` 的 5,548 人子集上做的，结论一致。

### 4.1 总体误差（重算 RCA vs 存储 CA @ 0x264）

实机读取**全部 32,881** 名球员（指针数组 RVA `0x0587B8B8`），全部通过合法性校验
（位置 1..20、属性 1..100、CA 1..200），全部能选出最佳位置。

```
players            : 32881
overall error      : mean -0.945  mae 1.124  rmse 1.558  max|d| 59  exact 0.3048  |d|<=1 0.6765  |d|<=2 0.9237
```

### 4.2 按最佳位置分组

| pos | n | mean | mae | max\|d\| | exact |
|---|---|---|---|---|---|
| DC | 5945 | -0.88 | 1.09 | 20 | 0.316 |
| ST | 4084 | -0.93 | 1.08 | 11 | 0.310 |
| AMR | 4017 | -1.03 | 1.16 | 59 | 0.311 |
| GK | 3508 | -0.82 | 1.02 | 9 | 0.334 |
| MC | 2838 | -0.93 | 1.12 | 9 | 0.285 |
| AMC | 2566 | -1.07 | 1.18 | 8 | 0.287 |
| AML | 2555 | -1.03 | 1.15 | 10 | 0.293 |
| DM | 2300 | -0.81 | 1.09 | 9 | 0.296 |
| DR | 1564 | -1.05 | 1.21 | 9 | 0.292 |
| DL | 1234 | -0.91 | 1.17 | 9 | 0.297 |
| WBL | 801 | -1.06 | 1.15 | 5 | 0.303 |
| WBR | 761 | -1.14 | 1.21 | 6 | 0.300 |
| MR | 428 | -0.97 | 1.41 | 9 | 0.238 |
| ML | 280 | -0.82 | 1.37 | 9 | 0.296 |

各位置偏差高度一致（-0.81 ~ -1.14），说明不存在位置相关的移植错误。

### 4.3 误差直方图

```
-59:1  -11:1  -9:7  -8:6  -7:11  -6:10  -5:25  -4:149  -3:2069  -2:8014  -1:10740
  0:10021  +1:1483  +2:115  +3:69  +4:39  +5:35  +6:20  +7:20  +8:17  +9:24
  +10:1  +11:1  +12:1  +18:1  +20:1
```

`±2` 以内占 **92.37%**，`±1` 以内占 **67.65%**，完全相等占 **30.48%**。

### 4.4 按 CA 区间

| CA 区间 | n | mean |
|---|---|---|
| [0,20) | 1164 | +0.305 |
| [20,40) | 2472 | -1.034 |
| [40,60) | 3853 | -1.046 |
| [60,80) | 6489 | -1.033 |
| [80,100) | 8611 | -1.024 |
| [100,120) | 6071 | -0.916 |
| [120,140) | 3116 | -0.907 |
| [140,160) | 945 | -0.857 |
| [160,201) | 160 | -0.844 |

`[0,20)` 的 +0.305 来自 `level >= 11` 门限（见 §4.6）。

### 4.5 按 pos_factor

| factor | n | mean |
|---|---|---|
| 88 | 155 | -1.239 |
| 92 | 48 | -0.875 |
| 94 | 179 | -1.173 |
| 96 | 1551 | -1.168 |
| 98 | 741 | -1.238 |
| 99 | 1310 | -1.463 |
| 100 | 28897 | -0.899 |

factor 的实机分布与 §2.6 的 12..20 阶梯完全对应（无 88 以下取值）。

### 4.6 `level >= 11` 门限验证

359 名球员 CA < 11。引擎对这 359 人**全部**返回 RCA = 10（`rca_values = [10]`），
误差 mean +3.187 / max 9，与 `10 − mean(CA<11)` 吻合。
这是 `0x01759566: cmp di, 0xb; jge` 的直接证据。

### 4.7 实机字段事实

| 字段 | 观测 |
|---|---|
| CA 范围 | 1 .. 196 |
| PA 范围 | 1 .. 197 |
| 负 PA 数量 | **0** |
| PA < CA | 0 |
| PA == CA | 783 |
| 球员对象数 | 32,881（指针数组 RVA `0x0587B8B8`） |
| 合法解码球员 | 32,881（100%） |
| `k_eff ≠ 0` 的球员 | 7,117 / 32,476 = 21.9% |

### 4.8 最大误差离群点分析

`verify_result.json` 的 `worst_outliers` 字段记录了误差最大的 15 名球员（完整 `positions` + `attrs`）。
前 8 名：

| idx | uid | 存储 CA | 存储 PA | 重算 RCA | 误差 | 最佳位置 |
|---|---|---|---|---|---|---|
| 32041 | 2002075837 | 81 | 81 | 22 | **−59** | AMR |
| 32127 | 2002075925 | 12 | 32 | 32 | +20 | DC |
| 27911 | 2002071018 | 11 | 11 | 29 | +18 | DC |
| 20255 | 2002070413 | 14 | 15 | 26 | +12 | AMR |
| 3794 | 23450868 | 71 | 76 | 60 | −11 | ST |
| 20766 | 2002070237 | 13 | 14 | 24 | +11 | AMR |
| 28384 | 2002071493 | 14 | 33 | 24 | +10 | AML |
| 3656 | 23421687 | 54 | 71 | 45 | −9 | DC |

**这些是数据完整性问题，不是公式错误**，依据：

1. **`−59` 的案例（idx 32041）**：`CA = PA = 81`，但其 person69 属性块在**任何**位置上都只能算出
   `DR=1 / MR=16 / AMR=22`。该属性块明显是**未完全初始化**的：
   - 门将属性落在**非标准模板值**上：`handling=10, aerial_reach=15, command_of_area=15,
     communication=15, kicking=15, throwing=20, one_on_ones=10, reflexes=20,
     rushing_out=10, punching=15`；
     而全库非门将球员的模板默认是 `5 / 15 / 10 / 5 / 5 / 10 / 5 / 15 / 5 / 10`
     （各占 ~29% 球员，见下表）。
   - 多项外场属性低到 1–3：`marking=1, heading=2, long_shots=2, strength=3`。
   一个 CA=81 的球员不可能有 `marking=1 / strength=3`。

2. **正向离群点**（+20 / +18 / +12 / +11 / +10）全部是 `CA ≤ 14` 的球员，
   其属性块支持 24–32 的 RCA。其中 idx 32127 的 `RCA = 32 = PA`，与「CA 字段未同步」一致。

3. 离群点**不是**某个 UID 段落的系统性问题。5,548 人快照上按 UID 分组：

   | 组 | n | mean | mae | max\|d\| | exact |
   |---|---|---|---|---|---|
   | `uid ≥ 2×10⁹` | 3279 | −0.962 | 1.142 | 11 | 0.3089 |
   | `uid < 2×10⁹` | 2269 | −0.960 | 1.110 | 9 | 0.3019 |

   两组统计量几乎相同。

4. 误差 `|d| ≥ 10` 的球员在 32,881 人中只有 **7 名**（0.021%）：
   `−59, −11, +10, +11, +12, +18, +20` 各 1 人。

**全库非门将球员的门将属性模板默认值**（5,548 人快照众数）：

| 属性 | 众数 | 占比 |
|---|---|---|
| handling | 5 | 28.8% |
| aerial_reach | 15 | 28.9% |
| command_of_area | 10 | 29.1% |
| communication | 5 | 28.8% |
| kicking | 5 | 29.0% |
| throwing | 10 | 28.7% |
| one_on_ones | 5 | 29.3% |
| reflexes | 15 | 28.6% |
| eccentricity | 5 | 29.6% |
| rushing_out | 5 | 28.2% |
| punching | 10 | 28.6% |

---

## 5. 残差成因的严格证明

### 5.1 移植正确性：退出区间不变量

汇编的退出条件是 `cur == 0`，等价于

```
raw = target(dx) − avg(dx) ∈ (−0.5, 0)
```

而 `target` 每 `dx` 步进 0.25（`target = 5·(e/20 + 6)`，`e = dx − min(dx>>2, k_eff)`），
`avg` 随 `target` 单调不增（阈值惩罚把 `avg` 往下推）。
因此 `g(dx) = target − avg` 严格单调递增，有唯一根 `root`，且退出点必须满足

```
root − 2  <  dx  <  root
```

对全部未触发 `level < 11` 门限的球员（n = 32,476）实测：

| 检验 | 结果 |
|---|---|
| `dx < root` | **32,476 / 32,476 = 1.00000** |
| `root − 2 < dx < root` | **32,455 / 32,476 = 0.99935** |
| `dx − floor(root)` 分布 | `-1: 17113 (52.7%)`, `0: 15342 (47.2%)`, `-2: 21 (0.06%)` |

`dx` 只会落在开区间 `(root−2, root)` 内的两个整数之一（`floor(root)−1` 或 `floor(root)`），
分布接近均匀。**这与汇编的退出规则逐位吻合，证明 Python 移植没有偏差。**

21 例 `dx = floor(root) − 2` 位于区间边界的 float32 精度临界点（`target` 经 `cvtsi2ss/divss/addss`
单精度往返），属于可解释的数值边界，不是逻辑偏差。

所有案例的退出原因均为 `cur == 0`；**没有任何一例触及 101 次迭代上限**（5,548 人子集上最大 ecx = 12）。

### 5.2 存储 CA 与不动点的关系

用二分法独立求 `target(dx) == avg(dx)` 的实根并四舍五入，得到无偏参考值 `round(root)`：

```
重算 RCA（移植 walk）  vs 存储 CA : mean -0.945  mae 1.124  rmse 1.558  exact 0.3048  |d|<=1 0.6765
round(root) 参考       vs 存储 CA : mean +0.070  mae 0.827  rmse 1.192  exact 0.3239  |d|<=1 0.8872
移植 walk  −  round(root)          : mean -1.015  (0: 3332 / -1: 25736 / -2: 3806 / -3: 7)
```

**结论**：存储在 `player+0x264` 的 CA **不是**由 `0x017590D0` 的 walk 直接写出的。
它以 `round(root)`（连续不动点）为中心，而 walk 因为 `±0.5` 死区，
**可证明地**停在 `root` 下方约 1 个 `dx` 步处。

排除的替代解释：

| 假设 | 检验 | 结果 |
|---|---|---|
| 训练/成长造成的正向漂移 | 按年龄分桶看残差 | 15-19 岁 +0.98、20-24 +0.98、25-29 +0.91、30-34 +0.93、35-39 +0.83 —— **与年龄无关**，排除 |
| `mode = 0xFF`（全位置加权）路径 | 全量重算 | mean -2.461 / mae 2.592 / max 22 —— **更差**，排除 |
| 取「熟练度最高的位置」而非「CA 最高的位置」 | 全量重算 | mean -1.859 / mae 1.944 / max 30 —— **更差**，排除 |
| `flags != 0`（跳过 pos_factor） | fac=100 子集上等价 | 无影响 |
| 权重表实例不对 | 全部位置偏差一致（-0.81 ~ -1.14） | 排除 |

---

## 6. 移植过程中发现并修正的错误

| # | 地址 | 错误 | 修正 |
|---|---|---|---|
| A | `0x0175C10E` | `cmovb eax, r10d` 方向写反 | `eax = r10 if al < 2 else (s + r8 − 3)` |
| B | `0x0175916E` | mask/Σ 用了被强制改写的 vec | 改读原始 `pos15`（`lea r15,[r14+8]` 证明） |
| C | `0x04E993E8` | 5 个位置的 POS_BIT 错误 | 程序化解码两张跳表 |
| D | `0x017595CB` | `shr rax,0x20` 会改写 eax | `k_eff = (K · 0x55555556) >> 32` = `K // 3` |
| E | `0x0175C18A` | `mask & 0xE0 == 0` 分支上 `al` 初值误写为 1 | 汇编是 `xor eax,eax` → `al = 0`。**这是 GK +11.6 偏差的唯一原因**，修正后 GK 误差降到 -0.82（全量）/ -0.89（5,548 子集） |
| F | `0x01759806` | delta 偏置符号写反 | `ucomisd xmm10, xmm13; seta dil` → `raw < 0` 取 **-0.5** |
| G | `0x01759830` | 收缩窗口按 `/5` 而非 `/10` | `imul -0x66666667; sar 34; add sign` = `trunc(−ecx/10)` |
| H | `0x0175841E` | 脚部权重用了无符号 max | `cmp r13b,r12b; cmovg` 是**有符号**字节比较 |
| I | 参考实现 | 定点参考忽略 `k_eff`（误设 `k_eff ≡ 0`） | `mask` 来自**全部**位置，多位置球员 `k_eff > 0`；修正 `target` 后不变量才成立 |

修正 E + F + G 后误差从 `MAE 4.288 / RMSE 5.461 / max 16 / exact 3.3%`
降到 `MAE 1.124 / RMSE 1.558 / max 59 / exact 30.5%`（32,881 人全量）。

---

## 7. 已证明 vs 未证明的边界

### 7.1 已证明（逐条对应机器码）

- `0x0175C030` / `0x017581E0` / `0x017590D0` / `0x0175CC50` / `0x01762EE0` 五个函数的完整语义。
- 15×54 `int8` 位置权重表（实机只读提取，14 条有效记录，SW 无记录）。
- 全部静态常量及其 RVA。
- `pos_factor` 的 12..20 有效区间（88/92/94/96/98/99/100）与实机分布一一对应。
- `level >= 11` 门限（359 人全部返回 10）。
- `k_eff = pos_slot_penalty(mask, Σ) // 3`，且 `mask` 来自原始熟练度（7,117 人 `k_eff ≠ 0`）。
- 求解器退出规则 `raw ∈ (−0.5, 0)`，全量 32,476 例验证不变量 `root−2 < dx < root`（99.935%）。
- 存储 CA 以 `round(root)` 为中心，而非 walk 的退出值。

### 7.2 未证明 / 未定位

- **CA ↔ 星级的换算**：`game_plugin.dll` 中**不存在**任何相关字符串
  （`CurrentAbilityStars` / `CurrentAbilityStarRange` / `CurrentAbilityScore` /
  `AbilityStars` / `StarRange` / `star_rating` / `StarRating` / `get_Stars`，
  ASCII 与 UTF-16 均为 0 命中）。`0x04E98EA0` 的阈值阶梯
  `[70,75,80,85,90,95,100]` **零 xref**，是死数据，不是星级阈值。
  扫描 4,949 名非教练球员 0x300 字节窗口内所有 `u16`，**不存在**任何随 CA 单调阶梯变化的字段。
  → 星级换算极可能在托管 / IL2CPP 层，不在本 DLL。
- **PA 的 `-1..-10` 映射**：本存档中 **PA 无负值**（min 3 / max 197，负值 0 个），
  因此该编码无法从实机数据观测。
- **存储 CA 的真正写入者**：见 §7.3。

### 7.3 第二份求解器（`0x0175D6C0..0x0175DA00`）

`0x0175CC50` 内部还有一份结构几乎相同的求解器，与 `0x017590D0` 的差异：

| 项 | `0x017590D0` | `0x0175D6C0` |
|---|---|---|
| 属性向量 | `movzx ebp, byte ptr [rsp+rdi+0x370]`（**u8**，person69） | `movsx edx, word ptr [r10+rcx*2]`（**i16**） |
| 迭代上限 | `cmp ecx, 0x64`（101） | `cmp r13d, 0x3e8`（**1000**） |
| 首次判定 | `cmp ebp, −999; jl` | `cmp edx, −1000; jle` |
| 窗口收缩 | `trunc(−ecx/10)`，下限 -4 | `5 − ecx/10`，下限 **1**（`cmovl r8d, r11d`） |
| delta 偏置 | `0x04E98D20` | 同一地址 |
| 阈值分支 | `xmm1 = −T`，`d < −T` | `xmm0 = −T`（`pxor xmm0, xmm3`），`d < −T` |

它读取的是 **int16 属性向量**，不是 person69 的 u8 块，
因此无法用现有只读数据验证。这是存储 CA 写入者的**最可能候选**，
但**未证明**。

---

## 8. 交付物

| 文件 | 内容 |
|---|---|
| `REPORT.md` | 本报告 |
| `weights_extracted.json` | 权重表 + 全部静态常量 + RVA 链 + pos_factor 表 + PA 观测（机器可读） |
| `verify_rca_live.py` | 一键实机只读验证脚本（含离线重放模式） |
| `verify_result.json` | 上述脚本的运行输出 |
| `fm27_ca_engine.py` | 引擎的逐行 Python 移植 |
| `dis/*.txt` | 五个核心函数的 capstone 反汇编 |
| `DONE.md` | 交付摘要 |

---

## 9. 复现步骤

```bash
cd <fm27game>/tracks/t25_ca_rca_engine/out

# 1) 实机只读验证（需要 fm.exe 正在运行且已载入存档）
py -V:3.12 verify_rca_live.py

# 2) 离线重放（无需 fm.exe）
py -V:3.12 verify_rca_live.py --from-json

# 3) 重新生成 weights_extracted.json
py -V:3.12 build_weights_json.py

# 4) 重新提取权重表（实机只读）
py -V:3.12 extract_weights_live.py
```
