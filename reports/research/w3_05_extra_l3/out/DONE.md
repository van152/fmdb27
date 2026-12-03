DONE type=w3_05_extra_l3
status=partial_honest
exit_code_build=1   (3/7 成员 held，未达成 7/7 diff == 0)
exit_code_selftest=0

- 成员：7 个（extra_3 ×2、extra_9 ×2、extra_24 ×1、simple_vars ×2）
- 已闭合（逐字段重编码 SHA-256 diff == 0，秒级）：
  - client/table_extra_3 (91697fa5…)
  - client/table_extra_9 (fcd47254…)
  - server/table_extra_24 (13a3934e…)
  - client/simple_vars (a8d0a1e2…)
- 未闭合（held，附精确原因，未跳字节、未启发式）：
  - server/table_extra_3：CLUB server 扩展 (`0x1408CCDC0`)，Cyfn 成立年未提取
  - server/table_extra_9：多态容器 offset 551 处计数非 0 (`0x140A6C150`)
  - server/simple_vars：offset 44 扩展在 `sub_140F350F0` @55506 失控 (`0x1406E40F0`)
- 解码载荷合计：约 43.9 MB（server extra_3 43,356,551 B + server extra_9 267,948 B + server extra_24 8,276,272 B + server simple_vars 66,669 B + client extra_3 17,205,714 B + client extra_9 229,037 B + client simple_vars 44 B）
- 记录/行合计：200,864 行（extra_3 ×2）+ 1,004 行（extra_9 ×2）+ 100,930 行（extra_24）= 302,798 行
- 产出：`extra_l3_closure.json`、`REPORT.md`、`DONE.md`（`club_founded_years_sample.json` 未产出，见下）
- 仅写 `scripts/w3_05_extra_l3.py` 与 `scratch/w3_05_extra_l3/`；未修改只读目录或其他并行任务；未启动编辑器/游戏（L4=0）。

club_founded_years_sample.json：未产出。原因：server `table_extra_3`（CLUB server 扩展，Cyfn @ CLUB+216，`0x1408CCDC0` / `0x1408ED8B0`→`0x1408C3710`）未闭合，无法按 C 文法提取成立年样本，诚实标注 held，未猜测 Arsenal 1886 / Man Utd 1878 / Barcelona 1899 / Bayern 1900 等样本。

下一步：见 REPORT.md 第 5 节。
