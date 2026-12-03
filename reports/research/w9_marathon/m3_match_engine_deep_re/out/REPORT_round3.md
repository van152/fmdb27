# M3 第 3 轮：Momentum / OOP scoring

- DLL SHA-256：`f79b0a3413dd0e3f461b0afbc3ff397003f4a26d7525a30717428de6a8b91196`
- Momentum JSB SHA-256：`7a9339626e18a40642252d48b22837081d8c2abcca4bbad84a84e84285d7752a`；OOP proximity：`721a3ac8f45d03c999bfe40b0434be1cfb95974d003d7c58d40d4d5a445f5697`；OOP attributes：`101dce02aef5908e697cf32976f9044a6b447b295322631ba54782a8a885fee9`。

## O4 SQL / 反汇编链
- `momentum_weightings_data` `0x04F25698` → 0x04BCDAC0（1 精确 RIP 引用）
- `oop_pitch_proximity_scores` `0x050D0F78` → 0x03E267F0（1 精确 RIP 引用）
- `oop_attributes_scoring` `0x050D0F93` → 0x03E267F0（1 精确 RIP 引用）

- `momentum_weightings_data` 构造/注册位于 `0x04BCDAC0`，实际 anchor xref 直接到数据表；相关全局槽的 SQL 消费/初始化位于 JSON 所列函数。
- 两个 OOP 表由 `0x03E267F0` 注册；schema 字段涉及 `version_major/minor/release/year`。相关槽读取集中在序列化/字段注册器，不构成评分公式。
- RTTI 候选包含 `MATCH_MOMENTUM_MANAGER@simatch`、`MATCH_OOP_SCORING_PROVIDER@simatchshared`、`PITCH_PROXIMITY_SCORE`、`OOP_ATTRIBUTE`。O4 无已验证 vtable，因此不能只凭类型名把某条函数边当成评分消费者。

## 数据表能直接确认的内容

- Momentum 有 48 个配置格，7 个事件类型：
  - CBE_END_PASS_COMPLETED: 9 格，范围 2..5
  - CBE_END_SHOT_BLOCKED: 6 格，范围 5..30
  - CBE_END_SHOT_GONE_IN: 6 格，范围 10..50
  - CBE_END_SHOT_HIT_WOODWORK: 6 格，范围 5..35
  - CBE_END_SHOT_MISSED_TARGET: 6 格，范围 5..20
  - CBE_END_SHOT_SAVED: 6 格，范围 5..30
  - CBE_TOUCH: 9 格，范围 2..4

- 具体 momentum 每格与事件/zone/third 的映射在 JSON `decoded_tables.momentum.rows`。比如成功射门：FIFTH_SIXTH 各边路 10、中路 15；FINAL_SIXTH 左/右 25、中路 50。Missed/woodwork/saved/blocked 同位权重较低。
- OOP pitch proximity：118 组（default + role-specific），共 2832 个 position couple。字段原样保留为 Min/Max/Position/Side/Role；详见 JSON。
- OOP attributes：39 个 `RolePosition` mask，解码内容未包含逐属性数值权重。

## 可得结论与 held

可以恢复“事件/场地区域配置的 momentum 增量”以及 OOP 的角色网格/位置掩码输入表；但静态证据不足以还原动量的累计、衰减、钳位公式，或 OOP/IP 的运行时聚合评分公式。源表只有每事件增量配置，没有时间常数/上限字段；OOP表的运行时比较语义需追到有类型/虚表或消费指令的数据流。解码的 simatch core 目录未见 IP score table。以上项目均 held，不臆测。
