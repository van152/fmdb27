# T01B — 彻底破译 FM27 `.jsb` 语义二进制格式 & 解码全部 18 张核心数学表

先阅读 `<fm27game>\AGENTS.md` 以及 `tracks/t01_jsb_core/out/DONE.md`、`lib/jsb_codec.py`。

## 背景与接力目标
T01 第一轮已经把全游戏 295 个 `.jsb` 收集到了 `tracks/t01_jsb_core/samples/`，并验证了 FMF 容器往返。但第一轮只写了“原始字节包装 AST”，**尚未真正破译 `.jsb` 的语义二进制格式**。
同时我们在 T02 已经观察到明确线索：
- `simatch/expected_goals/` 的 `.jsb` 里，`0x5a` (`Z`) + `len` + `"coefficients"` 开头，后续字段有 `0x2a/0x6a/0x7a/0x8a` 等低半字节为 `0xA` 的对象/字段头，数值字段为 `0x02 + little-endian int32`，模板空值为 `0x82`。
- 这显然是一种紧凑的 **SI 二进制 JSON（JSB）** 线格式（高半字节/低半字节编码类型与长度或子项计数，类似 MessagePack/CBOR/SI 自研 binary JSON）！
- 如果仅凭 295 个样本仍有极少数边界 tag 存疑，注意你也可以只读检索 `<fm27-db>`（如果存在 `editor.exe` 或已有脚本）作为辅助参考，但核心必须基于 295 个真实 `.jsb` 样本的字节结构完整实证。

## 本轮硬性目标（必须真正破译，禁止只做 raw_bytes 透传！）
1. **彻底破译 `.jsb` 语义二进制协议**：
   - 分析 `tracks/t01_jsb_core/samples/` 里的 295 个真实 `.jsb`（从最小的 `tables/jumping_reach.jsb`、`tables/aerial_reach.jsb`、`simatchshared/configs/colours/*.jsb` 入手，几百字节，一眼就能看穿全部类型 tag！再扩展到 `simatch/` 和 `training.fmf`）。
   - 写出完整的语义解析器与编码器，升级 `<fm27game>\lib\jsb_codec.py`：
     - `decode_jsb(data: bytes)` 返回**真正的语义数据结构**（保留保真类型信息以便无损重建）+ `to_plain_json(node)` 转出干净可读的标准 JSON（纯 dict / list / int / float / bool / str / None，绝不含 raw_hex 占位！）。
     - `encode_jsb(node)` 必须能把全部 **295/295** 个 `.jsb` **原字节重建 `diff == 0`**，且支持修改任意数值后合法重编码！
2. **用真正解码出来的 JSON 重新产出 18 张核心表的深度分析**：
   - 把 18 张核心表的**真实可读 JSON**（不是 hex dump！）输出到 `tracks/t01_jsb_core/out/decoded_core/`：
     - `momentum_weightings_data.json`（动量/势头权重）
     - `oop_attributes_scoring.json` & `oop_pitch_proximity_scores.json`（FM27 无球阵型 OOP 属性评分与站位邻近度）
     - `player_ratings_data.json`（赛后 6.0~10.0 评分公式与事件加减分）
     - `qme_distribution_data.json` & `qme_stat_relevant_attribute_data.json`（快速模拟引擎 QME 分布与属性相关性）
     - `weights.json` + 3 个 `generated_*_constants.json`
     - `training_sessions.json`, `training_schedule_templates.json`, `training_session_categories.json`, `generated_training_constants.json`
     - `jumping_reach.json`, `aerial_reach.json`（真实身高 ↔ 弹跳/制空权映射数值！）
   - 更新 `tracks/t01_jsb_core/out/jsb_format_spec.json`（完整 tag 编码规则、所有观察到的 type nibble/high nibble、边界情况与字节分布）。
   - 更新 `tracks/t01_jsb_core/out/core_tables_analysis.json` 与 `tracks/t01_jsb_core/out/REPORT.md`（简体中文深度白皮书，给出真实解码出的数值表、Top 权重、OOP 位置属性排名、赛后评分加减分明细、身高-弹跳对照表、以及实操 Mod 修改示例）。
   - 更新 `scripts/t01_jsb_verify.py --selftest`，必须断言：
     1. 295/295 个 `.jsb` **语义解析成功（无未识别字节/无 raw_bytes 兜底）**；
     2. 295/295 个 `.jsb` `encode_jsb(decode_jsb(raw)) == raw`（`diff=0`）；
     3. 18 张核心表 `decoded_core/*.json` 为真实语义 JSON（非 hex/opaque wrapper）；
     4. 全部自检 `RC=0`。

严格纯离线本地 Python，禁止任何网络请求。完成后运行 `py -V:3.12 -B scripts/t01_jsb_verify.py --selftest` 确认 `RC=0` 并更新 `tracks/t01_jsb_core/out/DONE.md`。
