# Track T26-03: FM27 AI 主教练排阵、轮换、体能保护、临场换人与转会竞价 AI 逻辑逆向

你是 FM27 资深逆向工程师。目标：**结合静态反汇编（`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`，Steam build 26797085，406,938,072 B）与实机只读内存采样（当前运行中的 `fm.exe` PID 2436）**，挖出 FM27 **AI 主教练**的首发排阵（Squad Selection / Team Picker）、轮换与体能保护、临场换人触发阈值、战术微调以及转会竞价/租借决策的**原始游戏逻辑**。

## 安全红线（绝对遵守）
1. **严禁**附加调试器、下断点、挂起线程、写 `fm.exe` 内存、全进程 dump。
2. 实机读取仅限只读通道（`<fm27game>\scripts\t25_live_broker.py` 或 `Win32ProcessMemory(pid, read_only=True)`）。
3. 静态分析使用 `<fm27game>\scripts\t25_re_toolkit.py`、`<fm27game>\runtime\live_t25\rtti_all.txt`，并直接复用 `<fm27game>\tracks\t25_live_singletons_pools\out\live_singletons.json` 与 `active_pools_enriched.json`（已标定 301 单件与 242 活跃池，修复了 MEMORY_POOL +0x10 偏移）。
4. **证据纪律**：禁止猜测公式，所有 RVA/公式/常量/字段偏移必须有反汇编与实机数据交叉验证。

## 核心任务清单
1. **AI Manager / Squad Selection / Tactics AI RTTI 与单件定位**：
   - 从 `rtti_all.txt` 与 `live_singletons.json` 定位 `TEAM_SELECTION`、`SQUAD_SELECTION`、`AI_MANAGER`、`TACTIC`、`SUBSTITUTION`、`ROTATION`、`NON_PLAYER`、`MANAGER`、`TRANSFER_OFFER` 等类与 vtable。
2. **首发排阵评分函数（Team Picker / Squad Selection）反汇编**：
   - 定位 AI 选首发 11 人时的球员综合评分函数（CA/位置熟练度/体能 Condition/比赛锐度 Match Sharpness/士气/承诺上场时间 Agreed Playing Time 权重与阈值）。
3. **临场换人 & 轮换阈值**：
   - 追踪比赛内 AI 换人触发条件（体能下降阈值、比赛分钟、黄牌/评分过低/比分落后追分策略）的真实函数 RVA 与常量表。
4. **AI 转会目标筛选与报价评估**：
   - 结合 `TRANSFER_MANAGER`（`0x586b520` / `0x586ca40`）追踪 AI 俱乐部按位置补强、预算上限、年龄/CA/声望过滤逻辑。
5. **实机只读验证脚本**：
   - 编写 `verify_ai_manager_live.py`，在实机 `fm.exe` 上抽样验证多家 AI 俱乐部的 `TACTICS` / `SQUAD` / `MANAGER` 内存结构与静态反汇编字段偏移一致，输出 `verify_result.json`。

## 必须产出的文件（全部写入 `<fm27game>\tracks\t26_ai_manager_squad_tactics\out\`）
1. `REPORT.md`
2. `ai_manager_catalog.json`
3. `verify_ai_manager_live.py`
4. `verify_result.json`
5. `DONE.md`

请自主推进，务必将全部 5 个文件落盘且实机验证通过后再结束。
