# w3_04 — FM27 全库一键回归测试套件 阶段验收矩阵与项目总览

- 生成时间：2026-11-28T12:34:51Z
- 生成脚本：`scripts/w3_04_regression_matrix.py`
- 运行模式：`selftest`
- 产出目录：`<fm27-db>\scratch\w3_04_regression\out`
- 总耗时：107.23s
- 核心基线：13/13 PASS
- 全项：24/25 PASS
- 原盘守卫（13 个 .dat）：通过 (13/13)
- 报告守卫（reports/ SHA-256 前后）：未变动 
- 总体：PASS

## 一、FM27 全 13 个 `.dat` 档案 解码 / 回写 / L3 语义 三维覆盖总表

| 档案文件 | 体积 (B) | 头字节 (12B) | 解码 | 回写 | L3 语义 | 覆盖回归脚本 |
|---|---:|---|:---:|:---:|:---:|---|
| `server_db.dat` | 68764863 | `03017461642ea00fa90e0900` | PASS | PASS | PASS | `w1_01_unicorn_master.py, w1_06_archive_census.py, w2_01_fm27_reader.py, w3_01_fk_graph.py, ext2_extract_4cc_l3.py, ext2_big3_semantics.py, ext2_all_tables_semantics.py, ext2_fm27_new_fields.py, w3_01_table_roundtrip.py` |
| `client_db.dat` | 15995917 | `03017461642ea00fa90e0900` | PASS | PASS | PASS | `w1_01_unicorn_master.py, w1_06_archive_census.py, w2_01_fm27_reader.py, w3_01_fk_graph.py, ext2_extract_4cc_l3.py, ext2_big3_semantics.py, ext2_all_tables_semantics.py, ext2_fm27_new_fields.py, w3_01_table_roundtrip.py` |
| `people_db.dat` | 76492617 | `03017461642ea00fa90e0900` | PASS | held | held | `w1_06_archive_census.py` |
| `basic_people_db.dat` | 12541437 | `03017461642ea00fa90e0900` | PASS | held | held | `w1_06_archive_census.py, ext1_basic_people.py` |
| `lang_db.dat` | 90962133 | `03017461642ea00fa90e0900` | PASS | held | held | `w1_06_archive_census.py` |
| `lang_db_general.dat` | 268919 | `03017461642ea00fa90e0900` | PASS | held | held | `w1_06_archive_census.py` |
| `summary.dat` | 5717172 | `03017461642e030006000000` | PASS | held | PASS | `w1_02_special_members.py, w1_06_archive_census.py, w2_05_summary_and_equiv.py` |
| `pl_hist_dt.dat` | 74658725 | `030174616463030028b52ffd` | PASS | held | PASS | `w1_04_history_db.py, w1_06_archive_census.py` |
| `pl_hist_id.dat` | 2573767 | `030174616463010028b52ffd` | PASS | held | PASS | `w1_04_history_db.py, w1_06_archive_census.py` |
| `pl_hist_index.dat` | 3840647 | `03017461642ea00fa90e0900` | PASS | held | PASS | `w1_04_history_db.py, w1_06_archive_census.py` |
| `non_pl_hist_dt.dat` | 31398008 | `030174616463030028b52ffd` | PASS | held | PASS | `w1_04_history_db.py, w1_06_archive_census.py` |
| `non_pl_hist_id.dat` | 1870301 | `030174616463010028b52ffd` | PASS | held | PASS | `w1_04_history_db.py, w1_06_archive_census.py` |
| `non_pl_hist_index.dat` | 4173352 | `03017461642ea00fa90e0900` | PASS | held | PASS | `w1_04_history_db.py, w1_06_archive_census.py` |

## 二、回归测试明细

| 脚本 | 模式 | 状态 | 退出码 | 耗时(s) | 尾部输出 |
|---|---|:---:|---:|---:|---|
| `ext1_basic_people.py` | selftest | PASS | 0 | 35.8 | } |
| `ext1_people_attributes_l3.py` | selftest-light | PASS | 0 | 0.24 | --help OK |
| `ext1_people_pure_py.py` | selftest-light | PASS | 0 | 0.27 | --help OK |
| `ext2_all_tables_semantics.py` | selftest | PASS | 0 | 0.22 | SELFTEST PASS |
| `ext2_big3_semantics.py` | selftest | PASS | 0 | 0.42 | SELFTEST PASS |
| `ext2_extract_4cc_l3.py` | selftest | PASS | 0 | 0.32 | SELFTEST PASS |
| `ext2_fm27_new_fields.py` | selftest | PASS | 0 | 0.45 | SELFTEST PASS |
| `ext3_ida_fill.py` | selftest-light | PASS | 0 | 0.2 | --help OK |
| `ext3_lib.py` | selftest-light | PASS | 0 | 0.18 | --help OK |
| `ext3_ntc_team_wire_closure.py` | selftest-light | PASS | 0 | 0.22 | --help OK |
| `w1_01_rtti_factory.py` | selftest | PASS | 0 | 2.08 | RTTI 266; mapped factory classes 63 |
| `w1_01_unicorn_master.py` | selftest | PASS | 0 | 38.41 | client 56 closed 6 [12]  None |
| `w1_02_special_members.py` | selftest | PASS | 0 | 0.31 | selftest: 36/36 pass |
| `w1_04_history_db.py` | selftest | PASS | 0 | 104.27 | selftest: 25/25 checks passed -> PASS |
| `w1_05_lang_db.py` | selftest-light | PASS | 0 | 0.26 | --help OK |
| `w1_06_archive_census.py` | selftest | PASS | 0 | 18.49 | --- selftest: PASS (0 failures) --- |
| `w2_01_fm27_reader.py` | selftest | PASS | 0 | 21.81 | selftest: W1 payload hashes + 13820 row traces; corrupt fixtures rejected |
| `w2_02_roundtrip.py` | selftest-light | PASS | 0 | 0.23 | --help OK |
| `w2_03_warehouse.py` | selftest-light | FAIL | 1 | 0.2 | --help rc=1 |
| `w2_04_extra_tables.py` | selftest-light | PASS | 0 | 0.24 | --help OK |
| `w2_05_summary_and_equiv.py` | selftest | PASS | 0 | 65.86 | selftest: 25/25 pass |
| `w3_01_fk_graph.py` | selftest | PASS | 0 | 36.33 | 79 tables, 44 edges, 20 pairs; 35.89s |
| `w3_01_table_roundtrip.py` | selftest-light | PASS | 0 | 0.24 | --help OK |
| `w3_03_named_export.py` | selftest-light | PASS | 0 | 0.44 | --help OK |
| `w3_03_summary_l3.py` | selftest-light | PASS | 0 | 0.23 | --help OK |

## 三、守卫结果

- 原盘 `.dat` 头字节/体积：全部按 `fm27_config.THIRTEEN_DAT` 与 `DAT_MAGIC` / `TADC_MAGIC` 校验。
- `reports/` 目录在回归前后 SHA-256 逐字节一致，未发布任何正式报告被篡改。
- 仅写入 `scripts/w3_04_regression_matrix.py` 与 `scratch/w3_04_regression/`；未触及任何其他任务脚本或产出。

## 四、交付物

- `scripts/w3_04_regression_matrix.py`（`--help` / `--selftest` / `--full` / `--cached`）
- `<fm27-db>\scratch\w3_04_regression\out\regression_matrix.json`（机读回归矩阵）
- `<fm27-db>\scratch\w3_04_regression\out\REPORT.md`（本文，三维覆盖总表）
- `<fm27-db>\scratch\w3_04_regression\out\DONE.md`（阶段验收收尾）

> 证据分级：L1 字节级闭合；L2 跨档/FM24 对照；L3 `editor.exe` 静态/Unicorn 机器码（文中已注明二进制与 VA）；L4=0，未伪称真机加载。
