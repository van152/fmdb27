# Track T28-08 — 交付完成标记

**目标**：FM27 UEFA 俱乐部/国家系数 (0x587F9C0) 与劳工证豁免/积分规则 (0x58850C0) 定点反汇编 + 实机只读验证  
**状态**：全部 5 个交付物已落盘，实机 PID 2436 只读验证通过（7/7 检查 pass）

## 交付物（`tracks/t28_uefa_coeff_work_permit_0x587f9c0_decomp/out/`）

| 文件 | 状态 | 说明 |
|---|---|---|
| `REPORT.md` | ✅ | 定点反汇编报告：池控制块、UEFA 槽字段 (+0x3C/+0x40 定点系数 ×1000)、WP 池初始化、未确认项清单 |
| `uefa_wp_catalog.json` | ✅ | 机读型锚点/池/偏移/RVA/函数/证据文件目录 |
| `verify_uefa_wp_live.py` | ✅ | 实机只读验证脚本 (OpenProcess VM_READ，无调试器/写/dump) |
| `verify_result.json` | ✅ | 7/7 检查通过；UEFA Top 15 已输出；WP 控制块全 0（本存档未初始化） |
| `DONE.md` | ✅ | 本文件 |

## 核心确认结论（来自真实反汇编 + 实机只读核验）

- `UEFA_TEAM_COEFFICIENT` 池 RVA `0x587F9C0`，slot 76 (0x4C)；分配站点 `0x11709C9` (`lea rcx,[0x587F9C0]; edx=0x4C; call 0x1229E0`)。
- 控制块：`+0x00` u64 chunk_base (实机 `0xB137EAA990`)，`+0x38` u32 slot_size=76，`+0x34` used=1297，`+0x3C` capacity=1297。
- 槽字段：`+0x3C` / `+0x40` 写入定点系数（`(float)*1000.0f`，常量 `0x447A0000` @ `0x4C91078`），`+0x48` u16，`+0x28` u32，`+0x00` tag。
- 定点常量 `f32=1000.0` 实机与磁盘逐字节一致。
- `WORK_PERMIT_EXEMPTION_INFO` 池 RVA `0x58850C0`，slot 32，初始化函数 `0x1D7CB40`；本存档控制块全 0（未初始化，无样本）。

## 未确认（按证据纪律，不编造）

胜/平/晋级加分常量、20% 国家系数保底常量、5 年滚动数组精确偏移、WP 32 字节完整字段与 GBE/ESC 阈值、1095 天 (0x447)/1825 天 (0x721) 归化判定函数 RVA。

## 安全红线

未附加调试器、未下断点、未挂起线程、未写 fm.exe 内存、未全进程 dump、未全 .text 反汇编。全部结论来自定点反汇编与实机只读采样。
