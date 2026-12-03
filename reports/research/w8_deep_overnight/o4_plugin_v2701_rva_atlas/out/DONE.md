# DONE — O4 v2701 plugin atlas

- 已完成离线 PE / 导入导出 / unwind 函数 / 字符串 / RIP xref / 直接调用图静态索引。
- SQLite: `v2701_plugin_atlas.sqlite`（286 MiB）；查询脚本：`query_atlas.py`。
- 完整统计、锚点证据限制、复现方式：见 `REPORT.md` 和 `atlas_profile.json`。
- `py -V:3.12 -B scripts/o4_plugin_v2701_atlas.py --selftest`：6/6 PASS。
- 诚实留白：RTTI 文本候选已收录，但未确认 COL/vtable 关联；除属性解析函数字节指纹外，旧 T21 锚点未证实迁移。样本实测 398,661,632 B，hash 见 profile。
