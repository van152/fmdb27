# T36 — 外租与非激活联赛球员成长：证据报告

## 结论
目前**未能从现有证据恢复**激活/仅查看/未加载联赛的外租球员出场分钟、评分、Match XP 或 XP→CA/属性换算公式。因此本交付不声称是 1:1 游戏还原，也不提供伪精确的设施/联赛声望临界点。`reimpl_loan_development_engine.py` 是显式标记为 illustrative 的敏感度计算器，不是 FM27 模拟器。

## 已执行的定点发现
- 目标构建 `26797085` 的 `rtti_all.txt` 有 `PERSON_PROGRESSION_MANAGER`、`MATCH_PLAYER_RATINGS_MANAGER@simatch`、`PLAYER_STATS_MANAGER`、`MATCH_PLAYER_STATS@simatchshared` 和 `LOAN_CONTRACT@db` 类型名。RTTI 只证明类型名存在，不提供函数 RVA 或算法。
- 对 `NON_PLAYABLE` 与 `QUICK_SIM` 精确语义标签没有发现直接 RTTI 命中；不能据此断言不存在非激活联赛模拟实现。
- 既有报告 `tracks/t27_training_0x1450290_growth_decomp/out/REPORT.md` 涉及训练成长核心（`0x01450290`），但该证据不等于比赛 XP 或外租成长链。
- `tracks/t27_loan_transfer_offer_ai_engine/out/REPORT.md` 是转会/外租报价 AI，不足以证明外租比赛分钟或成长算法。

## 公式与精度边界
当前没有可引用的 T36 专属函数 RVA、调用链、跳转表、常量表、匹配快照或实机差分，因此无从报告分钟分配、场均评分、Match XP→CA 的原生公式。声望、设施、分钟三者的权重和阈值也未知。不得把示例参数当作游戏事实。

## 文件
- `loan_development_catalog.json`：发现结果与证据边界。
- `reimpl_loan_development_engine.py`：用户可调参数的情景计算器，输出明确标记 `illustrative_not_game_formula`。
- `verify_loan_dev_live.py`：离线接口/边界检查；不连接游戏进程。
- `verify_result.json`：执行结果。

## 要完成原始逻辑还需
取得与上述类型相关的定点 vtable/RVA 映射和调用者；沿比赛调度→球员统计/评分→progression manager 的至少三层调用链解码；并对已加载存档跨赛/跨日只读快照差分。当前环境中未获得上述链路证据，故停止在可验证边界。
