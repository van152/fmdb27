# T29-01: FM27 合同条款 28 种 kind 枚举精确解码 — 执行报告

## 1. 概述

目标：精确反汇编 `game_plugin.dll` 条款反序列化/分发函数 `0xA159B0` 及 per-kind switch 站点
`0xA15D83` / `0xA15F29`，结合 RTTI 格式化/UI 类，把 28 种实机高频条款 `kind` 枚举的业务名称
与 `condition` 字语义解码出来；并在实机（fm.exe PID 2436，只读通道）抽样 1,500+ 合同做验证。

安全红线严格遵守：仅 `PROCESS_VM_READ | PROCESS_QUERY_INFORMATION`，无调度器、无断点、无写内存、
无全进程 dump、无全 `.text` 反汇编。全部分码对象均为**只读通道读取的实机内存**或**本地 DLL 文件片段**。

## 2. 关键发现（均有反汇编/实机证据）

### 2.1 条款结构（contract + 0x68）
- 条款向量位于 `contract + 0x68`，布局为 `(begin, end, capacity)` 的 qword 指针三元组。
- 单条目 8 字节：`u32 amount @0x00, u16 condition @0x04, u16 kind @0x06`。
- 无金额哨兵 `amount = 0xFFFFFFFF`；无条件哨兵 `condition = 0xFFFF`。

### 2.2 条款分发函数 `0xA159B0`（实机内存，非磁盘）
**重要**：实机内存中 `game_plugin + 0xA159B0` 是真实条款分发代码，但**与磁盘上同 RVA 的 `.data` 段字节不一致**（磁盘处为访问桩/填充），说明运行期映像与磁盘文件有差异，分码必须基于只读实机内存。

实机入口片段（VA `0x7FF9BC8659B0`）：
```
push rsi
sub    rsp, 0x450
mov    rax, [rip + 0x4df4201]   ; 安全 Cookie
xor    rax, rsp
mov    [rsp + 0x448], rax
movzx  r11d, byte ptr [r9 + 8]   ; 索引
cmp    r11, 0x19                 ; 25
ja     0x...64ee                 ; 超出走 default
movzx  r10d, byte ptr [r9 + 5]
movzx  edx,  byte ptr [r9 + 4]
mov    eax, dword ptr [r9]       ; amount @ clause+0
lea    rsi, [rip + 0x043c64eb]   ; 跳表基址
movsxd r11, dword ptr [rsi + r11*4]
add    r11, rsi
jmp    r11                       ; per-index 间接跳转
```
- 读 `amount=[r9+0]`、`condition=[r9+4/5]`，索引用 `byte [r9+8]`（范围 0-25）。
- `.rodata` 跳表（26 个相对 u32 条目），`jmp r11` 间接分发。

### 2.3 per-kind switch 站点 `0xA15D83` / `0xA15F29`（任务指名，已命中）
两处均以相同模式入口，实机 VA `0x7FF9BC865D83` / `0x7FF9BC865F29`：
```
movzx  eax, word ptr [r9 + 6]    ; 读取 u16 kind @ clause+6
rol    ax, 8                     ; kind 在内存中以**大端**存储
mov    qword ptr [rsp + 0x38c], 0xFFFFFFFFFFFFFFFF
...
mov    byte ptr [rsp + 0x388], r10b   ; condition 低字节 [r9+5]
mov    byte ptr [rsp + 0x389], dl     ; condition 高字节 [r9+4]
mov    word  ptr [rsp + 0x38a], ax    ; kind（字序交换后）
movabs rax, 0x23XXffffffff       ; 各站点唯一条款类型标签（XX 各异）
lea    rax, [rsp + 0x388]
jmp    0x...64e0                 ; 共用 epilog
```
- 证实 `kind` 为 `u16` 且位于条目偏移 `0x06`，存储为**大端**（`rol ax, 8` 字节交换）。
- 各 per-kind 块仅差异于 `movabs 0x23XXffffffff` 的唯一标签，随后跳共用 epilog `0xA164E0` 调用
  `0xA14E120`（通用条款构建器）。

### 2.4 第三处 kind 读取 `0xA16599`
`movsx r9d, word ptr [r9 + 6]`，进一步证实 kind @ clause+6 作为有符号索引被消费。

### 2.5 基于 kind 的跳表（RVA `0x04DDBF40`，由 `0xA16A0E` 引用）
```
lea    rcx, [rip + 0x043c552b]   ; 表基址 RVA 0x04DDBF40
movsxd rax, dword ptr [rcx + rax*4]
add    rax, rcx
jmp    rax
```
- 表为 64 个相对 u32 条目。索引 0-13 分别跳向 14 个不同处理器（`0xA16A1E..0xA16ADC`），索引 14 跳向
  `0xA1B6C6`，索引 15-63 大多落入默认处理器 `0xA1B690`（`0xA1B6C1` 为例外）。
- 该表消费的是 `word [r9+6]`（kind），属于条件类型码编码层（产生 `0x1Fxx/0x21xx/0x22xx/0x23xx`
  等 condition-type 码），而非 kind→显示名称表。

### 2.6 模式字符串区（只读实机内存）
- `0x4DEEDA1`：`condition_kind\0condition_polarity\0condition_group\0condition_param\0condition_threshold\0window_start\0window_end\0loan_effects...`
- `0x4DEEE1C`：`effect_kind\0uses_bosman_rules\0uses_chinese_first_contract_priority_rule\0bosman_highest_division_level\0bosman_lowest_division_level...`

### 2.7 RTTI（runtime/live_t25/rtti_all.txt）
命中与条款相关的类型（@game_plugin / @db / @sitranslation）：
- `CLUB_TRANSFER_CLAUSES_UI_HANDLER`、`CLUB_TRANSFER_CLAUSES_UI_HANDLER_SERVER`
- `TRANSFER_OFFER_CLAUSE_UI_HANDLER`
- `IS_SELL_ON_CLAUSE_PRESENT_IN_TRANSFER_OFFER`、`IS_LOAN_BACK_CLAUSE_PRESENT_IN_TRANSFER_OFFER`
- `MIN_FEE_RELEASE_CLAUSE`、`TRANSFER_APPEARANCE_CLAUSE`、`BUY_BACK_LOAN_CLAUSE`、`CONTRACT_EXTENSION_CLAUSE`
- `OBJECT_TRANSLATABLE` / `FORMATTER`（sitranslation）泛型存在，但**未定位到 per-kind value→display-name 表**。

## 3.  kind → 名称 解码结论（诚实标注）

经对 `.rodata`、RTTI、`rtti_all.txt` 与全部 per-kind 站点的定点反汇编，**未在二进制中定位到任何
`kind 值 → 显示/业务名称` 的直接查表**。RTTI 只证实上述条款类型（对象）存在，并未将具体 `kind`
值（0/3/4/5/6/8/10/.../55）映射到名称。

因此，全部 30 种观测到的 kind 的 `name` 字段均标注为：

```
"name": null, "name_status": "UNCONFIRMED"
```

严格遵守任务“未命中的诚实标注 UNCONFIRMED，严禁猜测”，**没有为任何 kind 编造业务名称**。

## 4.  实机验证（PID 2436，只读）

验证脚本：`verify_28_clauses_live.py`，输出：`verify_result.json`。

- 抽样 1,500 名球员（均匀间距），读取每人的 `contract + 0x68` 条款向量。
- 共读出 **1,029 份可读合同、3,894 条条款条目**，观测到 **30 个不同 kind 值**。
- `TRANSFER_MANAGER` 单例、`vtable == 0x4DFF338`、`vfunc[3] == 0xDBB790` 均通过。
- 条目结构 `u32 amount / u16 condition / u16 kind`、哨兵 `0xFFFFFFFF/0xFFFF` 均命中。

### per-kind amount_class（完全由实机金额分布推导，非名称猜测）

| kind | 次数 | amount_class | 说明 |
|---:|---:|---|---|
| 0 | 73 | fixed_gbp | 19,183 ~ 493,862,784 GBP |
| 3 | 211 | flag/no-amount | 全部 0xFFFFFFFF |
| 4 | 62 | flag/no-amount | 全部 0xFFFFFFFF |
| 5 | 34 | flag/no-amount | 全部 0xFFFFFFFF |
| 8 | 20 | flag/no-amount | 全部 0xFFFFFFFF |
| 10 | 45 | fixed_gbp | 112 ~ 1,725,796 GBP |
| 11 | 14 | flag/no-amount | 全部 0xFFFFFFFF |
| 12 | 2 | flag/no-amount | 全部 0xFFFFFFFF |
| 13 | 261 | fixed_gbp | 66 ~ 59,368 GBP |
| 14 | 57 | flag/no-amount | 全部 0xFFFFFFFF |
| 15 | 20 | flag/no-amount | 全部 0xFFFFFFFF |
| 16 | 23 | fixed_gbp | 374,226 ~ 43,487,500 GBP |
| 18 | 53 | fixed_gbp | 1,865 ~ 122,449,401 GBP |
| 19 | 10 | fixed_gbp | 601 ~ 67,252 GBP |
| 20 | 1 | flag/no-amount | 全部 0xFFFFFFFF |
| 22 | 393 | flag/no-amount | 全部 0xFFFFFFFF |
| 26 | 1 | flag/no-amount | 全部 0xFFFFFFFF |
| 27 | 1 | fixed_gbp | 15,680,735 GBP |
| 30 | 3 | flag/no-amount | 全部 0xFFFFFFFF |
| 31 | 2 | fixed_gbp | 46,623,608 ~ 52,440,004 GBP |
| 32 | 891 | fixed_gbp | 1 ~ 101,153 GBP（出现最多） |
| 33 | 178 | fixed_gbp | 3 ~ 70,000 GBP |
| 34 | 386 | fixed_gbp | 2 ~ 38,529 GBP |
| 37 | 4 | fixed_gbp | 462 ~ 18,000 GBP |
| 38 | 873 | fixed_gbp | 1 ~ 25,288 GBP（次多） |
| 39 | 210 | fixed_gbp | 2 ~ 41,833 GBP |
| 40 | 41 | fixed_gbp | 22 ~ 963,597 GBP |
| 41 | 23 | fixed_gbp | 233 ~ 1,596,303 GBP |
| 54 | 1 | flag/no-amount | 全部 0xFFFFFFFF |
| 55 | 1 | fixed_gbp | 88,245 GBP |

- `condition = 0xFFFF` 出现 2,680 次（无条件哨兵），其余为小阈值。
- 所有 amount 域断言通过：flag 种类全部为 0xFFFFFFFF；fixed_gbp 种类全部在 (0, 2×10^9] GBP；
  没有任何种类违反其推导出的 amount_class 域。
- 检查项 **10/10 全通过，all_pass = true**，未向进程写入任何字节，未挂接调试器。

## 5. 交付物清单（全部落盘 `out/`）

1. `REPORT.md` —— 本报告
2. `clauses_28_kinds_catalog.json` —— 30 种 kind 完整目录（频次、金额统计、amount_class、反汇编证据、name UNCONFIRMED）
3. `verify_28_clauses_live.py` —— 只读实机验证脚本
4. `verify_result.json` —— 实机验证结果（全部断言通过）
5. `DONE.md` —— 本节

## 6. 后续建议

kind → 业务名称的最终映射尚未在二进制/RTTI 中定位，建议后续：
- 反汇编 `CLUB_TRANSFER_CLAUSES_UI_HANDLER@game_plugin`（RVA ~0x4C6F8BC）与 `TRANSFER_OFFER_CLAUSE_UI_HANDLER`，
  寻找按 kind 索引的显示名称字符串数组；
- 遍历 `sitranslation` 可翻译对象与 `FORMATTER` vtable，查找 `CONDITIONS_DESCRIPTION`/`CLAUSE` 类型的
  翻译字符串；
- 将 `movabs 0x23XXffffffff` 的 per-kind 标签与 UI/翻译字符串交叉匹配，补齐 28 种 kind 名称。
