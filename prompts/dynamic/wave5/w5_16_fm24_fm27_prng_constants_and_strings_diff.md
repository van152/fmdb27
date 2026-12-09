# W5-16｜FM24 vs FM27 全二进制模块、命名空间与浮点常量池全景普查

> 专属独立输出目录：`<fm-dynamic>\wave5\w5_16_fm24_fm27_prng_constants_and_strings_diff`
> 所有脚本、中间文件、`REPORT.md`、`verify_w5_16.py`、`verification.json` 必须全部写入此目录。

## 核心任务目标
发挥大批量 PE/字符串/浮点常量/PCG 站点自动化普查能力，对 `bin\fm24\fm.exe`（`.sdata`/`.idata`，严禁触碰 `.arch` 等保护区段）与 `bin\game_plugin.dll` 做全量定量对比：
1. **命名空间与类数量普查**：提取两代二进制中全部 `db::*`、`simatch::*`、`sicomps::*`、`sitactics::*` 等 C++ 符号/诊断字符串，统计 FM27 相对 FM24 **新增类/函数、删除类/函数、保留类/函数** 的精确计数与 Jaccard/Dice 相似度（重点聚焦比赛引擎、青训、转会、女足 `WMN_*`、赛事规则、UI/核心分离）。
2. **关键物理与模拟浮点常量池对照**：批量核验两代二进制中球场米制常量（`16.459`, `7.32`, `2.44`, `105.0`, `68.0`）、时间步（`1/24`, `-1/48`）、理想气体常数（`0.0289644`, `8.31446`, `273.15`）、合同上限（`0x1DCD6500`）、PCG64 乘数（`0x5851F42D4C957F2D`）的出现频次与段分布。
3. **输出结构化全景索引 JSON**（写入本轨目录，切勿向 stdout 倾倒 >200 KB），并完成全量自测。
4. **交付**：`fm24_fm27_module_census.json`、`verify_w5_16.py`、`verification.json`（含 `all_pass`, `artifact_verification_pass`, `exact_engine_closed`, `samples`, `checks`, `scope`, `binary`）与 `REPORT.md`。

## 通用工程规范
- 必须使用 **`py -3.14`** 运行全部脚本与验证。
- 权威真值表：`<fm-dynamic>\docs\TRUTH_TABLE.md`。
- 严禁触碰 `.arch` 等 DRM/加壳保护区段；每条结论标 `[L3-静态反汇编确认]` / `[L4-真机动态实锤]`。
- 确保 `REPORT.md` 与 `verification.json` 均非空落盘后再结束。
