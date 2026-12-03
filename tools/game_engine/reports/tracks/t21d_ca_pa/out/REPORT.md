# FM27 CA/PA：已证实的数据字段与原生侧边界

## 结论摘要

- `editor.fmf` 明确列出球员 CA/PA 字段：`PCAB`（整数，0–200）与 `PPAB`（整数，默认 0、−100–200）。`non player.xml` 对应 `Ncra`（0–200）与 `Npta`（−10–200），但记录标记为 `todo=true`。这些是**编辑器格式定义**，不是对数据库记录值的解码。
- 球员 `PATL`（All Attributes）列表含 `valu` 属性值、`weig` 实数权重字段；XML 提示该权重表示属性对 CA 的贡献。此外定义 14 个位置权重调试字段（`WeGK`…`WeST`，类型 string、`debug_only`），但 XML 没有权重数值。
- 原生 `0x04C2C810–0x04C2D2CB` 是配置/名称注册和位置名容器初始化，不是评分公式：现场反汇编得到 34 条字符串引用（包括 `attribute_score`、`ability_window`、`mean` 及 14 个位置名），函数中没有标量浮点算术指令。
- `attribute_score` 槽 `0x58DBEF0` 在全 DLL 函数表指令扫描中只有初始化写入点 `0x04C2C934` 的直接 RIP 相对引用；因此本轮没有找到其直接计算/读取实现。此结论不排除寄存器别名、指针或运行时查表。
- CA/PA 公式、权重数值、星级换算、人员记录中 PCAB/PPAB 字节偏移均**未定位，明确留白**。未把字符串长度或排序键误报成位置 ID。

## 1. 数据侧证据

只读解析 `shared/data/editor.fmf`（206,656 B，106 个 XML 成员；与 T09 清单一致），检索解压成员：

| 成员 | 字段 | XML 定义 |
|---|---|---|
| `editor/format/database/player.xml` | `PCAB` | Player - Current Ability；integer，min 0，max 200；约第 17–25 行 |
| 同上 | `PPAB` | Player - Potential Ability；integer，default 0，min −100，max 200；约第 67–76 行 |
| 同上 | `PkCA`、`PkPA` | Peak CA/PA；integer，default 100，min 1，max 200，optional、debug_only |
| `editor/format/database/non player.xml` | `Ncra`、`Npta` | Non Player CA 0–200、PA −10–200；两个 record 均 `todo="true"` |
| `editor/format/database/official.xml` | `Ocra`、`Opta` | Official CA/PA，integer，0–200 |

`player.xml` 的 `PATL` 列表定义 36 个嵌套字段。其中 `valu` 为 attribute；`weig` 为 real、只读，提示原文为 “How much this attribute contributes to a player's Current Ability”。另有 14 个位置权重字段：`WeGK, WeDL, WeDR, WeDC, WWBL, WWBR, WDMC, WeML, WeMR, WeMC, WAML, WAMR, WAMC, WeST`；它们是 `string` 且 `debug_only=true`，字段 schema 不包含实际权重值。

T17 `tracks/t17_db2700_records/out/REPORT.md` 明确说明 `basic_people_db.dat` 属性块仅保留原始 hex，未解释字段语义；T12/T17 目前不能提供 PCAB/PPAB 的记录级值或偏移。故 XML schema 不能据以声称已解码某个球员 CA/PA。

## 2. 原生侧静态证据与更正

`0x04C2C810` 的函数边界为 `0x04C2C810–0x04C2D2CB`（2,747 B）。反汇编引用集合由脚本现场从 DLL 重建；其中注册字符串包括 `current_ability`、`attribute_score`、`attribute_window`、`ability_window`、`distribution_type`、`mean`、`variance` 等。字符串绑定到全局槽，例如 `attribute_score` 写入 `0x58DBEF0` 的指令为 `0x04C2C934`。

函数调用构成以取名/容器构造为主：`0x035D1C80`×2、`0x03585850`×18、`0x0012C9F0`×14、`0x04C0F290`×14、`0x04C198F0`×1；另有释放、守卫调用。全函数体未见 `addss/subss/mulss/divss` 或对应 `sd` 标量算术。

**更正此前的疑似位置编码：** `0xA/0xE/0xD/...` 与位置字符串的 ASCII 字节长度一致；`0x04C2C810` 将相同长度作为 `0x0012C9F0` 的参数，字符串对象头也写入长度。它们不是已证实的位置 ID。容器插入时，`0x04C0F290` 把 descriptor 首 DWORD 复制到节点 `+0x20`；`0x04C0F380` 比较该键。14 个 descriptor 键为 `1,4,8,0x10,...,0x4000`，与上述字符串长度不同。`0x04C0F550` 执行节点链接/平衡操作。其键的领域语义及各字符串所对应的官方位置编码未证实，报告不赋义。

对 144,876 个异常表函数范围进行指令解码（共 18,904,048 条指令；略过超出扫描上限的异常区间），对 `0x58DBEF0` 的直接 RIP 相对引用仅发现初始化处 `0x04C2C934`。这是**直接寻址扫描结果**，不排除间接寻址路径。

## 3. 相关 CA/PA 名称的使用边界

- `0x012B1090` 引用 `use_current_ability`、`use_potential`、`domestic_average_rating`、`ignore_condition`，读取/评估规则条件；直接 callers 包含 `0x012B32D0`、`0x0134AA50`、`0x027A4AE0`、`0x027A8140`、`0x02F1F1A0`。已检查的调用上下文是人员筛选/处理，不能据此定为 CA 计算实现。
- `0x02952140` 仅注册 `HUMAN_NON_PLAYER_MANAGER_correct_humans_current_ability_fm26` 名称到全局槽（注册点 `0x02952268–0x02952276`）；函数体没有 CA 读写/浮点计算证据，不能称为修正实现。
- `0x00BA0690` 中的 `min_current_ability` / `max_current_ability` 出现在规则字段注册代码（`0x00BA6302` 起），不是数值计算函数。
- 在 `0x0134AA50` 的人员循环中，`0x0134F8B4` 读取对象 `+0x4E`，后续以 `0x640`、`0x16D` 等常数做整数运算；其字段语义没有独立验证，不把它解释为 CA/PA 或星级转换。

## 4. 可复核与限制

- 复核/生成：`py -V:3.12 -B scripts/t21c_ca_pa.py --build`
- 自检：`py -V:3.12 -B scripts/t21c_ca_pa.py --selftest`（脚本从 DLL 现场重扫函数、字符串、位置容器和全体直接引用；并重读只读 editor.fmf schema）。
- JSON 证据：`tracks/t21d_ca_pa/out/ca_pa.json`；自检明细：`selftest.json`。
- 未解：attribute_score/CA 实际公式、CA/PA 数据记录布局、位置权重具体值、`ability_window` 与星级/球探报告关系。不得从字段名称、注释或相邻常量推断缺失语义。
