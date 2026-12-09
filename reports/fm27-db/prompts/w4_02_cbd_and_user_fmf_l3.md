# W4-02 — `editor.exe` 静态 L3 破解 `cbd.` v5/v6（22/22 官方 `.dbc`）与 FM27 用户 `.fmf` / `.xml` 补丁完整读写规范

> **目标**：接力刚刚提交的 `W4-01`（已 100% 闭合 `sicomps/comps.dbc` 1,340 成员 + `format.fmf`/`basic comps.fmf`/`editor.fmf`，但诚实将 `cbd.` v5/v6 22 个官方 `.dbc` 与用户自定义 `.fmf` 保存格式标为 `held`），通过 **静态 IDA 反编译 `editor.exe`（纯离线静态 L3，不启动任何外部程序）**，一次性打穿以下全部 `held` 项，让 FM27 任意 `.fmf` / `.dbc` / `.xml` 补丁（含 `db_changes` 变更指令 + 国家/洲际高级规则 `rule_group`）实现 **100% 官方同构的读写闭环**！

## 0. 严格纪律与路径边界

1. **所有外部目录严格只读**：严禁修改 `<game-root>\...`、`<fm24-db>`、`<work-root>\fm27\fm27main`。
2. **纯静态离线分析（L4=0）**：严禁启动任何游戏/编辑器进程。
3. **IDA 数据库隔离**：从 `<work-root>\fm27\fm27main\ida\fm27_editor.i64` 复制到任务私有目录 `scratch/w4_02_cbd_fmf/fm27_editor_work.i64` 后再调用 `idalib`（使用 `<ida-root> Professional 9.4\idalib\python`）。严禁直接打开只读源 IDB 或其他任务的 `.i64`。
4. **代码写入范围**：仅新增 `scripts/w4_02_*.py`（及在验收通过后可更新 `scripts/w4_01_fmf_codec.py` / `scripts/w4_01_league_builder.py` / `scripts/w4_01_fm24_migrator.py` 接入新解码器，保证全部旧 `--selftest` 依然退出码 `0`）与 `scratch/w4_02_cbd_fmf/`。
5. **诚实原则**：每条解码规则必须附 `editor.exe` 精确 VA 证据；对全部 22 个官方 `db/2700/dbc/*.dbc` 逐档做 `diff == 0` 语义解包与重编码验证；若存在加密/混淆/校验和，必须从 `editor.exe` 静态代码还原精确算法，严禁猜测。

---

## 1. 四大核心攻坚目标

### 目标 A：彻底破解 `cbd.` v5 / v6（22/22 官方 `db/2700/dbc/*.dbc`）
- 已知断点（来自 `W4-01` `REPORT.md`）：
  - `sicomps/comps.dbc` 是 `cbd.` v4（已 100% 闭合，1,340 成员）；
  - `create a club.dbc` 是 `cbd.` v5 + zlib，解压流内起始 `01 10 00 00 00 10 00 00 00`；
  - 其余 21 个 `db/2700/dbc/*.dbc`（如 `youthleague.dbc`、`germany.dbc`、`d0_mf_assorted_data_changes.dbc`、`d0_wf_assorted_data_changes.dbc`、`j_league_transfers_fm27.dbc` 等）为 `cbd.` v6，起始 `03 01 63 62 64 2e 06 00 01 10 00 00 00 10 00 00 00`。
- **静态反编译路径**：
  - 在私有 `fm27_editor_work.i64` 中搜索 `"cbd."` / `0x2E646263` / `"dbc"` / `"fmf"` / `"db_changes"` / `"rule_group"` / `"xml."` 相关函数，定位 `cbd.` 版本分派（v4 / v5 / v6）与负载读取/写出函数！
  - 还原 `01 10 00 00 00 10 00 00 00` 的真实含义（压缩/分块/加密/流头/变长表？）及其内部全部 `db_changes`（新增/修改/删除记录、字段 4CC、旧值/新值、UID、类型、版本戳）与规则节点二进制文法。
- **硬验收门禁**：
  - **22 / 22 个官方 `db/2700/dbc/*.dbc` 全部解码为可读 JSON + 标准 `.xml`**（抽样展示真实转会/球衣/女足数据修改/青年联赛条目，例如 `j_league_transfers_fm27.dbc`、`d0_wf_assorted_data_changes.dbc`、`youthleague.dbc`！）；
  - **22 / 22 个官方 `.dbc` 全部实现双向无损重编码**（解压明文或二进制流 `diff == 0`，SHA-256 逐字节一致！）。

### 目标 B：静态还原 FM27 `editor.exe` 用户自定义 `.fmf` / `.xml` 补丁的真实导入/导出格式
- 在 `fm27_editor_work.i64` 中定位 `editor.exe` 保存/加载用户 Editor Data（`.fmf` 与 `.xml`）的精确函数（如 `save_editor_data` / `load_editor_data` / `export_xml` / `import_xml` / `02 01 xml.` 二进制 XML 编解码器、`comp_editor` / `rule_group` / `nation_rules` / `continent_rules` / `advanced_rules` 序列化器）。
- 明确回答并代码实现：
  1. FM27 用户保存的 `.fmf` 补丁内部到底包含哪些成员文件（例如 `config.xml`？`<name>.xml` 二进制流？`db_changes`？`rule_group`？）以及精确的头部版本号（`2700` / `0x0FA0` / `ver` 字段）？
  2. `02 01 xml.`（二进制 XML 流）与明文 `.xml`（`<record>` / `<list>` / `<string>` / `<integer>` / `<unsigned>` / `<boolean>` / `<real>` / `<date>` / `<flags>`）的 100% 精确双向互转算法（附函数 VA）！
  3. **基础规则（`nation_rules` / `continent_rules`）与高级规则（`rule_group` / `list id="files"` / `stage` / `fixture_rules` / `qualification` / `cup`）** 的真实 FM27 顶层 XML 包装格式与校验标志（`verified` / `rule_version` / `db_version`）！

### 目标 C：升级 `w4_01_fmf_codec.py` / `w4_01_league_builder.py` / `w4_01_fm24_migrator.py`（或新增统一入口 `scripts/w4_02_fmf_master.py`）
1. **`scripts/w4_02_dbc_fmf_codec.py`**：
   - 完整实现 `cbd.` v4 / v5 / v6 + `02 01 xml.` + 用户 `.fmf` Editor Data 双向无损编解码；
   - 支持 CLI：`unpack <in.fmf|dbc> --out <dir>`（输出人类可读 `.xml` + `.json`）、`pack <in.xml|json> --out <out.fmf|dbc>`、`inspect <file>`、`--selftest`（实测 22/22 官方 `.dbc` + `sicomps/comps.dbc` + `02 01 xml.` 往返 `diff == 0`！）。
2. **升级 `w4_01_league_builder.py`（或 `w4_02_league_compiler.py`）**：
   - 支持输出**100% 符合 `editor.exe` 真实导入/加载规范的 FM27 用户 `.fmf` 补丁 + 明文 `.xml`**（同时支持 `db_changes` 实体增改 + 国家/洲际基础规则 + 高级规则 `rule_group` 节点！）；
   - 用 `demo_custom_league.json` 编译出的 `.fmf` 与 `.xml`，经过 `w4_02_dbc_fmf_codec.py` 独立回读核验 100% 无损一致且所有 UID 经 `fm27_warehouse.sqlite` 核验有效。
3. **升级 `w4_01_fm24_migrator.py`**：
   - 支持直接解包 **FM24 二进制 `.fmf` / `.dbc`（含 `cbd.` v4/v5/v6 与 `02 01 xml.`）以及明文 `.xml`**，不再对二进制补丁报 `unknown binary held`！
   - 对所有 `db_changes` 与 `rule_group` 自动完成 FM24→FM27 全量 UID 审计（查 `fm27_warehouse.sqlite`）+ 412 项 4CC 差异审计 + 版本头升级，并输出可直接导入 FM27 编辑器的 `.xml` + `.fmf`！

---

## 2. 交付物与验收标准

1. 核心脚本：
   - `scripts/w4_02_dbc_fmf_codec.py`（`--help` / `unpack` / `pack` / `inspect` / `--selftest`）
   - 更新并验证 `scripts/w4_01_league_builder.py`、`scripts/w4_01_fm24_migrator.py`（确保全部接入真实 `cbd.` v5/v6 与用户 `.fmf` 编解码器）
2. 文档更新：`docs/FM27_FMF_LEAGUE_GUIDE.md`（补充 `cbd.` v5/v6 解包样例、真实用户 `.fmf` 内部结构、以及如何直接移植真实 FM24 `.fmf` 联赛）。
3. 产物目录：`scratch/w4_02_cbd_fmf/out/`
   - `dbc_22_closure.json`（22/22 官方 `.dbc` 逐档解码统计、变更条数、往返 `diff` 与样本）
   - `user_fmf_format_l3.json`（`editor.exe` 用户 `.fmf` / `02 01 xml.` / `cbd.` v5/v6 读写函数 VA 与完整文法）
   - `REPORT.md`（中文完整逆向报告，附精确函数 VA 与官方 `.dbc` 解码样例，例如女足变更/J联赛转会/青年联赛）
   - `DONE.md`
4. 全部自测退出码须实测为 `0`：
   ```powershell
   py -V:3.12 -B scripts/w4_02_dbc_fmf_codec.py --selftest
   py -V:3.12 -B scripts/w4_01_league_builder.py --selftest
   py -V:3.12 -B scripts/w4_01_fm24_migrator.py --selftest
   ```
