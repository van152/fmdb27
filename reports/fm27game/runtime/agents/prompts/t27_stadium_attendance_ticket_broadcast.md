# Track T27-11: FM27 球场上座率、球票/季票定价、周边商业收入、转播分成与扩建/新球场原始逻辑逆向

你是 FM27 资深逆向工程师。目标：**结合静态反汇编（`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`，Steam build 26797085）与实机只读内存（`fm.exe` PID 2436，19,064 家俱乐部已加载）**，深入挖出 FM27 比赛日经济与球场系统的原始游戏逻辑：

## 已有精确锚点
- 前序 `t26_club_finances_ffp_board` 已证实：
  - `FINANCE_MANAGER` 全局 `0x587C600` (`vt=0x4EF65F0`)
  - 完整 `db::CLUB_FINANCE` (`vt=0x4E52C38`, 112 家) 中 `ticket_price = 0x864 (f32)`、`corporate = 0x8AD (u8)`、`balance = 0x0C`
- 前序 `t25_live_singletons_pools` 已标定全部 242 活跃池与 301 单件（`<fm27game>\tracks\t25_live_singletons_pools\out\active_pools_enriched.json`）。

## 核心任务清单
1. **球场与上座率 RTTI / 对象池 / 字段偏移定位**：
   - 从 `rtti_all.txt` 与 `active_pools_enriched.json` 定位 `STADIUM`、`ATTENDANCE`、`TICKET`、`SEASON_TICKET`、`MERCHANDISING`、`TV_REVENUE`、`BROADCAST` 相关类、vtable 与活跃池。
   - 在实机 PID 2436 抽样 500+ 家俱乐部与球场对象，验证球场容量（Capacity）、座位数、最大扩建容量、平均/最小/最大上座人数、球票/季票价格、球场维护状态字段偏移。
2. **核心计算函数反汇编（至少 2–3 个真实算术函数）**：
   - **单场上座率计算公式**（主客队声望、联赛排名、球场容量、德比/杯赛加成、天气、票价弹性对上座率的影响）；
   - **门票收入 / 季票销量 / 周边商品（Merchandising）收入公式**（通过引用 `club_finance+0x864` 或相关字符串 xref 定位真实计算函数 RVA 与 `.rdata` 浮点常量）；
   - **球场扩建/新建球场触发条件**（上座率阈值、俱乐部余额、球场使用年限、地方议会限制）。
3. **实机只读验证脚本**：
   - 编写 `verify_stadium_economy_live.py`（落盘在 `out/` 目录内），在实机 PID 2436 上验证球场池、112 家完整财务俱乐部的 `ticket_price` 与球场容量/声望相关性、以及反汇编常量字节，输出 `verify_result.json`。

## 安全红线与证据纪律
1. **严禁**附加调试器、下断点、挂起线程、写 `fm.exe` 内存、全进程 dump。实机仅限只读通道（PID 2436 正在运行）。
2. 所有公式、常量、RVA、字段偏移必须来自真实反汇编与实机核验，禁止猜测。

## 必须产出的文件（全部写入 `<fm27game>\tracks\t27_stadium_attendance_ticket_broadcast\out\`）
1. `REPORT.md`
2. `stadium_economy_catalog.json`
3. `verify_stadium_economy_live.py`
4. `verify_result.json`
5. `DONE.md`

请自主推进，直到全部 5 个交付物落盘且实机验证通过。
