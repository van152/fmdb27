# Track T26-06: FM27 更衣室层级、社交圈、球员承诺违约、团队凝聚力与主帅支持度原始逻辑逆向

你是 FM27 资深逆向工程师。目标：**结合静态反汇编（`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`，Steam build 26797085，406,938,072 B）与实机只读内存采样（当前运行中的 `fm.exe` PID 2436）**，完整挖出 FM27 更衣室动力学（Dynamics）系统的原始游戏逻辑：
1. **更衣室层级（Hierarchy: Team Leaders / Highly Influential / Influential / Other Players）**与 **社交圈（Social Groups: Core / Secondary / Other）**：RTTI 类、vtable、活跃对象池、结构体字段与影响力打分公式。
2. **球员承诺（Promises）与违约惩罚机制**：承诺类型枚举、承诺进度跟踪、到期评估、违约后士气/主帅支持度/请求转会触发逻辑（函数 RVA 与常量）。
3. **团队凝聚力（Team Cohesion）、更衣室氛围（Club Atmosphere）与主帅支持度（Managerial Support）**：核心计算公式、区间范围、每日/赛后更新函数 RVA。
4. **球员不满（Happiness / Unhappiness / Playing Time Pathway）**：出场时间期望（Star Player / Important / Regular Starter / Squad Player / Impact Sub 等）与实际出场率不满触发阈值。

## 安全红线与基线资产
1. **严禁**附加调试器、下断点、挂起线程、写 `fm.exe` 内存、全进程 dump。实机仅限只读通道（`t25_live_broker.py` 或 `Win32ProcessMemory(pid, read_only=True)`）。
2. 直接复用已产出的高质量地图：
   - `<fm27game>\tracks\t25_live_singletons_pools\out\live_singletons.json`（301 单件）与 `active_pools_enriched.json`（242 活跃池，已修正 MEMORY_POOL +0x10 偏移）
   - `<fm27game>\runtime\live_t25\rtti_all.txt`
   - `<fm27game>\scripts\t25_re_toolkit.py`
   - 参考前序同风格报告：`<fm27game>\tracks\t26_club_finances_ffp_board\out\DONE.md`、`<fm27game>\tracks\t26_scouting_stars_reputation\out\DONE.md`
3. **证据纪律**：所有公式、常量、RVA、字段偏移必须有真实反汇编与实机验证证据，未确认项诚实写入“未解边界”。

## 必须产出的文件（全部写入 `<fm27game>\tracks\t26_promises_dynamics_hierarchy\out\`）
1. `REPORT.md`
2. `dynamics_promises_catalog.json`
3. `verify_dynamics_live.py`
4. `verify_result.json`
5. `DONE.md`

请自主推进，直到全部 5 个交付物落盘且实机只读验证通过。
