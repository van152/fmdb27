# T01B 验收记录 — JSB 语义格式彻底破译

## 已完成（全部实证）

- [x] **彻底破译 FM27 JSB 语义二进制协议**：从 295 个真实 `.jsb` 样本归纳出完整 tag 字典（bool/i32/i64/f32/f64/长字符串/对象数组/小整数/内联字符串/命名键），无 `raw_bytes`/hex 兜底；每个字节归属到带类型的语义 Token。
- [x] **升级 `lib/jsb_codec.py`**：实现 `decode_jsb`（语义 Node 流）、`to_plain_json`（干净 JSON）、`to_nested_json`（嵌套 dict/list）、`encode_jsb`（精确重建）、`Node.set_value()`（合法修改数值后重编码）及 CLI（decode/encode/selftest）。
- [x] **295/295 语义解析成功**：零未识别字节，零 raw_bytes 兜底。
- [x] **295/295 `encode_jsb(decode_jsb(raw)) == raw`**：`diff=0`，共 151,870 个语义节点。
- [x] **18 张核心表真实可读 JSON**：导出至 `out/decoded_core/`，纯 dict/list/数值，无 hex 包装；含身高↔弹跳/制空映射、动量权重、赛后评分加减分、OOP 属性评分、QME 分布、权重矩阵、训练常量等。
- [x] **更新 `out/jsb_format_spec.json`**：完整 tag 编码规则、所有观察到的 type/high nibble、字节分布与边界情况。
- [x] **更新 `out/core_tables_analysis.json` 与 `out/REPORT.md`**：简体中文深度白皮书，含真实解码数值表、事件类型分布、评分 multiplier 明细与实操 Mod 示例。
- [x] **升级 `scripts/t01_jsb_verify.py --selftest`**：断言语义解析、diff=0、无 raw_bytes 兜底、18 张核心表真实 JSON、FMF 归档往返。

## 实际自测输出

执行：`py -V:3.12 -B scripts/t01_jsb_verify.py --selftest`

```text
PASS: archives=14; JSB=295; total_bytes=1363919
PASS: semantic decode 295/295 (no raw_bytes/opaque fallback)
PASS: encode_jsb(decode_jsb(raw)) == raw diff=0 for 295/295
PASS: FMF Archive(data).build()==data for 6 JSB archives
PASS: core_tables=18 readable semantic JSON; artifacts verified
RC=0
```

补充验证：`py -V:3.12 -B lib/jsb_codec.py selftest --samples tracks/t01_jsb_core/samples` → `SELFTEST_OK jsb=295 semantic_decode_encode_diff=0`。

## 关键证据

- codec 自检：`lib/jsb_codec.py selftest` 对 295 个样本逐一语义解析 + 精确重建，`diff=0`。
- 格式规格：`out/jsb_format_spec.json` 记录 `observed_node_kinds`（key=63764、int32=23045、smallint=16356、float64=15733、str_inline=13590、str32=9677、array=9266、array32=289、int64=85、bool=60、float32=5）与高半字节分布。
- 核心表实例：`decoded_core/shared__data__shared__tables.fmf/tables/jumping_reach.jsb.json` 给出女性 23 行（身高 141~195cm）、男性 17 行（161~200cm）的完整身高↔reach 数值。
- Mod 可修改性：`Node.set_value()` + `encode_jsb` 已验证可将 float64 128.0 改为 256.0 并合法输出。
