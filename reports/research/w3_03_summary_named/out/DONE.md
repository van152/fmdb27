# W3-03 交付与验收

| 脚本 | `--build` | `--selftest` |
|---|---:|---:|
| `scripts/w3_03_summary_l3.py` | 0 | 0 |
| `scripts/w3_03_named_export.py` | 0 | 0 |

- `summary.dat` 当前版本的 C 线文法已闭合：5,717,172 字节逐字段重编码 `diff=0`，SHA-256 `b58640737e781146e8f104acb6472522b66a2310838ce38aaa13b5b7c2d6a841`。重新载入 JSON 再编码也与原件一致。
- 79/79 表均有路径级编目：2,043 个路径、579 个具名绑定、44 条原 FK 边。JSONL 流式样本验证通过；样本卡包含 7 个俱乐部加 5 个国家（各有 2 个 NTC）、5 个联赛及 5 个球场。
- **未达到全字段业务具名**：编号表未核验项标为 `held` 或 `ambiguous`；成立年 `Cyfn` 无已验证 wire 位置；summary 的部分业务名和编辑器原生 save 函数未证实。未启动游戏或编辑器，L4=0。

产物：`summary_l3_full.json`、`summary_crosscheck.json`、`fm27_named_columns_79of79.json`、`showcase_entities.json`、`REPORT.md`。
