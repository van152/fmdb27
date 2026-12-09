# W5-33｜FM27 + FM24 存档（`.fm`）与编辑器数据包（`.fmf`/`.dbc`）序列化区块头、压缩算法与版本号跨代 Schema 全提取

> 专属独立输出目录：`<fm-dynamic>\wave5\w5_33_fm27_fm24_editor_data_fmf_and_save_compression_schema`
> 所有脚本、中间文件、`REPORT.md`、`verify_w5_33.py`、`verification.json` 必须全部写入此目录根目录。

## 核心任务目标
对 `bin\game_plugin.dll`（FM27）与 `bin\fm24\fm.exe`（FM24，严禁触碰 `.arch` 等保护区段）中纯数据序列化/存档读写模块做全量自动化普查：
1. **存档（`.fm`）与资源包（`.fmf` / `.dbc`）区块头与压缩标识**：定位文件魔数（如 `fmf` / `tad` / `zstd` / `zlib` 魔数及序列化版本常量）、流式读写类 RTTI 与主版本号（FM24 vs FM27 版本号变更清单）。
2. **核心实体序列化 Tag / 4CC 列表对比**：提取 `ACTUAL_PLAYER`、`CLUB`、`COMPETITION`、`CONTRACT`、`TACTIC`（`.fmf` 战术文件）在存档/导出文件中的字段 Tag 列表与 FM24 → FM27 增删变化。
3. **交付**：`serialization_schema_fm27_fm24.json`、`verify_w5_33.py`、`verification.json`（轨道根目录，含 `all_pass`, `artifact_verification_pass`, `exact_engine_closed`, `samples`, `checks`, `scope`, `binary`）与 `REPORT.md`。

## 通用工程规范
- 必须使用 **`py -3.14`** 运行全部脚本与验证；单次输出勿超 200 KB。
- 权威真值表：`<fm-dynamic>\docs\TRUTH_TABLE.md`。
- 严禁触碰 `.arch`；每条结论标 `[L3-静态反汇编确认]` / `[L4-真机动态实锤]`；确保 `REPORT.md` 与 `verification.json` 均非空落盘在轨道根目录后再结束。
