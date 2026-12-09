# AGENTS.md — fm24-db

FM24 `.dat` 数据库格式逆向与双向读写工程的工作仓库。**本文件是仓库唯一导航/主文档**；结论以台账、脚本输出和机读产物为准，叙事性总结不是验收依据。

## 0. 项目地图

| 路径 | 作用 |
|---|---|
| `AGENTS.md` | 唯一主文档：地图、目标、约定、入口、边界 |
| `prompts/` | 各任务（tNN）原始任务说明，历史归档 |
| `scripts/fm24_config.py` | 统一路径/依赖配置（新脚本必须使用） |
| `scripts/` | 解码/普查/复算/回归脚本（Python 3.12） |
| `scripts/t145_final_regression.py` | 24 项核心自检 + schema 守卫的回归套件 |
| `reports/` | 公共 schema 与正式机读结论 |
| `reports/club_nation_subtable_schema.json/.md` | 公共 schema（当前 v11.3，21.4 MB / 89 KB） |
| `reports/other_tables_schema.json`、`reports/xml_denominator_coverage.json` | 13 张非主表槽位裁决（280 KB）、1,034 occurrence 分母台账（338 KB） |
| `evidence/fm24/` + `evidence/MANIFEST.json` | 旧证据库只读快照（带 SHA-256） |
| `scratch/<任务>/` | 临时实验、会话与 IDA 产物（不入验收，大部分不入版本库） |
| `scratch/t01/LEDGER.json` | 逐条验收台账（142 条，末条 E142） |
| `scratch/data/` | `.dat` 输入数据（git 忽略，需自行准备，严格只读） |
| `fm24_worktree/` | 本地 git worktree，非主工作区 |

## 1. 目标与当前状态

| 阶段 | 目标 | 状态 |
|---|---|---|
| 一 | 编号表零误差解码 | 已达成：79/79 编号表 + 13 特殊成员 + summary.dat，13/13 `.dat` 档案纯 Python diff=0 |
| 二 | 表身份与行边界映射 | 已达成：三主表行框自证闭合；剩余少量非主表语义未命名 |
| 三 | 字段语义映射 | 进行中：大三主表净覆盖 568/663 = 85.7%（毛覆盖 568/1034 = 54.9%）；Wave 15 t146/t147 增量 Club 227/267 = 85.0%、Nation 191/201 = 95.0%，待并入下一版 schema |
| 四 | 双向读写与验证 | 已达成：79/79 位级回写 + editor.exe 机器码回读；完整游戏内加载（L4）仍未做 |
| 五 | 人物属性 | 已纳入范围：球员 54/54 PDxx，非球员 34 项属性；见 t126 / t137d |

- **身份与拓扑（2026-11-24 快照）**：分支 `main`，HEAD `2b11ee9`，292 提交；36 条 `tNN-短名` 历史分支保留；远端 `origin = github.com/van152/fmdb.git`，`origin/main` 与本地 HEAD 一致（无待推送差异）。磁盘：`.git` 211 MB、`scratch` 4.4 GB、`reports` 22 MB、`evidence` 17 MB。
- 主 schema 的 `pointer_artifacts` 节记录 `other_tables_schema.json` 与 `xml_denominator_coverage.json` 的路径与 SHA-256。

## 2. 边界与硬约束

- **证据分级**：L1 自检 / L2 独立事实对照 / L3 exe 静态或机器码仿真证据（注明二进制、VA、来源）/ L4 完整真机加载（当前 `L4=0`）。候选不写成结论，负结果原文保留不删改。
- **外部数据只读**：游戏库、旧证据库、`scratch/data` 中的原始 `.dat` 一律只读；引用旧证据须经 `evidence/fm24/` 快照 + `MANIFEST.json` SHA-256。
- **工具链**：Python 3.12；核心脚本提供 `--help` 与 `--selftest`，退出码 0/1/2。
- **路径**：新脚本不得硬编码 `D:\`、`Z:\` 等绝对路径，统一用 `scripts/fm24_config.py` 提供的变量（可用环境变量覆盖）。
- **Git**：提交信息 `feat/fix/docs/chore(tNN): 摘要`；大数据/二进制不入库；`reports/` 与 `scratch/t01/LEDGER.json` 受回归套件保护，测试不得写入。
- **落地位置**：临时实验进 `scratch/<任务>/`，结论进 `reports/`，机读结果与报告同名成对。
- **口径提醒**：叙事总结中的 editor.exe 验证是 Unicorn 机器码仿真（L3 扩展），不等同于 L4 完整游戏加载，两个说法不矛盾但不要混用。

## 3. 环境与可复现

Python 3.12（`py -V:3.12`）；`zstandard` 使用 vendor 版。路径由 `scripts/fm24_config.py` 统一解析，可用环境变量覆盖：

| 环境变量 | 默认值 | 用途 |
|---|---|---|
| `FM24_ROOT` | 脚本所在仓库根目录 | 仓库根 |
| `FM24_LEGACY_DIR` | `<work-root>\fm24` | 旧证据库 / 二进制输入 |
| `FM24_GAME_DIR` | `<steam-lib>\steamapps\common\Football Manager 2024` | 游戏安装目录 |
| `FM24_DATA_DIR` | `<ROOT>/scratch/data` | `.dat` 输入数据（被 git 忽略，需自行准备） |
| `FM24_VENDOR_DIR` | `<FM24_LEGACY_DIR>/tools/python` | vendor 依赖 |

`scratch/data` 不入库；没有原始 `.dat` 数据时只能跑 `--selftest` 中纯常量断言。`scratch/` 下除 `t01/LEDGER.json` 外全部停止跟踪；全量回归依赖的机读产物需先运行对应 `--build` / `--selftest` 生成（本地已存在则直接使用）。

```bash
# 真实重跑 24 项核心自检 + 当前 schema 守卫（约 3 分钟）
py -V:3.12 -B scripts/t145_final_regression.py --selftest

# 只读快检：直接读取上一次的 regression_matrix.json，不重跑测试
py -V:3.12 -B scripts/t145_final_regression.py --cached

# 历史 v11 schema 校验器（冻结输入在 scratch/t77/frozen/）
py -V:3.12 -B scripts/t77_schema_v11.py --verify
```

`--selftest` 会把产物清单中缺失的文件判为失败。当前 schema v11.3 内部一致性由 `t92_schema_v113.py --selftest` 覆盖。

## 4. 覆盖率基线（2026-11-18 冻结快照 + 增量）

来源：旧库机读证据聚合（`server_tables_census.json` + `db_tables_big.json` + `editor_schema/master.json`；聚合脚本已移植为 `scripts/baseline_coverage.py`）。这是估算不是指标：50 张 unknown 表分母未知，真实语义覆盖率可能更低。更新命令 `py -V:3.12 -I scripts/baseline_coverage.py --check` 的数字仍应 OK。

| 层 | 进度 | 依据 |
|---|---:|---|
| 容器/目录/解压 | ~95–100% | tad. v3569 + FMF + Zstd 全解；client_db 31 项、server_db 77 项、lang_update_db 352 项边界全过 |
| 表身份 | ~13% | 59 数值表：5 confirmed（2=city, 3=club, 21=stadium, 24=team, 25=comp）、4 candidate、50 unknown；18 辅助成员 15 个无角色 |
| 行边界 | ~51%（字节）/ ~68%（表数） | 37 定长 stride 候选 + 2 空 + 1 已闭合；18 变长未解；server_db 242 MB payload 中 50.7% 有已解析行模型 |
| 字段语义 | ~1.5% | 2,144 schema 字段中约 33 个可命名；只算已映射 9 实体（1,175 字段）约 2.8% |
| people_db 语义 | ~1.5% | 658,011 行链 100%（L1）；身高/体重/DOB/Pcex/Pcti/Pcjd 约 6 字段 L2；位置码 4/14；PDxx 属性 0/40（负结果） |
| 历史库 | 结构 ~70%，语义 ~5% | pl/non_pl 索引与行链 L1 闭合；履历字段语义基本未命名 |
| summary.dat | 身份/布局 100%，字段 0% | b51 为逐槽穷尽负结果 |

工作量集中度：club(433)+nation(346)+person(271)+comp(255)+player(179) 占 2,144 字段的 69%，其中 club/comp/nation 语义覆盖 0–2% → 攻通用映射结构，不做单字段攻坚。纯字节统计在 packed 区已证伪殆尽，边际收益归零；杠杆在 `editor.exe` 内的字段槽位映射结构。

**验收增量（按台账，冻结快照不改写）**：

- E89–E99：t9/table_extra_9/t10 双档行框闭合；nation 30+5 L3、club 主行 13 L3、comp 主行 49 L3；三张主表行框全部自证闭合（nation 13 B / club 12 B / comp 12 B + 9 B footer，per-table identity 宽度必须逐表自证）。
- E100–E120：schema v8→v9→v10→v11（v11 为 additive-only，22 个 v10 根节逐字节不变，`--verify` 63/63）；club 主行 L3 21→43、comp 主行 49（复查 0 新 L3，诚实负结果）、nation 主行 5（327 unmapped 复查 0 新 L3 / 9 转 held）；comp 集合 7 个非空集合物理文法 + 4 条引用 lane L3；EDsc 分发闭合（非 4CC，key 归一化后查表，非持久化字段）；1,034 occurrence 真实分母，物理覆盖 110/1034 = 10.6%；v11 主 JSON 做体积治理，13 张非主表与分母台账拆为独立文件并通过 SHA-256 指针关联。
- Wave 15（t146–t161）：EDfx 悬案 L3 终局闭合（纯运行时/编辑器规则层 UI 投影，无 `.dat` 持久化槽位）；Club 净覆盖 81.9%→85.0%、Nation 87.7%→95.0%（仅余 10 缺口）；Comp 7 集合闭合 5 个 L3；62 张剩余编号表语义目录、16 个特殊成员 + summary.dat 16/16 闭合目录、8 张高频非主表 167 槽 L3 闭合；**13/13 `.dat` 双向无损回写大满贯**（people_db 65.8 万行 `diff=0` + editor.exe 回读；6 个历史档案块级无损；22 语种 704 成员 `diff=0` + 变长中文译名修改回读）；157.6 MB SQLite 数仓 v2（0.03–0.09 ms）；跨库质检检出 `non_pl_hist` 62,257 个官方悬空 `person_uid`；一站式纯 Python SDK（t157）；L4 预备包（t158，`L4=0`）。

## 5. 外部只读引用

本工作区不复制大资产；以下路径一律只读。

- **旧证据库** `<work-root>\fm24`（冻结，2026-11-18 起不再写入）：已快照进 `evidence/fm24/`（见 `MANIFEST.json`）的除外，其余按原始路径引用：`reports/dbdat_decode/people_evidence/`、`reports/dbdat_decode/ida/`（人物证据与伪代码）、`reports/reverse_engineering/`（86 份伪代码 + `ida_focus_results.json`）、`reports/editor_schema/` 其余与 `reports/editor_gen/*_evidence/`、`scripts/`（`modding_read_dbdat.py`、`modding_db_names.py`、`b47_tables_big.py` 等旧解码器，按需回链复用不搬运）、`reports/qa/REGRESSION_BASELINE.json`。
- **IDA / 二进制**：`<work-root>\fm24\ida\editor_merge_v2.i64`（501 MB，不复制；IDA 会话产物只写 scratch）；`<work-root>\fm24\input\editor.exe`、`fm.exe` 为静态分析对象；`<work-root>\fm24\reports\qa\IDA_PROVENANCE.md`（已快照）是 L3 来源登记规则，引用 exe 地址必须遵守。
- **游戏安装库**：`<steam-lib>\steamapps\common\Football Manager 2024\data\database\db\2430\2430_fm\`（`client_db.dat`、`server_db.dat`、`lang_update_db.dat`、`people_db.dat`、`basic_people_db.dat`、`summary.dat`、`pl_hist_*`、`non_pl_hist_*`）。
- **范围外**：`<work-root>\fm27\` 是独立项目，不在本工作区操作范围。

## 6. 仍开事项

1. 大三主表剩余语义缺口（Club 40 + Nation 10 + Comp 20 = 70 个，均有精确阻断点）及下一版公共 schema 合并。
2. Comp 集合层剩余 2 个 `held` 集合（`+0xe8`、`+0xc0`，其余 5 个已由 t148 L3 闭合）。
3. L4 完整真机游戏加载验收（t158 已生成最小化补丁预备包与核对清单 `L4_CHECKLIST.md`，当前仍标 `L4=0`）。
4. EDfx 上游持久化来源已由 t149 L3 闭合（纯运行时/编辑器规则层 UI 投影，无 `.dat` 槽位），不再作为悬案。
