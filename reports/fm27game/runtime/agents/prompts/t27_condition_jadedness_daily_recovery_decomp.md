# Track T27-16: FM27 体能恢复（+0x25C）、比赛锐度（+0x258）与长期疲劳（+0x25A, 下限 -500）机器码精准反汇编

你是 FM27 资深逆向工程师。前序 `t27_mentoring_fatigue_sharpness_logic` 已在全部 32,881 名实机球员上 100% 验证了三大精确字段偏移：
- `match_sharpness` = `player + 0x258` (`u16`, 0–10000 标度)
- `jadedness` = `player + 0x25A` (`i16`, **下限 `-500` = `0xFE0C`**, 上限 ~1000)
- `condition` = `player + 0x25C` (`u16`, 0–10000 标度)
- `natural_fitness` = `player + 0x191`, `stamina` = `player + 0x184`, `determination` = `player + 0x192`

本任务目标：**写一个极速 Python 机器码模式扫描脚本扫描 `game_plugin.dll` 的 `.text` 段（mmap，几秒完成）**，直接定位所有同时读写 `+0x258` / `+0x25A` / `+0x25C` 并与 `-500 (0xFE0C / 0xFFFFFE0C)` 或 `10000 (0x2710)` 比较的函数 RVA，**逐行反汇编还原 FM27 每日体能恢复、长期疲劳增减与比赛锐度衰减的真实数学公式**！

## 核心任务清单
1. **`.text` 机器码偏移交叉定位**：
   - 扫描 `game_plugin.dll` `.text` 中引用 `disp32 = 0x258 / 0x25A / 0x25C` 的函数（利用 `.pdata` 归并到函数起始 RVA），筛选同时访问其中 ≥2 个偏移或访问 `+0x191` (Natural Fitness) / 立即数 `-500` / `10000` 的核心更新函数。
2. **逐行反汇编 Top 3 核心算术函数**：
   - **每日体能恢复函数**：还原 Natural Fitness、年龄、训练强度、休息日、医疗设施对每日 `+0x25C` 恢复量的精确系数与公式。
   - **长期疲劳（Jadedness `+0x25A`）增减函数**：还原 `-500` 下限钳位、比赛/训练累加速率、度假/轮休消除速率与高疲劳惩罚阈值。
   - **比赛锐度（Sharpness `+0x258`）增减函数**：还原比赛出场增幅、未出场每日衰减率与上限 10000 钳位。
3. **Python 移植与实机验证**：
   - 编写 `verify_recovery_formulas_live.py`（落盘在 `out/` 目录内），在实机 PID 2436 上核验命中的核心函数入口字节、`.rdata` 浮点常量、以及用实机 1,000 名球员属性跑模拟恢复曲线的合理性检验，输出 `verify_result.json`。

## 安全红线与证据纪律
1. **严禁**附加调试器、下断点、挂起线程、写 `fm.exe` 内存、全进程 dump。实机仅限只读通道（PID 2436 正在运行）。
2. 所有公式、系数、常量、RVA 必须来自真实反汇编指令与实机核验，禁止猜测。

## 必须产出的文件（全部写入 `<fm27game>\tracks\t27_condition_jadedness_daily_recovery_decomp\out\`）
1. `REPORT.md`
2. `recovery_formulas_catalog.json`
3. `verify_recovery_formulas_live.py`
4. `verify_result.json`
5. `DONE.md`

请自主推进，直到全部 5 个交付物落盘且实机验证通过。
