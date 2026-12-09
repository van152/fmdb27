# W5-28｜FM27 + FM24 租借谈判（工资分担/出场承诺/买断条款）、卫星俱乐部与俱乐部收购/干爹注资引擎跨代闭环

> 专属独立输出目录：`<fm-dynamic>\wave5\w5_28_fm27_fm24_loan_and_affiliate_club_ai_engine`
> 所有脚本、中间文件、`REPORT.md`、`verify_w5_28.py`、`verification.json` 必须全部写入此目录。

## 核心任务目标
直接反汇编 `bin\game_plugin.dll`（FM27）与 `bin\fm24\fm.exe`（FM24，严禁触碰 `.arch`），填补生涯经营层的最后三块空白：
1. **租借报价与谈判引擎（Loan AI）**：
   - 定位租借月费（出场/未出场月费）、工资分担比例（`0%..100%`）、召回条款、买断/强制买断条款的 AI 接受与拒绝评估公式；
   - 定位租借球员出场时间违约（Playing Time / Position Promise）触发提前召回或关系恶化的精确阈值。
2. **卫星/母队俱乐部机制（Affiliate Clubs）**：
   - 定位商业卫星队（商业收入加成公式）、劳工证卫星队、青训共享（Newgen 国籍/设施联动）与免费租借优先权的底层代码入口与数值表。
3. **俱乐部收购与干爹注资引擎（Club Takeover & Sugar Daddy）**：
   - 定位老板状态（Enjoying life / Looking to leave / Willing to listen）、触发收购（财团/本土商人/球迷信托/石油干爹）的概率条件、收购期间转会禁令（Transfer Embargo）以及前台/后台/承销商三类 Sugar Daddy（Foreground / Background / Underwriter）的注资门槛与上限公式；并对比 FM24 vs FM27 常数差异。
4. **交付**：`reimpl_loan_affiliate_takeover.py`、`verify_w5_28.py`、`verification.json`（含 `all_pass`, `artifact_verification_pass`, `exact_engine_closed`, `samples`, `checks`, `scope`, `binary`）与 `REPORT.md`。

## 通用工程规范
- 必须使用 **`py -3.14`** 运行全部脚本与验证。
- 权威真值表：`<fm-dynamic>\docs\TRUTH_TABLE.md`。
- 单次输出勿超 200 KB；每条结论标 `[L3-静态反汇编确认]` / `[L4-真机动态实锤]` / `[待进一步动态验证]`。
- 确保 `REPORT.md` 与 `verification.json` 均非空落盘后再结束。
