# W6-02 — COMP / TEAM L3 静态闭合

复用既有 IDA 语料，全部地址均属 `editor.exe`。L2 重新读取真实 v4000 档案；L4 = 0。

| 表 | 总路径 | 具名前 → 后 | 内部前 → 后 | Held 前 → 后 |
|---|---:|---:|---:|---:|
| `server/25` | 188 | 69 → 74 | 0 → 1 | 119 → 113 |
| `client/25` | 63 | 29 → 30 | 0 → 0 | 34 → 33 |
| `server/24` | 91 | 26 → 37 | 9 → 9 | 56 → 45 |

## 关键 L3 证据

- **COMP 备选联赛级别**：`0x1407ef236` 读 `AdLe` 计数；`0x1407ef68a` 写入 `COMP+0x108` 的 6 字节元素向量。`0x14080c1b3` / `0x14080fc13` 将编辑操作路由至 `0x141197170`；级别写元素 `+4`（输入减一），起止年写 `+0/+2`。
- **COMP 观众倾向**：server/client 共用 `0x1407ee72b`，`ccrt` 在 `0x14080c58d` 解码，`0x14080c5b1` 引用 `crowd_tendencies`，`0x14080c5e2` 写同一 WORD。
- **COMP HKE 内部字节**：`0x1407ef216` 传递 `COMP+0xd8`；`0x1407ecd32` 读子记录 `+0x16`。getter/setter 入口的 `0x58201` 掩码只允许 `HKEd/m/s/t/v`。共同子 handler 读写 `+0x16` 的唯一 case 是 `VARf`，不进入 HKE 路由。
- **TEAM**：四个上季字段由 CLUB 别名显式委派至 TEAM setter；JSON 分别保存别名比较、传入 TEAM 4CC 和实际写指令。`+0x2f` 控制 `+0x30` fixup：`0x140be854b`（CLUB）或 `0x140be8525`（NTC）。`Tisn` 为 `==1` 的 getter；`Cclu` 仅是 CLUB 分支 getter，不是球队归属 setter；NTC 分支仍 held。
- **条件绑定**：`COMP+0x1a9` 的 3 个已证 bit 属性与工资叶子的 8 对 selector/4CC 只写入 `conditional_projections`，不把整个字节或通用向量列误计为具名。
- **高价值但未闭合**：`COMP_HISTORY` inline loader `0x1410d6410` 不等于在全局记录中按 COMP 筛选的 `chst`；扣分 loader `0x1410e3aa0` 当前无非空记录。TEAM 阵型／国字号附加记录、奖金／注册／转播等未建立的业务映射保留 held，不借用相邻偏移或其他 XML 字段的名称。

## L2：真实档案交叉核验

三张目标表和三个参照表的载荷 SHA-256 均与 W5-01B 一致；所有成员的行边界和 footer 闭合，三张目标表的列跨度逐行验证。

| 赛事 | UID | server/client `ccrt` | 同值的两个未定语义镜像列 | `AdLe` 数量 | VAR/HKE 存在位 |
|---|---:|---:|---|---:|---|
| Premier League | 11 | 0 | 106721000 / 7322 | 0 | 1/1 |
| La Liga | 67 | 0 | 31303122 / 7247 | 0 | 1/1 |
| CSL | 130931 | 0 | 4672599 / 4465 | 0 | 1/0 |

| 球队 | UID | +47 | +48 档案 ordinal → 归属 | 上季联赛 | 上季名次 | 已具名声望参照 |
|---|---:|---:|---|---|---:|---:|
| Arsenal | 602 | 0 | 387 → server/3 UID 602 | 7 → UID 11 | 1 | 8950 |
| Manchester United | 680 | 0 | 464 → server/3 UID 680 | 7 → UID 11 | 3 | 8150 |
| China PR | 110 | 1 | 55 → server/9 UID 110 → server/10 ordinal 55 | 0xffffffff（无） | 0 | 4200 |

全量：TEAM flag 10 的 100,428 行路由值为 0；flag 11 的 502 行为 1。`AdLe` 非空 134 行（如 UID 62：首项原始级别 2、起止 1991–2013），HKE 额外字节实读 58 次。原始样本和成员偏移见 JSON；不把样本相等当作 handler 证据。

## 剩余 held 与阻塞地址

`reader_va` 在可定位时为实际调用指令；仅知委派或无现库分支的占位不伪造读取点。

### `server/25`

| 路径 | 实读行数 | 阻塞 VA | 原因 |
|---|---:|---|---|
| `0/0` | 8084 | `0x1407ee246`, `0x1407ee200`, `0x14080b800` | memory destination proven; no unique width- and class-scoped 4CC |
| `0/1` | 8084 | `0x1407ee26a`, `0x1407ee200`, `0x14080b800` | memory destination proven; no unique width- and class-scoped 4CC |
| `0/2` | 8084 | `0x1407ee278`, `0x1407ee282`, `0x1410d6200`, `0x14080b800`, `0x1410d61d0` | Read into a temporary with no subsequent use. Not an object field. |
| `0/6` | 8084 | `0x1407ee282`, `0x1410d62f2`, `0x1410d630c`, `0x1410d6317`, `0x1410d631d`, `0x1410d6320`, `0x14080b800`, `0x1410d61d0` | Unpacking and exact destination are proved, but this palette slot has no verified editor binding. |
| `0/7` | 8084 | `0x1407ee282`, `0x1410d6338`, `0x1410d634e`, `0x1410d6359`, `0x1410d635f`, `0x1410d6362`, `0x14080b800`, `0x1410d61d0` | Unpacking and exact destination are proved, but this palette slot has no verified editor binding. |
| `0/8` | 8084 | `0x1407ee282`, `0x1410d6369`, `0x1410d637c`, `0x14080b800`, `0x1410d61d0` | Single byte from the palette subreader; no named same-storage handler. |
| `0/9` | 8084 | `0x1407ee2a8`, `0x1407ee200`, `0x14080b800` | memory destination proven; no unique width- and class-scoped 4CC |
| `0/9/0/1` | 8084 | `0x1407ee2f7`, `0x1407ee200`, `0x14080b800` | memory destination proven; no unique width- and class-scoped 4CC |
| `0/9/0/2` | 8084 | `0x14080c277`, `0x14080d59d`, `0x1407fcc42`, `0x1407ee318`, `0x1407ee200`, `0x14080b800` | Setter/getter select same byte; no independent name. |
| `0/9/0/4` | 8084 | `0x1407ee34d`, `0x1410d36b0`, `0x1410d36da`, `0x14080b800`, `0x1410d3680` | Version selects the seven-current-byte or six-legacy-byte read path; it is not an editor property. |
| `0/9/0/12` | 8084 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x1407ee36e`, `0x1407ee200`, `0x14080b800` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/9/0/12/0/0` | 0 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x14080b800`, `0x140811a00` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/9/0/12/0/1` | 0 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x14080b800`, `0x140811a00` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/9/0/12/0/2` | 0 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x14080b800`, `0x140811a00` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/9/0/12/0/3` | 0 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x14080b800`, `0x140811a00` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/9/0/12/0/4` | 0 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x14080b800`, `0x140811a00` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/9/0/12/0/5` | 0 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x14080b800`, `0x140811a00` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/9/0/12/0/6` | 0 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x14080b800`, `0x140811a00` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/9/0/12/0/7` | 0 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x14080b800`, `0x140811a00` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/9/0/12/0/8` | 0 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x14080b800`, `0x140811a00` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/9/0/12/0/9` | 0 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x14080b800`, `0x140811a00` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/9/0/12/0/10` | 0 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x14080b800`, `0x140811a00` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/9/0/12/0/11` | 0 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x14080b800`, `0x140811a00` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/9/0/12/1/0` | 0 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x14080b800`, `0x140811a00` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/9/0/12/1/1` | 0 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x14080b800`, `0x140811a00` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/9/0/12/1/2` | 0 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x14080b800`, `0x140811a00` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/9/0/12/1/3` | 0 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x14080b800`, `0x140811a00` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/9/0/12/1/4` | 0 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x14080b800`, `0x140811a00` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/9/0/12/1/5` | 0 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x14080b800`, `0x140811a00` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/9/0/12/1/6` | 0 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x14080b800`, `0x140811a00` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/9/0/12/1/7` | 0 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x14080b800`, `0x140811a00` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/9/0/12/1/8` | 0 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x14080b800`, `0x140811a00` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/9/0/12/1/9` | 0 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x14080b800`, `0x140811a00` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/9/0/12/1/10` | 0 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x14080b800`, `0x140811a00` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/9/0/12/1/11` | 0 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x14080b800`, `0x140811a00` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/9/0/12/1/12` | 0 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x14080b800`, `0x140811a00` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/9/0/12/1/13` | 0 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x14080b800`, `0x140811a00` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/9/0/12/2/0` | 8084 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x1407ee200`, `0x14080b800` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/9/0/12/2/1` | 8084 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x1407ee200`, `0x14080b800` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/9/0/12/2/2` | 8084 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x1407ee200`, `0x14080b800` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/9/0/12/2/3` | 8084 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x1407ee200`, `0x14080b800` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/9/0/12/2/4` | 8084 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x1407ee200`, `0x14080b800` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/9/0/12/2/5` | 8084 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x1407ee200`, `0x14080b800` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/9/0/12/2/6` | 8084 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x1407ee200`, `0x14080b800` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/9/0/12/2/7` | 8084 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x1407ee200`, `0x14080b800` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/9/0/12/2/8` | 8084 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x1407ee200`, `0x14080b800` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/9/0/12/2/9` | 8084 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x1407ee200`, `0x14080b800` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/9/0/12/2/10` | 8084 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x1407ee200`, `0x14080b800` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/9/0/12/2/11` | 8084 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x1407ee200`, `0x14080b800` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/9/0/12/2/12` | 8084 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x1407ee200`, `0x14080b800` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/9/0/12/2/13` | 8084 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x1407ee200`, `0x14080b800` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/9/0/12/2/14` | 8084 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x1407ee200`, `0x14080b800` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/9/0/13` | 8084 | `0x1407ee440`, `0x1407ee200`, `0x14080b800` | memory destination proven; no unique width- and class-scoped 4CC |
| `0/9/0/14` | 8084 | `0x1407ee46f`, `0x1407ee200`, `0x14080b800` | memory destination proven; no unique width- and class-scoped 4CC |
| `0/9/0/15` | 8084 | `0x1407ee4b5`, `0x1407ee200`, `0x14080b800` | memory destination proven; no unique width- and class-scoped 4CC |
| `0/9/1/0` | 0 | `0x1407ee4f7`, `0x1407ee511`, `0x14080b800`, `0x140811a00` | The tag==4 branch is not exercised by any v4000 server row; scoped setter is unproven. |
| `0/9/1/1` | 0 | `0x1407ee4f7`, `0x1407ee511`, `0x14080b800`, `0x140811a00` | The tag==4 branch is not exercised by any v4000 server row; scoped setter is unproven. |
| `0/12` | 8084 | `0x14080bc47`, `0x14080bc91`, `0x1407ee5ec`, `0x1407ee200`, `0x14080b800` | Setter and fixup resolve a CLUB reference; exact business role is unknown. |
| `0/16` | 8084 | `0x1407ee776`, `0x1407ee200`, `0x14080b800` | pointer/vector path or temporary is observed; property handler link not proven |
| `0/17` | 8084 | `0x1407f926d`, `0x1407f92a0`, `0x1407ee7b8`, `0x1407ee200`, `0x14080b800` | Gated getter sign-extends the byte; no independent business label. |
| `0/18` | 8084 | `0x1407f9eb0`, `0x1407f9ebd`, `0x1407ee7dc`, `0x1407ee200`, `0x14080b800` | Direct i16 getter; cdif is a different computed property. |
| `0/19` | 8084 | `0x1407f9da4`, `0x1407fd82b`, `0x1407ee800`, `0x1407ee200`, `0x14080b800` | Direct i16 getter; name not independently established. |
| `0/20` | 8084 | `0x1407ee824`, `0x1407ee200`, `0x14080b800` | memory destination proven; no unique width- and class-scoped 4CC |
| `0/21` | 8084 | `0x1407ee848`, `0x1407ee200`, `0x14080b800` | memory destination proven; no unique width- and class-scoped 4CC |
| `0/22` | 8084 | `0x1407ee86c`, `0x1407ee200`, `0x14080b800` | memory destination proven; no unique width- and class-scoped 4CC |
| `0/23` | 8084 | `0x1407ee890`, `0x1407ee200`, `0x14080b800` | memory destination proven; no unique width- and class-scoped 4CC |
| `0/24` | 8084 | `0x1407ee9bc`, `0x1407eeab9`, `0x1407eeae7`, `0x1407ee9b0`, `0x1407ee200`, `0x14080b800` | Ring/count gates and load are proved; not the AdLe list. |
| `0/24/*/0` | 0 | `0x1407ee9bc`, `0x1407eeab9`, `0x1407eeae7`, `0x14080b800`, `0x140811a00` | Ring/count gates and load are proved; not the AdLe list. |
| `0/25` | 8084 | `0x1407eeb9a`, `0x14080c645`, `0x1407fd8b4`, `0x1407eeb0a`, `0x1407ee200`, `0x14080b800` | Literal allocation name; current member never activates inline COMP_HISTORY. chst edits separate records selected from a global store by COMP pointer. |
| `0/25/0/0` | 0 | `0x1407eeb9a`, `0x14080c645`, `0x1407fd8b4`, `0x14080b800`, `0x140811a00` | Literal allocation name; current member never activates inline COMP_HISTORY. chst edits separate records selected from a global store by COMP pointer. |
| `0/26` | 8084 | `0x1407eebbd`, `0x1407ee200`, `0x14080b800` | memory destination proven; no unique width- and class-scoped 4CC |
| `0/27` | 8084 | `0x1407eebe1`, `0x1407ee200`, `0x14080b800` | Only scoped bit masks are bound; the complete byte is not a single 4CC. |
| `0/28` | 8084 | `0x1407eec05`, `0x1407ee200`, `0x14080b800` | memory destination proven; no unique width- and class-scoped 4CC |
| `0/31` | 8084 | `0x1407eec97`, `0x1407eeca8`, `0x1408c1a0c`, `0x1407eec6e`, `0x1407ee200`, `0x14080b800` | Helper reads a u32 count. The nested non-empty grammar and editor binding have not been observed. |
| `0/31/0/0` | 0 | `0x1407eec97`, `0x1407eeca8`, `0x1408c1a0c`, `0x14080b800`, `0x140811a00` | Helper reads a u32 count. The nested non-empty grammar and editor binding have not been observed. |
| `0/31/0/0/0/0` | 0 | `0x1407eec97`, `0x1407eeca8`, `0x1408c1a0c`, `0x14080b800`, `0x140811a00` | Helper reads a u32 count. The nested non-empty grammar and editor binding have not been observed. |
| `0/32/*/0` | 45 | `0x1410ae230`, `0x14080b800`, `0x1410ae200` | Version gate selects the +0xb byte; the control is not stored as a property. |
| `0/32/*/4` | 45 | `0x1410aea90`, `0x1410ae2ca`, `0x14080b800`, `0x1410ae200` | Reader gate >=2. Child setter only covers +0, +8 and +0xa; absence from all getter routes not established. |
| `0/33` | 8084 | `0x1407eeed1`, `0x1410e0a60`, `0x1407eee1e`, `0x1407ee200`, `0x14080b800` | Direct reader/helper/storage chain; no COMP slot[1]/[2] list binding established. |
| `0/33/0/0` | 152 | `0x1407eeed1`, `0x1410e0a60`, `0x1410e076a`, `0x14080b800`, `0x1410e0730` | Direct reader/helper/storage chain; no COMP slot[1]/[2] list binding established. |
| `0/33/0/1` | 152 | `0x1407eeed1`, `0x1410e0a60`, `0x1410e1381`, `0x14080b800`, `0x1410e1340` | Direct reader/helper/storage chain; no COMP slot[1]/[2] list binding established. |
| `0/33/0/1/*/0` | 152 | `0x1407eeed1`, `0x1410e0a60`, `0x1410e162d`, `0x14080b800`, `0x1410e1340` | Direct reader/helper/storage chain; no COMP slot[1]/[2] list binding established. |
| `0/33/0/1/*/0/0/0` | 152 | `0x1407eeed1`, `0x1410e0a60`, `0x1410e164d`, `0x14080b800`, `0x1410e1340` | Direct reader/helper/storage chain; no COMP slot[1]/[2] list binding established. |
| `0/33/0/1/*/0/0/1` | 152 | `0x1407eeed1`, `0x1410e0a60`, `0x1410e166e`, `0x14080b800`, `0x1410e1340` | Direct reader/helper/storage chain; no COMP slot[1]/[2] list binding established. |
| `0/33/0/1/*/0/0/2` | 152 | `0x1407eeed1`, `0x1410e0a60`, `0x1410e168f`, `0x14080b800`, `0x1410e1340` | Direct reader/helper/storage chain; no COMP slot[1]/[2] list binding established. |
| `0/33/0/1/*/0/1/0` | 0 | `0x1407eeed1`, `0x1410e0a60`, `0x1410e16e5`, `0x14080b800`, `0x140811a00` | Direct reader/helper/storage chain; no COMP slot[1]/[2] list binding established. |
| `0/33/0/1/*/0/2/0` | 152 | `0x1407eeed1`, `0x1410e0a60`, `0x1410e16bc`, `0x14080b800`, `0x1410e1340` | Direct reader/helper/storage chain; no COMP slot[1]/[2] list binding established. |
| `0/33/0/1/*/0/3/0` | 152 | `0x1407eeed1`, `0x1410e0a60`, `0x1410e1710`, `0x14080b800`, `0x1410e1340` | Direct reader/helper/storage chain; no COMP slot[1]/[2] list binding established. |
| `0/33/0/1/*/0/3/1` | 152 | `0x1407eeed1`, `0x1410e0a60`, `0x1410e173c`, `0x14080b800`, `0x1410e1340` | Direct reader/helper/storage chain; no COMP slot[1]/[2] list binding established. |
| `0/34` | 8084 | `0x1407eefd3`, `0x14080cb4c`, `0x14080cf1e`, `0x14080d043`, `0x1407eeef5`, `0x1407ee200`, `0x14080b800` | Version/count/block structure is proven. Non-wage leaves lack exact same-record 4CCs. Wage projections require both selectors. |
| `0/34/0/0` | 346 | `0x1407eefd3`, `0x14080cb4c`, `0x14080cf1e`, `0x14080d043`, `0x1407eefb6`, `0x1407ee200`, `0x14080b800` | Version/count/block structure is proven. Non-wage leaves lack exact same-record 4CCs. Wage projections require both selectors. |
| `0/34/0/1` | 346 | `0x1407eefd3`, `0x14080cb4c`, `0x14080cf1e`, `0x14080d043`, `0x1410e2c29`, `0x14080b800`, `0x1410e2be0` | Version/count/block structure is proven. Non-wage leaves lack exact same-record 4CCs. Wage projections require both selectors. |
| `0/34/0/1/*/0` | 346 | `0x1407eefd3`, `0x14080cb4c`, `0x14080cf1e`, `0x14080d043`, `0x1410e2fda`, `0x14080b800`, `0x1410e2be0` | Version/count/block structure is proven. Non-wage leaves lack exact same-record 4CCs. Wage projections require both selectors. |
| `0/34/0/1/*/1` | 346 | `0x1407eefd3`, `0x14080cb4c`, `0x14080cf1e`, `0x14080d043`, `0x1410e2ffe`, `0x14080b800`, `0x1410e2be0` | Version/count/block structure is proven. Non-wage leaves lack exact same-record 4CCs. Wage projections require both selectors. |
| `0/34/0/1/*/2` | 346 | `0x1407eefd3`, `0x14080cb4c`, `0x14080cf1e`, `0x14080d043`, `0x1410e3023`, `0x14080b800`, `0x1410e2be0` | Version/count/block structure is proven. Non-wage leaves lack exact same-record 4CCs. Wage projections require both selectors. |
| `0/34/0/1/*/2/*/0` | 346 | `0x1407eefd3`, `0x14080cb4c`, `0x14080cf1e`, `0x14080d043`, `0x1410e32c2`, `0x14080b800`, `0x1410e2be0` | Version/count/block structure is proven. Non-wage leaves lack exact same-record 4CCs. Wage projections require both selectors. |
| `0/34/0/1/*/2/*/1` | 346 | `0x1407eefd3`, `0x14080cb4c`, `0x14080cf1e`, `0x14080d043`, `0x1410e32e3`, `0x14080b800`, `0x1410e2be0` | Version/count/block structure is proven. Non-wage leaves lack exact same-record 4CCs. Wage projections require both selectors. |
| `0/34/0/1/*/2/*/2` | 346 | `0x1407eefd3`, `0x14080cb4c`, `0x14080cf1e`, `0x14080d043`, `0x1410e3304`, `0x14080b800`, `0x1410e2be0` | Version/count/block structure is proven. Non-wage leaves lack exact same-record 4CCs. Wage projections require both selectors. |
| `0/34/0/1/*/2/*/3` | 346 | `0x1407eefd3`, `0x14080cb4c`, `0x14080cf1e`, `0x14080d043`, `0x1410e3325`, `0x14080b800`, `0x1410e2be0` | Version/count/block structure is proven. Non-wage leaves lack exact same-record 4CCs. Wage projections require both selectors. |
| `0/34/0/1/*/2/*/4` | 346 | `0x1407eefd3`, `0x14080cb4c`, `0x14080cf1e`, `0x14080d043`, `0x1410e3349`, `0x14080b800`, `0x1410e2be0` | The generic vector leaf covers multiple selectors. Exact min/max properties only apply to the explicitly verified selector pairs. |
| `0/34/0/1/*/2/*/5` | 346 | `0x1407eefd3`, `0x14080cb4c`, `0x14080cf1e`, `0x14080d043`, `0x1410e3369`, `0x14080b800`, `0x1410e2be0` | The generic vector leaf covers multiple selectors. Exact min/max properties only apply to the explicitly verified selector pairs. |
| `0/35` | 8084 | `0x1407ef0cd`, `0x1410e3720`, `0x1410e3753`, `0x1407ef079`, `0x1407ee200`, `0x14080b800` | Presence and stack-only serialization bytes are separate from the already bound press properties. |
| `0/35/0/0` | 438 | `0x1407ef0cd`, `0x1410e3720`, `0x1410e3753`, `0x1407ef0ca`, `0x1407ee200`, `0x14080b800` | Presence and stack-only serialization bytes are separate from the already bound press properties. |
| `0/35/0/1` | 438 | `0x1407ef0cd`, `0x1410e3720`, `0x1410e3753`, `0x1410e3750`, `0x14080b800` | Presence and stack-only serialization bytes are separate from the already bound press properties. |
| `0/35/0/7` | 438 | `0x1407ef0cd`, `0x1410e3720`, `0x1410e3753`, `0x1410e3750`, `0x14080b800` | Presence and stack-only serialization bytes are separate from the already bound press properties. |
| `0/35/0/13` | 438 | `0x1407ef0cd`, `0x1410e3720`, `0x1410e3753`, `0x1410e3750`, `0x14080b800` | Presence and stack-only serialization bytes are separate from the already bound press properties. |
| `0/35/0/19` | 438 | `0x1407ef0cd`, `0x1410e3720`, `0x1410e3753`, `0x1410e3750`, `0x14080b800` | Presence and stack-only serialization bytes are separate from the already bound press properties. |
| `0/37` | 8084 | `0x1407ef162`, `0x1407ee200`, `0x14080b800` | Serialized presence, not an editor property on its own. |
| `0/38` | 8084 | `0x1407ef1cc`, `0x1407ee200`, `0x14080b800` | Serialized presence, not an editor property on its own. |
| `0/40/0/0` | 0 | `0x1407efc28`, `0x14080b800`, `0x140811a00` | Payload has no non-empty points-deduction rows; W5 marks body as grammar placeholder. |
| `0/41` | 8084 | `0x1407efc91`, `0x1407ee200`, `0x14080b800` | memory destination proven; no unique width- and class-scoped 4CC |
| `0/42` | 8084 | `0x1407efcb5`, `0x1407ee200`, `0x14080b800` | memory destination proven; no unique width- and class-scoped 4CC |
| `0/51` | 8084 | `0x1407eff0a`, `0x1407ee200`, `0x14080b800` | Serialized presence, not the wbcl packed colour itself. |

### `client/25`

| 路径 | 实读行数 | 阻塞 VA | 原因 |
|---|---:|---|---|
| `0/0` | 8084 | `0x1407ee246`, `0x1407ee200`, `0x14080b800` | memory destination proven; no unique width- and class-scoped 4CC |
| `0/1` | 8084 | `0x1407ee26a`, `0x1407ee200`, `0x14080b800` | memory destination proven; no unique width- and class-scoped 4CC |
| `0/2` | 8084 | `0x1407ee278`, `0x1407ee282`, `0x1410d6200`, `0x14080b800`, `0x1410d61d0` | Read into a temporary with no subsequent use. Not an object field. |
| `0/6` | 8084 | `0x1407ee282`, `0x1410d62f2`, `0x1410d630c`, `0x1410d6317`, `0x1410d631d`, `0x1410d6320`, `0x14080b800`, `0x1410d61d0` | Unpacking and exact destination are proved, but this palette slot has no verified editor binding. |
| `0/7` | 8084 | `0x1407ee282`, `0x1410d6338`, `0x1410d634e`, `0x1410d6359`, `0x1410d635f`, `0x1410d6362`, `0x14080b800`, `0x1410d61d0` | Unpacking and exact destination are proved, but this palette slot has no verified editor binding. |
| `0/8` | 8084 | `0x1407ee282`, `0x1410d6369`, `0x1410d637c`, `0x14080b800`, `0x1410d61d0` | Single byte from the palette subreader; no named same-storage handler. |
| `0/9` | 8084 | `0x1407ee2a8`, `0x1407ee200`, `0x14080b800` | memory destination proven; no unique width- and class-scoped 4CC |
| `0/11` | 8084 | `0x1407ee2f7`, `0x1407ee200`, `0x14080b800` | memory destination proven; no unique width- and class-scoped 4CC |
| `0/12` | 8084 | `0x14080c277`, `0x14080d59d`, `0x1407fcc42`, `0x1407ee318`, `0x1407ee200`, `0x14080b800` | Setter/getter select same byte; no independent name. |
| `0/14` | 8084 | `0x1407ee34d`, `0x1410d36b0`, `0x1410d36da`, `0x14080b800`, `0x1410d3680` | Version selects the seven-current-byte or six-legacy-byte read path; it is not an editor property. |
| `0/22` | 8084 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x1407ee36e`, `0x1407ee200`, `0x14080b800` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/23` | 8084 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x1407ee200`, `0x14080b800` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/24` | 8084 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x1407ee200`, `0x14080b800` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/25` | 8084 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x1407ee200`, `0x14080b800` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/26` | 8084 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x1407ee200`, `0x14080b800` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/27` | 8084 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x1407ee200`, `0x14080b800` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/28` | 8084 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x1407ee200`, `0x14080b800` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/29` | 8084 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x1407ee200`, `0x14080b800` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/30` | 8084 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x1407ee200`, `0x14080b800` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/31` | 8084 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x1407ee200`, `0x14080b800` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/32` | 8084 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x1407ee200`, `0x14080b800` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/33` | 8084 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x1407ee200`, `0x14080b800` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/34` | 8084 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x1407ee200`, `0x14080b800` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/35` | 8084 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x1407ee200`, `0x14080b800` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/36` | 8084 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x1407ee200`, `0x14080b800` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/37` | 8084 | `0x1407ee371`, `0x1407ee3cd`, `0x1407ee3e9`, `0x1407ee200`, `0x14080b800` | 1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established. |
| `0/38` | 8084 | `0x1407ee440`, `0x1407ee200`, `0x14080b800` | memory destination proven; no unique width- and class-scoped 4CC |
| `0/39` | 8084 | `0x1407ee46f`, `0x1407ee200`, `0x14080b800` | memory destination proven; no unique width- and class-scoped 4CC |
| `0/40` | 8084 | `0x1407ee4b5`, `0x1407ee200`, `0x14080b800` | memory destination proven; no unique width- and class-scoped 4CC |
| `0/43` | 8084 | `0x14080bc47`, `0x14080bc91`, `0x1407ee5ec`, `0x1407ee200`, `0x14080b800` | Setter and fixup resolve a CLUB reference; exact business role is unknown. |
| `0/46` | 8084 | `0x1407efc91`, `0x1407ee200`, `0x14080b800` | memory destination proven; no unique width- and class-scoped 4CC |
| `0/47` | 8084 | `0x1407efcb5`, `0x1407ee200`, `0x14080b800` | memory destination proven; no unique width- and class-scoped 4CC |
| `0/56` | 8084 | `0x1407eff0a`, `0x1407ee200`, `0x14080b800` | Serialized presence, not the wbcl packed colour itself. |

### `server/24`

| 路径 | 实读行数 | 阻塞 VA | 原因 |
|---|---:|---|---|
| `10/0` | 100428 | `0x140a99a02`, `0x140a999b0`, `0x140aaf3f0` | memory destination proven; no unique width- and class-scoped 4CC |
| `10/7` | 100428 | `0x140a9a201`, `0x140a9a217`, `0x140a9a221`, `0x140a99b41`, `0x140a999b0`, `0x140aaf3f0` | People fixup and interface adjustment established; business role and same-storage setter are not proved. |
| `10/8` | 100428 | `0x140a9a228`, `0x140a9a243`, `0x140a99b75`, `0x140a999b0`, `0x140aaf3f0` | Uses COMP fixup, but no named same-storage handler was established. |
| `10/9` | 100428 | `0x140a99ba3`, `0x140a999b0`, `0x140aaf3f0` | memory destination proven; no unique width- and class-scoped 4CC |
| `10/11` | 100428 | `0x140a99c19`, `0x140a9a2f2`, `0x140a9a371`, `0x140aabb1d`, `0x140a99bf5`, `0x140a999b0`, `0x140aaf3f0` | Read ordinal vector and fixup through people store; getter use does not establish an editor setter for this collection. |
| `10/11/*/0` | 33711 | `0x140a99c19`, `0x140a9a2f2`, `0x140a9a371`, `0x140aabb1d`, `0x140a99c5b`, `0x140a999b0`, `0x140aaf3f0` | Read ordinal vector and fixup through people store; getter use does not establish an editor setter for this collection. |
| `10/14` | 100428 | `0x140aaf4f3`, `0x140aaf7d1`, `0x1408ee708`, `0x1408f0ade`, `0x140a99d1f`, `0x140a999b0`, `0x140aaf3f0` | CLUB Clop forwards Tolp but neither has a confirmed label. |
| `10/16` | 100428 | `0x140a99d65`, `0x140a999b0`, `0x140aaf3f0` | memory destination proven; no unique width- and class-scoped 4CC |
| `10/17` | 100428 | `0x140a99d88`, `0x140a999b0`, `0x140aaf3f0` | memory destination proven; no unique width- and class-scoped 4CC |
| `10/18` | 100428 | `0x140a99da7`, `0x140a999b0`, `0x140aaf3f0` | memory destination proven; no unique width- and class-scoped 4CC |
| `10/23` | 100428 | `0x140be8ff1`, `0x140be8ffd`, `0x140be953f`, `0x140be8344`, `0x140aaf3f0`, `0x140be82d0` | Tint reads the byte; ISTP separately tests equality to 1. No complete semantic/writer chain. |
| `10/26` | 100428 | `0x140be954b`, `0x140be9557`, `0x140be955b`, `0x140be83ad`, `0x140aaf3f0`, `0x140be82d0` | Getter projects mask 0x01 only; remainder and writer unproven. |
| `10/29` | 100428 | `0x140be8412`, `0x140aaf3f0`, `0x140be82d0` | memory destination proven; no unique width- and class-scoped 4CC |
| `10/31` | 100428 | `0x140be8446`, `0x140aaf3f0`, `0x140be82d0` | memory destination proven; no unique width- and class-scoped 4CC |
| `11/0` | 502 | `0x140f9d4ae`, `0x140aaf3f0`, `0x140f9d460` | memory destination proven; no unique width- and class-scoped 4CC |
| `11/2` | 502 | `0x140f9d536`, `0x140aaf3f0`, `0x140f9d460` | memory destination proven; no unique width- and class-scoped 4CC |
| `11/3` | 502 | `0x140f9d570`, `0x140aaf3f0`, `0x140f9d460` | memory destination proven; no unique width- and class-scoped 4CC |
| `11/4` | 502 | `0x140f9d59e`, `0x140aaf3f0`, `0x140f9d460` | memory destination proven; no unique width- and class-scoped 4CC |
| `11/5` | 502 | `0x140f9d5d8`, `0x140aaf3f0`, `0x140f9d460` | memory destination proven; no unique width- and class-scoped 4CC |
| `11/6` | 502 | `0x140f9d5fc`, `0x140aaf3f0`, `0x140f9d460` | memory destination proven; no unique width- and class-scoped 4CC |
| `11/8` | 502 | `0x140f9d644`, `0x140aaf3f0`, `0x140f9d460` | memory destination proven; no unique width- and class-scoped 4CC |
| `11/9` | 502 | `0x140f9d668`, `0x140aaf3f0`, `0x140f9d460` | memory destination proven; no unique width- and class-scoped 4CC |
| `11/10` | 502 | `0x140f9d68c`, `0x140aaf3f0`, `0x140f9d460` | memory destination proven; no unique width- and class-scoped 4CC |
| `11/13` | 502 | `0x140f9d6f8`, `0x140aaf3f0`, `0x140f9d460` | memory destination proven; no unique width- and class-scoped 4CC |
| `11/15` | 502 | `0x140f9d74e`, `0x140aaf3f0`, `0x140f9d460` | memory destination proven; no unique width- and class-scoped 4CC |
| `11/20` | 502 | `0x140f9d8d8`, `0x140fa44f0`, `0x140f9d807`, `0x140aaf3f0`, `0x140f9d460` | Reader inserts the record through the helper; archive count is always zero. No scoped formation/4CC association. |
| `11/20/*/0` | 0 | `0x140f9d8d8`, `0x140fa44f0`, `0x140f9d859`, `0x140aaf3f0`, `0x140f9d460` | Reader inserts the record through the helper; archive count is always zero. No scoped formation/4CC association. |
| `11/20/*/1` | 0 | `0x140f9d8d8`, `0x140fa44f0`, `0x140f9d875`, `0x140aaf3f0`, `0x140f9d460` | Reader inserts the record through the helper; archive count is always zero. No scoped formation/4CC association. |
| `11/20/*/2` | 0 | `0x140f9d8d8`, `0x140fa44f0`, `0x140f9d893`, `0x140aaf3f0`, `0x140f9d460` | Reader inserts the record through the helper; archive count is always zero. No scoped formation/4CC association. |
| `11/20/*/3` | 0 | `0x140f9d8d8`, `0x140fa44f0`, `0x140f9d8b5`, `0x140aaf3f0`, `0x140f9d460` | Reader inserts the record through the helper; archive count is always zero. No scoped formation/4CC association. |
| `11/21` | 502 | `0x140a99a02`, `0x140a999b0`, `0x140aaf3f0` | memory destination proven; no unique width- and class-scoped 4CC |
| `11/28` | 502 | `0x140a9a201`, `0x140a9a217`, `0x140a9a221`, `0x140a99b41`, `0x140a999b0`, `0x140aaf3f0` | People fixup and interface adjustment established; business role and same-storage setter are not proved. |
| `11/29` | 502 | `0x140a9a228`, `0x140a9a243`, `0x140a99b75`, `0x140a999b0`, `0x140aaf3f0` | Uses COMP fixup, but no named same-storage handler was established. |
| `11/30` | 502 | `0x140a99ba3`, `0x140a999b0`, `0x140aaf3f0` | memory destination proven; no unique width- and class-scoped 4CC |
| `11/32` | 502 | `0x140a99c19`, `0x140a9a2f2`, `0x140a9a371`, `0x140aabb1d`, `0x140a99bf5`, `0x140a999b0`, `0x140aaf3f0` | Read ordinal vector and fixup through people store; getter use does not establish an editor setter for this collection. |
| `11/32/*/0` | 0 | `0x140a99c19`, `0x140a9a2f2`, `0x140a9a371`, `0x140aabb1d`, `0x140a99c5b`, `0x140aaf3f0`, `0x140f9d460` | Read ordinal vector and fixup through people store; getter use does not establish an editor setter for this collection. |
| `11/35` | 502 | `0x140aaf4f3`, `0x140aaf7d1`, `0x1408ee708`, `0x1408f0ade`, `0x140a99d1f`, `0x140a999b0`, `0x140aaf3f0` | CLUB Clop forwards Tolp but neither has a confirmed label. |
| `11/37` | 502 | `0x140a99d65`, `0x140a999b0`, `0x140aaf3f0` | memory destination proven; no unique width- and class-scoped 4CC |
| `11/38` | 502 | `0x140a99d88`, `0x140a999b0`, `0x140aaf3f0` | memory destination proven; no unique width- and class-scoped 4CC |
| `11/39` | 502 | `0x140a99da7`, `0x140a999b0`, `0x140aaf3f0` | memory destination proven; no unique width- and class-scoped 4CC |
| `11/44` | 502 | `0x140be8ff1`, `0x140be8ffd`, `0x140be953f`, `0x140be8344`, `0x140aaf3f0`, `0x140be82d0` | Tint reads the byte; ISTP separately tests equality to 1. No complete semantic/writer chain. |
| `11/47` | 502 | `0x140be954b`, `0x140be9557`, `0x140be955b`, `0x140be83ad`, `0x140aaf3f0`, `0x140be82d0` | Getter projects mask 0x01 only; remainder and writer unproven. |
| `11/48` | 502 | `0x140be83e1`, `0x140f9d9ab`, `0x140f9d9dc`, `0x140f9da1b`, `0x140be8df2`, `0x140be8c37`, `0x140be8c3e`, `0x140be83d6`, `0x140aaf3f0`, `0x140be82d0` | NTC pointer fixup and ordinal join are proved, but no direct writable owner 4CC. Cclu is gated to the CLUB arm. |
| `11/50` | 502 | `0x140be8412`, `0x140aaf3f0`, `0x140be82d0` | memory destination proven; no unique width- and class-scoped 4CC |
| `11/52` | 502 | `0x140be8446`, `0x140aaf3f0`, `0x140be82d0` | memory destination proven; no unique width- and class-scoped 4CC |

