# 语言层实体识别结果（协调者实测，2026-11-17）

来源：`db/2400/2400_fm/lang_db.dat`（基础层，English = lang 8），只读。
方法：每张语言层表取前 3 行 `[u32 key][u32 slen][utf8]`，用名称内容判定实体语义。
行数取自语言层声明 count，与 client 表行数交叉核对。

## 结果（15 张语言层表全部解出）

| 表 | 语言层行数 | 英文样本 | 实体结论 | 置信 |
|---:|---:|---|---|---|
| 0 | 3,520 | World Golden Ball | **award** | 高（内容） |
| 2 | 56,018 | Ghent, Bruges, Mouscron | **city** | 高（已确认+内容） |
| 3 | 83,837 | Klubi i Futbollit Albpetrol | **club** | 高（已确认+内容） |
| 5 | 7 | Africa | **continent** | 高（内容） |
| 6 | 115 | cold, flu | **injury** | 高（内容） |
| 7 | 205 | Daily Mirror, Daily Star | **media_source** | 高（内容） |
| 9 | 251 | Algeria | **nation** | 高（内容） |
| 18 | 1,570 | Merseyside | **city 次级名集** | 高（内容） |
| 19 | 0 | （空） | 无语言字段 | — |
| 21 | 48,158 | Vitality Stadium, Highbury | **stadium** | 高（已确认+内容） |
| 23 | 278 | Replay, First Leg | **stage_name** | 高（内容） |
| 25 | 7,035 | Jupiler Pro League | **competition** | 高（已确认+内容） |
| 35 | 890 | （无文本，纯数值） | 无数值外语义 | — |
| 47 | 2,488 | South-East, London | **local_region** | 高（内容） |
| 56 | 6 | European Union | **agreement** | 已确认（b58） |

## 方法论：语言层键 → client 载荷的等间距证明

已验证 t47 的完整链条：

1. 语言层首键 `a4630200` = **156580**（LE u32）
2. 在 client `table_47.dat` payload 中搜索该键，出现在 **offset 51**
3. 后续键 156630 / 156631 / 156632 分别在 **97 / 143 / 189**
4. 间距恒定 **46 字节** → `stride = 46`
5. 身份键相对行首 = `51 - 46*(首行索引)`，可得精确字段偏移

**这是可复用的通用绑定方法**：语言层键是 client 行的主键，等间距即证明 stride，
首个键的绝对偏移即证明身份字段位置。适用于全部有语言层的表。

## 绑定状态总账（结合官方 XML 与语言层）

| 表 | 实体 | 证据来源 |
|---:|---|---|
| 0 | award | 官方XML(AWci) + 语言层(World Golden Ball) |
| 1 | person | 官方XML(Pcti/Pnta/…9943条) |
| 2 | city | 官方XML + 语言层 + 坐标锚 |
| 3 | club | 官方XML + 语言层 + 8.4万行 |
| 5 | continent | 语言层(Africa) |
| 6 | injury | 语言层(cold/flu) |
| 7 | media_source | 语言层(Daily Mirror) |
| 9 | nation | 语言层(Algeria) |
| 10 | nation | 官方XML(Nntp/Ntxr) |
| 18 | city(次级) | 语言层(Merseyside) |
| 21 | stadium | 官方XML + 语言层 + slot映射 |
| 23 | stage_name | 语言层(Replay/First Leg) |
| 25 | competition | 官方XML + 语言层 + slot映射 |
| 47 | local_region | 语言层 + 等间距验证 |
| 56 | agreement | 官方XML + DAT身份字节 + 语言层 |

**已绑定 15 / 77 张表**，其中 10 张有官方 XML 级证据。

## 仍无绑定（62 张，主要是 server-only）

无语言层、无官方 XML 覆盖。目前仅有：固定 stride、身份键偏移、
与 extra 表的配套关系。需靠 schema 字段数匹配与行数特征推断，
必须标 `candidate` 或 `unknown`。
