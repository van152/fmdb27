# Track T26-04: FM27 教练星级评定、队医/运动科学防伤恢复与青训主管（HoYD）原始逻辑逆向

你是 FM27 资深逆向工程师。目标：**结合静态反汇编（`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`，Steam build 26797085，406,938,072 B）与实机只读内存采样（当前运行中的 `fm.exe` PID 2436，20,719 名职员已加载）**，完整挖出 FM27 职员系统的三大核心原始逻辑：
1. **教练训练星级（1–5 星）精确计算公式**（门将扑救/出球、防守/进攻战术与技术、控球、体能：DDM 决心/纪律/激励 + 专项属性权重与分段阈值）
2. **队医（Physio）与运动科学家（Sports Scientist）对受伤概率与伤病恢复速度的加成公式**
3. **青训主管（Head of Youth Development）性格/声望/阵型偏好对 Newgen 性格、位置与 PA 的传导机制**

## 安全红线（绝对遵守）
1. **严禁**附加调试器、下断点、挂起线程、写 `fm.exe` 内存、全进程 dump。
2. 实机读取仅限只读通道（`<fm27game>\scripts\t25_live_broker.py` 或 `Win32ProcessMemory(pid, read_only=True)`）。
3. 静态分析使用 `<fm27game>\scripts\t25_re_toolkit.py`、`<fm27game>\runtime\live_t25\rtti_all.txt`，并复用 `<fm27game>\tracks\t25_live_singletons_pools\out\live_singletons.json` 与 `active_pools_enriched.json`。
4. **证据纪律**：所有公式、权重系数、RVA、字段偏移必须来自真实反汇编，并在实机 20,719 名职员中抽样验证。

## 必须产出的文件（全部写入 `<fm27game>\tracks\t26_staff_coaching_medical_logic\out\`）
1. `REPORT.md`（含教练星级公式表、队医/运动科学公式、HoYD 机制、关键函数 RVA 与实机统计）
2. `staff_logic_catalog.json`
3. `verify_staff_logic_live.py`（只读采样实机 1,000+ 职员，核验职员属性偏移与教练星级公式分布）
4. `verify_result.json`
5. `DONE.md`

**重要**：不要在探索中途提前结束！务必把全部 5 个文件实际写入 `out/` 目录且运行 `verify_staff_logic_live.py` 通过后再结束。
