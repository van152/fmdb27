# T26-01 FM27 俱乐部财务 / 预算分配 / 赞助奖金 / FFP / 董事会信心 原始逻辑逆向报告

- 目标二进制：`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`，Steam build **26797085**，`SizeOfImage = 0x1849A000`，406,938,072 B。
- 实机：`fm.exe` PID **2436**，`module_base = 0x7FF9BBE50000`（本次采样期间未变），19,064 家俱乐部已加载，存档日期 2027-d305。
- 方法：静态侧用 `t25_re_toolkit.py`（mmap 只读，Capstone + `.pdata` 函数边界）；实机侧只用 `t25_live_broker.py` → `Win32ProcessMemory(pid, read_only=True)`。
- 安全：全程无调试器、无断点、无线程挂起、无内存写入、无 GB 级 dump；每次实机读取均通过 broker 全局文件锁串行化。

---

## 1. RTTI 类族与 vtable 定位

从 `rtti_all.txt` 检索并按真实 RTTI type descriptor 解析出以下关键类（完整 list / vfunc 表见 `finance_board_catalog.json`）：

| 类 (RTTI) | TypeDescriptor RVA | 关键 vtable RVA | 说明 |
|---|---|---|---|
| `db::CLUB_FINANCE` | 0x58245C0 | **0x4E52C38** | 完整财务记录；与 `steam-26797085.toml` 中 `full_finance = 0x4E52C38` 完全一致 |
| `db::CLUB_FINANCE_BASE` | 0x5824590 | **0x4E52768** | 未参赛俱乐部使用的精简财务记录 |
| `GAME_CLUB_FINANCE` / `_BASE` | 0x5819740 / 0x58197F0 | 0x4E0F7F8 / 0x4E0FB48 | 编辑器/游戏侧镜像对象 |
| `EXTERN_CLUB_FINANCE(_BASE)` | 0x5819770 / 0x5819820 | — | 外部引用代理 |
| `FINANCE_MANAGER` | 0x583C3D0 | 0x4EF65F0 / 0x4EF6608 | 财务总管；`MANUAL_SINGLETON` td 0x583C400、vt 0x4EF6918 |
| `TRANSFER_MANAGER` | 0x5816D80 | 0x4DFF338（30 个 vfunc） | 转会总管；`BASE_TRANSFER_MANAGER` vt 0x4F140E8 |
| `BOARD_TAKEOVER_MANAGER` | 0x58566B0 | 0x5091D68 / 0x5091D78 | 董事会接管（收购）管理器 |
| `CLUB_FFP_SANCTION_INFO` | 0x581B790 | 0x4E15488（21 个 vfunc） | FFP 制裁信息 |
| `CLUB_STATURE_CONFIDENCE` | 0x581D410 | 0x4E1AC78 | 俱乐部声望信心 |
| `STARTING_CONFIDENCE` | 0x5811DB0 | 0x4DF4768（28 个 vfunc） | 开局信心数据 |
| `CLUB_VISION_OBJECTIVE` | 0x57F7DF0 | 0x4C6BC48 | 俱乐部愿景目标 |
| `GAME_CLUB_VISION` | 0x58198B0 | 0x4E0FD78（42 个 vfunc） | 游戏侧愿景对象 |
| `CLUB_VISION_EDIT_SESSION` | 0x57F4780 | 0x4F2B208 | 愿景编辑会话 |

其他以 `BOARD_*` / `*CONFIDENCE*` / `CLUB_BUDGET_ADJUSTMENT_*` / `SPONSORSHIP_*` 命名的 UI handler、news item、advice suggestion、rule 类共 339 个，已全部收录在 `out/work/rtti_finance_filtered.txt`。

### 全局单件（实机指针扫描定位，非猜测）

对 `.xdata`（虚拟大小 0xFA000）+ `.sdata`（0x1A9000）+ 其他数据节共 3,158,016 字节做只读扫描，寻找指向上述 vtable 的 qword：

| 单件 | 全局 RVA | 实机对象指针 | 实测 vtable RVA |
|---|---|---|---|
| `FINANCE_MANAGER` | **0x587C600** | 0xB0D27A5100 | 0x4EF65F0 |
| `BOARD_TAKEOVER_MANAGER` | **0x587C6F8** | 0xB0AEF9B140 | 0x5091D68 |
| `TRANSFER_MANAGER` | **0x586CA40** | 0xB0AE3B22D8 | 0x4DFF338 |

三者与已知 `game_ui` 全局 0x587C470 相邻，符合编辑器集群布局。

### 活跃对象池（对照 `pools_live.json`）

`CLUB_FINANCE` 池 RVA 0x587FD38（used=177）、`CLUB_FINANCE_BASE` 0x587FCE0（used=175）、`FINANCE_TOTALS` 0x5880DB8（used=177）、`CLUB_FFP_SANCTION_INFO` 0x587DC48（0）、`BASE_FINANCE_RECORD` 0x5880E60（0）、`MLS_FINANCE_BASE` 0x587FD90（0）、`STARTING_CONFIDENCE` 0x587A020（0）、`STARTING_CLUB_DEBT` 0x587A078（0）。池的 `used` 含已释放/复用槽，故与实机 112 条完整记录不完全一致。

---

## 2. 结构体精确映射与实机抽样

### 2.1 `db::CLUB`（vtable 0x4E3C1C8；派生 `db::LEAGUE_BODY_CLUB` 0x5085808，4 家）

| 字段 | 偏移 | 类型 | 证据 |
|---|---|---|---|
| uid | 0x0C | u32 | layout.toml + 实机解码 |
| full name | 0xC0 | FM string（`u32 字节长度 + UTF-8`） | 实机读出中文俱乐部名 |
| nation | 0xE8 | ptr | layout.toml |
| info | 0x100 | ptr | layout.toml |
| sponsorship list | 0x130 | (begin,end,capacity) of ptr | 0x143CB3F `mov rax,[rdi+0x130]` 遍历 |
| finance | 0x150 | ptr | 0x1030BDE / 实机 19064/19064 有效 |

### 2.2 `db::CLUB_FINANCE`（完整记录）

| 字段 | 偏移 | 类型 | 汇编级证据 |
|---|---|---|---|
| balance | 0x0C | i32 英镑 | `0x143CADD mov r8d,[rcx+0xc]` → `0x143CAE6 mov [rsi+0xc],eax` |
| transfer_budget | 0x7C4 | i32 英镑 | `0x143C7A3 mov r14d,[rsi+0x7c4]`；`0x143C917 mov [rsi+0x7c4],eax` |
| next_seasons_transfer_budget | 0x7CC | i32 | `0x143C7ED mov [rsi+0x7cc],eax` |
| total_wage_budget | 0x808 | i32 英镑/周 | `0x143C80E mov r14d,[rsi+0x808]`；`0x143C858 mov [rsi+0x808],eax` |
| wage_budget | 0x814 | i32 英镑/周 | `0x143941F lea rdx,[rdi+0x814]` |
| next_seasons_wage_budget | 0x834 | i32，-1 为哨兵 | `0x143C8C5 mov [rsi+0x834],eax` |
| ticket_price | 0x864 | f32 英镑 | 实机 1.0–62.7 合理 |
| **corporate** | **0x8AD** | u8 1..20 | build 26797085 覆盖项；112/112 落在 [1,20]，而 0x8A9 全为 0 |
| leader totals link | 0x88C | i32 | `0x143CAEF mov eax,[rbx+0x164]; mov [rsi+0x88c],eax` |
| (sponsorship running total) | 0x840 | i32 | `0x143CB7D cmp [rsi+0x840],0`；`0x143CBC5 div ecx; mov [rsi+0x840],eax` |

赞助条目（club+0x130 列表，每项 24 字节）：`start u16+u16 @0x00`、`end @0x04`、`total u32 @0x08`、`per_season u32 @0x0C`、`reduction_percent u16 @0x10`、`reputation u16 @0x12`、`kind u8 @0x14`。实机观察到 kind ∈ {1,2,3,4,6,7,8,9,11,12,13,14,15,16,17,18,19,22}。

### 2.3 实机抽样统计（19,064 家全量扫描）

- 19,060 家 `db::CLUB` + 4 家 `db::LEAGUE_BODY_CLUB`；8 条读取失败（已计入 unreadable）。
- **仅 112 家有完整 `CLUB_FINANCE`**（vtable 0x4E52C38），18,944 家为 `CLUB_FINANCE_BASE`（vtable 0x4E52768）。这是游戏设计：只有参赛联赛俱乐部持完整账本；超出 base 对象尾部读取会得到看似合理的假值（1024.0f 的位模式等），故必须按 vtable 过滤。
- 112 条完整记录的关键区间：

| 字段 | min | 中位数 | max |
|---|---|---|---|
| balance | −26,329,096 | 6,862,946 | 444,698,207 |
| transfer_budget | −23,785,264 | 240,296 | 246,912,104 |
| total_wage_budget | 0 | 69,776 | 5,669,271 |
| wage_budget | 0 | 27,682 | 6,740,866 |
| next_seasons_wage_budget | −1 | 2,243 | 450,564 |
| ticket_price (£) | 1.0 | 3.96 | 62.71 |
| corporate | 1 | 7 | 20 |

- 实机样本（中文名由 FM string 解码）：曼彻斯特城 balance £444,698,207 / transfer budget £246,912,104 / total wage £5,669,271；纽卡斯尔联 balance −£26,329,096；巴黎圣日耳曼 £210,904,229 / £20,426,068；阿尔阿赫利 transfer budget −£23,785,264（超支）；沙特阿尔希拉尔 £82,454,259。

---

## 3. 核心引擎逻辑反汇编与公式还原

### 3.1 (a) 预算分配 / 赛季初预算与留成触发

**函数 `0x1475350`，size 0xC11**，被调用者 `0x1966F70`（`FINANCE_MANAGER::finance_regulation`）在 `0x19692C7` 直接 `call`。

1. **预算↔薪资换算倍率**（由球队声望查表；声望取自 team+0xA8 的 i16）：

| 条件（team+0xA8） | 倍率 `rate` | 常量 RVA |
|---|---|---|
| > 0x1C52 (7250) | 0.375 | 0x4E526C0 |
| > 0x186A (6250) | 0.225 | 0x4E52490 |
| > 0x1676 (5750) | 0.275 | 0x4E526C8 |
| > 0x1482 (5250) | 0.175 | 0x4E524E0 |
| > 0xEA7 (3751) | 0.075 | 0x4DFF0B8 |
| ≥ 0xCB3 (3251) | 0.025 | 0x4E526B0 |
| 低档 / 特殊 | 0.0075 / 0.001 / 0.0125 / 0.05 | 0x4E526A8 / 0x4E51B30 / 0x4E526A0 / 0x4DFF0C0 |

真实指令：
```
0x14756EF movsd xmm0,[0x4E526D0]   ; 32.0
0x14756F7 divsd xmm0, xmm6          ; 32.0 / rate
0x14756FB cvttsd2si r8d, xmm0       ; conversion_ratio = trunc(...)
```

2. **赛季预算基数**（`0x147582B..0x1475873`）：
```
base = (3*n*n + 750) * rep - abs(balance) + 1,000,000
rep  = clamp(i16[team+0xA8], 1, 1999) 或默认 1500
base = min(base, rep*rep + 1,500,000)
```
其中 `n` 取自董事会成员字节（默认 10），并经 PCG 随机数（乘数 `0x5851F42D4C957F2D` @ 0x14756B9）扰动；`abs(balance)` 用 `sar eax,0x1f; and eax,edx; sub ebx,eax` 实现。

3. **联赛系数与最终入账**（`0x147589D..0x14758EC`）：
```
if club_uid in {0x2FC, 0x31D}: base *= 0.275      ; 0x4E526C8
elif club_uid == 0x312:        base *= 0.333      ; 0x4E526D8
transfer_budget += trunc((base + adjustment) * 0.75)   ; 0x4DFD040 = 0.75
```

4. **薪资预算联动**（`0x1475947..0x1475955`）：若算出的周薪预算高于 `total_wage_budget`，则同步抬高两者：
```
if wage_calc > [finance+0x808]:
    [finance+0x808] = wage_calc
    [finance+0x834] = wage_calc
```

5. **字段 Setter `0x143C760`（size 0x1CA）** 用 4 字符 hash 选择写回偏移，直接给出预算字段真值：`0x43746662→0x7C4`、`0x436E7462→0x7CC`、`0x43777762→0x808`、`0x436E7362→0x834`。

> 关于“转会收入留成比例”：RTTI 中有 `CLUB_HAS_REDUCED_TRANSFER_INCOME_PERCENTAGE` 与 `CHANGE_TO_TRANSFER_INCOME_PERCENTAGE_NEWS`，但**未找到可交叉验证的字段读写指令**，故不给出偏移（见“未解边界”）。

### 3.2 (b) 月度/年度结算、现金流与 FFP

**函数 `0x143CAA0`（size 0x246A，CLUB_FINANCE vfunc[1]）** 遍历俱乐部赞助列表（`[rdi+0x130]`），是月度现金流的核心环：

- 入口 `0x143CADD` 读 `balance`，调用 `0x143F000` 后将结果写回 `+0xC`。
- `0x143CAEF` 从全局 `0x5883120+0x164` 取当期值写入 `+0x88C`（财务汇总链接）。
- 遍历每项（24 B）：按 `kind@0x14` 分支（1/2/5/7）；比较 `start/end` 日期与当前日期（`0x76C=1900`、`0x5C29` 为 16 位魔法除数）。
- **赞助年化公式**（`0x143CFF6..0x143D057`）：
```
seasons = clamp(1 + (days >= 331 ? 1 : 0), 1, 30)     ; 0x143D02C cmp 0x14B, 0x143D045 cmp 0x1E
per_season = total / seasons                          ; 0x143D057 idiv ecx
```
- kind==5 的条目调用 `0x147C240` 做资格校验（`0x143CFD3`）；`0x143CB78` 处若 `+0x840 > 0` 则除以 `320 (0x140)` 后写回。

**FFP 规则体系**：字符串表在 RVA 0x4EF5C55–0x4EF5F6D，包含周期口径（`month_to_month` / `2_seasons` / `3_seasons` / `4_seasons` / `calender` / `financial_year`）、收入项（season_tickets、tv_revenue、merchandising、players_sold、sponsorship、matchday、grants、fundraising 等）、支出项（player_wages、bonuses、loyalty_bonuses、players_bought、agent_and_intermediary_fees、ground_maintenance、youth_scheme、scouting_costs、travel_costs、director_emoluments 等）、制裁项（embargo、point_deduction、max_player_rules_changes、salary_cap_reduction）与触发条件（if_promoted / if_same_division / if_relegated / if_fail_wage_rise_rule / if_expenditure_cap / if_bonus_cap / if_large_breach / ongoing / ongoing_monthly）。规则设置字段包括 `income_percentage` (0x4DF2170)、`breach_allowance_percentage` (0x4DF22BC)、`yearly_threshold_increase_percentage` (0x4DF22D8)、`fine_percentage_overspend` (0x4DF21CC)。

**`FINANCE_MANAGER::finance_regulation` = `0x1966F70`（size 0x428A）**，由字符串 xref 定位（0x196A316 / 0x196A53C），内部调用预算计算 0x1475350、0x1476090 与 0x3A262E0。FFP 重算入口以补丁名 `FINANCE_MANAGER_RECALCULATE_FFP_RUNNING_TOTAL_STATUS_patch_fm27` 在 `0x197CF50` 注册（字符串 RVA 0x4EF65A5），具体补丁目标未解。

### 3.3 (c) 董事会信心 / 俱乐部愿景评分

**函数 `0x21CBDD0`（size 0x1067）** 由 `combined_confidence_score` 字符串 xref（0x21CC76B）定位，是评分/展示核心；真实指令给出：

```
0x21CC046  mulss   xmm14, xmm6      ; xmm6 = 0.55  @0x4DFD140
0x21CC04B  divss   xmm14, xmm7      ; xmm7 = 19.0  @0x4DDA248
0x21CC050  addss   xmm14, xmm8      ; xmm8 = 0.05  @0x4C5BFDC
0x21CC313  subss   xmm15, xmm12     ; xmm15 = 1 - w
0x21CC32A  mulss   xmm0, xmm14      ; A*w
0x21CC345  mulss   xmm0, xmm15      ; B*(1-w)
0x21CC34E  add     ebx, esi
0x21CC350  cmp     bx, 2 ; mov eax,1 ; cmovl  ebx,eax        ; 下界 1
0x21CC35F  cmp     eax,0x3e8; mov eax,0x3e8; cmovge ebx,eax   ; 上界 1000
0x21CC5D1  mulss   xmm0, xmm10      ; 0.6  @0x4CBDC80
0x21CC5E2  mulss   xmm0, xmm11      ; 0.4  @0x4DDA288
0x21CCAEA  mulss   xmm14, xmm9      ; w*100，新闻 token "board_score"
```

还原：
```
w        = (rating - 1) * 0.55 / 19 + 0.05        ; rating∈[1,20] → w∈[0.05,0.60]
score    = trunc(A*w) + trunc(B*(1-w))            ; clamp 到 [1,1000]
combined = trunc(avg1*0.6) + trunc(avg2*0.4)
```
新闻生成器 `0x1D27CF0`（size 0x7068）在 0x1D2CE55 / 0x1D2CF68 / 0x1D2D091 分别引用 `board_confidence`、`supporter_confidence`、`total_confidence`，并在 0x21CCB33 写入 token `board_score`。愿景侧：`CLUB_VISION_OBJECTIVE` vt 0x4C6BC48（8 个 vfunc）、`CLUB_COMPETITION_VISION_CONFIDENCE_RULE`、`CLUB_VISION_EDIT_SESSION` vt 0x4F2B208（16 个 vfunc）。

---

## 4. 实机验证结果

`verify_club_finances_live.py` 在 PID 2436 上重跑，**15/15 项检查通过**：

| 检查 | 结果 | 关键数据 |
|---|---|---|
| static_constants | PASS | 12 个浮点常量逐字节比对一致 |
| club_finance_vtable / base_vtable | PASS | 0x4E52C38 / 0x4E52768 |
| global_managers | PASS | 3 个单件指针与 vtable 均匹配 |
| club_array | PASS | 19,064 家 |
| club_vtable_purity | PASS | 19,060 CLUB + 4 LEAGUE_BODY_CLUB |
| finance_class_split | PASS | 112 full / 18,944 base |
| corporate_offset_0x8ad | PASS | 112/112 ∈ [1,20]；0x8A9 均为 0 |
| balance_i32 / wage_budget_i32 / ticket_price_f32 | PASS | 全量在合法域 |
| wage_budget_le_total | PASS | 多数 ≤；超支俱乐部为已知例外 |
| budget_domains | PASS | 负转会预算 1 家；`next_wage_budget == -1` 哨兵存在 |
| sponsor_struct | PASS | 60 家 / 285 条；kind 最大 22，金额自洽 |
| board_confidence_interval | PASS | w ∈ [0.05, 0.60]，输出 clamp [1,1000] |

完整统计与 40 条样本见 `verify_result.json`。

---

## 5. 未解边界

1. FFP 重算补丁 `FINANCE_MANAGER_RECALCULATE_FFP_RUNNING_TOTAL_STATUS_patch_fm27` 的真实目标函数、逐条阈值与制裁触发代码尚未还原（只定位到注册点 0x197CF50）。
2. “转会收入留成百分比”在 `CLUB_FINANCE` 中的字段偏移未获得可交叉验证的读写指令；只定位到规则类 `CLUB_HAS_REDUCED_TRANSFER_INCOME_PERCENTAGE`（RTTI）与新闻 `CHANGE_TO_TRANSFER_INCOME_PERCENTAGE_NEWS`。
3. 对象池 `used/free` 语义与 112 条完整记录的对应关系未完全对齐（池含已释放/复用槽，`free` 字段解析异常）。
4. 董事会信心在实机 MANAGER 对象内的精确偏移未解；本报告验证的是**公式常量与输出区间**（有真实指令支撑），未臆测字段偏移。
5. 俱乐部愿景各 objective 的逐条权重尚未逐项展开（已定位类与 vtable）。

---

## 6. 复现

```bash
cd <fm27game>/tracks/t26_club_finances_ffp_board/out
python verify_club_finances_live.py --pid 2436 --out verify_result.json

# 静态侧
cd <fm27game>
python scripts/t26_finance_static.py
python scripts/t26_build_catalog.py
python scripts/t25_re_toolkit.py disasm 0x1475350 --max 400
python scripts/t25_re_toolkit.py disasm 0x21cbdd0 --max 1200
```
