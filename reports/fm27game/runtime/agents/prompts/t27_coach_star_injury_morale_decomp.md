# Track T27-10: FM27 教练星级（0x3E6C070）、伤病引擎（0x2F09910）与士气/退役核心（0x2511CF0 / 0x2F6DDE0）逐行公式还原

你是 FM27 资深逆向工程师。直接基于前序 `t26_staff_coaching_medical_logic` 与 `t25_morale_injury_newgen` 锁定的精确主函数 RVA，对 `<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`（Steam build 26797085）做逐行反汇编，把这四大核心系统的**精确数学公式与常量表**完整还原出来，并用实机 `fm.exe`（PID 2436）验证！

## 已锚定的精确入口（直接开挖！）
1. **教练星级计算主函数**：`0x3E6C070`（`TRAINING_CATEGORY_DESCRIPTION_COACH_FORMATTER::vfunc[5]`，`vt=0x512BC48`，大小仅 `0x4AB` 字节！）
   - 职员字段已证实：`coaching_attributes = 0x10–0x2B (u8[28])`、`JPA/JPP = 0x2C/0x2D`、`CA/PA = 0xDA/0xDC`。
2. **伤病引擎主函数**：`0x2F09910`（`INJURY_MANAGER` 全局 `0x586F868`, `vt=0x5035848`，已知伤病倾向 `player+0x18F`、f32 因子 `0.4 / 20.0 / 0.8`）。
3. **士气更新主函数**：`0x2511CF0`（`MORALE_MANAGER` 全局 `0x587C6D8`, `vt=0x4F6CBB8`，已知士气字节 `player+0x26C`、f64 因子 `100.0 / 0.3 / 0.1 / 0.5 / 6.5 / 90.0 / 0.2`）。
4. **退役判定主函数**：`0x2F6DDE0`（`RETIREMENT_MANAGER` 全局 `0x586F870`, `vt=0x5036CF0`，已知上限年龄 76 岁）。

## 核心任务清单
1. **完整逐行反汇编 `0x3E6C070` 及其直接被调子函数**：
   - 还原 9 类训练科目（门将扑救/出球、防守/进攻技术与战术、控球技术与战术、体能）的**精确 DDM + 专项属性线性加权系数与 0.5–5.0 星分段阈值表**！
2. **逐行反汇编 `0x2F09910`（伤病）与 `0x2511CF0`（士气）与 `0x2F6DDE0`（退役）**：
   - 还原伤病概率/严重度/恢复天数如何由 `player+0x18F`（Injury Proneness）、体能、训练负荷、年龄与队医属性计算；
   - 还原士气每日/赛后向基准值回归（`0.3 / 0.1 / 0.5 / 6.5 / 90.0 / 0.2` 的精确代数式）；
   - 还原退役概率随年龄（32–40+ 岁）、门将 vs 外场、CA/伤病/无球可踢的触发条件。
3. **Python 移植与实机只读验证脚本**：
   - 编写 `verify_coach_injury_morale_live.py`（落盘在 `out/` 目录内），用还原的教练星级公式对实机 1,000 名职员计算各训练项星级分布，并核验四大函数的常量字节与实机单件/球员字段，输出 `verify_result.json`。

## 安全红线与证据纪律
1. **严禁**附加调试器、下断点、挂起线程、写 `fm.exe` 内存、全进程 dump。实机仅限只读通道（PID 2436 正在运行）。
2. 所有公式、权重、阈值、RVA 必须来自真实反汇编指令与实机核验，禁止编造。

## 必须产出的文件（全部写入 `<fm27game>\tracks\t27_coach_star_injury_morale_decomp\out\`）
1. `REPORT.md`
2. `coach_injury_morale_catalog.json`
3. `verify_coach_injury_morale_live.py`
4. `verify_result.json`
5. `DONE.md`

请自主推进，直到全部 5 个交付物落盘且实机验证通过。
