# T37-13 状态：部分完成，实机回测阻断

- 33 个 T31–T36 `reimpl_*.py` 已复制，见 `BACKTEST_MATRIX.json`。
- 已尝试只读 broker snapshot；失败原因：`fm.exe is not running`。
- 没有获得实机观测，故未计算 MAE / 最大误差 / 命中率，未修复或复测代码。
- `verify_result.json` 如实为 `all_pass=false`；不得将本轨道标记为完成。
- 游戏进程运行后需重新采集并完成每模块 >=5000（或可用全量）样本回测。
