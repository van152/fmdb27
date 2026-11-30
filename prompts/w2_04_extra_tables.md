# W2-04 任务（ #1）：彻底闭合最后 6 个特殊成员（`table_extra_3`、`table_extra_9`、`simple_vars` 双档 → 30/30 `diff == 0`）

请先阅读 `AGENTS.md`、`scripts/fm27_config.py` 和 `scratch/w1_02_special/out/REPORT.md`。所有路径必须从 `fm27_config` 派生，严禁修改其他并行任务文件。

## 任务目标（把特殊成员闭合率从 24/30 推到 30/30！）

`W1-02` 已闭合 24/30 个特殊成员与 `summary.dat`，仅余以下 6 个（3 类 × server/client）：
1. **`simple_vars.dat`**（server 66,669 B，尾差 19B；client 44 B，尾差 10B）
   - 对比 FM24 `<fm24 worktree>\scripts\t106_special_members.py` 与 `t153_special_members_catalog.py`，查清 FM27 `simple_vars.dat` 精确头部与尾部结构（server + client 双档达成 `diff == 0`！）。
2. **`table_extra_9.dat`**（server 267,948 B / client 229,037 B，均为 502 行 — 对应 `NATIONAL_TEAM_CONTAINER` 男/女足双容器名称+后缀表）
   - 参照 FM24 蓝本（只读参考：`<fm24 worktree>\scripts\t49_nation_t9.py`、`t50_nation_t9_profile.py`、`t53_crs_wire.py`），完整解码 `table_extra_9.dat` 全部 502 行 + footer，达成 server & client 双档 **`diff == 0`**！
3. **`table_extra_3.dat`**（server 43,356,551 B / client 17,205,714 B，均为 100,432 行 — 对应 `CLUB` 扩展子对象 / 名称与合同状态表）
   - 参照 FM24 蓝本（只读参考：`<fm24 worktree>\scripts\t71_club100_cnst.py`、`t82_extra3_remaining.py`），完整解码 `table_extra_3.dat` 全部 100,432 行 + footer，达成 server & client 双档 **`diff == 0`**！
   - 若需要查 `editor.exe` 静态 C 文法，可直接只读查阅 `scratch/ext2_l3_semantics/out/ida/funcs/` 中的反编译文件，或使用 `pefile`/`capstone`。

## 交付与验收

- 产出脚本：`scripts/w2_04_extra_tables.py`（支持 `--help`、`--build`、`--selftest`，退出码 0/1/2）。
- 产出目录：`scratch/w2_04_extra/out/`，含 `extra_tables_closure.json`、`REPORT.md`、`DONE.md`。
- 硬验收：`py -V:3.12 -B scripts/w2_04_extra_tables.py --build` 与 `--selftest` 退出码均为 `0`，6/6 成员（`simple_vars` ×2、`table_extra_9` ×2、`table_extra_3` ×2）全部 `diff == 0`！
- 只写 `scripts/w2_04_*.py` 和 `scratch/w2_04_extra/`。
