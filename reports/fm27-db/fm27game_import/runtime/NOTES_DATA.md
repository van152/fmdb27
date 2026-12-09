# FM27 数据层解密状态（实测，2026-12-02 17:50）

## 一句话结论

**容器层和格式层已经全解；记录语义层只解了一小部分。** 卡点不在解密，在"字段语义"。
而这个卡点**不需要地址、不需要调试器**——明文已经在手上。

## 分层实测状态

| 层 | 状态 | 实测证据 |
|---|---|---|
| 压缩/容器（zstd、FMF v8、TADC、SUMMARY） | ✅ 100% | 13 个 `.dat` 全部解压；`people_db.dat` 76,492,617 → **445,113,621 B**（0.8 s）；908 个 FMF 成员逐项 roundtrip |
| 归档（`.fmf`） | ✅ 已解 7 个 | 原有 5 个（editor/simatchshared/leaderboards/profanity/store）+ 本轮新增 **training.fmf / constants.fmf** |
| 序列化（JSB / XML / DBC / BTA / LTC / PKM / SIANIM） | ✅ ~90% | `jsb_codec` / `afe_codec` / `tac_codec` 等自检通过 |
| **数据库记录语义（字段偏移、属性块顺序、CA/PA 位置、权重）** | ⚠️ **~20%** | 能解压、能定位球员名、能看到 1–20 属性序列；**字段边界与语义未定** |
| 引擎逻辑（成长公式、CA 公式） | ❌ 0% | `game_plugin.dll` 仅 282 个导出，全是 `i_game_plugin_*` 插件接口；内部实现在 `.ecode`（0x11EF56EC ≈ 300 MB），**无 PDB**（`.debug$P` 全零填充，本地无 `game_plugin.pdb`） |

## 本轮新拿到的实证

### 1. IL2CPP 符号是现成的（此前被忽略）

- `fm_Data/il2cpp_data/il2cpp.usym` = 87,607,881 B，**3,616,385 条记录**，每条 24 B：
  `address(u64 RVA) | method_index(u32) | file_offset(u32) | line(u32) | parent(u32)`
- 头：magic `sym-`、version 2、rec_count @8、`strings_offset = 24 + rec_count*24 = 86,793,264`
- rec0 验证：`addr=0x1E29(7721) method_idx=142734 line=52 parent=0xFFFFFFFF`
- 字符串表 = **6,187 个唯一 `.cs` 源文件**，含构建路径
  `C:/TeamCity/work/fm27-6000.3.18f1-custom-xcode-26.2/apps/game/FM Unity/Assets/...`
- `global-metadata.dat` 15,699,808 B / v39 / 31 表：**20,104 类型、143,695 方法、91,932 字段、146,101 字符串**
- ⇒ **方法地址由符号给出，不需要在 14 万函数里猜。** T23H 的 "19,814 候选" 是方法错误，不是数据不足。

### 2. training.fmf 解出全部训练定义（此前从未解过）

| 成员 | 大小 | 内容 |
|---|---:|---|
| `training/config.xml` | 112 | — |
| `training/training_schedule_templates.jsb` | 55,493 | 99 个日程模板（session1/session2/extra） |
| `training/training_schedule_templates_fmc.jsb` | 38,890 | FMC 版 |
| `training/training_sessions.jsb` | 18,878 | **59 门训练课程** |
| `training/training_session_categories.jsb` | 523 | **6 个类别** |

课程字段：`name`、`attributes{attacking/defensive/goalkeeping/midfield → [category]}`、
`condition`、`fatigue`、`happiness`、`injuries`、`sharpness`、`max_sessions_per_week`、`ignores_category_limits`。

**注意：`attributes` 只给"类别"，不给数值权重。** 权重不在此文件。

类别（含每周上限）：Match Preparation 9 / Tactical Understanding 16 / Footballing Development 21 /
Physical & Recovery 21 / Extra-Curricular 2 / Match 7。

### 3. constants.fmf 解出训练常量（13 条）

`MAX_SESSION_TYPES=9`、`MIN_SESSIONS_FOR_AI=3`、`MAX_DAYS_TO_CONSIDER=14`、
`FM_MIN_UNFAVOURED_SCHEDULE_SCORE=50`、`PERCENTAGE_THRESHOLD_EARLY_PRE_SEASON=33`、
`PERCENTAGE_THRESHOLD_MID_PRE_SEASON=66`、`THRESHOLD_HIGH_TACTICAL_EFFECTIVENESS=80` 等。

⇒ 常量表是明文数据，已证。

### 4. people_db.dat 明文里能直接找到球员

- `Haaland` @ `0x09FD3EF6`（全名 "Erling Braut Haaland"，20 字节长度前缀）
- `Bellingham` @ `0x04E54C24`，`Mbapp` @ `0x0F371F37`
- 名字前后是**定长 16 B 记录数组**（`03 01 | 3B id | ff | u32 | u32`），疑似历史/合同
- 距名字 −0x292 处有一段 **20 个连续 1–20 值**：
  `[17,10,18,14,19,18,13,9,16,15,16,15,16,14,10,7,19,20,17,15]`
  ⇒ 属性块确实在明文里，但**51 属性的顺序与边界尚未对齐**

## 明确没做的（别再假设已做）

1. `achievements.fmf` / `filters.fmf` / `languages.fmf` / `media.fmf` / `settings.fmf` 未解包。
2. 球员记录的**字段偏移表**未建立（CA/PA 在哪几个字节、属性块起点、权重 f32 在哪）。
3. 训练课程 → 属性**数值权重**表未找到（training.fmf 不含）。
4. 成长公式、CA 公式未还原。

## 下一步（不需要地址）

1. 在 445 MB 明文上做**跨球员对齐**：取 200 个已知球员，用"51 个 1–20 值 + CA/PA 0–200"作指纹，反推记录模板与属性顺序。
2. 用 usym 精确取 `Training*` / `PlayerAbility*` C# 方法的 RVA，反汇编看它们读哪些字段 —— 这是**符号驱动**的定位，不是猜。
3. 训练权重表：在 `server_db.dat`（285 MB 解压）与 `client_db.dat`（63 MB 解压）里找 f32 表。

---

# 第二轮实证（18:10 更新）

## A. CA/PA 全表已落地（可交付）

`runtime/db/basic_people.plain` 解析完成：

- payload_header 5 B，`row_count=701,095`
- **记录宽度按 ptype 分派：ptype 1/2/3 → 84 B，ptype 4 → 68 B**（ptype 5 极少，已自校准）
- 解析出 **695,317 条**（recover 1,352 次就近恢复）
- ptype 分布：2 → 516,479（球员）、1 → 170,667（非球员）、4 → 4,134、3 → 4,037
- **字段：+42/+44/+46 reputation(u16)，+48 CA(u16)，+50 PA(u16)，+72 ordinal，+76 dbid，+80 uid**
- 校验：`CA <= PA` 100%，`CA <= 200` 100%（仅 35 个 0xFF00 标记）
- 有效 CA 行 **458,508**；CA>150 有 837 人；CA>=185 只有 17 人
- 顶级样本：`off=15461, ptype=1, rep=190/190/190, CA=190, PA=200, ordinal=184, dbid=uid=1120`

产出：`runtime/db/basic_people.csv`（695,317 行，10 列）

**关键修正**：`ptype=2`（球员）宽度也是 84，说明**属性不在 basic_people_db 里**。

## B. 属性块是"分段存储"（新结论，推翻连续 54 字节假设）

在 `people_db.plain` 的 `0x0648F172` 找到 `190/190/190/190/200`（= 上表那个 CA190/PA200 球员的
reputation×3 + CA + PA），**说明 people_db 里 CA/PA 与属性是相邻的**。

但紧随其后**不是** 54 个连续 1–20 字节：
- 扫 ±0x200 找"≥45/54 落在 1–20"：**0 个候选**（u8）
- 扫 u16 54 项：**0 个候选**
- Haaland 窗口内最长连续段只有 20

T24G 独立复现出**分段结构**（相对名字起点）：

| rel | len | vals |
|---:|---:|---|
| −1325 | 16 | `1,1,1,1,1,15,1,1,1,1,1,1,1,1,1,1` |
| −1230 | 8 | `5,11,16,12,12,17,9,2` |
| −692 | 11 | `10,12,19,15,13,7,19,13,17,7,12` |
| −670 | 9 | `14,14,20,11,12,5,18,13,5` |
| −658 | 20 | `17,10,18,14,19,18,13,9,16,15,16,15,16,14,10,7,19,20,17,15` |
| **+29** | **8** | `16,20,15,18,18,12,14,8` |

**+29 那 8 个值正好对应 Physical 8 项**；11+9+20+8 = 48，加 Hidden 5 + Foot 2 ≈ 55 ≈ 54。
⇒ **属性按类别分段存储，段间有间隔。这是 T24D 要验证的方向。**

## C. usym 符号链路已打通（可直接用）

```python
u = USymParser(usym, method_names=MetadataV39(md).methods())
u.method_indices, u.addresses          # 批量，别逐条 record()
u.record(i) -> {address, symbol, source_file, line}
```
实测：Training 34 文件/3,517 条、Ability 6/1,070、Person 45/25,915、Attribute 62/5,647。

## D. fm27db 项目的资产（已并入 T24_COMMON.md）

- `BASIC_PERSON` 84 B 布局（L3，editor.exe 反编译）
- **54 个属性的 code/名字/类别/偏移**（`PD_OFFSETS = range(23,77)`）
- `reports/ext2_master_l3_schema.json` 13 MB / 79 表

---

# 第三轮：people_db 定位突破 + 架构结论（19:00）

## A. `(ca, pa)` 在 people_db 里是连续 u16 —— 80/80 命中

用 `basic_people.csv` 的 `(ca,pa)` 对构造 `struct.pack('<HH',ca,pa)` 在 `people_db.plain` 搜：
**测 80 个球员，80 个全命中。**

例：
```
0x0BA65AC4  ca=152 pa=168   (basic_off 845)
0x0648F172  ca=190 pa=200   (basic_off 15461)  <- 顶级球员
0x0025DF09  ca=150 pa=160   (basic_off 15545)
```
⇒ **people_db 是行式，CA/PA 相邻。五元组搜不到是因为 reputation 两库不同步。**

## B. 属性块仍未定位（三个假设全部证伪）

| 假设 | 结果 |
|---|---|
| CA/PA 之后固定偏移有 54 个连续 1–20（u8） | 0 个偏移满足 ≥85% |
| 同上但 u16 编码 | 0 个偏移满足 ≥85% |
| 放宽到 0–20 | 有 40/40 命中的偏移（+32/+49/+55/+93），但**值稀疏**（`19,0,20,0,15,7,0,16`），不是 54 连属性 |
| people_db 是列式（连续 CA 数组） | 最长连续 1–200 的 u16 只有 **10** 个，证伪 |

**已知最像属性的样本**：`0x0648F172`（CA190/PA200）之后
`10 04 1d 04 04 20` + 48 个值，值域 0–22，含 0。**不是干净的 1–20。**

**Haaland 的 Physical 8 项巧合**：姓氏 `Haaland` 之后 +29 处
`[16,20,15,18,18,12,14,8]` 与 Physical 8 项顺序完全匹配（Acceleration16/Strength20/Stamina15/
Pace18/Jumping18/Balance12/Agility14/NatFitness8）。但 Salah(+39)、Mbappé(+43) 偏移不同，
且值不合理（Salah Physical 只有 10-13）。**⇒ 单点巧合，不能作为通式。**

## C. 架构结论：C# 层没有成长逻辑

`tracks/t24b_usym_symbols/out/symbols.json`（15.3 MB）：**59,710 条记录 / 713 个符号 / 210 个源文件**。

但 `PersonReference.generated.cs`（14,628 条）里**没有任何** `get_CurrentAbility` / `get_PotentialAbility`，
只有 `GetPropertiesInternal`、`GetPropertyDescriptionInternal`、`GetProperties`、`OpenPersonPanel`。

⇒ **C# 层是反射式属性系统 + UI 绑定，CA/PA 与属性值由原生 C++ 引擎提供。**
⇒ **成长公式在 `game_plugin.dll` 的 `.ecode`（300 MB，无 PDB、282 个导出全是插件接口）里。**
⇒ **usym 只能定位 UI 层方法，拿不到成长公式。数据驱动是唯一可行路径。**

## D. server_db 是名字/关系表，不含属性

解析成功：77 成员 / 285,320,114 B 明文。`table_12` = 人名表（"Martin Haaland"/"Pål André Helland"）、
`table_3` = 俱乐部名表（"Shenyang Erlingsi"/"Jiujiang Xinxing"）。**未发现属性块。**

## E. 当前交付物清单

| 文件 | 内容 |
|---|---|
| `runtime/db/basic_people.csv` | **695,317 行**：off/ptype/rep×3/CA/PA/ordinal/dbid/uid；有效 CA 458,508 |
| `runtime/db/people_db.plain` | 445 MB 完整人员表明文 |
| `runtime/db/server_db.plain` 等 | 285 MB / 63 MB 明文 |
| `runtime/fmf_out/*.json` | 59 课程 / 6 类别 / 99 模板 / 13 常量 |
| `tracks/t24b_usym_symbols/out/symbols.json` | 713 个训练/能力相关 C# 符号 + RVA |
| `<work-root>/fm27db/reports/ext1_people_l3_schema.json` | BASIC_PERSON 84B 布局 + 54 属性定名 |

---

# 第四轮：正确全表 + 关联链路（19:30）

## A. 全表解析最终版（T24E 复核纠正）

**T24E 独立复核推翻了 T24A/我的宽度表**，给出正确版本：

| ptype | 宽度 | 数量 | 对应 schema 布局 |
|---|---:|---:|---|
| 1 | 84 | 171,034 | `full`（非球员） |
| 2 | 84 | 517,459 | `full`（球员 ACTUAL_PLAYER） |
| 3 | 84 | 4,041 | `full` |
| 4 | 34 | 6,917 | `official` |
| 5 | 22 | 1,644 | `retired_name_strings` |

- **总计 701,095 条 = header row_count**，结束偏移 58,444,207，文件 58,444,216，**尾部 9 B padding**
- **ordinal 0–701,094 完全连续（monotonic True，bad=0）** ← 终极校验
- **CA/PA 仅存在于 84 B 记录**（ptype 1/2/3）
- 有效 CA **631,293**；CA>150 有 **846** 人；CA≥185 有 **15** 人
- 产出：`runtime/db/basic_people.csv`（701,095 行 × 10 列）

**此前 695,317 条是错的**（把 ptype4 当 68B、ptype5 当未知）。

## B. uid 是唯一关联键

- `basic_people` 里 uid 唯一：**692,534 个**
- 实测对应（uid → CA/PA/ordinal）：

| 球员 | uid | CA | PA | ordinal |
|---|---:|---:|---:|---:|
| Haaland | 29,232,937 | 181 | 188 | 124,940 |
| Mbappé | 85,139,014 | 192 | 197 | 260,050 |
| Bellingham | 28,124,579 | 162 | 185 | 118,874 |
| Rodri | 7,458,500 | 172 | 200 | 39,368 |
| Lamine Yamal | 2,000,296,497 | 165 | 185 | 459,650 |
| Lewandowski | 1,123 | 171 | 176 | 186 |

## C. people_db 里有 `[ordinal][uid]` 索引表

`0x4FE3E56` 起：
```
... 0c e8 01 00 | 29 0f be 01 ...   -> ordinal 124,940 | uid 29,232,937  (Haaland)
... c8 99 00 00 | c4 ce 71 00 ...   -> ordinal  39,368 | uid  7,458,500  (Rodri)
```
⇒ **这是球员索引表，可用来做 ordinal↔uid 双向查找。**

## D. name → uid 批量关联：方法有缺陷，未完成

尝试：名字模式 `ff ff ff ff 00 <len u32> <name>` + "名字后 220 B 内找 uid"。
- 命中 59,715/60,001（99.5%），但 **ordinal 单调性只有 69.2%**，且大量"名字"是乱码。
- 原因：uid 在名字后的偏移**不固定**（Haaland +163、Mbappé +58），且在 220 B 内会撞到相邻记录的 uid。
- **⇒ 需要改用索引表（C）做 ordinal 中介，不能用"邻近搜索"。**

## E. 仍未解

1. **54 个属性值的存储位置/编码**（CA/PA 后固定偏移、u8/u16、列式，三种假设全证伪）
2. **训练课程 → 属性的数值权重表**
3. **成长公式**（在无符号 C++ 的 `.ecode` 里）
4. **name ↔ uid 的可靠批量关联**
