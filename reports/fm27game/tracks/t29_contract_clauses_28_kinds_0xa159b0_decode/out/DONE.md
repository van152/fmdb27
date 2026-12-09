# T29-01 交付完成声明

## 状态
全部 5 个交付物已落盘至 `<fm27game>\tracks\t29_contract_clauses_28_kinds_0xa159b0_decode\out\`，且实机验证全部通过。

## 交付物清单
| 文件 | 状态 | 说明 |
|---|---|---|
| `REPORT.md` | ✅ | 反汇编证据、发现、kind→名称结论、实机验证汇总 |
| `clauses_28_kinds_catalog.json` | ✅ | 30 种 kind 目录（频次、金额统计、amount_class、反汇编证据、name UNCONFIRMED） |
| `verify_28_clauses_live.py` | ✅ | 只读实机验证脚本（PID 2436，无调度器/断点/写内存） |
| `verify_result.json` | ✅ | 实机验证结果，全部断言通过 |
| `DONE.md` | ✅ | 本文件 |

## 核心结论
1. 条款 entry 布局证实：`contract + 0x68`，8 字节/条 `u32 amount @0, u16 condition @4, u16 kind @6`。
2. 实机内存 `game_plugin + 0xA159B0` 为条款分发函数（与磁盘镜像不一致，仅基于只读实机内存分码）。
3. per-kind kind 读取站点已命中：`0xA15D83`、`0xA15F29`（`movzx eax, word ptr [r9+6]; rol ax, 8`，kind 大端存储）、
   及 `0xA16599`（`movsx r9d, word ptr [r9+6]`）。
4. 基于 kind 的跳表定位于 RVA `0x04DDBF40`（由 `0xA16A0E` 引用，64 u32 条目）；索引 0-13 分别对不同处理器，15-63 大多落默认处理器 `0xA1B690`。
5. **未在二进制/RTTI 中定位到 per-kind value→显示名称表**，全部 30 种 kind 名称诚实标注 `UNCONFIRMED`，未做任何名称猜测。
6. 实机验证（1,029 份合同、3,894 条条款）：amount_class 域断言全部通过，10/10 检查全 pass，未写任何内存、未挂调试器。

## 安全合规
- 仅 `PROCESS_VM_READ | PROCESS_QUERY_INFORMATION` 只读打开 fm.exe（PID 2436）。
- 无 `WriteProcessMemory`、无断点/单步、无线程挂起、无全进程 dump、无全 `.text` 反汇编。
- 通过 `t25_live_broker` 全局文件锁与 RAM watchdog（>= 6 GB 空闲）。
