# M3 第 4 轮：比赛模拟主循环与关键子系统

- DLL SHA-256：`f79b0a3413dd0e3f461b0afbc3ff397003f4a26d7525a30717428de6a8b91196`；数据来源：O4 `strings`/`refs`/`functions`/`calls`/`rtti_names`。

## 请求函数与引用路径
- `simatch::MATCH_MANAGER::load_tactics` RVA `0x04F289C5` → 0x00095100
- `simatch::unpack_tactical_changes` RVA `0x04FECA80` → 0x04BABCC0
- `simatch::MATCH::setup_match_data` RVA `0x04F375B0` → 0x04B99A90
- `simatch::MATCH::play` RVA `0x04F37646` → 0x04764AC0
- `simatch::MATCH::check_for_basic_time_slice_skipping` RVA `0x04F376AF` → 0x04768D70
- `simatch::MATCH::add_goal_to_stats` RVA `0x04F3773A` → 0x001830D0
- `simatch::MATCH_BALL::iterate_one_slice` RVA `0x051A86CB` → 0x047606D0
- `simatch::MATCH_BALL::assess_area_status` RVA `0x051A84B1` → 0x0477BAA0
- `simatch::MATCH_BALL::set_on_new_trajectory` RVA `0x051A8671` → 0x0003B8C0
- `@simatch::MATCH_PLAYER::setup_basic_tactical_positions` RVA `0x051A4897` → (无 refs)
- `simatch::MATCH_MANAGER::select_eleven_players_ip` RVA `0x04F28710` → 0x000FA770

## 主循环结构（静态 direct-call 证据）

- `MATCH::play` → `0x004765030` 更新/切片调度路径 → `MATCH::check_for_basic_time_slice_skipping` (`0x004768D70`)；其中球体推进路径包含 `0x0047606D0`，`MATCH_BALL::iterate_one_slice` 字符串 xref 位于该函数。`MATCH::play` 同时对已 setup 状态作检查，并调用若干 match/event/update helper。
- `MATCH::setup_match_data` (`0x04B99A90`) 建立 match data；`MATCH::add_goal_to_stats` (`0x001830D0`) 更新进球统计。各函数反汇编、caller/callee 边与 2 层 play 调用图在 JSON。
- 主循环结构与边来自静态指令扫描；间接调用/虚调用没有完整解析，不等同完整模拟状态机。

## 战术、射门、体能与伤病

- `MATCH_MANAGER::load_tactics` 精确字符串引用到 `0x00095100`，caller 包括 `0x00093C90` 和 `0x044E6FD0`；`simatch::unpack_tactical_changes` 引用到 `0x04BABCC0`，多个 caller 的上游边与失败日志均列在 JSON。
- 射门数据字段 `shot_data`、`shot_types_used` 引用到 `0x0429B960`；`was_shot_a_goal` 引用到 `0x042B77D0`。`CBE_END_SHOT_*` 事件名由 `0x04BCDAC0` 表字段注册函数引用。它们支持射门事件/数据传递的结构描述，但不证明射门判定或 xG 算法。
- RTTI 有 `MATCH_PLAYER`、`MATCH_DOCTOR`、`MATCH_PHYSIO`、`INJURE_PLAYER` 与 `MATCH_INJURY_INPUT` 等类型候选；`fatigue`/`Conditioning` 文字引用不在已锚定的比赛主循环链上。本轮没有从 O4 恢复可确认的体能衰减或伤病判定函数，故不把训练/新闻字符串误作引擎函数。
- `load_tactics`、`unpack_tactical_changes`、main loop、shot/fatigue/injury 候选的完整 SQL xrefs 和函数反汇编参见 `m3_match_core_round4.json`。

## 证据边界

O4 的函数名字符串/引用用于定位线索；函数区间来自 Exception Directory，直接 call 图不覆盖虚调用，RIP 扫描也可能遗漏非 RIP 数据访问。本报告给出能由当前静态图谱支持的模拟结构，不宣称完全恢复主循环或健康/射门判定算法。
