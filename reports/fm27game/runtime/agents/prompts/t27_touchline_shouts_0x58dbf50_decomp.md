# Track T27-15: FM27 场边喊话数值效果表（TOUCHLINE_SHOUT_EFFECTS_AND_SCORING_DATA 0x58DBF50）精确解码

你是 FM27 资深逆向工程师。前序 `t27_press_teamtalk_shouts_media` 已经实机锁定了一个极其珍贵的全局对象：
- **`simatch::TOUCHLINE_SHOUT_EFFECTS_AND_SCORING_DATA`**：全局 `0x58DBF50` → 实机指针 `0xB0D2423E30`，vtable `0x50E1720`，对象大小 `0x398` 字节，构造函数 **`0x3ADF650`**！

本任务目标：**完整反汇编 `0x3ADF650`（构造函数）及所有读取 `0x58DBF50` 的比赛引擎函数，同时从实机 `fm.exe`（PID 2436）只读 dump `0xB0D2423E30` 的全部 `0x398` 字节**，彻底还原 FM27 每一条场边喊话（Encourage / Praise / Demand More / Berate / Calm Down / Focus / Fire Up / No Pressure 等）的**精确数值效果、冷却时间、适用比分/士气条件与体能/专注度调制系数**！

## 核心任务清单
1. **逐行反汇编 `0x3ADF650`（ctor）与 `0x58DBF50` 的全部 `xref-data` 消费函数**：
   - 还原 `0x398` 字节对象的逐字段偏移布局、喊话类型枚举索引与数值表。
   - 还原哪条喊话在领先/平局/落后、士气高/低、专注度/紧张/自满状态下的精确正负得分或概率权重！
2. **实机只读 dump `0x58DBF50` (`0x398` 字节)**：
   - 对照构造函数解析实机内存里的每一个 float/int 数值，生成人类可读的《FM27 场边喊话精确数值效果矩阵》。
3. **追踪 `TEAM_TALK_MANAGER`（`0x587C608`, `0x2B58450`）与肢体语言（Body Language）映射**：
   - 梳理更衣室训话语气（Thrash Arms / Point Finger / Hands on Hips / Outstretched Arms 等）与士气/专注度增量的映射常量。
4. **实机只读验证脚本**：
   - 编写 `verify_shouts_table_live.py`（落盘在 `out/` 目录内），在实机 PID 2436 上只读验证 `0x58DBF50` 指针、vtable `0x50E1720`、`0x398` 字节解码一致性及 `TEAM_TALK_MANAGER`，输出 `verify_result.json`。

## 安全红线与证据纪律
1. **严禁**附加调试器、下断点、挂起线程、写 `fm.exe` 内存、全进程 dump。实机仅限只读通道（PID 2436 正在运行）。
2. 所有数值、偏移、RVA 必须来自真实反汇编与实机 `0x398` 字节 dump 交叉验证，禁止猜测。

## 必须产出的文件（全部写入 `<fm27game>\tracks\t27_touchline_shouts_0x58dbf50_decomp\out\`）
1. `REPORT.md`
2. `shouts_effects_catalog.json`
3. `verify_shouts_table_live.py`
4. `verify_result.json`
5. `DONE.md`

请自主推进，直到全部 5 个交付物落盘且实机验证通过。
