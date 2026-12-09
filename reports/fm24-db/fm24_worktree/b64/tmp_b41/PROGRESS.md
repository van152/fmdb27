# b41 进度检查点

工作区：`<work-root>\fm24_worktree\b41`，分支 `work/b41-attrblock`，起始 HEAD `a5047bd`。只读输入为 `archive/people_bins/*` 与 b36 记录；b36 已读脚本/数据只复制或读取，不写入。

## 阶段 0 — 约束与基线盘点（完成）
- 已完整阅读 `<work-root>\fm24\AGENTS.md`、`README.md`、本 worktree `AGENTS.md`、`reports/dbdat_decode/PEOPLE_FIELDS.md` 及 `tmp_b36/PROGRESS.md`（P1–P19）。
- 工作树起始干净；当前分支 `work/b41-attrblock`，HEAD=`a5047bd`。
- Python 环境确认 `py -V:3.12` = 3.12.10，numpy 1.26.4；源 people_db 400,443,970 B、basic 摘要 54,060,043 B。
- b36 P19 仅是候选偏移/取值现象，尚无语义证据；不可把这些候选直接当结论。现有 `PEOPLE_FIELDS.md` 仍将位置/PDxx 列为未解。
- 证据边界遵循 L1/L2/L3/L4，禁止启动游戏/编辑器或写 junction/游戏/用户数据。
- 探针脚本/输出将只放 `tmp_b41/`；正式交付放 `scripts/` 与 `reports/dbdat_decode/`。

## 阶段 1 — 当前数据源复核与字段族盘点（完成）
- `player.xml` 字段目录含 **14 个位置字段**（Pgoa、Pdls、Pdce、Pdrs、Pdmc、Pwbl、Pwbr、Pmls、Pmce、Pmrs、Paml、Pamc、Pamr、Pace）和 **54 个 `player_attribute` 字段**。所谓 40×PDxx 核心属性不是 schema 全部 PDxx；另有 GK/foot/Versatility 字段，必须避免把 54 项无依据地截成 40 项。
- 已复现当前 `people_db_streamed_b22.bin` SHA-256=`21686a985e32ebaf8ced73478058e69720be061d08be499be89e4d441f0f2fbd`（与 b22 报告一致）。
- **重要纠偏：旧 `<work-root>\fm24\tmp_b36\rows.pkl` / `basic_walk.npy` 与当前 basic 文件不匹配，不能拿来做全量统计。** cache 的 basic ordinal 0 被写成 pid=50,331,648，而当前 `basic_people_db.uncompressed.bin` 按当前解析 ordinal 0→pid 3；旧 strict index 因此制造 4,312 条重复 ord=0 假命中（总行 662,324），另有首记录起点从 trailer offset 45 而不是实际 payload offset 6 起算。缓存保留只读，未改写。
- 使用当前 basic 原件的序号→pid 对照重建主行链：658,011 个唯一 ordinal/pid，连续覆盖 people_db offset 6..400,443,942，文件尾余 28 B；行头 variant 分布与五类摘要主体一致（v2=476,158、v1=166,064、v4=9,839、v3=4,757、v5=1,193）。该链和现有 662,324 行缓存计数有差异，后续以当前字节的严格 ordinal/pid + 行头一致性为准，并在报告登记此负结果。
- **位置向量（variant 2/3）**：14 个槽值位置为 row+34、row+36..+48；row+35 恒为 `1`。v2/v3 共 480,915/480,915 行所有槽为0..20。可独立复核的 FM Scout rev=24.0 Natural-20 锚为8/8，覆盖 Pdmc+39、Pmce+41、Pamr+45、Pace+46 四码；Pgoa+34 与 Pdce+37 仅保留较低置信角色候选。14码的完整候选顺序见 map，但其余码位未独立定级；不宣称完整 L2 映射。
- **属性候选（variant 2/3）**：row+49..+102 的54 B窗口全窗 `<=20`：v2 471,802/476,158（99.0852%）、v3 4,727/4,757（99.3694%）、合计476,529/480,915（99.0880%）；零值占79.6184%，越界byte 252..255。54个字段与schema顺序/40核心边界未逐码对齐，PDxx byte index=0。
- **v1另查**：row+21 u8[54] 是最佳范围候选（161,970/166,064 全窗0..20，97.5347%，但91.2962%零cell）；row+22 u16[14] 为132,431/166,064（79.7470%）全窗合规。两者都保留为稀疏/混合候选，不认定为属性或位置字段。
- 独立参照：当前可复核的 FM Scout rev=24.0 Natural-20 对照为8个单点/8个匹配，覆盖4个位置码；追加查询中未能核实的其余候选页面不计L2。rev24.0与本地24.3.0不作同补丁宣称。EFEM24.3.0仅0–100归一化值，GitHub `MadsMarius/FM24` CSV仅38行非目标名单且无版本证明；没有获得原始1..20属性表，因此属性L2样本数0。未用L1字节复读冒充L2。

## 阶段 2 — 当前链复核、位置映射与 PDxx 负结果（完成）
- `scripts/modding_people_attrs.py` 已复核：只读当前源，基于当前 basic ordinal/PID 重建658,011行，不读旧缓存、不写archive；`--help`完整。`--selftest` 12/12结构/指定参照检查 PASS；`--verify`抽样20/20具名v2/v3向量，8/8可复核 Natural-20 对照仅覆盖4码，候选宽口径角色检查20/20；14码全序仍是候选而非已解。
- `POSITION_SAMPLE_PEOPLE` 使用的 Ramos 角色样本为 PID 7458272（Central Defender；较低置信）。此前追加的 Theo/Robertson/Cancelo/Vinícius/Bruno/Maddison/Rashford/ML-MR 等 Natural-20 页面在实时检索中未能独立核实，已从 L2 锚点集合移除；它们不再用于字段定级。
- `scripts/modding_people_attrs.py --map/--verify`和 `PEOPLE_ATTRS.md` 已更新：v2/v3 14槽候选顺序列出，但仅6码有部分支持、其中4码有精确 Natural-20 锚；marker +35 恒为1但语义未解；PDxx 54 B候选保持字段映射null，明确走验收负结果分支。v1 +21 u8[54]/+22 u16[14]分层候选及排除原因已记录。
- 修正 `scripts/modding_people_fields.py`：默认不在只读 archive 写 basic pickle；strict row index 从当前 basic ordinal/PID 与行头重建。`--verify`当前链658,011行、22/22身高体重样本（CR7用PID735216+唯一packed-date候选），Pcex签名448,255、真实日期249,701、null198,554、缺席209,756；R1/R2 76,089行。
- `PEOPLE_FIELDS.md`、`people_field_map.json`、`people_field_verify.json`已更新；旧full-pop Pcti/Pcjd计数撤回并注明当前链重算待办。CA/PA无第三独立源，仍medium/弱；L4=0。

## 阶段 3 — 回归与交付（完成）
- `py -V:3.12 -I scripts/run_regression.py`：12/12 PASS、0 FAIL、0 SKIP（177.4s）；回归生成的非任务产物已还原。
- `scripts/modding_people_attrs.py --selftest`：12/12 PASS；`--verify`：20/20样本定位、8/8 Natural-20锚，状态明确为 partial；`--map/--verify` 机读产物与此口径一致。
- `scripts/modding_people_fields.py --verify`：当前链658,011行、22/22身高体重及DOB样本，命令退出码0。输出 JSON 只出现运行耗时差异，已还原避免无意义改动。
- 主交付提交：`cf2ecf1f3e3b88ddd38145d92917cb975ba94257`；证据措辞纠正：`a1d1f50b2f5662254d786cd107f07b38a8c72f58`。交接文件 `reports/dbdat_decode/HANDOFF_B41.md` 已撰写，列出交付、证据边界、验证结果和提交哈希。
- 约束复核：未启动游戏/编辑器，未写受约束目录；L4=0。
