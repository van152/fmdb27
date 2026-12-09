# Track T27-09: FM27 俱乐部收购/金主类型、主帅下课/招聘评估与教练组建议引擎原始逻辑逆向

你是 FM27 资深逆向工程师。目标：**结合静态反汇编（`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`，Steam build 26797085）与实机只读内存（`fm.exe` PID 2436）**，深入挖出三大已标定实机单件的核心原始逻辑：

## 已锚定的三大实机单件（来自 `t25_live_singletons_pools`）
1. **`BOARD_TAKEOVER_MANAGER`**：全局 `0x587C6F8` (`vt=0x5091D68`)
2. **`JOB_CENTRE_MANAGER`**：全局 `0x586B868` (`vt=0x4E254D8`)
3. **`BACKROOM_ADVICE_MANAGER`**：全局 `0x586B8F8` (`vt=0x4E32EA8`)

## 核心任务清单
1. **俱乐部收购与老板类型引擎（`BOARD_TAKEOVER_MANAGER` `0x587C6F8`）**：
   - 反汇编 `0x5091D68` 虚函数表，还原收购触发条件（老板状态：Loves the club / Looking to leave / Happy to stay）、收购方类型枚举（Tycoon / Foreground & Background Sugar Daddy / Consortium / Local Businessman / Supporters Trust）、转会禁令（Transfer Embargo）时长与新注资/换帅概率常量。
2. **主帅招聘/下课评估引擎（`JOB_CENTRE_MANAGER` `0x586B868`）**：
   - 反汇编 `0x4E254D8` 虚函数表及招聘候选人评分函数，还原 AI 俱乐部挑选主帅的加权规则（声望、战术风格匹配、国籍/语言、违约金、薪资要求）以及下课/临时主帅触发阈值。
3. **教练组建议引擎（`BACKROOM_ADVICE_MANAGER` `0x586B8F8`）**：
   - 反汇编 `0x4E32EA8` 虚函数表与建议类别注册表（训练/战术/转会/习惯养成/人员任免）。
4. **实机只读验证脚本**：
   - 编写 `verify_takeover_job_backroom_live.py`（落盘在 `out/` 目录内），在实机 PID 2436 上只读核验三大单件 vtable、关键状态字段、活跃收购/职位/建议对象池与反汇编常量，输出 `verify_result.json`。

## 安全红线与证据纪律
1. **严禁**附加调试器、下断点、挂起线程、写 `fm.exe` 内存、全进程 dump。实机仅限只读通道（PID 2436 正在运行）。
2. 所有公式、枚举、常量、RVA 必须来自真实反汇编与实机核验，禁止编造。

## 必须产出的文件（全部写入 `<fm27game>\tracks\t27_job_security_takeover_backroom\out\`）
1. `REPORT.md`
2. `takeover_job_backroom_catalog.json`
3. `verify_takeover_job_backroom_live.py`
4. `verify_result.json`
5. `DONE.md`

请自主推进，直到全部 5 个交付物落盘且实机验证通过。
