# COMP / TEAM 字段语义汇总（W12-W3）

## 结论与证据边界

本产物保留 W6-02 的 209 条逐路径字段记录，并新增 IDA 9.4/Hex-Rays、Frida 启动观察及 ext3 census 核验。L4 hooks 成功安装，但 40 秒内未加载数据库，故无实测对象值；held 项未猜名，目标仍未完全闭合。

## 覆盖率（W6-02 基线）

| 表 | 路径总数 | 具名 | 内部 | held |
|---|---:|---:|---:|---:|
| server/25 | 188 | 74 | 1 | 113 |
| client/25 | 63 | 30 | 0 | 33 |
| server/24 | 91 | 37 | 9 | 45 |

held 项比例：server/25 113/188，client/25 33/63，server/24 45/91。业务命名覆盖率未增加；另新增 TEAM 20 个 wire destination offset/width/version gate 证据，不计入具名字段。

## COMP/TEAM 字段逐路径清单

结构化明细见 `comp_team_full_semantics.json` 的 `fields` 数组，包含路径、偏移、宽度/类型、4CC/中英文名（若已有）、reader/handler VA、证据与 held 原因。
- client/25 / held: 33
- client/25 / named: 1
- server/24 / held: 45
- server/24 / named: 11
- server/25 / held: 113
- server/25 / internal_persisted_field: 1
- server/25 / named: 5

## comps.dbc 16 个重点码

档案包含 1340 成员、重建 899 个 code，成员 roundtrip diff=0；静态基线状态计数：`{'static_use_verified': 10, 'generic_role_verified': 4, 'registered_name': 869, 'partial': 8, 'unknown': 8}`。

### 8 个 unknown
- `cann`：仍为 unknown；owner=unknown；停止 VA=0x14081850c。详见 JSON 中原始静态证据。
- `idms`：仍为 unknown；owner=unknown；停止 VA=0x14081850c。详见 JSON 中原始静态证据。
- `raw 16967d20`：仍为 unknown；owner=unknown；停止 VA=0x14081850c。详见 JSON 中原始静态证据。
- `stan`：仍为 unknown；owner=unknown；停止 VA=0x140ffd578。详见 JSON 中原始静态证据。
- `CHst`：仍为 unknown；owner=unknown；停止 VA=0x1407fe1d7。详见 JSON 中原始静态证据。
- `YDpH`：仍为 unknown；owner=unknown；停止 VA=0x14081850c。详见 JSON 中原始静态证据。
- `ifmh`：仍为 unknown；owner=unknown；停止 VA=0x14081850c。详见 JSON 中原始静态证据。
- `vrvr`：仍为 unknown；owner=unknown；停止 VA=0x14081850c。详见 JSON 中原始静态证据。

### partial codes
- `CCin`：Start-date sort byte / 开始日期排序字节；VA=0x14015308a；owner=unknown。
- `Calt`：City signed-word field / 城市记录的有符号双字节字段；VA=0x140eec58b；owner=unknown。
- `Catt`：City signed-byte field / 城市记录的有符号字节字段；VA=0x140eec593；owner=unknown。
- `Cinh`：City signed-byte field / 城市记录的有符号字节字段；VA=0x140eec4cb；owner=unknown。
- `dbnm`：Database name field / 数据库名称字段；VA=0x1405ff2d1；owner=unknown。
- `DPcd`：Date input to competition rule date calculation / 赛事规则日期计算输入；VA=0x141155840；owner=unknown。
- `MRfd`：Fixture-date input to rule calculation / 规则计算的比赛日期输入；VA=0x141155930；owner=unknown。
- `NRfd`：Fixture-date input to rule calculation / 规则计算的比赛日期输入；VA=0x141158490；owner=unknown。

## 未闭合项

- `table_extra_24`：已有 ext3 census 证实 server 100,930 行、82B stride、diff=0，owner 与 server/24 行数吻合；仅采样前 10 个 4B slot（off 4..40），非完整逐字段语义，见 JSON `table_extra_24_evidence`。
- `Ccre`、`ccrt`、`Clmf`、`Cuf1`、`TCln`、`Tlps`、`Tolp`、`Tlpn`、`Tlpo`：未凭字节串猜名称；已有 COMP ccrt 语义见字段数组可检索条目。
- 本轮新增静态核验：TEAM reader `editor.exe!0x140F9D460` 的 Hex-Rays listing 确认 20 个 fixed destination offset 与宽度（清单见 JSON `team_prefix_wire_reads`），但仍不能命名业务语义。
- 动态：使用 `frida.spawn/attach/script.load/resume` 启动隔离 profile 子进程，成功安装 9 个 hook；40 秒内没有 DB 文件打开及目标 reader 调用，故没有观察到对象样本。只在 finally 中 `frida.kill(pid)` 清理本进程；未触碰 PID 27880。
- IDA 9.4 idapro 在独立副本上成功打开数据库并 Hex-Rays decompile 9 个重点函数（含三个 startup/load 路径）（TEAM reader、COMP reader/property dispatcher、TEAM helpers）；后续额外长函数 decompile 超时，留存已完成的 C 文件和运行记录。
- IDA 字节搜索定位到 COMP/TEAM 相关 4CC 字面量使用点，原始命中/所属函数 RVA 见 JSON `fourcc_static_hits`；字符串出现不等价于 handler 语义闭合。

## 新增 TEAM 静态闭合（wire offsets only）

`0x140F9D460` 中 TEAM 读取器通过 reader vtable slot +40 写入 `a1+offset`。可确定的 offset/宽度：`+0xB8/+0xBC/+0xE0/+0xC0/+0xCC/+0xD0/+0xD4/+0xD8/+0xC4/+0xC8` 为 u32，`+0xE4/+0xE5/+0xE6/+0xE8/+0xEA/+0xE9/+0xEB/+0xEC/+0xE7` 为 u8，`+0xDC` 为版本门控 u32（>=0xE93）。版本 <0xE94 时 `+0xE9` 由 `+0xEA` 复制；版本 >=0xE94 时独立读取。每次读取后检查 reader status。20 项都仍标为内部 wire read/unmapped，不臆测字段业务名。

## 关键既有静态发现

- W6-02 报告确认 `AdLe` 备选联赛级别存储于 COMP+0x108 的 6 字节元素；`ccrt` 经 crowd_tendencies 路由至同一 WORD。
- TEAM 四个上季字段由 CLUB 别名委派；`+0x2f` 控制 `+0x30` fixup。
- W6-05 对 comps.dbc 规则成员全量重建为 diff=0，主注册表静态核验；unknown/partial 保持原状态。

## 输出校验

JSON 是基线证据的逐条保真汇编，不应被视为完整语义闭合报告。
