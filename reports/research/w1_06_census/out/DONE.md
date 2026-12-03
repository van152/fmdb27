DONE type=w1_06 archives=13 tables=79 fixed_exact=47 fixed_candidate=0 variable=28 empty=4 diff_changed=65 --selftest PASS

## W1-06 — FM27 13 档案容器清单 + 79 编号表全量普查 + FM27/FM24 stride Diff

- `scripts/w1_06_archive_census.py` 已编写（`--help` / `--build` / `--selftest`）。
- `scratch/w1_06_census/out/fm27_archive_census.json` — 13 档案 + 79 表机读普查与 Diff。
- `scratch/w1_06_census/out/REPORT.md` — 人读报告。
- `--selftest`: **PASS** (独立重算全部数字)。

Core stats:
- archives_inventoried=13  (server_db/client_db/lang_db/lang_db_general/people_db/basic_people_db/summary.dat/pl_hist_dt/pl_hist_id/pl_hist_index/non_pl_hist_dt/non_pl_hist_id/non_pl_hist_index)
- tables_total=79  (server 59 + client 20, 与 FM24 编号表 ID 集合一致)
- fixed_exact=47  fixed_candidate=0  variable=28  empty=4
- diff_changed=65  (行数变化 63 张 / stride 变化 4 张)
- selftest=PASS
