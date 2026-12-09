# T36-08 — 动态声望、商业收入与上座率：证据审计与可复用参考实现

## 结论与边界

本次交付**没有还原目标所要求的 1:1 动态声望、上座率、球迷增长或球衣/赞助收入引擎**。已存在的 T26/T27/T28 证据只确认字段、对象池、少数相关函数和历史快照；并未定位目标公式的更新入口、完整调用链或权重表。为避免把猜测伪装成逆向结果，`reimpl_reputation_commercial_economy.py` 对未知公式 fail-closed（抛出 `NotImplementedError`），只实现已有证据支持的有限辅助逻辑。故本轨道是**有边界的阶段性成果，不代表用户提示中的深水区目标全部完成**。

## 可确认事实（build 26797085）

| 项 | 现有证据 | 可得结论 |
|---|---|---|
| 俱乐部声望 | `team+0xA8`，u16；T26 600 家抽样值在 [0,10000] | 字段和观测范围确认；更新增量、上限阻力、衰减及赛果权重未确认 |
| 联赛声望 | `league_reputation` 字符串 RVA `0x4DFAC7F`，xrefs 到属性分发器 `0xC27D50` | 这是字段序列化/属性分发锚点，不等同于年度更新公式；更新入口未定位 |
| 青训评级关联 | `youth_rating` RVA `0x4E4E1C8` → 分发器 `0x13F3240`；NEWGEN 核心读取国家对象日期字段 | 年度声望/青训更新路径没有闭合 |
| 球场 | `STADIUM` 池 RVA `0x587B760`、slot 192B；历史 live used=18,396；容量/座席/使用量/扩建字段分别 `+0x7C/+0x80/+0x84/+0x8C` | 对象结构与规模确认，不包含比赛上座人数公式 |
| 门票价格 | 完整 `CLUB_FINANCE` 的 `+0x864` f32；历史样本范围约 £1–£62.71 | 价格字段确认；弹性/需求曲线未确认 |
| 球迷相关字段 | `CLUB_INFO+0xC0` 季票数、`+0xF8` social media、`+0x106` 支持者 mix、`+0x114` 支持者 traits | 输入字段候选已知；其更新和公式未确认 |
| 商业类别 | FFP 字符串 `season_tickets` / `tv_revenue` / `merchandising` @ `0x4EF5C9A/0x4EF5CA9/0x4EF5CB4` | 只证明会计分类存在，不能推导金额生成方式或球衣销量 |
| 赞助结算 | `CLUB_FINANCE::settlement` `0x143CAA0` | 报告记录 `seasons=clamp(1+(days>=331),1,30)`、`per_season=total/seasons`；是已有赞助总额的分期，不是赞助估值或合同定价 |
| 球场管理例程 | `GAME_STADIUM_MANAGER` vfunc[4] `0x3808230`，大小 `0x8B5` | 反汇编含常量 1.25、1.05、20、0.25、0.5，并出现 `callback_value*1.25 > capacity` 的比较分支；上下文是球场管理逻辑，不能据此当成上座率公式。该分支有 native float 转换/舍入，Python helper 仅表达比较，不保证边界位级一致 |

## 关键未解决项

- 未找到单场 attendance 计算入口与其完整 callee/caller 链；没有证据支持对手声望、天气、票价弹性、赛果、德比的任何具体乘数或阈值。
- 未定位 fanbase 的季/日增长机制，以及俱乐部/联赛声望的季末反馈、欧战权重、衰减或 Build-a-Nation 收敛瓶颈。因而无法给出“小国联赛带飞”的精确数学瓶颈。
- 未找到商业赞助估值、巡回赛收入、球星→球衣销量的原生实现与 `.rdata` 表。
- T27 球场报告本身把单场上座率、门票乘法及周边/转播生成列为未解边界；本次没有新证据闭合这些缺口。

## Python 实现范围

`reimpl_reputation_commercial_economy.py` 提供：
- stadium / ticket / club-info 观测字段的结构合理性检查；
- T27 已记录的赞助分期公式；
- `0x3808230` 局部分支条件的可执行近似 helper（有 native float 边界差异警告）；
- 未知 reputation、fanbase、attendance、merchandise、sponsorship pricing 入口均显式拒绝计算。

这不是完整游戏引擎还原，亦不应被用于预测比赛上座率或收益。

## 验证及来源

`verify_reputation_commercial_economy.py` 已执行，`verify_result.json` 的 `all_pass=true` 表示离线证据审计与 helper 自测通过。它**没有进行新的实时进程读取**：验证采用 T27 的历史结果 `tracks/t27_stadium_attendance_ticket_broadcast/out/verify_result.json`（2026-12-04 03:39:15，PID 2436），其中实际遍历 19,064 家俱乐部、记录球场池 used=18,396、8 条 club 记录不可读，原验证 100% 检查项通过。日期、PID 和不可读数均保留，不把历史快照称为当前实机验证。

轨道结构化目录见 `evidence_catalog.json`；可执行引擎见 `reimpl_reputation_commercial_economy.py`；验证脚本与结果见 `verify_reputation_commercial_economy.py`、`verify_result.json`。
