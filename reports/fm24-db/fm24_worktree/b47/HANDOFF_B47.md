# b47 交接

## 状态

- worktree：`<work-root>\fm24_worktree\b47`，分支 `work/b47-dbtables-big`。
- 当前工作：table_2/3/21/25 与 client/server `table_extra_3` 已完成本轮调查与文档/JSON 更新；提交链含 `37bf301`、`93deabd`、`2731649`、`1d353a3`、`2415104`、`686118b`、`6a2d036`、`b0fc5bd`、`2857377`、`98ba918`。权威交接详情见 `reports/dbdat_decode/HANDOFF_B47.md`。
- 证据：无 L4；未启动游戏/编辑器，未写入安装库或用户数据。

## 主要结论

- `table_2`：城市，56,293×43 B，布局与身份结论见 `reports/dbdat_decode/DB_TABLES_BIG.md`。
- `table_21`：Stadium，client 38 B/server 181 B，完成槽位表及容量、城市、owner 候选交叉。
- `table_25`：Competition，7,047×127 B；命名字段 `ccti/cnti/cpcm` 仅 3 个，低于 10 字段验收线，已按诚实负结果记录。
- `table_3`：84,259 header；原 printable-name 链 84,250 个候选，后续补入 `NK Željezničar Bosanska Krupa` 与 `FC Concordia 03 Buckow/​Waldsieversdorf` 两条 cross-archive Unicode-name/key−1 候选后为 84,252 个（DUNI 链 84,251 + 首行）。所有 English length-prefixed names 的 8..128 B DUNI 宽扫每侧只找到这两条 gap-fill 候选；7 个 terminal auxiliary ordinals 未解。新增 6 个 L2 字段；7 个终端 auxiliary ordinals 身份/主表边界仍未分配。另有 Dalian Yifang `Csti` 单条候选，未建立通用 slot。
- `table_extra_3`：offset/length index、fixed stride 两路线证伪；client ordinal+Cyfn 域恢复 84,259 条边界，server ordinal 全序列有 53,572/53,592 个同序 Cyfn 交叉命中；服务端未交叉项保留较低置信度。

## 文件

- `scripts/b47_tables_big.py`：扩展 table_3/extra_3 分析、字段与 route probes。
- `reports/dbdat_decode/DB_TABLES_BIG.md`、`reports/dbdat_decode/db_tables_big.json`：报告与聚合机读结果。
- `tmp_b47/PROGRESS.md`：阶段检查点；`reports/dbdat_decode/HANDOFF_B47.md`：正式交接、证据级别、提交哈希与验收限制。
- `scripts/run_regression.py` / `scripts/modding_census_selftest.py`：缺失输入按 SKIP；新增 `--fixture-root` 只读外部样本入口，所有报告/编码输出仍留在当前 worktree。
- `tmp_b47/table3_probe.json`、`tmp_b47/extra3_probe.json` 为本地探测输出（忽略文件，不进 Git）。

## 验证

- `py -V:3.12 -I scripts/b47_tables_big.py --selftest`：全部为 true。
- `--table 3`、`--table extra_3` 和 `--all` 均成功生成 JSON；`--help` 完整。
- `py -V:3.12 -I scripts/run_regression.py --fixture-root <work-root>\\fm24`：**12 PASS / 0 FAIL / 0 SKIP（155.3s）**。Fixtures 从主树只读直接使用、未复制；输出全部写在 b47 worktree。覆盖 12 个 DBC payload/whole-file 回环、8 个 save 共 8,977 members、census 与官方自检；tracked QA baseline 已还原。

## 未解决项

- table_3 7 个 auxiliary ordinal 的 Club 身份及其主表字节边界；Club.Csti 仅单样本候选、Crep 排序 lane 未达强一致、颜色/直接坐标槽未定位。
- table_25 的 L2 命名字段未达到 10；Club 其余字段与 table_2 +11..29 仍有未解范围。
- 当前 worktree L4=0。
