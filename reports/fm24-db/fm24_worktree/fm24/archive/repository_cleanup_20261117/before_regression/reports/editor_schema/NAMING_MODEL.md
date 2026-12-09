# FM24 编辑器数据命名与翻译模型

## 结论先行

- **新俱乐部/赛事的记录名，生成器应把实际名称写成普通的 XML `string` 字段值**：俱乐部 `Cnam`，赛事 `cnam`；短名、缩写等也各自写入相应字符串字段。当前证据不支持把记录名编码成 `translation_id` 引用。
- **`translation_id` 出现在编辑器格式资源的 UI/字段标签元数据中**，例如“Name”字段标签；它是本地化字符串资源的 key，不是俱乐部/赛事名称，也不是数据库字段代码。
- `is_language_field=true` 表明字段具有语言相关属性，但本机用户数据没有提供一个实际新俱乐部/赛事的完整多语言 XML 样本，也没有发现可用的非空本地化语言包。多语言值的 XML 扩展形态/语言回退顺序仍未证实；生成器不应自行发明 locale 属性或嵌套 `<translation>`。

## 证据与边界

### 1. 用户编辑器数据 XML：字段值直存，当前样本没有 `translation` 节点

观察 `reports/editor_data/*.tree.json`（由本机 8 个用户 XML 静态解析得到）：

- `translation` 标签：**0**；带 `translation_id` 属性的此类节点：**0**。
- `string` 标签：9,523 个。现有数据以类型化节点保存值，例如 `<string id="..." value="..."/>`；值在 `value` 属性，不是以 translation key 替代。
- `is_language_field=true` 出现 5,440 次，`is_client_field=true` 出现 3,418 次。这些是保存数据中的字段/数据库变更元数据记录，分散在多个文件和重复记录中，**不是 5,440/3,418 个唯一名称字段**。
- 当前样本里没有一个可用来直接复刻的新增 club/comp 实体记录，因此“新名称字段应如何写”还要结合 schema 类型推断；不能把没有观察到的多语言序列化形式说成已验证事实。

样本中 488 个四个 ASCII 字母的 `string` 值只有 27 种，主要是 `home`、`none`、`leag`、`comp` 等代码/枚举值；没有证据表明它们是 `enGB`/`zhCN` 一类 locale 标识。四字符数据库字段代码（如 `Cnam`、`cnam`）与语言代码是不同概念。

### 2. Schema：记录名称字段为普通 `string`，同时标记为语言/客户端字段

来源：`reports/editor_schema/master.json` 的实体定义，以及原始资源 `resources_modding/comp editor/comp editor/format/database/{club,comp}.xml`。

| 实体 | 字段代码 | 字段名 | schema 类型 | `is_language_field` | `is_client_field` | 限制 |
|---|---|---|---|---|---|---|
| club | `Cnam` | Name | string | true | true | — |
| club | `Csnm` | Short Name | string | true | true | 25 |
| club | `Csxn` | Six Letter Name | string | true | true | 6 |
| club | `Cl3n` | Three Letter Name | string | true | true | 4 |
| club | `Ca3n` | Alternative Three Letter Name | string | true | true | 4 |
| club | `TCnn` | Nickname | string | true | true | — |
| club | `TCht` | Hashtag | string | true | true | — |
| competition | `cnam` | Name | string | true | true | — |
| competition | `csnm` | Short Name | string | true | true | — |
| competition | `c3ln` | Three Letter Name | string | true | true | — |

在 32 个实体的 schema 中有 56 个语言字段定义、192 个客户端字段定义；这是 schema 字段定义计数，与上面的用户数据节点出现次数不是同一口径。

### 3. `translation_id` 的真实上下文：UI 标签查表

原始编辑器格式 XML 中可见如下形式（示意）：

```xml
<translation id="name" translation_id="229689" type="use" value="Name" />
```

这类元素位于 `comp editor/format` 的实体/规则组/枚举定义中，作用是给 Editor UI 的字段名、枚举项等提供可本地化显示文本。`value="Name"` 是资源 XML 中可读的基准文本；本索引 `reports/editor_presets/translation_index.json` 将其与 LTF 的 `KEY-229689` 对照为 `Name`。其它例子：`292684 → Short Name`、`292978 → Six Letter Name`、`540064 → Alternative Three Letter Name`。

此处的 `id="name"` 是该资源节点属性名，`translation_id` 是数值文本 key。它们都不等同于数据库记录的 `Cnam`/`cnam` 字段代码或该字段的实际值。格式 XML 中 translation 节点的 `value` 不能照搬为用户记录的名称编码。

### 4. 本机语言资源能提供什么

- 用户 Documents 的 `languages/` 目录只有 `config.xml` 与 `example.ltf`。`example.ltf` 声明 `LANGNAME: Example Language`，有 382,342 个 `KEY-...` 行和 307,185 个 `STR-...` 行，但全部 STR 值为空。它提供可用的英文基准文本，不是实际安装的已翻译语言包。
- 编辑器格式 XML 有 13,563 个 `translation` 出现、7,486 个不同的 schema translation ID；其中 7,465 个在 example LTF 找到 `KEY`。索引总计 8,159 个 ID：除 schema ID 与 EXE 枚举报告引用外，还补入了 671 个 LTF 中带 editor 注释的独立 key。本地没有任何非空 LTF 翻译值。未命中的 key 不影响直接使用 schema XML 的 `value`。
- 游戏 `data/database/db/*/*/lang*.dat` 是 `tad.` 外壳、偏移 8 起内嵌 FMF 的数据库资源。工作区既有的 2400 语言库索引列 352 项，当前展开目录有 338 项。样本含 `Algeria`、`Jupiler Pro League` 等数据库字符串，扫描到的展开字节没有 `KEY-`/`STR-` 标记；它们是数据库内容资源，不是已解码的 Editor UI `translation_id`→文本目录。其记录字段语法尚未完整解出。

此外，EXE 枚举报告中的个别 translation ID 与本地 LTF 基准文本存在语义疑点（例如报告把 `291387` 归于一个枚举默认项，而 LTF 的 KEY 文本是 `[%male#1-surname] Warning`）。不要在没有独立验证前把此类枚举 ID 当作已确认名称。

## 生成器接口建议

### 首选序列化

新俱乐部按 schema 字段代码输出类型化字符串字段，赛事同理：

```xml
<!-- 字段形态示意；此片段不是完整的 FM XML 根/record 模板 -->
<string id="Cnam" value="Northbridge FC" />
<string id="Csnm" value="Northbridge" />
<string id="Csxn" value="NORTHB" />
<string id="Cl3n" value="NFC" />
```

```xml
<string id="cnam" value="Northbridge Premier Division" />
<string id="csnm" value="Northbridge Premier" />
<string id="c3ln" value="NPD" />
```

使用 XML serializer 写属性值并保留 UTF-8；按 schema 的 `max_length` 约束检查短名/缩写。实际字段 id 大小写须保持 schema 原样。以上样例只示意字段编码，不替代已有 XML 模板中的完整根结构、记录 ID、数据库引用及必需字段。

### 不要这样做

- 不要把记录名写成 `<translation translation_id="...">`，也不要把 `translation_id` 写进 `Cnam`/`cnam` 的 `value`。
- 不要把 `is_language_field`、`is_client_field` 当作普通 club/comp 名称字段写入实体记录；它们是 schema/变更描述元数据。
- 不要仅凭四字符字段代码猜语言；目前数据没有确认 locale 字段编码或多语言 XML 字段约定。

### 对多语言需求的安全降级

先写一个实际名称到 schema 标记为语言字段的普通 `string` 字段（例如 `Cnam`/`cnam`），其它语言文本留空/不生成，而不是伪造 translation ID。若生成器必须写入多语言变体，应等待同版本真实 Editor 导出的多语言实体样本或从格式/运行时代码中进一步确认其语言键、字段顺序和回退规则，并把该格式作为单独的 serializer 扩展。

## 可复现

```powershell
python -I scripts/modding_translation_index.py
```

输出：`reports/editor_presets/translation_index.json`。原始资源 XML、用户 Documents 与游戏目录均只读。
