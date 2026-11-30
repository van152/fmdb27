# IDE-01 — 将 `<source repo>` 清洗脱敏并构建开源仓库 `<open-source repo>`

> **用途**：本任务书供在 IDE 中人机协同执行（不适合无人值守 CLI 批跑，因为涉及开源合规审计、目录重组、文档脱敏与人工复核）。
> **只读源仓库**：`<source repo>`（**严禁修改或删除源仓库任何文件**）
> **目标开源仓库**：`<open-source repo>`（当前为空目录，从零构建并 `git init` 全新单提交历史）
> **安全红线**：严禁向 `<game root>/` 或用户文档目录写入任何字节；严禁启动 `editor.exe`/`fm.exe`。

---

## 1. 开源清洗核心原则

**保留绝大多数工程价值（全套纯 Python 编解码/解析器/CLI/SDK + 联赛词典/结构文档），彻底洗掉以下 4 类敏感或不可开源内容：**

### A. 严禁进入开源仓库的文件与目录（直接排除）
1. **AI 运行日志与内部调度文件**：
   - `.pi/`（135 MB 代理日志与配置）
   - 根目录 `explore*.log`
   - `prompts/`（全部内部多代理任务书）
   - 旧 `AGENTS.md`（若保留开源贡献指南，改为干净的 `CONTRIBUTING.md`）
2. **原始游戏版权文件、二进制转储与大体积本地库**：
   - 整个 `scratch/`（14.5 GB，包含：`*.i64` IDA 数据库、`ida/*.c` Hex-Rays 反编译源码、`fm27_warehouse.sqlite` 1.5 GB 全量本地化文本库、`fm27_league_warehouse.sqlite`、`payload_*.bin`、`wire_traces_79of79.json`、`sicomps_dbc_inventory.json`、`mutated_db/`、`runtime/` 等）
   - 任何 `.dat` / `.fmf` / `.dbc` / `.bin` / `.i64` / `.exe` / `.dll` / `.sqlite` / `.xml`（游戏原盘提取件或个人 Mod 文件）
3. **个人定制 Mod 脚本（含个人路径、自制联赛/人物名）**：
   - `scripts/w4_05_rebuild_world_fm27.py`（硬编码 `<user home>/...`、`世界0.3.8.xml`、`中国5级联赛入欧稳定版27v3.xml`）
   - 检查 `scripts/w4_07_xml_rename.py`、`w4_08_add_people.py`、`w4_11_sign_contracts.py`、`w4_12_add_copy_records.py`、`w4_14_fix_copy_order.py`、`w4_04_user_fmf_codec.py`：
     - **保留通用 XML/FMF 编辑能力与个人联赛名示例**，但彻底移除本机路径；示例硬编码改为通用占位示例（`Example Club` / `Player A` + CLI 参数传入）。
4. **旧 `.git` 历史**：
   - **禁止复制 `<source repo>\.git`**（旧提交日志里包含个人 Mod 文件名 `世界0.3.8` 与本机路径）。必须在 `<open-source repo>` 全新 `git init`。

---

### B. 必须全仓文本脱敏的 4 类字符串（源仓库实测命中清单）

经只读预扫描，源仓库待洗文本命中分布如下（供逐项清零）：
- **个人 Mod 名（按新口径保留）**：`世界0.3.8`、`中国5级联赛`、`西北体育`；其余个人用户名与本机路径全部移除。
- **本机盘符硬编码**：50 个文件（工作区、游戏根目录、IDA 安装路径）
- **内部工具名 / 渠道 / 编排角色词**：全部移除，不保留具体名称。
- **密钥 / Token / 凭据**：当前扫描 0 命中，导出后仍须复扫（密钥前缀、环境变量名、私钥头、个人邮箱）。

**脱敏改写规范**：
1. **`scripts/fm27_config.py` 及全部脚本**：
   - 删除默认硬编码的游戏根目录、工作区路径与 IDA 安装路径，改为：
     - 从环境变量读取（`FM27_GAME_DIR`、`FM27_EDITOR_DIR`、`FM27_DB_DIR`、`FM27_FM24_DB_DIR`）或 `.env`（加入 `.gitignore`），未设置时给出友好英文/中文提示（Bring Your Own FM27 Installation），绝不残留个人盘符路径；
   - 清理 `scripts/` 中仅用于一次性 IDA 批量导出或已废弃的临时探查脚本（或明确归档到 `tools/reverse_engineering/` 并脱敏路径）。
2. **`docs/` 与 `reports/` 净室合规审计**：
   - **保留并合并 阶段 5 新成果到开源文档**（均须先脱敏）：
     - `docs/FM27_FIELD_DICTIONARY.md`（数据库字段中英文词典）
     - `docs/FM27_RULE_GROUP_DICTIONARY.md`（来自 `scratch/w5_02_rule_group_dict/out/FM27_RULE_GROUP_DICTIONARY.md`，保留结构定义与中英文释义，洗掉任何本机路径）
     - `docs/LEAGUE_DB_CHANGES_GUIDE.md`（来自 `scratch/w5_03_league_changes/out/LEAGUE_DB_CHANGES_GUIDE.md`）
     - `docs/FM27_LEAGUE_MASTER_DICTIONARY.md`（来自 `scratch/w5_04_rebuild/out/FM27_LEAGUE_MASTER_DICTIONARY.md`）
     - `docs/FM27_FMF_LEAGUE_GUIDE.md`、`docs/FM27_VS_FM24_ATLAS.md`、`docs/USER_GUIDE.md`
   - **裁剪 `reports/` 中不适合入库的超大/反编译片段文件**：
     - 检查 `reports/*.json`（合计 28 MB，其中 `ext2_master_l3_schema.json` 17.8 MB、`fm27_field_dictionary.json` 9.4 MB）：
       - 核查是否包含 Hex-Rays 反编译 C 源码片段（`excerpt`）或大段游戏原版文本；**如有反编译 C 源码摘录，一律剔除 `excerpt` 字段，仅保留 `va`、`offset`、`fourcc`、`type`、`enum` 等纯互操作元数据**；
       - 核查文件大小：若单个 JSON > 10 MB，建议提供紧凑生成脚本 + 精简 schema JSON（或压缩/拆分）以保持 Git 仓库轻量清爽。
   - 全部文档去除内部工具名与调度暗语，统一用开源项目语气；个人 Mod 名与任务书正文保留。

---

## 2. 开源仓库推荐目录结构（`<open-source repo>`）

```text
fm27db/
├── README.md                  # 开源总览：功能特性、架构、快速上手、BYOG 合规声明
├── LICENSE                    # 建议 MIT 或 Apache-2.0（请与用户确认最终许可证）
├── DISCLAIMER.md              # 法律与净室声明：不含任何 SI/SEGA 游戏资产、需用户自备正版 FM27
├── .gitignore                 # 严密屏蔽本地数据、SQLite、日志、.env、.i64、.dat/.fmf/.dbc
├── .env.example               # 环境变量模板（FM27_GAME_DIR / FM27_EDITOR_DIR 等）
├── pyproject.toml             # Python 3.12 依赖声明（zstandard, lxml, numpy 等）
├── docs/                      # 全套脱敏中文/英文文档与联赛字段词典
│   ├── USER_GUIDE.md
│   ├── FM27_LEAGUE_MASTER_DICTIONARY.md
│   ├── FM27_FIELD_DICTIONARY.md
│   ├── FM27_RULE_GROUP_DICTIONARY.md
│   ├── LEAGUE_DB_CHANGES_GUIDE.md
│   ├── FM27_FMF_LEAGUE_GUIDE.md
│   └── FM27_VS_FM24_ATLAS.md
├── schemas/                   # 脱敏精简后的机读 Schema/词典/枚举元数据 JSON（无 C 反编译片段）
├── scripts/                   # 保留完整可运行的纯 Python 解析/编解码/联赛/数仓/CLI 工具链
│   ├── fm27_config.py         # 纯环境变量配置，零硬编码路径
│   ├── fm27_sdk.py
│   ├── ...                    # 13 .dat 编解码 + ext5 + w5_01~w5_05 + FMF/DBC/XML 工具
│   └── audit_oss_cleanliness.py  # 自动化开源合规审计脚本（发布前必跑）
└── tests/                     # 不依赖原盘游戏文件的离线单元测试（--help + 合成字节 roundtrip）
```

---

## 3. 执行步骤与硬验收清单（IDE 代理逐项打勾）

1. **制定保留/剔除白名单并向用户确认**：
   - 确认开源许可证（MIT / Apache-2.0 / GPL-3.0）；
   - 确认是否彻底剔除 `w4_05_rebuild_world_fm27.py`（个人世界联赛脚本），还是脱敏改写为通用模板；
   - 确认 `reports/ext2_master_l3_schema.json`（17.8 MB）是精简去重入库还是由脚本本地重建。
2. **批量复制与清洗**：
   - 只读读取 `<source repo>`，按白名单输出到 `<open-source repo>`；
   - 逐文件清洗路径、内部工具名与反编译 C 源码摘录；个人 Mod 名与任务书保留。
3. **编写并运行自动化合规审计 `scripts/audit_oss_cleanliness.py`**（必须返回退出码 `0`）：
   - 个人路径/用户名扫描 = **0 命中**；个人 Mod 名（世界0.3.8 / 中国5级联赛 / 西北体育）按新口径保留。
   - 内部工具名扫描 = **0 命中**；
   - 密钥/Token 扫描 = **0 命中**；
   - 禁用扩展名扫描（`.dat`, `.fmf`, `.dbc`, `.i64`, `.sqlite`, `.bin`, `.exe`, `.dll`, `.c` 反编译文件）= **0 个**；
   - 单文件体积检查（建议无 > 10 MB 文件，整个仓库不含 `.git` < 30 MB）。
4. **代码可用性验证**：
   - 在**不设置** `FM27_GAME_DIR` 环境变量下，验证核心脚本 `--help` 与离线单元测试全部通过（`rc=0`）；
   - 在**临时设置** `FM27_GAME_DIR` / `FM27_EDITOR_DIR` 环境变量下，验证关键 `--selftest`（如 `ext5_server_extra_l3.py`、`w5_02_rule_group_dict.py`、`w5_03_league_changes_dict.py`、`w5_04_rebuild_league_hub.py`）全部通过（`rc=0`）。
5. **初始化干净 Git 仓库**：
   - 在 `<open-source repo>` 执行 `git init`、`git add .`、人工复核 `git status` 与 `git diff --cached --stat` 后，交由用户确认首次提交与推送远端。
