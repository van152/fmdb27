# T32 QME Deep Dive 状态

已完成本轮能由现存静态二进制、decoded JSB 与只读 PID 29412 证据支持的深挖：新增 Poisson/normal/MT19937/binned/zero 采样函数链锚点、分布表窗口化 Python sampler、深度报告及统一验证。`verify_result.json`：**18/18 PASS**。

**明确未完成的用户目标**：完整赛事主循环、所有 QME 输入/输出调用链、1:1 全场 Python 引擎、1,000 场实机结果对照和 QME-vs-Full-3D 数值误差表。当前没有可用的实机赛事输出 oracle/固定 seed 接口证据；读取活跃存档快照不等价于运行或验证比赛。`reimpl_qme_simulator.py` 仅实现表行检索与抽样，禁止解释成原生比赛复刻。报告对精确差异和回归指标诚实标为未闭合/N/A。

本状态文件表示本轮可证据支持的工作已收束，**不表示完整逆向目标已达成**。