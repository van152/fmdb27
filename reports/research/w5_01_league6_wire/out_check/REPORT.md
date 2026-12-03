# W5-01B — FM27 联赛主表 held 续攻

二进制：`editor.exe` (`20b00d9a52281ef4eeb28af70450d00043578d516280b28a4f4c1a2c1f239002`)，L3 静态反编译与离线 Unicorn；L4=0。

6 张 server 表具名 **159 → 252 / 877（28.7%）**；确证内部字段 30，合计 32.2%，held 595。**未达到 ≥450 具名或 ≥65% 综合门槛。**

| 表 | 列 | W5-01 具名 | W5-01B 具名 | 本轮新增 | 已证内部 | held | Unicorn 行 |
|---|---:|---:|---:|---:|---:|---:|---:|
| server/3 | 131 | 14 | 30 | +16 | 0 | 101 | 51 |
| server/9 | 281 | 25 | 44 | +19 | 21 | 216 | 502 |
| server/10 | 108 | 7 | 15 | +8 | 0 | 93 | 251 |
| server/21 | 78 | 68 | 68 | +0 | 0 | 10 | 50 |
| server/24 | 91 | 26 | 26 | +0 | 9 | 56 | 512 |
| server/25 | 188 | 19 | 69 | +50 | 0 | 119 | 51 |
| client/3 | 21 | 12 | 12 | +0 | 0 | 9 | 51 |
| client/9 | 39 | 11 | 11 | +0 | 5 | 23 | 502 |
| client/10 | 43 | 6 | 7 | +1 | 0 | 36 | 251 |
| client/21 | 8 | 5 | 5 | +0 | 0 | 3 | 50 |
| client/25 | 63 | 14 | 29 | +15 | 0 | 34 | 50 |

## 证据与边界

- W2 按行和成员 footer 闭合；逐条对比 W1 并补 replay，共 2321 行。逐字段对齐半开字节区间；字符串长度及正文单独核对；合并读按确切字节位移拆分。
- 非 `this` 保留临时量、分配内偏移与可重复观测的指针路径；指针同值不等同类归属。转存可追踪的 stack 字段优先连接同一对象的属性处理器。
- 不使用全局偏移兜底或区间贴码。旧 EXT2 剔除记录：{'array_region': 2028, 'global_exact_primary': 240}；包括 CLUB `this+0x8` 身份尾块被误挂 `play`。
- 主表具名列中有 160 条含非 `this` 读。`STADIUM_SIDE_LIST` 8 个元素按 stride 8 绑定 `capc` / `sage` / `cond` 与逐位属性；`Sscl` 按字节索引绑定。
- `CPdl` 仅将确切的向量计数归入主表具名数。另列 0x1410e3aa0 / 0x1410e3cf0 的静态叶子布局；真实成员未走该分支，未知前缀 tag 保持未确定。
- `held` 明细含阻塞 VA；未命中提取器不等同于没有 4CC。内部字段仅沿用 EXT3 同表、同偏移、同调用点的静态负证据。
- FK 候选保留来源及命中率，不把统计 UID 命中当成 4CC。读取业务码按原始 wire 值输出，不自动将 ordinal 误当数据库 UID。
- 具名列提供人工中译；枚举仅发出 XML 索引中有精确关联的定义。终态堆指针扫描只给存储路径候选，不用于按邻近偏移命名。
- COMP：`0x1407ee200` → `0x14080b800`，闭合赛事父子引用、地区联赛边界、球员角色、4×5 媒体设置、注册球队记录、冬季用球及 VAR/门线技术叶子；记录版本字节未贴码。
- CLUB：`0x1408c9f00:1411` ↔ `0x1408ed8b0:2919` 证实训练基地；`Coin`（`0x1408c3710` → `0x1408ed560`）与 `Crdl`（`0x1408ed8b0:4261–4327`）闭合已确认的列表叶字段。`CLUB_FINANCE_BASE` 通过 vtable `0x141d6ab78+24` 进入 `0x14115fe40`，独立切片不计整列为具名。
- NATION：`0x140abd160` ↔ `0x140ac2960` 证实大洲、语言/百分比和协议/起止日期；NTC：`0x140ad46f0` ↔ `0x140adcea0` 与三个叶处理器证实国家/大洲/地区三组转会偏好。
- 仍未闭合：COMP 赛制/历史/奖金等剩余列表；CLUB 其它财务、球衣/设施路径；NTC 两个 FUTURE_REGEN 向量只确认到构造器 `0x140f30640` 和 reader `0x140f31610`，未找到完整属性链；TEAM 仍为 26 具名列，+47/+48 的引用路由虽有证据，但没有确认可写 4CC。没有新增 `internal_persisted`，不把缺失证据当反证。

## 真实样本（L2）

- `server/3`：7 行。
  - UID 602 Arsenal：Nation=139；City=1040；Rich Benefactor=0；Other Income=7；Regional Divisions=7；Training Ground=19682
  - UID 680 Manchester United：Nation=139；City=1075；Rich Benefactor=0；Other Income=28；Regional Divisions=7；Training Ground=19696
  - UID 1708 Barcelona：Nation=170；City=344；Rich Benefactor=0；Other Income=20；Regional Divisions=5；Training Ground=31221
- `server/9`：12 行。
  - UID 110 China PR：Nation Transfer Preferences=14；Continent Transfer Preferences=5；Region Transfer Preferences=14；Youth Rating=60
  - UID 765 England：Nation Transfer Preferences=3；Continent Transfer Preferences=0；Region Transfer Preferences=0；Youth Rating=135
  - UID 2000169488 China PR：Nation Transfer Preferences=9；Continent Transfer Preferences=0；Region Transfer Preferences=0；Youth Rating=106
  - UID 2000169621 England：Nation Transfer Preferences=0；Continent Transfer Preferences=0；Region Transfer Preferences=0；Youth Rating=161
- `server/10`：6 行。
  - UID 110 China PR：Continent=1
  - UID 765 England：Continent=2
- `server/21`：5 行。
  - UID 680 Old Trafford：Capacity=74879
- `server/24`：19 行。
  - UID 110 China PR：Reputation=4200；Stadium=4294967295；Team Type=0
  - UID 602 Arsenal：Reputation=8950；Stadium=7706；Team Type=0
  - UID 680 Manchester United：Reputation=8150；Stadium=71；Team Type=0
  - UID 765 England：Reputation=9600；Stadium=1229；Team Type=0
  - UID 1708 Barcelona：Reputation=9100；Stadium=414；Team Type=0
- `server/25`：6 行。
  - UID 11 Premier League：Foreground Colour=[248, 248, 248, 255]；Background Colour=[56, 0, 48, 255]；Trim Colour=[0, 0, 0, 255]；Division Level=0；Trophy Type=7；Reputation=189；Video Assistant Referee=2
  - UID 67 Spanish First Division：Foreground Colour=[248, 248, 248, 255]；Background Colour=[88, 40, 16, 255]；Trim Colour=[88, 40, 16, 255]；Division Level=0；Trophy Type=0；Reputation=180；Video Assistant Referee=3
  - UID 130931 Chinese Super League：Foreground Colour=[232, 56, 88, 255]；Background Colour=[144, 32, 56, 255]；Trim Colour=[248, 248, 248, 255]；Division Level=0；Trophy Type=9；Reputation=101；Video Assistant Referee=3

样本逐行复核英超级别、曼联/阿森纳等一线队的联赛和主场、老特拉福德的城市与容量，以及英格兰/中国的 NATION–NTC–TEAM 引用。
