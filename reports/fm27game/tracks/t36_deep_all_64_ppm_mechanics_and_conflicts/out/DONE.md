# T36-03 阶段性收尾

新增直接静态分析资产：`scan_ppm_static.py` / `ppm_static_evidence.json`。通过 t25 toolkit 定点搜索 `.xtext` 位移并按 pdata 解码候选函数；rtti 缓存命中 PPM learn/unlearn 等类及 vtable。确认 learn/unlearn gate RVA `0x3E2C270` / `0x3E2C390`，并从 `0x4F1BD50` 提取 40 条 16-byte mask 记录。`reimpl_ppm_64_engine.py` 已收录原始表数据；验证脚本对 table / RTTI 作一致性检查。

**状态：BLOCKED / NOT COMPLETE。** `verify_result.json` 的 `all_pass=false`。旧 mutex claim 有 11 个实时共现反例；完整 64 个 PPM 语义映射、比赛引擎逐动作消费/权重、表的最终语义、学习/遗忘概率公式仍未全部闭合，因此未声称完成或 1:1 复刻。

全量只读快照：`live_snapshot/`（32,886/32,886 pointer-array 项）。
