# T01B `.jsb` 语义二进制格式破译与核心数学表白皮书

## 1. 结论

- 全游戏 **295/295** 个 `.jsb` 已完成**真正语义解析**：无 `raw_bytes`/hex 兜底，每个字节均归属到一个带类型的语义 Token。
- 全部样本 `encode_jsb(decode_jsb(raw)) == raw`：**diff=0**；共解析 **151,870** 个语义节点。
- 18 张核心表已导出为**真实可读 JSON**（`out/decoded_core/`，纯 dict/list/数值，无 hex 包装）。
- 编码器支持 `Node.set_value()` 修改任意数值后合法重编码，且提供 CLI 与 `--selftest`。

## 2. 线格式（实证 tag 字典）

JSB 是 SI 自研的紧凑二进制 JSON，采用「标签字节 + 载荷」的 TLV 变体：

| 字节模式 | 语义 |
|---|---|
| `0x00` / `0x01` | bool false / true |
| `0x02 + i32le` | 32 位有符号整数 |
| `0x04 + f32le` | 32 位浮点（与内联字符串按 ASCII 消歧） |
| `0x05 + i64le` | 64 位有符号整数 |
| `0x07 + f64le` | 64 位浮点 |
| `0x08 + u32le + bytes` | 长字符串 |
| `0x09`/`0x0a + u32le` | 对象数组（显式元素数） |
| `0x?8` (hi≥1) | 内联字符串值，长度=hi-1 |
| `0x?9` (hi≥1) | 内联计数数组 / u8 长度字符串 / 命名键（上下文消歧） |
| `0x?1`/`0x?2`/`0x?7` (hi≥1) | 小整数，值=hi-8 |
| `0x?a` (hi≥2)+u8+name | 命名键 |
| `0x01..0x7f`+bytes | 内联字符串键，长度=字节值 |

解析采用「键/值交替 + 数组计数栈」状态机；数组元素为对象（`pairs`）或标量（`values`）两种模式。全部 295 个文件零异常通过。

## 3. 核心表真实数值

### 3.1 身高 ↔ 弹跳/制空权（`jumping_reach` / `aerial_reach`）

- 弹跳：女性 [141, 195] cm / 23 行；男性 [161, 200] cm / 17 行。
- 制空：女性 [147, 199] cm；男性 [158, 210] cm。
- 每行包含 `poor / below_average / average / above_average / good / max_height` 六个字段，弹跳能力等级越高对应 reach 值越高（实测从 1 递增至 20）。完整映射见 `decoded_core/*/tables/*.json`。

### 3.2 动量权重（`momentum_weightings_data`）

- 共 **48** 条记录，每条由 `CBE_EVENT_TYPE / HORIZONTAL_THIRDS / MOMENTUM / VERTICAL_ZONES` 四维键定位。
- 事件类型分布：{'CBE_TOUCH': 9, 'CBE_END_PASS_COMPLETED': 9, 'CBE_END_SHOT_GONE_IN': 6, 'CBE_END_SHOT_MISSED_TARGET': 6, 'CBE_END_SHOT_HIT_WOODWORK': 6, 'CBE_END_SHOT_SAVED': 6, 'CBE_END_SHOT_BLOCKED': 6}。样例：[{'CBE_EVENT_TYPE': 'CBE_TOUCH', 'HORIZONTAL_THIRDS': 'LEFT_THIRD', 'MOMENTUM': 2, 'VERTICAL_ZONES': 'FOURTH_SIXTH'}, {'CBE_EVENT_TYPE': 'CBE_TOUCH', 'HORIZONTAL_THIRDS': 'CENTRAL_THIRD', 'MOMENTUM': 2, 'VERTICAL_ZONES': 'FOURTH_SIXTH'}, {'CBE_EVENT_TYPE': 'CBE_TOUCH', 'HORIZONTAL_THIRDS': 'RIGHT_THIRD', 'MOMENTUM': 2, 'VERTICAL_ZONES': 'FOURTH_SIXTH'}]。

### 3.3 赛后评分加减分（`player_ratings_data`）

- `expected_score_data` 共 **11** 项，每项含 `name / negative_multiplier / positive_multiplier`。
- 样例：[{'name': 'Exceed Significant with Win', 'negative_multiplier': 1000, 'positive_multiplier': 1200}, {'name': 'Exceed Significant with Draw', 'negative_multiplier': 1000, 'positive_multiplier': 1200}, {'name': 'Exceed with Win', 'negative_multiplier': 1000, 'positive_multiplier': 1100}, {'name': 'Exceed with Draw', 'negative_multiplier': 1000, 'positive_multiplier': 1100}, {'name': 'Exceed Same Result', 'negative_multiplier': 1000, 'positive_multiplier': 1000}]。negative/positive multiplier 以 1000 为基准（如 1200=+20%，800=-20%）。

### 3.4 其余核心表

- `weights`：球队选择风格 × TSF 属性权重矩阵。
- `oop_attributes_scoring` / `oop_pitch_proximity_scores`：无球阵型属性评分与站位邻近度。
- `qme_distribution_data` / `qme_stat_relevant_attribute_data`：快速模拟引擎的统计分布与属性相关性。
- `training_*`：训练课程、日程模板、分类及贡献度常量。
- 全部已解码 JSON 见 `out/decoded_core/`。

## 4. Mod 实操示例

```python
import sys; sys.path.insert(0, 'lib')
import jsb_codec
raw = open('aerial_reach.jsb','rb').read()
nodes = jsb_codec.decode_jsb(raw)
assert jsb_codec.encode_jsb(nodes) == raw
# 把第一个 float64 常量 128.0 改成 256.0
for n in nodes:
    if n.kind == 'float64':
        n.set_value(256.0)
open('aerial_reach_mod.jsb','wb').write(jsb_codec.encode_jsb(nodes))
```

## 5. 产物与复验

- `lib/jsb_codec.py`：语义 codec（`decode_jsb` / `encode_jsb` / `to_plain_json` / `to_nested_json` / `Node.set_value`）。
- `scripts/t01_jsb_verify.py --selftest`：断言 295/295 语义解析、diff=0、无 raw_bytes 兜底、18 张核心表为真实 JSON。
- `out/jsb_format_spec.json`、`out/core_tables_analysis.json`、`out/decoded_core/`、`out/REPORT.md`、`out/DONE.md`。

## 6. 归档往返

扫描 14 个 FMF；含 JSB 的归档均以 `Archive(data).build()==data` 精确往返。游戏目录只读，未写入。
