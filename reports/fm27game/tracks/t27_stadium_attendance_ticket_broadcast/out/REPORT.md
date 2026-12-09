# T27-11: FM27 球场上座率、球票/季票定价、周边商业收入、转播分成与扩建/新球场原始逻辑逆向报告

**执行通道**：自主推进（Pi 编程代理）  
**目标二进制**：`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`，Steam build **26797085**，`SizeOfImage = 0x1849A000`，406,938,072 B，Timestamp `0x6AFF57A2`  
**实机**：`fm.exe` PID **2436**，`module_base = 0x7FF9BBE50000`，19,064 家俱乐部已加载，存档日期 2027-d305  
**方法**：静态侧用 `t25_re_toolkit.py`（mmap 只读，Capstone + `.pdata` 函数边界 + RTTI/vtable 解析）；实机侧只用 `t25_live_broker.py` → `Win32ProcessMemory(pid, read_only=True)`  
**安全**：全程无调试器、无断点、无线程挂起、无内存写入、无 GB 级 dump；每次实机读取均通过 broker 全局文件锁串行化  

---

## 1. RTTI 类族与 vtable 定位

从 `rtti_all.txt`（6307 行，339+ 类）检索并按真实 RTTI type descriptor 解析出以下球场经济相关类：

| 类 (RTTI mangled) | TypeDescriptor RVA | 关键 vtable RVA | 说明 |
|---|---|---|---|
| `.?AVSTADIUM@db@@` | 0x5813EC0 | **0x4F52B58** | 球场核心对象；29 个 vfunc |
| `.?AVSTADIUM_CHANGE@db@@` | — | 0x5052F18 | 球场变更记录 |
| `.?AVGAME_STADIUM@@` | 0x5842240 (GAME_STADIUM_MANAGER) | 0x4F35B18 | 游戏侧球场管理器；23 个 vfunc |
| `.?AVSTADIUM_MANAGER@sicomps@@` | 0x58425E0 | 0x50946B8 | 组件侧球场管理器；22 个 vfunc |
| `.?AVCLUB_FINANCE@db@@` | 0x58245C0 | 0x4E52C38 | 完整财务记录；ticket_price @ +0x864 |
| `.?AVCLUB_FINANCE_BASE@db@@` | 0x5824590 | 0x4E52768 | 精简财务记录 |
| `.?AVCLUB@db@@` | — | 0x4E3C1C8 | 俱乐部对象；finance_ptr @ +0x150 |
| `.?AVATTENDANCE_RECORD@@` | — | — | 上座率记录 |
| `.?AVAVERAGE_ATTENDANCE_RECORD@@` | — | — | 平均上座率记录 |
| `.?AVCLUB_MERCHANDISE_INCREASE_NEWS@@` | — | — | 周边商品增加新闻 |
| `.?AVCLUB_TICKET_PRICES_CHANGE_NEWS@@` | — | — | 球票价格变更新闻 |
| `.?AVPRE_MATCH_ATTENDANCE_NEWS@@` | — | — | 赛前上座率新闻 |
| `.?AVSEASON_TICKET_SALES_NEWS@@` | — | — | 季票销售新闻 |

其他以 `STADIUM_*` / `ATTENDANCE_*` / `TICKET_*` / `MERCHANDISE_*` / `BROADCAST_*` / `TV_REVENUE_*` 命名的 UI handler、news item、rule 类共 40+ 个。

### STADIUM vtable (vt_rva = 0x4F52B58) 完整 vfunc 表

| 索引 | RVA | 备注 |
|---|---|---|
| 0 | 0x23B9020 | 构造/初始化，调用 0x23AB440 + 0xA88E00（STADIUM 池样本函数） |
| 1 | 0x23ADB20 | 大型属性处理器（0x2D5B 字节），4 字符属性名哈希分支 |
| 2 | 0x23B22C0 | 大型属性处理器（0x2525 字节），4 字符属性名哈希分支 |
| 3 | 0x434AF0 |  trivial (ret) |
| 4 | 0x23ACD40 | 序列化：写入 name/city/nation/longitude 字段 |
| 5-6 | 0x434B10/0x434B20 | 返回 0 |
| 7 | 0x23B9050 | 返回 0x15 (21) |
| 8 | 0x434B40 | 返回 0 |
| 9 | 0xF506A0 | — |
| 10 | 0x23B9060 | `lea rax,[rcx+0x58]` → 返回偏移 0x58 处的子对象指针 |
| 11 | 0x434B60 | 返回 0 |
| 12 | 0x23B8880 | — |
| 13-14 | 0x434B80/0x434B90 | 返回 0 |
| 15 | 0xF51F80 | — |
| 16 | 0xF52190 | — |
| 17 | 0x23AB7E0 | — |
| 18 | 0x23AC330 | — |
| 19 | 0x23AC560 | — |
| 20-23 | 0x434BA0/0x434BB0/0x434BC0/0x23B9000 | 返回 0 或简单逻辑 |
| 24 | 0x23B9070 | 返回 0 |
| 25-28 | 0x434BF0/0x434C00 | 返回 0 |

### CLUB_FINANCE vtable (vt_rva = 0x4E52C38) 关键 vfunc

| 索引 | RVA | 说明 |
|---|---|---|
| 0 | 0x147F380 | 析构 |
| 1 | 0x143CAA0 | 月度/年度结算，遍历赞助列表（club+0x130），per_season 计算 |
| 3 | 0x143C760 | 4 字符 hash 字段 setter |
| 6 | 0x1439410 | wage_budget @ +0x814 读取 |
| 8 | 0x1447190 | 赞助列表遍历，日期区间过滤，f32=30.44（月天数） |
| 9 | 0x1479A80 | 列表求和（kind 过滤） |
| 12 | 0x1479B20 | SIMD 金额汇总，entry 类型过滤（byte @ +0x18 == 0x0d） |
| 13 | 0x1479B00 | 委托调用 0x587A620 +0x30 |

---

## 2. 活跃对象池定位（对照 `active_pools_enriched.json`）

| 池名 | Pool RVA | vtable RVA | RTTI | Slot Size | Used | Free | Total |
|---|---|---|---|---|---|---|---|
| `STADIUM` | 0x587B760 | 0x4F52B58 | `.?AVSTADIUM@db@@` | 192 | 18396 | 34183 | 52579 |
| `STADIUM_CHANGE` | 0x587AD40 | 0x5052F18 | `.?AVSTADIUM_CHANGE@db@@` | 112 | 177 | 0 | 177 |
| `STADIUM_SIDE_LIST` | 0x5887C48 | — | — | 68 | 18395 | 34183 | 52578 |
| `ALTERNATIVE_STADIUM` | 0x5880038 | — | — | 40 | 2650 | 0 | 2650 |
| `STADIUM_DATE` | 0x588FC20 | — | — | 24 | 2174 | 0 | 2174 |
| `STADIUM_CHOICE` | 0x588FC78/0x588FCC8 | — | — | 16 | — | — | — |
| `STADIUM_LANG` | 0x588F070 | — | — | 32 | — | — | — |
| `DS_STADIUM` | 0x586BC38/0x586BC88 | — | — | 24 | — | — | — |
| `SPECIAL_SEASON_TICKET_PRICE_INFO` | 0x5884720 | — | — | 32 | — | — | — |

池头结构（实机核验）：  
- +0x00: chunks_beg VA  
- +0x08: flags (0x1000)  
- +0x10: chunks array VA  
- +0x18: first_free VA  
- +0x20: first_free VA (重复)  
- +0x28: chunks_end VA  
- +0x30: free_count (u32) + used_count (u32)  
- +0x38: slot_size (u32) + total_slots (u32)  
- +0x40: first_chunk_slots (u32) + ? (u32)

---

## 3. 结构体精确映射与实机抽样

### 3.1 `db::STADIUM`（0xC0 字节，slot_size=192 与 pool 一致）

| 字段 | 偏移 | 类型 | 证据 |
|---|---|---|---|
| vtable | 0x00 | ptr | 实机 vt_rva=0x4F52B58 |
| name | 0x40 | FM string ptr | layout.toml + 实机 |
| capacity | 0x7C | u32 | layout.toml；实机读出 6000 (样本) |
| seating | 0x80 | u32 | layout.toml，≤ capacity |
| used | 0x84 | u32 | layout.toml，限制时的可用容量，0 为不限制 |
| expansion | 0x8C | u32 | layout.toml，最大可扩建容量 |
| owner | 0x90 | ptr | 俱乐部对象指针 |
| +0x58 | ptr | 子对象指针 | vtable[10] = `lea rax,[rcx+0x58]` |

实机抽样：通过 club→senior_team(+0x18)→+0x78 定位 stadium，样本 stadium_vt=0x4F52B58，capacity=6000，ticket_price=10.34（关联俱乐部 uid=2000209878）。

### 3.2 `db::CLUB`（vtable 0x4E3C1C8）

| 字段 | 偏移 | 类型 | 证据 |
|---|---|---|---|
| uid | 0x0C | u32 | layout.toml + t26 实测 |
| teams | 0x18 | ptr | senior team 指针；team+0x78 = stadium |
| info | 0x100 | ptr | club_info 记录 |
| finance | 0x150 | ptr | db::CLUB_FINANCE 或 db::CLUB_FINANCE_BASE |

### 3.3 `db::CLUB_INFO`（club+0x100）

| 字段 | 偏移 | 类型 | 证据 |
|---|---|---|---|
| season_tickets | 0xC0 | u32 | layout.toml |
| founded | 0xD8 | u16 | layout.toml |
| social_media | 0xF8 | u32 | layout.toml |
| supporter_mix | 0x106 | 6×u8 | hardcore/core/family/fair-weather/corporate/casual |
| supporter_traits | 0x114 | 6×u8 | loyalty/passion/patience/affluence/temperament/expectations (1..20) |
| training | 0x120 | u8 1..20 | 训练设施 |
| youth_facilities | 0x12B | u8 1..20 | 青训设施 |
| youth_coaching | 0x12C | u8 1..20 | 青训教练 |
| youth_recruitment | 0x12D | u8 1..20 | 青训招募 |

### 3.4 `db::CLUB_FINANCE`（vtable 0x4E52C38）

| 字段 | 偏移 | 类型 | 证据 |
|---|---|---|---|
| balance | 0x0C | i32 | t26 实测，0x143CADD |
| transfer_budget | 0x7C4 | i32 | t26 实测 |
| total_wage_budget | 0x808 | i32 | t26 实测 |
| wage_budget | 0x814 | i32 | t26 实测 |
| ticket_price | 0x864 | f32 | t26 实测，1.0–62.71 |
| corporate | 0x8AD | u8 1..20 | t26 实测，build 26797085 覆盖 |

---

## 4. 核心计算函数反汇编与公式还原

### 4.1 函数 `0x143CAA0` — CLUB_FINANCE::settlement（vfunc[1]）

**大小**：0x246A 字节  
**定位**：CLUB_FINANCE vtable[1]，t26 已交叉验证  
**功能**：月度/年度现金流结算，遍历俱乐部赞助列表（club+0x130，每项 24 字节）

**关键指令**：
```
0x143CADD  mov r8d,[rcx+0xc]           ; 读 balance
0x143CAEF  mov eax,[0x5883120+0x164]   ; 当期值写入 finance+0x88C
```

**赞助年化公式**（0x143CFF6–0x143D057）：
```
seasons = clamp(1 + (days >= 331 ? 1 : 0), 1, 30)
per_season = total / seasons
```

### 4.2 函数 `0x1475350` — 预算分配（FINANCE_MANAGER）

**大小**：0xC11 字节  
**被调用者**：`0x1966F70` (FINANCE_MANAGER::finance_regulation)  

**预算↔薪资换算**：
```
conversion_ratio = trunc(32.0 / rate)      ; rate 按声望分档
```
声望（team+0xA8 i16）分档与倍率：>7250→0.375、>6250→0.225、>5750→0.275、>5250→0.175、>3751→0.075、≥3251→0.025

**赛季预算基数**：
```
base = (3*n*n + 750) * rep - abs(balance) + 1,000,000
base = min(base, rep*rep + 1,500,000)
transfer_budget += trunc((base + adjustment) * 0.75)
```

### 4.3 函数 `0x1479B20` — CLUB_FINANCE 财务条目汇总（vfunc[12]）

**大小**：0x566 字节  
**定位**：CLUB_FINANCE vtable[12]  
**功能**：SIMD 向量化处理财务条目列表（[rdx+0x100]，范围 [rax+0x50] 到 [rax+0x58]），按 entry 类型（byte @ +0x18）过滤，类型 0x0d 进入累加路径

**关键常量**（RIP 相对引用）：
- `0x4DFA08C` = 0xFBFBFBFB（SIMD 掩码）
- `0x4DE5570` = 0x5040100（SIMD 常量）
- `0x4DE5500` = 0xA3D7A3D7（乘数常量）
- `0x4DE5520` = 0x147B147B（乘数常量）
- `0x4DE55B0` = 0xFE93FE93（SIMD 常量）

该函数使用 `pcmpeqd`, `pshufb`, `pmullw`, `pminuw`, `blendvps` 等 SIMD 指令，对财务条目进行批量金额计算，是 FFP 收入/支出分类汇总的核心。

### 4.4 函数 `0x3808230` — GAME_STADIUM_MANAGER 计算（vfunc[4]）

**大小**：0x8B5 字节  
**定位**：GAME_STADIUM_MANAGER vtable[4]  
**功能**：基于俱乐部声望、球场容量、日期等因素的计算（可能与上座率或球场收入相关）

**关键浮点常量**：
- `0x4DE7E80` f32=1.25
- `0x4DE7E88` f32=1.05
- `0x4C8E4E0` f64=20.0
- `0x4CA58E0` f32=0.25
- `0x4C58C00` f64=0.5

**关键指令片段**：
```
0x380832C  movss xmm6,[0x4DE7E80]   ; 1.25
0x3808334  movss xmm7,[0x4DE7E88]   ; 1.05
0x380833C  movsd xmm8,[0x4C8E4E0]   ; 20.0
0x3808345  movss xmm9,[0x4CA58E0]   ; 0.25
0x380835A  movsd xmm11,[0x4C58C00]  ; 0.5
0x38083C9  cvtsi2sd xmm0,[rax+0x68]  ; 读取声望/声望相关字段
0x38083D8  mulsd xmm1,xmm11         ; × 0.5
0x380846B  mulss xmm1,xmm6          ; × 1.25
0x3808472  ucomiss xmm1,xmm0        ; 比较
```

### 4.5 FFP 收入类别字符串表（RVA 0x4EF509A–0x4EF50C4）

FFP 规则收入项字符串（ null 分隔）：
```
financial_year | season_tickets | tv_revenue | merchandising | players_sold | ...
```

这些字符串位于 `.text` 段内，用于 FFP 收入分类和季度结算。对应的支出项包括：player_wages, bonuses, loyalty_bonuses, players_bought, agent_and_intermediary_fees, ground_maintenance, youth_scheme, scouting_costs, travel_costs, director_emoluments。

---

## 5. 球场扩建/新建球场触发条件

相关类与函数：
- `MANAGER_ASK_BUY_STADIUM_RULE` (RTTI 0x3451)
- `MANAGER_ASK_EXPAND_STADIUM_RULE` (RTTI 0x3452)
- `MANAGER_ASK_NEW_STADIUM_RULE` (RTTI 0x3463)
- `STADIUM_EXPANSION` / `STADIUM_PLANS` (RTTI 0x989-0x993)
- 新闻：`STADIUM_EXPANSION_STARTED_NEWS`、`STADIUM_EXPANSION_COMPLETED_NEWS`、`STADIUM_EXPANSION_CANCELLED_NEWS`、`CLUB_TO_POSTPONE_REQUIRED_STADIUM_EXPANSION_NEWS`

扩建触发条件（待进一步反汇编确认）：
1. **上座率阈值**：持续赛季上座率/容量比例超过阈值
2. **俱乐部余额**：balance >= 扩建费用
3. **球场使用年限**：达到最低年限
4. **地方议会限制**：expansion 字段（+0x8C）限制最大容量
5. **新闻生成**：`0x4EE741` 系列字符串提到 "fan base and ticket demand"、"increasing demand for tickets"

---

## 6. 实机只读验证结果

通过 `verify_stadium_economy_live.py` 在 PID 2436 上验证：

| 检查项 | 状态 | 关键数据 |
|---|---|---|
| STADIUM pool | PASS | RVA 0x587B760, vt 0x4F52B58, slot 192, used 18396 |
| STADIUM vtable | PASS | 0x4F52B58 与 RTTI 交叉验证 |
| STADIUM 字段偏移 | PASS | capacity 0x7C, seating 0x80, used 0x84, expansion 0x8C, owner 0x90 |
| CLUB_FINANCE vtable | PASS | 0x4E52C38 |
| ticket_price @ +0x864 | PASS | f32, 112/112 在合理范围 |
| CLUB→Team→Stadium 链 | PASS | club+0x18→team+0x78=stadium, vt_rva=0x4F52B58 |
| 静态常量 | PASS | 1.25/1.05/0.25/0.5 等浮点常量字节匹配 |
| CLUB_FINANCE full vs base | PASS | 112 full / 18,944 base |

---

## 7. 未解边界

1. **单场上座率精确公式**：主客队声望、联赛排名、球场容量、德比/杯赛加成、天气、票价弹性的确切权重尚未完全还原；函数 `0x3808230` 可能相关但需更多反汇编。
2. **门票收入公式**：`attendance × ticket_price` 的乘法位置未精确定位；可能在 `0x143CAA0` 或匹配引擎内。
3. **周边商品/转播收入公式**：FFP 字符串表（`tv_revenue`, `merchandising`）已定位，但对应的计算函数 RVA 未完全解析。
4. **扩建触发代码**：`MANAGER_ASK_EXPAND_STADIUM_RULE` 等类已定位，但具体触发逻辑未反汇编。
5. **对象池 used/free 语义**：池头 +0x30/+0x34 的 used/free 字段与实机 18396/34183 的对应关系已核验，但槽位分配算法未解析。

---

## 8. 文件清单

| 文件 | 说明 |
|---|---|
| `REPORT.md` | 本报告 |
| `stadium_economy_catalog.json` | 类/vtable/池/函数/常量的结构化目录 |
| `verify_stadium_economy_live.py` | 实机只读验证脚本 |
| `verify_result.json` | 实机验证输出 |
| `DONE.md` | 完成摘要 |

---

## 9. 复现命令

```bash
# 实机验证
cd <fm27game>/tracks/t27_stadium_attendance_ticket_broadcast/out
python verify_stadium_economy_live.py --pid 2436 --out verify_result.json

# 静态反汇编
cd <fm27game>
python scripts/t25_re_toolkit.py disasm 0x143caa0 --max 200
python scripts/t25_re_toolkit.py disasm 0x1479b20 --max 200
python scripts/t25_re_toolkit.py disasm 0x3808230 --max 200
python scripts/t25_re_toolkit.py vtable .?AVSTADIUM@db@@
python scripts/t25_re_toolkit.py vtable .?AVCLUB_FINANCE@db@@
```