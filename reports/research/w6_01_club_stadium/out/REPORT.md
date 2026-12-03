# W6-01 — CLUB / STADIUM L3 静态闭合

`editor.exe` SHA-256 `20b00d9a52281ef4eeb28af70450d00043578d516280b28a4f4c1a2c1f239002`。FM27 DB 4000；L4=0。

| 表 | 总列 | 具名前 → 后 | 已证内部 | 剩余 held | held 含已证切片 | 行数 | footer diff |
|---|---:|---:|---:|---:|---:|---:|---:|
| server/3 | 131 | 30 → 36 | 4 | 91 | 10 | 100,432 | 0 |
| client/3 | 21 | 12 → 12 | 0 | 9 | 4 | 100,432 | 0 |
| server/21 | 78 | 68 → 71 | 0 | 7 | 2 | 52,406 | 0 |
| client/21 | 8 | 5 → 5 | 0 | 3 | 1 | 52,406 | 0 |

## L3 证据链

- `CLUB` 与 `LEAGUE_BODY_CLUB` 的 slot[2] 同为 `0x1408ed8b0`；后者经 `0x140f8b760` 调用同一 CLUB 与 TEAM_CONTAINER reader。静态镜像未观测的子项单独标注，不能冒充样本。
- 财务：`CLUB+0x150` → `0x141d6ab78`；slot[4] `0x14115ae40` 读 subtype 0，slot[2] `0x14115f350` getter、slot[3] `0x14115fe40` setter。余额为 +0x0c `Ccba`。另一 subtype 指向 `CLUB_FINANCE` 的 slot[4] `0x14115b190`；未观测该分支，不编造 wire。
- `Ctbu` / `Cwwb` 在 `0x1408ed8b0` 的资金校验后转到 `0x140fc54b0` 的起始财务对象，不等于 subtype 0 的 `+0x08`。`Cffp` 走 `CLUB+0x100` 的 `0x1408c3710`，不是同一个对象。票价、禁令日期与标志仅作经证切片，不计整列具名。
- `0/14/*`、`0/15/*` 分别由独立 reader 分配 `CLUB_OTHER_INCOME` 与 `CLUB_REGIONAL_DIVISION`；不是球衣／队徽颜色。后者 `Crdl` 和前者 `Coin` 的 W5 具名不重复计入。
- `Calt` 用 `club.xml` 作用域（避免与 City 的同码 Altitude 混淆）。`0x140a69b90` 在 `+0xa8` 组装 `ALTERNATIVE_STADIUM`，`0x140a8ab50` → `0x140a66e40` 操作同一列表。
- `STADIUM`：`Sowi` 是 `+0x90` CLUB ordinal；`Ssds` 的 presence 字节不等于看台数；`SplR` 是真实分派拼写，`Splr` 仅为 schema 显示别名。flags 按作用域和掩码输出，不把未证位命名。

### 新具名列（精确读点见 JSON）

| 表 | 路径 | 4CC | 语义 | reader / handler | 真实出现 |
|---|---|---|---|---|---:|
| server/3 | `0/9` | `Wrep` | 世界声望 | `0x1408c9f00` / `0x1408ed8b0` | 100,428 |
| server/3 | `0/13/0/0` | `Ccba` | 俱乐部账户余额 | `0x14115ae40` / `0x14115fe40` | 100,428 |
| server/3 | `0/26` | `Calt` | 备用球场列表 | `0x140dca3d0` / `0x140a66e40` | 100,428 |
| server/3 | `12/10` | `Wrep` | 世界声望 | `0x1408c9f00` / `0x1408ed8b0` | 4 |
| server/3 | `12/14/0/0` | `Ccba` | 俱乐部账户余额 | `0x14115ae40` / `0x14115fe40` | 0 |
| server/3 | `12/27` | `Calt` | 备用球场列表 | `0x140dca3d0` / `0x140a66e40` | 4 |
| server/21 | `0/4` | `Sowi` | 球场所有者 | `0x140ec4910` / `0x140ec95f0` | 52,406 |
| server/21 | `0/28` | `Ssds` | 球场看台 | `0x140ec4910` / `0x140ec95f0` | 52,406 |
| server/21 | `0/64` | `SplR` | 上次重铺草皮日期 | `0x1408a0670` / `0x140ec95f0` | 52,406 |

## L2 真实样本

从四个原始成员逐行解码并关闭 footer；英名与国家来自独立英文语言成员，引用用独立目标表的 ordinal→UID 对照。实际值和非默认样本见 JSON；数值可读不等于能独立证明其语义。跨档只对静态同路径按 UID 比较，不假设所有值必须相同。

- `server/3` UID 602 Arsenal：Wrep=-1，Ccba=311300000，Calt=0
- `server/3` UID 680 Manchester United：Wrep=-1，Ccba=231200000，Calt=0
- `server/3` UID 1708 Barcelona：Wrep=-1，Ccba=42951596，Calt=0
- `client/3` UID 602 Arsenal：英文语言成员及公共区对照见 JSON。
- `client/3` UID 680 Manchester United：英文语言成员及公共区对照见 JSON。
- `client/3` UID 1708 Barcelona：英文语言成员及公共区对照见 JSON。
- `server/21` UID 680 Old Trafford；Manchester；容量 74,879：Sowi=Manchester United，Ssds=1，SplR=2025-07-01
- `client/21` UID 680 Old Trafford；Manchester：英文语言成员及公共区对照见 JSON。
- `client/3` 镜像逐字段字节比较：一致 401,716，不同 0，无对应行或路径 16。
- `client/21` 镜像逐字段字节比较：一致 157,218，不同 0，无对应行或路径 0。

## 剩余 held 与阻塞 VA

未建立可验证的完整属性链的字段继续标 `held`；无 4CC 的结论仅用于具有正向存储用途与作用域负证据的字段。列表见下及 JSON。

| 表 | 路径 | 阻塞 VA | 结论 |
|---|---|---|---|
| server/3 | `0/1` | `0x1408c9f00`, `0x1408cbff0`, `0x1408ed8b0` | 4B ordinal 拓宽到 CLUB+224，slot18 按 NATION 解析；Cext 对其只做保留/恢复，不是直接的 NATION 属性。 |
| server/3 | `0/5` | `0x1408ed8b0`, `0x1408c9f00` | Archive sends a six-byte block into CLUB+352. Only explicitly tracked setter masks are emitted. Do not infer fields by adjacent flags/bytes. |
| server/3 | `0/10` | `0x1408c9f00`, `0x1408cbff0`, `0x1408ed8b0` | 4B ordinal 拓宽到 CLUB+328；Cdof 分支在空输入时读取该值作足球总监回退（人名 resolver），不能据此绑定其写属性。 |
| server/3 | `0/11` | `0x1408c9f00`, `0x1408cc5c0`, `0x1408ed8b0` | 直接存到 CLUB+363；write slot19 镜像确认，未建立完整属性链。 |
| server/3 | `0/12` | `0x1408c9f00`, `0x1408cbff0`, `0x1408ed8b0`, `0x140dca3d0` | CLUB+272 指针向量计数；slot18 走 person resolver，尚未确证同一列表属性。 |
| server/3 | `0/12/*/0` | `0x1408c9f00`, `0x1408cbff0`, `0x1408ed8b0` | CLUB+272 元素为 ordinal→person 引用，未确证该元素的封装/4CC。 |
| server/3 | `0/13` | `0x1408c9f00`, `0x14115ae40`, `0x14115b190`, `0x14115fe40` | 构造 subtype 0 CLUB_FINANCE_BASE 或 subtype 1 CLUB_FINANCE；tag 本身未证属性。 |
| server/3 | `0/13/0/2` | `0x14115fe40`, `0x14115ae40` | Cpfa writes the entire byte; Cadm is an overlapping boolean view, not an additional byte. |
| server/3 | `0/13/0/3` | `0x14115fe40`, `0x14115ae40` | Three low-word day/month + high-word year packed dates followed by an age byte. |
| server/3 | `0/13/0/4` | `0x14115ae40`, `0x14115fe40`, `0x14115f350`, `0x1408ed8b0`, `0x140fc54b0`, `0x1408c9f00` | CLUB_FINANCE_BASE+8 dword；余额使用 +12；转会 / 工资预算另走 0x140fc54b0，未连接此持久槽。 |
| server/3 | `0/13/0/5` | `0x14115fe40`, `0x14115ae40` | Only +16/+20 have direct scoped properties here. Reader clamps +16 and normalizes +24/+28; +24/+28/+32 are not assigned by analogy. |
| server/3 | `0/13/1/0` | `0x1408c9f00`, `0x14115b190`, `0x1411608b0` | subtype 1 reader slot4 0x14115b190；真实 table_3 无此分支样本，W5 grammar 对触发硬失败。 |
| server/3 | `0/14/*/6` | `0x1408c9f00`, `0x1408ed560` | CLUB_OTHER_INCOME+18 u16；未找到同一对象编辑属性。 |
| server/3 | `0/14/*/8` | `0x1408c9f00`, `0x1408ed560` | CLUB_OTHER_INCOME+23 byte；未找到同一对象编辑属性。 |
| server/3 | `0/14/*/9` | `0x1408c9f00`, `0x1408ed560` | CLUB_OTHER_INCOME+16 word，版本转换后布局不等于属性。 |
| server/3 | `0/14/*/10` | `0x1408c9f00`, `0x1408ed560` | CLUB_OTHER_INCOME+12 dword；不同于 cash 的 +8。 |
| server/3 | `0/16` | `0x1408c9f00`, `0x1408ed8b0`, `0x1408cc5c0` | CLUB+360 word；不同于 Wrep 的 +358。 |
| server/3 | `0/18` | `0x140a69b90`, `0x140a8ab50`, `0x140a6bab0`, `0x140dca3d0`, `0x1408c9f00` | TEAM_CONTAINER+186 的首字节影响旧版本是否覆盖名称元数据；现代语义属性未确证。 |
| server/3 | `0/19` | `0x140a8ab50`, `0x140a69b90` | TCng setter writes byte +184 only; this archive read spans both +184 and +185. Only the low byte is verified. No public label/domain is assumed. |
| server/3 | `0/20` | `0x140a69b90`, `0x140a6b470`, `0x140a8ab50`, `0x140dca3d0`, `0x1408c9f00` | TEAM_CONTAINER+24：u32 紧凑引用向量（首队/球队容器实体）。尚无同一向量的公开属性绑定，不能按相邻偏移贴码。 |
| server/3 | `0/20/*/0` | `0x140a69b90`, `0x140a6b470`, `0x140a8ab50`, `0x1408c9f00` | TEAM_CONTAINER+24：u32 紧凑引用向量（首队/球队容器实体）。尚无同一向量的公开属性绑定，不能按相邻偏移贴码。 |
| server/3 | `0/21` | `0x140a69b90`, `0x140a6b470`, `0x140a8ab50`, `0x140dca3d0`, `0x1408c9f00` | TEAM_CONTAINER+48：u32 紧凑引用向量（独立于 +24 列表）。尚无同一向量的公开属性绑定，不能按相邻偏移贴码。 |
| server/3 | `0/21/*/0` | `0x140a69b90`, `0x140a6b470`, `0x140a8ab50`, `0x1408c9f00` | TEAM_CONTAINER+48：u32 紧凑引用向量（独立于 +24 列表）。尚无同一向量的公开属性绑定，不能按相邻偏移贴码。 |
| server/3 | `0/22` | `0x140a69b90`, `0x140a6b470`, `0x140a8ab50`, `0x140dca3d0`, `0x1408c9f00` | TEAM_CONTAINER+96：u32 紧凑引用向量（slot18 按 person resolver 解析）。尚无同一向量的公开属性绑定，不能按相邻偏移贴码。 |
| server/3 | `0/22/*/0` | `0x140a69b90`, `0x140a6b470`, `0x140a8ab50`, `0x1408c9f00` | TEAM_CONTAINER+96：u32 紧凑引用向量（slot18 按 person resolver 解析）。尚无同一向量的公开属性绑定，不能按相邻偏移贴码。 |
| server/3 | `0/23` | `0x140a69b90`, `0x140a6b470`, `0x140a8ab50`, `0x140dca3d0`, `0x1408c9f00` | TEAM_CONTAINER+120：u32 紧凑引用向量（slot18 按 person resolver 解析）。尚无同一向量的公开属性绑定，不能按相邻偏移贴码。 |
| server/3 | `0/23/*/0` | `0x140a69b90`, `0x140a6b470`, `0x140a8ab50`, `0x1408c9f00` | TEAM_CONTAINER+120：u32 紧凑引用向量（slot18 按 person resolver 解析）。尚无同一向量的公开属性绑定，不能按相邻偏移贴码。 |
| server/3 | `0/24` | `0x140a69b90`, `0x140a6b470`, `0x140a8ab50`, `0x140dca3d0`, `0x1408c9f00` | TEAM_CONTAINER+144：u32 紧凑引用向量（slot18 按 person resolver 解析）。尚无同一向量的公开属性绑定，不能按相邻偏移贴码。 |
| server/3 | `0/24/*/0` | `0x140a69b90`, `0x140a6b470`, `0x140a8ab50`, `0x1408c9f00` | TEAM_CONTAINER+144：u32 紧凑引用向量（slot18 按 person resolver 解析）。尚无同一向量的公开属性绑定，不能按相邻偏移贴码。 |
| server/3 | `0/25` | `0x140a69b90`, `0x140a6b470`, `0x140a8ab50`, `0x140dca3d0`, `0x1408c9f00` | TEAM_CONTAINER+72：count 后为 16B 记录，slot18 遍历并调用 0x140fdd980。尚无同一向量的公开属性绑定，不能按相邻偏移贴码。 |
| server/3 | `0/25/*/0` | `0x140a69b90`, `0x140a6b470`, `0x140a8ab50`, `0x1408c9f00` | TEAM_CONTAINER+72：count 后为 16B 记录，slot18 遍历并调用 0x140fdd980。尚无同一向量的公开属性绑定，不能按相邻偏移贴码。 |
| server/3 | `0/25/*/1` | `0x140a69b90`, `0x140a6b470`, `0x140a8ab50`, `0x1408c9f00` | TEAM_CONTAINER+72：count 后为 16B 记录，slot18 遍历并调用 0x140fdd980。尚无同一向量的公开属性绑定，不能按相邻偏移贴码。 |
| server/3 | `0/26/*/0` | `0x140a69b90`, `0x140a66e40`, `0x140a8f6b0`, `0x1408c9f00` | ALTERNATIVE_STADIUM 元素 +0（Calt 范围）；仅在子 setter 与 wire 子布局同时确证后才发布。 |
| server/3 | `0/26/*/1` | `0x140a69b90`, `0x140a66e40`, `0x140a8f6b0`, `0x1408c9f00` | ALTERNATIVE_STADIUM 元素 +8（Calt 范围）；仅在子 setter 与 wire 子布局同时确证后才发布。 |
| server/3 | `0/26/*/2` | `0x140a69b90`, `0x140a66e40`, `0x140a8f6b0`, `0x1408c9f00` | ALTERNATIVE_STADIUM 元素 +16（Calt 范围）；仅在子 setter 与 wire 子布局同时确证后才发布。 |
| server/3 | `0/26/*/3` | `0x140a69b90`, `0x140a66e40`, `0x140a8f6b0`, `0x1408c9f00` | ALTERNATIVE_STADIUM 元素 +24（Calt 范围）；仅在子 setter 与 wire 子布局同时确证后才发布。 |
| server/3 | `0/26/*/4` | `0x140a69b90`, `0x140a66e40`, `0x140a8f6b0`, `0x1408c9f00` | ALTERNATIVE_STADIUM 元素 +26（Calt 范围）；仅在子 setter 与 wire 子布局同时确证后才发布。 |
| server/3 | `0/26/*/5` | `0x140a69b90`, `0x140a66e40`, `0x140a8f6b0`, `0x1408c9f00` | ALTERNATIVE_STADIUM 元素 +30（Calt 范围）；仅在子 setter 与 wire 子布局同时确证后才发布。 |
| server/3 | `0/26/*/6` | `0x140a69b90`, `0x140a66e40`, `0x140a8f6b0`, `0x1408c9f00` | ALTERNATIVE_STADIUM 元素 +34（Calt 范围）；仅在子 setter 与 wire 子布局同时确证后才发布。 |
| server/3 | `0/26/*/7` | `0x140a69b90`, `0x140a66e40`, `0x140a8f6b0`, `0x1408c9f00` | ALTERNATIVE_STADIUM 元素 +35（Calt 范围）；仅在子 setter 与 wire 子布局同时确证后才发布。 |
| server/3 | `12/0` | `0x140f8b760`, `0x140f8b890`, `0x1408ed8b0` | LEAGUE_BODY_CLUB+368 紧凑 ordinal，经 slot18 使用 a3[3] 表解析；未找到可验证属性。 |
| server/3 | `12/2` | `0x1408c9f00`, `0x1408cbff0`, `0x1408ed8b0`, `0x140f8b760` | 4B ordinal 拓宽到 CLUB+224，slot18 按 NATION 解析；Cext 对其只做保留/恢复，不是直接的 NATION 属性。 |
| server/3 | `12/6` | `0x1408ed8b0`, `0x1408c9f00` | Archive sends a six-byte block into CLUB+352. Only explicitly tracked setter masks are emitted. Do not infer fields by adjacent flags/bytes. |
| server/3 | `12/11` | `0x1408c9f00`, `0x1408cbff0`, `0x1408ed8b0`, `0x140f8b760` | 4B ordinal 拓宽到 CLUB+328；Cdof 分支在空输入时读取该值作足球总监回退（人名 resolver），不能据此绑定其写属性。 |
| server/3 | `12/12` | `0x1408c9f00`, `0x1408cc5c0`, `0x1408ed8b0`, `0x140f8b760` | 直接存到 CLUB+363；write slot19 镜像确认，未建立完整属性链。 |
| server/3 | `12/13` | `0x1408c9f00`, `0x1408cbff0`, `0x1408ed8b0`, `0x140dca3d0`, `0x140f8b760` | CLUB+272 指针向量计数；slot18 走 person resolver，尚未确证同一列表属性。 |
| server/3 | `12/13/*/0` | `0x1408c9f00`, `0x1408cbff0`, `0x1408ed8b0`, `0x140f8b760` | CLUB+272 元素为 ordinal→person 引用，未确证该元素的封装/4CC。 |
| server/3 | `12/14` | `0x1408c9f00`, `0x14115ae40`, `0x14115b190`, `0x14115fe40`, `0x140f8b760` | 构造 subtype 0 CLUB_FINANCE_BASE 或 subtype 1 CLUB_FINANCE；tag 本身未证属性。 |
| server/3 | `12/14/0/1` | `0x14115ae40`, `0x140f8b760` | W5 已闭合 wire；未证同一接收对象的属性绑定。 |
| server/3 | `12/14/0/2` | `0x14115fe40`, `0x14115ae40` | Cpfa writes the entire byte; Cadm is an overlapping boolean view, not an additional byte. |
| server/3 | `12/14/0/3` | `0x14115fe40`, `0x14115ae40` | Three low-word day/month + high-word year packed dates followed by an age byte. |
| server/3 | `12/14/0/4` | `0x14115ae40`, `0x14115fe40`, `0x14115f350`, `0x1408ed8b0`, `0x140fc54b0`, `0x140f8b760` | CLUB_FINANCE_BASE+8 dword；余额使用 +12；转会 / 工资预算另走 0x140fc54b0，未连接此持久槽。 |
| server/3 | `12/14/0/5` | `0x14115fe40`, `0x14115ae40` | Only +16/+20 have direct scoped properties here. Reader clamps +16 and normalizes +24/+28; +24/+28/+32 are not assigned by analogy. |
| server/3 | `12/14/1/0` | `0x1408c9f00`, `0x14115b190`, `0x1411608b0`, `0x140f8b760` | subtype 1 reader slot4 0x14115b190；真实 table_3 无此分支样本，W5 grammar 对触发硬失败。 |
| server/3 | `12/15/*/1` | `0x1408c9f00`, `0x140f8b760` | W5 已闭合 wire；未证同一接收对象的属性绑定。 |
| server/3 | `12/15/*/2` | `0x1408c9f00`, `0x140f8b760` | W5 已闭合 wire；未证同一接收对象的属性绑定。 |
| server/3 | `12/15/*/3` | `0x1408c9f00`, `0x140f8b760` | W5 已闭合 wire；未证同一接收对象的属性绑定。 |
| server/3 | `12/15/*/4` | `0x1408c9f00`, `0x140f8b760` | W5 已闭合 wire；未证同一接收对象的属性绑定。 |
| server/3 | `12/15/*/5` | `0x1408c9f00`, `0x140f8b760` | W5 已闭合 wire；未证同一接收对象的属性绑定。 |
| server/3 | `12/15/*/6` | `0x1408c9f00`, `0x1408ed560`, `0x140f8b760` | CLUB_OTHER_INCOME+18 u16；未找到同一对象编辑属性。 |
| server/3 | `12/15/*/7` | `0x1408c9f00`, `0x140f8b760` | W5 已闭合 wire；未证同一接收对象的属性绑定。 |
| server/3 | `12/15/*/8` | `0x1408c9f00`, `0x1408ed560`, `0x140f8b760` | CLUB_OTHER_INCOME+23 byte；未找到同一对象编辑属性。 |
| server/3 | `12/15/*/9` | `0x1408c9f00`, `0x1408ed560`, `0x140f8b760` | CLUB_OTHER_INCOME+16 word，版本转换后布局不等于属性。 |
| server/3 | `12/15/*/10` | `0x1408c9f00`, `0x1408ed560`, `0x140f8b760` | CLUB_OTHER_INCOME+12 dword；不同于 cash 的 +8。 |
| server/3 | `12/16/*/1` | `0x1408c9f00`, `0x140f8b760` | W5 已闭合 wire；未证同一接收对象的属性绑定。 |
| server/3 | `12/16/*/2` | `0x1408c9f00`, `0x140f8b760` | W5 已闭合 wire；未证同一接收对象的属性绑定。 |
| server/3 | `12/16/*/3` | `0x1408c9f00`, `0x140f8b760` | W5 已闭合 wire；未证同一接收对象的属性绑定。 |
| server/3 | `12/17` | `0x1408c9f00`, `0x1408ed8b0`, `0x1408cc5c0`, `0x140f8b760` | CLUB+360 word；不同于 Wrep 的 +358。 |
| server/3 | `12/19` | `0x140a69b90`, `0x140a8ab50`, `0x140a6bab0`, `0x140dca3d0`, `0x140f8b760` | TEAM_CONTAINER+186 的首字节影响旧版本是否覆盖名称元数据；现代语义属性未确证。 |
| server/3 | `12/20` | `0x140a8ab50`, `0x140a69b90` | TCng setter writes byte +184 only; this archive read spans both +184 and +185. Only the low byte is verified. No public label/domain is assumed. |
| server/3 | `12/21` | `0x140a69b90`, `0x140a6b470`, `0x140a8ab50`, `0x140dca3d0`, `0x140f8b760` | TEAM_CONTAINER+24：u32 紧凑引用向量（首队/球队容器实体）。尚无同一向量的公开属性绑定，不能按相邻偏移贴码。 |
| server/3 | `12/21/*/0` | `0x140a69b90`, `0x140a6b470`, `0x140a8ab50`, `0x140f8b760` | TEAM_CONTAINER+24：u32 紧凑引用向量（首队/球队容器实体）。尚无同一向量的公开属性绑定，不能按相邻偏移贴码。 |
| server/3 | `12/22` | `0x140a69b90`, `0x140a6b470`, `0x140a8ab50`, `0x140dca3d0`, `0x140f8b760` | TEAM_CONTAINER+48：u32 紧凑引用向量（独立于 +24 列表）。尚无同一向量的公开属性绑定，不能按相邻偏移贴码。 |
| server/3 | `12/22/*/0` | `0x140a69b90`, `0x140a6b470`, `0x140a8ab50`, `0x140f8b760` | TEAM_CONTAINER+48：u32 紧凑引用向量（独立于 +24 列表）。尚无同一向量的公开属性绑定，不能按相邻偏移贴码。 |
| server/3 | `12/23` | `0x140a69b90`, `0x140a6b470`, `0x140a8ab50`, `0x140dca3d0`, `0x140f8b760` | TEAM_CONTAINER+96：u32 紧凑引用向量（slot18 按 person resolver 解析）。尚无同一向量的公开属性绑定，不能按相邻偏移贴码。 |
| server/3 | `12/23/*/0` | `0x140a69b90`, `0x140a6b470`, `0x140a8ab50`, `0x140f8b760` | TEAM_CONTAINER+96：u32 紧凑引用向量（slot18 按 person resolver 解析）。尚无同一向量的公开属性绑定，不能按相邻偏移贴码。 |
| server/3 | `12/24` | `0x140a69b90`, `0x140a6b470`, `0x140a8ab50`, `0x140dca3d0`, `0x140f8b760` | TEAM_CONTAINER+120：u32 紧凑引用向量（slot18 按 person resolver 解析）。尚无同一向量的公开属性绑定，不能按相邻偏移贴码。 |
| server/3 | `12/24/*/0` | `0x140a69b90`, `0x140a6b470`, `0x140a8ab50`, `0x140f8b760` | TEAM_CONTAINER+120：u32 紧凑引用向量（slot18 按 person resolver 解析）。尚无同一向量的公开属性绑定，不能按相邻偏移贴码。 |
| server/3 | `12/25` | `0x140a69b90`, `0x140a6b470`, `0x140a8ab50`, `0x140dca3d0`, `0x140f8b760` | TEAM_CONTAINER+144：u32 紧凑引用向量（slot18 按 person resolver 解析）。尚无同一向量的公开属性绑定，不能按相邻偏移贴码。 |
| server/3 | `12/25/*/0` | `0x140a69b90`, `0x140a6b470`, `0x140a8ab50`, `0x140f8b760` | TEAM_CONTAINER+144：u32 紧凑引用向量（slot18 按 person resolver 解析）。尚无同一向量的公开属性绑定，不能按相邻偏移贴码。 |
| server/3 | `12/26` | `0x140a69b90`, `0x140a6b470`, `0x140a8ab50`, `0x140dca3d0`, `0x140f8b760` | TEAM_CONTAINER+72：count 后为 16B 记录，slot18 遍历并调用 0x140fdd980。尚无同一向量的公开属性绑定，不能按相邻偏移贴码。 |
| server/3 | `12/26/*/0` | `0x140a69b90`, `0x140a6b470`, `0x140a8ab50`, `0x140f8b760` | TEAM_CONTAINER+72：count 后为 16B 记录，slot18 遍历并调用 0x140fdd980。尚无同一向量的公开属性绑定，不能按相邻偏移贴码。 |
| server/3 | `12/26/*/1` | `0x140a69b90`, `0x140a6b470`, `0x140a8ab50`, `0x140f8b760` | TEAM_CONTAINER+72：count 后为 16B 记录，slot18 遍历并调用 0x140fdd980。尚无同一向量的公开属性绑定，不能按相邻偏移贴码。 |
| server/3 | `12/27/*/0` | `0x140a69b90`, `0x140a66e40`, `0x140a8f6b0`, `0x140f8b760` | ALTERNATIVE_STADIUM 元素 +0（Calt 范围）；仅在子 setter 与 wire 子布局同时确证后才发布。 |
| server/3 | `12/27/*/1` | `0x140a69b90`, `0x140a66e40`, `0x140a8f6b0`, `0x140f8b760` | ALTERNATIVE_STADIUM 元素 +8（Calt 范围）；仅在子 setter 与 wire 子布局同时确证后才发布。 |
| server/3 | `12/27/*/2` | `0x140a69b90`, `0x140a66e40`, `0x140a8f6b0`, `0x140f8b760` | ALTERNATIVE_STADIUM 元素 +16（Calt 范围）；仅在子 setter 与 wire 子布局同时确证后才发布。 |
| server/3 | `12/27/*/3` | `0x140a69b90`, `0x140a66e40`, `0x140a8f6b0`, `0x140f8b760` | ALTERNATIVE_STADIUM 元素 +24（Calt 范围）；仅在子 setter 与 wire 子布局同时确证后才发布。 |
| server/3 | `12/27/*/4` | `0x140a69b90`, `0x140a66e40`, `0x140a8f6b0`, `0x140f8b760` | ALTERNATIVE_STADIUM 元素 +26（Calt 范围）；仅在子 setter 与 wire 子布局同时确证后才发布。 |
| server/3 | `12/27/*/5` | `0x140a69b90`, `0x140a66e40`, `0x140a8f6b0`, `0x140f8b760` | ALTERNATIVE_STADIUM 元素 +30（Calt 范围）；仅在子 setter 与 wire 子布局同时确证后才发布。 |
| server/3 | `12/27/*/6` | `0x140a69b90`, `0x140a66e40`, `0x140a8f6b0`, `0x140f8b760` | ALTERNATIVE_STADIUM 元素 +34（Calt 范围）；仅在子 setter 与 wire 子布局同时确证后才发布。 |
| server/3 | `12/27/*/7` | `0x140a69b90`, `0x140a66e40`, `0x140a8f6b0`, `0x140f8b760` | ALTERNATIVE_STADIUM 元素 +35（Calt 范围）；仅在子 setter 与 wire 子布局同时确证后才发布。 |
| client/3 | `0/1` | `0x1408c9f00`, `0x1408cbff0`, `0x1408ed8b0` | 4B ordinal 拓宽到 CLUB+224，slot18 按 NATION 解析；Cext 对其只做保留/恢复，不是直接的 NATION 属性。 |
| client/3 | `0/5` | `0x1408ed8b0`, `0x1408c9f00` | Archive sends a six-byte block into CLUB+352. Only explicitly tracked setter masks are emitted. Do not infer fields by adjacent flags/bytes. |
| client/3 | `0/8` | `0x140a69b90`, `0x140a8ab50`, `0x140a6bab0`, `0x140dca3d0`, `0x1408c9f00` | TEAM_CONTAINER+186 的首字节影响旧版本是否覆盖名称元数据；现代语义属性未确证。 |
| client/3 | `0/9` | `0x140a8ab50`, `0x140a69b90` | TCng setter writes byte +184 only; this archive read spans both +184 and +185. Only the low byte is verified. No public label/domain is assumed. |
| client/3 | `12/0` | `0x140f8b760`, `0x140f8b890`, `0x1408ed8b0` | LEAGUE_BODY_CLUB+368 紧凑 ordinal，经 slot18 使用 a3[3] 表解析；未找到可验证属性。 |
| client/3 | `12/2` | `0x1408c9f00`, `0x1408cbff0`, `0x1408ed8b0`, `0x140f8b760` | 4B ordinal 拓宽到 CLUB+224，slot18 按 NATION 解析；Cext 对其只做保留/恢复，不是直接的 NATION 属性。 |
| client/3 | `12/6` | `0x1408ed8b0`, `0x1408c9f00` | Archive sends a six-byte block into CLUB+352. Only explicitly tracked setter masks are emitted. Do not infer fields by adjacent flags/bytes. |
| client/3 | `12/9` | `0x140a69b90`, `0x140a8ab50`, `0x140a6bab0`, `0x140dca3d0`, `0x140f8b760` | TEAM_CONTAINER+186 的首字节影响旧版本是否覆盖名称元数据；现代语义属性未确证。 |
| client/3 | `12/10` | `0x140a8ab50`, `0x140a69b90` | TCng setter writes byte +184 only; this archive read spans both +184 and +185. Only the low byte is verified. No public label/domain is assumed. |
| server/21 | `0/14` | `0x140ec95f0`, `0x140ec4910` | Explicit bit(s) only; residual bits remain held. |
| server/21 | `0/22` | `0x140ec95f0`, `0x140ec4910` | Private Snft dispatch writes the exact byte. Kept held because the public name/enum is not established. |
| server/21 | `0/61` | `0x141b1c1e0`, `0x140ecb370`, `0x140ecc5e0`, `0x140ec95f0`, `0x140ec4910` | STADIUM_SIDE_LIST+64；0x140ecb370 写 1，访问器据其决定是否重建。未将缓存位误绑到 Ssds 子项。 |
| server/21 | `0/62` | `0x141b1c1e0`, `0x140ec52c0`, `0x140ecc5e0`, `0x140ec95f0`, `0x140ec4910` | STADIUM_SIDE_LIST+65；独立于 8×8 字节的看台数组，尚未证明其完整用途或 4CC。 |
| server/21 | `0/70` | `0x140ec95f0`, `0x140ec4910` | Two-byte common word, with explicit setter masks and reader string gate. Unknown bits remain held; Snew is an editor-time setter for the name-presence bit, not a separate row slot. |
| server/21 | `0/71` | `0x140ec4910`, `0x140ec95f0`, `0x140eca650` | STADIUM+184 与 Snam 的处理有关，Snam 实际字符串目的为 +64；不把缓存/标志字节标为名称。 |
| server/21 | `0/75` | `0x140ec4910`, `0x1408a0670`, `0x140ec95f0`, `0x140ec6a50` | STADIUM+60 的尾部日期，与 +40 SplR、+44 Sprl 等分离；未建立属性映射。 |
| client/21 | `0/0` | `0x140ec95f0`, `0x140ec4910` | Two-byte common word, with explicit setter masks and reader string gate. Unknown bits remain held; Snew is an editor-time setter for the name-presence bit, not a separate row slot. |
| client/21 | `0/1` | `0x140ec4910`, `0x140ec95f0`, `0x140eca650` | STADIUM+184 与 Snam 的处理有关，Snam 实际字符串目的为 +64；不把缓存/标志字节标为名称。 |
| client/21 | `0/5` | `0x140ec4910`, `0x1408a0670`, `0x140ec95f0`, `0x140ec6a50` | STADIUM+60 的尾部日期，与 +40 SplR、+44 Sprl 等分离；未建立属性映射。 |
