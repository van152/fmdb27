# FM24 editor-data `details.aom` v4：格式与从零生成

## 结论

`_data/details.aom` 是 FMF 中独立的明文结构化成员（FMF 外层仍对它做 AES-128-CTR 包装）。13 个已解密样本全部是 AOM v4，明文长度 105–128 bytes；FMF 目录中的 `packed_size` 另含 40-byte envelope，因此对应 145–168 bytes。它保存的**档案显示名**与 FMF 目录根名 13/13 完全一致；不含可见的赛事名或 DBC 变更记录。

从零生成时，最小已观察结构为：固定头、handler 字符串、档案名、固定 sentinel、作者/配置标签字符串、13-byte trailer。`scripts/modding_editor_fmf_write.py --generate-aom` 已实现这个结构；它在内存中添入 `_data/details.aom`，不读取或复制任何原 AOM。格式字节结构和本地 round-trip 已验证；**官方 Pre-Game Editor / 游戏导入尚未实测**，所以未知尾部字段的业务含义不能冒称已验证。

## 格式

所有多字节整数均为 little-endian；字符串使用 `u32 byte_length + UTF-8 bytes`，没有 NUL terminator。

| 文件偏移 | 大小 | 已观察结构 | 语义/状态 |
|---|---:|---|---|
| `0x00` | 6 | `03 01 6d 6f 61 2e` | 固定签名；ASCII `moa.`（反向拼写 `.aom`） |
| `0x06` | 2 | `04 00` | u16 version=4 |
| `0x08` | 4 | 常见 `1f 00 00 00` | handler 字节长度=31 |
| `0x0c` | 31 | `LEAGUE_DATA_UPDATE_TYPE_HANDLER` | 固定 handler 类型字符串 |
| `0x2b` | 4 | variable | 档案显示名 UTF-8 byte length |
| `0x2f` | variable | variable | 显示名；13/13 与 FMF 目录根名完全相同 |
| name 后 | 10 | `00` × 10 | 固定零值区，字段意义未知 |
| name 后 + 10 | 16 | `ff` × 16 | 固定全 1 sentinel，字段意义未知 |
| 随后 | 4 + N | length + UTF-8 | 作者/配置标签；样例 `VAN♂`、`priority76`、`ENOCH` |
| 最后 13 bytes | 13 | `01 00 01 00 02 [u32le] 01 00 10 01` | 固定前后缀 + u32 候选 profile ID；未证明其业务含义 |

**长度公式：**`90 + len(display_name.encode("utf-8")) + len(author_label.encode("utf-8"))`。例：`世界0.26.2`（12-byte 名称）+ `VAN♂`（6-byte 标签）=108 bytes；`Stadium improvements`（20）+ `priority76`（10）=120 bytes。

变量偏移按字符串长度递增；上表 `0x2b/0x2f` 是 handler 31 bytes 的常规固定起点。生成器不硬编码可变名称偏移。

## 样本证据与语义边界

- 13 个明文 AOM 都符合相同的 v4 字节结构，未见额外压缩或内部字符串池。
- 显示名与 archive root 13/13 相等，因此它关联的是 **FMF 档案名**，不是 DBC 内某个 competition 名称。
- 11 个常规用户档案都带标签 `VAN♂` 与 trailer u32 `0x34eb2875`；另两个样本分别是 `priority76 / 0x044883db`、`ENOCH / 0x344ea3af`。标签与 u32 成对变化，**推测** u32 是作者/配置档案 ID；未映射为 DBC/赛事 ID，也未确认该值是否必须唯一。默认生成器使用频繁出现的样本对 `VAN♂ / 0x34eb2875`，并允许调用者覆盖。
- `01 00 01 00 02`、10 个零、16 个 `ff`、`01 00 10 01` 的底层类型/业务意义尚未知。工具按实测常量原样输出和校验，不把它们解释成日期、GUID 或数据库字段。

## 生成器接口

最小输入目录只需放待打包的 DBC 与 JPEG，不需要预先创建 `_data/details.aom`：

```powershell
python -I scripts\modding_editor_fmf_write.py `
  --input-dir reports\editor_fmf\generated\aom_from_zero\input `
  --output reports\editor_fmf\generated\aom-from-zero.fmf `
  --root-name AOM-from-zero `
  --generate-aom
```

`--generate-aom` 在内存中新增 `_data/details.aom`；显示名必须等于 `--root-name`（13/13 样本如此），`--aom-name` 只可用于显式断言同一名字。作者标签/ID 默认为 `VAN♂` / `0x34eb2875`，可用 `--aom-author`、`--aom-profile-id` 覆盖。既有 `_data/details.aom` 与 `--generate-aom` 并用会报错，不会静默覆盖。

写入器在自解密 round-trip 时还会解析每个 `.aom`，验证 version、handler、长度、UTF-8、sentinel、trailer 边界，并把字段值写入 verification manifest。这个检查是结构自洽，不是官方编辑器的合法性判定。

## 从零三成员 smoke 验证

产物：`reports/editor_fmf/generated/aom-from-zero.fmf`，1,092 bytes。输入目录是新建的 `reports/editor_fmf/generated/aom_from_zero/input/`：

- `seed.dbc`：由同一 smoke 根目录下 `source.xml` 的极小 XML 骨架 `<record><list id="files" /></record>` 生成。测试用 serializer 把空 `files` list 映射到已观察的 DBC 根字段 `self`，payload 为 32 bytes；这只是最小烟测，不是通用 XML→DBC 编码器。
- `data update.jpg`：Pillow 从 16×16 RGB 像素新生成，633 bytes。
- `details.aom`：没有输入文件；由 `--generate-aom` 按本报告结构新建，109 bytes，display name=`AOM-from-zero`。

验证结果：写入器读取并自解密 **3/3** 成员，archive 路径集合一致且逐字节相等；AOM parser 成功读出 v4 / 显示名 / `VAN♂` / profile-ID 候选。随后独立运行 `modding_editor_fmf_crypto.py --extract`，JPEG 完整 Pillow 解码；再用 `modding_decode_dbc.py` 解出的 DBC payload 为 **32/32 bytes 完整消费**（0 files、0 db_changes）。验证 JSON：`reports/editor_fmf/generated/aom-from-zero.fmf.verification.json`；解密结果位于 `reports/editor_fmf/decrypted/AOM-from-zero/AOM-from-zero/`。

全量从零重建（最小 XML→DBC smoke、生成 JPEG、写入自造 AOM、打包、解密并解码）的可重跑入口：

```powershell
python -I scripts\modding_editor_fmf_aom_smoke.py
```

该脚本只编码空 `<list id="files" />` 这一种 DBC smoke skeleton，不是通用 XML→DBC 编码器。也可对已生成的输入目录单独重跑写入、解密、DBC 解码：

```powershell
python -I scripts\modding_editor_fmf_write.py --input-dir reports\editor_fmf\generated\aom_from_zero\input --output reports\editor_fmf\generated\aom-from-zero.fmf --root-name AOM-from-zero --generate-aom
python -I scripts\modding_editor_fmf_crypto.py reports\editor_fmf\generated\aom-from-zero.fmf --extract
python -I scripts\modding_decode_dbc.py reports\editor_fmf\decrypted\AOM-from-zero\AOM-from-zero\seed.dbc --output-dir reports\editor_fmf\generated\aom_from_zero\decoded_from_fmf
```

**验收边界：**这里的“XML→DBC”仅指可复现的空 `files` XML smoke fixture；没有宣称实现通用 XML→DBC 转换。容器、AOM 结构、JPEG 解码、DBC 自解码全链通过；FM24 / Pre-Game Editor 实际加载未测试。
