# W5-02 — FM27 高级规则 (`format/rule group/`) & `comps.dbc` 全量联赛字段词典

> 执行模型：`deepseek-v4.1-flash-free@CH-G`（Wave 1 #3，并发 2/3）
> 目标工作区：`<fm27-db>`
> 严守 `AGENTS.md` 硬约束：外部目录严格只读（零写入 `<game-root>\`）、禁止启动 `editor.exe`/`fm.exe`、不碰 IDA、不碰其他并行任务的目录、所有脚本 `import fm27_config as cfg`、使用 `py -V:3.12 -B`。

---

## 1. 任务目标（直接服务“做 FM27 自定义联赛”）

目前仓库的 [FM27_FIELD_DICTIONARY.md](file:///<fm27-db>/docs/FM27_FIELD_DICTIONARY.md) 主要只覆盖 `editor/format/database/*.xml`（106 个数据库实体 XML），**没有覆盖写自定义联赛时最核心的高级规则/基础规则字段**（`format/rule group/`，包含 FM27 新增的 169 个 `rule_or_format_only` 字段），也没有把官方 `sicomps/comps.dbc`（1,340 个官方赛制流）里真实高频使用的规则节点和参数汇总成可检索词典。

本任务纯静态解析官方编辑器 `format.fmf` + `editor.fmf` + `sicomps/comps.dbc` + 已有规则目录，构建一份**FM27 联赛规则全量中英文字段词典与官方用法索引**。

---

## 2. 已有本地资产（直接复用，全部只读）

- `cfg.EDITOR_FORMAT_FMF`（`<game-root>\FootballManager27Pre-GameEditor_0.9.58.0\data\format.fmf`，内含 `format/rule group/` 全部基础与高级规则 XML）
- `cfg.EDITOR_FMF`（`<game-root>\FootballManager27Pre-GameEditor_0.9.58.0\shared\data\editor.fmf`）
- `cfg.GAME_DIR / "shared" / "data" / "sicomps" / "comps.dbc"`（官方 1,340 个赛制流）
- `cfg.GAME_DIR / "shared" / "data" / "sicomps" / "basic comps.fmf"`（或 `cfg.EDITOR_DIR` 内对应基础规则模板，先用脚本检查路径）
- `scripts/w4_01_fmf_codec.py`（已有现成 FMF/DBC 解包器，直接 import 复用！）
- `scratch/w4_01_fmf/out/fm27_rules_schema_catalog.json`（3.89 MB，已有基础规则 schema 目录）
- `scratch/w4_01_fmf/out/sicomps_dbc_inventory.json`（1.15 MB）
- `cfg.FM27_MAIN_DIR / "data" / "fm27_rule_group_diff.json"`（FM27 vs FM24 规则组差异）
- `reports/ext2_fm27_new_fields.json`（含 169 个 `rule_or_format_only` FM27 新增字段）

---

## 3. 核心任务要求

1. **编写 `scripts/w5_02_rule_group_dict.py`**（仅写 `scripts/w5_02_*.py` 和 `scratch/w5_02_rule_group_dict/`）：
   - **步骤 A — 全量解析 `format/rule group/` XML（Basic + Advanced）**：
     - 递归解包 `cfg.EDITOR_FORMAT_FMF`（内存只读解包，不污染外部目录），扫描 `format/rule group/` 下**每一个 XML 文件**（`comp.xml`, `stage.xml`, `league.xml`, `cup.xml`, `group.xml`, `nation.xml`, `fixture rules.xml`, `transfer rules.xml`, `loan rules.xml`, `squad selection rules.xml`, `qualification system.xml`, `stage teams.xml`, `discipline rules.xml`, `database test/*.xml` 等）；
     - 提取每个字段的：
       - `id` / `property`（4CC 或长标签名）
       - 所属 XML 文件与规则模块分类（如：赛事总纲 / 阶段 / 联赛积分与升降级 / 杯赛轮次 / 赛程规则 / 转会与租借规则 / 注册与外援与U23规则 / 洲际资格体系 / 参赛队选取 / 纪律与红黄牌 / 规则验证测试）
       - 官方英文名（`name` / `translation` 属性）+ 准确中文业务译名（FM 足球经理标准中文术语）
       - 值类型（`integer` / `boolean` / `enum` / `date` / `record` / `list` / `database_record_unique_id` 等）
       - 完整枚举取值表（`enum_id` + 每个枚举项的 `id` / 英文 / 中文）
       - 合法父节点路径（`parent_paths`）与默认值（如 XML 有声明）
       - 是否为 FM27 新增/变更字段（关联 `fm27_rule_group_diff.json` 和 `ext2_fm27_new_fields.json` 的 169 个新增码，标注 FM24→FM27 变化）
   - **步骤 B — 交叉扫描官方 `sicomps/comps.dbc`（1,340 成员）与 `basic comps.fmf`**：
     - 统计每个规则字段/4CC 在官方赛制流中实际出现的**频次、常见取值样例、真实父路径、代表性官方赛事样本**（如英超、欧冠、足总杯、中超/亚冠等）；
     - 特别标记“XML 有声明但官方赛制未出现” vs “官方赛制高频出现（Top 200 必用字段）” vs “FM27 新增实装字段”。
   - **步骤 C — 产出实用查表 Markdown + 机读 JSON + CLI 检索**：
     - CLI 支持 `--help`、`--build`、`--selftest`，以及实用查询子命令：
       - `search <关键词/4CC>`（按中英文/4CC 模糊查规则字段、枚举值、合法父路径和官方示例）
       - `module <模块名>`（按联赛制作主题列出全部可用字段，如外援注册、转会窗、升降级附加赛、洲际名额、赛程规则等）

2. **输出文件（写入 `scratch/w5_02_rule_group_dict/out/`）**：
   - `fm27_rule_group_dictionary.json`（完整机读词典：所有规则 XML 文件清单、全部字段、全部规则枚举、FM27 169 新增字段专题、`comps.dbc` 频次与样例）
   - `FM27_RULE_GROUP_DICTIONARY.md`（按做联赛实战模块分章的中文速查手册，含高频 Top 200 字段、外援/U23/报名/转会/升降级/洲际资格专题表、FM27 新增规则字段清单）
   - `REPORT.md`（统计覆盖率报告：扫描 XML 数、总字段数、有英文名数、有中文译名数、枚举数、`comps.dbc` 命中率、FM27 新增 169 字段 100% 覆盖核对）
   - `DONE.md`

3. **硬验收**：
   - `py -V:3.12 -B scripts/w5_02_rule_group_dict.py --help`（rc=0）
   - `py -V:3.12 -B scripts/w5_02_rule_group_dict.py --build`（rc=0）
   - `py -V:3.12 -B scripts/w5_02_rule_group_dict.py --selftest`（校验 0 解析错误、169 新增规则字段全在册、随机抽查关键字段如外援/升降级/洲际资格/男女足规则均有中英文与枚举，rc=0）
