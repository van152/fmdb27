# T23E DONE

- 脚本：`scripts/t23e_plugin_rt.py`（支持 `--selftest`，RC=0）。只读：不 attach、不下断点、不暂停线程、不 WriteProcessMemory，仅在工作区写文件。
- 核验对象：`fm.exe` PID 35448 中 `game_plugin.dll`，运行时基址 `0x7FFE17200000`，与期望基址一致 ✓。
- 按任务规定用 `scripts/t21_plugin_internals.py` 的 `load_image()` 载入静态镜像（1 次只读磁盘读取），抽 200 条 `RUNTIME_FUNCTION` 起点 + 200 条 RIP 引用，与 `p.read(base+rva,16)` 逐字节比对，产出 `rt_verify.json`。
- 结果：与 load_image() 参考镜像一致率 1/200（函数起点）、0/200（RIP）；根因是参考镜像（11-26 构建，406,938,072 B）与运行时模块（v27.0.1，398,661,632 B）为不同构建版本，属跨版本漂移，非重定位/热补丁。
- 完整性对照（运行时 vs 实际加载的 v27.0.1 盘面文件）：函数起点 199/200 一致，唯一差异 `0x04C2E310` 为绝对地址重定位 fixup（`0x...1804915C0` → `0x...7FFE176915C0`），证实地址翻译准确、无运行时热补丁。
- 运行时 `.text` 可执行区间共 28 个（主代码区 `0x7FFE17201000/0x04BDC000/PAGE_EXECUTE_READ`），与静态节表（仅 `.xtext`、`.tls$` 标记可执行）对照见 REPORT。
- `--selftest` 全绿：7 checks, ALL PASS，`[DONE] task=T23E rc=0`。
