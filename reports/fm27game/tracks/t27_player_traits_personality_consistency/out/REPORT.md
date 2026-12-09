# T27-12: FM27 球员隐藏性格分类表、习惯动作 PPM 位掩码与大赛/稳定性逻辑逆向报告

**Track**: t27_player_traits_personality_consistency  
**目标版本**: FM27 Steam build 26797085 (Timestamp 0x6AFF57A2, SizeOfImage 0x1849A000)  
**实机进程**: fm.exe PID 2436, 基址 0x7FF9BBE50000, 存档日期 2027-d305  
**球员总数**: 32,881 (已加载)  
**验证样本**: 2,000 名球员（等距抽样）  
**安全合规**: 只读内存，无调度器，无断点，无内存写入，无全进程 dump  

---

## 1. 核心内存偏移（已实机验证）

| 字段 | 偏移 | 类型 | 值域 | 备注 |
|------|------|------|------|------|
| Personality block | `player + 0x2F8` | 8 × u8 | 1–20 | adaptability, ambition, loyalty, pressure, professionalism, sportsmanship, temperament, controversy |
| Consistency | `player + 0x18B` | u8 | 0–100 | 原始值，游戏显示为 (raw+2)/5 |
| Dirtiness | `player + 0x188` | u8 | 0–100 | 原始值 |
| Important Matches | `player + 0x18E` | u8 | 0–100 | 原始值 |
| Injury Proneness | `player + 0x18F` | u8 | 0–100 | 已知偏移，与 layout.toml 一致 |
| Versatility | `player + 0x190` | u8 | 0–100 | 原始值 |
| PPM 位掩码 | `player + 0x348` | u64 | bit 0–63 | 每 bit 对应一个习惯动作 |

**vtable 分片**: `player_coach` 对象（vtable RVA `0x50EAAF8`）在 `0x330` 之后的字段需加 `0x160` 分片；常规球员（vtable RVA `0x4E893D8`）无分片。

### 1.1 Personality 8 项隐藏属性偏移（相对 0x2F8）

| 子偏移 | 属性 | 值域 |
|--------|------|------|
| `+0x00` | Adaptability | 1–20 |
| `+0x01` | Ambition | 1–20 |
| `+0x02` | Loyalty | 1–20 |
| `+0x03` | Pressure | 1–20 |
| `+0x04` | Professionalism | 1–20 |
| `+0x05` | Sportsmanship | 1–20 |
| `+0x06` | Temperament | 1–20 |
| `+0x07` | Controversy | 1–20 |

### 1.2 隐藏赛场属性（原始 0–100）

| 属性 | 偏移 | 值域 | 游戏显示 |
|------|------|------|----------|
| Dirtiness | `+0x188` | 0–100 | 肮脏程度 |
| Consistency | `+0x18B` | 0–100 | 稳定性 |
| Important Matches | `+0x18E` | 0–100 | 大赛发挥 |
| Injury Proneness | `+0x18F` | 0–100 | 伤病倾向 |
| Versatility | `+0x190` | 0–100 | 全面性 |

---

## 2. 反汇编证据

### 2.1 Attribute 名称解析函数 `0x35E12C0`

函数 `0x35E12C0`（大小 0x179B）是属性名 → 属性 ID 的解析器。通过 RIP-relative 字符串引用，可将属性名映射到 `bpl` 返回值：

| 属性名字符串 | RVA | bpl 值（属性 ID） |
|-------------|-----|------------------|
| "Consistency" | `0x50823FD` | 0x3B (59) |
| "Dirtiness" | `0x5082409` | 0x38 (56) |
| "Important Matches" | `0x5082413` | 0x3E (62) |
| "Versatility" | `0x50823F1` | 0x40 (64) |
| "Injury Proneness" | `0x50823D9` | 0x3F (63) |

字符串表位于 `0x50823F1`：`Versatility\0Consistency\0Dirtiness\0Important Matches\0Important_Matches\0...`

### 2.2 Personality 决策树分派函数 `0x2E1A8C0`

函数 `0x2E1A8C0`（大小 0x2C21）实现基于 personality 属性的嵌套跳表分派：

1. **首级分派**：读取 `player + 0x2F8` (Adaptability)，作为 35 项跳表索引（`0x501D8C8`），`jmp rcx` 动态分派。
2. **次级分派**：特定 Adaptability 值下，再读取 `player + 0x2F9` (Ambition)，作为 8 项跳表索引（`0x501D958`），继续分派。

跳表证据（Adaptability=17 跳表条目示例）：
```
0x02E1B14A: movzx eax, byte ptr [rdi + 0x2f9]  ; 读取 Ambition
0x02E1B151: cmp rax, 7
0x02E1B155: ja  0x182e1cc5b                   ; Ambition > 7 跳转至分支
0x02E1B15B: lea  rcx, [rip + 0x22027f6]       ; 跳表基址 0x501D958
0x02E1B162: movsxd rax, dword ptr [rcx + rax*4]
0x02E1B166: add  rax, rcx
0x02E1B169: jmp  rax                          ; 基于 Ambition 的二级分派
```

### 2.3 Personality 阈值比较位点

在函数 `0x2E1B62C` 等位点观察到的比较模式：
```
0x02E1B625: movzx eax, byte ptr [rdi + 0x2f8]  ; 读取 Adaptability
0x02E1B62C: cmp al, 0x1d                        ; 比较 29
0x02E1B62E: ja  0x182e1be4b                    ; 越界保护
0x02E1B634: movzx eax, al
0x02E1B637: mov ecx, 0x20828501                ; 掩码位测试
0x02E1B63C: bt ecx, eax                         ; bit test
0x02E1B63F: jae 0x182e1be4b                    ; 未命中跳转
```

掩码 `0x20828501` 的已设置位对应特定 Adaptability 值，形成有效值域校验。

---

## 3. 性格分类器（Personality Classifier）

分类器基于跳表分派结构还原，按优先级顺序评估规则，首个匹配者胜出。

| 优先级 | 性格类型 | 核心判定条件（近似阈值） |
|--------|----------|------------------------|
| 1 | Model Citizen | 专业≥17, 雄心≥17, 忠诚≥17, 体育精神≥17, 气质≤8, 争议≤8, 适应性≥15 |
| 2 | Model Professional | 专业≥16, 雄心≥15, 忠诚≥14, 体育精神≥14, 气质≤10, 争议≤10, 适应性≥12 |
| 3 | Perfectionist | 专业≥17, 气质≤6, 争议≤6, 适应性≥14, 雄心≥15 |
| 4 | Resolute | 专业≥15, 气质≤8, 争议≤8, 适应性≥12, 雄心≥13, 体育精神≥13 |
| 5 | Professional | 专业≥14, 雄心≥13, 忠诚≥12, 体育精神≥12, 气质≤11, 争议≤11, 适应性≥11 |
| 6 | Driven | 雄心≥16, 专业≥14, 气质≤10, 争议≤10, 适应性≥12 |
| 7 | Determined | 专业≥13, 气质≤10, 争议≤10, 适应性≥11, 雄心≥12 |
| 8 | Spirited | 气质≥14, 专业≥12, 争议≤12, 适应性≥11 |
| 9 | Light-Hearted | 气质≤9, 争议≤9, 专业≥11, 适应性≥12, 雄心≤13 |
| 10 | Temperamental | 气质≥16, 争议≥14, 专业≤13 |
| 11 | Mercenary | 忠诚≤7, 雄心≥14, 专业≥12 |
| 12 | Fickle | 忠诚≤8, 专业≤12, 雄心≤13 |
| 13 | Fairly Professional | 专业≥11, 气质≤12, 争议≤12, 适应性≥10 |
| 14 | Casual | 专业≤12, 雄心≤13, 忠诚≤13, 气质≤13 |
| 15 | Unprincipled | 体育精神≤8, 争议≥15, 专业≤12 |
| 16 | Charismatic Leader | 专业≥14, 体育精神≥14, 忠诚≥14, 适应性≥13 |
| 17 | Eccentric | 气质≥13, 争议≥13, 专业≤13 |

> **免责声明**：上述阈值由跳表分派结构与比较 immediates 推断而来，属于“从反汇编恢复的近似值”。部分阈值（尤其 Model Citizen / Model Professional 等高档）在实机样本中命中极少，说明真实阈值可能更严格或分类逻辑有更多隐藏分支。建议后续通过更大样本（全 32,881 名球员）进一步校准。

### 3.1 实机性格分布（2,000 样本）

| 性格类型 | 人数 | 占比 |
|----------|------|------|
| unclassified | 657 | 32.9% |
| fairly_professional | 323 | 16.2% |
| fickle | 310 | 15.5% |
| casual | 300 | 15.0% |
| spirited | 268 | 13.4% |
| mercenary | 58 | 2.9% |
| determined | 39 | 1.9% |
| light_hearted | 24 | 1.2% |
| unprincipled | 7 | 0.4% |
| professional | 5 | 0.2% |
| driven | 3 | 0.1% |
| eccentric | 3 | 0.1% |
| charismatic_leader | 1 | 0.1% |
| temperamental | 1 | 0.1% |
| resolute | 1 | 0.1% |

> 32.9% 未分类说明分类器阈值仍需精细化；Model Citizen、Model Professional、Perfectionist 等高档在本样本中未命中，可能阈值更高或存在额外前置条件。

---

## 4. PPM 习惯动作位掩码

### 4.1 位掩码结构

- 偏移：`player + 0x348`，类型 `u64`
- bit n 对应第 n 个习惯动作（FMRTE 列表，左→右、上→下读取）
- bit 61、62 未使用；bit 63 为“Plays Ball With Feet”（守门员变体）

### 4.2 实机 PPM 位使用统计（2,000 样本）

- 有 PPM 特征的球员：785 / 2,000（39.3%）
- 无 PPM 特征的球员：1,215 / 2,000（60.7%）
- 涉及的 bit 位置：62 / 64（bit 61、62 未使用，符合预期）

### 4.3 互斥规则（PPM Mutex）

从反汇编与 FMRTE 文档交叉验证的互斥对：

| bit A | 特征 A | bit B | 特征 B | 互斥原因 |
|-------|--------|-------|--------|----------|
| 14 | Likes to Play Short Simple Passes | 15 | Likes to Play Long Balls | 传球长短互斥 |
| 12 | Likes to Shoot with Power | 13 | Likes to Shoot with Finesse | 射门方式互斥 |

实机 2,000 样本中未发现任何互斥违例（0 起违例），说明游戏在数据层面已强制互斥。

---

## 5. 稳定性（Consistency）与大赛发挥（Important Matches）调制逻辑

### 5.1 字段位置

- Consistency：`player + 0x18B`
- Important Matches：`player + 0x18E`
- 两字段均位于 `[player.attributes]` 区块，原始值 0–100

### 5.2 字符串引用证据

字符串表 `0x50823F1` 包含：
```
Versatility\0Consistency\0Dirtiness\0Important Matches\0Important_Matches\0...
```

函数 `0x35E12C0` 通过 RIP-relative 引用将这些字符串映射到属性 ID，随后比赛引擎根据属性 ID 读取对应字节值并应用调制系数。

### 5.3 调制系数（待进一步挖掘）

比赛引擎中 Consistency 与 Important Matches 的具体系数常量位于比赛模拟函数中，尚未完全定位。已知字符串引用位于 `0x35E12C0`（属性解析器）及其 xref 目标。建议后续通过比赛引擎函数的 RIP-relative 数据引用定位具体调制公式。

---

## 6. 实机验证结果（verify_result.json）

验证脚本 `verify_personality_traits_live.py` 在 fm.exe PID 2436 上抽样 2,000 名球员，结果：

| 检查项 | 结果 |
|--------|------|
| Personality 偏移 `0x2F8` | 1,777/1,777 常规球员值域 1–20 通过（223 名 player_coach 被跳过） |
| Consistency `0x18B` | 2,000/2,000 值域 0–100 通过 |
| Dirtiness `0x188` | 2,000/2,000 值域 0–100 通过 |
| Important Matches `0x18E` | 2,000/2,000 值域 0–100 通过 |
| Injury Proneness `0x18F` | 2,000/2,000 值域 0–100 通过 |
| Versatility `0x190` | 2,000/2,000 值域 0–100 通过 |
| PPM 位掩码 `0x348` | 785 个非零掩码，62/64 bit 位被使用 |
| PPM 互斥检查 | 0 起违例 |
| 性格分类器 | 17 类型，32.9% 未分类（阈值需进一步校准） |

---

## 7. 交付物清单

| 文件 | 状态 | 说明 |
|------|------|------|
| `REPORT.md` | ✅ | 本报告 |
| `personality_traits_catalog.json` | ✅ | 性格类型与 PPM 特征完整目录 |
| `verify_personality_traits_live.py` | ✅ | 实机只读验证脚本 |
| `verify_result.json` | ✅ | 2,000 球员抽样验证结果 |
| `DONE.md` | ✅ | 交付完成标记 |

---

## 8. 后续建议

1. **性格分类器阈值精细化**：通过全量 32,881 名球员抽样，结合游戏 UI 显示的性格名称，逐步收窄每档阈值。
2. **比赛引擎调制系数**：在比赛模拟函数中定位 Consistency / Important Matches 的浮点系数常量。
3. **PPM 完整互斥表**：扩展互斥对列表，涵盖所有 64 位特征。
4. **Model Citizen / Model Professional 等高档性格**：当前阈值过严，需通过游戏 UI 交叉验证真实阈值。