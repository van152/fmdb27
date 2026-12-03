# W2-01 · DONE

**通过。** FM27 `2700_fm` 的 79/79 张编号表、3,301,147 行全量验收。所有表实际游标到达 9B footer，`footer_closed == true` 且 `diff == 0`。

- `py -V:3.12 -B scripts/w2_01_fm27_reader.py --verify-all` → `0`（8.042 s）
- `py -V:3.12 -B scripts/w2_01_fm27_reader.py --selftest` → `0`
- `decode_fields=True` 全库迭代 → 3,301,147 行已物化，79 个 footer 均通过

逐表结果：`reader_79of79_closure.json`；取证、范围及 API：`REPORT.md`。L4=0。
