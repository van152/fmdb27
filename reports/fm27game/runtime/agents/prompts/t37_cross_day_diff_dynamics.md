# T37-14: 跨天推进动态差分验证(只读)

## 目标
用 live_broker 只读采样：玩家日期推进前后（用户游戏正在 2027 年 d312 附近）全库球员 CA/PA/士气/状态/体力/伤病/合同字段，推导每日更新规则（训练增长、体力恢复、士气衰减、伤病倒计时），要求在不同日期点多次采样（watch 模式长期监测，持续 >= 30 分钟，每个采样点落盘），对照已有 reimpl 做验证。严禁操作游戏界面，严禁写内存。

## 环境与深水区长任务铁律（严禁几分钟浅层收尾！）
- 项目根目录：`<fm27game>`；总报告：`reports\T25_T36_FM27_COMPLETE_ORIGINAL_LOGIC_MASTER_REPORT.md`，统一审计：`reports\T25_T36_UNIFIED_REGRESSION_AUDIT.json`；先读相关前序轨道的 `tracks\<name>\out\REPORT.md` 取得已知 RVA/结构，**不要重复已做过的**，而是在其基础上补完缺口。
- 目标模块：`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`（build 26797085）、`GameAssembly.dll`、`simatch.fmf`。
- 实机只读通道：`scripts\t25_live_broker.py`（子命令 snapshot/read-rva/read-va/probe-vtable/watch；自动发现 fm.exe；**严禁调试器/断点/写内存/全进程dump，严禁覆盖用户存档**）。
- 静态分析：`scripts\t25_re_toolkit.py`（定点 pdata/disasm/vtable）。**严禁对406MB DLL做纯Python逐字节循环，必须 mmap + bytes.find 锚点优先**。
- 范围：只做**纯游戏原始逻辑**（不做数据层文件格式、不做应用层UI）。
- 硬性深度标准：
  1. 追穿调用链（callee depth >= 3–5），提取跳转表、`.rdata` 常数/浮点表、阈值、分支，每条公式标注精确 RVA 与反汇编证据。
  2. 写出可执行的 1:1 Python 还原 `out/reimpl_*.py`；**必须在实机只读数据上做 >=5000 样本（或全部可用样本）回测，给出误差指标（MAE/最大误差/命中率）**，对离群点迭代修正。
  3. 禁止编造：公式没闭环就在报告里明确写“未闭环”及缺口，`verify_result.json` 中如实 `all_pass=false`。严禁用“示意性公式”冒充还原，示意性内容必须标注 ILLUSTRATIVE。
  4. 所有交付物只写入绝对路径 `<fm27game>\tracks\t37_cross_day_diff_dynamics\out\`（不得写到根 `out\`）：`REPORT.md`、`reimpl_*.py`、`verify_*.py`、`verify_result.json`(含 all_pass/checks/summary/metrics) 、`DONE.md`。
  5. 工作中尽早落盘（每个阶段性发现立即写文件），不要把全部内容留到最后。
