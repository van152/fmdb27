# DONE · T23G

- 目标：活进程 `fm.exe`（PID 35448）独立复现，交叉验证，不读 anchors、不读 t23a–t23f。
- 只读：未 attach、未 WriteProcessMemory。
- 模块：fm.exe `0x7ff614f00000` / game_plugin `0x7ffe17200000`(399.2MB) / GameAssembly `0x7ffe38fb0000`(62.3MB)。
- RVA 0x035E12C0 → `0x7ffe1a7e12c0`：`48 89 54 24 10 55 41 57 41 56 41 55 41 54 56 57`，首字节 0x48，是代码。
- 属性池：镜像内枚举表，池心 `0x7ffe1c02eece`，窗口 69721B，193 个名字，含全部 5 属性名。
- 球员：Haaland/Mbapp/Bellingham 首串 `0x82304f7310`/`0x82290bfe30`/`0x82308b52b0`，均有命中；find_pointers=0（相对偏移引用），run_len=0。
- 产物：`scripts/t23g_independent.py`、`out/independent_findings.json`、`out/REPORT.md`。
- `--selftest` 现场重推导全断言通过，rc=0。
- 与coordinator锚点一致（纯现场推导）。
- [DONE] task=T23G rc=0