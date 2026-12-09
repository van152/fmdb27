# Track T27-18: FM27 劳工证积分（Work Permit / GBE / ESC）、归化年限（DAYS_AT_CLUB_OR_NATION）与欧战/世界排名系数原始逻辑逆向

你是 FM27 资深逆向工程师。目标：**结合静态反汇编（`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`，Steam build 26797085）与实机只读内存（`fm.exe` PID 2436）**，深入挖出 FM27 跨国转会与洲际系数三大核心系统：

## 已有精确锚点
- `DAYS_AT_CLUB_OR_NATION` 活跃池：RVA `0x588F600`（实机已加载 **246,234 条**对象！）
- `GAME_RULE_GROUP_MANAGER`：全局 `0x586B6B0` / `0x5883120`（`vt=0x4E19468`，前序 `t26_competition_rules_awards_intl` 已反汇编外援/EU 规则 `0xE64800`/`0xE64F60`）
- `NATION` 池 `0x587A8C8`、`NATIONAL_TEAM` 池 `0x587B640`、`INTERNATIONAL_PLAYER_DATA` 池 `0x5882620`

## 核心任务清单
1. **劳工证规则与积分判定（Work Permit / GBE / ESC / Appeal）**：
   - 从 `rtti_all.txt` 与字符串检索 `WORK_PERMIT`、`GBE`、`ESC`、`POINTS_BASED`、`APPEAL`、`FOREIGN`、`BREXIT` 相关类、vtable 与函数 RVA。
   - 反汇编劳工证积分计算或通过阈值判定函数（国际出场百分比、联赛级别分档、转会费/薪资门槛、ESC 名额上限）。
2. **归化与本土青训天数（`DAYS_AT_CLUB_OR_NATION` 池 `0x588F600`）**：
   - 通过 `xref-data 0x588f600` 定位读写 `DAYS_AT_CLUB_OR_NATION` 池的函数，解码其完整槽结构（slot_size、club/nation 指针、累计天数、是否连续居住标志），并在实机 500 条记录上核验！
   - 追踪青训资格（Trained at Club / Trained in Nation: 15–21 岁满 3 年 = 1095 天）判定函数 RVA。
3. **UEFA 俱乐部/国家系数与 FIFA 世界排名积分公式**：
   - 搜索 `COEFFICIENT`、`WORLD_RANKING`、`FIFA_RANKING`、`UEFA_COEFFICIENT` 相关 RTTI/字符串/函数，反汇编系数加分（胜 2 / 平 1 / 晋级加分 / 5 年滚动窗口）或世界排名 Elo 更新常量。
4. **实机只读验证脚本**：
   - 编写 `verify_wp_coeff_live.py`（落盘在 `out/` 目录内），在实机 PID 2436 上只读验证 `DAYS_AT_CLUB_OR_NATION` 池 500 条解码字段、`NATION`/`NATIONAL_TEAM` 池与反汇编常量字节，输出 `verify_result.json`。

## 安全红线与证据纪律
1. **严禁**附加调试器、下断点、挂起线程、写 `fm.exe` 内存、全进程 dump。实机仅限只读通道（PID 2436 正在运行）。
2. 所有公式、常量、RVA、字段偏移必须来自真实反汇编指令与实机只读核验，禁止编造。

## 必须产出的文件（全部写入 `<fm27game>\tracks\t27_work_permit_naturalization_coefficients\out\`）
1. `REPORT.md`
2. `wp_coeff_catalog.json`
3. `verify_wp_coeff_live.py`
4. `verify_result.json`
5. `DONE.md`

请自主推进，直到全部 5 个交付物落盘且实机验证通过。
