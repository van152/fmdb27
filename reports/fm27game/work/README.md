# work/ 中间数据说明

`work/` 保存分析时使用的临时索引、反汇编文本和可再生缓存，不属于最终报告的唯一证据来源。未经任务要求，不删除任何已有产物。

## T21 可再生缓存

- `work/sidx.pkl`（约 23 MB）：字符串位置缓存，可重建。
- `work/t21/xref.pkl`（约 17 MB）：函数、RIP 引用及调用关系缓存，可重建。
- 这两个文件都是**缓存**；`scripts/t21_plugin_internals.py --build` 重建 T21 报告产物，`work/sidx.py` 重新扫描并生成 `sidx.pkl`。若需重建 `xref.pkl`，先生成 `sidx.pkl`，再运行 `work/t21_xref.py`。

命令（均从仓库根目录执行）：

```powershell
py -V:3.12 -B scripts/t21_plugin_internals.py --build
py -V:3.12 -B work/sidx.py
py -V:3.12 -B work/t21_xref.py
```

缓存只是加速/查询索引；报告、JSON 与脚本应优先用于复核结论。重建时，脚本只读外部安装目录，写入目标仍为本工作区。
