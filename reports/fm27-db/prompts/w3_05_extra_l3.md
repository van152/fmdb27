# W3-05 任务（gpt-6.2-sol）：用真实 `editor.exe` C 文法彻底攻破 `table_extra_3`、`table_extra_9`、`table_extra_24` 与 `simple_vars`（全双档 `diff == 0` + 逐字段重编码 SHA-256 恒等）

请先阅读 `AGENTS.md`、`scripts/fm27_config.py` 和 `scratch/w3_03_summary_named/out/REPORT.md`。所有路径必须从 `fm27_config` 派生，严禁修改外部只读目录及其他并行任务文件（纯静态 IDA + 纯 Python 离线编解码，不启动游戏/编辑器）。

## 任务目标（彻底闭合 `server_db.dat` + `client_db.dat` 最后一块拼图！）

在刚刚的 `W3-03` 中你用真实 `editor.exe` C 文法一举攻破了 `summary.dat` 全部 5,717,172 B（`diff == 0`）。现在用完全相同的高精度静态反编译方法，彻底攻破 `server_db.dat` 与 `client_db.dat` 中剩余全部 Extra / 全局特殊成员（全部按真实 `editor.exe` C 文法，零启发式、零 opaque 敷衍）：

1. **`table_extra_3.dat`（server 43,356,551 B + client 17,205,714 B，均 100,432 行 — `CLUB` 扩展子对象！）**
   - 在 `editor.exe` 中定位 `table_extra_3` 的真实加载函数（参考 FM24 `<fm24-db>\scripts\t71_club100_cnst.py`、`t82_extra3_remaining.py`：在 FM24 中它对应 `CLUB+0x100` 链，承载俱乐部成立年 `Cyfn`、22 个 `cnst` 契约状态投影、俱乐部球衣/财务/额外属性）。
   - 解码全部 **100,432 行 × 双档（server + client）** 至 9B footer，验证 **逐字段重编码 SHA-256 与原始 payload 完全一致（`diff == 0`）**，且解析耗时控制在秒级！
   - 顺手把 `Cyfn`（俱乐部成立年）及其他在 `table_extra_3` 中的关键 4CC 精确绑定出来，抽样校验 7 家知名俱乐部（Arsenal 1886, Man Utd 1878, Barcelona 1899, Bayern 1900 等）的真实成立年！
2. **`table_extra_9.dat`（server 267,948 B + client 229,037 B，均 502 行 — `NATIONAL_TEAM_CONTAINER` 男/女足双容器扩展！）**
   - 在 `editor.exe` 中定位 `table_extra_9` 的真实加载函数（参考 FM24 `t49_nation_t9.py`、`t53_crs_wire.py`），解码全部 **502 行 × 双档** 至 footer，验证 **逐字段重编码 SHA-256 `diff == 0`**，并校验 251 男足 + 251 女足容器扩展记录！
3. **`table_extra_24.dat`（server 8,276,272 B，100,930 行 × 82B — `TEAM` 扩展！）**
   - 定位 `editor.exe` 真实读函数，将 82B 每行拆解为真实 C 字段结构并验证 **逐字段重编码 SHA-256 `diff == 0`**！
4. **`simple_vars.dat`（server 66,669 B + client 44 B）**
   - 定位 `editor.exe` 真实加载函数，彻底解决 `W1-02` 遗留的 19B / 10B 尾部差异，实现 **server & client 双档 100% 真实 C 文法解码 + SHA-256 `diff == 0` 重编码**！

## IDA 隔离提醒

- 如需 `idalib`，请复用你自己在 `scratch/w3_03_summary_named/fm27_editor_work.i64` 已复制好的私有 IDB 副本（或复制到 `scratch/w3_05_extra_l3/fm27_editor_work.i64`），**严禁打开只读源 `cfg.SRC_EDITOR_I64` 或其他任务的 `.i64`**！

## 交付与验收

- 产出脚本：`scripts/w3_05_extra_l3.py`（支持 `--help`、`--build`、`--selftest`，退出码 0/1/2；提供可被 `fm27_sdk` 导入的 `decode_extra3` / `decode_extra9` / `decode_extra24` / `decode_simple_vars` 与对应 `encode_*` API）。
- 产出目录：`scratch/w3_05_extra_l3/out/`，含 `extra_l3_closure.json`、`club_founded_years_sample.json`、`REPORT.md`、`DONE.md`。
- 硬验收：`py -V:3.12 -B scripts/w3_05_extra_l3.py --build` 与 `--selftest` 退出码均为 `0`，**全部 7 个成员（`extra_3` ×2、`extra_9` ×2、`extra_24` ×1、`simple_vars` ×2）逐字段重编码 SHA-256 `diff == 0`**！
- 只写 `scripts/w3_05_*.py` 和 `scratch/w3_05_extra_l3/`。
