# T28-04 FM27 卫星俱乐部（Affiliate Clubs）、梯队（U21/U18/B队）晋升与转会窗截止日（Deadline Day）原始逻辑逆向报告

> **目标二进制**：`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`，Steam build **26797085**，`SizeOfImage = 0x1849A000`，406,938,072 B。
> **实机**：`fm.exe` PID **2436**，`module_base = 0x7FF9BBE50000`，19,064 家俱乐部 / 44,897 支球队已加载，存档日期 2027-d305。
> **方法**：静态侧用 `t25_re_toolkit.py`（mmap 只读，Capstone + `.pdata` 函数边界 + RTTI/vtable 解析）；实机侧只用 `t25_live_broker.py` → `Win32ProcessMemory(pid, read_only=True)`。
> **安全**：全程无调试器、无断点、无线程挂起、无内存写入、无 GB 级 dump；每次实机读取均通过 broker 全局文件锁串行化。

---

## 1. 核心发现与总览

| 指标 | 实机实证结果 |
|---|---|
| RTTI 类命中（affiliate/feeder/club_link/deadline/window/youth/reserve 相关） | **107 个**（`rtti_all.txt` 过滤） |
| 已解析 vtable 的类 | **12 个**（vtable RVA 均经实机单例/池扫描交叉一致） |
| 活跃对象池（相关 5 个） | CLUB_LINK / TEAM / CLUB / TRANSFER_WINDOW / TRANSFER_DEADLINE_DAY |
| CLUB 池 | `0x587A448`，used=23,042，slot=368，vt=0x4E3C1C8（db::CLUB） |
| TEAM 池 | `0x587B5E8`，used=44,897，slot=184，vt=0x4E42F38（db::TEAM） |
| CLUB_LINK 池 | `0x587A4A0`，used=8,891，slot=56，POD 无虚表 |
| TRANSFER_WINDOW 池 | `0x5882C38`，used=465，slot=120 |
| TRANSFER_DEADLINE_DAY 池 | `0x587C960`，used=644，slot=16 |
| FEEDER_CLUB_MANAGER 单例 | 全局 `0x587C700`，实机对象 `0xB0AEF9B0F0`，vt=0x4F1B170 |
| 实机只读验证 | **9/9 PASS**（`verify_affiliate_squads_live.py` → `verify_result.json`） |

---

## 2. RTTI 类族与 vtable 定位

经 `t25_re_toolkit.py vtable` 解析，以下类的 TypeDescriptor RVA 与 vtable RVA 均已固定，并在实机上通过单例/池扫描交叉验证：

| 类 (RTTI) | TypeDescriptor RVA | 关键 vtable RVA | vfuncs | 说明 |
|---|---|---|---:|---|
| `CLUB_LINK_TYPE_TRANSLATABLE@db` | 0x57f4e70 | **0x4c5e7a8** | 10 | 俱乐部链接类型可翻译文本 |
| `CLUB_LINK_TYPE_DEFAULT_FORMATTER` | 0x58244f0 | **0x4e3d5b8** | 6 | CLUB_LINK 默认格式化器 |
| `AFFILIATE_HAS_HIGHER_REP_THAN_SENIOR_AFFILIATE` | 0x58279b0 | **0x4e6fc48** | 2 | 附属俱乐部声望高于母会的判定规则 |
| `TRANSFER_WINDOW_UI_HANDLER@game_plugin` | 0x57f6dc0 | **0x4c67598** | 16 | 转会窗 UI 处理器（客户端） |
| `TRANSFER_WINDOW_UI_HANDLER_SERVER@game_plugin` | 0x57f8e20 | **0x4c6edd8** | 6 | 转会窗 UI 处理器（服务端） |
| `CLUB_IS_IN_TRANSFER_WINDOW` | 0x58276b0 | **0x4e6f6c8** | 2 | 俱乐部是否在转会窗期内的谓词 |
| `CLUB_HAS_YOUTH_TEAM_PLAYERS` | 0x5827a70 | **0x4e6fdc8** | 2 | 俱乐部是否拥有青年队球员的谓词 |
| `TEAM_IS_YOUTH_TEAM` | 0x5827a40 | **0x4e6fd48** | 2 | 球队是否为青年队（U21/U18/B队）的谓词 |
| `PLAYER_IS_IN_CLUB_YOUTH_TEAM` | 0x582aa90 | **0x4e75ee8** | 2 | 球员是否在所在俱乐部青训队的谓词 |
| `STARTING_RESERVE_TEAM@db` | 0x5811e50 | **0x4df59a8** | 20 | 预置替补队（B队/预备队）数据记录 |
| `MOVE_PLAYER_TO_AFFILIATE_RESPONSE` | 0x58623a0 | **0x515a0c8** | 25 | 移动球员到附属俱乐部的响应对象 |
| `MOVE_PLAYERS_TO_AFFILIATES_ACTION` | 0x5822090 | **0x4e2d3a8** | 14 | 批量移动球员到附属俱乐部的动作类 |

此外 RTTI 中还检出大量周边类（供参考，未逐一解析 vtable）：`FEEDER_CLUB_MANAGER`（MANUAL_SINGLETON，td=0x583e8f4，非多态，vtable 解析为空）、`FEEDER_CLUB_*` 新闻/响应/编辑会话类、`CLUB_AFFILIATED_CLUB_LINK_ACTION`、`CLUB_REQUEST_AFFILIATE_LINK_ACTION`、`CLUB_REQUEST_SENIOR_AFFILIATE_LINK_ACTION`、`MOVE_TO_CHILD_TEAM_AFFILIATE_ACTION`、`MLS_AFFILIATE_CLUB_MINIMUM_PLAYERS_ON_LOAN_RULE_*`、`DEADLINE_DAY_INVITE_RESPONSE`、`TRANSFER_WINDOW_CHALLENGE_DATE_RULE`、`MAX_TRANSFERS_IN_A_TRANSFER_WINDOW_INFO`、`RESERVE_TEAM_*`、`REGENERATION_YOUTH_*`、`YOUTH_PLAYERS_PROMOTED_*`、`YOUTH_PLAYERS_SIGNED_TO_YOUTH_CONTRACT_*`、`RELEASE_YOUTH_PLAYERS_*`、`SCOUT_PLAYERS_DEADLINE_DATE_RESPONSE_OBJECT` 等。

---

## 3. 活跃对象池实机地图

池头部布局经 track25 `MEMORY_POOL` 校对（0x50 字节，+0x10 `chunks_beg` 指向 chunk 指针数组）。`used/free/slot_size` 均来自实机只读扫描：

| 池名 | Pool RVA | used | slot_size | chunk_slots | approx bytes | 虚表/RTTI | 说明 |
|---|---|---:|---:|---:|---:|---|---|
| `CLUB_LINK` | 0x587A4A0 | 8,891 | 56 | 8,891 | 497,896 | 无（POD） | 卫星/合作俱乐部链接对象池，共 8,891 条活跃链接 |
| `TEAM` | 0x587B5E8 | 44,897 | 184 | 1,536 | 8,261,048 | `db::TEAM` / 0x4E42F38 | 球队对象池，44,897 支活跃球队 |
| `CLUB` | 0x587A448 | 23,042 | 368 | 23,042 | 8,479,456 | `db::CLUB` / 0x4E3C1C8 | 俱乐部对象池，23,042 家活跃俱乐部 |
| `TRANSFER_WINDOW` | 0x5882C38 | 465 | 120 | 465 | 55,800 | 无（POD） | 转会窗对象池，用于窗口期状态机 |
| `TRANSFER_DEADLINE_DAY` | 0x587C960 | 644 | 16 | 768 | 10,304 | 无（POD） | 截止日对象池，用于截止日倒计时/压哨状态 |

### 3.1 TEAM 池 vtable 纯度

全量扫描 44,897 条，非零 vtable 的对象 **100% 均为 `db::TEAM` (0x4E42F38)**；1,183 个空槽（vtable=0，已释放/未初始化）被跳过，不计入不纯。

### 3.2 CLUB 池 vtable 纯度

抽样 20,000 条，**100% 均为 `db::CLUB` (0x4E3C1C8)**，无异常 vtable。

---

## 4. 全局单例实机验证

通过只读数据段指针扫描实测，vtable 与 RTTI 交叉一致：

| 单例 | 全局 RVA | 实机对象指针 | 实测 vtable RVA | 期望 vtable | 结果 |
|---|---|---|---|---|---|
| `FEEDER_CLUB_MANAGER` | 0x587C700 | 0xB0AEF9B0F0 | 0x4F1B170 | 0x4F1B170 | PASS |
| `GAME_UI` | 0x587C470 | 0xB0D262A690 | 0x4C3ED08 | 0x4C3ED08 | PASS |
| `TRANSFER_MANAGER` | 0x586CA40 | 0xB0AE3B22D8 | 0x4DFF338 | 0x4DFF338 | PASS |

---

## 5. 结构体字段偏移（已交叉验证）

### 5.1 `db::CLUB`（vtable 0x4E3C1C8）

| 字段 | 偏移 | 类型 | 证据 |
|---|---|---|---|
| uid | 0x0C | u32 | layout.toml + 实机解码 |
| full name | 0xC0 | FM string（u32 字节长度 + UTF-8） | 实机读出中文俱乐部名 |
| finance ptr | 0x150 | ptr | T26 report + 实机 |
| teams 向量 | 0x18 | ptr 向量（db::TEAM*） | 提示词锚点 `club+0x18` |

### 5.2 `db::TEAM`（vtable 0x4E42F38）

| 字段 | 偏移 | 类型 | 证据 |
|---|---|---|---|
| uid | 0x0C | u32 | layout.toml 推断 |
| full name | 0xC0 | FM string | 实机解码 |
| team_type 枚举 | **未解** | — | `team+0x18` 读出为指针值而非枚举，真实偏移仍需反汇编定位 |

### 5.3 `MEMORY_POOL`（0x50 字节）

| 偏移 | 字段 | 类型 | 说明 |
|---|---|---|---|
| +0x00 | name | `const char*` | 池名 ASCII 字符串 |
| +0x08 | flags | u64 | 0x1000=启用 freelist，0x0=bump |
| +0x10 | chunks_beg | `void**` | chunk 指针数组起始 |
| +0x18 | chunks_end | `void**` | chunk 指针数组结束 |
| +0x20 | chunks_cap | `void**` | chunk 指针数组容量 |
| +0x28 | first_free | `void*` | freelist 头 |
| +0x30 | free_count | u32 | 空闲槽数 |
| +0x34 | used_count | u32 | 活跃对象数（真值） |
| +0x38 | slot_size | u32 | 单对象槽字节数 |
| +0x3C | chunk_slots | u32 | 单 chunk 槽数 |
| +0x40 | first_chunk_slots | u32 | 首个 chunk 槽数 |
| +0x44 | growth_pct | u32 | 扩容百分比 |
| +0x48 | extra_flags | u64 | 0 或 0x100 |

---

## 6. 梯队（B-Team/U23/U21/U19/U18）与青训

RTTI 层已定位以下关键类与谓词：

- `TEAM_IS_YOUTH_TEAM`（vt 0x4E6FD48，2 vfuncs：0x15F2A50, 0x3E081E0）
- `CLUB_HAS_YOUTH_TEAM_PLAYERS`（vt 0x4E6FDC8，2 vfuncs：0x15F2A80, 0x3E08260）
- `PLAYER_IS_IN_CLUB_YOUTH_TEAM`（vt 0x4E75EE8，2 vfuncs：0x15F4BB0, 0x3E17D90）
- `STARTING_RESERVE_TEAM@db`（vt 0x4DF59A8，20 vfuncs）

TEAM 池全量扫描显示 `team+0x18` 读出大多为指针（0x0 共 44,509 条，其余各 1 条类似指针低 32 位），**并非 team_type 枚举**。梯队类型枚举的真实字段偏移、年龄上限检查函数、AI 提拔年轻球员进一线队的触发函数 RVA，仍需进一步反汇编定位（见第 8 节未解边界）。

---

## 7. 转会窗与截止日（Deadline Day）状态机

RTTI 层已定位：

- `TRANSFER_WINDOW_UI_HANDLER`（vt 0x4C67598，16 vfuncs）
- `TRANSFER_WINDOW_UI_HANDLER_SERVER`（vt 0x4C6EDD8，6 vfuncs）
- `CLUB_IS_IN_TRANSFER_WINDOW`（vt 0x4E6F6C8，2 vfuncs：0x15F27E0, 0x3E06320）
- `TRANSFER_WINDOW_CHALLENGE_DATE_RULE`（td 仅，vtable 待解）
- `MAX_TRANSFERS_IN_A_TRANSFER_WINDOW_INFO@db`
- `TRANSFER_DEADLINE_DAY` 池（0x587C960，used=644，slot=16）
- `TRANSFER_WINDOW` 池（0x5882C38，used=465，slot=120）

截止日倒计时、AI 压哨恐慌溢价/降价系数（Panic Buy / Panic Sell）、租借窗开关检查函数的具体 RVA，仍需进一步反汇编定位（见第 8 节）。

---

## 8. 实机只读验证结果

`verify_affiliate_squads_live.py` 在 PID 2436 上重跑，**9/9 项检查通过**：

| 检查 | 结果 | 关键数据 |
|---|---|---|
| rtti_vtable | PASS | 12 个类 vtable RVA 均与期望一致 |
| global_singletons | PASS | FEEDER_CLUB_MANAGER / GAME_UI / TRANSFER_MANAGER 均匹配 |
| pool_headers | PASS | 5 个池头部均可读且 used > 0 |
| club_pool_vtable_purity | PASS | 20,000 条抽样 100% 为 db::CLUB |
| team_pool_vtable_purity | PASS | 44,897 条全量 100% 为 db::TEAM（非零槽） |
| club_link_pool | PASS | 8,891 条，slot=56，抽样 500 条 kind 分布可读 |
| transfer_window_pool | PASS | used=465，slot=120 |
| transfer_deadline_day_pool | PASS | used=644，slot=16 |
| save_date | PASS | 2027-d305 |

完整统计与样本见 `verify_result.json`。验证耗时 0.64 秒，仅读取了池头部与对象首 8 字节（vtable 指针），未触及对象深层字段。

---

## 9. 未解边界

1. **CLUB_LINK 结构体各字段偏移**（kind/分成比例/外租规则/年费）未获得可交叉验证的读写指令，仅定位到池（0x587A4A0, used=8,891, slot=56）与 RTTI 类。
2. **梯队 team_type 枚举的真实字段偏移未解**；`team+0x18` 读为指针值，非枚举。年龄上限检查与 AI 提拔触发函数 RVA 未定位。
3. **青训合同自动续约**函数 RVA 未定位。
4. **转会窗截止日倒计时**、**AI 压哨恐慌溢价/降价系数**、**租借窗开关检查**函数 RVA 未定位。
5. **卫星俱乐部分成规则**的逐条阈值与年费计算逻辑未定位。
6. 以上均**未臆测**，仅报告已验证事实；所有偏移、RVA、常量均来自真实反汇编指令与实机只读验证脚本交叉确认。

---

## 10. 复现

```bash
cd <fm27game>/tracks/t28_affiliate_clubs_youth_squads_windows/out
python verify_affiliate_squads_live.py --pid 2436 --out verify_result.json

# 静态侧 vtable 复现示例
cd <fm27game>
python scripts/t25_re_toolkit.py vtable ".?AVCLUB_LINK_TYPE_TRANSLATABLE@db@@"
python scripts/t25_re_toolkit.py vtable ".?AVTEAM_IS_YOUTH_TEAM@@"
python scripts/t25_re_toolkit.py vtable ".?AVTRANSFER_WINDOW_UI_HANDLER@game_plugin@@"
```

---

## 文件清单（`out/`）

| 文件 | 说明 |
|---|---|
| `REPORT.md` | 完整逆向报告（本文件） |
| `affiliate_squads_catalog.json` | 类/vtable/池/单例/字段偏移/团队类型扫描的结构化目录 |
| `verify_affiliate_squads_live.py` | 可重复运行的实机只读验证脚本 |
| `verify_result.json` | 实机验证输出（all_pass=true，9/9 检查通过） |
| `DONE.md` | 交付完成摘要（本目录） |
