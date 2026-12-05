# T37-14 跨天推进动态差分验证（只读）

> Public research snapshot: local paths and process identifiers were removed. This report reflects the source workspace record and was not independently rerun for this repository.

## 状态：未完成（fail-closed）

本次没有取得可用的 FM27 实机样本，不能宣称完成 watch、每日差分、公式闭环或回测。按要求未操作游戏界面、未写内存、未使用调试器/断点，也未触碰存档。

### 本次实机尝试

- 执行：`python scripts/t25_live_broker.py snapshot --out tracks/t37_cross_day_diff_dynamics/out/T0 --players 40000 --clubs 20000`
- 结果：broker 未能定位 `game_plugin.dll`，因此没有连接/采样目标内存。
- `watch` 依赖相同的 broker 连接；目标进程不可用，因此不启动 30 分钟空转监控，也不把无效采样计入时长。
- 当前 `T0/` 不存在，`verify_result.json` 如实记录 live_samples=0、watch_minutes_completed=0、`all_pass=false`。

## 前序证据（仅供上下文，不是本轨新采样）

1. `tracks/t27_condition_jadedness_daily_recovery_decomp/out/REPORT.md` 与 `recovery_formulas_catalog.json`：build 26797085 主日更函数 RVA `0x38667C0..0x386A35A`，球员字段候选/已验证偏移包括 sharpness `+0x258`、jadedness `+0x25A`、condition `+0x25C`、CA `+0x264`、morale `+0x26C`；静态证据包含 jadedness clamp `[-500,1000]`、部分 offseason 更新、natural-fitness 整数项、condition/sharpness 钳位及常量。
2. 同一前序报告明确指出训练/恢复多个分支归属和完整系数链未完成。该证据不闭合 CA/PA 跨日变化、士气每日衰减、伤病倒计时或合同变更。
3. `tracks/t27_daily_tick_calendar_event_loop/out/REPORT.md`：日期全局 RVA `0x58268E0`，事件管理器 RVA `0x586B738`。日报只根据先前静态/历史读取引用，并非本次当前日期验证。
4. `tracks/t33_multi_day_training_mentoring_transfer_diff/out/REPORT.md`：其 d305 与 d312 全库端点来自非受控时间线，无法证明存档连续或因果；该报告已标明 499/500 匹配、非每日速率，且缺少伤病剩余天数/CA 增量等。本轨不重复把这些端点当作本轨观测或回测。
5. `tracks/t35_deep_training_progression_full_reimpl/out/REPORT.md`：明确成长引擎仍非完整 1:1，XP 年龄权重、训练乘数和 CA 预算重分配未闭环。

## 实现与可验证范围

`reimpl_daily_dynamics.py` 只提供前序静态报告支持的窄范围算术 primitive：

- jadedness clamp `[-500,1000]`；
- offseason 分支形式 `(monthly_target-current)*min(rate,4)/4` 与 clamp（表选择/业务路由由调用者提供，带符号除法仍须与原始 listing 逐指令核对）；
- natural-fitness 局部整数表达式 `(nf*26215+52430)>>17`；
- sharpness 局部因子 `clamp(accumulated/20000,0.75,1.0)`；
- 部分 condition 恢复乘数/常量及上限。

模块故意不实现完整 `daily_update`，并明确抛出 `NotImplementedError`。没有把未确认的士气、伤病、CA/PA、合同公式伪装成还原。`verify_daily_dynamics.py` 的 7 项都是离线算术/边界性质检查，不是实机回测；通过不代表公式吻合游戏。

## 未完成项与缺口

- 无当前目标进程连接，故未在多个日期点进行 watch，也无每采样点落盘。
- 未取得配对全库球员记录，无法核算 CA/PA、morale、condition、injury countdown、合同的日变化。
- 静态日更函数未完成调用深度 3–5 的每日 dispatch 全链追踪；全量分支、浮点/跳转表和上述目标字段消费点并未在本轨核验。
- live 回测样本数 0（目标至少 5,000 或全部有效样本），MAE/最大误差/命中率均不可计算。
- 用户游戏是否仍处于 2027-d312，本次未能只读验证。

## 后续恢复条件

在目标 `fm.exe` 与对应 `game_plugin.dll` 可由 broker 正确发现时，先只读双读日期并核实 build identity；每个采样目录单独落盘，至少持续 30 分钟并在日期变化时获取完整球员记录及关联伤病/合同对象；以稳定 UID、对象/vtable 和 shift 约束匹配，先审计存档连续性与样本缺失，再计算逐字段差分。静态反汇编和回测应分别报告，不将端点相关性当成公式因果。
