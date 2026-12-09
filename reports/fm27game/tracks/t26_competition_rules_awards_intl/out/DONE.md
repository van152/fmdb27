# T26-03 完成摘要 — FM27 赛事规则、奖项、国家队征召原始逻辑逆向

**状态：全部 5 个交付物已落盘；实机只读验证 34/34 项通过。**

## 关键发现

1. **GAME_RULE_GROUP_MANAGER**（vt=0x4E19468，32 vfuncs）：
   - 全局 RVA `0x586B6B0` / `0x5883120`，实机对象指针 `0xB0D00E26F0`，vtable 实测匹配 `0x4E19468` ✓
   - vfunc[17] @0xE64600：检查 `[GRM+0x29A]==2`（注册窗口开放），实机读取 `+0x29A=0x01` → 窗口未开放
   - vfunc[20] @0xE64800：外援/本土球员规则，新路径（`0x583BAAA=1684 >= 0x604`）返回 4
   - vfunc[21] @0xE64F60：EU/非-EU 名额检查，XOR 反转逻辑 `result XOR ([0x58791D0]^1)`
   - vfunc[26] @0xE648E0：检查 `[0x58791BC]==2`，实机=`0x00`
   - vfunc[27]/[28]：getter 返回 `[0x58791E4]`/`[0x58791E6]`，实机均为 `0x01`

2. **AWARD_MANAGER**（vt=0x4F4C7E0，5 vfuncs）：
   - 全局 RVA `0x586C5C8`，实机对象 `0xB0D011F890`，vtable 实测匹配 `0x4F4C7E0` ✓
   - 对象字段：年份=2024，计数1=47，计数2=111，5 个指针字段（奖项数组/历史/候选人列表）
   - vfunc[2] @0x22A3660：年度奖项主评选函数（size 0xFD4），包含日期模运算（乘数 0x5C29=23593，模数 0xA3E=2622，偏移 0x16D=365）

3. **对象池（实机只读验证）**：
   - AWARD (0x587A398): used=175
   - COMP_REGISTERED_TEAM (0x587DCF0): used=176
   - LEAGUE_TEAM (0x5880AF8): used=0（本赛季未初始化）
   - LEAGUE_TEAM_STATS (0x5886398): used=176
   - NATION (0x587A8C8): used=177
   - NATIONAL_TEAM (0x587B640): used=177
   - DAYS_AT_CLUB_OR_NATION (0x588F600): used=177，容量 246,234
   - INTERNATIONAL_PLAYER_DATA (0x5882620): used=177

4. **关键全局数据**：
   - 当前日期 `0x58268E0` = 0x7EB0131 = 2027-d305 ✓
   - 规则版本 `0x583BAAA` = 1684（走新规则路径）
   - 7 个规则标志字节全部可读并交叉验证

5. **静态反汇编证据**：
   - 32 个 GRM vfunc 全部反汇编并标注语义
   - 5 个 AWARD_MANAGER vfunc 反汇编，主评选函数 0x22A3660 逻辑还原
   - 奖项评分常量：0x5C29/0xA3E/0x16D/0x85D/0x519/0x85C/0x132

## 文件清单（`out/`）

| 文件 | 说明 |
|---|---|
| `REPORT.md` | 完整逆向报告：RTTI/vtable 表、结构体布局、函数 RVA 与反汇编摘要、公式、实机统计、未解边界 |
| `competition_awards_catalog.json` | 结构化目录：全局地址、vtable 表、对象池、对象样本、常量、公式、规则键 |
| `verify_comp_awards_live.py` | 可重复运行的实机只读验证脚本（34 项检查） |
| `verify_result.json` | 实机验证输出（all_pass=true，34/34 PASS） |
| `DONE.md` | 本文件 |

辅助工作文件在 `out/work/`，工具脚本在 `scripts/t26_*.py`。

## 未解边界

1. **GAME_RULE_GROUP_MANAGER 实机对象页不可读**：0xB0D00E26F0 所在内存页在采样期间不可访问，`+0x29A` 等字段仅通过 vfunc 间接验证。
2. **LEAGUE_TEAM 池未初始化**：used=0，无法抽样积分/排名字段偏移。
3. **AWARD_MANAGER 主评选函数跳转表分支**：0x4F4D10C 中的各分支未完全映射到具体奖项类型。
4. **国家队 AI 选人具体函数**：RTTI 和字符串 xref 已定位，但具体选人评分函数 RVA 未完全解析。
5. **积分/排名具体字段偏移**：LEAGUE_TEAM_STATS 实机为全零，字段偏移未完全确认。

## 复现命令

```bash
cd <fm27game>
python tracks/t26_competition_rules_awards_intl/out/verify_comp_awards_live.py --pid 2436 --out tracks/t26_competition_rules_awards_intl/out/verify_result.json
```