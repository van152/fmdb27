# FM24.3.0 球场字段批量工具

## 解析范围

`stadium_batch_2430.py` 读取本地 `.schema`，按编辑器字段定义生成目录与批量 XML 构建器：

- 球场数据库表类型：`21`（本地 `database ui/db record.xml`）；
- `.schema/client_db/client_db/table_21.dat` 头部记录数：**48,413**；
- 解析到 **61 个球场主字段定义**，另解析球场边、容量变更、别名列表中的 **19 个列表子字段**，总计 **80 项**；
- 其中 **49 个可作为 CSV 直接批量写入的标量字段**。另有数据库引用、复杂列表、只读及 TODO/debug 字段，均在字段目录里标注。

字段名、四字符属性码、属性整数、类型、枚举选项、上下限、可空、客户端/语言字段标记和编辑器页面位置均来自 `.schema/comp editor/format/`，没有按字段名猜测。

> 当前完成的是“可配置字段解析 + 批量变更 XML 生成”。**没有解码 `table_21.dat` 的 48,413 条球场实际记录、名称和 UID**；批量 CSV 的 `stadium_id` 需先从编辑器/已有数据来源取得。字段列表不是球场名单。

## 使用

刷新字段目录和空白模板：

```bash
python <workdir>/xml_edit/tool/球场/stadium_batch_2430.py
```

生成文件：

- `stadium_fields_2430.json`：完整字段目录，列表子字段嵌套在父字段下；
- `stadium_fields_2430.csv`：主字段和列表子字段平铺目录；
- `stadium_batch_template.csv`：批量修改模板，仅含可直接标量写入的字段。

在 CSV 中每行填一个球场，`stadium_id` 填数据库 UID（普通整数，不是乘过 4294967297 的 `db_unique_id`）。`stadium_name` 仅供人识别。字段留空代表不修改；示例：

```csv
stadium_id,stadium_name,Scpy,Sscy,Spty,Srrf
123456,Example Ground,50000,50000,1,true
```

在现有 FM XML 副本末尾追加变更，原始文件不覆盖：

```bash
python <workdir>/xml_edit/tool/球场/stadium_batch_2430.py --build <workdir>/xml_edit/tool/球场/stadium_batch_template.csv <workdir>/xml_edit/stadium_changes.xml --base <workdir>/xml_edit/0.12.xml
```

输出会复制 `--base` 文件并追加到 `db_changes`。脚本会分配不重复的 `db_random_id`、写入 table type 21 和 24.3 对应字段属性码；只有非空单元格会生成更改。运行前请先备份，并在 FM 编辑器里导入/验证生成结果。

## CSV 值格式和限制

- `integer` / `enum` / `short_distance`：整数；枚举按目录中的数字值填写。
- `boolean`：`true` / `false`，也接受 `1` / `0`。
- `real`：有限小数；上下限自动检查。
- `date`：`YYYY-MM-DD`。
- `string`：原样写入；球场名称用 `Snam`，不是显示用的 `dbnm`。
- `colour`：原样写入 `<colour>` 节点；颜色值格式仍应先用少量样本在编辑器验证。
- 数据库引用 `Scti`、`Sowi`、`Snbs` 尚需专用 XML 引用结构；可空字段用 `__NULL__` 清空，不能在 CSV 里直接写引用 ID。
- `alnm`、`Ssds`、`Scpc` 是复杂列表，不进入普通 CSV 模板。`Scpc` 在 schema 中标为 `todo`；`Ssds` 是 `debug_only`。列表子字段仍完整列入目录。
- `Shts` 至 `Shtl` 虽有数据库字段定义，但编辑器球场页面中的 Stands 区域被注释掉；`Sdcy`、`Shcc` 也不在标准详情字段列表中。目录保留并标注页面位置，批量写之前请单独验证。
