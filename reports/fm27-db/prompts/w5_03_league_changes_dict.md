# W5-03 — FM27 联赛 `db_changes` 写操作字典 + 10 个硬枚举静态深挖

> 执行模型：`deepseek-v4.1-flash-free@CH-G`（Wave 1 #4，并发 3/3）
> 目标工作区：`<fm27-db>`
> 严守 `AGENTS.md` 硬约束：外部目录严格只读、禁止启动 `editor.exe`/`fm.exe`、不碰 IDA（可只读检索已有的 `scratch/ext2_l3_semantics/out/ida/funcs/`、`scratch/ext3_deep_closure/out/ida/funcs/` 及 `cfg.EDITOR_EXE` 只读字节）、不碰其他并行任务的目录、所有脚本 `import fm27_config as cfg`、使用 `py -V:3.12 -B`。

---

## 1. 任务目标（直接服务做联赛写 XML `db_changes` 与迁移避坑）

在做 FM27 联赛 XML（如 `w4_05_rebuild_world_fm27.py` / `w4_07~w4_10` 这类变更日志格式 `<list id="db_changes">`）时，有两个高频痛点：
1. **不知道某项联赛修改该写什么 `property` 4CC、什么值类型、什么嵌套 `<record>` 列表格式、以及 FM24→FM27 哪些字段从 `nation` 拆去了 `national team container (NTC)` 或换了枚举值**；
2. [ext3_hard_enums_l3.json](file:///<fm27-db>/reports/ext3_hard_enums_l3.json) 中的 15 个 FM27 硬枚举（`Posi`, `crrp`, `mdbj`, `mdjc`, `mdjz`, `mdnj`, `mj+c`, `nprl`, `ovrl`, `subs` 等 10 个）目前只找到注册 VA，还没拿到它们的候选枚举值来源（是在 `editor.fmf` / `format.fmf` / `lang_db` / 字符串表，还是二进制常量表里？）。

---

## 2. 已有本地资产（直接复用，全部只读）

- `cfg.FM27_SCHEMA_INDEX`（106 个数据库 XML：含 `comp.xml`, `club.xml`, `team.xml`, `nation.xml`, `national team container.xml`, `stadium.xml`, `award.xml`, `city.xml`, `derby.xml`, `person.xml` 以及 `database ui/*.xml`）
- `cfg.FM27_VS_FM24_FIELDS`、`cfg.FM27_ENUM_DIFF`（含 56 删除、2 异型、`nation`→`NTC` 拆分清单）
- `reports/ext2_fm27_new_fields.json`、`reports/ext3_master_l3_schema_v2.json`、`reports/ext3_hard_enums_l3.json`
- `cfg.EDITOR_FORMAT_FMF`、`cfg.EDITOR_FMF`（只读查枚举定义、翻译串和 `database changes.xml`）
- `cfg.GAME_DIR / "shared" / "data" / "dbc"`（官方 22 个 `.dbc` 变更包，已由 `scripts/w4_02_dbc_fmf_codec.py` 支持解码，可统计官方真实 `db_changes` 样本！）
- `scripts/w4_01_fmf_codec.py`、`scripts/w4_02_dbc_fmf_codec.py`（可直接 import 复用）
- `scratch/ext2_l3_semantics/out/ida/funcs/`、`scratch/ext3_deep_closure/out/ida/funcs/`（已反编译好的 `.c` 文本，只读检索）
- `cfg.EDITOR_EXE`（只读二进制扫描字符串/常量表，**严禁执行**）

---

## 3. 核心任务要求

1. **编写 `scripts/w5_03_league_changes_dict.py`**（仅写 `scripts/w5_03_*.py` 和 `scratch/w5_03_league_changes/`）：
   - **部分 A — 联赛 8 大实体 `db_changes` 全量写操作词典**：
     - 覆盖实体：`comp`、`club`、`team`、`nation`、`national_team_container`、`stadium`、`award`、`derby`（附加 `person` 联赛建人常用子集）；
     - 逐字段列出：
       - `database_table_type`（整数与名称映射，标明 `nation` vs `national_team_container` 拆分）
       - `property` 4CC（含十进制有符号/无符号整数表示，方便直接对照 XML 里的整数 `property` 属性！）
       - 中英文名称、值类型（`string`/`integer`/`boolean`/`real`/`date`/`enum`/`database_record_unique_id`/`list`）、完整枚举选项
       - **标量 vs 列表记录写法**：明确哪些字段是单值标量、哪些是 `<record>` 嵌套列表（以及列表子项里的字段码，如赛事参赛队、俱乐部球衣/关系/所属联赛、国家协议/入欧/语言/转会窗、男/女足 `PLgn`）
       - **官方 `.dbc` 实证频次 & 真实样例**：解码官方 22 个 `dbc` 中的 16,126 条官方变更，统计哪些 `property` 在官方补丁里真实出现、给出合法 XML 写法模板！
       - **FM24 → FM27 迁移红线表**：完整列出做联赛迁移必须处理的 `nation`→`NTC` 字段搬迁清单、56 个已移除码、2 个异型码（`Nfrp`, `lpnd`）、以及女足男足容器区分规则。
   - **部分 B — 10 个未闭合硬枚举深度静态排查**：
     - 针对 `ext3_hard_enums_l3.json` 中 10 个 `registered_runtime_loaded` 硬枚举（`Posi`, `crrp`, `mdbj`, `mdjc`, `mdjz`, `mdnj`, `mj+c`, `nprl`, `ovrl`, `subs`）：
       - 扫描 `editor.fmf`、`format.fmf`、`lang_db.dat` / `lang_db_general.dat`、以及 `editor.exe` 静态字符串表与 `ext2/ext3` 已有 `.c` 反编译文本，查明这 10 个枚举的加载路径与候选值来源；
       - 凡能由静态只读证据（XML / FMF / 静态表 / 反编译 switch）确证整数映射的，全部提取并给出精确证据路径/VA；
       - 凡确实只在运行时动态构造、静态无法还原的，逐一给出**精准的 Wave 2 Frida Hook 目标函数 VA 与内存结构偏移建议**，供 Wave 2 `gpt-6.2-sol` 单点 1 分钟直接 dump 出来！

2. **CLI 与输出**：
   - CLI 支持 `--help`、`--build`、`--selftest`，以及 `lookup <4CC或整数property或中文>` 快速查 XML 写法。
   - 输出目录 `scratch/w5_03_league_changes/out/`：
     - `league_db_changes_dictionary.json`（完整机读词典，含 4CC ↔ 整数 property 双向索引、枚举、列表子项结构、官方 DBC 样本、FM24→FM27 迁移表）
     - `hard_enums_deep_audit.json`（15 硬枚举逐条状态：已提取整数映射 vs Wave 2 Frida 精确 Hook 目标）
     - `LEAGUE_DB_CHANGES_GUIDE.md`（面向做联赛实战的中文 XML 变更速查手册 + 避坑清单）
     - `REPORT.md`（覆盖率与统计报告）
     - `DONE.md`

3. **硬验收**：
   - `py -V:3.12 -B scripts/w5_03_league_changes_dict.py --help`（rc=0）
   - `py -V:3.12 -B scripts/w5_03_league_changes_dict.py --build`（rc=0）
   - `py -V:3.12 -B scripts/w5_03_league_changes_dict.py --selftest`（校验 8 实体字段零漏、4CC↔整数双向转换精确、官方 DBC 16,126 条变更交叉校验通过、15 硬枚举 100% 给出定级或精确 Hook VA，rc=0）
