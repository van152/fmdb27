# editor.exe 字符串 / RTTI → 子系统地图（b38）

> 证据等级：**L3（静态）**。全部数字只依赖 `input/editor.exe` 一个文件，
> 不启动游戏、不启动编辑器、无 L4 真机加载结论。噪声过滤后的字符串聚类**不是**
> 完整函数清单，锚点是"能自查属性的首个好锚点"。

机读产物：`reports/editor_gen/editor_exe_map.json`
重跑（约 187 s，`--resolve-all` 会全量解析，去掉则只采样）：

```powershell
python -I scripts/b38_exe_map.py --resolve-all
```

## 1. 方法与数字

| 步骤 | 做法 | 实测 |
|---|---|---|
| 字符串普查 | 可打印串 ≥4 字符，再过质量闸门（拒反汇编字母汤 / hex / base64 / 单字符主导 / 元音过低 / 路径前缀） | 原始游程 **1,015,247**，保留 **20,085**，丢弃 **992,227** |
| 关键字分类 | 17 条规则，最具体的排前面；短纯字母词按字母数字边界匹配（`validate` 命中 `validate_leagues`，`league` 不命中 `colleague`） | 16 个命名子系统 + `generic_diagnostics` |
| RTTI 普查 | `.sbss` 的 MSVC 类型描述符 `.?AV<CLASS>@<ns>@@`，按最外层命名空间计数，与关键字规则**互相独立** | **2,935** 个描述符 → **58** 个命名空间（`rtti=2935`） |
| 锚点解析 | `RefIndex`（RIP-relative + 绝对 qword xref）→ 属主 RUNTIME_FUNCTION，全量解析 | 全部 20,085 条串解析仅 **3.1 s** |
| 锚点纯度校验 | 对候选函数反汇编、分类它自己引用的每个串；要求本子系统是它自己的**主导类**且纯度 ≥0.5 | 剔除了三类通用 hub（见 §4） |
| 源码路径 | 内嵌 `..\..\code\comp\fixture_rules.cpp` 式路径按目录前缀归子系统，再解析属主函数 | **113** 条，`code\comp` 29 / `code\helpers` 15 / `code` 13 / `code\inter` 7 |

## 2. 子系统总表（按字符串数排序）

`funcs` = 引用到本子系统字符串的不同函数数；`anc` = 通过纯度校验的锚点数。
`top` = 排名第一的锚点与纯度。

| 子系统 | 标题 | 字符串 | RTTI 类 | funcs | anc | top 锚点（纯度） |
|---|---|---:|---:|---:|---:|---|
| `crypto` | 密码学与 TLS（OpenSSL / Crypto++ / libcurl） | 1,279 | 99 | 1,087 | 6 | `0x1405ea000` (0.53) |
| `match_engine` | 比赛与球员/球队模型（simatch） | 1,217 | 54 | 161 | 6 | `0x140b78fa0` (0.83) |
| `comps_rule_groups` | 赛事与规则组（sicomps） | 1,205 | 243 | 345 | 6 | `0x1400c6a30` (0.91) |
| `ui_toolkit` | UI / 绘制（sitoolkit / bgfx / sifont） | 519 | 399 | 137 | 6 | `0x142655c70` (1.00) |
| `core_util` | sicore 基础库（字符串/格式化/属性/断言） | 176 | 796 | 30 | 5 | `0x1429c8bf0` (0.50) |
| `http_net_stack` | HTTP/传输栈（libcurl / libuv） | 82 | 0 | 29 | 6 | `0x142e6dcb0` (0.60) |
| `translation_i18n` | 本地化与文本（sitranslation / ICU / .ltf） | 77 | 140 | 12 | 6 | `0x140815ab0` (1.00) |
| `generic_diagnostics` | 无子系统词汇的通用诊断串 | 70 | 0 | 36 | 6 | `0x1435925d0` (0.67) |
| `online_services` | 在线服务（EOS / Steam / sidistribution） | 50 | 121 | 49 | 6 | `0x142b203a0` (0.75) |
| `editor_persistence` | 编辑器存档/加载链（db_changes、editor data） | 40 | 4 | 30 | 6 | `0x14430c1c0` (1.00) |
| `audio` | 音频（OpenAL / siaudio） | 30 | 13 | 4 | 2 | `0x14026fe10` (0.92) |
| `app_shell` | 应用外壳（siapplication / siinput / sianim） | 23 | 99 | 4 | 2 | `0x14256d2b0` (1.00) |
| `container_tadc_dat` | tadc/.dat 容器与数据库表 | 16 | 413 | 5 | 1 | `0x1401c64c0` (1.00) |
| `xml_parser` | XML / 通用解析器 | 16 | 0 | 6 | 3 | `0x14084a760` (0.50) |
| `container_afe_fmf` | afe./fmf. 容器与压缩 | 14 | 19 | 2 | **0** | — |
| `database_schema` | 数据库 schema / 字段与枚举校验 | 9 | 18 | 4 | 1 | `0x140108330` (1.00) |
| `validation` | 校验与修复（validate_* / 面板） | 7 | 0 | 5 | **0** | — |
| `other` | 未归类残差 | 15,255 | — | 1,664 | 6 | `0x140f968a0` |

RTTI 命名空间 → 子系统的映射与上表一致，前几名：`sicore` 705、`db` 413、
`sitoolkit` 312、`sicomps` 243、`sitranslation` 137、`std` 106、`CryptoPP` 99、
`sidistribution` 97、`siapplication` 49、`fmdate` 47、`simatch` 35、`siinput` 33、
`chemistry` 32、`sigraphics` 30。

## 3. 两路独立证据的交叉验证

- **RTTI 与关键字一致**：`CryptoPP`↔`crypto`、`sicomps`↔`comps_rule_groups`、
  `sitookit` 系↔`ui_toolkit`、`sitranslation`↔`translation_i18n`、
  `sidistribution/siweb/sinetwork`↔`online_services`、`simatch/simatchshared`↔`match_engine`、
  `db`↔`container_tadc_dat`、`sicompression/sicrypt`↔`container_afe_fmf` 全部对齐。
  两路来自完全不同的数据（字符串词汇 vs .sbss 类型描述符），同时指向同一分组。
- **源码路径作第三路**：113 条内嵌路径中 55 条落 `comps_rule_groups`（`code\comp`、
  `code\inter`、`code\helpers`、`code\transfer`、`code\discipline`），16 条落
  `online_services`（`services\leaderboards|distribution|store|achievements`），
  6 条 `ui_toolkit`（`generic\ui`、`thirdparty\bgfx`），4 条 `app_shell`
  （`generic\application|threads|keyboard|touch`）。这是模块归属，不是词汇猜测。
- **本项目的锚点落在哪**：`validation` 与 `container_afe_fmf` 两格**无合格锚点**
  （见 §4），但 `editor_persistence` / `database_schema` 有高纯度锚点，
  说明"编辑器信封链"能定位，"容器字节层"靠字符串定位不到 —— 与
  `AFE_FORMAT.md` 的结论一致：afe./fmf. 的格式知识来自字节结构与 IDA，不来自诊断串。

## 4. 被剔除的通用 hub（重要，别误当锚点）

大工厂/注册表函数会引用**所有**子系统的字符串，原始计数会让它在多个子系统同时排第一。
纯度校验后这些被记为 `hubs_rejected`：

| 函数 | 大小 | 自身串分布 | 被拒原因 |
|---|---:|---|---|
| `0x140f968a0` | 35,831 B | other 534 / comps 227 / match 179 / tadc 10 | 属性注册表，见 §5 |
| `0x140201fb0` | 11,788 B | other 230 / core 14 / ui 11 | UI 属性名总表 |
| `0x14011d700` | 2,372 B | other 75 / match 4 / comps 2 | 编辑器设置项名表 |
| `0x14019e670` | 2,385 B | other 65 / core 9 / ui 2 | skin 设置项名表 |
| `0x1404d8fa0` | 3,018 B | other 46 / core 20 | 通用参数名表 |

同时这也解释了 `container_afe_fmf`（2 个函数）和 `validation`（5 个函数）为何 0 锚点：
它们的分区太小，全部候选都被判为 hub。

## 5. 副产物：`name → fourcc` 属性注册调用（本轮新发现）

`sicomps`/`database` 的属性注册表 `0x140f968a0` 里是一条条**显式注册调用**，模式固定：

```
lea rdx, [rip+X]        ; 属性名字符串（"db_unique_id"）
lea rcx, [rsp+off]      ; 目标槽
mov r8d, 0x64756e69     ; 四字符码 'duni'
xor r9d, r9d
call 0x14080d1a0        ; registrar(name, &slot, fourcc, 0)
```

实测样本（`0x140f968a0` 前 0x18000 字节内）：

| 属性名 | 四字符码 | 站点 |
|---|---|---|
| `database_table_type` | `dtty` (`0x64747479`) | `0x140f968ae` |
| `db_changes` | `dbch` (`0x64626368`) | `0x140f968cb` |
| `db_unique_id` | `duni` (`0x64756e69`) | `0x140f96905` |
| `db_random_id` | `rdui` (`0x72647569`) | `0x140f96922` |
| `is_client_field` | `ISCF` (`0x49534346`) | `0x140f9693f` |
| `number_database_changes` | `NDBC` (`0x4e444243`) | `0x140f969b3` |

其中 `db_unique_id`↔`duni`、`number_database_changes`↔`NDBC` 与
`reports/editor_schema/master.json` 的已有字段码**语义一致**（名称不同是因为
XML 侧用可读描述）。这给 PROPERTY_MAP 提供了一条与 XML 完全独立的确认路径。
**未完成**：全量抽取+去重还没跑成（`tmp_b38/q9.py` 在提交前中断）。

## 6. 边界与未做

- 只做 `.text`/`.rdata`/`.debug`/`.reloc`/`.sbss` 的静态读取，未做控制流/数据流跟踪，
  因此"某函数属于某子系统"是**证据加权**，不是证明。
- `other` 仍有 15,255 条（占保留串 76%），其中大量是 `.debug` 里的
  OpenSSL/libcurl/bgfx 单 token 与 FM 业务字段名；进一步归类需要按
  `源码路径 + 断言文件` 逐文件处理，本轮未做。
- RTTI 只统计命名空间数量，**没有**解析 vftable / Complete Object Locator /
  类层级，因此无法从 RTTI 直接列出"某子系统的全部类"。
- 本节所有结论均为 **L3**；L4（真机加载）本工作区仍为 0 项。
