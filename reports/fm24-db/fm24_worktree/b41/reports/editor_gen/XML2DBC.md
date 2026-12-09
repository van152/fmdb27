# XML→DBC 从零产档转换器（xml2dbc）

状态：实现并完成本地往返验收。`scripts/xml2dbc.py` 从编辑器数据 XML 构造新的 `dbc_decoded` JSON，不读取/复用旧 DBC；随后调用现有 DBC encoder 和 `modding_editor_fmf_write.py --generate-aom`，将新 DBC 打入 FMF，再自解密、解码并比较语义。

## 验收摘要

| 测试 | 结果 |
|---|---|
| 新建赛事骨架：4 个实体、任意嵌套 record/list、1 条 db_changes | FMF→解密→解码完成；`editor_diff` 为 0 added / 0 removed / 0 changed records / 0 changed fields |
| 世界 0.3.2 XML 回归 | 13 个 file records、10,309 条 db_changes；`editor_diff` 为 0/0/0/0 |
| DBC 自解码 | 两个样本均完整消费；输入 `dbc_decoded.json` 与输出 wire tree 一致 |
| FMF 自解密 | DBC member 解密后与输入 DBC 逐字节相同；AOM 由 writer 生成并解析 |
| 游戏/编辑器加载 | 未测试、未启动游戏；这里只是 L1 自洽与 XML 语义比较，不是 L4 加载验收 |

可复核产物：

- 小档案：[`xml2dbc-from-zero-competition-selftest/xml2dbc-report.json`](xml2dbc/xml2dbc-from-zero-competition-selftest/xml2dbc-report.json)、[`semantic-diff.md`](xml2dbc/xml2dbc-from-zero-competition-selftest/semantic-diff.md)、[`dbc_decoded.json`](xml2dbc/xml2dbc-from-zero-competition-selftest/dbc_decoded.json)、[`dbc_redecoded.json`](xml2dbc/xml2dbc-from-zero-competition-selftest/dbc_redecoded.json)。
- 世界 0.3.2：[`world-0.3.2-xml2dbc/xml2dbc-report.json`](xml2dbc/world-0.3.2-xml2dbc/xml2dbc-report.json)、[`semantic-diff.md`](xml2dbc/world-0.3.2-xml2dbc/semantic-diff.md)、[`dbc_decoded.json`](xml2dbc/world-0.3.2-xml2dbc/dbc_decoded.json)、[`dbc_redecoded.json`](xml2dbc/world-0.3.2-xml2dbc/dbc_redecoded.json)。
- FMF：[`小档案`](../editor_fmf/generated/xml2dbc/xml2dbc-from-zero-competition-selftest.fmf)、[`世界 0.3.2`](../editor_fmf/generated/xml2dbc/world-0.3.2-xml2dbc.fmf)。

## 映射与未映射策略

映射源均只读：

1. `reports/editor_gen/replicate/codec_tables.json`：403 组已观察到的 XML ID→4-byte wire code，一对一；始终优先采用。
2. `reports/editor_schema/master.json`：3,009 个 schema field codes。只有当 XML ID 与 schema 的四字符字段键完全一致、反转码是可打印 4CC、且该 wire code 未被观察词表占用时，才接受反转候选。观察词表中的已知例外（如 `high`、`indx`、`exis`）由精确映射覆盖。小档案专门以 `Apat → tapA` 验证了无冲突 schema 候选。
3. `reports/editor_presets/preset_field_map.json`：87 个预设语义代码。它描述的是 preset 二进制字段语义，并非 XML ID→DBC code 表；与 schema ID 交集为 0，与现有 wire-code 交集为 1。因此只作为语义交叉参考/报告输入，**不拿 preset code 冒充 XML 字段映射**。

**未映射字段：拒绝，不做 raw-ID 兜底。** 若 ID 不在精确词表或无冲突 schema 候选中，立即报错并给出 XML 路径。任意字符串/长 ID 原样写入会破坏 DBC 的 4-byte 字段边界，也可能产生错误但看似可解码的档案；拒绝比静默猜码更安全。小档案的 `xml2dbc_unmapped_probe` 已验证拒绝策略。世界样本的 76,768 次字段映射全部由 403 词表命中，schema 推导 0 次，未映射 0。

## 类型与宽度保真

XML 标量按类型编码，并在 DBC→FMF→解密→DBC 解码后逐值比较。定宽宽度不含公共 `01 <type>` 两字节：

| XML 类型 | DBC type | payload 宽度 | 实测证据 |
|---|---:|---:|---|
| `integer` | `0x01` | 4 | 世界样本 37,220 个；示例 110。int32 越界拒绝 |
| `unsigned` | `0x02` | 4 | 世界样本 13,531 个；示例 1,668,246,896 |
| `boolean` | `0x03` | 1 | 世界样本 5,175 个；`true`/`false` 往返 |
| `large` | `0x0f` | 8 | 世界样本 12,756 个；小档案另用 8,599,600,606,880,459,568 检查大于 2^53 的整数不经浮点损失 |
| `unsigned_large` | `0x15` | 4 | 世界 0.3.2 未出现；小档案以 4,000,000,000 验证 32-bit 边界与往返 |
| `float` / `real` | `0x19` | 4 | 世界有 26 个 float + 1 个 real；例值 90.0、45.0、100,000.0。先量化为 IEEE-754 float32；`real` 由现有 `real_ids` 规则复原 |
| `string` | `0x1a` | 4-byte 长度 + UTF-8 原始字节 | 世界 2,480 个；含非 ASCII 样本，52 UTF-8 字节 + 4-byte 长度；比较按 UTF-8 bytes |
| `date` | `0x20` | 4 | 世界 2,183 个，包含 2023-02-25 19:30；小档案另测闰日 2024-02-29 20:45 |
| `null` | `0x00` | 0 | 世界 149 个；空 payload 往返 |

日期打包：`u32 = (2*year << 16) | (leap_aware_day_of_year << 8) | time_code`；月份 1 基，年积日按公历闰年规则计算；非零时间要求从 05:45 起每 15 分钟一个 slot，`time_code=(分钟-345)/15`。`00:00` 是 wire sentinel；与它冲突的 05:45 明确拒绝，不做有损取整。小档案闰日数值为 `0x0fd03c3c`（小端字节 `3c 3c d0 0f`），反解为 `2024-02-29 20:45`。

当前明确支持 `record/list/null/integer/unsigned/boolean/large/unsigned_large/float/real/string/date`。`time`、`translation`、`flags` 等未建立无歧义编码的 XML 标量会失败关闭，不伪装成其他类型。

## 世界 0.3.2 回归与语义口径

输入是只读用户文档 `Documents/Sports Interactive/Football Manager 2024/editor data/世界0.3.2.xml`。从 XML 新建 DBC，再经 FMF writer 自解密解码，调用未修改的 `scripts/editor_diff.py` 比较输入 XML 与重建 XML：14 个比较记录（13 个实体 + 文档 metadata），新增/删除/变更记录/变更字段均为 0。完整统计和 diff 在上方 JSON/Markdown。

同 stem 原档案的既有对照见 [`reports/editor_fmf/DBC_FORMAT.md`](../editor_fmf/DBC_FORMAT.md)：世界 0.3.2 原 DBC 的 10,309 条 db_changes 与 XML 对齐。这里“语义 0 差异”指 XML 语义比较，不声称原 DBC 与新 DBC 字节相同：XML 本身无法决定游戏原编码中的 compact byte/uint16 等具体 wire 变体，新建时按 XML 类型使用规范宽度。新 DBC 与已有 `fmedit replicate` 输出恰好逐字节相同（SHA-256 `67e4aa0d5a63f3d032635aef3a72b2f41d2be2d36cfa8d30e229683b03e6a358`）；该事实不等同于与游戏原 DBC byte-exact。

## 用法与输出

```powershell
python -I scripts\xml2dbc.py --self-test
python -I scripts\xml2dbc.py "<编辑器 XML 路径>" --name my-new-database
```

默认中间件写入 `reports/editor_gen/xml2dbc/<name>/`，FMF 写入 `reports/editor_fmf/generated/xml2dbc/`。脚本先落盘 `dbc_decoded.json` 再调用 `modding_encode_dbc`；打包通过 `python -I scripts/modding_editor_fmf_write.py ... --generate-aom` 子进程完成。所有写入均限制在工作区；源 XML、游戏目录及指定上游工具均未修改。FMF writer 会生成 `details.aom`，本次 archive 含 DBC 与 AOM 两个成员。

验证等级：XML 语义 diff 属于与独立 XML 参照等值（L2）；DBC/FMF 自解密、重解码和 AOM 解析属于本地工具自洽（L1）。未启动游戏，未由 FM24/Pre-Game Editor 加载产物。
