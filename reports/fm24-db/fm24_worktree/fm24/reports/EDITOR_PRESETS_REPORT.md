# FM24 编辑器赛事预设与命名模型报告

## 结论先行

1. **官方赛事预设库已成功展开**：只读解析 `data/sicomps/comps.dbc` 的 DBC v4/mode2 外壳后，偏移 8 的嵌套 resource-FMF 内有 **1,219 个 DBC 二进制成员**。`comps.txt` 的 1,178 条名称/branch 项全部与成员一一对应；另有 41 个 `fixtures_*.dbc` 辅助成员。它是可复用的官方比赛/规则数据素材库，但成员内部 DBC v4 字段流尚未完整语义解码。
2. **记录名称不是 `translation_id`**：对新俱乐部/赛事，最有证据支持的写法是把实际名称作为普通 XML `string` 字段的 `value`（俱乐部 `Cnam`、赛事 `cnam`）。`translation_id` 是 Editor 格式资源里 UI 标签/枚举文字的本地化 key，不是新记录名的值。
3. **本机有可用的基准文本索引，但没有可用的已翻译 LTF**：已从 Editor 格式资源与用户 `example.ltf` 建立 8,159 个 editor 相关 ID 索引。example LTF 有 382,342 个 `KEY` 与 307,185 个 `STR` 行，但所有 `STR` 都为空；因此可以查英文基准文本，不能称为已解出本地化语言包。
4. **生成器建议**：可先用 `comps_fmf_index.json` 选预设、用 `translation_index.json` 显示 Editor 字段标签；记录名写实际 `string` 值。暂不要直接生成/改写预设 DBC 的二进制内容，需先补齐 DBC v4 递归字段解码。

## 任务 A：`comps.dbc` 预设库

### 外层与展开结果（观测）

- 输入：`<steam-lib>\steamapps\common\Football Manager 2024\data\sicomps\comps.dbc`，1,427,001 bytes，SHA-256 `22d93af50ab1948bd60f5db3c2e40e28df2c4a8578b2a1ab98464d51f74635c0`；`comps.txt` 同目录只读。
- DBC 头：`03 01 "cbd."`，version=4、mode=2；偏移 8 起为 `02 01 "fmf." 08 00 00`。
- 内嵌 FMF 的 data base 物理偏移 34，目录签名偏移 1,407,009；目录为直接 Zstandard frame。成员也是直接 Zstandard frame（不是普通资源 FMF 常见的 u32 长度前缀块）。脚本分别校验目录边界、成员解压大小与输出路径。
- 共解出 **1,219/1,219 个 `.dbc`** 到 `reports/editor_presets/comps_fmf/`。名称/branch 匹配：`comps.txt` 1,178 条全部匹配到 DBC 成员；另外 41 个成员为 `fixtures_0.dbc`…`fixtures_40.dbc`。
- 所有成员均以 `03 01 "cbd."`、version=4 开始，但 mode 有多种：mode 1: 845，2: 53，3: 107，5: 1，8: 3，9: 41，10: 56，11: 56，12: 57。
- 成员主体不是 XML，而是 DBC 二进制流。自动索引了 4 字节反序 schema 字段码候选（例如常见 `pmoc` ↔ `comp`）；这是模式识别线索，不代表字段边界/语义已解析。`comps.txt` 末列数字按原样保存为 `listed_count`，其具体定义尚未确认。

### 对“新建赛事”预设的意义（观测 + 推断）

- **观测**：目录包含大量 `comp_<name>_<branch>.dbc`、`nation_<name>_<branch>.dbc` 等成员；名称和 branch 与 `comps.txt` 全部对齐，另有固定赛程辅助 DBC。因此这确实是 Editor 赛事/规则的官方预设资源集合。
- **推断**：它们能作为赛事结构的素材/模板来源，但在 DBC v4 mode 1/2/… 的内部编码解释完成前，不能安全地把成员当作 XML 或 JSON 对象编辑，也不能只改文件名就保证生成有效赛事。
- 索引中每项含原路径、偏移、压缩/解码大小、SHA-256、DBC header、字节前缀与 schema 四字符码候选。输出保留每个解压成员的原始 DBC 字节，便于后续字段解码和结构 diff。

### 交付物

- 可重跑：`python -I scripts/modding_editor_presets.py`
- 原始展开成员：`reports/editor_presets/comps_fmf/`
- 完整结构索引：`reports/editor_presets/comps_fmf_index.json`
- 格式背景：`reports/editor_fmf/DBC_FORMAT.md`（记录较新 DBC v5/v6 变体；本次另观测到一组 v4/mode1…12 预设成员，不能假设两者同一载荷规则）。

## 任务 B：名称字段与翻译

### 记录名称字段（schema 观测）

`reports/editor_schema/master.json` 的实体定义表明：

- club：`Cnam` Name、`Csnm` Short Name、`Csxn` Six Letter Name、`Cl3n` Three Letter Name、`Ca3n` Alternative Three Letter Name、`TCnn` Nickname、`TCht` Hashtag 均为 `string` 且标记 `is_language_field=true`；其中几个短名有 `max_length`。
- comp：`cnam` Name、`csnm` Short Name、`c3ln` Three Letter Name 同为 `string` 且标记为语言/客户端字段。
- 当前 8 个用户编辑器数据 tree 中没有 `translation` 节点，也没有实际 `Cnam`/`cnam` 新记录实例可供端到端复刻。因此“记录名用 string”是由 schema 类型、typed XML 的 `value` 形式和 UI 标签/记录值的区别共同支持的**高置信生成建议**，不是对未知多语言序列化流程的声称。

详见 [`editor_schema/NAMING_MODEL.md`](editor_schema/NAMING_MODEL.md)，其中列出字段表、XML 示意、置信边界及生成器接口建议。

### `translation_id → text` 可用覆盖

- 解析 `resources_modding/comp editor/comp editor/format/**/*.xml` 中的 translation 元数据：13,563 次引用、7,486 个不同 schema translation ID。
- 扫描用户 Documents `languages/example.ltf`：382,342 个 `KEY`、307,185 个 `STR`，0 个非空 `STR`。在 schema IDs 中，7,465 个存在 LTF `KEY`；本地能查到的是基准文本，不是已翻译目标语言。
- 索引总计 8,159 个 ID（schema IDs、EXE 枚举报告引用，以及 LTF 中带 editor 注释的独立 key）；每条保留 schema `value`、`KEY` 基准文本、`STR`（包括空值）、source 文件与引用上下文。
- 用户数据中的 `is_language_field=true` 5,440 次、`is_client_field=true` 3,418 次，都是保存文件里的重复元数据记录，不是 ID 映射。schema 的实体字段定义另有 56 个语言字段、192 个客户端字段。
- Documents `languages/` 当前只有 `config.xml` 与 102,735,281-byte `example.ltf`。游戏安装数据有 2300/2400 `lang_db.dat` 及 2330/2340/2430 `lang_update_db.dat`，外层标记为 `tad.`、偏移 8 嵌入 FMF。工作区已有 2400 语言库索引 352 项，已展开 338 项；样本含俱乐部/赛事/国家等数据库名称文本，但不是 `KEY-<translation_id>`/`STR-` UI 表。已观察字节中未出现这两类 LTF 标记，内部记录语法未完整解析。
- 对 EXE 枚举报告引用的 `291387`，本机 example LTF 的 key 文本是 `[%male#1-surname] Warning`；这与旧枚举报告归属的枚举语义有疑点，应视为未确认，不能直接用作赛事/阵型显示名。

机器索引：`reports/editor_presets/translation_index.json`。脚本：`python -I scripts/modding_translation_index.py`。

## 生成器接口建议

1. 在实体数据 XML 中填 `string id="Cnam" value="..."` / `string id="cnam" value="..."`；短名、简称分别填 schema 中对应字段。对 `max_length` 做校验，正确 XML 转义并保留 UTF-8。
2. **不要**把 Editor 格式资源的 `<translation translation_id="..." value="Name">` 当成实体记录名称，也不要把 `is_language_field` 元数据作为普通实体字段写入。
3. 需要额外语言时，暂只写被 schema 标记的实际字符串字段；不猜 `enGB` 等四字 locale tag、不发明 translation 子元素。待获得同版本多语言实体样本或完成格式静态验证后，再扩展 serializer。
4. 预设选择器可先用 `comps_fmf_index.json` 提供比赛/规则预设列表；实际新赛事组装要从既有 DBC 模板入手，内部 binary writer 需等 v4 流解码完成后再实现。

## 重跑、只读边界

```powershell
python -I scripts/modding_editor_presets.py
python -I scripts/modding_translation_index.py
```

输入游戏目录与用户 Documents 仅只读；全部新产物写入工作区 `reports/editor_presets/`、`reports/editor_schema/NAMING_MODEL.md` 和 `scripts/`。未启动游戏或 Editor。
