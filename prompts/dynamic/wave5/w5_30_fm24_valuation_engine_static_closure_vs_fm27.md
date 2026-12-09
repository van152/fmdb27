# W5-30｜FM24 身价主引擎与 8 大辅助函数全量静态拆解 vs FM27（`0x166E970`）1:1 代际对比

> 专属独立输出目录：`<fm-dynamic>\wave5\w5_30_fm24_valuation_engine_static_closure_vs_fm27`
> 所有脚本、中间文件、`REPORT.md`、`verify_w5_30.py`、`verification.json` 必须全部写入此目录。

## 核心任务目标
承接你在 `W5-18` 与 `W5-25` 中对 FM27 身价主引擎 `0x166E970` + 8 大辅助函数（`0x16721F0`, `0x1685FB0`, `0x1686290`, `0x1686560`, `0x1687620`, `0x16881D0`, `0x1688520`, `0x16A4460`, `0x16AA690`）的完整静态闭环，现在把这套精确蓝图镜像到 **FM24（`bin\fm24\fm.exe`，ImageBase `0x140000000`，`.sdata` `0x1000..0x557F000`，严禁触碰 `.arch`）**：
1. **在 FM24 `fm.exe` 中精确定位对等的身价主引擎及全部辅助函数**：
   - 利用 FM24 已知身价偏移 `+0x1D0`（vs FM27 `+0x234`）、哨兵 `300,000,000` / `-1`、21 档声望表（FM27 `@0x4E8A06C` `10..100,000,000`）、位置封顶 `120M/90M/60M/65M/60M`、分类表 `(10,9,8,7,7,7,6,6,5,4,4,4,3,2,...)` 与澳洲/特殊联赛门控常量，锁定 FM24 的精确函数 RVA 边界。
2. **逐项 1:1 量化 FM24 → FM27 身价引擎到底改了什么**：
   - 对比 21 档声望表、位置封顶、142 个浮点阶段乘数、年龄/合同剩余年限/声望曲线、以及特殊联赛门控（如沙特/澳超/英超等）；
   - 实证验证 FM24 `captures\wave4_fm24\fm24_pool1_t0.bin`（含 3,000 名实机 FM24 球员，`+0x1D0` 身价、`+0x200` CA、`+0x202` PA）的分布与哨兵比例，与 FM27 13,360 球员同口径对照！
3. **交付**：`reimpl_fm24_valuation_diff.py`、`verify_w5_30.py`、`verification.json`（含 `all_pass`, `artifact_verification_pass`, `exact_engine_closed`, `samples`, `checks`, `scope`, `binary`）与 `REPORT.md`。

## 通用工程规范
- 必须使用 **`py -3.14`** 运行全部脚本与验证。
- 权威真值表：`<fm-dynamic>\docs\TRUTH_TABLE.md`。
- 严禁触碰 `.arch`；每条结论标 `[L3-静态反汇编确认]` / `[L4-真机动态实锤]` / `[待进一步动态验证]`。
- 确保 `REPORT.md` 与 `verification.json` 均非空落盘后再结束。
