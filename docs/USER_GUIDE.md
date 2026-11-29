# FM27 数据库实用查询/导出工具 — 中文上手体验手册

对应脚本：`scripts/w3_06_fm27_cli.py`。

本手册面向希望“一键上手把玩 FM27 (`2700_fm`, DB 版本 `0x0FA0` = 4000) 全库”的用户。所有命令均在 `<repository>` 仓库根目录下执行，全部 .dat 输入**严格只读**，脚本只向本仓库 `.work/` 写入，不会触碰游戏安装盘 `<configured drive>\` 或用户真实文档目录。

---

## 1. 环境说明

### 1.1 Python 运行方式

全部脚本统一使用预装 Python 3.12（已含 `zstandard`、`sqlite3` 等）：

```powershell
py -V:3.12 -B scripts/w3_06_fm27_cli.py --help
```

- `-V:3.12`：锁定 Python 3.12 解释器（项目强制要求）。
- `-B`：不生成 `.pyc` 缓存，避免在只读/共享目录产生写入。
- `--help`：打印子命令与参数说明，退出码 0。

退出码约定（所有核心脚本一致）：
- `0`：成功
- `1`：校验失败（数据不一致、断言未通过）
- `2`：参数错误或致命错误（缺失依赖、路径不可用）

### 1.2 原盘只读安全保障

- 输入：`<FM27_GAME_DIR>\shared\data\database\db\2700\2700_fm\` 下的 13 个 `.dat` 档案，通过 `fm27_config.cfg` 只读解析，**不修改任何一个字节**。
- 动态调试：本工具**不启动 `fm.exe` / `editor.exe`，不 attach 进程**，证据等级最高为 **L3（编译器静态分析）**，**L4 = 0（未进行真机完整加载）**。
- 写入范围：仅 `<repository>\scratch\w3_06_cli\` 及其 `out/` 子目录。

### 1.3 前置条件

确认 13 个 `.dat` 档案齐全（可用 `status` 子命令自检）：

```powershell
py -V:3.12 -B scripts/w3_06_fm27_cli.py status
```

实测输出样例（节选）：

```
FM27 数据库状态（DB 版本 0x0FA0 = 4000）

13 个 .dat 档案（只读）:
  OK   server_db.dat                68,764,863 B
  OK   client_db.dat                15,995,917 B
  OK   people_db.dat                76,492,617 B
  OK   basic_people_db.dat          12,541,437 B
  OK   lang_db.dat                  90,962,133 B
  OK   lang_db_general.dat          268,919 B
  OK   summary.dat                  5,717,172 B
  OK   pl_hist_dt.dat               74,658,725 B
  OK   pl_hist_id.dat               2,573,767 B
  OK   pl_hist_index.dat            3,840,647 B
  OK   non_pl_hist_dt.dat           31,398,008 B
  OK   non_pl_hist_id.dat           1,870,301 B
  OK   non_pl_hist_index.dat        4,173,352 B
  合计: 389,257,858 B

子系统接入状态:
  [OK] 79 表编号表解码 (w2_01_fm27_reader)
  [OK] 具名列绑定 (w3_03_named_export)
  [OK] 语言库译名 (w3_03_language)
  [OK] summary.dat C 文法 (w3_03_summary_l3)
  [OK] 特殊成员 / name_table_extra / club_links (w1_02_special_members)
  [OK] 历史职业履历 (w1_04_history_db)
  [OK] 人物基础库 (ext1_basic_people)
  [OK] 可选 w1_05_lang_db
  [OK] 可选 w3_05_extra_l3
  [OK] 可选 ext1_people_pure_py

证据等级: L1 字节闭合 / L2 跨档对照 / L3 编译器静态分析 / L4=0（未启动游戏或编辑器）
```

---

## 2. 常用查询子命令

### 2.1 club <查询> — 俱乐部详情

按 **UID（数字）** 或 **名称子串**查询。以下 UID 均为占位符，请替换为自己的输入。

```powershell
python -B scripts/w3_06_fm27_cli.py club <uid>
python -B scripts/w3_06_fm27_cli.py club "Example"
```

结构输出示例（名称为占位符）：

```
======================================================================
俱乐部 UID: <uid>   编号表序号: <ordinal>   标志位: <flag>
  名称: Example Club / Example Club
  短名: EXM
  所属国家: Example Nation / Example Nation (UID <nation_uid>, 序号 <ordinal>)
  城市: Example City / Example City (UID <city_uid>, 序号 <ordinal>)
  所在联赛: Example Competition / Example Competition (UID <comp_uid>, 序号 <ordinal>)
  主场球场: Example Stadium / Example Stadium (UID <stadium_uid>, 序号 <ordinal>)
  关联球队(TEAM) UID: <team_uid>   序号: <ordinal>
  club_links 关联:
    <uid_a> <-> <uid_b>
```

字段说明：
- **所属国家**：来自 `server/10` 国家表（通过 club 字段 `0/0` 国家序号关联），中英译名来自语言库表 9。
- **城市**：来自 `server/2` 城市表（字段 `0/4`）。
- **所在联赛**：来自关联球队 `server/24`（TEAM, flag=10）的 `10/3` 联赛序号 → `server/25` 赛事表。
- **主场球场**：TEAM 的 `10/6` 球场序号 → `server/21` 球场表。
- **club_links**：`server_db` 特殊成员 `club_links` 的俱乐部互关关系（`w1_02_special_members`）。

### 2.2 nation <查询> — 国家 + 男女足国家队容器

```powershell
py -V:3.12 -B scripts/w3_06_fm27_cli.py nation 765
py -V:3.12 -B scripts/w3_06_fm27_cli.py nation 英格兰
py -V:3.12 -B scripts/w3_06_fm27_cli.py nation Brazil
```

输出样例（`nation 765`，英格兰）：

```
======================================================================
国家 UID: 765   编号表序号: 139   标志位: 0
  名称: England / 英格兰
  短名: England
  大洲序号: 1229  (大洲名称映射 held)
  国家队容器 (NATIONAL_TEAM_CONTAINER, server/9 0/61==序号): 2 个
    - UID 765   序号 139   名称 England / 英格兰   男子国家队 [flag=0]
    - UID 2000169621   序号 390   名称 英格兰   女子国家队 [flag=0]
```

说明：FM27 每个国家在 `server/9` 有两个 NTC（National Team Container）容器，第一个 UID 等于国家 UID（男子），第二个为女子；二者通过字段 `0/61` 关联到同一国家序号。

### 2.3 comp <查询> — 赛事详情

```powershell
python -B scripts/w3_06_fm27_cli.py comp <uid>
python -B scripts/w3_06_fm27_cli.py comp "Example"
```

结构输出示例（所有标识符均为占位符）：

```
======================================================================
赛事 UID: <uid>   编号表序号: <ordinal>   标志位: <flag>
  名称: Example Competition / Example Competition
  短名: EXM
  所属国家: Example Nation / Example Nation (UID <nation_uid>, 序号 <ordinal>)
```

### 2.4 person <查询> — 人物基础卡 + 职业履历

按 **UID（数字，推荐）** 或 **姓名子串** 查询。UID 路径会自动联动 `w1_04_history_db` 拉出完整球员/教练职业履历；姓名子串路径搜索 `name_table_extra_0/1/2` 名汽（人物 UID 映射当前为 held，见第 5 节）。

```powershell
python -B scripts/w3_06_fm27_cli.py person <uid>
python -B scripts/w3_06_fm27_cli.py person "Player A"
```

结构输出示例（标识符与数值均为占位符）：

```
======================================================================
人物 UID: <uid>   数据库 ID: <dbid>   行号/序号: <ordinal>
  人物类型(ptype): 2 (actual_player)
  当前能力 CA: <ca>   潜力能力 PA: <pa>
  出生年(DOB_year): <year>  (精确度：年；月日 held)
  姓名: — (基本人库未直接存储姓名；name_table_extra 与人物 UID 的映射为 held)
  职业履历 [pl_hist]: <count> 条记录 (序号 <ordinal>)
    <year_from>-<year_to> 俱乐部 <uid>   出场 <apps>   进球 <goals>
  职业履历 [non_pl_hist]: <count> 条记录 (序号 <ordinal>)
    <year>   实体 <uid>   角色 <role>   加入 <date>   离开 <date>
  履历记录合计: <count>
```

- `pl_hist`：球员参赛履历（年份、俱乐部、出场、进球、转会费、加入/离开日期）。
- `non_pl_hist`：非球员履历（教练/管理岗，实体、角色、日期）。

### 2.5 top-players --limit N — Top 球星榜

按 `basic_people_db` 的 CA/PA 降序列出 Top 球员。

```powershell
py -V:3.12 -B scripts/w3_06_fm27_cli.py top-players --limit 20
py -V:3.12 -B scripts/w3_06_fm27_cli.py top-players --limit 5
```

输出样例（`top-players --limit 8`）：

```
FM27 Top 8 球员（按 CA 降序，基本人库，姓名映射 held）:
       UID   CA   PA    DOB  类型               姓名
<uid_a> <ca> <pa> <year> actual_player —
      1120  190  200   1971  actual_non_player —
      9318  190  195   1967  actual_non_player —
<uid_b> <ca> <pa> <year> actual_player —
<uid_c> <ca> <pa> <year> actual_player —
<uid_d> <ca> <pa> <year> actual_player —
<uid_e> <ca> <pa> <year> actual_non_player —
<uid_f> <ca> <pa> <year> actual_player —
```

> 姓名列当前显示 `—`，因为 `basic_people_db` 不直接存储姓名，人物 UID 与 `name_table_extra` 的映射尚未建立（held）。如需姓名，请通过 `club`/`nation` 等查询关联语言库译名，或待后续人物库（people_db）译名映射完成。

### 2.6 summary — summary.dat 全库统计

直读 `summary.dat`（L3 真 C 文法解码，diff=0），展示 6 大洲、251 国、俱乐部/城市 Top 15。

```powershell
py -V:3.12 -B scripts/w3_06_fm27_cli.py summary
```

输出样例（节选）：

```
======================================================================
summary.dat 全库概览（L3 真 C 文法解码，diff=0，L4=0）
======================================================================
  continents: 6 项
  nations: 251 项
  records_at_56: 2,530 项
  records_at_80: 126 项
  stadiums: 0 项
  records_at_128: 300 项
  derbies: 0 项
  stage_names: 7 项
  metrics: 64 项
  国家总数: 251 (251)
  俱乐部最多的国家 Top 15:
    序号 150   UID 776        俱乐部  8345 城市  7893
    序号 129   UID 755        俱乐部  4560 城市  1798
    序号 173   UID 799        俱乐部  4020 城市    81
    ...
```

---

## 3. CSV 导出

`export-csv` 把查询结果写成 **UTF-8-SIG** 编码的 CSV，Excel 直接双击打开不会乱码（含中文）。

```powershell
# 导出俱乐部（前 5 行，带 BOM，Excel 友好）
py -V:3.12 -B scripts/w3_06_fm27_cli.py export-csv clubs --out .work/w3_06_cli/out/clubs.csv --limit 5

# 导出国家
py -V:3.12 -B scripts/w3_06_fm27_cli.py export-csv nations --out .work/w3_06_cli/out/nations.csv

# 导出赛事
py -V:3.12 -B scripts/w3_06_fm27_cli.py export-csv comps --out .work/w3_06_cli/out/comps.csv --limit 20

# 导出球场
py -V:3.12 -B scripts/w3_06_fm27_cli.py export-csv stadiums --out .work/w3_06_cli/out/stadiums.csv --limit 20

# 导出 Top 球员榜
py -V:3.12 -B scripts/w3_06_fm27_cli.py export-csv top_players --out .work/w3_06_cli/out/top_players.csv --limit 20
```

支持的 `<kind>`：`clubs`、`nations`、`comps`、`stadiums`、`top_players`。

导出样例（`clubs.csv` 首行，UTF-8-SIG，中文正常）：

```
uid,ordinal,name_en,name_zh,short_name,nation_uid,nation_name,city_uid,city_name,league_uid,league_name,home_stadium_uid,home_stadium_name,team_uid
57,0,Klubi i Futbollit Albpetrol Patos,阿尔佩特罗尔,KF Albpetrol,752,Albania / 阿尔巴尼亚,1300003,Patos / 帕图斯,2000093168,Albanian Second Category - Group B / 阿尔巴尼亚乙级联赛B组,2000127458,Stadiumi Alush Noga / 阿鲁什诺加体育场,57
58,1,Klubi i Futbollit Apolonia Fier,非夏尔阿波罗尼亚足球俱乐部,KF Apolonia,752,Albania / 阿尔巴尼亚,1300011,Fier / 非夏尔,2000093168,Albanian Second Category - Group B / 阿尔巴尼亚乙级联赛B组,2000185655,Kompleksi Sportiv Loni Papuçiu / 洛尼帕普丘体育综合体,58
```

---

## 4. 一键回归自检（--selftest）

端到端验证全部子命令，并写出 `.work/w3_06_cli/out/` 下的三份产物：

```powershell
py -V:3.12 -B scripts/w3_06_fm27_cli.py --selftest
```

预期输出（全部 ok，退出码 0）：

```
selftest: 18/18 检查通过
  [ok] status 退出码
  [ok] status 输出非空
  [ok] club 680 退出码
  [ok] sample club lookup
  [ok] nation 765 退出码
  [ok] nation 765 英格兰
  [ok] comp 11 退出码
  [ok] sample comp lookup
  [ok] person 28049320 退出码
  [ok] person CA/PA
  [ok] top-players 退出码
  [ok] top-players 5 行
  [ok] summary 退出码
  [ok] summary 国家
  [ok] export-csv clubs 退出码
  [ok] export-csv clubs 文件
  [ok] export-csv top_players 退出码
  [ok] export-csv top_players 文件
```

产物：
- `.work/w3_06_cli/out/cli_selftest.json` — 结构化自检结果（JSON）
- `.work/w3_06_cli/out/REPORT.md` — 自检报告
- `.work/w3_06_cli/out/DONE.md` — 自检完成标记

硬验收：`py -V:3.12 -B scripts/w3_06_fm27_cli.py --selftest` 退出码必须为 `0`。

---

## 5. 底层专业模块速查表

w3_06 只负责命令行展示，全部核心能力来自下列已验收模块（只读调用，禁止修改）：

| 模块 | 能力 | 证据等级 | 关联产出 |
|------|------|----------|----------|
| `w2_01_fm27_reader.py` | 79/79 编号表零误差二进制解码（固定/变长/空表） | L1 字节闭合 | `.work/w2_01_reader/out/` |
| `w3_01_fk_graph.py` / `w3_01_table_roundtrip.py` | 编号表外键图谱、双向读写回写（byte-identical 重建） | L3 editor.exe 静态 | `.work/w3_01_roundtrip/out/` |
| `w3_03_named_export.py` + `w3_03_language.py` | 具名列绑定、英文/中文译名辅助（25 语种） | L1+L2 | `.work/w3_03_summary_named/out/` |
| `w3_03_summary_l3.py` | summary.dat 真 C 文法解码（编译器反编译还原） | L3 | `.work/w3_03_summary_named/out/summary_l3_full.json` |
| `w1_02_special_members.py` | name_table_extra_0/1/2、club_links、simple_vars 等非编号特殊成员 | L1 | `.work/w1_02_special/out/` |
| `w1_04_history_db.py` | 6 历史档案、924 万条职业履历、seekable Zstd 闭合 | L1+L2 | `.work/w1_04_history/out/` |
| `ext1_basic_people.py` | 701,095 人物基础记录 CA/PA/DOB/UID，字节级重建 | L1+L3 | `.work/ext1_people/basic/out/` |
| `w3_04_regression_matrix.py` | 一键回归套件，批量回放全部专业模块的 selftest | — | 见模块自身输出 |
| 可选 `w1_05_lang_db.py` | lang_db.dat / lang_db_general.dat 零误差解码 + 双向回写 | L1 | `.work/w1_05_lang/out/` |
| 可选 `w3_05_extra_l3.py` | 额外 L3 语义探测 | L3 | — |
| 可选 `ext1_people_pure_py.py` | 人物库纯 Python 解码（FM24 参考） | L2 | — |

调用关系：`w3_06_fm27_cli.py` → `w2_01_fm27_reader`（编号表行）→ `w3_03_named_export.grammar/read_columns`（具名单元格）→ `w3_03_language`（译名）→ `w1_02_special_members`（club_links/名汽）→ `w1_04_history_db`（履历）→ `ext1_basic_people`（基本人卡）→ `w3_03_summary_l3`（summary 统计）。

---

## 6. 已覆盖能力与尚未完成的边界（诚实声明）

### 已覆盖
- 13 个 `.dat` 档案清单与子系统状态一键输出（`status`）。
- 俱乐部/国家/赛事/球场按 UID 或中英文名称子串查询（`club`/`nation`/`comp`）。
- 俱乐部关联国家、城市、联赛、主场球场、训练基地、club_links。
- 国家的男女足双 NTC 容器概况。
- 人物按 UID 查基础卡（CA/PA/DOB/ptype）+ 自动联动 `w1_04_history_db` 拉完整球员/教练履历（`person <UID>`）。
- Top 球员 CA/PA 排序榜（`top-players`）。
- `summary.dat` 全库统计 Top 15（`summary`）。
- UTF-8-SIG CSV 导出，Excel 双击无乱码（`export-csv`）。
- 端到端 `--selftest`，退出码 0，产出 `cli_selftest.json` + `REPORT.md` + `DONE.md`。

### 尚未完成 / held（未猜测，诚实标记）

1. **人物姓名映射（held）**：`basic_people_db` 不直接存储姓名；`name_table_extra_0/1/2` 与人物 UID 的映射尚未建立。`top-players` 姓名列显示 `—`；`person <UID>` 姓名显示 `—`；`person <姓名>` 仅返回名汽匹配，不自动关联基础卡。建议使用 `person <UID>`。
2. **部分俱乐部字段（held）**：`0/17` 俱乐部引用球场/训练基地角色未命名；部分 CLUB 变长行含 `CLUB_FINANCE` held 分支，极少数俱乐部该分支字段缺失。
3. **大洲名称映射（held）**：`summary.dat`/`nation` 的大洲序号暂未映射为大洲名称。
4. **L4 = 0**：未启动 `fm.exe` / `editor.exe`，未进行真机完整加载，禁止伪称 L4。所有语义来自 `editor.exe` 静态反汇编/反编译与字节级闭合自检。

遇到未覆盖分支或未知字段，脚本如实标注 `held` / `—`，不做启发式跳字节或猜测，符合 AGENTS.md 诚实原则。

---

## 7. 退出码与故障排除

| 退出码 | 含义 | 常见原因与对策 |
|--------|------|----------------|
| 0 | 成功 | — |
| 1 | 校验失败 | 某子命令返回空结果或数据不自洽；检查查询词是否正确，或 `scratch` 目录权限 |
| 2 | 参数/致命 | 缺少必选参数、`--out` 路径不可写、核心模块导入失败 |

常见问题：
- **找不到模块 `fm27_config`**：请在 `<repository>\scripts` 目录下执行，或确保 `scripts/` 在 Python 路径上（脚本已通过 `fm27_config` 解析所有路径，禁止硬编码绝对路径）。
- **CSV 中文乱码**：确认使用 `export-csv` 生成的 UTF-8-SIG 文件，并在 Excel 中用“从文本/CSV 导入”选择编码 UTF-8，或直接双击（Excel 通常能识别 BOM）。
- **想查女子国家队**：用 `nation <UID>`，输出会同时列出男子与女子两个 NTC 容器。

---

## 8. 文档约定

- 输入 `.dat` 档案路径全部通过 `fm27_config.cfg` 解析，脚本中未硬编码 `D:\` / `<configured drive>\` 绝对路径（`w3_06_fm27_cli.py` 仅写入 `.work/w3_06_cli/`）。
- 输出编码：控制台为 UTF-8，CSV 为 UTF-8-SIG（带 BOM，Excel 友好）。
- 本手册如与代码行为出入，以 `py -V:3.12 -B scripts/w3_06_fm27_cli.py --help` 及实际运行输出为准。
