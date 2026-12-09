# Track T28-09: FM27 随机人模板池（NEWGEN_TEMPLATE 560×296B）与属性生成函数 0x3156E40 + 动态青训/联赛声望逆向

你是 FM27 资深逆向工程师。前序 `t28_newgen_generation_0x31546d0_decomp` 已精准锚定 FM27 新星生成的核心数据与代码入口：
- **`NEWGEN_TEMPLATE`** 活跃对象池：RVA **`0x588CFD0`**（**560 条 × 296 字节**！）
- **`NEWGEN_PARAMETER@db`** 活跃对象池：RVA **`0x588D080`**（8,997 条 × 16 字节）
- **新星逐位置属性生成核心函数**：**`0x3156E40`**（由 `0x31546D0` 对 15 个位置循环调用）

本任务目标：**结合实机只读内存（`fm.exe` PID 2436）全量读取 560 条 `NEWGEN_TEMPLATE`（296B/条）+ 逐行反汇编 `0x3156E40` 与动态青训/联赛声望更新函数**，彻底还原：
1. **`NEWGEN_TEMPLATE`（`0x588CFD0`, 560 × 296B）完整字段布局与 15 位置小牛初始属性分布模板**：
   - 从实机 PID 2436 只读读取全部 560 条 296B 模板（仅 165 KB！极轻量），结合 `xref-data 0x588cfd0` 解码每条模板的字段偏移（位置、属性均值/方差/区间、身高/体重/脚偏好或模板类型），输出可读统计！
2. **逐行反汇编 `0x3156E40`（属性生成核心）**：
   - 还原随机人 PA/CA 与初始 54 项属性如何从模板 + 随机数生成器 + 国家青训评级生成，提取所有 `.rdata` 浮点常量与钳位规则。
3. **动态青训评级（Dynamic Youth Rating）与动态联赛/俱乐部声望年度更新**：
   - 从 `rtti_all.txt` 与字符串检索 `DYNAMIC_YOUTH_RATING`、`YOUTH_RATING`、`LEAGUE_REPUTATION`、`COMP_REPUTATION`、`NATION_CLUB_COEFFICIENTS` 相关函数，定位至少 1–2 个年度声望/青训评级更新函数 RVA 并提取常量。
4. **实机只读验证脚本**：
   - 编写 `verify_newgen_template_live.py`（落盘在 `out/` 目录内），在实机 PID 2436 上只读核验 `NEWGEN_TEMPLATE` 560 条、`NEWGEN_PARAMETER` 8,997 条、`0x3156E40` 入口/常量字节，输出 `verify_result.json`。

## 安全红线与证据纪律
1. **严禁**附加调试器、下断点、挂起线程、写 `fm.exe` 内存、全进程 dump，**严禁**全 `.text` 反汇编以防爆内存（只用 `t25_re_toolkit.py` 定点反汇编目标函数！）。实机仅限只读通道（PID 2436 正在运行）。
2. 所有模板字段、公式、常量、RVA 必须来自真实反汇编指令与实机核验，禁止编造。

## 必须产出的文件（全部写入 `<fm27game>\tracks\t28_newgen_template_560_and_dynamic_rep\out\`）
1. `REPORT.md`
2. `newgen_template_catalog.json`
3. `verify_newgen_template_live.py`
4. `verify_result.json`
5. `DONE.md`

请自主推进，直到全部 5 个交付物落盘且实机验证通过。
