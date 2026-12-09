# Track T28-04: FM27 卫星俱乐部（Affiliate Clubs）、梯队（U21/U18/B队）晋升与转会窗截止日（Deadline Day）原始逻辑逆向

你是 FM27 资深逆向工程师。目标：**结合静态反汇编（`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`，Steam build 26797085）与实机只读内存（`fm.exe` PID 2436，19,064 家俱乐部 / 44,897 支球队已加载）**，深入挖出 FM27 俱乐部生态与转会窗系统的原始游戏逻辑：

## 已有精确锚点
- `CLUB` 池 `0x587A448`（23,042 条，`vt=0x4E3C1C8`）、`TEAM` 池 `0x587B5E8`（44,897 条）、`TRANSFER_MANAGER` `0x586B520`/`0x586CA40`、`GAME_RULE_GROUP_MANAGER` `0x586B6B0`

## 核心任务清单
1. **卫星/合作俱乐部（Affiliate / Feeder / Senior Club）结构体与分成/外租规则**：
   - 从 `rtti_all.txt` 与 `active_pools_enriched.json` 定位 `AFFILIAT`、`FEEDER`、`PARTNERSHIP`、`CLUB_LINK` 相关类、vtable 与活跃对象池。
   - 反汇编合作类型枚举（如 Loan Link / Work Permit Link / Merchandising Link / First Option / Youth Intake Link）与年费计算逻辑，并在实机 19,064 家俱乐部中统计现有合作关系数量与类型分布。
2. **梯队（B-Team / II / U23 / U21 / U19 / U18）与青训合同自动续约/晋升规则**：
   - 解析 `db::CLUB` → `teams` 向量（`club+0x18`）中各级别球队的 `team_type` 枚举分布，反汇编梯队年龄上限检查与 AI 提拔年轻球员进一线队的触发函数 RVA。
3. **转会窗与截止日（Transfer Window / Deadline Day）状态机**：
   - 定位 `TRANSFER_WINDOW`、`DEADLINE_DAY` 相关 RTTI/函数，反汇编截止日倒计时、AI 压哨恐慌溢价/降价系数（Panic Buy / Panic Sell）或租借窗开关检查函数。
4. **实机只读验证脚本**：
   - 编写 `verify_affiliate_squads_live.py`（落盘在 `out/` 目录内），在实机 PID 2436 上只读核验合作俱乐部池/字段、`TEAM` 池 44,897 支球队的类型分布、以及相关单件与反汇编常量，输出 `verify_result.json`。

## 安全红线与证据纪律
1. **严禁**附加调试器、下断点、挂起线程、写 `fm.exe` 内存、全进程 dump。实机仅限只读通道（PID 2436 正在运行）。
2. 所有公式、枚举、常量、RVA、字段偏移必须来自真实反汇编指令与实机核验，禁止编造。

## 必须产出的文件（全部写入 `<fm27game>\tracks\t28_affiliate_clubs_youth_squads_windows\out\`）
1. `REPORT.md`
2. `affiliate_squads_catalog.json`
3. `verify_affiliate_squads_live.py`
4. `verify_result.json`
5. `DONE.md`

请自主推进，直到全部 5 个交付物落盘且实机验证通过。
