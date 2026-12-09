# T34-04 — 纪律罚款、不满与逼宫逻辑技术报告

## 范围、构建与安全

目标为 FM27 `game_plugin.dll`，Steam build 26797085，文件 406,938,072 B，SizeOfImage `0x1849A000`，PE Timestamp `0x6AFF57A2`。运行期目标 `fm.exe` PID 29412；所有实机探针只通过 `scripts/t25_live_broker.py` 的只读 `Win32ProcessMemory(read_only=True)`，使用全局 FileLock。未使用调试器、断点、线程暂停、进程写入或全量转储。报告以静态反汇编、RTTI/vtable、有限内存只读交叉检查为证据。未解码项明确标为未知，避免把猜测当作精确实现。

## 主要结论

罚款有两条可见的处理路径：`0x2F90540` 是 MITG 纪律日常处理主流程（接受动作 word `0x320` / `0x384` 两类），`0x2F94D40` 处理另一纪律记录路径且更新记录日期/计数。`0x2F02E30` 产生罚款档位；`0x2F03CC0` / `0x2EFD210` 将响应类别、档位及对象状态组合。`0x2F04B20` 与 `0x2F043F0` 执行带条件及随机概率的球员状态调整。`MAKE_PLAYERS_UNHAPPY_RULE` 的执行入口已经定位，但大部分状态机是虚拟化/混淆代码，无法严谨还原全部业务阈值、社交传播或平息周期。

## 类、对象与全局

| 项目 | RTTI / vtable 或 RVA | 证据及含义 |
|---|---|---|
| `FINE_MANAGER` | RTTD `0x584CC80`; vtable `0x5035158` / `0x5035168`; global `0x587C5E0` | 实机 singleton vtable RVA `0x5035158`，与静态结构吻合。vfunc 0/1=`0x2F05520`/`0x2F05560`，vfunc 2=`0x2EFE910`。 |
| `GAME_DISCIPLINE` | TD `0x5842270`; vt `0x4F35C38` | 静态 RTTI。 |
| `sicomps::DISCIPLINE` | TD `0x58425B0`; vt `0x4F35CE8` | 静态 RTTI。 |
| `DISCIPLINE_PLAYER_ACTION` | TD `0x5821B20`; vt `0x4E2C198` | vfunc[10] `0x105CCE0`。 |
| WARN action family | TD `0x5823530..0x5823630`; vt `0x4E31538..0x4E318F8` | 五类同构动作 vtable。 |
| `PLAYER_FINE_EDIT_SESSION` | TD `0x584DD10`; vt `0x5037858` | RTTI/vtable。 |
| `FINE_PERSON_RESPONSE_OBJECT` | TD `0x5862C60`; vt `0x5164D98` | 27 vfunc。 |
| `MAKE_PLAYERS_UNHAPPY_RULE` | TD `0x583F980`; vt `0x5050CF8` | vfunc[0] `0x3209A50` 跳到 `0x12FBAD80` 再到 `0x155D9E00`；后者虚拟化，核心未解。 |
| `OWN_PLAYER_IS_UNHAPPY` | TD `0x582AAD0`; vt `0x4E75F68` | vfunc[1] `0x3E2DAF0`。 |
| `OWN_PLAYER_SUBMITTED_TRANSFER_REQUEST` | TD `0x582A910`; vt `0x4E75BB8` | vfunc[1] `0x3E2D470`，再调用 `0x2553FD0`。 |
| 响应池 | `0x05883120` | 对象池内部 `+0x138` 向量被 `0x2F03E00` 等访问。 |
| `PLAYER_HAPPINESS` pool | `0x05881D68` | 只读对象池名、slot size 28、used 2783 与既有 T26 基线一致。 |
| AWOL pool/vector | `0x0588C8C8`; marker `0x0588C918` | pool name `AWOL_PLAYER_DATA` 可读；运行期头部布局/计数不稳定，本报告不将其解释为可靠 used count。 |
| MITG enable | byte `0x058791CF` | `0x2F90540` 要求值为 1。 |
| 日期 | `0x058268E0` u32；`+2` 为 doy u16 | 实机读值 `0x07EB0131`（对应 year 2027, doy 2027 年第 202 天），不是旧会话记录中的 `0x076C`；运行期会变化。 |
| TLS index | `0x058723E8` | TLS state offsets `+0x850/+0x858/+0x860/+0x868`；由随机状态逻辑使用。 |

## 罚款与纪律路径

### 可行性及档位

`0x2F04110`（size `0x2DB`）判定球员纪律动作选项：从 player vfunc `+0x680` 取 contract；读取 contract `+0x60` 的 `+0x14` flags（掩码 `0xA/0x8/0x4` 会改变选项标志），结合 club/team、数组元素 `+0x88` 的类型 1/2/4、`0x2F03830` 的等级辅助和 `0x2F039A0` 的布尔门控。返回值为位标志；零表示不可行，bit0/bit1 表示两个动作选项。不得把该位图误读为金额。

`0x2F03830`（size `0x170`）读取 `0x0586F878` 向量及元素标志；检查 `+0x128` 的 `0x10` 位、`[rcx+0x88]` vfunc、若干状态 byte 和 signed byte `+0x17C`。其缩放计算通过 `imul 0x6667; add 0xCCCE; sar 17`（近似乘 0.2），随后 clamp 到 `[2,20]`；随后查表/门控（包括 `0x6D6`、`+0xA8+0xFA` 等比较）。这是判定逻辑，不是独立金额公式。

`0x2F02E30`（size `0x272`）计算档位。分支之一使用表 `0x050352D8`，原始开头 bytes `[0,0,1,2]`，根据数组类别索引及 byte 值计算；当 byte `<10` 返回 `0xFF`，否则乘积使用 `sil*al*0xCD >> 11`。另一分支由 contract `+0x60` 的 byte `+0x16/+0x17` 通过 `0x050352B8` 表映射；表可核验前四字节 `[1,1,6,0x0B]`。返回档位是 byte，已见有效值 1..7，`0xFF` 表示哨兵/无档位。不要将之直接等同“半周薪/一周/两周”——工资倍数语义没有从现存静态证据充分确定。

### 响应等级与主流程

`0x2F03CC0` 根据响应状态选择类别：case 0→1，case 1→2，case 3 调用 `0x2F03E00` 并根据 `+0xB6`、`+0xAA` 产生 3/4，默认 0；随后取 `0x2F02E30` 档位并调用 `0x2EFD210`。`0x2EFD210` 将类别/哨兵映射为响应值（例如 `r15b==4` 映射 7、档位 `0xFF` 映射 1），并构建最终响应对象。`0x2F9B8B0` 的分支表位于 `0x0503793C`，六项目标依次 `0x2F9B97B, 0x2F9B985, 0x2F9B9C0, 0x2F9B980, 0x2F9B9C0, 0x2F9B9B6`；分发类别大致对应 1、3/4、2、其他、其他、0。之后调用 `0x2F003D0`。

`0x2F003D0` 是响应对象核心构建（size `0x271F`）：通过 `0x0586F878` 查表，调用对象 vfunc `0x1A8/0x698`，校验 `+0x423` 与 `+0x3B0` 子对象；创建对象后比较记录，调用 `0x2F02E30`，在档位差异时对对象 `+0x388` 的 `+0x1148` 累加“差×20”并 clamp `[0,1000]`；还会从响应向量删除匹配项并调用 `0x1872EB0`。此为对象字段更新证据，字段业务名未从符号证实。

`0x2F90540`（size `0x3C3B`）入口检查 `[rdx+0x20]==0x4754494D`（ASCII `MITG`）、`[0x058791CF]==1`、动作 vfunc `+0x28` 读 word `0x320` 或 `0x384`，并要求 `[action+0x10]==0`。`0x320` 路径处理 `[manager+0x28/+0x30]` 向量；`0x384` 路径位于 `0x2F91CE6`，处理另一组向量。记录的 `+0x08/+0x0A` 字段参与日期/随机选择；周期日期循环使用 `0x47AF`，闰年/平年门限 `0x16E/0x16D`，周期差 `-302/-301`，并检查日期 `0x058268E2`。该路径检查响应对象以及处罚者/球员状态，条件通过时调用 `0x2F043F0`，还有 `0x2F94D40`、`0x2532F40` 等调用。没有足够证据将这些 action word 或内部整数解释为工资倍数档。

`0x2F94D40`（size `0x97A`）同样围绕记录向量，验证 person/contract 及日期后调用 `0x2F903C0`。记录 `+0x14` 值影响分支；更新 `+0x0C` 日期并递增 `+0x16/+0x17`，根据随机结果更改记录 `+0x08` 的日历编码。其后消耗 TLS PRNG 更新 person `+0x26D`、`+0x25C` 等数据并形成记录对象。日历迭代使用 `0x5C29` 与门槛 `0xA3E`，年长周期分支使用 `0x16D/0x16E`。

## 不满、逼宫和状态更新

`0x43FBBB0`（MAKE_PLAYERS_UNHAPPY 主流程，size `0x76E`）要求 rule `[rcx+0x1A]==3`，处理规则向量，调用 `0x43F96D0`，建立一个 word `0x203` 的事件/响应字段，受 TLS `+0x4B0` 标志控制，调用 `0x3D4C30`、`0x32059E0`（带标记 `0x6D706C75`，字符串解释为“completed”），验证 vfunc `+0x678/+0x3B8/+0x88` 后调用 `0x2532F40`，并清理/释放向量对象。

`0x2532F40`（size `0x1FC8`）为不满/逼宫核心，但不是透明实现。可见门控包括 `0x05879199`、`0x058791B2`、空指针检查、`0x108B240` 返回值与 `0xA/0x25` 比较、`0x05879198` 掩码、位测试常数 `0x302440E328`；对候选记录执行 vfunc `0x1A8/0x698`，访问 `[obj+0xFD0/+0xFD8]` 排序数组，比较 `word[obj+0x3C] > 0x4E1 (1249)`，随后调用 `0x253C7C0`、`0x19C90D0`。仅凭这些不能宣称完整触发因果链或冷却天数。

`0x3E2DAF0` 不满队友判断检查 byte `[r8+0x80]` 的掩码 `0x1000404/0x2000808`，调用 `0x0B8FD20` 与 `0x4C35160` 比较；检查 club/player 的若干 vfunc 和等级，搜索记录满足 year `0x76C`（此为静态样例/构建记录，不应假定所有运行期相同）、周内标记 `(+4 & 0x1FF)==1`、状态 byte `+0x18 >= 0xFE`，再调用 `0x10F05C0`。`0x3E2D470` 构造查询键 `0x076C0001`，调用 `0x2553FD0`，命中时返回非零；`0x2553FD0` 读取响应/态度状态，最多遍历 10 项，并由 vfunc `+0x5A0` 等参数决定结果。这里只能确认“检查提交转会请求状态”的实现链，不能从 return 值推导完整舆情等级。

`0x3E22280`、`0x3E22410` 不满辅助判定根据 `rdx+4` 位掩码（各位选择偏移 `0x38/0x50/0x20/8`），校验 vfunc `0x3E0/0x3B8/0x88`（后者需返回 5），遍历符合日期/事件标记的记录。可见某些 byte `+0x19` 等于 `0x13/0x14` 时返回 1/2，另有 `[+0x16]-0x3E8 > 0x1E` 分支。该行为是代码级辅助结果，不足以命名为“社交影响力阈值150”。

`0x2F04B20` 与 `0x2F043F0` 显示了状态值的概率调整：候选满足人格/属性检查后，TLS PRNG 生成比较值；`0x2F04B20` 有 `[person+0x19]` 对 `8/7` 一类阈值的过滤，等级在 `+0x2E` 经整数近似乘 0.2 并 clamp `[1,20]`；可见返回等级 2、5、6、7、`0xFF` 等分支。`0x2F043F0` 检查候选数组 byte `+0x54/+0x57`、事件标记 `+0x19`，有 word `[person+0x260] >= 0xABF (2751)` 的门槛、状态 `<20`、`+0x17C` clamp `[1,100]`、`+0x56` clamp `[1,20]`，并使用随机乘积的高 32 位判定是否递增/递减。确切属性名称未知。

## 随机、日期及数字常量

| 常量/RVA | 观察到的用途 |
|---|---|
| `0x5851F42D4C957F2D` | 64-bit PRNG 状态乘数；伴随 xorshift/rotate 产出。 |
| `0xA4E7735A4C957F2D`, `0x5851F42D4C957F2E` | TLS PRNG 状态初始化常数。 |
| `0x1999999A` | 32-bit 概率比较阈值（约 10% 区间，确切分布受随机变换影响）。 |
| `0x51EB851` | `0x2EFE910` 路径比较阈值（32-bit 空间约 2%）；仅确认概率门，不赋予业务语义。 |
| `0x47AF` | 日期/年份计算中的乘数。 |
| `0x16D/0x16E` | 非闰/闰年日数门控。 |
| `0x4DFD068` | 实际是 f32 `0.9`（0x3f666666），绝非工具旧标注的 `fff?`。 |
| `0x4C5D400` / `0x4C5D3D8` | f32 `1.1` / `0.2`。 |
| `0x4E59690` / `0x4C59B20` | f64 `-100.0` / `1.0`。 |
| `0x050352B8` / `0x050352D8` | 档位映射表，前四字节分别 `[1,1,6,11]` / `[0,0,1,2]`。 |
| `0x05035328` | `0x2F03CC0` 的六项跳转表。 |
| `0x0503793C` | `0x2F9B8B0` 六项相对目标表。 |

罚款数据库字段字符串位于 `0x4DEFA99` 附近；可见 `yellow_cards_threshold_for_match_fine`, `yellow_cards_match_fine_multiplier`, `yellow_cards_match_fine_per_card_over`, `red_cards_threshold_for_yellow_card_match_fine`, `red_cards_match_fine_per_card`, `cards_threshold_for_red_card_match_fine`, `booking_points_threshold_for_match_fine`, `fine_for_yellow_cards_limit_in_match`, `fine_for_red_cards_limit_in_match` 等。它们是数据库字段名，不代表已从运行时读取到其规则值。

额外字段/枚举证据：`wage_cap` `0x4DF0A50`、`wage_rules` `0x4DF0A59`、`number_days_warning` `0x4DEDF2C`、`fine_percentage_overspend` `0x4DF21CC`、`previous_match_players_selection_fine` `0x4DF116A`。比赛处罚枚举字符串在 `0x4E49Bxx`，含 `deduct_points_per_90_minutes` `0x4E49B65`、`deduct_points` `0x4E49B82`、`deduct_points_and_fine` `0x4E49B95`、`fine` `0x4E49B90`、`lose_foreign_place_next_season` `0x4E49B46`。

## 球员字段与谨慎解释

`0x2F96560`、`0x2F94D40`、`0x2F043F0` 操作 player/person 的 `+0x25C/+0x25E/+0x260/+0x262/+0x264/+0x26D` 等偏移。可见若干值经乘 0.2 的整数近似后 clamp `[2,20]`，另有 `+0x260` clamp `[2,10000]`、`+0x25E/+0x262` 的随机减量以及 `+0x264 ×50` 后再乘 `1.1 ×0.9` 的计算（来自 `0x2F96560`）。实机只读抽样的既有记录为 32,881 名玩家中 25 个有效样本，四字段数值范围 967–7116，且 0x264/0x25E 约 1.1；这是有限样本相关性，不能据此正式命名为 CA/PA/声望。T26 的相关字段标签冲突尚未解决，因此本轨目录仅使用 offset 术语。

## 限制与待解项

1. `0x155D9E00`、`0x15F4BE0/0x15F4A90/0x15F6530` 包含虚拟化、异常跳转/int3；没有稳定可读的逐步业务逻辑。
2. 警告、半周薪、一周/两周工资的映射与性格交互阈值尚未在 `0x2F90540/0x2F94D40` 代码中证实；数据库字段名不等于金额公式。
3. 不满触发原因、队友传播/social group/leader 权重、声望阈值150、逼宫升级与平息冷却期没有被完整定位。
4. 当前日期在运行期变化；先前笔记中的 `0x76C` 是旧采样，不可作为现时值。静态指令中出现常数 `0x76C` 的结论应理解为该处构造键或旧运行样例，而不是通用常量。
5. 所附 Python 重实现严格实现已证实的原始计算片段/门控，不假冒完整游戏状态机的 bit-for-bit 仿真；未解行为显式抛出 `NotImplementedError`。

## 随附交付物

- `discipline_unhappiness_catalog.json`：机器可读索引，附证据等级及未知项。
- `reimpl_discipline_unhappiness.py`：对证实的档位/整数近似/状态 clamp 与可测试 PRNG helper 的可执行复刻；未知状态机不猜测。
- `verify_discipline_live.py` / `verify_result.json`：静态只读常量与 PID 29412 实机只读结构核验。
