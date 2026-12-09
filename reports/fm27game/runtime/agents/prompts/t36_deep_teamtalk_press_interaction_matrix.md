# T36-05: 赛前/中场/赛后训话、个人谈话与新闻发布会回应的精确数值矩阵

## 目标
深入 `TEAM_TALK_MANAGER`、`PRESS_CONFERENCE_MANAGER`、`MEDIA_MANAGER`：
1. 反汇编全部训话选项与手势（挥拳/叉腰/扔水瓶/鼓励/平静/质疑等）对不同性格（Professionalism / Pressure / Temperament / Ambition / Controversy）、士气区间、比分差、主客场、赛季阶段球员的精确士气/自信/压力改变量。
2. 还原“扔水瓶”与“批评近期训练/比赛表现”触发正面激励 vs 士气崩盘的精确判定阈值。
3. 产出 `reimpl_teamtalk_interaction.py` 与完整查表矩阵。

## 环境与深水区长任务铁律（严禁浅层几分钟收尾！）
- 项目根目录：`<fm27game>`（参考总报告：`<fm27game>\reports\T25_T29_FM27_ORIGINAL_LOGIC_MASTER_REPORT.md`）
- 目标模块：`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`（build `26797085`）、`GameAssembly.dll`、`simatch.fmf`
- 实机只读通道：`<fm27game>\scripts\t25_live_broker.py`（自动发现 `fm.exe`，严禁调试器/断点/写内存/全进程 dump）
- 静态分析工具：`<fm27game>\scripts\t25_re_toolkit.py`（定点反汇编，严禁全 `.text` 反汇编，严禁对 406MB DLL 写慢正则扫描！）
- **硬性深度标准**：
  1. 只做**纯游戏原始逻辑解析**（不做数据层文件格式，不做应用层 UI）。
  2. 必须追穿完整调用链（callee depth >= 3–5），提取全部跳转表枚举、`.rdata` 常数数组、浮点乘数、阈值与条件分支，每条公式标注精确 RVA。
  3. 必须写出 **1:1 可执行 Python 精确还原引擎**（写入本轨道专属绝对路径 `out/reimpl_*.py`，禁止写到根目录 `out/`！），并在实机或二进制表上做大规模回测验证，针对离群误差迭代修正。
  4. 必须将全部交付物写入本轨道专属绝对路径 `<fm27game>\tracks\t36_deep_teamtalk_press_interaction_matrix\out\`：`REPORT.md`、结构化数据 JSON、`reimpl_*.py`、`verify_*.py`、`verify_result.json`（含 `"all_pass": true/false`、`"checks"`、`"summary"`）和 `DONE.md`。
