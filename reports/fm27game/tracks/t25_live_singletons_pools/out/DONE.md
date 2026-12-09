# DONE: t25_live_singletons_pools

- **状态**: 已完成（实机只读全量验证通过，耗时 0.30s，PID `2436`，`base=0x7ff9bbe50000`）
- **全局单例成果**: `.xdata`/`.bss` 实机捕获 **326** 个活跃全局指针 → **301** 个去重独立实例（271 个 C++ 类）；**127/132 (96.2%)** `MANUAL_SINGLETON<*>` 实机验证通过。
- **活跃对象池成果**: 逆向修正 FM27 `MEMORY_POOL` 真实布局（`0x50` 字节 + `0x50` 处 TLS guard，修复旧快照 `+0x10` 偏移问题），在 `.xdata` 实机发现 **273** 个对象池，其中 **242** 个活跃（总计 **3,643,315** 个活跃对象 / **267.64 MB**），**106** 个精确对齐到 C++ RTTI 虚表类，**211/224** 覆盖旧快照并补充 33+ 个新活跃池。
- **交付文件**:
  - `<fm27game>\tracks\t25_live_singletons_pools\out\REPORT.md`
  - `<fm27game>\tracks\t25_live_singletons_pools\out\live_singletons.json`
  - `<fm27game>\tracks\t25_live_singletons_pools\out\active_pools_enriched.json`
  - `<fm27game>\tracks\t25_live_singletons_pools\out\verify_live_singletons_pools.py`
  - `<fm27game>\tracks\t25_live_singletons_pools\out\DONE.md`
