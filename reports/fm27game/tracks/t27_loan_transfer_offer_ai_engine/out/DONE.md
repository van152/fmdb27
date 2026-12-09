# T27-07 交付完成标记 (DONE)

轨道：FM27 转会/租借报价 AI 接受判定（TRANSFER_MANAGER 0xDBB790）与合同条款 28 种 kind 枚举全解码
状态：**全部 5 个交付物已落盘，实机验证通过**

## 交付物（`<fm27game>\tracks\t27_loan_transfer_offer_ai_engine\out\`）

| 文件 | 状态 | 说明 |
|---|---|---|
| `REPORT.md` | ✅ | 全报告：TRANSFER_MAANGER 定位、0xDBB790 接受/拒绝布尔返回编码、contract+0x68 条款结构、28 种 kind 数据、RTTI 条款类型、未解边界 |
| `clauses_offers_catalog.json` | ✅ | 28 种 kind 枚举（频次、金额 min/max、amount_class、amount_none）、RTTI 条款类型、TRANSFER_MANAGER/LOAN_CONTRACT 目录、实机验证摘要 |
| `verify_clauses_offers_live.py` | ✅ | 只读实机验证脚本（t25_live_broker，全局文件锁、RAM 看门狗） |
| `verify_result.json` | ✅ | 实机 13/13 PASS |
| `DONE.md` | ✅ | 本文件 |

## 核心结论（实机 PID 2436，build 26797085）

1. **TRANSFER_MANAGER** 全局 `0x586CA40` → 实机 ptr `0xB0AE3B22D8`，vtable RVA `0x4DFF338`（30 vfuncs，RTTI `.?AVTRANSFER_MANAGER@@` 确认）。
2. **`0xDBB790` = vfunc[3]**，函数体 `0xDBB790..0xDBE297`（size `0x2B07`），是 AI 俱乐部对转会/租借报价的**接受/拒绝布尔判定**：`0xDBE281 test sil,sil` → `je 返回 0（拒绝）` / `mov al,1 返回 1（接受）`。
3. **报价对象**存于 `TRANSFER_MANAGER+0x70`（实机 `0xB15D39CC10`，由 `0xDB7EF0` 填充）；条款-报价向量在 `+0x6A0`（实机 15 条）/`+0x6B8`；引用全局 `0x5848C40`（`0x08000000`）。
4. **`contract+0x68`** 条款向量：8 字节/条 `u32 amount, u16 condition, u16 kind`；`kind` 读自 `+0x6`（反序列函数 `0xA159B0` 证实）；哨兵 `amount=0xFFFFFFFF`、`condition=0xFFFF`。
5. **28 种 kind** 实机 4,384 条条款 / 1,390 份合同已统计（见 catalog）；`kind → 显示名称` 的精确映射尚未从 per-kind switch（`0xA15D83/0xA15F29`）完全还原，故报告中**不编造名称**，仅呈现原始数值与金额分布。

## 实机验证：13/13 PASS

transfer_manager_global_pointer / vtable / offer_object / loan_contract_pool / build_identity / sample_readable / transfer_fields_read / clause_structure / sentinels_observed / amount_domain_sane / read_only_no_memory_write / no_debugger_attached。

## 安全红线遵守

无调试器、无断点、无线程挂起、无 `fm.exe` 内存写入、无全进程 dump；全部实机读取走只读 Win32 通道 + broker 文件锁。

## 待办（未解边界，留给后续轨道）

- `kind` 数值 → 条款显示名称精确映射（解约金、二次转会分成、出场费、进球奖、年度加薪、降级解约等）。
- `0xDBB790` 逐条条款接受/还价阈值常量与 `sil` 接受标志公式。
- `condition` 字段随 `condition_kind` 的逐条语义。
