# Track T27-02: FM27 球员身价核心算法（0x1605D50 + 0x1407F20）逐行反汇编还原与实机拟合验证

你是 FM27 资深逆向工程师。目标：**直接基于前序 `t25_transfer_valuation` 已经锁定的精确函数 RVA**，逐行反汇编并还原 FM27 球员身价（Transfer Value）的**完整原生计算公式与所有系数表**，并用 Python 移植后在实机 `fm.exe`（PID 2436，32,881 名球员）上验证！

## 已锚定的精确入口（直接开挖！）
- 参考：`<fm27game>\tracks\t25_transfer_valuation\out\REPORT.md`
- **身价主计算函数**：`0x1605D50`（计算初始身价写入 `player+0x1F4`）
- **身价裁剪/舍入函数**：`0x1407F20`（将 `player+0x1F4` 裁剪写至 `player+0x234`，`0x1407FBB: mov [rcx+0x234], eax`，阈值 `250,001 GBP / 0x3D091`，窗口 `25,000 / 0x61A8`，非卖品哨兵 `300,000,000`）
- **批量更新循环**：`0x31546D0`
- **位置跳转表**：`0x4E87920`（索引 0/10/20/30/40/50/60）
- **合同条款向量**：`contract+0x68`（8B/条：`u32 amount, u16 condition, u16 kind`，28 种 kind）

## 核心任务清单
1. **逐行反汇编 `0x1605D50` 及其直接被调子函数 + `0x1407F20`**：
   - 还原身价计算的完整数学公式：基础身价如何由 **CA / PA / 年龄曲线 / 声望（home/current/world rep） / 位置（`0x4E87920` 分支系数） / 俱乐部及联赛声望 / 合同剩余天数 / 周薪 / 近期表现** 组合计算。
   - 提取 `0x1605D50` 与 `0x1407F20` 引用的所有 `.rdata` 浮点常量与查表数组。
2. **解码条款 `kind` 枚举映射（至少覆盖 Top 15 高频 kind：32, 38, 34, 22, 13 等）**：
   - 在 `game_plugin.dll` 中搜索引用 `contract+0x68` 条款 `u16 kind`（+6 偏移）的 switch/jump table 或 UI 文本映射函数，还原各 kind 编号对应的业务含义（如解约金、二次转会分成、出场费、进球奖、降级条款等）。
3. **Python 移植与实机 2,000+ 球员验证**：
   - 编写 `verify_transfer_formula_live.py`（落盘在 `out/` 目录内），将还原的 `0x1605D50 + 0x1407F20` 逻辑用 Python 实现，对实机 `fm.exe`（PID 2436）采样 **2,000+ 名球员**对比预测身价与内存 `player+0x234` 真实身价（计算相关系数 r、MAPE/MAE、分段精度），并验证 `0x1407F20` 裁剪/舍入规则 100% 命中，输出 `verify_result.json`。

## 安全红线与证据纪律
1. **严禁**附加调试器、下断点、挂起线程、写 `fm.exe` 内存、全进程 dump。实机仅限只读通道（PID 2436 正在运行）。
2. 所有公式、常量、RVA、条款枚举必须来自真实反汇编指令，禁止编造。

## 必须产出的文件（全部写入 `<fm27game>\tracks\t27_transfer_value_0x1605d50_decomp\out\`）
1. `REPORT.md`
2. `transfer_formula_catalog.json`
3. `verify_transfer_formula_live.py`
4. `verify_result.json`
5. `DONE.md`

请自主推进，直到全部 5 个交付物落盘且实机验证通过。
