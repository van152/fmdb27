# DBC_FORMAT.md — 编辑器数据 `.dbc` 容器与 `chcd` 记录树

> **适用范围**：Football Manager 2024（24.x，数据库版本 2430）编辑器数据档案内嵌的 `.dbc`（版本 6 / 模式 0）；其他 DBC 外壳变体在第 1 节单列。
> **来源声明**：本文基于对本地自有安装文件与本地自有编辑器数据样本的静态分析整理，仅描述字节布局与已验证的解析结论；不包含任何游戏资源文件或用户数据。
> **独立性声明**：本仓库与 Sports Interactive / SEGA 无关联；"Football Manager"、"FM" 为 SEGA 及/或其关联方的商标，本文仅在描述兼容性时作指示性使用。
> 未解之处均如实标注；推断与结论分开陈述。

## 1. DBC 外壳家族

编辑器数据 `.dbc` 的常见外壳（本地编辑器数据样本 12/12 均为此形态）：

```text
偏移 0x00: 03 01                      头标记/版本前缀
偏移 0x02: 63 62 64 2e                ASCII "cbd."
偏移 0x06: 06 00                      小端 u16 版本 = 6
偏移 0x08: 00                         模式 = 0（Zstandard 压缩）
偏移 0x09: 28 b5 2f fd ...            Zstandard 帧 → 解压为 chcd payload
```

其他已观测的 DBC 外壳变体（**不可把 mode 0 规则推广到所有 DBC**）：

| 变体 | 版本 | 模式 | 载荷 |
|---|---:|---:|---|
| 编辑器数据（本文主角） | 6 | 0 | Zstandard 帧 → `chcd` |
| 永久数据库 DBC（部分） | 6 | 1 | 40 字节 AES-128-CTR 信封（key/IV 在信封内，同 [AFE_FORMAT.md](AFE_FORMAT.md)）→ Zstd；部分样本在 Zstd 前另有 4 字节前缀 |
| 永久数据库 DBC（部分） | 5 | 0 | zlib |
| 官方预设容器 `comps.dbc` | 4 | 2 | 偏移 8 起内嵌资源 FMF（见 [PRESET_SEMANTICS.md](PRESET_SEMANTICS.md)） |

## 2. `chcd` 顶层结构

解压后的 payload 以 18 字节头开始：

```text
00 08 00 00   u32 root_count_or_version_word（本批观测 5–8，确切语义未定）
"chcd"        ASCII 魔数
01 18         计数标记（0x01 0x18）
xx xx xx xx   u32 数据库变更记录数（= 末尾扁平记录表行数，12/12 样本一致）
00 00 00 00   u32 保留位（样本中恒为 0）
```

其后依次为：

1. **files 前根属性区**：若干有序根属性；其中名为 `self` 的属性是一个 list，与编辑器 XML 的 `/list[files]` 对齐（文件记录列表）。部分根属性前出现一个额外 `u32`（本地观测值 16/24/14 等），解码器保留为"前缀索引词"，含义未确认。
2. **files 后根属性区**：版本/描述/标志等元数据根属性；随后出现一个与头部相等**的 u32 变更计数**。
3. **`db_changes` 扁平记录表**：每条记录以 `u32 field_count` 开始，后接该记录的有序字段键值对。本地样本中记录数为 27–10,309；字段数分布以 6–8 字段为主。

所有边界都是显式的，无隐式对齐：record/list 的边界、字段数、列表项数均在线内声明。本地 12 个样本 payload 均被完整消费至 EOF（零剩余字节）。

## 3. 字段与值编码

### 3.1 字段键

- 每个字段 = 4 字节字段代码 + `0x01` + 类型化值。`0x01` 既是代码结束符，也是值的起始标记。
- 字段代码为 4 字符码的小端存储形式：语义名 = 存储字节反序。短码右补空格（存储 `"  di"` → `id`）。
- 代码体系与"property = 字段四字符码大端打包"同一体系（见 3.3 与 [PRESET_SEMANTICS.md](PRESET_SEMANTICS.md)）。已观测的对应例：`DIBD`→`DBID`、`pmoc`→`comp`、`frev`→`verf`、`yttd`→`dtty`、`inud`→`duni`、`ytrp`→`prty`、`lvwn`→`nwvl`、`srev`→`vers`、`iudr`→`rdui`、`csed`→`desc`、`htua`→`auth`、`ateb`→`beta`、`svvs`（数据库版本串，如 `"2430"`）。
- **注意**：字段代码映射是通过与编辑器 XML 的记录次序、结构和值对齐得到的**观察映射**，不是已恢复的全局字段字典；不能一律机械反序。

### 3.2 值类型（`0x01` 标记后 1 字节类型码）

以下宽度由完整 payload 消费与 XML 锚点交叉验证；标注"未解"的保留原始值、不外推语义。

| 类型码 | 解码 | 线格式 | 备注 |
|---|---|---|---|
| `0x00` | null | 无载荷 | 对应 XML `null` 节点 |
| `0x01` | int32 | 小端 4 字节 | 对应 XML integer；部分值同时呈 ASCII FourCC 候选 |
| `0x02` | uint32 | 小端 4 字节 | 对应 XML unsigned/id |
| `0x03` | boolean | 1 字节 0/非 0 | 对应 XML boolean |
| `0x04` | opaque | 固定 4 字节 | 含义未解，原样透传（不可当 1 字节整数） |
| `0x0a` | record | u32 字段数 + 有序字段 | 递归树 |
| `0x0b` | list | u32 项数 + 有序值 | 递归树 |
| `0x0f` | 64-bit | 小端 8 字节 | 常承载数据库 ID（large） |
| `0x11` | 紧凑字节 | 1 字节 | 常见枚举/小整数；观测到上下文相关的 int8 解释（`0xfe/0xff` → `-2/-1`），不代表全部为有符号 |
| `0x12` | uint16 | 小端 2 字节 | 如 `version=3569` |
| `0x13` | 字节 | 1 字节 | 观测少，语义未解 |
| `0x15` | uint32 | 小端 4 字节 | 观测少 |
| `0x18` | u64 | 小端 8 字节 | 观测少，语义未解 |
| `0x19` | float32 | 小端 4 字节 IEEE-754 | 对应 XML float/real |
| `0x1a` | UTF-8 字符串 | u32 字节长度 + UTF-8 字节 | 无 NUL 结尾 |
| `0x20` | opaque | 固定 4 字节 | 常见日期/时间样式属性；布局/纪元未解 |
| `0x0d` | 字节 | 1 字节 | 解码器容纳；本批样本未观测到 |

### 3.3 property 与 db_change 记录形状

每条 `db_changes` 记录的公共身份字段（通过 XML 对齐确认）：

| 字段代码（raw） | 语义名 | 含义 | 常见线类型 |
|---|---|---|---|
| `yttd` | `dtty` | database_table_type | 紧凑字节 `0x11` |
| `inud` | `duni` | db_unique_id | `0x0f`（64-bit） |
| `ytrp` | `prty` | property（目标字段四字符码，大端打包） | `0x02` |
| `lvwn` | `nwvl` | new_value（新值；可为标量或嵌套 record/list） | 任意 |
| `srev` | `vers` | version | `0x12` |
| `iudr` | `rdui` | db_random_id | `0x01` |

- **property 编码**：目标字段名按 4 字符大端打包为 u32（例：`"Ssds"` → `0x53736473`）。
- `new_value` 内可继续嵌套 record/list；观测到的子字段包括操作码 `lsop`、子项序号 `indx`、子记录 `olvl` 等（raw 存储 `posl/xdni/lvlo`）。
- 多个同键 `(dtty,duni,prty)` 记录并不少见（子字段更新、列表操作）；处理规则见 [MULTI_FILE_SEMANTICS.md](MULTI_FILE_SEMANTICS.md)。

### 3.4 字符串与去重

- 直接字符串 = `0x1a + u32 长度 + UTF-8`。本地样本中重复文本直接内联，**未识别出显式字符串池/偏移表**（结论限定于已解出的树内；不排除格式存在其他去重机制）。
- 64-bit 值必须用任意精度整数保存（勿经 JavaScript Number/浮点转换）。

## 4. 样本覆盖与 XML 交叉验证（汇总）

本地 12 份编辑器数据样本（2–41 条 file records、27–10,309 条 db_changes）：

- 12/12 payload 完整消费至 EOF；头部声明的变更数与扁平记录表行数全部一致。
- 对有同版本编辑器 XML 的样本：全部 db_changes 行逐字段、逐值直接一致（如 10,309/10,309）；对仅有邻近版本 XML 的样本：配对区间内全部一致，少量新增记录无 XML 锚点可比。
- file records 在按对照 XML 学习到的字节枚举/字符串映射后结构与值均匹配。

## 5. 编码（records → DBC）

按本文规格反向写出即可：

1. 重写 18 字节头（首 u32、变更计数、保留位）。
2. 按 offsets 顺序写 files 前根属性与前缀索引词（紧凑排列、无间隙）。
3. 写 files 后根属性，再写一次 u32 变更计数。
4. 逐条写 `db_changes` 记录（`u32 field_count` + 字段）。
5. 整数用原宽度小端、float 用 float32、字符串用 u32 长度 + UTF-8、opaque 类型原样透传 4 字节。
6. 外壳：`03 01 "cbd." 06 00 00` + Zstd 帧（写侧可用不声明 content_size 的帧）。

已验证：对本地 12 份样本，"解码 JSON → 重编码 payload" 12/12 与源 payload **逐字节一致**；"重编码 + 重新解压解帧复用" 12/12 与源 `.dbc` 文件 SHA-256 一致。端到端（records → DBC → AFE 容器 → 解密 → 解码）回环亦通过（10,157 条 db_changes 逐值相等）。

**重要限制**：以上是结构/字节级回环验证；本仓库不附带任何游戏原文件，产物能否被游戏/官方赛前编辑器加载需用户在自有安装上自行实测。

## 6. 未解之处

- 头部首 u32 与保留位、根属性前缀索引词的语义。
- `0x04/0x13/0x18/0x20` 类型与日期 4 字节 opaque 的精确编码。
- `database_table_type` 数值到表名的全局映射；完整 4CC/别名字典。
- 大整数引用 ID 的生成/去重策略。

## 7. 复现说明

本仓库 `format-samples/generate_samples.py` 按本文规格合成一个最小合法样本（2 条 db_changes，字段形状取自本节所述公共身份字段），并用自带迷你读取器自检全量消费；样例说明见 `format-samples/README.md`。
