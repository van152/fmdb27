# Track T17: `2700_fm` 数据库 `.dat` 记录级深度解码与结构化解析器

## 工作风格指令
- **放开手脚、主动深入二进制结构逆向**，不要停留在头部魔数或字节统计！大胆提出表目录、记录定长/变长布局、字符串池和字段偏移假说，并用跨文件交叉对照（如 `lang_db.dat` 名称 ↔ `server_db.dat`/`client_db.dat`/`people_db.dat` ID）实证验证，标注置信度分级。
- 纯离线 Python (`py -V:3.12 -B`)；只读 `<steam-lib>\steamapps\common\Football Manager 27\shared\data\database\db\2700\2700_fm\`（亦可只读参考 `lib/db_evolution.py` 与 `2620_fm`/`2430_fm` 做差分对照）。

## 目标文件（`shared\data\database\db\2700\2700_fm\`）
- `lang_db.dat` (86.75 MB)
- `people_db.dat` (72.95 MB)
- `pl_hist_dt.dat` (71.20 MB)
- `server_db.dat` (65.58 MB)
- `non_pl_hist_dt.dat` (29.94 MB)
- `client_db.dat` (15.25 MB)
- `basic_people_db.dat` (11.96 MB)
- 以及该目录下其余 `.dat` 文件。

## 具体任务
1. **完整解析 `2700_fm` 数据库容器与子表索引**：
   - 破译 `server_db.dat`、`client_db.dat`、`people_db.dat`、`basic_people_db.dat`、`lang_db.dat`、`pl_hist_dt.dat`、`non_pl_hist_dt.dat` 的文件头、版本号、区块/表计数与精确字节偏移。
2. **记录级字段解码与跨文件主键关联**：
   - 破译 `lang_db.dat` 的多语言/名称表记录结构（提取真实俱乐部名、联赛名、球场名、国家名、球员名及 UID 索引）。
   - 破译 `server_db.dat` / `client_db.dat` 中核心实体表（如 Nation / Club / Competition / Stadium）的记录边界与关键字段（UID、声望/能力、关联 ID 等），并与 `lang_db.dat` 精确关联出可读样例（例如知名英超/欧冠俱乐部与国家）。
   - 破译 `people_db.dat` / `basic_people_db.dat` 中的人员记录边界、UID、出生日期/国籍/性别（男足 vs 女足分布）与核心属性块偏移特征；破译 `pl_hist_dt.dat` 历史履历记录结构。
3. **交付物与自检**：
   - `<fm27game>\lib\db2700_reader.py`（纯离线 `2700_fm` 数据库记录级解析器，支持按表/按 UID 抽样解码）
   - `<fm27game>\tracks\t17_db2700_records\out\db2700_schema_spec.json`
   - `<fm27game>\tracks\t17_db2700_records\out\db2700_decoded_samples.json`（含通过 `lang_db` 关联解析出的俱乐部/赛事/球员/履历真实样本）
   - `<fm27game>\tracks\t17_db2700_records\out\REPORT.md` & `DONE.md`
   - `<fm27game>\scripts\t17_verify.py`（支持 `--selftest`，独立验证所有核心 `.dat` 文件结构解析、记录数与跨文件 UID 关联样本，退出码 `0`）。完成后自行运行确认 `RC=0`。
