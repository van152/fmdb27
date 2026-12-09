# W5-20｜FM27 新闻发布会交互（`0x1605D50`）、主帅声望演化与俱乐部选帅/下课评估引擎

> 专属独立输出目录：`<fm-dynamic>\wave5\w5_20_fm27_media_press_social_and_manager_reputation`
> 所有脚本、中间文件、`REPORT.md`、`verify_w5_20.py`、`verification.json` 必须全部写入此目录。

## 核心任务目标
直接反汇编 `<fm-dynamic>\bin\game_plugin.dll`（ImageBase `0x180000000`），攻克两块外围生涯核心系统：
1. **新闻发布会与媒体交互引擎（以 W4-01 发现的 `0x1605D50` 为起点）**：
   - 反汇编 `0x1605D50` 及其调用链（`INTERACTION_CONVERSATION_HISTORY` / `PRESS_CONFERENCE_QUESTION`），还原媒体提问生成、回答语态/选项对球员士气、主帅媒体处理属性（Media Handling Style）、董事会与球迷信心、以及转会传闻/身价 `0x166E970` 的精确联动公式。
2. **主帅声望（Manager Reputation）演化与 AI 选帅/解雇打分引擎**：
   - 定位主帅声望（Current / Home / World）随比赛胜负、夺冠、保级、升迁的更新公式；
   - 在 `W4-09`（董事会 7 路分派 `0x21CBDD0`、面试 `0.75×/1.25×` 历史声望）基础上，拆解俱乐部空缺主帅时的候选人打分公式（声望匹配、执教风格/战术哲学、语言/国籍、薪资要求、过往胜率与解约赔偿金）以及触发主帅下课（Sacking）的信心红线与宽限期条件。
3. **交付**：`reimpl_media_manager_ai.py`、`verify_w5_20.py`、`verification.json`（含 `all_pass`, `artifact_verification_pass`, `exact_engine_closed`, `samples`, `checks`, `scope`, `binary`）与 `REPORT.md`。

## 通用工程规范
- 必须使用 **`py -3.14`** 运行全部脚本与验证。
- 权威真值表：`<fm-dynamic>\docs\TRUTH_TABLE.md`。
- 单次输出勿超 200 KB；每条结论标 `[L3-静态反汇编确认]` / `[L4-真机动态实锤]` / `[待进一步动态验证]`。
- 确保 `REPORT.md` 与 `verification.json` 均非空落盘后再结束。
