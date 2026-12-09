# b50 进度检查点

## 恢复检查（2026-11-17）

- 按恢复指令重读 `<work-root>/fm24/prompts/b50_serverdb_census.txt`；此前 `tmp_b50/PROGRESS.md` 不存在。
- 分支 `work/b50-serverdb-census`，起始 HEAD `f66cd37`；恢复时最近 5 条历史中没有 b50 提交，工作区仅有本轮未跟踪产物。
- 安全边界保持：只读安装目录；`table_21` 只保留 FMF 目录项 stub，未解压/分析其 payload；游戏与编辑器未启动；L4=0。

## 阶段 1：77 项目录与全量结构初筛（未提交）

- server_db.dat 目录共 77 项：59 个数值 `table_N` + 18 个辅助成员。按 count 升序整理报告。
- 排除 table_21 外，逐成员记录 payload 尺寸/头部/count、边界算式或诚实未解、定长槽位变化、repeated-u32 探针、字符串线索及可用 schema entity 字段序列。
- 当前 mapping 分档：确认 table_2/3/21/24/25（21 为 b47 排除项）；候选 table_7/8/10/41；其余未知，不假定 client/server 编号对应。
- 产物草稿：`scripts/b50_serverdb_census.py`、`reports/dbdat_decode/DB_SERVER_TABLES.md`、`reports/dbdat_decode/server_tables_census.json`。

## 阶段 2：高优先级锚点（未提交）

- `table_extra_24`：全量 L1 得到 `12 + 84,507×82`，ordinal 0..84,506 全部吻合。剥离 ordinal 后变化偏移严格为 +10/+11/+81；+10 的 u16 为 45 个值、范围 0..1799；+81 计数 `{0:79890, 2:4616, 99:1}`。未发现可与 Team schema 字段或独立 L2 锚点对齐的依据，按“可观察变化槽穷尽、业务语义无可命名字段”记录，不把未知说成无语义。
- `table_24`：行边界仍未闭合；沿用 14 个知名俱乐部的 Team.Tsti→table_21 rdui→球场身份/坐标 L2 交叉，未声称通用 Team serializer 已解。
- `table_2`：固定 43 B 候选，DUNI 候选位于 row+34；row+1/+5 的 float32 在 56,293 行均落入纬度/经度合理区间。DUNI 5 的样例 `(51.05434, 3.71742)` 对应 Ghent 城市中心坐标，报告将 `Clat/Clon` 保守标为候选并注明 L2 样例。
- 其他名称 L2 样例：table_3 的 Club 名称锚点；table_7 publication 名称/URL；table_8 language 名称；table_41 currency 名称。table_41 的 173 条变长记录由现有结构解码器完整消费（L1），第一字符串槽与 `dbnm/Cnam` 的具体归属仍候选。

## 阶段 3：table_extra_3 终攻（未提交）

- 重跑 `extra_tables_verdict.py` 的 offset/length、header-offset、fixed ordinal、slot-stride、index-string、periodic-u32 与旧 ordinal 扫描测试；保留旧扫描 9 B 近邻反例。
- 新模板路线：按 ordinal 顺序使用 row+20 的 `00 6c 07 01` 签名；84,199 个首选位置直接命中，剩余 60 个 ordinal 通过 128 次 fallback 候选测试补齐。全量 84,259 个位置均满足 ordinal + 模板，边界长度 25..4,827 B、平均 415.4955 B，最后一条延至 EOF，形成 **L1 template-anchored boundary candidate**。不把贪心 raw ordinal 位置误作行首。
- 年份滑窗候选 `1800..2100` 的主要命中与重复 `00 6c 07 01`（u16 读为 1900）模板重叠；排除模板碰撞后没有稳定年份槽。字段语义仍无可信命名。

## 验证与下一步

- 最终脚本 `--help` 有完整参数说明；`py -V:3.12 -I scripts/b50_serverdb_census.py --selftest` 最近一次 **14/14 true**，目录项 77、数值表 59、辅助项 18。脚本/报告为 L1 观察 + 明确 L2 外部锚点，无 L3 新证据、L4=0。
- 最终交付：`DB_SERVER_TABLES.md`（77 个逐项小节）、`server_tables_census.json`（约 794 KB）、`b50_serverdb_census.py`、`HANDOFF_B50.md`。报告按 count 排序；table_21 是明确排除 stub，没有解压/分析 payload。
- 当前主要未解：多数未知号表保持 no_named_field；table_3/table_24 的通用主表边界与剩余业务槽位未解；table_extra_24 的三个变量槽位语义无可命名；table_extra_3 的 template-anchored 行边界仅 L1 candidate、字段语义未知。mapping 候选/未知未强行猜测。
- 权威回归 `py -V:3.12 -I scripts/run_regression.py`：**12/12 PASS，0 FAIL，0 SKIP**。为弥补该 worktree 未检出的只读大数据输入，临时创建指向主树 `dbc_decoded/`、`decrypted/`、`save_decode/samples/` 的只读 junction；回归全程输出留在 b50 worktree，结束后只删除三个 worktree junction 并确认主树目标仍存在。回归生成的 QA/编码索引文件已还原，未纳入本任务改动。
- 机读总结：in-scope 数值表 58；其中 37 个 `14+N×stride+8` L1 算术候选、18 个边界未解、2 个空表、table_41 全量变长记录消费；table_21 为排除 stub。L2 命名样例 6 张表（2/3/7/8/24/41），其余显式 no_named_field；JSON 中确认/候选/未知分档完整。
- `reports/dbdat_decode/HANDOFF_B50.md` 已写，记录范围、边界、回归及证据等级。
- 核心产物提交：`9a4c488`（`feat(dbdat): server 77项普查与边界探针`）。本次最终 selftest 14/14 true；最终全量回归再次 12/12 PASS、0 FAIL、0 SKIP。
- HANDOFF/进度提交：`515c8a7`（`docs(dbdat): handoff server census findings`）；核心产物提交：`9a4c488`。工作树清洁，无合并或推送。
