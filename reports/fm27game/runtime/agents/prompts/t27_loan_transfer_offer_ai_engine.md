# Track T27-07: FM27 转会/租借报价 AI 接受判定（TRANSFER_MANAGER 0xDBB790）与合同条款 28 种 kind 枚举全解码

你是 FM27 资深逆向工程师。目标：**结合静态反汇编（`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`，Steam build 26797085）与实机只读内存（`fm.exe` PID 2436）**，攻克前序 `t25_transfer_valuation` 与 `t27_transfer_value_0x1605d50_decomp` 留下的两大核心难题：

## 已锚定入口
- 参考：`<fm27game>\tracks\t25_transfer_valuation\out\clause_kinds.json` 与 `REPORT.md`
- **`TRANSFER_MANAGER`**：全局 `0x586B520`/`0x586CA40`，vtable `0x4DFF2F8`/`0x4DFF338`（30 vfuncs，最大虚函数 `0xDBB790`）
- **合同条款向量**：`contract+0x68`（8B/条：`u32 amount, u16 condition, u16 kind`，实机统计出 28 种高频 kind：32, 38, 34, 22, 13, 21, 14, 15, 29, 31 等）
- **租借合同类**：`LOAN_CONTRACT` (`vt=0x4F2A0F8`)、`TRANSFER_OFFER`、`LOAN_OFFER`

## 核心任务清单
1. **彻底解码 `contract+0x68` 条款 `u16 kind`（28 种枚举）与 `u16 condition` 语义**：
   - 在 `game_plugin.dll` 中搜索读取 `+0x68` 条款向量并按 `+0x06` (`u16 kind`) 做 `switch`/跳表分发的函数（如条款显示文案、条款生效触发器、合同编辑器下拉列表），还原 28 种高频 `kind` 的确切名称（如解约金、二次转会分成、出场费、进球奖、年度加薪、降级解约等），并在实机 3,567 条条款上检查每种 kind 的 `amount` 合理性（例如百分比型是否在 `[0,100]`，金额型是否为合理英镑数）。
2. **反汇编 `TRANSFER_MANAGER` 核心虚函数（`0xDBB790` 及邻近报价评估函数）**：
   - 还原 AI 俱乐部评估转会报价（固定转会费 + 分期 + 浮动奖金 + 二次转会分成折现）与租借报价（薪资承担比例 + 月租费 + 买断条款 + 承诺出场位置）的接受/还价/拒绝判定逻辑与阈值常量。
3. **实机只读验证脚本**：
   - 编写 `verify_clauses_offers_live.py`（落盘在 `out/` 目录内），对实机 1,500+ 合同的条款向量按解码后的 kind 名称输出金额/百分比统计并验证 `TRANSFER_MANAGER` / `LOAN_CONTRACT` 对象与常量，输出 `verify_result.json`。

## 安全红线与证据纪律
1. **严禁**附加调试器、下断点、挂起线程、写 `fm.exe` 内存、全进程 dump。实机仅限只读通道（PID 2436 正在运行）。
2. 所有 kind 名称、公式、常量、RVA 必须来自真实反汇编指令与实机数值分布交叉验证，禁止猜测。

## 必须产出的文件（全部写入 `<fm27game>\tracks\t27_loan_transfer_offer_ai_engine\out\`）
1. `REPORT.md`
2. `clauses_offers_catalog.json`
3. `verify_clauses_offers_live.py`
4. `verify_result.json`
5. `DONE.md`

请自主推进，直到全部 5 个交付物落盘且实机验证通过。
