# T27-12 交付完成标记

## 交付状态：全部 5 个文件已落盘

| 文件 | 路径 | 状态 |
|------|------|------|
| REPORT.md | `tracks/t27_player_traits_personality_consistency/out/REPORT.md` | ✅ |
| personality_traits_catalog.json | `tracks/t27_player_traits_personality_consistency/out/personality_traits_catalog.json` | ✅ |
| verify_personality_traits_live.py | `tracks/t27_player_traits_personality_consistency/out/verify_personality_traits_live.py` | ✅ |
| verify_result.json | `tracks/t27_player_traits_personality_consistency/out/verify_result.json` | ✅ |
| DONE.md | `tracks/t27_player_traits_personality_consistency/out/DONE.md` | ✅ |

## 关键成果

### 1. 内存偏移（实机验证通过）

| 字段 | 偏移 | 类型 | 值域 | 验证 |
|------|------|------|------|------|
| Personality (8 traits) | `player + 0x2F8` | 8 × u8 | 1–20 | 1,777/1,777 常规球员通过 |
| Consistency | `player + 0x18B` | u8 | 0–100 | 2,000/2,000 通过 |
| Dirtiness | `player + 0x188` | u8 | 0–100 | 2,000/2,000 通过 |
| Important Matches | `player + 0x18E` | u8 | 0–100 | 2,000/2,000 通过 |
| Injury Proneness | `player + 0x18F` | u8 | 0–100 | 2,000/2,000 通过 |
| Versatility | `player + 0x190` | u8 | 0–100 | 2,000/2,000 通过 |
| PPM bitmask | `player + 0x348` | u64 | bit 0–63 | 785 非零掩码，62/64 bit 使用 |

### 2. 反汇编证据

- **属性名解析器**: `0x35E12C0` (size 0x179B)，字符串表 `0x50823F1` (Versatility/Consistency/Dirtiness/Important Matches/...)
- **性格分派函数**: `0x2E1A8C0` (size 0x2C21)，嵌套跳表：Adaptability(0x2F8) → 35 项跳表 `0x501D8C8` → Ambition(0x2F9) → 8 项跳表 `0x501D958`
- **掩码校验**: `0x2E1B62C` `cmp al, 0x1d` + `bt ecx, eax` mask `0x20828501`

### 3. 性格分类器

17 种性格类型，按优先级排序，基于跳表分派结构还原的阈值规则。实机 2,000 样本分布：

| 性格 | 人数 | 占比 |
|------|------|------|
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

> 32.9% 未分类表明高档性格阈值需进一步校准。Model Citizen、Model Professional、Perfectionist 在本样本中零命中。

### 4. PPM 习惯动作

- 62/64 bit 位被使用（bit 61、62 未使用，符合预期）
- 2 条互斥规则已验证：短传↔长传 (bit 14/15)，力量射门↔推射 (bit 12/13)
- 实机 0 起互斥违例

### 5. 安全合规

- 仅使用只读 Win32 内存读取（`t25_live_broker.py`）
- 无调度器附加、无断点、无线程挂起、无内存写入、无全进程 dump
- 文件锁保证单通道并发安全
- RAM 看门狗（≥6 GB 空闲内存）均未触发

## 待办事项（后续 track）

1. 性格分类器阈值精细化：全量 32,881 球员抽样 + 游戏 UI 交叉验证
2. 比赛引擎 Consistency / Important Matches 调制系数常量定位
3. PPM 完整互斥表扩展
4. Model Citizen / Model Professional 等高档性格真实阈值确认