# Track T27-13: FM27 传帮带（Mentoring）、长期疲劳（Jadedness）、体能恢复与比赛锐度（Sharpness）原始逻辑逆向

你是 FM27 资深逆向工程师。目标：**结合静态反汇编（`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`，Steam build 26797085）与实机只读内存（`fm.exe` PID 2436，32,881 名球员已加载）**，完整挖出 FM27 球员状态恢复与传帮带系统的原始游戏逻辑：

## 核心任务清单
1. **传帮带（Mentoring Groups）原始机制**：
   - 从 `rtti_all.txt` 与 `live_singletons.json` 检索 `MENTOR`、`MENTORING`、`TRAINING_UNIT`、`TUTOR` 相关类、vtable 与活跃池。
   - 反汇编传帮带影响计算函数，还原导师影响力（Team Leader / Highly Influential）、性格（Professionalism / Ambition / Determination / Sportsmanship 等）向年轻球员收敛的速率公式、以及习惯动作（PPM）传承概率。
2. **体能（Condition）、比赛锐度（Match Sharpness）与长期疲劳（Jadedness / Fatigue）每日更新公式**：
   - 确认 `db::PLAYER` 中 Condition、Match Sharpness、Jadedness/Fatigue 的精确内存偏移（参考 `steam-26797085.toml` 与实机采样）。
   - 反汇编每日体能恢复函数（结合 Natural Fitness 自然体质、Stamina 耐力、训练强度、休息日、医疗中心加成）、锐度增长/衰减函数与长期疲劳积累/度假消除阈值。
3. **训练强度（Training Intensity: No Pitch / Half / Normal / Double）与受伤/疲劳联动**：
   - 结合 `TRAINING_MANAGER`（`0x586BEE8`, `vt=0x4E8C678`）追踪训练负荷系数表。
4. **实机只读验证脚本**：
   - 编写 `verify_mentoring_fatigue_live.py`（落盘在 `out/` 目录内），在实机 PID 2436 上抽样 **1,500+ 名球员**核验 Condition / Sharpness / Jadedness 精确偏移、值域分布（如 0–10000 内部标度）、以及反汇编常量与 `MENTORING` 相关池/单件，输出 `verify_result.json`。

## 安全红线与证据纪律
1. **严禁**附加调试器、下断点、挂起线程、写 `fm.exe` 内存、全进程 dump。实机仅限只读通道（PID 2436 正在运行）。
2. 复用 `<fm27game>\tracks\t25_live_singletons_pools\out\live_singletons.json`、`active_pools_enriched.json`、`<fm27game>\runtime\live_t25\rtti_all.txt`、`<fm27game>\scripts\t25_re_toolkit.py`。
3. 所有公式、常量、RVA、字段偏移必须来自真实反汇编指令与实机只读核验，禁止猜测。

## 必须产出的文件（全部写入 `<fm27game>\tracks\t27_mentoring_fatigue_sharpness_logic\out\`）
1. `REPORT.md`
2. `mentoring_fatigue_catalog.json`
3. `verify_mentoring_fatigue_live.py`
4. `verify_result.json`
5. `DONE.md`

请自主推进，直到全部 5 个交付物落盘且实机验证通过。
