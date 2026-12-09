# b47 交接（client_db 大表）

## 分支与提交

- worktree：`<work-root>\fm24_worktree\b47`；分支 `work/b47-dbtables-big`。
- 本阶段提交：`98ba918`（terminal extra_3 template probe）。此前本任务提交：`37bf301`（table_21）、`93deabd`（table_2）、`2731649`（table_25）、`1d353a3`（table_3/extra_3 第一阶段）、`2415104`（root handoff 更新）、`686118b`（Club Csti/Crep/坐标后续探测）、`6a2d036`（Unicode Club name anchors）、`b0fc5bd`（宽扫 Club DUNI gap）、`d44d14b`（handoff 更新）、`2857377`（read-only fixture regression 12/12）。
- 不切分支、不合并、不 push；worktree 当前提交仅在本任务分支。

## 交付物

- `reports/dbdat_decode/DB_TABLES_BIG.md`：table_2/3/21/25/extra_3 结构、字段候选、证伪路线、证据等级与边界。
- `reports/dbdat_decode/db_tables_big.json`：聚合探测结果，包含源 payload SHA-256、候选字段与负结果。
- `scripts/b47_tables_big.py`：`--table 2/3/21/25/extra_3`、`--all`、`--selftest`、`--help`。
- `reports/dbdat_decode/CLUB_STADIUM.md`、`EXTRA_TABLES.md`、`VARLEN_ROWS.md`：添加 b47 后续状态说明。
- `tmp_b47/PROGRESS.md`：各阶段与剩余验收项。
- 根目录 `HANDOFF_B47.md` 与本文件。

## 关键结论与证据

- **table_2 / City — L1 + L2**：client/server 字节相同，56,293×43 B；`rdui@+30` 与行序相等、`duni@+34` 重复且唯一；坐标 `float32@+1/+5`、`Cnti@+10` 候选。row+11..29 未映射。
- **table_21 / Stadium — L1 + L2/L3 候选**：client 48,413×38 B、server 48,413×181 B；rdui/DUNI、行尾 client 镜像等全表结构；容量、城市/坐标及六个 Team owner 样例交叉。`Scti/Snti/Sowi` 等语义依报告中的 L2/L3 口径保留候选，不称 L4。
- **table_25 / Competition — L1 + L2**：7,047×127 B；`rdui@+114`、repeated-u32 DUNI@+118。命名字段只有 `ccti/cnti/cpcm` 三个，低于 10 字段验收线，按任务要求诚实记录负结果。
- **table_3 / Club — L1 候选切片 + L2 命名字段**：client/server header 为 84,259；原 printable-name 链有 84,250 候选，后续通过两侧 repeated-u32 DUNI、归一化语言名称和相邻递增 key 关系补入 `NK Željezničar Bosanska Krupa`、`FC Concordia 03 Buckow/​Waldsieversdorf` 两条 Unicode 名称候选，当前两侧各 84,252 个候选（DUNI 链 84,251 + 首行特殊前缀）。对所有 English name + 前 8..128 B repeated-DUNI 的宽扫得到 client/server 78,977/78,978 个候选，每侧仅发现这两条可补入 local monotonic gap 的候选；未选 printable candidates 的窄探测也无额外 gap。新增 6 个 L2 命名字段：`Csnm/Cnti/Cbni/Cccn/Ccty/Cyfn`。仍有 7 个终端 auxiliary ordinals（84252..84258）无已分配身份/主表切片；不能称 84,259 个主表边界已全部验证。
- `Club.Csti` 单样本候选：Dalian Yifang server table_3 candidate row+124 的 u32=18,602，与 Team.Tsti 对应的 table_21 rdui 相同，映射到 stadium DBID 23,226,089。其他控制俱乐部及 Dalian Chaoyue 不命中各自 Team.Tsti 目标；没有通用 Csti serializer。
- `Crep`：12 个知名俱乐部的探索性 rank scan 未找到强一致 lane（各数据源最高 Spearman ρ=0.0335/0.4022/0.3280/0.5930，阈值0.8）。外部 FMPlayer FM24 页面给出的 Liverpool/Juventus/Tottenham 8900/8500/7800 在对应候选片段无 u16/u32 小端字面命中；页面未指明 patch，故只作有版本 caveat 的负探测。
- `CLat/CLon`：22 个 Ccty 对应城市的精确 float32 坐标，在 Club main/extra 的 client/server 候选片段均无命中；保留经 `Ccty → city` 派生，不声明直接槽位。
- **table_extra_3 — L1/L2**：offset/length index 与 fixed stride 两路线证伪；client ordinal + `Cyfn@+4` 年域恢复 84,259 行边界，拒绝 15 个贪婪误命中、改正 13 个位置。server 全 ordinal marker 序列由 53,572/53,592 个同序 client 年值交叉支持；残项置信度较低。raw terminal 9 行无长度前缀字符串，client year 后 suffix 全相同、server body 234 B 中226个偏移恒定；1900 模板误报已单列。

## 验证与限制

- `py -V:3.12 -I scripts/b47_tables_big.py --selftest`：全部 true；`--help` 完整；`--table 3`、`--table extra_3`、`--all` 成功写出 worktree 内 JSON。
- `py -V:3.12 -I scripts/run_regression.py --fixture-root <work-root>\\fm24`：**12 PASS / 0 FAIL / 0 SKIP（155.3s）**。Fixtures 从主树只读访问，无文件复制；编码、TOC、census、自检和 QA 输出都写在本 b47 worktree，tracked baseline/outputs 已还原。
- 未启动游戏/编辑器，未写游戏安装目录或用户 Documents，未修改 `reports/editor_fmf/decrypted/`；全工作区 L4=0。

## 尚未达成 / 后续

1. table_3 的 7 个 terminal auxiliary ordinals 身份及对应 main-table 切片仍未解；两条 Unicode 名称只升级为跨库候选锚点，未证明通用 serializer。
2. Club.Csti 仍只有单样本候选；Crep/颜色/直接坐标及其他 Club schema 字段没有通用 serializer 或稳定槽位。
3. table_25 只有 3 个 L2 命名字段；验收阈值 ≥10 未达到，按诚实负结果交付。
4. 回归验收已用只读 `--fixture-root` 达到 12/12 PASS；若在不提供该 fixture root 的 isolated worktree 默认运行，缺失输入仍依约定 SKIP。未复制或修改受限输入。
5. 证据级别不变：L1 仅自家结构/复读；L2 为独立语言、城市/国家、年份或外部页锚点；无 L4。
