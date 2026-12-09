# W3-06 任务（nemotron #2）：FM27 数据库实用查询/导出命令行工具箱（`scripts/w3_06_fm27_cli.py`）+ 中文上手体验手册（`docs/USER_GUIDE.md`）

请先阅读 `AGENTS.md`、`scripts/fm27_config.py` 和以下已验收通过的现成模块（全部只读调用，禁止修改这些文件！）：
- `scripts/w2_01_fm27_reader.py`（79/79 编号表 7.47s 全闭合解码）
- `scripts/w3_03_named_export.py` + `scripts/w3_03_language.py`（具名列绑定 + 英文/中文译名辅助）
- `scripts/w3_03_summary_l3.py`（`summary.dat` 真 C 文法解码）
- `scripts/w1_02_special_members.py`（姓名池 `name_table_extra_0/1/2` + `club_links` 等）
- `scripts/w1_04_history_db.py`（6 历史档案 924 万条职业履历查询）
- `scripts/ext1_basic_people.py`（701,095 人物基础记录 CA/PA/DOB/UID）
- `scripts/w3_01_fk_graph.py`（79 表外键图谱）
- 可选延迟探测（存在且可 import 时启用）：`scripts/w1_05_lang_db.py`、`scripts/w3_05_extra_l3.py`、`scripts/ext1_people_pure_py.py`。

## 任务目标（让用户能直接一键上手把玩 FM27 全库！）

1. **实用命令行工具箱：`scripts/w3_06_fm27_cli.py`**（仅依赖 Python 3.12 标准库 + `zstandard` + 上述本地脚本，支持 `--help`、`--selftest`，退出码 0/1/2）：
   - `status`：一键输出 FM27 全 13 个 `.dat` 档案清单与已接入子系统状态。
   - `club <query>`：按 UID 或名称子串（支持英文名，若中文译名可查则同时支持中文搜索如 `曼联`/`皇马`/`巴萨`/`拜仁`！）查询俱乐部详情（UID、名称、所属国家、城市、关联球队、主场球场、联赛、俱乐部关联 `club_links`）。
   - `nation <query>`：按 UID 或名称查询国家 + 男足/女足双 `NATIONAL_TEAM_CONTAINER` 容器概况。
   - `comp <query>`：按 UID 或名称查询赛事详情。
   - `person <query>`：按 UID 或人名子串（结合 `name_table_extra_0/1/2` 与 `basic_people_db`）查询人物基础卡（UID、姓名、ptype、CA/PA、出生年等）+ 自动联动 `w1_04_history_db` 拉出该人物的完整球员/教练职业履历！
   - `top-players --limit 20`：按 `basic_people_db` CA/PA 列出 FM27 Top 球星榜（带真实姓名、UID、CA、PA、出生年）。
   - `summary`：直读 `summary.dat` 展示全库 6 大洲、251 国、俱乐部/城市/男女足统计 Top 15。
   - `export-csv <clubs|nations|comps|stadiums|top_players> --out <path> [--limit N]`：一键导出 UTF-8-SIG（Excel 直接双击无乱码）CSV 文件，方便用户直接用 Excel/Python 体验！
   - `--selftest`：端到端实测以上全部子命令（`status`, `club 680`, `nation 765`, `comp 11`, `person 28049320`, `top-players --limit 5`, `summary`, `export-csv` 到 `scratch/w3_06_cli/out/`），全部验证非空、数据自洽、退出码 `0`！

2. **中文上手体验手册：`docs/USER_GUIDE.md`**
   - 写一份清晰、接地气、可直接复制粘贴 PowerShell 命令的中文使用手册，涵盖：
     - 环境说明（`py -V:3.12 -B`，原盘绝对只读安全保障）；
     - `w3_06_fm27_cli.py` 全部常用查询与导出示例（含实测输出样例）；
     - 底层各专业模块速查表（79 表解码、双向回写、历史库、语言库、人物库、`summary.dat`、一键回归套件 `w3_04_regression_matrix.py`）；
     - 当前已覆盖能力与尚未完成的边界说明（诚实标明 L4=0）。

## 交付与验收

- 只写 `scripts/w3_06_*.py`、`docs/USER_GUIDE.md`、`scratch/w3_06_cli/`。
- 产出 `scratch/w3_06_cli/out/DONE.md`、`REPORT.md`、`cli_selftest.json`。
- 硬验收：`py -V:3.12 -B scripts/w3_06_fm27_cli.py --selftest` 退出码 `0`。
