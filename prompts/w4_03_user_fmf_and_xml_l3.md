# W4-03 — 静态 L3 打穿 `editor.exe` 用户 `.fmf` / 标准 `.xml` / `02 01 xml.` 导入导出器 + 完整接入联赛编译器与 FM24 移植器

> **目标**：接力刚刚 14 分钟攻破 AES-128-CTR `cbd.` v5/v6（22/22 官方 `.dbc`，16,126 条变更）的 `W4-02`，直击其已锁定的精确锚点 **`0x14010E270`、`0x141038B00`、`0x14086D110`**（及其调用链），纯静态 L3 完整还原 FM27 `editor.exe` 的：
> 1. **用户保存/加载 `.fmf` 补丁包的精确结构**（外层 FMF 成员名、版本号、`cbd.` v6 / `02 01 xml.` / `config.xml` 打包方式）；
> 2. **标准编辑器文本 `.xml` 导入/导出文法**（`<record>` / `<list>` / `db_changes` / `files` / `rule_group` / 国家基础与高级规则 / 洲际规则）；
> 3. **`02 01 xml.` 二进制 XML 编解码器**（如在 `editor.exe` 存在）；
> 4. **全量接入并升级** `scripts/w4_01_league_builder.py` 与 `scripts/w4_01_fm24_migrator.py`（支持真实二进制 `.fmf`/`.dbc` 与标准可导入 `.xml` 双向读写 + 全量 SQLite UID 与 412 项 FM24→FM27 4CC 审计），把 FM27 自制/移植 `.fmf` 引擎推到 **静态 L3 100% 闭环**！

## 0. 严格纪律与路径边界

1. **所有外部目录严格只读**：严禁修改 `<game root>/...`、`<fm24 worktree>`、`<fm27 worktree>/fm27main`。
2. **纯静态离线分析（L4=0）**：严禁启动任何游戏/编辑器进程。
3. **IDA 数据库**：可从 `<fm27 worktree>/fm27main\ida\fm27_editor.i64` 复制（或直接复用已完工的 `scratch/w4_02_cbd_fmf/fm27_editor_work.i64`——`W4-02` 已退出，无并发访问）到 `scratch/w4_03_user_fmf/fm27_editor_work.i64`，严禁打开只读源 IDB。
4. **诚实原则**：每条节点名、属性名、标志位、二进制 tag 必须给出 `editor.exe` 精确 VA 依据；未遇到或未反编译的分支诚实标注 `held` 并在报告中给出精确 VA，绝不伪造“编辑器已实测导入”（明确标注 L3 静态闭环、L4=0）。

---

## 1. 三大核心任务

### 任务 A：`scripts/w4_03_user_fmf_xml.py` — 静态 L3 还原用户 `.fmf` + 标准 `.xml` + `02 01 xml.`
1. 从 `0x14010E270`、`0x141038B00`、`0x14086D110` 向上下追溯完整调用链（含 `save_editor_data` / `load_editor_data` / `export_xml` / `import_xml` / `save_fmf` / `load_fmf` / `02 01 xml.` 流读写器）：
   - 确认 FM27 `editor.exe` 保存一份用户自定义 `.fmf` 补丁（Editor Data）时，究竟写的是：
     - 外层 FMF 档案里有哪些固定成员文件（例如 `*.dbc` / `*.xml` / `config.xml` / `rules`）？
     - 内部载荷是 `cbd.` v6（复用 `scripts/w4_02_dbc_fmf_codec.py`）还是 `02 01 xml.` 还是纯文本 XML？
     - 头部与 `metadata` 记录里哪些字段是必填的（如 `svvs` / `dchc` / `ver` / `db_version` / `verified` / `rule_group`）？
   - 确认 FM27 `editor.exe` 导入/导出标准明文 `.xml`（如 `Import...` / `Export...`）时：
     - `<record>` / `<list>` / `<integer>` / `<unsigned>` / `<boolean>` / `<real>` / `<string>` / `<date>` / `<flags>` / `<large>` 等全部 XML 标签与 `cbd.` 二进制 wire type（`0x01..0x20` 等）的 **1:1 精确映射表**！
     - 能够把 **全部 22 个官方 `db/2700/dbc/*.dbc`（16,126 条变更记录）** 转换成**100% 符合 `editor.exe` 标准文本导入器语法的可读 `.xml`**，并能反向无损编回 `cbd.` v6 二进制且明文 `diff == 0`！
   - 若 `editor.exe` 中存在 `02 01 xml.` 二进制 XML 读写器，还原全部 tag 并实现无损往返自检。
2. 暴露干净 API 与 CLI（`scripts/w4_03_user_fmf_xml.py`）：
   - `cbd_to_editor_xml(doc)` / `editor_xml_to_cbd(xml_text)`（标准编辑器可导入 XML ↔ `cbd.` 二进制无损互转！）
   - `pack_user_fmf(doc, out_path, ...)` / `unpack_user_fmf(in_path)`（完全按 `editor.exe` 真实保存流程打包/解包用户 `.fmf`！）
   - 支持 CLI：`--help`、`to-xml <in.dbc|fmf> --out <out.xml>`、`to-fmf <in.xml> --out <out.fmf>`、`inspect-fmf <in.fmf>`、`--selftest`（实测 22/22 官方 `.dbc` 经「`dbc → 标准编辑器 XML → cbd 二进制`」双向无损明文 `diff == 0` + 用户 `.fmf` 打包解包自检！）。

### 任务 B：全面升级 `scripts/w4_01_league_builder.py`
- 接入 `w4_03_user_fmf_xml.py` + `w4_02_dbc_fmf_codec.py`：
  - `build <spec.json> --out-dir <dir>` 现在同时产出：
    1. **标准可导入 FM27 编辑器 `.xml`**（含经过 `editor.exe` L3 核证的真实 `<record>` 结构、合法 `db_changes` 与基础/高级规则节点）；
    2. **与 `editor.exe` 真实保存格式完全一致的用户 `.fmf` 补丁档**（不再是 resource FMF 占位！）；
  - 保留并增强 `fm27_warehouse.sqlite` 零幻觉校验（校验 nation / comp / club / city / stadium / person UID + 防撞女足 ID 检查 + 4CC 合法性检查）。
  - 扩充 `docs/examples/demo_custom_league.json`（包含至少 1 条真实 `db_changes` 实体修改 + 1 套基于 FM27 真实俱乐部 UID 的自定义联赛规则），并确保 `--selftest` 实测编译 → 解包回读 100% 一致退出码 `0`！

### 任务 C：全面升级 `scripts/w4_01_fm24_migrator.py`
- 接入 `w4_03_user_fmf_xml.py` + `w4_02_dbc_fmf_codec.py`：
  - 现在**原生支持直接读取任意二进制 `.fmf` / `.dbc`（`cbd.` v4/v5/v6 + `02 01 xml.`）以及明文 `.xml`**！
  - 自动执行全量审计与可安全迁移项自动转换：
    1. **UID 全量审计**（查 `fm27_warehouse.sqlite`）：标注 `OK` / `RENAMED` / `MISSING_IN_FM27` / `WOMENS_ID_COLLISION`；
    2. **412 项 FM24→FM27 4CC 差异审计**（读 `reports/ext2_fm27_new_fields.json`）：精确检出 56 个已移除字段、2 个类型变更字段 `Nfrp`/`lpnd`、`nation` → `NTC` 拆分影响；
    3. **版本头自动升级**（`2400`→`2700` / `svvs` 等按 `editor.exe` 真实版本字段更新）；
    4. 同时输出迁移后的 **标准 FM27 `.xml` + FM27 用户 `.fmf` + 中文 `migration_report.md` & `migration_report.json`**！
  - `--selftest` 必须实测 **二进制 `.fmf`/`.dbc` 移植链路 + 明文 `.xml` 移植链路**，验证脏字段阻断、干净分支迁移后回读无损，退出码 `0`！

---

## 2. 交付物与验收标准

1. 脚本：
   - 新增：`scripts/w4_03_user_fmf_xml.py`
   - 升级：`scripts/w4_01_league_builder.py`、`scripts/w4_01_fm24_migrator.py`
2. 文档与示例：
   - 更新：`docs/FM27_FMF_LEAGUE_GUIDE.md`、`docs/examples/demo_custom_league.json`
3. 产物目录：`scratch/w4_03_user_fmf/out/`
   - `xml_wire_type_map.json`（`editor.exe` 标准 XML 标签 ↔ `cbd.` 二进制 wire type 完整对照表与 VA）
   - `user_fmf_structure_l3.json`（用户 `.fmf` 包装格式、成员名、版本字段与 VA）
   - `dbc_22_xml_roundtrip.json`（22/22 官方 `.dbc` 经标准编辑器 XML 往返校验结果）
   - `REPORT.md` & `DONE.md`
4. 全部 4 个自测均须实测退出码 `0`：
   ```powershell
   py -V:3.12 -B scripts/w4_03_user_fmf_xml.py --selftest
   py -V:3.12 -B scripts/w4_02_dbc_fmf_codec.py --selftest
   py -V:3.12 -B scripts/w4_01_league_builder.py --selftest
   py -V:3.12 -B scripts/w4_01_fm24_migrator.py --selftest
   ```
