# W3-11 — FM27 70.1 万全人物球探卡与妖人筛选器（`scripts/w3_11_player_scout.py`）

> **目标**：基于刚刚 100% 验收落盘的 `EXT-1`（`people_db.dat` 701,095 行 + 54 项球员核心属性 + 37 项非球员属性）+ `W1-04`（924 万行职业履历）+ `W1-05` / `W3-03`（中英译名），打造一款玩家开箱即用的 **FM27 球探卡与妖人/球星筛选 CLI 工具**，支持按姓名或 UID 秒查任意球员/女足球星/主教练的完整 FM 属性面板、位置熟练度、历史生涯统计，并支持多条件筛选导出 CSV/JSON！

## 0. 严格边界与复用规则

1. **所有 `.dat` 与外部目录严格只读**（绝不修改 `<game root>/...`）；所有输出仅写 `scratch/w3_11_player_scout/out/`（或用户指定的非 `<game root>/` 路径）。
2. **禁止启动 `editor.exe` / `fm.exe`**（L4=0）。
3. **禁止修改其他任务的文件**（仅新增 `scripts/w3_11_player_scout.py` 与 `scratch/w3_11_player_scout/`）。
4. **复用已验收模块**（先阅读它们的 API 与输出 schema，不要瞎猜字段名）：
   - `scripts/fm27_config.py`
   - `scripts/ext1_basic_people.py`（701,095 行人物姓名、出生日期、国籍、CA/PA、类型等）
   - `scripts/ext1_people_pure_py.py` & `scripts/ext1_people_attributes_l3.py` & `reports/ext1_people_l3_schema.json`（54 项球员核心属性 + 15 位置熟练度 + 非球员/教练属性）
   - `scripts/w1_04_history_db.py`（球员/非球员历史赛季出场/进球/评分汇总）
   - `scripts/w3_03_language.py` 或 `scripts/w1_05_lang_db.py`（俱乐部/国家中英双语译名）
   - 注意性能：先通过 `basic_people_db.dat`（极快）完成姓名/UID/CA/PA/国籍/年龄过滤，再按偏移或索引精准读取目标人物在 `people_db.dat` 中的完整属性记录，做到单次查询几秒内出结果！

---

## 1. CLI 子命令设计（`scripts/w3_11_player_scout.py`）

1. `--help`：清晰中文帮助，退出码 `0`。
2. `scout <uid_or_name> [--json]`：
   - 按 UID（如 `28049320` 哈兰德、`7458500` 梅西等）或英文姓名子串查找；
   - 打印完整 **FM27 球探卡**：
     - 基本信息：UID、全名、人物类型（1=非球员 / 2=球员 / 3=兼任 / 4=裁判 / 5=退役名录）、国籍（中/英）、出生日期、现役/巅峰 CA & PA、当前俱乐部（若可关联）；
     - 若为球员（type 2/3）：分组展示 **技术 / 精神 / 身体 / 门将 / 隐藏** 等 54 项核心属性（含精确 1–20 换算或原始字节值并注明口径）+ **15 位置熟练度**；
     - 若为非球员/教练（type 1/3）：展示 **37 项非球员/教练核心属性**；
     - 附带 `pl_hist` / `non_pl_hist` 职业生涯总赛季数、总出场、总进球与近 5 季履历表！
3. `wonderkids [--max-age 21] [--min-pa 150] [--limit 20] [--export-csv <path>]`：
   - 按年龄上限（以 FM27 开档基准日 2026-07-01 计算并注明基准日）与 PA/CA 筛选全球潜力妖人 Top N，支持一键导出 UTF-8-SIG CSV（Excel 直接打开无乱码）。
4. `top-managers [--limit 20] [--export-csv <path>]`：
   - 按 CA/PA 或教练属性筛选全球顶级主教练 Top N（如瓜迪奥拉、安切洛蒂、西蒙尼、克洛普等）。
5. `search <keyword> [--type all|player|non_player] [--limit 20]`：
   - 在 701,095 人中按姓名模糊检索并按 CA/PA 降序返回。
6. `--selftest`：
   - 实测全部子命令（至少覆盖：1 名顶级现役男足球星、1 名女足球星、1 名世界级主教练、`wonderkids --limit 10`、`top-managers --limit 10`、`search`、以及导出 CSV 校验非空且 UTF-8-SIG 正常）；
   - 将自检结果写入 `scratch/w3_11_player_scout/out/{selftest_result.json,REPORT.md,DONE.md}`，全部通过退出码 `0`。

---

## 2. 交付物与验证命令

1. `scripts/w3_11_player_scout.py`
2. `scratch/w3_11_player_scout/out/{selftest_result.json,REPORT.md,DONE.md}`
3. 验证命令：
   ```powershell
   py -V:3.12 -B scripts/w3_11_player_scout.py --help
   py -V:3.12 -B scripts/w3_11_player_scout.py --selftest
   ```
