# W5-17｜FM27 女足引擎（WMN_*）机制差异 + 赛中 AI 主帅换人与临场战术调整引擎深度逆向

> 专属独立输出目录：`<fm-dynamic>\wave5\w5_17_fm27_womens_football_and_match_ai_subs`
> 所有脚本、中间文件、`REPORT.md`、`verify_w5_17.py`、`verification.json` 必须全部写入此目录。

## 核心任务目标
直接反汇编 `<fm-dynamic>\bin\game_plugin.dll`（ImageBase `0x180000000`），攻克两块此前尚未触及的高价值 FM27 子系统：
1. **FM27 女足（Women's Football / `WMN_*`）底层规则与数值差异**：
   - 定位二进制中与女足相关的类、标志位与分支（如性别字段偏移、女足身高/体重/身体属性分布、女足 CA/PA 或身价/工资缩放、女足转会与经济池隔离、女足青训/赛事规则差异）；
   - 明确回答：女足与男足是否共用完全同一套 CA 求解器 `0x017590D0` 与比赛物理引擎（24 Hz / 球场常量），还是存在独立的系数表/缩放分支。
2. **赛中 AI 主帅换人（Substitution）与临场战术调整引擎**：
   - 定位比赛引擎内 AI 主帅的换人决策函数：体能（Condition）门槛、黄牌风险、评分（Match Rating）阈值、分钟窗口（如 60'/70'/80'）、伤病强制换人、替补优先评分公式；
   - 定位 AI 临场心态/阵型调整逻辑（领先/落后时间点、红牌后阵型重排、强弱队主客场保守/孤注一掷触发条件）。
3. **交付**：`reimpl_wmn_and_ai_subs.py`、`verify_w5_17.py`、`verification.json`（含 `all_pass`, `artifact_verification_pass`, `exact_engine_closed`, `samples`, `checks`, `scope`, `binary`）与 `REPORT.md`。

## 通用工程规范
- 必须使用 **`py -3.14`** 运行全部脚本与验证。
- 权威真值表：`<fm-dynamic>\docs\TRUTH_TABLE.md`。
- 单次输出勿超 200 KB；每条结论标 `[L3-静态反汇编确认]` / `[L4-真机动态实锤]` / `[待进一步动态验证]`。
- 确保 `REPORT.md` 与 `verification.json` 均非空落盘后再结束。
