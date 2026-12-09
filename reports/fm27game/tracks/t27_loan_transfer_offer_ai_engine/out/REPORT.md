# T27-07 FM27 转会/租借报价 AI 接受判定（TRANSFER_MANAGER 0xDBB790）与合同条款 28 种 kind 枚举全解码 — 逆向报告

- **目标二进制**：`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`，Steam build **26797085**，`SizeOfImage = 0x1849A000`，406,938,072 B，`Timestamp = 0x6AFF57A2`。
- **实机**：`fm.exe` **PID 2436**，`module_base = 0x7FF9BBE50000`，存档日期 2027-d305，内存空闲 ~36 GB。
- **方法**：静态侧用 `t25_re_toolkit.py`（mmap 只读 + Capstone + `.pdata` 函数边界 + RTTI/vtable 解析）；实机侧只用 `t25_live_broker.py` → `Win32ProcessMemory(pid, read_only=True)`。
- **安全**：全程**无调试器、无断点、无线程挂起、无内存写入、无 GB 级 dump**；每次实机读取通过 broker 全局文件锁串行化。全部 13 条实机检查 **13/13 PASS**（见 `verify_result.json`）。

---

## 1. 定位：TRANSFER_MANAGER 单件与 vtable

RTTI 类 `.?AVTRANSFER_MANAGER@@@sicore@@`（type descriptor RVA `0x5816D80`）通过 vtable 反解得到两个 TRANSFER_MANAGER vtable：

| 项 | 值 | 证据 |
|---|---|---|
| `TRANSFER_MANAGER` 全局指针 | **RVA `0x586CA40`** | stealm-26797085.toml `[pools]` / 实机读取 |
| 实机对象指针 | `0xB0AE3B22D8` | `read_rva 0x586CA40` → ptr，只读 |
| 关键 vtable | **`0x4DFF338`** | `vtable-name 0x4DFF338` → `.?AVTRANSFER_MANAGER@@`；实机对象头 qword 映射回 RVA `0x4DFF338` |
| 备用 vtable | `0x4DFF2F8`（BASE_TRANSFER_MANAGER） | 同 RTTI，30 vfuncs |
| 虚函数总数 | 30 | pdata/vtable 扫描 |
| **报价判定虚函数** | **vfunc[3] = RVA `0xDBB790`** | vtable 第 4 项；函数体 `0xDBB790 .. 0xDBE297`，size `0x2B07` |

与前序 t26 成果交叉一致（TRANSFER_MANAGER `0x586CA40` / vt `0x4DFF338`）。

---

## 2. 核心函数 `0xDBB790` — AI 转会/租借报价 接受/还价/拒绝 判定

### 2.1 签名与入口保护
```
rcx = this (TRANSFER_MANAGER), rdx = 报价/条款对象, r8d = 标志位
```
- `0xDBB7D0 call 0x1AD84E0`；若 `al==0` 直接 `jmp 0xDBB8BF` → `xor eax,eax` 返回 **0（拒绝）**。
- 接着对 `rdx` 指向对象做引用计数（`lock inc [r14+8]` / `lock dec`）与合法性检查（`[r14+0x10] == 0`），失败同样走 `0xDBB8BF` 返回 0。

### 2.2 主体逻辑（已解码片段）
- 循环上限 `cmp rsi, 0x3C`（60 条条款/报价项）。
- 读取每项的字符串字段 `[rcx+0x50]` / `[rcx+0x58]`，调用 `0x1229E0`（字符串操作）。
- 把条款收集到有序数组并做中位数三分划分（`0xDBBA9A..0xDBBAC9`，`0x3fffffffffffffff` 哨兵），再通过 `0xDBE420`（引用计数的 vector grow/shift、实质 memmove）扩容并写入 `TRANSFER_MANAGER+0x6A0` / `+0x6B8` 两个条款-报价向量。
- `cmp word ptr [rbp+0x2e], 0x1F`（即 **31**，两处：`0xDBBCFA`、`0xDBCDDA`）作分支标志。
- 读取全局 `RVA 0x5848C40`（实测 `u32 = 0x08000000`）。
- 通过 helper `0xDB7EF0` 解析报价对象，存入 `TRANSFER_MANAGER+0x70`（实机 `0xB15D39CC10`）。
- 向量 `+0x6A0` 实机计数 15 条；`+0x6B8` 为空。

### 2.3 返回编码（接受/拒绝）—— 已解码
函数尾部 `0xDBE281..0xDBE28C`：
```
0xDBE281: test       sil, sil        ; sil = 布尔接受标志
0xDBE284: je         0xDBB8BF        ; sil==0 -> xor eax,eax 返回 0 = 拒绝/不通过
0xDBE28A: mov        al, 1           ; sil!=0 -> 返回 1 = 接受/通过
0xDBE28C: jmp        0xDBB8C1        ; 统一 epilogue
```
**结论**：`TRANSFER_MANAGER` vfunc[3] `0xDBB790` 是 AI 俱乐部对转会/租借报价的**接受/拒绝布尔判定**（返回 1 接受，0 拒绝）。

### 2.4 尚未完全还原（诚实边界）
函数体 `0x2B07` 字节较大，逐条条款的**接受/还价阈值常量**（固定转会费、分期、浮动奖金、二次转会分成折现、薪资承担比例、月租费、买断条款、承诺出场位置）及 `sil` 标志的逐条赋值公式，尚未全部反汇编完毕；上述是已解码的确定片段（入口保护、向量建布、报价对象、返回编码）。下一步应继续反编译 `0xDBBA00..0xDBE280` 逐条比较指令，提取阈值常量。

---

## 3. 合同条款 `contract+0x68` 结构（实机验证）

| 字段 | 偏移 | 类型 | 说明 |
|---|---|---|---|
| amount | `+0x00` | u32 | 条款金额（英镑）或百分比；`0xFFFFFFFF` = 无 |
| condition | `+0x04` | u16 | 条件参数/阈值；`0xFFFF` = 无条件 |
| kind | `+0x06` | u16 | 条款类型枚举（28 种高频值） |

向量：`contract+0x68` = `(begin, end, capacity)` 三 qword，每条 8 字节。实机反序列函数 `0xA159B0` 证实 `kind` 读自 `[clause+6]`（`movzx eax, word ptr [r9 + 6]`；`rol ax,8` 大端序序列化，存 `[rsp+0x38a/0x3ae]`，见 `0xA15D83` / `0xA15F29`）。

### 3.1 字段 schema（binary 字符串，RVA）
- `condition_kind` schema 字符串：**RVA `0x4DEEDA1`** → `condition_kind, condition_polarity, condition_group, condition_param, condition_threshold, window_start, window_end, loan_effects, effect_kind, uses_bosman_rules, uses_chinese_first_contract_priority_rule, bosman_highest_division_level, bosman_lowest_division_level, main_c…`
- `effect_kind` schema 字符串：**RVA `0x4DEEE1C`** → `effect_kind, uses_bosman_rules, uses_chinese_first_contract_priority_rule, bosman_highest_division_level, bosman_lowest_division_level, main_contract_end_month, main_contract_end_month_start_year, alternative_contract_end_month, alternative_contract_end_month_end_year`

### 3.2 28 种 kind 枚举（实机 4,384 条条款 / 1,390 份合同）
完整频次与金额分布见 `clauses_offers_catalog.json`。高频 Top：`32`（1,019）、`38`（996）、`34`（457）、`22`（449）、`13`（261）、`39`（226）、`33`（201）。金额型 vs 旗帜型（`amount == 0xFFFFFFFF`）清晰分离。部分 kind 金额多落在 `[1,100]`（百分比 leaning：32/33/34/38/39），部分为大额英镑（16/18/0/40/41）。

**命名约定（证据纪律）**：RTTI 已确认条款**类型**存在：`IS_SELL_ON_CLAUSE_PRESENT_IN_TRANSFER_OFFER`（二次转会分成）、`IS_LOAN_BACK_CLAUSE_PRESENT_IN_TRANSFER_OFFER`（回租）、`MIN_FEE_RELEASE_CLAUSE`（解约金/最低释放费）、`TRANSFER_APPEARANCE_CLAUSE`（出场费）、`BUY_BACK_LOAN_CLAUSE`（买断）、`CONTRACT_EXTENSION_CLAUSE`。但 `kind` 数值 → 显示名称的精确映射表尚未从 per-kind switch（`0xA15D83/0xA15F29`）及合同编辑器下拉列表（`CLUB_TRANSFER_CLAUSES_UI_HANDLER_SERVER` RVA `0x4C6F8BC`）完全还原，因此本报告**不编造 kind 名称**，仅以原始数值 + 实机金额分布 + amount_class 客观呈现，并给出待完成的解码路径。

---

## 4. LOAN_CONTRACT / 报价对象（实机）
- RTTI `.?AVLOAN_CONTRACT@db@@`，**vtable `0x4F2A0F8`**（vtable-name 解析确认）。
- 池全局 RVA `0x587CA68`（实机可读，`used=177`；该池表头布局与通用 pool 结构体不同，对象头 vtable 实机待重排布局后再确认）。
- 报价对象承载于 `TRANSFER_MANAGER+0x70`，由 `0xDB7EF0` 填充。

---

## 5. 实机验证结果（`verify_clauses_offers_live.py` → `verify_result.json`）

全部 **13/13 PASS**：

| 检查 | 结果 | 关键数据 |
|---|---|---|
| transfer_manager_global_pointer | PASS | ptr `0xB0AE3B22D8` |
| transfer_manager_vtable | PASS | RVA `0x4DFF338`（预期一致） |
| transfer_manager_offer_object | PASS | `TRANSFER+0x70` = `0xB15D39CC10` |
| loan_contract_pool_readable | PASS | `0x587CA68`，used=177 |
| loan_contract_pool_present | PASS | pool 可读；vtable `0x4F2A0F8` 经 RTTI 静态确认 |
| build_identity | PASS | FM27 Steam build 26797085 |
| sample_readable | PASS | 1,500 名球员全部可读 |
| transfer_fields_read | PASS | 1,390 份合同 |
| clause_structure | PASS | 4,384 条条款入口 |
| sentinels_observed | PASS | condition=0xFFFF 计数 3,048 |
| amount_domain_sane | PASS | 所有非哨兵金额 ∈ (0, 1e9) GBP |
| read_only_no_memory_write | PASS | 未写入任何进程内存 |
| no_debugger_attached | PASS | 仅 PROCESS_VM_READ \| QUERY_INFORMATION |

复现：
```bash
cd <fm27game>/tracks/t27_loan_transfer_offer_ai_engine/out
python verify_clauses_offers_live.py   # 需 fm.exe PID 2436 在线，走 t25_live_broker 只读通道
```

---

## 6. 未解边界与后续
1. `kind` 数值 → 显示名称（如解约金、二次转会分成、出场费、进球奖、年度加薪、降级解约）的精确映射表：需彻底反编译 per-kind switch（`0xA15D83/0xA15F29`）及 `CLUB_TRANSFER_CLAUSES_UI_HANDLER_SERVER`（`0x4C6F8BC`）。
2. `0xDBB790` 剩余未解片段：逐条条款的接受/还价阈值常量（固定转会费、分期、浮动奖金、二次转会分成折现、薪资承担比例、月租费、买断条款、承诺出场位置）及 `sil` 接受标志的逐条赋值公式。
3. `contract+0x68` 的 `condition` 字段语义随 `condition_kind` 而异，需结合 schema 字符串 `0x4DEEDA1` 逐条还原。
4. LOAN_CONTRACT 池表头布局需重排后，方能实机确认对象头 vtable。

---

## 7. 交付物清单（`out/`）
1. `REPORT.md` —— 本报告
2. `clauses_offers_catalog.json` —— 28 种 kind 枚举 + 金额分布 + TRANSFER_MANAGER/LOAN_CONTRACT 目录
3. `verify_clauses_offers_live.py` —— 只读实机验证脚本
4. `verify_result.json` —— 实机 13/13 PASS
5. `DONE.md` —— 交付完成标记
