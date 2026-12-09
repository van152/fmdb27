# Track T27-06: FM27 球员成长曲线/大器晚成（Late Bloomer）/高龄衰退（0x03775D70 / 0x037757A0 / 0x0166BF10）逐行反汇编

你是 FM27 资深逆向工程师。直接基于前序 `t27_training_0x1450290_growth_decomp` 锁定的三大核心成长/衰退 RVA，对 `<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`（Steam build 26797085）做逐行 capstone 反汇编，并结合实机 `fm.exe`（PID 2436）验证！

## 已锚定的精确入口（直接开挖！）
- 参考：`<fm27game>\tracks\t27_training_0x1450290_growth_decomp\out\REPORT.md`
- **`PERSON_PROGRESSION_MANAGER` 单件**：全局 `0x0587C5D8`
- **Progression 核心函数**：`0x03775D70`
- **Late Bloomer（大器晚成/早熟曲线）函数**：`0x037757A0`
- **年龄里程碑 / 衰退函数**：`0x0166BF10`
- **`PLAYER_PROGRESS_OBSERVATION` 池**：`0x0586FD18`（80,803 条 × 24B）

## 核心任务清单
1. **逐行反汇编 `0x03775D70`、`0x037757A0`、`0x0166BF10`**：
   - 还原完整年龄分段曲线（早熟/标准/大器晚成触发条件、峰值年龄、开始衰退年龄、门将 vs 非门将差异、隐藏属性 Professionalism/Ambition/Determination/Natural Fitness 乘数）。
   - 提取全部 `.rdata` 浮点常量与分支阈值。
2. **反汇编 `PLAYER_PROGRESS_OBSERVATION`（`0x0586FD18`, 24B 槽）的读写函数**：
   - 通过 `xref-data 0x586fd18` 找到分配与读写该 24B 结构的函数，彻底解码全部 24 字节字段（偏移 `+0x00..+0x17`：球员 ID、日期、CA/PA 或成长增量、标志位），并在实机前 500 条记录上 100% 核验字段值域！
3. **实机只读验证脚本**：
   - 编写 `verify_progression_live.py`（落盘在 `out/` 目录内），在实机 PID 2436 上验证 `PERSON_PROGRESSION_MANAGER`、关键常量、`PLAYER_PROGRESS_OBSERVATION` 500 条解码字段分布、以及 Python 移植的年龄曲线函数，输出 `verify_result.json`。

## 安全红线与证据纪律
1. **严禁**附加调试器、下断点、挂起线程、写 `fm.exe` 内存、全进程 dump。实机仅限只读通道（PID 2436 正在运行）。
2. 所有公式、常量、RVA、24B 字段语义必须有真实反汇编与实机数据交叉验证。

## 必须产出的文件（全部写入 `<fm27game>\tracks\t27_progression_late_bloomer_decline\out\`）
1. `REPORT.md`
2. `progression_catalog.json`
3. `verify_progression_live.py`
4. `verify_result.json`
5. `DONE.md`

请自主推进，直到全部 5 个交付物落盘且实机验证通过。
