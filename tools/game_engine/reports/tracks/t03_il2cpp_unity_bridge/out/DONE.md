# T03 完成标记

- 状态：完成
- 验证：`py -V:3.12 -B scripts/t03_verify.py --selftest` → `T03 SELFTEST PASS`，RC=0
- 关键实测：metadata **v39**（非提示中的 v38）、31 张 (offset,size,count) 表、143 程序集、
  20,104 类型、143,695 方法、91,932 字段；字符串索引为 blob 字节偏移。
- 桥接：`FM.GamePlugin.Bindings.MarshallingWrappers` 78 方法，含 3 个 `game_plugin_*` 原生入口点。
- USYM：Unity USYM v2；构建路径指向 Unity 6000.3.18f1。
- UI：`ui-styles`/`ui-visualtreeassets` 等 Addressables bundle 可替换；逻辑固化于 IL2CPP。
- 全部输入只读，未启动游戏、未调试、未脱壳。

产物：
- `scripts/t03_verify.py`
- `out/metadata_summary.json`
- `out/game_plugin_bridge_api.json`
- `out/ui_skin_architecture.json`
- `out/REPORT.md`
- `out/DONE.md`
