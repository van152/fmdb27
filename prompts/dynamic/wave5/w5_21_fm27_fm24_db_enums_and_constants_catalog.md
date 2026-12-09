# W5-21｜FM27 + FM24 全局业务枚举与常量查表目录（合同条款/伤病/天气/性格/位置/奖项枚举全提取）

> 专属独立输出目录：`<fm-dynamic>\wave5\w5_21_fm27_fm24_db_enums_and_constants_catalog`
> 所有脚本、中间文件、`REPORT.md`、`verify_w5_21.py`、`verification.json` 必须全部写入此目录。

## 核心任务目标
为后续 `fm_truth_sdk` v1.0 打造权威的底层业务枚举与常量字典！批量扫描 `bin\game_plugin.dll`（FM27）与 `bin\fm24\fm.exe`（FM24，严禁触碰 `.arch` 等保护区段）：
1. **核心枚举字符串表与整型 ID 映射提取**：
   - 合同条款类型（Contract Clause Kinds，结合 `W1-05` 的 `u8 kind@+6`）；
   - 伤病类型与身体部位（Injury Types / Body Parts）；
   - 天气与草皮状况（Weather / Pitch Condition）；
   - 球员性格标签与媒体处理风格（Personality / Media Handling Archetypes）；
   - 转会状态/租借/解约金类型、赛事规则标志位（Competition Flags / Registration Rules）。
2. **FM24 vs FM27 枚举增删对比**：量化每类枚举在 FM27 中相对 FM24 新增了多少项（如女足/新赛制/新条款）、删除了多少项，输出结构化 JSON 目录 `fm27_fm24_enums_catalog.json`（写入文件，切勿向 stdout 倾倒 >200 KB）。
3. **交付**：`fm27_fm24_enums_catalog.json`、`verify_w5_21.py`、`verification.json`（含 `all_pass`, `artifact_verification_pass`, `exact_engine_closed`, `samples`, `checks`, `scope`, `binary`）与 `REPORT.md`。

## 通用工程规范
- 必须使用 **`py -3.14`** 运行全部脚本与验证。
- 权威真值表：`<fm-dynamic>\docs\TRUTH_TABLE.md`。
- 每条结论标 `[L3-静态反汇编确认]` / `[L4-真机动态实锤]`；确保 `REPORT.md` 与 `verification.json` 均非空落盘后再结束。
