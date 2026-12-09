# T34-02 交付完成

交付文件已写入本目录：

- `REPORT.md`：反汇编证据、字段、已确认公式/常量、未决事项。
- `medical_sports_science_catalog.json`：机器可读的函数/字段/公式目录。
- `reimpl_medical_sports_science.py`：已证实算术片段的可执行 Python 与 smoke tests；**完整 native tick 标记 UNRESOLVED**，不会伪装为 1:1。
- `verify_medical_roi_live.py`：仅使用 `t25_live_broker.py` `read-rva`/`read-va` 的只读验证器。
- `verify_result.json`：由实机 PID 29412 实际读取生成，顶层含 `all_pass`、`checks` 和 `summary`。

最近一次实机核验结果：**8/9 passed，1 failed，`all_pass=false`**。失败项是 `full_native_roi_formula_closure`：新伤概率/完整 RNG 上下文、复发、注射增量、设施恢复曲线及货币 ROI 尚未闭合。此失败为真实保留项，不代表内存布局抽查失败，也没有生成伪造的全通过结果。

验证器使用只读 broker，不含写入、调试器或进程 dump 操作。Python smoke tests 和语法编译检查已执行通过。
