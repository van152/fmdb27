# FM27 全量配置数据层扫描报告

- 游戏目录：`<game-root>\Football Manager 27 v27.0.1`（只读）
- 扫描扩展文件：267；FMF：14
- 语义文档：901；关键字命中资源：512；错误：1
- FMF 成员解压后重新封装闭合由 `outer_roundtrip` 标记；JSB 按字节回编码闭合由 `roundtrip` 标记。
- XML 仅报告安全 XML 可解析及根元素/元素数，不宣称其业务 schema 已语义化。
- LTC、非 v4 DBC 和 EDT/LNC 中尚无证实解析器的内容保持 held/清单态。
- 当前没有指定早期 FM27 构建材料，因此不做版本差异结论；L4=0。

## 状态计数

- `decoded-fmf`: 13
- `fmf-container`: 1
- `held-partial-fmf-decode`: 1
- `held-unrecognized-format`: 1
- `held-unsupported-dbc-variant`: 36
- `text-source`: 194
- `xml-wellformed`: 21

## 输出

- `config_inventory.json`：档案及嵌套 FMF 成员清单/散列/解码状态。
- `decoded_semantics.json`：JSB、识别的 DBC AST 与 XML 概要。
- `keyword_screen.json`：训练/能力/声望/转会/财务/AI 等关键词筛查线索（不是结论）。
- `summary.json`：汇总及限制。
- `w3_fmf_jsb_xml_all.py`：可复跑脚本。
