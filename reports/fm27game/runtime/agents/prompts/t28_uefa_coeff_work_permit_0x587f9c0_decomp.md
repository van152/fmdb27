# Track T28-08: FM27 UEFA 俱乐部/国家系数（0x587F9C0）与劳工证豁免/积分规则（0x58850C0）定点反汇编

你是 FM27 资深逆向工程师。前序 `t27_work_permit_naturalization_coefficients` 已经实机精准锚定了两个关键活跃对象池：
1. **`UEFA_TEAM_COEFFICIENT`** 池：`0x587F9C0`（slot = `76 B`）
2. **`WORK_PERMIT_EXEMPTION_INFO`** 池：`0x58850C0`
3. 另有 `NATION` 池 `0x587A8C8`（slot 512B）、`NATIONAL_TEAM` 池 `0x587B640`（slot 264B）

本任务目标：**用 `t25_re_toolkit.py xref-data` 定点突破 `0x587F9C0` 与 `0x58850C0`（严禁全 `.text` 反汇编！）**，结合实机 `fm.exe`（PID 2436）只读采样，完整解码：
1. **`UEFA_TEAM_COEFFICIENT`（`0x587F9C0`, 76 B/槽）完整字段布局与欧战积分加分公式**：
   - 反汇编 `xref-data 0x587f9c0` 命中的读写函数，解码 76 字节中 5 年滚动赛季积分数组、俱乐部指针/ID、总系数与本季加分字段，还原胜/平/晋级加分与 20% 国家系数保底常量。
2. **`WORK_PERMIT_EXEMPTION_INFO`（`0x58850C0`）完整字段布局与劳工证判定逻辑**：
   - 反汇编 `xref-data 0x58850c0` 命中的函数，解码劳工证豁免/GBE/ESC 判定字段与阈值常量。
3. **青训 1095 天（3 年）归化/本土资格判定函数**：
   - 结合前序 `DAYS_AT_CLUB_OR_NATION`（`0x588F600`，`days` 在 `+0x08` u16）追踪读取 `+0x08` 并与 `1095 (0x447)` / `1825 (0x721)` 等年限常量比较的真实函数 RVA。
4. **实机只读验证脚本**：
   - 编写 `verify_uefa_wp_live.py`（落盘在 `out/` 目录内），在实机 PID 2436 上只读采样 `UEFA_TEAM_COEFFICIENT` 池前 200 条记录（输出 5 年滚动系数 Top 15 俱乐部！）与 `WORK_PERMIT_EXEMPTION_INFO` 池样本及反汇编常量，输出 `verify_result.json`。

## 安全红线与证据纪律
1. **严禁**附加调试器、下断点、挂起线程、写 `fm.exe` 内存、全进程 dump，**严禁**全 `.text` 反汇编以防爆内存。实机仅限只读通道（PID 2436 正在运行）。
2. 所有公式、常量、RVA、字段偏移必须来自真实反汇编指令与实机核验，禁止编造。

## 必须产出的文件（全部写入 `<fm27game>\tracks\t28_uefa_coeff_work_permit_0x587f9c0_decomp\out\`）
1. `REPORT.md`
2. `uefa_wp_catalog.json`
3. `verify_uefa_wp_live.py`
4. `verify_result.json`
5. `DONE.md`

请自主推进，直到全部 5 个交付物落盘且实机验证通过。
