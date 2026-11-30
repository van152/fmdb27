# W4-01 — FM27 `.fmf` / `.dbc` / `.xml` 编辑器数据与自定义联赛编译器 + FM24→FM27 联赛一键移植引擎

> **目标**：站在本仓库已 100% 验收落盘的 FM27 全库底座（1.52 GB `fm27_warehouse.sqlite` + 412 项 FM24→FM27 字段差异 + 全库 4CC 词典 + FMF 容器引擎）之上，一次性打通 **「让 AI 直接手写/移植任意 FM27 `.fmf` / `.xml` 自定义联赛补丁」** 的最后 35 分核心能力！

## 0. 严格纪律与路径边界

1. **所有外部目录严格只读**：严禁向 `<game root>/...`、`<fm24 worktree>`、`<fm27 worktree>/fm27main` 写入任何字节。
2. **纯离线静态工程**：严禁启动任何游戏或编辑器外部可执行程序（L4=0）。
3. **IDA 隔离**（如需静查 `editor.exe` 导出/导入 `.fmf`/`.dbc`/`.xml` 函数，优先直接读官方明文/压缩 `.fmf`/`.dbc` 资产；如确需 `idalib`，必须复制 `<fm27 worktree>/fm27main\ida\fm27_editor.i64` 到任务私有目录 `scratch/w4_01_fmf/fm27_editor_work.i64`）。
4. **严禁修改其他任务的文件**：仅新增 `scripts/w4_01_*.py`、`docs/FM27_FMF_LEAGUE_GUIDE.md`、`docs/examples/demo_custom_league.json` 与 `scratch/w4_01_fmf/`。
5. **诚实原则**：所有 `.fmf`/`.dbc` 二进制编解码必须用官方真实样本做 **100% `diff == 0` 无损往返校验**；无法确认的官方内部字段或规则节点必须诚实标注 `held` 并保留原始字节/节点，绝不猜测丢弃。

---

## 1. 现成官方 FM27 活教材（严格只读，直接解剖！）

`<game root>/FootballManager27Pre-GameEditor_0.9.58.0\` 与 `<game root>/Football Manager 27 v27.0.1\shared\data\` 下已有最权威的官方 FM27 样本：
- **`<game root>/FootballManager27Pre-GameEditor_0.9.58.0\data\format.fmf`**（官方编辑器全部数据/规则 XML Schema 定义！）
- **`<game root>/FootballManager27Pre-GameEditor_0.9.58.0\data\basic comps.fmf`**（官方基础联赛规则模板！）
- **`<game root>/FootballManager27Pre-GameEditor_0.9.58.0\shared\data\editor.fmf`**（官方编辑器配置与规则资源！）
- **`<game root>/Football Manager 27 v27.0.1\shared\data\sicomps\comps.dbc`**（1.62 MB，官方内置赛事规则包！）
- **`<game root>/Football Manager 27 v27.0.1\shared\data\database\db\2700\dbc\`** 下全部 22 个官方 FM27 `.dbc` 编辑器数据档（含 `youthleague.dbc`、`create a club.dbc`、`d0_mf_assorted_data_changes.dbc`、`d0_wf_assorted_data_changes.dbc`、`j_league_transfers_fm27.dbc` 等，覆盖男足/女足/转会/球衣/新建俱乐部/青年联赛全部真实变更语法！）

同时可复用本仓库已验收模块与数据：
- `scripts/fm27_config.py`
- `scripts/w2_02_containers.py`（FMF 容器读写，如有需要可自实现更轻量的通用 FMF 读写）
- `scratch/w2_03_warehouse/out/fm27_warehouse.sqlite`（1.52 GB 全库 SQLite，查俱乐部/联赛/国家/球场/城市/人物 UID）
- `reports/ext2_fm27_new_fields.json`（412 项 FM24→FM27 字段差异：354 新增 / 2 类型变更 `Nfrp`,`lpnd` / 56 移除）
- `reports/ext3_hard_enums_l3.json`、`reports/fm27_field_dictionary.json`（如存在）

---

## 2. 四大核心交付模块

### 模块 A：`scripts/w4_01_fmf_codec.py` — 通用 FM27 `.fmf` / `.dbc` / SI 二进制 XML 无损编解码器
1. 完整支持解包与重打包：
   - **FMF 档案**（`format.fmf`、`basic comps.fmf`、`editor.fmf` 及用户自定义 `.fmf` 补丁，兼容单层与嵌套目录树、Zstd/zlib 帧）；
   - **`.dbc` 档案**（`sicomps/comps.dbc` + `db/2700/dbc/*.dbc` 全部 22 个官方 `.dbc`）；
   - **SI 二进制 XML（如 `02 01 xml.` / `record` / `list` / `string` / `integer` / `unsigned` / `boolean` / `real` / `date` / `flags` / `db_changes` 等节点流）** 与 **人类可读标准 `.xml`（及等价 JSON AST）之间的双向无损互转**！
2. **硬验收门禁**：
   - 对全部 `db/2700/dbc/*.dbc`（22 个）+ `sicomps/comps.dbc` + `basic comps.fmf` + `format.fmf` 解包 → 转为 XML/AST → 重编码回二进制 → **验证解码语义 100% 一致且二进制重编码 `diff == 0`（或精确记录压缩层差异但解压明文 SHA-256 100% 逐字节一致）**！
   - 自动抽取一份 **`scratch/w4_01_fmf/out/fm27_rules_schema_catalog.json`**：
     - 汇总 `format.fmf` + `basic comps.fmf` 中的 **国家规则（`nation_rules`）、洲际规则（`continent_rules`）、高级规则（`comp_editor` / `rule_group` / `stage` / `fixture_rules` / `qualification`）、以及 `db_changes` 变更指令** 完整字段清单；
     - 汇总 **`sicomps/comps.dbc`** 内所有官方赛事规则条目（列出总条数、重点赛事如欧冠/各大洲际/国内赛事摘要，回答用户关心的“官方内置规则里到底存了什么”）。

### 模块 B：`scripts/w4_01_league_builder.py` — AI 友好型 FM27 声明式自定义联赛编译器（JSON → `.xml` + `.fmf`）
1. 设计一份极简、清晰、AI 一眼就能写对的 **高层联赛 JSON 规范**（并产出可运行示例 `docs/examples/demo_custom_league.json`），支持声明：
   - 元信息：`name`, `author`, `description`, `db_version`（默认 FM27 `2700` / 实测官方版本号）, `rule_type`（`nation_rules` / `continent_rules` / `db_changes_only`）
   - 实体增改（`db_changes`）：支持新建/修改俱乐部、赛事、球场、转会、声望等（通过官方 `.dbc` 实测确认的真实 `db_changes` 字段编码与 version stamp！）
   - 联赛金字塔与赛制规则（基于 `basic comps.fmf` + `format.fmf` 实测提取的真实 FM27 节点结构）：
     - 国家/大洲绑定（自动查 `fm27_warehouse.sqlite` 验证 UID 存在性！）
     - 多级别联赛（级别、参赛俱乐部 UID 列表、每队交手轮数、开赛/结束日期、升降级名额、附加赛）
     - 杯赛/淘汰赛（轮次、参赛队来源、单场/两回合、加时点球）
     - 赛程与报名规则（外援限制、替补人数、转会窗、奖金）
2. **零幻觉静态校验器（`validate`）**：
   - 自动连接 `fm27_warehouse.sqlite` 核验 JSON 里每一个 `nation_uid`、`comp_uid`、`club_uid`、`stadium_uid`、`city_uid`、`person_uid` 是否真实存在于 FM27，并自动补全官方名称与防撞 ID 校验（防止新创建实体 UID 与 FM27 已有/女足 ID 冲突！）；
   - 校验所有 `db_changes` 属性 4CC 是否合法存在于 FM27 schema 中。
3. **双格式编译输出（`build`）**：
   - 同时输出 **标准 FM27 编辑器 `.xml`**（可直接用 FM27 Pre-Game Editor 导入并点击“验证规则”）与 **打包好的 `.fmf` 二进制补丁档**（与官方 `.fmf`/`.dbc` 二进制 XML 编码 100% 同构），并用 `w4_01_fmf_codec.py` 做独立回读校验！

### 模块 C：`scripts/w4_01_fm24_migrator.py` — FM24 → FM27 自定义联赛自动体检与一键移植工具
专为用户的核心场景（“把我的 FM24 自定义联赛移植到 FM27”）打造：
1. 输入：任意 **FM24 `.fmf` / `.dbc` / `.xml`** 联赛补丁文件。
2. 自动执行 5 项深度体检与迁移转换：
   - **容器与 XML 解包**：兼容 FM24 `.fmf` / `.dbc` / 明文 `.xml`；
   - **全量 UID 跨代审计**：抽出补丁内引用到的全部俱乐部 / 赛事 / 国家 / 城市 / 球场 / 人物 UID，逐一比对 `fm27_warehouse.sqlite`（以及只读 `fm24-db` 如存在），生成精确状态表：`OK（存在且同名）` / `RENAMED` / `MISSING_IN_FM27` / `WOMENS_ID_COLLISION`；
   - **全量 4CC & 规则字段跨代审计与自动迁移**：对照 `reports/ext2_fm27_new_fields.json`（56 个已移除字段、2 个类型变更字段 `Nfrp`/`lpnd`、`nation` → `NTC` 拆分），自动标记破坏性字段、对可安全升级的字段/版本头（`2400` → `2700`、年份/版本时间戳）执行自动迁移，对需人工决策的项给出精确行号与修复建议；
   - **规则结构兼容性检查**：对照 `fm27_rules_schema_catalog.json` 检查所有 `rule_group` / `nation_rules` / `stage` 节点键名是否在 FM27 `format.fmf` 中合法；
   - **一键输出**：生成迁移后的 `migrated_fm27.xml`、`migrated_fm27.fmf`，以及详尽的中文 `migration_report.md` + `migration_report.json`！
3. `--selftest` 自测：构造一个高仿 FM24 联赛补丁（故意埋入：真实存在的俱乐部 UID、1 个失效 UID、1 个 FM27 已移除 4CC、1 个类型变更 4CC `Nfrp`、旧版本头 `2400`），实测 `migrate` 准确检出全部 4 类问题、自动修复可迁移项、生成合法的 FM27 `.xml` + `.fmf` 并通过 `w4_01_fmf_codec` 独立回读验证！

### 模块 D：`docs/FM27_FMF_LEAGUE_GUIDE.md` — 中文实战指南
写一份清晰实用的中文指南，涵盖：
- 如何用 `w4_01_fmf_codec.py` 解包/查看/打包任意 `.fmf` / `.dbc`（含 `sicomps/comps.dbc` 剖析结论）；
- 如何把你的 FM24 联赛一键跑 `w4_01_fm24_migrator.py` 体检并迁移到 FM27；
- 如何让 AI 写一份 JSON 直接用 `w4_01_league_builder.py` 编译成 FM27 自定义联赛 `.xml` + `.fmf` 并导入官方编辑器校验。

---

## 3. 交付物与验收标准

1. 脚本：
   - `scripts/w4_01_fmf_codec.py`（支持 `--help` / `--unpack` / `--pack` / `--inspect` / `--build-catalog` / `--selftest`）
   - `scripts/w4_01_league_builder.py`（支持 `--help` / `validate` / `build` / `--selftest`）
   - `scripts/w4_01_fm24_migrator.py`（支持 `--help` / `audit` / `migrate` / `--selftest`）
2. 文档与示例：
   - `docs/examples/demo_custom_league.json`
   - `docs/FM27_FMF_LEAGUE_GUIDE.md`
3. 产物目录：`scratch/w4_01_fmf/out/`
   - `fm27_rules_schema_catalog.json`
   - `sicomps_dbc_inventory.json`
   - `REPORT.md`
   - `DONE.md`（机器可读，汇总三脚本 `--selftest` 实测结果、官方 `.dbc`/`.fmf` 往返闭合率与 `comps.dbc` 发现）
4. 全部验收命令均须实测退出码 `0`：
   ```powershell
   py -V:3.12 -B scripts/w4_01_fmf_codec.py --selftest
   py -V:3.12 -B scripts/w4_01_league_builder.py --selftest
   py -V:3.12 -B scripts/w4_01_fm24_migrator.py --selftest
   ```
