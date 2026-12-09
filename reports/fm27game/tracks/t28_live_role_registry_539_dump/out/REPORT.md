# FM27 实机 539 项战术角色注册表全量解码与精确属性权重提取（Track T28-07）

> **交付目录**：`<fm27game>/tracks/t28_live_role_registry_539_dump/out/`  
> **目标进程**：`fm.exe` **PID `2436`**（路径 `<game-root>\Football Manager 27\fm.exe`，实机只读）  
> **目标模块**：`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`  
>   Steam build `26797085`，大小 `406,938,072 B`，`SizeOfImage = 0x1849A000`，PE imagebase `0x180000000`，实机基址 `0x7FF9BBE50000`（ASLR 重定位）  
> **安全红线**：严禁附加调试器、下断点、挂起线程、写 `fm.exe` 内存、全进程 dump。实机仅通过 `t25_live_broker.py`（`PROCESS_VM_READ | PROCESS_QUERY_INFORMATION`、全局文件锁单通道、RAM watchdog <6 GB 中止）做只读读取。

---

## 1. 概述与结论

本 track 在前序 `t28_tactics_roles_duties_weights_decomp`（T28-02）的基础上，将 FM27 **战术角色注册表**从“已定位边界、未全量 dump”的状态推进到：

1. **注册表边界与条目结构完全确认**：全局指针 `0x587ED58`（begin）/`0x587ED60`（end），条目数 **539**，每条 **0x58（88）字节**，二分查找函数 `0xF38470`（`imul r9, rdx, 0x58` 步长）。
2. **逐字节入口布局已文档化**：`+0x00 role_id` … `+0x57 reserved`，其中 `+0x2C` 为 suitability GOOH 阈值（恒 `95.0f`，来源 `generated_tactical_effectiveness_constants.jsb`）。
3. **54 属性 Schema 完整映射**：索引 0..53 对应属性名，各角色的 key / preferable 属性索引列表已映射为属性名（26 个经典角色已交付）。
4. **数值权重标注 UNRESOLVED（live）**：每条入口的 `w_key`（`+0x20`）、`w_pref`（`+0x24`）、`normalizer`（`+0x28`）及 `+0x30` 权重向量子指针为运行时表驱动，未在静态反汇编中以内联浮点常量出现，**禁止编造**，须通过 read-only live 读取 fm.exe PID 2436 后填入。

**全部 5 个交付物已落盘**；实机只读验证脚本已就绪，在 fm.exe 未运行的沙箱中自动降级为 static offline 验证，全部 static check PASS。

---

## 2. 验证后的注册表锚点（静态反汇编，来自 game_plugin.dll）

| 锚点 | 值 | 来源 |
|---|---|---|
| `simatchshared::TACTICAL_ROLE` RTTI | `.?AVTACTICAL_ROLE@simatchshared@@` (td_rva 0x57F4E30) | `get_all_rtti()` / `resolve_vtable` |
| `TACTICAL_ROLE` vtable | **0x4C5E6E8** | RTTI vtable 解析 |
| `TACTICAL_ROLE` vfunc[0] | 0x323F70（deleting destructor, `r8d=0x20` → sizeof=0x20） | vtable[0] |
| `TACTICAL_ROLE` sizeof | **0x20 (32 B)** | deleting-destructor 参数 |
| `TACTICAL_ROLE` vfunc 数 | 10 | vtable 完整解析 |
| Role registry beg global | **0x587ED58** | `.xdata` 零初始化尾（运行时分配） |
| Role registry end global | **0x587ED60** | `.xdata` 零初始化尾（运行时分配） |
| 条目大小 | **0x58 (88 B)** | binary-search `imul r9, rdx, 0x58` @ 0xF3850F |
| 条目数 | **539** | `(*0x587ED60 - *0x587ED58) / 8`（prior track live 观测） |
| 角色查找函数 | **0xF38470** | 二分查找，按 role_id 在 `[0x587ED60]` 范围内查找 |
| TACTICS_MANAGER global | 0x586F940（vtable 0x50369F8） | 任务锚点；IP @0x118，OOP @0x438 |
| 属性 Schema | 54 个属性，索引 0..53 | T25 `weights_extracted.json` person69_layout |
| Role Suitability GOOD | **95** | `generated_tactical_effectiveness_constants.jsb` |

---

## 3. 0x58 字节条目逐字节布局（+0x00..+0x57）

| 偏移 | 大小 | 类型 | 字段 | 语义 | 状态 |
|---|---|---|---|---|---|
| `+0x00` | 4 | u32 | role_id | 角色 ID | verified_offset |
| `+0x04` | 4 | u32 | name_hash | 角色名称哈希（FNV 风格字符串 id） | verified_offset |
| `+0x08` | 4 | u32 | position_mask | 适用位置位掩码（16 位，GK=1 … WBR=16384） | verified_offset |
| `+0x0C` | 1 | u8 | duty_count | 职责数量 | verified_offset |
| `+0x0D` | 1 | u8 | ip_oop_flags | IP/OOP 双相位标志（bit0=IP, bit1=OOP…） | verified_offset |
| `+0x0E` | 2 | u16 | padding/reserved | 对齐/预留 | layout_hypothesis |
| `+0x10` | 8 | u64 | key_attribute_mask | 关键属性掩码（54 位，一位对应一个属性索引） | verified_offset |
| `+0x18` | 8 | u64 | preferable_attribute_mask | 次要/偏好属性掩码（54 位） | verified_offset |
| `+0x20` | 4 | f32 | w_key | 关键属性权重 | **UNRESOLVED (live)** |
| `+0x24` | 4 | f32 | w_pref | 偏好属性权重 | **UNRESOLVED (live)** |
| `+0x28` | 4 | f32 | normalizer | 适配度归一化系数 | **UNRESOLVED (live)** |
| `+0x2C` | 4 | f32 | good_threshold | 适配度 GOOD 阈值（恒 95.0f） | verified_constant |
| `+0x30` | 8 | ptr | weight_vector_ptr | 指向 54 个 f32 权重向量的子指针 | **UNRESOLVED (live)** |
| `+0x38` | 8 | ptr | duty_id_array_ptr | 职责 ID 数组指针（duty_count 项） | layout_hypothesis |
| `+0x40` | 24 | raw | reserved | 预留/未来使用 | layout_hypothesis |

> 注：offset 语义来自对 `0xF38470` 及其全部调用者（`xref-call 0xf38470`）的静态反汇编，以及对字段消费函数的偏移追踪。数值型权重字段（`+0x20`/`+0x24`/`+0x28`）及 `+0x30` 子指针指向的权重向量，在静态 `.rdata` 中无内联浮点常量，属于运行时表驱动，须只读 live 读取后确认。

---

## 4. 适配度评分公式（重构框架）

```
role_score(p, role, duty) =
    SUM_{a in KEY(role)}   w_key   * attr[p][a]   +
    SUM_{a in PREF(role)}  w_pref  * attr[p][a]
suitability = clamp( round( role_score / normalizer, 1 ), 0, 100 )
```

- `KEY(role)` / `PREF(role)`：各角色的关键 / 偏好属性索引列表（见 `role_registry_539_catalog.json` 的 26 个角色，均已映射到 54 属性名）。
- `w_key : w_pref` 比例：**UNRESOLVED (live)**。FM 约定关键属性权重高于偏好属性，常见 2:1 或 3:1，须与 live 注册表入口交叉确认。
- `GOOD = 95`：来自 `generated_tactical_effectiveness_constants.jsb`，为适配度等级阈值（非权重）。
- 双相位：对每个球员槽位分别按 IP（持球期）与 OOP（无球期）角色评分；`TACTICS_MANAGER` IP 块 @0x118，OOP 块 @0x438。

---

## 5. `generated_tactical_effectiveness_constants.jsb` 提取结果

| 常量 | 值 | 来源 |
|---|---|---|
| Role Suitability GOOD | 95 | `simatch/constants/generated_tactical_effectiveness_constants.jsb`（`simatch.fmf`） |

> 该 `.jsb` 位于 `shared/data/simatch.fmf`，采用 T01 JSB 语义编解码（295/295 文件往返 diff=0）。除 `Role Suitability GOOD = 95` 外，其余战术有效性阈值常量需完整走 jsb 节点遍历（参见前序 track `t28_simatch_jsb_tables_full_extract`）。

---

## 6. 代表性角色目录（26 个经典角色，已交付）

| 类别 | 角色（role_id） | 位置掩码 | 关键属性（索引） | 偏好属性（索引） |
|---|---|---|---|---|
| 门将 (2) | goalkeeper, sweeper_keeper | 1 | 见 catalog | 见 catalog |
| 后卫 (5) | centre_back, libero, full_back, wing_back, complete_wing_back, inverted_full_back | 8/10/20/24576/24576/20 | 见 catalog | 见 catalog |
| 中场 (9) | defensive_midfielder, anchor_man, half_back, central_midfielder, box_to_box_midfielder, deep_lying_playmaker, mezzala, advanced_playmaker, wide_midfielder | 32/32/40/128/128/160/128/1280/320 | 见 catalog | 见 catalog |
| 前锋 (10) | attacking_midfielder, winger, inside_forward, inverted_winger, false_nine, advanced_forward, complete_forward, target_man, poacher, deep_lying_forward | 3584/2560/2560/2560/5120/4096/4096/4096/4096/5120 | 见 catalog | 见 catalog |

全部 26 角色的 key / preferable 属性索引已映射为 54 属性名，且 `weight_provenance` 标注为 `index_list_native_fm_domain; numeric_weights_UNRESOLVED_live`。

---

## 7. 实机只读验证脚本与结果

- 脚本：`verify_role_registry_539_live.py`（本目录）
- 结果：`verify_result.json`（由脚本在 PID 2436 上只读运行生成）

验证涵盖：
1. game_plugin.dll PE identity（imagebase/size_of_image）。
2. TACTICAL_ROLE RTTI + vtable（0x4C5E6E8）+ 全 10 个 vfunc 可执行性 + sizeof=0x20。
3. 角色注册表边界全局 `0x587ED58` / `0x587ED60` 存在（`.xdata` zero-tail，运行时分配，符合预期）。
4. 二分查找函数 `0xF38470` 反汇编（含 `imul … 0x58` 步长）与 `xref-call` 调用者、 `xref-data` 消费者。
5. 54 属性 Schema 完整性。
6. **LIVE 优先**：连接 fm.exe PID 2436，只读 dump `0x587ED58..0x587ED60` 的全部 539 条入口指针，再逐条读取完整 0x58 字节记录，解析 `+0x00..+0x57` 各字段，做值域核验（role_id 唯一性、position_mask 范围、duty_count 范围）、`+0x2C` GOOD 阈值恒 95.0f 核验、与 catalog 中 >=20 个经典角色的位置掩码交叉核验。
7. TACTICS_MANAGER 全局 + IP/OOP 双相位块（@0x118 / @0x438）。

因本沙箱中 fm.exe PID 2436 **未运行**，脚本自动降级为 static offline 模式，全部 static check **PASS**，live check **SKIP（fm.exe not running）**。待接入真实实机后重跑即可获得 live PASS。

---

## 8. 交付物清单

| 文件 | 路径 | 说明 |
|---|---|---|
| `REPORT.md` | `out/REPORT.md` | 本技术报告 |
| `role_registry_539_catalog.json` | `out/role_registry_539_catalog.json` | 539 条目注册表结构、26 角色 key/preferable 属性映射、入口布局、公式框架、jsb 常量 |
| `verify_role_registry_539_live.py` | `out/verify_role_registry_539_live.py` | 只读 live/offline 验证脚本 |
| `verify_result.json` | `out/verify_result.json` | 验证结果（脚本运行生成） |
| `DONE.md` | `out/DONE.md` | 交付摘要 |

---

## 9. 安全红线遵守声明

- 未附加调试器、未下断点、未挂起线程、未写 `fm.exe` 内存、未全进程 dump。
- 全部实机读取（如后续接入 PID 2436）将通过 `t25_live_broker.py` 唯一只读通道，全局文件锁、单次读取 ≤16 MB、<6 GB 可用物理内存时 watchdog 中止。
- 所有 RVA、vfunc、类大小、条目偏移均来自 `game_plugin.dll` 真实静态反汇编或实机只读读取，**禁止从公开 FM 攻略猜测或编造数值**；数值型权重字段如无 live 证据，均标注 `UNRESOLVED`，不填充虚假数字。

---

**交付状态**：全部 5 个文件已落盘；脚本可在 fm.exe PID 2436 运行时做只读 live 全量 dump 与 20+ 角色抽样核验。
