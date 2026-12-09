# b59 rule/wire fields — PROGRESS

updated: 2026-11-17T16:08+08:00

## 当前子任务
三个工作包已完成并真实跑通：typed XML diff / 字段与 typed 标签覆盖 / 枚举依赖覆盖。
正在做 db_changes property 空间核对与 schema 缺口清单。

## 已完成（含真实退出码）
1. `scripts/b59_xml_typed_diff.py` — `--help` rc0；`--selftest` rc0（8 组合成用例）。
2. input-1352 vs verified-1356 rc0 → 320 事件（business317/metadata2/verify1）；tier3 = **true**。
3. verified-1356 vs reopened-1403 rc0 → 0 事件，tier1 即相等。
4. baseline-1349 vs baseline-import-1350 rc0 → 7 事件，全 metadata/顺序（含 node_moved）。
5. `scripts/b59_field_coverage.py` — `--help` rc0；`--selftest` rc0；
   5 样本真实跑 rc0：302 id / A_schema 231 / B_wire 300 / S_structural 28 / unknown 0；
   typed 53 → reverse 39 / polymorphic 11 / cross-field 1 / local abbrev 2（rlgr、wkpm）。
6. `scripts/b59_enum_coverage.py` — `--help` rc0；`--selftest` rc0；
   真实跑 rc0：20 枚举字段 / 620 观测 / 372 命中 / 248 未命中；
   状态 fully_resolved 10、no_enum_ref 9、no_value_matched_ref 1（`type`）。
7. `scripts/b59_coverage_rollup.py` — `--help` rc0；`--selftest` rc0；真实跑 rc0 → `FIELD_SEMANTICS_COVERAGE.json`。
8. HANDOFF 已更新（含枚举三态说明与 `type` 负结果）。

## 关键结论（L2）
- 官方"验证+保存"不改业务字段值：只加 verf 戳(4)、XSvC/EdDt、317 个合成类型标签。
- 合成 `<unsigned id="id">` = record 类型名 4 字节 BigEndian；codec code 是其字节反转显示序。
- 枚举 372 次命中只是"token 存在于 schema 表"，运行含义与默认值仍为 0 证据。
- `type` 的 `rsty` 引用只覆盖 reserve rules 一种父记录，其余 8 种父记录语义未解，保持 unknown。

## 下一项
1. db_changes property 4cc（AGsn/Ptyp/Pfna/Cnam/…）与 CLI 字段名系统核对（走 codec 反向表）。
2. 9 个 no_enum_ref 枚举字段的 schema 缺口清单（出处 + 为何缺，不猜）。
3. 若发现高价值未映射 typed 值，向 b61 发请求（不争 hook）。

## 真实阻塞
- 无桌面授权（b56 STOP，CUA 额度见底）：新增官方 oracle 一律标"待后续"。
- Frida 17.26.3 在 Win10.0.28000 abort，不重复 attach；本包不依赖 hook。
- 本包仅 XML 层 L2。

## 已运行命令
见 HANDOFF 第 2 节（全部含真实退出码）。
