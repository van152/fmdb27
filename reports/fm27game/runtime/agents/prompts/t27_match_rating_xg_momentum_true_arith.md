# Track T27-17: FM27 比赛评分 / xG / 动量真正算术核心精准定位（基于纠偏后的真实字符串 RVA 与虚函数表）

你是 FM27 资深逆向工程师。前序 `t27_match_ratings_xg_momentum_decomp` 已纠正了 T25 的字符串偏移误判，给出了**真实字符串 RVA**，而 `t27_match_ai_decision_pass_shoot` 给出了核心评分/权重提供者虚表：

## 已确认的精确入口（直接从这里做 xref-data 和反汇编！）
1. **真实字符串 RVA**（用 `scripts\t25_re_toolkit.py xref-data` 直接定位引用函数！）：
   - `Calculated performance rating` @ **`0x4DFB3D4`**
   - `xg_map` / `xg_table` / `momentum` @ **`0x4F7E05A` / `0x4F7E061` / `0x4F7E06A`**
   - `?momentum_weightings_data` / `MOMENTUM` / `maximise_tactical_understanding` @ **`0x4F81C9F` / `0x4F81CE9` / `0x4F81F99`**
2. **核心管理器与评分器虚表**（用 `t25_re_toolkit.py vtable` 遍历全部虚函数！）：
   - `MATCH_PLAYER_RATINGS_MANAGER` (`0x50E0DA8`)
   - `MATCH_MOMENTUM_MANAGER` (`0x4F81D88`)
   - `XG_SHOT_DATA` (`0x4F94388`)
   - `scoring@simatchshared::MATCH_OOP_SCORING_PROVIDER` (`0x512E1D0`)
   - `weighted@simatch::MATCH_WEIGHTS_PROVIDER` (`0x50AAD60`)
   - `simatch::MATCH_MOVEMENT_DIRECTOR` (`0x520E138` → `0x1BC240`)
3. **已知动量全局指针**：`0x586B5B8`

## 核心任务清单
1. **对 `0x4DFB3D4`、`0x4F7E05A`、`0x4F81C9F` 执行 `xref-data` 精准定位真正的算术计算函数**：
   - 追踪引用 `Calculated performance rating`（`0x4DFB3D4`）的函数及其上游计算者，提取比赛评分的**基础分（如 6.5/6.7）、正负事件加减分、位置修正、最终 clamp `[1.0, 10.0]` 与 0.1 舍入指令**！
   - 追踪引用 `xg_map` / `xg_table`（`0x4F7E05A`）与 `XG_SHOT_DATA` 全部虚函数的调用链，找到真正的 **xG 概率求值函数（exp/sigmoid 或查表插值 + 缩放常量）**！
   - 追踪引用 `?momentum_weightings_data`（`0x4F81C9F`）与 `MATCH_MOMENTUM_MANAGER` 全部虚函数，找到动量累加/衰减/上下限常量！
2. **反汇编 `MATCH_OOP_SCORING_PROVIDER` (`0x512E1D0`) 与 `MATCH_WEIGHTS_PROVIDER` (`0x50AAD60`)**：
   - 还原赛场无球防守/评分权重加载与求值骨架。
3. **实机只读验证脚本**：
   - 编写 `verify_match_true_arith_live.py`（落盘在 `out/` 目录内），在实机 PID 2436 上只读核验新定位的算术函数入口字节、所有 `.rdata` 浮点常量与 vtable，输出 `verify_result.json`。

## 安全红线与证据纪律
1. **严禁**附加调试器、下断点、挂起线程、写 `fm.exe` 内存、全进程 dump。实机仅限只读通道（PID 2436 正在运行）。
2. 所有公式、常量、RVA 必须逐条对应真实反汇编指令与字节，禁止编造。

## 必须产出的文件（全部写入 `<fm27game>\tracks\t27_match_rating_xg_momentum_true_arith\out\`）
1. `REPORT.md`
2. `match_true_arith_catalog.json`
3. `verify_match_true_arith_live.py`
4. `verify_result.json`
5. `DONE.md`

请自主推进，直到全部 5 个交付物落盘且实机验证通过。
