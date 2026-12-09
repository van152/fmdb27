# Track T29-03: FM27 裁判判罚尺度、红黄牌概率、VAR/点球判定与累计停赛（Ban）原始逻辑逆向

你是 FM27 资深逆向工程师。目标：**结合静态反汇编（`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`，Steam build 26797085）与实机只读内存（`fm.exe` PID 2436）**，完整挖出 FM27 裁判与纪律处罚系统的原始游戏逻辑：

## 核心任务清单
1. **裁判（`REFEREE`）对象池、结构体字段与判罚尺度属性**：
   - 从 `rtti_all.txt` 与 `active_pools_enriched.json` 定位 `REFEREE`、`OFFICIAL`、`DISCIPLINE`、`BAN`、`SUSPENSION`、`VAR`、`FOUL`、`PENALTY_AWARD` 相关类、vtable 与活跃对象池。
   - 在实机 PID 2436 采样 500+ 名裁判（或官方对象），验证裁判的 Strictness / Yellow Card / Red Card / Letting Game Flow / CA / PA / Reputation 等字段偏移与值域分布。
2. **犯规/红黄牌/VAR 判定核心函数反汇编**：
   - 定位比赛引擎内犯规判罚、黄牌/直红概率计算（结合裁判尺度 + 球员 `Dirtiness` `0x188` / `Aggression` / `Tackling`）或 VAR 复核改判触发逻辑的函数 RVA 与常量。
3. **累计黄牌/红牌停赛（Ban / Suspension）引擎**：
   - 结合前序 `t25_all_editor_handlers` 已证实的 `PLAYER_REMOVE_ALL_BANS`（`player+0x10` u16 候选）与 `GAME_RULE_GROUP_MANAGER`（`0x586B6B0`），定位停赛记录池与停赛场次/累计黄牌阈值规则函数。
4. **实机只读验证脚本**：
   - 编写 `verify_referee_discipline_live.py`（落盘在 `out/` 目录内），在实机 PID 2436 上只读核验裁判池/停赛池、字段偏移、反汇编常量与代码字节一致性，输出 `verify_result.json`。

## 安全红线与证据纪律
1. **严禁**附加调试器、下断点、挂起线程、写 `fm.exe` 内存、全进程 dump，**严禁**全 `.text` 反汇编以防爆内存（只用 `t25_re_toolkit.py` 定点反汇编目标函数！）。实机仅限只读通道（PID 2436 正在运行）。
2. 所有公式、常量、RVA、字段偏移必须来自真实反汇编指令与实机核验，禁止编造。

## 必须产出的文件（全部写入 `<fm27game>\tracks\t29_referee_foul_card_var_engine\out\`）
1. `REPORT.md`
2. `referee_discipline_catalog.json`
3. `verify_referee_discipline_live.py`
4. `verify_result.json`
5. `DONE.md`

请自主推进，直到全部 5 个交付物落盘且实机验证通过。
