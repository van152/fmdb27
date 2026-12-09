# b47 交接

## 状态

- worktree：`<work-root>\fm24_worktree\b47`，分支 `work/b47-dbtables-big`。
- 当前工作：table_2/3/21/25 与 client/server `table_extra_3` 已完成本轮调查与文档/JSON 更新；核心交付提交为 `1d353a3`（`feat(dbdat): decode club fields and auxiliary ordinals`）。
- 证据：无 L4；未启动游戏/编辑器，未写入安装库或用户数据。

## 主要结论

- `table_2`：城市，56,293×43 B，布局与身份结论见 `reports/dbdat_decode/DB_TABLES_BIG.md`。
- `table_21`：Stadium，client 38 B/server 181 B，完成槽位表及容量、城市、owner 候选交叉。
- `table_25`：Competition，7,047×127 B；命名字段 `ccti/cnti/cpcm` 仅 3 个，低于 10 字段验收线，已按诚实负结果记录。
- `table_3`：84,259 header 对应 84,250 个 DUNI/name 候选链；新增 6 个 L2 字段（`Csnm/Cnti/Cbni/Cccn/Ccty/Cyfn`）。9 个终端 auxiliary ordinals 的身份及对应主表边界未分配，不猜测。另有 Dalian Yifang `Csti` 单条 L2 候选（server candidate +124 = Team.Tsti rdui 18602），未建立通用 slot。
- `table_extra_3`：offset/length index、fixed stride 两路线证伪；client ordinal+Cyfn 域恢复 84,259 条边界，server ordinal 全序列有 53,572/53,592 个同序 Cyfn 交叉命中；服务端未交叉项保留较低置信度。

## 文件

- `scripts/b47_tables_big.py`：扩展 table_3/extra_3 分析、字段与 route probes。
- `reports/dbdat_decode/DB_TABLES_BIG.md`、`reports/dbdat_decode/db_tables_big.json`：报告与聚合机读结果。
- `tmp_b47/PROGRESS.md`：阶段检查点。
- `scripts/run_regression.py`：修正 census 检查缺失输入时误报 FAIL 的行为；依原文档将输入缺失标为 SKIP。
- `tmp_b47/table3_probe.json`、`tmp_b47/extra3_probe.json` 为本地探测输出（忽略文件，不进 Git）。

## 验证

- `py -V:3.12 -I scripts/b47_tables_big.py --selftest`：全部为 true。
- `--table 3`、`--table extra_3` 和 `--all` 均成功生成 JSON；`--help` 完整。
- `py -V:3.12 -I scripts/run_regression.py`：4 PASS / 0 FAIL / 8 SKIP。SKIP 原因是 worktree 缺少 ignored decoded/decrypted/save 样本（包括指定 save 和官方 DBC decoded JSON）；不能声称 12/12 PASS。生成的 tracked QA baseline 已还原。补充可用只读样本后再跑完整回归。

## 未解决项

- table_3 9 个 auxiliary ordinal 的 Club 身份及其主表字节边界；Club.Csti 仅单样本候选、Crep 排序 lane 未达强一致、颜色/直接坐标槽未定位。
- table_25 的 L2 命名字段未达到 10；Club 其余字段与 table_2 +11..29 仍有未解范围。
- 当前 worktree L4=0。
