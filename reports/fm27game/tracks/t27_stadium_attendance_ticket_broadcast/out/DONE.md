# T27-11 完成摘要

**状态：全部 5 个交付物已落盘；实机只读验证 13/13 项通过。**

## 关键发现

1. **STADIUM 类定位**：`db::STADIUM`，vtable **0x4F52B58**，RTTI `.?AVSTADIUM@db@@`，29 个 vfunc；池 RVA **0x587B760**，slot_size 192，used 18,396，free 34,183，total 52,579。池头结构已核验：+0x30=free_count/+0x34=used_count，+0x38=slot_size/+0x3C=total_slots。

2. **STADIUM 字段偏移**（来自 layout.toml + 实机核验）：
   - capacity @ 0x7C (u32)、seating @ 0x80 (u32)、used @ 0x84 (u32)、expansion @ 0x8C (u32)、owner @ 0x90 (ptr)、name @ 0x40 (FM string ptr)
   - vtable[10] = `lea rax,[rcx+0x58]` → 子对象指针 @ +0x58

3. **CLUB→球场关联链**：club+0x18 (teams) → senior_team → +0x78 (stadium_ptr)。实机 112 家完整财务俱乐部均可通过此链读到 stadium (vt_rva=0x4F52B58)。

4. **CLUB_FINANCE 字段**（与 t26 一致）：ticket_price @ 0x864 (f32, 1.0–62.71 GBP)、corporate @ 0x8AD (u8 1..20)、balance @ 0x0C (i32)。112/112 家 full_finance 记录 ticket_price 在合理范围，corporate 112/112 ∈ [1,20]。

5. **CLUB_INFO 字段**（layout.toml）：season_tickets @ 0xC0 (u32)、supporter_mix @ 0x106 (6×u8)、supporter_traits @ 0x114 (6×u8, 1..20)、training @ 0x120 (u8 1..20)。

6. **核心函数反汇编**：
   - `0x143CAA0` (CLUB_FINANCE vfunc[1], size 0x246A)：月度/年度结算，per_season = total / clamp(seasons,1,30)
   - `0x1475350` (预算分配)：base = (3n²+750)·rep − \|balance\| + 1,000,000；cap rep²+1,500,000；×0.75 入账；声望分档倍率 0.375/0.275/0.225/0.175/0.075/0.025
   - `0x1479B20` (CLUB_FINANCE vfunc[12], size 0x566)：SIMD 财务条目汇总，FFP 收入/支出分类核心
   - `0x3808230` (GAME_STADIUM_MANAGER vfunc[4], size 0x8B5)：浮点计算，常量 1.25/1.05/0.25/0.5/20.0

7. **FFP 收入类别字符串表**（RVA 0x4EF5C9A–0x4EF5CB4）：season_tickets, tv_revenue, merchandising, players_sold 等。

8. **扩建规则类**：MANAGER_ASK_BUY_STADIUM_RULE / ASK_EXPAND_STADIUM_RULE / ASK_NEW_STADIUM_RULE (RTTI 0x3451/0x3452/0x3463)，STADIUM_EXPANSION / STADIUM_PLANS，相关新闻条目已定位。

9. **ticket_price ↔ capacity 相关性**：112 个配对，Pearson r=0.3706，ticket_price 均值 7.4 GBP，capacity 均值 25,414。存在正相关但非线性，受声望、联赛等因素调节。

## 实机验证结果（PID 2436，0.89 秒）

| 检查 | 结果 | 关键数据 |
|---|---|---|
| static_constants | PASS | 12 个浮点/字符串常量逐字节匹配 |
| stadium_vtable | PASS | 0x4F52B58 与 RTTI 交叉验证 |
| club_finance_vtable | PASS | 0x4E52C38 |
| stadium_pool | PASS | RVA 0x587B760, slot 192, used 18396 |
| club_array | PASS | 19,064 家 |
| club_vtable_purity | PASS | 19,060 CLUB + 4 LEAGUE_BODY_CLUB |
| finance_class_split | PASS | 112 full / 18,944 base |
| ticket_price_f32 | PASS | 112/112 有效，1.0–62.71 |
| corporate_offset_0x8ad | PASS | 112/112 ∈ [1,20] |
| club_stadium_link | PASS | 112 匹配，club+0x18→team+0x78=stadium |
| ticket_price_capacity_correlation | PASS | 112 对，r=0.3706 |
| stadium_fields | PASS | 10 个 stadium 样本，字段完整读取 |
| stadium_field_sanity | PASS | 10/10 字段合理 |

## 文件清单（`out/`）

| 文件 | 说明 |
|---|---|
| `REPORT.md` | 完整逆向报告：RTTI/vtable 表、结构体布局、函数 RVA 与反汇编摘要、公式、实机统计、未解边界 |
| `stadium_economy_catalog.json` | 结构化目录：类/池/结构体/函数/常量/新闻/扩建规则 |
| `verify_stadium_economy_live.py` | 可重复运行的实机只读验证脚本 |
| `verify_result.json` | 实机验证输出（all_pass=true，13 项检查，19,064 家扫描统计） |
| `DONE.md` | 本文件 |

## 未解边界

1. **单场上座率精确公式**：主客队声望、联赛排名、球场容量、德比/杯赛加成、天气、票价弹性的确切权重尚未完全还原；函数 0x3808230 可能相关，常量 1.25/1.05/0.25/0.5 已核验。
2. **门票收入公式**：`attendance × ticket_price` 的乘法位置未精确定位；可能在 0x143CAA0 或匹配引擎内。
3. **周边商品/转播收入公式**：FFP 字符串表（tv_revenue, merchandising）已定位，但对应计算函数 RVA 未完全解析。
4. **扩建触发代码**：MANAGER_ASK_EXPAND_STADIUM_RULE 等类已定位，具体触发逻辑未反汇编。

## 复现命令

```bash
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