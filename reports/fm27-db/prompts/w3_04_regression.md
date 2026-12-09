# W3-04 任务（nemotron #2）：FM27 全库一键回归测试套件 + 阶段验收矩阵与项目总览文档（对标 FM24 `t145_final_regression.py`）

请先阅读 `AGENTS.md`、`scripts/fm27_config.py`，并参考 FM24 蓝本（只读：`<fm24-db>\scripts\t145_final_regression.py`、`t159_wave15_regression.py`、`docs/REPO_STATUS.md`）。所有路径必须从 `fm27_config` 派生，严禁修改任何其他并行任务的脚本或输出。

## 任务目标

构建 FM27 全工程的权威质量守门人与入口文档：

1. **脚本：`scripts/w3_04_regression_matrix.py`**
   - 支持 `--help`、`--selftest`（快检/核心回归）、`--full`（全量逐项重跑全部已落盘脚本的 `--selftest`）、`--cached`（只读加载上次矩阵报告，秒级输出健康摘要）。
   - 自动发现并分档执行当前已验收通过的脚本集合（每个子项独立计时、记录退出码与标准输出摘要，不因某个尚未落盘的可选子模块而崩溃，而是诚实标注 `PASS` / `FAIL` / `PENDING`）：
     - 核心已验收基线：`w1_01_rtti_factory.py`、`w1_01_unicorn_master.py`、`w1_02_special_members.py`、`w1_04_history_db.py`、`w1_06_archive_census.py`、`w2_01_fm27_reader.py`、`w2_05_summary_and_equiv.py`、`w3_01_fk_graph.py`、`ext1_basic_people.py`、`ext2_extract_4cc_l3.py`、`ext2_big3_semantics.py`、`ext2_all_tables_semantics.py`、`ext2_fm27_new_fields.py`；
     - 慢速重型回归（在 `--full` 中跑、`--selftest` 中做存在性+`--help` 校验或轻量抽检）：`w3_01_table_roundtrip.py`；
     - 自动探测已落盘的新增模块（若已存在则纳入回归）：`w1_05_lang_db.py`、`w2_02_roundtrip.py`、`w2_03_warehouse.py`、`fm27_sdk.py`、`w2_04_extra_tables.py`、`w3_03_summary_l3.py`、`w3_03_named_export.py`、`ext1_people_pure_py.py`、`ext1_people_attributes_l3.py`、`ext3_*.py`。
   - **报告保护守卫**：运行前后记录 `reports/` 下全部现有文件的 SHA-256，确认任何回归测试绝不篡改已发布的正式报告。
   - **只读原盘守卫**：验证 `cfg.DB_DIR` 中 13 个原盘 `.dat` 文件体积与头字节完整存在。
2. **输出产物**（写到 `scratch/w3_04_regression/out/`）：
   - `regression_matrix.json`（每项脚本名、命令、耗时、退出码、状态、覆盖的 `.dat` 档案清单）
   - `REPORT.md`（FM27 全 13 个 `.dat` 档案的解码/回写/L3语义三维覆盖总表）
   - `DONE.md`

## 验收要求

- `py -V:3.12 -B scripts/w3_04_regression_matrix.py --selftest` 退出码 `0`（所有核心已验收基线必须 100% PASS，总耗时控制在 2 分钟内）。
- `py -V:3.12 -B scripts/w3_04_regression_matrix.py --cached` 退出码 `0`（<2 秒）。
- 只写 `scripts/w3_04_*.py` 和 `scratch/w3_04_regression/`。
