# b47 阶段检查点

## 2026-11-17 — 阶段 1：table_21（Stadium）

- 结论：client 48,413×38 B、server 48,413×181 B 固定行模型；identity/rdui、重复 DUNI、server 尾 38 B == client 全行、坐标字节同序均 48,413/48,413（L1）。补全行偏移槽位表，未知范围保留为未知。
- 新字段候选：`Scpy` row+0、`Sscy` row+4（Bernabéu/Allianz 容量事实；Old Trafford 74,031≠74,140 作为反例）；`Scti` client+3/server+146 指向 table_2 city rdui；`Snti` 经 City.Cnti 派生；`Sowi` server+16 与 6 个知名球场所属俱乐部的 table_3 候选序号相等。容量以外 Scti/Snti/Sowi 达到 ≥3 个 L2 候选；后续已将 Club 候选边界差缩小到 7，Sowi 仍保留该限制。
- 辅助发现：table_2 可精确解释为 43 B 定长：rdui@+30、重复-u32 DUNI@+34、坐标 float@+1/+5，全部 56,293 行通过 L1 检查；该表之后还会按任务目标独立分析。
- 脚本：`scripts/b47_tables_big.py`（`--table 21`、`--json`、`--selftest`）；结果：`reports/dbdat_decode/db_tables_big.json`；结论：`reports/dbdat_decode/DB_TABLES_BIG.md`。
- 定向检查：`py -V:3.12 -I scripts/b47_tables_big.py --selftest` 全 true；table_21 全量扫描运行成功。
- 下一步：table_25 127 B 固定行全 offset/槽位探测，并用英文/简中语言表、赛事 DBID 与 schema 值域交叉验证。

## 2026-11-17 — 阶段 2：table_2（City）

- 结论：client/server 字节相同；56,293 行、stride=43；对 0..256 B header/footer 的所有尺寸精确组合穷举有 23 个尺寸候选，只有 header14/footer8 的候选同时满足全行 rdui、重复且唯一 DUNI（56,293/56,293）。经纬度槽位+1/+5 全行值域有效。L1。
- 身份：table_2 = city 高置信；DUNI@+34 与 row index/rdui@+30 全量成立；table_21 的 48,413 个 Scti 引用全部落入合法城市 rdui 集。Liverpool、Manchester、Madrid、München 名称/坐标/nation 对齐为 L2。`Cnti`@+10 是四个独立地名锚点支持的候选。
- 负结果：语言层仅 56,018 个 city 名对 56,293 行，275 缺口不猜；row+11..29 与若干 byte 仍未对齐 schema。
- 脚本：`scripts/b47_tables_big.py --table 2`；合并 JSON 通过 `--all` 更新；报告 `reports/dbdat_decode/DB_TABLES_BIG.md`。
- 定向检查：table_2 全量扫描通过，`--selftest` 4/4 true；JSON 已并入 table_2/table_21 两节。
- 下一步：table_25（Competition）全字段偏移/枚举族与 schema/name anchors。

## 2026-11-17 — 阶段 3：table_25（Competition）

- 结论：client 7,047 行×127 B；rdui@+114 与行序、重复且唯一 DUNI@+118 全行吻合（L1）。已纠正名称锚点：UEFA Champions League=DBID 1,301,394/row639；English Premier Division=DBID 11/row7；不照抄提示里的猜值。
- L2 字段：`ccti@+52` 以六洲知名赛事命名为 0..5，`cnti@+56` England=139/China PR=55，`cpcm@+64` North/South 两行都引用 parent row352/DBID150990。
- 负结果：仅3个业务字段获L2，未达10；`dbty`/`levl` 与 PLgn、crep、颜色、booleans、日期等仍未能从密集packed槽中唯一对齐。全行 byte/u16/u32 统计与10个语言名锚点保留，明确按验收线走诚实负结果，不伪造字段。
- 脚本：`scripts/b47_tables_big.py --table 25`；机读 JSON 已聚合 table_2/21/25；文档 `reports/dbdat_decode/DB_TABLES_BIG.md`。
- 定向检查：table_25 全量 scan 完成；`--selftest` 5/5 true。
- 下一步：table_3 用语言层 key、Team DUNI、Club names 和 extra_3 交叉收齐差的 9 行，再试成立年/颜色/声誉/坐标/Csti 字段。

## 2026-11-17 — 阶段 4：table_3（Club）

- 原 printable-name 链：client/server 各选 84,250 个候选（84,249 DUNI 单调链 + 首行特殊前缀），固定 stride 证伪。续攻扫描非打印 UTF-8 语言名之前 8..128 B 范围的 repeated DUNI；通过跨 client/server、归一化语言名称与 `key−1` 关系，恢复两条不可打印 UTF-8 候选锚点：`NK Željezničar Bosanska Krupa` 位于 NK Ključ/ NK Bratstvo 之间，`FC Concordia 03 Buckow/​Waldsieversdorf` 位于 Spandauer/Altonaer 之间。当前两侧各 84,252 个候选（DUNI 链 84,251 + 首行），语言层归一化命中 84,252/84,252；仍是候选切片而非通用 parser。
- 计数差异：加入两条 Unicode-name 候选后，未分配的终端辅助 ordinal 降为 84252..84258 共 7 条（client 每条25 B/server238 B，两侧无长度前缀字符串）。raw extra_3 尾部仍有 84250..84258 共9条记录；前两条不再计入 candidate 数量缺口，但不单独作为名称证据。对所有 English club 长度前缀名（87,296 条语言层记录的 UTF-8 长度2..58 B）及其前 8..128 B 的 Team DUNI/key relation 作宽扫，client/server 得到78,977/78,978候选，每侧仅两条填入本地递增gap，正是上述 Unicode 名称；未发现额外gap。另对11,029个未选 printable candidates 做窄扫，仅有一个不满足局部递增的 Old Etonians候选。`NK Rudar Kamengrad` 近邻候选仍被 Team DUNI/语言 key 证伪。
- L2 字段：`Csnm` 14/14 short-name 对齐；`Cnti/Cbni/Cccn` 5 个跨国锚点全对；`Ccty` 12/12 城市行序/名称对齐；`Cyfn` 14 个成立年锚点 13 个精确（Manchester City 存储 1894 vs 常见起源 1880）。共 6 个新 L2 命名字段。Cext/PLgn/Cedp 具体 raw-slot 猜测撤销；Clri 等候选撤回。
- Csti：Dalian Yifang server candidate slice +124 出现 18,602，等于已独立解析的 Team.Tsti table_21 rdui，并映射到 DBID 23,226,089；单个 L2 候选，不能推广通用偏移。Dalian Chaoyue 与七个知名俱乐部控制片段未命中各自 Team.Tsti 的预期 rdui/DBID 或重复 DUNI 形式。
- Crep：以 table_24 DUNI+12 的未证实 u16 作探索性 Team Reputation 排序 proxy，扫描 12 个知名俱乐部的 Club main/extra lanes；四源最高 Spearman ρ=0.034/0.402/0.328/0.593，未达 0.8。外部 FMPlayer FM24 profile 的 Liverpool=8900/Juventus=8500/Tottenham=7800 在四类候选片段无 u16/u32 字面命中，但页面未标具体 patch；Crep 仍未定位，不把弱相关或版本不明值升级。
- 坐标/颜色：22 个 Ccty 城市样本的精确 float32 坐标在四种 main/extra 片段均无命中；四俱乐部 RGB/BGR+常见 alpha 形式也无命中。Csti/Cyfn/坐标以外字段未强行命名。
- 产物：`scripts/b47_tables_big.py --table 3`；probe `tmp_b47/table3_probe.json`；报告新增 table_3 槽位、锚点及负结果。
- 下一步：table_extra_3 三路线与边界收尾。

## 2026-11-17 — 阶段 5：table_extra_3（Club auxiliary）

- 三路线：offset/length index（简单偏移/长度数组不单调、数组和不匹配）和固定步长（header/footer 0..256 穷举无整数 stride）均证伪；ordinal/template 路线恢复 client 84,259 行边界，server 84,259 ordinal sequence 与 53,572/53,592 个非空 Cyfn 同序交叉。
- client 边界由 ordinal + `Cyfn@+4` 年域（0/65535/1800..2100）筛选；拒绝 15 个贪婪误命中，实际改正 13 个 ordinal 位置。client 行长 min/median/max 8/79/1,861 B；server 5/331/5,779 B。终端 ordinal 84250..84258 客户端每条25 B、服务端238 B。
- 成立年：`Cyfn` client auxiliary row u16@+4；53,592 非空、30,667 null；14 个 named anchors 13 个 exact，保留 Manchester City 1894 对比 1880 的约定差异。server `00 6c 07 01` 的 1900 模板误报单列，不作为独立年份证据。
- 产物：`scripts/b47_tables_big.py --table extra_3`；probe `tmp_b47/extra3_probe.json`；报告新增三路线、边界和 Cyfn 结论。

## 2026-11-17 — 阶段 4 续攻：Csti / Crep / Club coordinates

- `Csti`：Dalian Yifang server table_3 candidate slice row+124 = 18,602，等于 Team.Tsti/table_21 rdui，并落到 stadium DBID 23,226,089；仅一个 named positive candidate。Dalian Chaoyue 与 7 个知名俱乐部控制样本没有同样的直接 rdui/DBID/DUNI 命中，不推导通用 offset。
- `Crep`：12 俱乐部 u16/u32 排序 lane scan 的最佳 Spearman ρ：client table_3 0.0335、server table_3 0.4022、client extra_3 0.3280、server extra_3 0.5930；reference 是未确证的 Team-row u16 proxy。FMPlayer FM24 Liverpool/Juventus/Tottenham 8900/8500/7800 的小端 u16/u32 字面值在四类候选切片均 0 hit，页面 patch 未标明；字段继续未定位。
- `CLat/CLon`：22 个 Ccty city-linked 样本的 table_2 f32 坐标值在 main/extra client/server 片段 0 hit；支持“经 Ccty 派生”，不命名直接槽。
- `table_extra_3` raw 终端 ordinal 84250..84258 共9条，client/server 均无长度前缀字符串；client ordinal+Cyfn 后19 B suffix 九行完全相同，server ordinal 后234 B body 有226个恒定 byte offsets、仅8处变化。当前超出主表候选数量的是84252..84258七条，身份/main-byte slices未分配；模板字节不作身份名。
- 产物：`scripts/b47_tables_big.py`、`reports/dbdat_decode/DB_TABLES_BIG.md`、`db_tables_big.json`、`CLUB_STADIUM.md`；Csti/Crep/coordinate 结果保守留候选或负结论。

## 当前验收状态 / 后续

- table_2 identity/layout、table_21 全槽位表、table_25 127 B 全槽位表（仅 3 个 L2 字段，诚实未达 10）、table_3 六个 L2 字段和 table_extra_3 三路线均已写报告/机读 JSON。
- table_3 两条不可打印名称候选已补入两侧链，仍有 7 个 terminal auxiliary ordinals 的身份/主表边界未解；Club 其他 schema 字段与 city row+11..29 未解。保留为负结果，不扩写成已解。
- 首次 worktree-only 回归为 4 PASS / 0 FAIL / 8 SKIP；缺项均是 ignored decoded/decrypted/save 输入。为遵守“不复制输入”并使用已存在的只读样本，给 runner 增加 `--fixture-root`：读取 `<work-root>\\fm24`，所有输出继续写本 b47 worktree；`modding_census_selftest.py` 同样接受只读 fixture root。重跑 `py -V:3.12 -I scripts/run_regression.py --fixture-root <work-root>\\fm24` 得 **12 PASS / 0 FAIL / 0 SKIP（155.3s）**，包括 12 DBC payload + whole-file byte-exact、8 saves/8,977 members、census 和官方写链自检。未复制输入或写主树/游戏/User Documents；测试生成的 tracked QA baseline 与 encoder outputs 已还原，临时 untracked census/TOC/repack outputs 已清理。
- 全工作区 L4=0。
