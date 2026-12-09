# Track T29-01: FM27 合同条款 28 种 kind 枚举精确解码（0xA159B0 / 0xA15D83 / 0xA15F29）与租借/违约金条款实机验证

你是 FM27 资深逆向工程师。前序 `t25_transfer_valuation` 与 `t27_loan_transfer_offer_ai_engine` 已经实机统计了 1,390 份合同 / 4,384 条 `contract+0x68` 条款（8B/条：`u32 amount, u16 condition, u16 kind`），并精准锚定了条款处理函数：
- **条款反序列化/分发函数**：`0xA159B0`（从 `+0x06` 读取 `u16 kind`），含 per-kind switch 站点 **`0xA15D83` / `0xA15F29`**！
- **28 种高频实机 kind**：`32 (818条), 38 (797条), 34 (376条), 22 (357条), 13 (246条), 21, 14, 15, 29, 31, ...`（详见 `<fm27game>\tracks\t27_loan_transfer_offer_ai_engine\out\clauses_offers_catalog.json`）。
- **条款 schema 字符串区**：`0x4DEEDA1`（`condition_kind`, `release_fee_rules`, `loan_effects` 等）。

本任务目标：**精准反汇编 `0xA159B0` 及其 `0xA15D83 / 0xA15F29` switch 分支，并结合 `rtti_all.txt` 中 `CONTRACT_CLAUSE` / `CLAUSE` 格式化与 UI 显示函数**，把这 **28 种实机高频条款 `kind` 枚举的真实业务名称与 `condition` 字段语义彻底解码出来**！

## 核心任务清单
1. **逐行反汇编 `0xA159B0`（重点 `0xA15D83` 与 `0xA15F29` 附近跳表）及所有调用 `contract+0x68` 条款 `kind` 的格式化/翻译类**：
   - 从 `rtti_all.txt` 搜索 `CLAUSE`、`CONTRACT_BONUS`、`RELEASE_CLAUSE`、`BONUS_TYPE`、`CLAUSE_TYPE` 相关 `*_TRANSLATABLE` / `*_FORMATTER` 类与 vtable，反汇编其 `vfunc` 跳表以拿到 `kind → 英文/业务名称` 精确对照表！
2. **交叉验证实机 4,384 条条款数值分布**：
   - 将解码出的 `kind` 名称与实机 `amount` 分布交叉核对（例如：百分比类如二次转会分成/年度加薪/降级降薪的 `amount` 必须全部落在 `[1, 100]`；金额类如解约金/出场费/进球奖的 `amount` 落在合理英镑区间；无金额类为 `0xFFFFFFFF`）。
3. **追踪 `TRANSFER_MANAGER::vfunc[3]` (`0xDBB790..0xDBE297`) 中决定 `sil`（接受=1/拒绝=0）的关键条款/金额比较分支**：
   - 提取报价评估的核心阈值/倍率常量。
4. **实机只读验证脚本**：
   - 编写 `verify_28_clauses_live.py`（落盘在 `out/` 目录内），在实机 PID 2436 上抽样 1,500+ 合同，按解码后的 `kind` 业务名称输出每种条款的数量、金额中位数/均值/最大最小值与合理性断言，输出 `verify_result.json`。

## 安全红线与证据纪律
1. **严禁**附加调试器、下断点、挂起线程、写 `fm.exe` 内存、全进程 dump，**严禁**全 `.text` 反汇编以防爆内存。实机仅限只读通道（PID 2436 正在运行）。
2. 每个 `kind` 名称必须有真实跳表/字符串/反汇编证据支撑，未命中的诚实标注 `UNCONFIRMED`，严禁猜测。

## 必须产出的文件（全部写入 `<fm27game>\tracks\t29_contract_clauses_28_kinds_0xa159b0_decode\out\`）
1. `REPORT.md`
2. `clauses_28_kinds_catalog.json`
3. `verify_28_clauses_live.py`
4. `verify_result.json`
5. `DONE.md`

请自主推进，直到全部 5 个交付物落盘且实机验证通过。
