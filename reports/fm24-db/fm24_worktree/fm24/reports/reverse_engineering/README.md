# 静态逆向证据

- `decompiled/function_<VA>.c`：从原 `reports/` 根目录搬来的 86 份伪代码，文件内容保持不变。
- `ida_focus_results.json`：原聚焦分析索引。
- 来源、二进制归属和重放限制仍以 [IDA_PROVENANCE.md](../qa/IDA_PROVENANCE.md) 及各专题报告为准。文件名中的 VA 本身不能说明来自 fm.exe 还是 editor.exe。
- 专题已有的 `editor_gen/*_evidence/`、`save_decode/ida/` 等证据不重复归并，避免破坏关联。

`ida_focus.py` 的新伪代码和摘要输出也已指向这里；本轮只改输出路径，**没有执行 IDA 或写入任何 IDB**。

原始 JSON/日志里旧的 `reports/function_*.c` 路径作为历史记录保留。按 [旧→新清单](../../docs/maintenance/cleanup_20261117.moves.json) 定位，不把历史记录改写成当时并不存在的新路径。

这些文件是 L3 静态证据，不证明修改产物被游戏接受。
