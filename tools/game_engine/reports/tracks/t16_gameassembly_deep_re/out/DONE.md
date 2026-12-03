# T16 完成标记

- 三份 JSON 证据产物及 `REPORT.md` 已生成。
- 静态离线；只读安装目录；未启动或调试游戏。
- `game_plugin.dll` 仅读取 PE 导出名称表，未分析其代码。
- 验证：`py -V:3.12 -B scripts/t16_verify.py --selftest`。
