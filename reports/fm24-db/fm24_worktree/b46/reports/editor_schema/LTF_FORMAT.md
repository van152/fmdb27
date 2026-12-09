# LTF_FORMAT.md — FM24 `.ltf` 语言文本文件格式（丙13）

分支：编辑器枚举显示名自包含（editor schema 枚举表 304 张的显示名不依赖语言包的静态证据链）。
日期：2026-11-15。全部结论只基于本机静态证据（example.ltf、editor.exe / fm.exe 只读副本、解包资源、游戏目录只读探测），**未启动游戏或编辑器**（运行时行为标注 L4 未测）。

## 0. 结论先行

1. **`.ltf` 不是二进制容器**：它是 UTF-8（带 BOM）的行式文本格式，没有容器/索引/字符串池。头部指令 `LANGNAME:` / `GENDERS:` / `BASESTRINGS:`，正文是 `KEY-<id>[-<MF词>]: <基准文本>[COMMENT <上下文>]` 与 `STR-<变体号>: <译文>` 的成对序列。任务书里预设的"二进制容器/索引/字符串池"不存在；不存在的东西如实说明。
2. **语料唯一且出处已锁**：本机唯一的 `.ltf` 是 `Documents/Sports Interactive/Football Manager 2024/languages/example.ltf`（102,735,281 字节，sha256 `894f81…3bf`），与游戏包 `data/game/templates.fmf` 内 `templates/user_folder/languages/example.ltf` 成员**逐字节相同**（两处独立解压后 sha256 相等）——即用户 Documents 里的 example.ltf 就是安装时从 templates.fmf 铺出的模板。
3. **example.ltf 是"英文基准全文 + 空译文"骨架**：382,342 条 KEY 行（193,718 个唯一文本 id，英文基准文本真实有效），307,185 条 STR 行**全部为空**。它不是翻译语言包，但它是完整的英文显示名语料：translation_index.json 的 8,159 个 schema/资源侧 translation id 有 8,136 个命中 KEY，枚举值专项 3,454/3,460 命中（本轮）。
4. **枚举显示名回退链（静态证据闭合）**：枚举值显示名有三层来源——
   - 资源 XML 内联英文（`<translation id="name" translation_id="N" type="use" value="英文"/>` 或 `<string id="name" value="英文"/>`）；
   - 用户语言文件夹的 `.ltf`（KEY 英文基准 + STR 译文，经 `language_cache_creator` 编译后供翻译系统查询）；
   - exe 静态表/构建函数（EXE_ENUMS 的 15 张表，`name` 只给 translation id，无内联文本）。
   无语言包时编辑器显示英文：优先级为 翻译 id 查 STR → KEY 基准文本 → 资源 XML `value` 内联英文（细则见 §4）。
5. **可产性：可行（格式层面）**。`.ltf` 是自描述文本格式，无魔数/无加密/无版本头；本机已产出最小合法样本（tvts 枚举表 5 个值 + 中文显示名）并用读侧解析器完成自解码回环（5/5 通过）。**编辑器是否实际接受属于 L4，未测**，所需运行条件与风险如实列在 §5.3。
6. **关系图**：`.ltf`（UI 文本层，键 = translation id）与 `lang_update_db.dat`/`lang_db_2400.dat`（数据库行名层，键 = DBID，语言 id = client_db table_8 行序）是**两个互不嵌套的键空间**，只通过"语言"这个用户选择间接相连（见 §6）。

## 1. 语料定位与出处

### 1.1 普查结果：编辑器资源包内没有 .ltf

| 来源 | 成员数 | .ltf |
|---|---:|---:|
| `data/comp editor.fmf`（b24/b25 普查；extracted 树 298 文件） | 298（297 xml + 1 jsb） | 0 |
| `data/database/resources.fmf` | 48（全 xml） | 0 |
| `data/game/sitoolkit.fmf`（CONTAINER_CENSUS：15,508 成员；可读 XML 已展开 2,917） | 15,508 | 0 |
| `reports/qa/baseline/resources_modding_manifest.json`（12,422 文件扩展名普查） | 12,422 | 0 |
| `reports/qa/CONTAINER_CENSUS.json`（data/ 3,861 文件逐个魔数普查） | 3,861 | 1（见下） |

唯一出现 `.ltf` 的地方是 **`data/game/templates.fmf`**（6 成员）：

```
templates/config.xml                                   packed 142        size 210
templates/shared_user_folder/editor data/config.xml    packed 220        size 348
templates/shared_user_folder/games/config.xml          packed 142        size 210
templates/user_folder/editor data/config.xml           packed 220        size 348
templates/user_folder/games/config.xml                 packed 142        size 210
templates/user_folder/languages/example.ltf            packed 8,398,987  size 102,735,281
```

### 1.2 出处证明（字节级）

用户 `<home>/Documents/Sports Interactive/Football Manager 2024/languages/example.ltf` 与 templates.fmf 内成员独立解压后：

```
packaged sha256 894f8143269239ab487de4a0f2407c36cfbfd86735ed65ec5c290c04547373bf
userdoc  sha256 894f8143269239ab487de4a0f2407c36cfbfd86735ed65ec5c290c04547373bf
```

`templates/user_folder/*` → `Documents/Sports Interactive/Football Manager 2024/*` 是标准的用户目录模板铺设语义；同包还有 `user_folder/editor data/config.xml`、`user_folder/games/config.xml`，与本机 Documents 里实际存在的 `editor data/`、`games/` 文件夹一一对应。**结论：本机全部 `.ltf` 语料 = 这一个 102 MB 模板文件。**

`languages/config.xml`（110 字节，非 templates.fmf 成员）内容：

```xml
<record>
	<boolean id="store_resource_list" value="true"/>
	<boolean id="cache" value="false"/>
</record>
```

`store_resource_list=true` 是资源扫描器把该文件夹内容纳入资源清单的标记（语言选择界面枚举 `.ltf` 的入口），`cache=false` 关闭该文件夹的资源清单缓存。文件夹级配置，不含语言 id。

## 2. `.ltf` 文本格式规格（字节级证据）

### 2.1 头部

文件前 64 字节（hex）：

```
efbbbf 23204c616e677561676520546578742046696c652047656e65726174656420666f72
46f6f7462616c6c204d616e616765720a 4c414e474e414d45...
```

即 `EF BB BF`（UTF-8 BOM）+ `# Language Text File Generated for Football Manager\n` + `LANGNAME: Example Language\n`。头部指令共 3 个（全文件唯一，另有 1 行 `#` 注释）：

| 指令 | example.ltf 值 | 语义 |
|---|---|---|
| `LANGNAME:` | `Example Language` | 语言显示名（语言选择列表用；.ltf 内无数字语言 id） |
| `GENDERS:` | `0` | 性别维度数；0 ⇒ 只出现 `STR-1` |
| `BASESTRINGS:` | `0` | 人名基准串数（人名串另有专用人名文件/DB 层） |

全文件指令普查：`LANGNAME`×1、`GENDERS`×1、`BASESTRINGS`×1、`#`×1，无其它指令。

### 2.2 正文语法

行式，四种行：

```
KEY-<id>: <基准文本>[COMMENT <上下文>]        # 无性别变体的基准行
KEY-<id>-<M/F词>: <性别变体文本>              # M/F 词长 1..N，对应文本内 [%male#1] 等占位
STR-<变体号>: <译文>                          # 紧跟在它所属的 KEY 行之后
<空行>                                        # 分隔组
```

- **KEY↔STR 配对规则**（逐行转移统计）：`KEY→STR` 307,185 次、`KEY→KEY` 75,157 次、`STR→空行` 193,718 次、`STR→KEY` 113,467 次。即：**每条 KEY 行若下一行是 STR，则该 STR 属于这条 KEY；若下一行还是 KEY（同 id 的性别变体），前一条 KEY 不带自己的 STR**。STR 紧邻配对，无组级块结构。
- **文本 id**：`KEY-<id>` 十进制；example.ltf 范围 227,312..598,640，唯一 id 193,718 个，无重复。
- **性别变体**：`-M/-F/-MM/-MF/…/-MMMM…` 词形与文本内 `[%male#1]`/`[%female#1]` 占位对应（例：`KEY-231399: Send Message To [%person#1]`、`KEY-231399-M: …[%male#1]`、`KEY-231399-F: …[%female#1]`，各带一个 `STR-1:`）。变体行数合计 188,624（M 59,884 / F 59,884 / MM·MF·FM·FF 各 13,392 / 三词 8 种各 1,857 …）。
- **占位/标记语法**：`[%person#1]`、`[%club#1-short]`、`{upper}`、`{s}` 等（翻译系统渲染）；`[COMMENT …]` 是注释后缀（供翻译上下文，显示时剥离）。
- **转义**：值内允许两字符转义序列，已确认 `\n`、`\r`、`\"` 字面出现（例：`Strength training\nImproves player's stamina, strength, etc.[COMMENT …]`）；含转义的 KEY 行 6,674 条。
- **编码**：UTF-8 + BOM；全部 KEY 文本可无错 UTF-8 解码。

### 2.3 example.ltf 总量统计（modding_ltf.py --stats 实测）

| 项 | 值 |
|---|---:|
| 文件大小 | 102,735,281 B（883,250 行） |
| sha256 | `894f8143…47373bf` |
| KEY 行 | 382,342 |
| STR 行 | 307,185 |
| 非空 STR | **0** |
| 唯一文本 id | 193,718（范围 227,312–598,640） |
| LANGNAME / GENDERS / BASESTRINGS | Example Language / 0 / 0 |

**骨架性判定如实**：KEY 侧是完整真实的英文基准文本（382,342 条），STR 侧 100% 为空 ⇒ 是"翻译模板/骨架"（供语言包作者填 STR），但**英文显示名数据完备**——编辑器枚举显示名的英文回退文本可完全从它取得。

### 2.4 exe 侧格式处理证据（editor.exe / fm.exe 静态）

| 证据 | editor.exe 文件偏移 | 说明 |
|---|---|---|
| `GENDERS` / `BASESTRINGS` / `LANGNAME` 令牌 | 0x1929C6A / 0x1929FC2 / 0x192F71E | 大写令牌区，与 save/XML 字段名令牌同池 |
| `GENDERINFO` 令牌 | 0x192BE39 | .ltf 指令族（fm.exe 同令牌 0x5C46140） |
| `<blank>` 令牌 | 0x19323A9 | 空行标记（fm.exe 令牌簇内同现） |
| `translation_list` / `translation_id` 令牌 | 0x18DBB38 / 0x1916B88 | 编译后翻译缓存条目（fm.exe 0x5C462EC/0x5C462FD 紧邻 LANGNAME 簇） |
| **`KEY-` / `STR-` 立即数** | **0x402C484 / 0x402C4F2 → VA 0x144197A84 / 0x144197AF2** | 位于 .reloc 段（EXE_ENUMS §1 确认该段是 Denuvo 迁移后的真实代码段），作为 `mov imm32` 嵌入代码 ⇒ 编辑器内编译了逐行拼/解 `KEY-`/`STR-` 前缀的 .ltf 读写代码 |
| `.ltf` 扩展名注册 | 0x1907731 | 与 `.ttf/.otf/.ivf/.fmf/.slf/.conf` 同表的资源扩展名令牌 |
| 翻译子系统源文件名 | `..\..\generic\translation\sitranslation.cpp` @0x18F5B9A；`..\..\generic\translation\utilities\language_cache_creator.cpp` @0x18F52C8 | **language_cache_creator = .ltf 文本 → 编译缓存的构建器**（assert 的 `__FILE__` 字符串） |
| 翻译类 RTTI | `.?AVSTRING_TRANSLATABLE@sitranslation@@` @0x1A7D1F0、`.?AVTRANSLATABLE@sitranslation@@` @0x1A7D230；`sitranslation::TRANSLATION_ENTRY/TRANSLATION_VARIANT/CHUNK/VARIABLE`（0x1927E55/0x1929404/0x192E3E2/0x192F959 附近） | 翻译对象的运行时类型：条目/变体/块/变量四级模型，与 .ltf 的 KEY/变体/STR 行结构对应 |
| 语言选择设置键 | `data_language_preferences` @0x18ED224、`use_language` @0x191195A、`db_current_language` @0x1911946、`Any language` | 编辑器有 UI 语言与数据库语言两条偏好 |
| 加载期字符串 | `Loading translation data...` @0x193A293 | 翻译数据是显式加载阶段 |

fm.exe 侧交叉证据：

- `LANGNAME` 8 字节立即数出现在**活代码内** @0x1953222（VA ≈ 0x141953C22，.sdata 自定义段）；capstone 反汇编该函数可见引用计数字符串管理（`lock dec [rcx+8]` 释放序列、`call 0x1443587A0` 等）——.ltf 头部解析器真实代码。
- fm.exe 令牌簇 @0x5C46123：`LANGNAME`、`GENDERS`、`BASESTRINGS`、`GENDERINFO`、`<blank>`、`translation_list`、`translation_id` 连续同现——.ltf 指令族与编译缓存字段名的完整对照。
- `KEY-` 立即数 @0x199DED4B（.arch 打包段）；`languages/` 字符串 @0x55A977E（旁边 `change_db_langauge`（原文如此，SI 拼写错误）、`chn traditional`）；`LANGUAGES_TEXT` 令牌 @0x55C1A3C、类 RTTI `.?AVLANGUAGES_TEXT@@` @0x62784E0——**编译后的语言文本以 DB 实体类（LANGUAGES_TEXT）形式存在**。

### 2.5 与 table_8 语言模型的对应关系

- **client_db `table_8`（语言实体表）**：126 行，每行 `[u16][u32 语言实体 id][ASCII 语言名][…递增 u32 序号…]`。本轮直接读 payload 复核：行名依次 `Albanian`(实体 id 8)、`Arabic`(6)、`Bulgarian`(9)、`Chinese`(7) … `Chinese Simple`、`Chinese Traditional`（共 126 行，行序与 lang_update_layer.py 的 LANGUAGE_ORDINALS 一致；语言**实体 id 与行序号是两个不同编号**）。
- **`.ltf` 内没有任何数字语言 id**：语言身份只有 `LANGNAME` 字符串。与 table_8 的联系是**运行时按名字/偏好选择**（`data_language_preferences`），不存在文件内的 id 映射字段。二进制语言层（lang_update_db.dat）的 `{language_id}_{table_id}.dat` 文件 id = table_8 行序号，那是数据库行名层的编号体系，**不出现在 .ltf 里**。
- 如实边界：本机没有真实语言包，"LANGNAME 与 table_8 语言名精确匹配"这一步没有字节级样本可证；只能确认两条链各自存在且共用语言偏好设置。

## 3. 枚举显示名专项覆盖（读侧统计）

用 `modding_ltf.py --coverage` 扫描 `resources_modding/comp editor/comp editor/format/**/*.xml` 中全部 `<list id="enum_values">` 值记录（归属表 = 最近的 `<record id="CODE">` 或 `<flags id="field" value="CODE"/>`），输出 `reports/editor_schema/ltf_enum_coverage.json`：

| 项 | 值 |
|---|---:|
| 扫到的枚举值记录 | 3,834（288 个表码；master.json 另计的 15 张 exe 表 + 少量聚合码不在资源扫描内） |
| 名字形式：translation（带 translation_id） | 3,460 |
| 名字形式：string 字面量（无翻译 id，恒英文） | 321 |
| 名字形式：无名字子元素（exe 构建表/运行时取名） | 53 |
| translation id 在 example.ltf 有 KEY | **3,454 / 3,460（99.8%）** |
| 缺失的 6 个 id | 603148, 603149, 603464, 603473, 603475, 603477（全部 ≥600k，模板快照期后新增键） |
| XML `value` 去 `[COMMENT…]` 后与 LTF KEY 文本全等 | 3,439 / 3,454 |
| "不一致"样本本质 | XML `&gt;` 转义 vs LTF 原生 `>`（league_fate_priority 4 例等）；XML value 为缩写占位（`CTty`、`Phcl`：XML="1"，LTF="National Cup [%number#1]"） |

schema 全量口径（上一轮 translation_index.json，交叉一致）：8,159 个 translation id 中 8,136 有 LTF KEY；`ids_with_nonempty_ltf_string = 0`（再次印证 example.ltf 无译文）；`resource_ltf_text_mismatch_count = 0`。

对 EXE_ENUMS 15 张 exe 枚举的补益：已知 name 翻译 id 现在可落到英文文本——

| id | EXE_ENUMS 状态 | 本轮 LTF KEY 文本 |
|---|---|---|
| 414515（ovrl 首项） | "文本未取到" | **`Automatic`**（comment: editor; role to use when balancing player attributes） |
| 292641（nprl/Posi 0） | 已知 "None" | `None`（comment: editor; database record item; label for no record selected） |
| 291387（阵型 id 0 名称归属） | 归为阵型名，语义存疑 | **`[%male#1-surname] Warning`**（comment: **MATCH_KEY_INCIDENT_DESCRIPTION**; heading for key incident）⇒ 证实该 id 是比赛事件标题，**不是阵型名**；EXE_ENUMS §3.4 中 "id 0 的名称走翻译 291387" 的归属应视为未证实/存疑（NAMING_MODEL.md 已先此标注） |

## 4. 回退链结论（编辑器没有语言包时，枚举显示名从哪来）

静态证据链（每一步都有上文偏移/文件佐证）：

```
枚举值显示名解析（editor.exe，sitranslation 栈）
  ① translation id 查已加载语言数据（.ltf 编译缓存 / LANGUAGES_TEXT）
        ├─ STR 非空 → 显示译文（如中文）        ← 真实语言包安装后
        ├─ STR 空   → 回落 KEY 基准文本（英文）  ← example.ltf 即此形态：
        │             STR 全空但 KEY=英文 ⇒ 编辑器仍能显示英文
        └─ id 无 KEY → ②
  ② 资源 XML 内联英文
        ├─ <translation id="name" translation_id="N" type="use" value="英文[COMMENT…]"/>
        │    （3,460 条；translation_id→KEY 与 value 文本 99.4% 全等 ⇒ 双保险）
        └─ <string id="name" value="英文"/>（321 条，无翻译 id，恒英文）
  ③ exe 构建表（15 张，name=translation id，无内联文本）
        └─ 只能走 ①；① 也无结果时的最终 UI 形态（显示 4cc/空/原始 id）属 L4，静态不可证
```

要点：

- **编辑器 UI 回退"英文码"不准确**：回退不是 4cc 代码，而是 XML `value` 属性/LTF KEY 里的**完整英文文本**。按资源 XML 原文口径，3,784/3,834 条枚举值记录带名字（translation 或 string 形式）；`string` 形式的 321 条甚至根本不参与翻译（恒英文）。
- **本机没有"已安装语言包"**：语言 depot 2252572 未安装，data/languages 不存在；Documents/languages 只有 example.ltf（英文基准、空译文）。所以本机编辑器（若启动）的枚举显示名就是英文——来自 XML value 与/或 example.ltf KEY，两条链文本一致（3,439/3,454 全等），**显示名自包含成立**。
- **exe 与资源分工**（EXE_ENUMS §4 已证）：exe 静态表只补 XML 未定义的 15 张；其余 289 张的定义全在资源 XML。翻译栈（sitranslation + language_cache_creator）是两条 exe 共用的通用层。

## 5. 可产性结论与样本回环

### 5.1 结论

**格式层面：可行。** 依据：

1. 无魔数、无加密、无版本头：文件即 BOM+文本，任何 `KEY-/STR-` 行为合法行（fm.exe LANGNAME 解析代码、editor.exe KEY-/STR- 立即数均为普通文本处理，未见签名/校验机制；templates.fmf 成员明文存储亦证明非加密资源）。
2. 结构自描述：LANGNAME/GENDERS/BASESTRINGS + KEY/STR 行，缺省宽容（`GENDERS: 0` ⇒ 只需 STR-1）。
3. 官方模板本身就是"半成品"（STR 全空）——证明**部分填充合法**：不必 193,718 键全译，给出目标 id 的 KEY+STR 即构成合法内容（L4 边界见 5.3）。

### 5.2 最小合法样本 + 回环（已做）

样本：`reports/editor_schema/ltf_sample_zhcn.ltf`（585 字节，tvts 枚举表 5 值中文显示名，UTF-8 BOM）：

```
﻿# Language Text File Generated for Football Manager
LANGNAME: 简体中文示例 (tvts)
GENDERS: 0
BASESTRINGS: 0

KEY-294166: None[COMMENT: Competition editor; no tv type]
STR-1: 无

KEY-294167: Satellite[COMMENT: Competition editor; satellite tv type]
STR-1: 卫星电视

KEY-294168: National[COMMENT: Competition editor; national tv type]
STR-1: 全国电视

KEY-294169: Pay Per View[COMMENT: Competition editor; pay per view tv type]
STR-1: 付费电视

KEY-301253: Don't Televise[COMMENT: Competition editor; tv type; dont televise this match]
STR-1: 不进行电视转播
```

回环（读侧自解码，`modding_ltf.py --verify-sample`）：**roundtrip_ok = true，5/5 行通过**（KEY 英文与 STR 中文逐项比对相等；LANGNAME/GENDERS 正确回读）。

### 5.3 L4 未测边界（如实标注）

- 编辑器/游戏**实际接受**该文件为可选语言（语言列表枚举、language_cache_creator 编译、UI 呈现中文）未测——本约束禁止启动游戏/编辑器。
- 安装形态推断（静态依据充分但未运行验证）：把含中文 STR 的 .ltf 放入 `Documents/Sports Interactive/Football Manager 2024/languages/`（该文件夹已有 `store_resource_list=true` 的 config.xml 标记资源扫描）。
- 风险点：`GENDERS>0` 时 STR 变体编号规则（2^genders 组合还是逐行序号）无真实包样本可证——本样本刻意用 `GENDERS: 0` 规避；editor 对缺 KEY 的 translation id 回退到 XML value（②层），故部分覆盖安全。
- 建议的 L4 验证路径（后续轮次）：拷贝 example.ltf 全文、仅填 tvts 5 个 STR、LANGNAME 改名 → 启动编辑器 → 语言列表出现该语言 → 选中后 TV Type 下拉显示中文。

## 6. 与语言层（lang_update_db.dat）的关系图

```
键空间 A：UI 文本层（本轮解出）                    键空间 B：数据库行名层（上轮已解出）
  源格式：languages/*.ltf（UTF-8 文本）              资源：db/2430/lang_update_db.dat（tad. v3569）
    KEY-<translation_id>[-MF词]: 英文基准             条目：{language_id}_{table_id}.dat
    STR-<n>: 译文                                     language_id = client_db table_8 行序(1..126,
    编译者：language_cache_creator.cpp                  1000000..1000004=122..126)
    运行时形态：LANGUAGES_TEXT / translation_list       行键：DBID（俱乐部 3/球场 21/国家 9/赛事 25 等）
      （fm.exe RTTI .?AVLANGUAGES_TEXT@@）              行布局：每表字符串槽+标量槽文法
  键 = translation id（227312..598640 级）             键 = DBID（172800=Liverpool 等）
        │                                                  │
        └──────────── 共用"语言偏好"选择，互不嵌套 ────────┘
             editor.exe: data_language_preferences / use_language / db_current_language
             简繁中文：UI 层无（example.ltf STR 全空）；DB 层有（lang_db_2400: 83,837 中文俱乐部行）
```

- 两个键空间**无重叠**：枚举显示名 translation id 不出现在 lang_update_db 条目名里；DBID 也不是 .ltf 的 KEY id。`modding_db_names.py` 因此分两条查询路径（`--lookup` 走 B，`--ui-lookup` 走 A）。
- 本机简繁中文只存在于 B 层（数据库行名）；UI 层中文需要语言包（depot 2252572）或 mod 自带 .ltf（§5）。

## 7. 工具与复现

| 工具/产物 | 说明 |
|---|---|
| `scripts/modding_ltf.py`（新建） | .ltf 流式解析器/索引（LtfFile/LtfIndex）、`--stats`、`--lookup`、`--coverage`（枚举显示名专项，输出 `reports/editor_schema/ltf_enum_coverage.json`）、`--make-sample` / `--verify-sample`（样本+回环） |
| `scripts/modding_db_names.py`（扩展，向后兼容） | 新增 `--ui-lookup TRANSLATION_IDS`（+可选 `--ltf`）：translation id → 每个已装 .ltf 的 KEY 文本/注释/变体/STR 值；原 `--lookup/--search/--languages/--samples` 行为不变（回归已跑：Liverpool→利物浦 等） |
| `reports/editor_schema/ltf_enum_coverage.json` | 3,784 条枚举值记录的名字形式与 LTF 命中明细（含 per_table） |
| `reports/editor_schema/ltf_sample_zhcn.ltf` | 最小合法样本（tvts 5 值中文） |
| `tmp_ltf/`（2026-11-15 已移至 `archive/tmp_ltf/`） | 证据提取探针脚本（templates.fmf 成员解压比对已执行，sha256 记录于 §1.2；102 MB 副本比对后已清理） |

复现（全程 `python -I`，只读输入）：

```powershell
python -I scripts/modding_ltf.py --stats
python -I scripts/modding_ltf.py --lookup 294166,414515,291387
python -I scripts/modding_ltf.py --coverage --out reports/editor_schema/ltf_enum_coverage.json
python -I scripts/modding_ltf.py --make-sample reports/editor_schema/ltf_sample_zhcn.ltf
python -I scripts/modding_ltf.py --verify-sample reports/editor_schema/ltf_sample_zhcn.ltf
python -I scripts/modding_db_names.py --ui-lookup 294166,294167 --ltf reports/editor_schema/ltf_sample_zhcn.ltf
```

## 8. 遗留项

1. **L4 全部未测**（约束）：编辑器接受性、语言列表枚举、cache 编译产物位置与格式（`LANGUAGES_TEXT`/`translation_list` 的二进制布局）。
2. `GENDERS>0` 的 STR 变体编号语义（无真实包样本）。
3. table_8 语言名 ↔ LANGNAME 的精确匹配规则（需要任一真实语言包才能字节级证实）。
4. exe 15 张枚举中 mdbj/mdjz/mj+c/mdjc/mdnj 的 id→标题 translation id 映射仍在 Denuvo 调度链里（EXE_ENUMS §3.2 未解决项，本轮 LTF 只能确认"有 id 即可落文本"，不能造出映射）。
5. EXE_ENUMS §3.4 "阵型 id 0 → 翻译 291387" 的归属与 LTF 文本矛盾（291387 = 比赛事件标题），建议后续轮次复核 0x141CF6580 构建器反汇编中 291387 的引用位置。
6. example.ltf 的 6 个缺失 id（603148/603149/603464/603473/603475/603477）：快照期后新增键，语言 depot 可补。
