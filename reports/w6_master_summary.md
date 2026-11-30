# Wave 6 Master Summary — FM27 深度字段与规则层 L3 闭合总报告

- 生成日期：2026-11-30
- 工作区：`<source repo>`
- 目标二进制：`editor.exe`（SHA-256 `20b00d9a52281ef4eeb28af70450d00043578d516280b28a4f4c1a2c1f239002`，ImageBase `0x140000000`）
- 证据边界：纯静态反编译（IDA Hex-Rays + PE 字节复核）+ L1/L2 真实底库与官方 `.dbc`/`.fmf` 实档交叉验证；**L4 = 0**，零修改外部只读目录，未启动游戏或编辑器进程。

---

## 1. 5 路任务独立验收总表（全部 `RC=0`）

| 任务 | 范围 | 验收脚本 | 自检结果 | 产物目录 |
|---|---|---|---|---|
| **W6-01** | `CLUB (3)` + `STADIUM (21)` | `scripts/w6_01_club_stadium_closure.py --selftest` | **PASS (RC=0)** | `scratch/w6_01_club_stadium/out/` |
| **W6-02** | `COMP (25)` + `TEAM (24)` | `scripts/w6_02_comp_team_closure.py --selftest` | **PASS (RC=0)** | `scratch/w6_02_comp_team/out/` |
| **W6-03** | `NTC (9)` + `NATION (10)` | `scripts/w6_03_ntc_nation_closure.py --selftest` | **PASS (RC=0)** | `scratch/w6_03_ntc_nation/out/` |
| **W6-04** | `comps.dbc` Top 220 + Fixture 25B + 3 枚举 + `details.aom` v4 | `scripts/w6_04_rules_aom_closure.py --selftest` | **PASS (RC=0)** | `scratch/w6_04_rules_aom/out/` |
| **W6-05** | `comps.dbc` 全量 899 码 + `details.aom` 尾块 `kind` 表 + Fixture 剩余 3 字段 | `scripts/w6_05_comps_full_codes.py --selftest` | **PASS (RC=0)** | `scratch/w6_05_comps_full_codes/out/` |

---

## 2. 联赛 6 张核心主表覆盖率跃升（W5-01B → Wave 6）

| 成员 | 总列 | W5-01B 具名 | Wave 6 具名 | 净增具名 | 已证内部 | 剩余 held |
|---|---:|---:|---:|---:|---:|---:|
| `server/3` (`CLUB`) | 131 | 30 | **36** | +6 | 4 (+4) | 91（含 10 切片） |
| `client/3` | 21 | 12 | **12** | +0 | 0 | 9（含 4 切片） |
| `server/9` (`NTC`) | 281 | 44 | **62** | +18 | 27 (+6) | 192 |
| `client/9` | 39 | 11 | **31** | +20 | 5 | 3 |
| `server/10` (`NATION`) | 108 | 15 | **52** | +37 | 2 (+2) | 54 |
| `client/10` | 43 | 7 | **31** | +24 | 0 | 12 |
| `server/21` (`STADIUM`) | 78 | 68 | **71** | +3 | 0 | 7（含 2 切片） |
| `client/21` | 8 | 5 | **5** | +0 | 0 | 3（含 1 切片） |
| `server/24` (`TEAM`) | 91 | 26 | **37** | +11 | 9 | 45 |
| `server/25` (`COMP`) | 188 | 69 | **74** | +5 | 1 (+1) | 113 |
| `client/25` | 63 | 29 | **30** | +1 | 0 | 33 |
| **合计（11 成员）** | **1,051** | **316** | **441** | **+125** | **48 (+13)** | **562** |

### 关键主表 L3 突破
- **CLUB (`server/3`)**：`Wrep`（世界声望）、`Ccba`（账户余额，`0x14115ae40`/`0x14115fe40`）、`Calt`（备用球场列表）；证实 `Ctbu`/`Cwwb` 走 `0x140fc54b0` 起始财务对象而非 `CLUB_FINANCE_BASE+8`；`0/14/*`、`0/15/*` 实为 `CLUB_OTHER_INCOME` / `CLUB_REGIONAL_DIVISION`。
- **STADIUM (`server/21`)**：`Sowi`（球场所有者）、`Ssds`（看台）、`SplR`（上次重铺草皮日期），仅剩 7 个 held。
- **COMP (`server/25`)**：`AdLe`（备选联赛级别）、`ccrt`（观众倾向）、HKE 内部字节、`COMP+0x1a9` 3 bit 投影与 8 对工资叶子投影；证实 `COMP_HISTORY` inline loader 不等于全局 `chst`。
- **TEAM (`server/24`)**：打通 4 个 CLUB→TEAM 委派上季字段，全量实证 `+47/+48` 归属路由（`0x140be854b` CLUB / `0x140be8525` NTC，覆盖 100,428 俱乐部队 + 502 国家队）。
- **NTC (`server/9`) & NATION (`server/10`)**：打通 `NTCn` 双向绑定、NTC 财政三档数组（转会/周薪/赞助）、`Ntxr` 国家税则、`Nefr`/`Nnfr` 协议、`Nftb` 未来收购、`FUTURE_REGEN`（`0x140f30640`/`0x140f31610`/`0x140f31130` 构造/读/写）。

---

## 3. 规则层与 `.fmf` 容器黑盒重大突破（W6-04 + W6-05）

1. **`comps.dbc` 1,058 语义码覆盖率 `15.0% → 98.5%`**：
   - 定位到 `editor.exe` 全局规则标识符注册表 `0x140795a90 → 0x140818470`（1,397 项 4CC ↔ 英文名）。
   - W5-02 未具名的 **899 个**内部规则码中，**883 个**完成精确映射（`registered_name: 869`、`static_use_verified: 10`、`generic_role_verified: 4`），8 个 `partial`，仅剩 **8 个**完全未知（`cann`, `idms`, `16967d20`, `stan`, `CHst`, `YDpH`, `ifmh`, `vrvr`）。
   - 加上 W5-02 XML 已具名的 159 码，总计 **1,042 / 1,058（98.49%）** 已建立明确语义或使用点证据。
2. **`details.aom` v4 尾块彻底破译**：
   - `0x140355db0` 证实尾块格式：`u16 count + u16 revision(=1) + count × (u8 kind + u64 payload)`。
   - 写端 `0x140257d10 → 0x140355db0 → 0x140229d00` 查 **DISTRIBUTION_MANAGER**（`0x1402295e0`），证实为平台账号签名块：`1=None`、`2=Steamworks`（Steam User ID）、`3=Epic`（EOS Product User ID）、`11=PlayFab`（Entity.Id）。
   - 在 22 个真实 AFE v8 `.fmf` 档案（FM27: 1 + FM24: 21）上解密、解析并原字节重建 `diff=0`。
3. **25B Fixture 固定长记录全闭合**：
   - 68 块 / 16,724 条记录逐字段解码并原字节重建 `diff=0`，822/822 球队 ID 命中数仓 `teams.uid`。
   - 实证 `fixture_flag_byte` 为优先级加值（`0x1410bf45b`，非按位标志），并追踪 `context_override` 与 `sequence_byte` 的写入路径。
4. **3 个未解规则枚举静态闭合**：
   - `EdST`（26 显式整数项 + 动态文件名）、`srdl`（89 项，排除 31/42）、`subs`（91 项），全部给出精确注册点 VA（`0x1401c0893` / `0x1401c2756` / `0x1401c2860`）。
