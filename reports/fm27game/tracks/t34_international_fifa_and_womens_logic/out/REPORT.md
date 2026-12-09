# T34-07 — 国家队征召、双国籍、FIFA 排名与女足逻辑差异

## 摘要与结论

本报告基于 `game_plugin.dll`（Steam build 26797085，`SizeOfImage=0x1849A000`）的静态 RTTI/反汇编，以及 PID **29412** 上的只读实机读取。目标 DLL 实机基址 `0x7ff9bede0000`，存档日期标签 `2027-d305`。报告仅讨论游戏原始逻辑，不涉及数据层或 UI。

本次完整还原并可执行验证的核心是 FIFA 排名更新函数 `0x02BE9990` 与权重 helper `0x02BEAA50` 的可见公式、表格、性别分支及排名记录定位。实机读到 men/women 各 251 个容器，全部 men gid=0、women gid=1；排名记录有效标志及权重表均符合反汇编锚点。女足排名复用主流程但使用独立 gender index 与 400 而非 600 的衰减除数。女足财务 vtable 与男足财务高度共享（40 项中 34 项相同、6 项不同）。

边界必须明确：未能闭合 FIFA helper 的所有虚调用输入类别映射；没有当前比赛的匹配输入来做一次端到端排名更新复算；双国籍接受/承诺状态机、整个国家队选人 CA/PA/状态权重公式尚未完全解码。因此本交付提供精确可执行的已解码算术，并保留未解输入为显式参数，不将线索伪装成完整公式。`verify_result.json` 的 8/8 PASS 是记录、性别、存储表结构/数值一致性检查，不代表完整更新仿真已验证。

## 安全范围与证据来源

- 只读：静态 DLL 分析；实机只通过 `scripts/t25_live_broker.py` 的只读连接读取内存。未使用调试器、断点、写内存、线程控制或全进程 dump。
- 主反汇编：`work/t34i/f_fifa_rank.txt`（937 行，`0x02BE9990..0x02BEAA4C`）；`work/t34i/f_weight.txt`（`0x02BEAA50..0x02BEAC89`）；`work/t34i/f_pick_natsquad.txt`；`work/t34i/f_select_squad_full.txt`；`work/t34i/f_squadrules.txt`。
- 探针/脚本：`work/t34i/rank2.py`、`final_probe.py`、`p15.py`、`p16.py`、`p17.py`、`p18.py`、`vt.py`、`findiff.py` 等。输出交付目录中的 live verifier 固定 PID 29412。
- 关键 RTTI：`db::NATIONAL_TEAM_CONTAINER` vtable `0x04E4E018`；`GAME_NATIONAL_TEAM` `0x04E11D58`；`GAME_NATIONAL_TEAM_CONTAINER` `0x04E11F58`；`GAME_NATIONAL_TEAMS` TD `0x058032A0`。FIFA helper TD `0x05865590` / vtable `0x051EBE98`；`RANKING_RECORD` TD `0x0583F440` / vtable `0x04F206E8`。

> RVA 均相对 `game_plugin.dll`。下文的“+offset”是对象相对偏移，不是 RVA。

## FIFA 排名：记录定位、门控与公式

### 排名容器与记录选择

在 `0x02BE9990`，调用上下文的主/客队描述对象由 `[rdx+8]`、`[rdx+0x10]` 取得。对两边分别读取描述对象 `+0x30` 指向的 national-team container。容器的 `+0x2f` 选择内部数组（非零选 `+0x170`，零选 `+0xd8`）；容器 `+0xb9` 是 gid，记录指针由 `array + gid*8 + 0x108` 读取。记录双方 `byte +0x87f` 必须为 1，否则跳过更新。排名点为 `float [record+0x274]`。

调用输入中的日期字段为 `word [rdx+0x4c]`（day-of-year 使用低 9 bit）与 `word [rdx+0x4e]`（year）；同全局 `0x0588AE40/42/44` 比较，以控制是否运行/刷新日期窗。日期窗刷新路径位于函数尾部，调用 `0x04997D10` / `0x04997F00`，涉及乘数 `0x5C29`、阈值 `0xA3E` 及 `0xF4/0xF5`。本次实机三个日期窗字段读值为 0，不能据此推断它们的业务语义或声称触发过刷新。

代码还包含主场队限制/资格过滤路径。遇到一类 home team 过滤条件时创建错误串：`"home team is not first team"`，串数据在 `0x04FC9371`。不能把所有比赛都假定会更新。

### 有效点、衰减与更新

由反汇编 `0x02BEA4A0..0x02BEA575` 得到：

1. `home_old = float [home_record+0x274]`；若 `test byte [home_team+0x36], 2` 成立，则有效 home 点加 `100.0f`（常量 RVA `0x04C58A78`），否则不加。另有匹配/资格分支可能将该值置回 0。
2. `away_old = float [away_record+0x274]`。
3. 按 helper 返回的权重结果及两队点差计算共同衰减：

   `decay = 1 / (sqrt(abs(home_effective - away_old) / divisor) + 1)`

   `divisor=600.0f`（`0x04E2167C`）当 `sil==0`；`divisor=400.0f`（`0x04E51DC8`）当 `sil!=0`。`sil` 来自 container 的 `+0xb9` gender index。因此当前观测 gid 0 男足 600、gid 1 女足 400。

4. 双方分别调用 `0x02BEAA50` 取得 `weight_result`，更新形态：

   `candidate = trunc(old + (weight_result - decay) * weight_multiplier)`

   `trunc` 对应 `cvttss2si`（向零截断）。home multiplier 来自调用上下文 xmm8；away 端使用同样的 multiplier。其确切业务映射需结合完整 caller 数据，不能一概设为固定值。

5. 若保护条件 `bpl` 为真，只有当 helper weight 小于 decay 时才保留 old 值；否则采用 candidate。随后 `max(0, candidate)` 写回 `[record+0x274]`。home/away 更新后分别置位 `[match-side+9]` 或 `[match-side+8]`。

实现在 `reimpl_intl_womens_logic.py` 中的 `decay()`、`update_points()` 与 `rank_update()`。调用者应显式传入两侧 helper 结果/倍率/保护条件；不得将默认对称关系误当作已证明的完整赛事参数。

### 权重 helper `0x02BEAA50`

反汇编显示它经对象 vtable `+0x30` 读取分类/索引，并有缺失记录 fallback。根据已解码分支：

- 主表位于 `0x04FC9400`，每行 stride 28 字节，即 7 个 float；6 行实际表值已通过 DLL 数据和实机读取核对。
- 行与列都 clamp：row `[0,5]`、column `[0,6]`。列索引来自两个分类值差的绝对值并封顶 6；行索引来自另一索引/分支输入，限制 0..5。
- 特殊分支可返回 0.5（常量 `0x04C609A4`）；另一分类值 10 路径从 `0x04DFF248` 取 1.0 或 0.75。某些分支按 `1.0 - table_value` 反转（1.0 在 `0x04C58A74`）。
- 原始分类字节由虚调用产出，缺省值可能来自对象内 `+0x6f/+0x70` 等位置。由于此处为动态 vtable dispatch，已追到的 caller 仍不足以稳妥还原“赛事/对手类别 → helper 全部参数”的完整映射。附带 Python 代码将这些映射暴露成参数，而非伪造确定值。

表的 6×7 值（每行）：

| row | col0 | col1 | col2 | col3 | col4 | col5 | col6 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | .470 | .150 | .080 | .040 | .030 | .020 | .010 |
| 1 | .500 | .160 | .089 | .048 | .037 | .026 | .015 |
| 2 | .510 | .170 | .098 | .056 | .044 | .032 | .020 |
| 3 | .520 | .180 | .107 | .064 | .051 | .038 | .025 |
| 4 | .525 | .190 | .116 | .072 | .058 | .044 | .030 |
| 5 | .530 | .200 | .125 | .080 | .065 | .050 | .035 |

### 实机排名状态核对

PID 29412、模块基址 `0x7ff9bede0000`。向量全局 RVA `0x0587B960`（men）与 `0x0587B978`（women），各 count 251。所有 men container `+0xb9=0`，所有 women `+0xb9=1`；两组共用 vtable `0x04E4E018`。按容器内部数组与 gid 取记录：各组 251 个记录均可读取；men 211 条 `+0x87f=1` 且点数为正，women 211 条 `+0x87f=1`、其中 205 条点数为正。men 点数最高 1991，women 2118；停用条目可为零分。历史探针曾扫描记录字段但未找到与所有积分严格对应的 `1..N` 全局排名字段，因此不将未知字段称作 rank position。

本次 verifier 检查了表值和记录状态，没有读写实机，也没有制造比赛结果。实时排名端到端重放尚未完成。

## 国家队选人与征召

`NATIONAL_TEAMS::pick_national_squad` 字符串 RVA `0x04F5964F` 指向函数 `0x023F02C0`（size `0xAE7`）。该函数主要建立日期/赛事窗口并调用 `0x022EAE30` 获取迭代范围，含日期 rollover（闰年/年长判断）及比赛/日期一致性检查；它本身不是可直接读取“球员分数权重表”的简单入口。

`static SQUAD_SELECTOR::select_squad_of_players` 字符串 RVA `0x050D231E` 对应 `0x0399F490`（size `0x55E9`）；`check_squad_selection_rules(...)` RVA `0x050D2485` 对应 `0x039A58B0`（size `0xE95`）。选人函数经大量虚调用运行候选计算、条件过滤与集合排序。可证实常量与代码站点如下：

| RVA | float | 证据语境 |
|---|---:|---|
| `0x04C5D3D8` | 0.2 | 选人分支初始参数 |
| `0x04C5ED44` | 0.1 | `dl` 性别/资格条件分支 |
| `0x04C609A4` | 0.5 | 另一条件分支 |
| `0x04DFA0A8` | 0.8 | `jne` 分支权重 |
| `0x04DDA288` | 0.4 | 替代权重 |
| `0x04C5ED60` | 0.15 | 候选循环后续计算 |
| `0x04E21688` | 10000 | 阈值/尺度常量 |
| `0x04E3C0D4` | 5000 | 阈值/尺度常量 |
| `0x04C5ED0C` | 0.01 | 候选循环后续计算 |

此外读取球员 `+0x1c/+0x1e/+0x7c/+0xf8` 等字段，`+0xf8` 为性别字节；多处实际调用候选对象 vtable slot `+0x4b0/+0x480` 等。仅凭 constants 和偏移不能定出 CA/PA、声望、状态、联赛等级的完整组合公式，也没有证据支持具体“跳级阈值”。因此本交付不作该等断言。完整的静态函数文本留在 `work/t34i/`。

## 双国籍、代表队意愿与拒绝征召

RTTI/函数锚点：

- `INT_PLAYER_REJECT_CALL_UP_NOT_PICKED` vtable `0x04E767F8`，eval `0x03E32350`。
- `INT_PLAYER_REJECT_CALL_UP_MANAGER_RELATIONSHIP` `0x04E76998` / `0x03E324D0`。
- `INT_PLAYER_REJECT_CALL_UP_INJURY_PRONE` `0x04E76C58` / `0x03E32730`。
- `INT_PLAYER_REPRESENTED_NATION_YOUTH_LEVEL` `0x04E7A798` / `0x03E32AD0`。
- `INT_PLAYER_POTENTIAL_FIRST_CAP` `0x04E76A28` / `0x03E33860`。
- `PLAYER_WILLING_TO_CONSIDER_REPRESENTING_NATION_FILTER_RULE` vtable `0x05204098`；另有 `COMMIT_TO_NATION_ACTION` `0x04E2BB98`、`DUAL_NATIONALITY_REPRESENTATION_DECISION_NEWS` `0x04EB41E8`、`DUAL_NATIONALITY_MEDIA_SPECULATION_NEWS` `0x04EB3F88`。

`0x03E32350` 的已读反汇编：读取 player `+0x80` enum，先做 `<=0x19` 边界；位测试 mask `0x01000404`、`0x02000808`；经 `0x00B8FD20` 取得字符串并调用 `0x04C35160`（IAT thunk）与 `0x01D19110`；返回状态值 0/1/2。`reimpl_intl_womens_logic.py` 仅实现这两个 mask 的低级布尔提取，不把它误称为完整国家资格算法。

评估器之间通过拒绝因素、青年队出场/已代表级别、潜在首秀、伤病倾向及经理关系组合。仍未闭合 enum 的语义、是否存在单次/正式比赛等 FIFA 转换资格约束、commit action 的状态转移、新闻生成和接受/拒绝概率。后续如继续应围绕 `0x01D19110`、`0x03E324D0`、`0x03E32730`、`0x03E32AD0`、`0x03E33860` 和意愿 filter vtable 展开，并以可读对象/调用点为证，不能仅凭类型名作结论。

## 女足专项差异

### 可证实的独立分支

1. **国家队排名分支**：使用相同的排名更新代码与共同记录类型，但 men gid 0 / women gid 1；衰减 divisor 男 600、女 400。women/men 容器依靠同一 RTTI/vtable 结构区分。
2. **女足财务 vtable**：`WOMENS_FINANCE_BASE@db@@` TD `0x058244C0`，vtable `0x04E3CFF8`。与 `CLUB_FINANCE_BASE` vtable `0x04E52768`、`CLUB_FINANCE` `0x04E52C38` 对比 40 个 slot，6 个不同（索引 0、30、31、37、38、39），另 34 个完全相同。差异函数锚点 `0x011A1FD0`、`0x011A2130/2140/2150`、`0x0146D5D0`、`0x0146DFF0`、`0x0144CA70/80/90`。可见常量返回含 5000、2500、500、25000、12500、2000 与 `0x7fffffff`；另有布尔判定访问 `+0xb9/+0xd8/+0x150/+0x34/+0xc`。`0x011A1FD0` 是内存/引用计数路径，不应解释为女足特有的业务权重。
3. **竞赛 helper**：RTTI 中发现 26 个 `WMN_*` helper 类型（如 `WMN_EUR_CHAMPIONS_LEAGUE_COMP_HELPER` vtable `0x051E7908`、`WMN_INTER_WORLD_CUP_COMP_HELPER` `0x051EA1F8`、`WMN_NWSL_HELPER` `0x051E7EC8`），对应 `sicomps/code/helpers/womens/wmn_*.cpp` 类名串。
4. **格式化/规则字符串**：女性 formatter 类型 10 个；字符串包括 `rule_group_female` `0x04DEF77C`、`network_rg_get_women_settings` `0x04E19D58`、`team_gender_id` `0x04DE0B41`、`nation_team_gender_id` `0x04DE0B5F`、`last_start_date_nation_gender` `0x04E1913E`。已证实存在性别规则资源入口，但不是这些字符串即表示具体行为公式。

### 未发现的专项物理表及负证据界限

没有找到独立女足 height/weight 表。`HEIGHT_TABLES@db@@` TD `0x05813D70`、vtable `0x04DF6D28` 仅 1 个 vfunc `0x00BEF6E0`；初始化构造一个 0xC8 字节对象并清零 `+0x18..+0xB8`，xref 仅为初始化函数 `0x00AAE070`、`0x00BEFC0`。`MATCH_WEIGHTS_PROVIDER@weighted@simatch@@` TD `0x058579F0`、vtable `0x050AAD60`，单 vfunc `0x04C2A2F0`。性别字节指令扫描（`.text` 中 `[reg+0xf8/+0xb9/+0x2f]` 模式 6439 站点、2425 函数）未筛选出明确的女足体重/物理表。该结果是有边界的搜索反证，不证明绝对不存在任何差异逻辑。

`REGENERATION_MANAGER` 有 `REGENERATION_MANAGER_fix_missing_ethnicity_data_for_women_fm26` 字符串 `0x0504B4BB`，不等同于专用伤病/CA-RCA/随机人生成分支证据。当前结论：已证实女足赛事、财务、排名和规则资源存在专项分支；没有证据支持独立女足体重表或完整独立的 CA/RCA/伤病公式。

## 可复现验证及交付物

执行（Windows、项目根目录）：

```powershell
python tracks/t34_international_fifa_and_womens_logic/out/verify_intl_womens_live.py
python tracks/t34_international_fifa_and_womens_logic/out/reimpl_intl_womens_logic.py
```

只读 live verifier 固定 PID 29412，使用已有 `t25_live_broker.py` 与进程读取权限。最近一次运行：**8/8 PASS**；men/women vectors 各 251、gid 分别 `[0]`/`[1]`，记录均读取成功，有效 flag 各 211，权重表 6×7 每个 float 与静态表误差小于 `1e-6`。详细 timestamp、基址、点数范围、checks 在 `verify_result.json`。

交付清单：

- `REPORT.md` — 技术白皮书及证据界限。
- `international_womens_logic_catalog.json` — 机器可读锚点、布局、公式和状态。
- `reimpl_intl_womens_logic.py` — 已解码排名选择、衰减/更新算术、表格与低级 mask 的可执行参考实现；未解 caller 参数显式化。
- `verify_intl_womens_live.py`、`verify_result.json` — PID 29412 只读验证与结果。
- `DONE.md` — 交付状态与限制摘要。
