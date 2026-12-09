# FM24 `.dbc` 格式：外壳与 `chcd` payload 阶段性解码

状态：编辑器数据 DBC 的容器外壳与 `chcd` payload 记录树已解码。**12/12 个 `dbc_expanded/*.dbc` 样本均完整消费至 EOF，header 声明的数据库变更数与 payload 表记录数一致。**对可用的同 stem XML 树以及最近版本 XML 做了字段/值交叉验证。仍未解开的部分（见末节）按 raw wire 值保留，不把推断写成定义。

## 1. DBC 外壳

本批 editor-data `.dbc` 常见格式：

```text
03 01 63 62 64 2e 06 00 00 | Zstandard frame
      "cbd."       v=6 mode=0
```

| 偏移 | 大小 | 观察/解释 |
|---|---:|---|
| `0x00` | 2 | `03 01`，DBC 头标记/版本前缀；内部意义未完全确定 |
| `0x02` | 4 | ASCII `cbd.` |
| `0x06` | 2 | 小端 DBC 版本；本批 editor-data 为 6 |
| `0x08` | 1 | 模式；本批 editor-data 为 0 |
| `0x09` | 剩余 | Zstandard frame，解压后为自定义 `chcd` payload |

其他 DBC 外壳变体仍然存在，不能把上表推广到所有 FM DBC：

- `data/sicomps/comps.dbc`：版本 4、mode 2，后面嵌套 `fmf.` 资源容器。
- `2430/dbc/permanent/*.dbc`：版本 6、mode 1，40-byte AES-128-CTR envelope 后为 Zstd，部分样本在 Zstd 前另有 4-byte 前缀。
- 部分永久 DBC：版本 5、mode 0，偏移 9 为 zlib。

这些外壳探测结果见 `dbc_probe.json`。游戏目录只读。

## 2. `chcd` 顶层结构与记录树

解压 payload 开头示例（`世界0.26.2.dbc`）：

```text
08 00 00 00 63 68 63 64 01 18 ad 27 00 00 00 00 ...
└─ u32=8   "chcd"   └─ row-count marker 0x18; u32=0x27ad=10,157; reserved u32=0
```

观察到的顶层组织：

1. `u32` 头字段（本批值 5–8）；它与 payload 内容变化，但确切语义未定，解码器命名为 `root_count_or_version_word`，不假定它是版本号。
2. ASCII `chcd`。
3. `01 18` 后的 `u32` 是**数据库变更记录数**：在 12 个 payload 中都与末尾扁平记录表数量相等；后续 `u32` reserved 在样本中为 0。
4. 根属性区包含 `record`/`list` 和标量。`self` 是与 XML `/list[files]` 对齐的文件记录列表；世界样本含 13 条，China 样本含 7 条。部分根属性前出现额外 `u32`（如 24、14），已保留为 `root_prefix_indices`，含义未确认。
5. 文件列表后还有版本/描述/标志/规则元数据等根属性；随后再出现一次与 header 相同的 `u32` 变更计数。
6. 每条 `db_changes` 记录以 `u32 field_count` 开始，后接该记录的有序字段键值对。`世界0.26.2` 有 10,157 条变更记录，字段数分布：6 字段 7,476 条、7 字段 2,444 条、8 字段 231 条、9 字段 6 条。

每个 record/list 的边界是显式的：wire type `0x0a` 为 record，后跟小端 `u32` 字段数；`0x0b` 为 list，后跟小端 `u32` 项数。record 字段按顺序存储为“字段代码字节 + 类型化值”；list 存储顺序项。`dbc_decoded/世界0.26.2.json` 保存了全部根属性、13 条 file records 和完整的 10,157 条 db-change records，包括每个节点的 payload offset。

### 记录字段对照例

`世界0.26.2` 的第 1 条数据库变更记录含 6 个字段。按与 XML 共同记录的顺序和上下文对齐，字段代码对应关系为：

| DBC 字段代码（raw） | 常见反序候选 | XML 字段 | 示例值/类型 |
|---|---|---|---|
| `yttd` | `dtty` | `database_table_type` | compact byte `10` |
| `inud` | `duni` | `db_unique_id` | 64-bit `472446402670` |
| `ytrp` | `prty` | `property` | u32 `1315861616` |
| `lvwn` | `nwvl` | `new_value` | 嵌套 record，4 个字段 |
| `srev` | `vers` | `version` | u16 `3569` |
| `iudr` | `rdui` | `db_random_id` | int32 `848684353` |

`new_value` 中继续出现 record/list/标量：示例含 `id` 的 u32、`value=18`、`lsop=1`，以及 `olvl` record；其中 `ratio=-2` 的 wire byte 为 `0xfe`，嵌套 `nation` record 内含 `Nnat` 64-bit 值。对应 XML 的第一个共同 db-change record 可在 `reports/editor_data/世界0.26.1.fields.json` 的 `/list[db_changes]#8/record` 及后续字段 path 中核对。

这里的字段名映射是用对应 XML 的记录次序、结构和值对齐得到的**观察映射**，不是一个已恢复的全局字段字典。12 个完整解析样本里的 field key 均为 **4 bytes**（包含 `  di` 这样的空格填充）；部分可反序得到 XML ID（例如 `DIBD`→`DBID`、`pmoc`→`comp`、`frev`→`verf`），更多是缩写/别名（如上表），不能一律机械反序。

## 3. 类型和值编码观察

每个值以 `01 <type-byte>` 起始。以下宽度由完整消费 payload 和 XML 锚点交叉验证；标成“候选/未解”的保留原始值，不外推语义。

| type byte | 当前解码 | wire 内容 | 置信度/备注 |
|---|---|---|---|
| `0x00` | null | 无 payload | 与 XML `null` 节点相符 |
| `0x01` | int32 | 小端 4 字节 | 与 XML integer 值相符；部分 4-byte 值同时呈 ASCII FourCC 候选 |
| `0x02` | uint32 | 小端 4 字节 | 与 XML unsigned/id 值相符；4-byte ASCII 候选需按字段语义解释 |
| `0x03` | boolean | 1 byte，0/非 0 | 与 XML boolean 对齐 |
| `0x04` | opaque 4 bytes | 固定 4 字节 | 在工农杯样本出现；含义未解，原始 hex 透传 |
| `0x0a` | record | u32 字段数 + 有序字段 | 已用于递归树解析 |
| `0x0b` | list | u32 项数 + 有序值 | 已用于递归树解析 |
| `0x0d` | opaque4（语义未解） | 4 bytes | Stadium improvements 官方语料中仅观察到 3 次；边界证据确认其占 4 bytes，按 raw hex 透传。12 份用户语料中未出现 |
| `0x0f` | 64-bit little-endian | 8 字节 | 常承载 large/数据库 ID；类型语义仍以字段上下文判定 |
| `0x11` | compact byte | 1 byte | 常见于 enum/小整数；按 XML integer 的样例，`0xfe/0xff` 分别对应 `-2/-1`，因此有上下文相关的 int8 解释；不代表所有值都是 signed |
| `0x12` | uint16 | 小端 2 字节 | 示例 `version=3569` |
| `0x13` | byte | 1 byte | 在英格兰样本出现；看起来像索引/枚举值，未解 |
| `0x15` | u32 | 小端 4 字节 | 仅少量观察，可能是小值 large 的紧凑表示；未普遍验证 |
| `0x18` | u64 | 小端 8 字节 | China 样本少量出现；语义未解 |
| `0x19` | IEEE-754 float32 | 小端 4 字节 | 与 XML float/real 样例相符，例如 `90.0`、`45.0` |
| `0x1a` | UTF-8 string | u32 字节长度 + 原始 UTF-8 bytes，无额外 NUL | 与 XML string 对齐 |
| `0x20` | opaque 4 bytes | 固定 4 字节 | 日期/时间打包：`u32 = 2*year<<16 \| 闰年感知 day_of_year<<8 \| time_code=(分钟-345)/15`（2,187 个日期元素验证，月份 1 基；证据见 [../FMEDIT.md](../FMEDIT.md) 与 [../editor_presets/DATE_BASE_VERDICT.md](../editor_presets/DATE_BASE_VERDICT.md)）；JSON 仍保留 `raw_hex` 供透传 |

`0x0d` 在早期假设中曾按单字节处理；官方 Stadium improvements 的 3 个例子显示其实际承载 4-byte opaque 值，decoder/writer 已按 raw bytes 保留。其语义（有符号整数、浮点或其他编码）尚未由这些样本单独确定。`int32/uint32` 的 ASCII candidate 只是对其 4-byte little-endian 表示做可打印字符检查；不能据此把任意数字改写成字符串。

## 4. 字符串、字段 ID 与去重

- 直接字符串使用 `0x1a + u32 length + UTF-8 bytes`。`世界0.26.2` 中观察到 1,839 个此类 string 值、1,200 个不同文本值；199 个文本重复出现，合计有 639 次重复 occurrence。重复值是直接内联的观察，不证明存在字符串池。
- 12 个 payload 中**没有确认出独立全局字符串表/offset table**。枚举/字段 ID 可能用紧凑数字、4-byte code 或其他未解编码，因此结论限定为“当前解出的树内未识别出显式字符串池”，不是证明整个格式没有去重机制。
- 字段代码原样保存在 JSON 的 `field_code_raw`/`field_code_hex`；`field_code_reversed_candidate` 仅作检索帮助。匹配 XML 时使用记录上下文，不把代码直接当 XML ID。
- 64-bit 值用 Python arbitrary-precision integer 保存；不要经 JavaScript `Number`/浮点转换。

## 5. 样本覆盖与 XML diff 验证

| DBC payload | bytes | file records | db_changes | 是否完整消费 |
|---|---:|---:|---:|---|
| `世界0.25` | 708,954 | 13 | 9,375 | 是 |
| `世界0.25a` | 703,451 | 13 | 9,348 | 是 |
| `世界0.26` | 705,162 | 13 | 9,352 | 是 |
| `世界0.26.1` | 759,895 | 13 | 10,058 | 是 |
| `世界0.26.2-test` | 770,809 | 13 | 10,157 | 是 |
| `世界0.26.2` | 770,771 | 13 | 10,157 | 是 |
| `世界0.3` | 770,809 | 13 | 10,157 | 是 |
| `世界0.3.1` | 786,668 | 13 | 10,296 | 是 |
| `世界0.3.2` | 788,124 | 13 | 10,309 | 是 |
| `中国入欧洲` | 104,951 | 7 | 217 | 是 |
| `工农杯` | 4,841 | 2 | 27 | 是 |
| `英格兰入欧+无劳工证+12-5` | 217,366 | 41 | 11 | 是 |

XML 对照的具体结论：

- **世界0.26.2 的同版本 XML 没有出现在当前工作区输入。** `reports/editor_data/index.json` 只含 8 个 XML；本机 editor-data 与备份搜索也未找到 `世界0.26.2.xml`。因此不能声称完成“世界0.26.2 XML vs DBC”的全文件同版本 diff。
- 最近可用锚点 `世界0.26.1.xml` 有 10,053 条 `db_changes`；与 `.26.2.dbc` 按次序配对的前 **10,053/10,053 条记录逐字段、逐值直接一致**，另有 **104 条 DBC 记录没有 XML 锚点可比**。同 stem 的 `世界0.26.1.dbc` 有 10,058 条，前 10,053 条同样逐字段一致，另多 5 条。故本次验证了 DBC 数据库变更行的结构/类型/数值解析，但不据此推断 104/5 条额外记录的语义。
- **世界0.3.2**：DBC 与同 stem XML 均有 10,309 条 db_changes，10,309/10,309 条记录直接值比较一致；13 条 file records 在按对齐 XML 样例学习到的字节 enum/字符串映射后结构和值均匹配。
- **中国入欧洲**：DBC 与 XML 均有 217 条 db_changes，217/217 条记录直接值比较一致；7 条 file records 经同样的上下文映射后结构和值均匹配。
- `.26.1` DBC 与 `.26.1.xml` 的 file records 并非全树相同（schedule 时间等值有差异）；同 stem 不等于保证文件内容是同一保存状态。路径、逐字段映射、原始值及最多 80 条差异样例保存在各 DBC JSON 的 `xml_validation`，索引汇总见 `dbc_decoded/index.json`。

“经映射匹配”只指同一份对照树中观察到的字节值↔字符串值映射（如 byte enum 或标志串），不是官方 enum 定义或运行时合法性证明。数据库变更记录的上述 100% common-row 结果是直接数值/结构比较，并不依赖这种字符串映射。

## 6. 尚未解出的部分与复现

仍未确认：header 首个 u32 和 root prefix indices 的意义；`0x04/0x13/0x18` 的完整语义（`0x20` 日期打包已解，见上表）；`database_table_type` 数值到表名的全局映射；完整 4CC/别名表；大整数引用 ID 的生成/去重策略；无同版本 XML 的 .26.2 额外 104 条记录如何对应具体 XML 编辑（.26.2 仅与 .26.1 的 10,053 条前缀可比）。

```powershell
python -I scripts\analyze_editor_dbc.py --extract-expanded
python -I scripts\modding_decode_dbc.py
```

输出：

- 完整有序记录树：`reports/editor_fmf/dbc_decoded/<payload stem>.json`（含 `世界0.26.2.json`）
- 12 个 payload 的完整消费、类型计数、XML 对齐和记录数索引：`reports/editor_fmf/dbc_decoded/index.json`
- parser 只在工作区写入 `dbc_expanded/` 与 `dbc_decoded/`；不会写用户 Documents 或游戏目录。

## 7. 编码：records JSON → `cbd.` DBC

新增 `scripts/modding_encode_dbc.py`，把 `dbc_decoded/<stem>.json` 中的**有序 record tree**重新编码为 DBC payload，并包装成 `03 01 "cbd." 06 00 00 + Zstd frame`。编码器按 raw `field_code_hex`、wire type、record/list 个数和 JSON 顺序写回；整数使用原宽度与小端序，float 用 float32，字符串使用 u32 byte length + UTF-8，`0x04`/`0x20` opaque 值按原始 4-byte hex 透传。root prefix indices 按 decoder 保存的 offset 插回；database table count、每条 field count 重新写出。

### 回环验收

```powershell
python -I scripts\modding_encode_dbc.py --output-dir reports/editor_fmf/dbc_encoded/canonical
python -I scripts\modding_encode_dbc.py --output-dir reports/editor_fmf/dbc_encoded/byte_exact --reuse-source-frame
```

**12/12 样本都通过记录树逐字段、逐值比较；12/12 重建 payload 与输入 payload 字节完全一致；没有字段只能降级为记录级比较。**其中 `工农杯` 的 `0x04` 是容易误解的例子：它实际占 4 个 opaque bytes，现已原样透传，不能当 1-byte integer。验收索引分别在两个输出目录的 `index.json`。

外层 Zstandard 压缩不是记录模型本身，且同一 payload 可有多种合法压缩表示：

- `canonical/` 默认重新压缩（level 10、无 content-size、写 checksum）。解压后 payload/record tree 与输入精确相同，但重新压缩的 DBC 文件字节与原文件不同：**canonical mode 整文件 exact 为 0/12**。例如 `.26.2` 的 canonical `.dbc` 为 95,270 bytes，原件为 95,265 bytes。
- `--reuse-source-frame` 模式先由 JSON 重建 payload，再验证内嵌原始 Zstd frame 解压结果与该 payload **逐字节相同**，通过后才复用这段 opaque frame 和原 9-byte DBC 头。该模式得到 **12/12 整个 `.dbc` 文件 SHA-256 与原文件相同**。
- 为支持这个**仅压缩层的无损复现**，每个 decoded JSON 的 `source.original_container` 带有 9-byte header、原 Zstd frame base64、SHA-256 和源路径。它不是记录数据；改动 records 后若重建 payload 不同，`--reuse-source-frame` 会拒绝复用。独立 records→新压缩 DBC 使用默认 canonical mode。

### 端到端：records → DBC → AFE FMF → decrypt → decode

已用 `世界0.26.2.json` 的 records JSON 生成 canonical DBC，再与原 JPEG/AOM 成员一起打包：

- DBC：`reports/editor_fmf/dbc_encoded/canonical/世界0.26.2.dbc`
- AFE FMF：`reports/editor_fmf/generated/世界0.26.2-records-roundtrip.fmf`
- 全链路机器验收：`reports/editor_fmf/generated/records-to-fmf-verification.json`

本地读取器读取 FMF 3 个成员并逐字节解密，DBC 随后完整解压/解码；10,157 条 db_changes 的 record tree 与输入 JSON 相等，解码消费 770,771/770,771 bytes。AFE 成员 byte differences=0。**这只是本地结构及 round-trip 验证，未由 FM24 或 Pre-Game Editor 实际加载；游戏/编辑器加载验证仍需用户实测。**
