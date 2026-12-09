# PRESET_SEMANTICS.md — 官方预设容器 `comps.dbc`（DBC v4 成员字段流）

> **适用范围**：Football Manager 2024（24.x，数据库版本 2430）安装目录 `data/sicomps/comps.dbc` 及其内嵌成员。
> **来源声明**：本文基于对本地自有安装文件的静态分析与只读解析整理，仅描述字节布局与已验证的解析结论；不包含任何游戏资源文件、预设内容或用户数据。预设以匿名编号引用。
> **独立性声明**：本仓库与 Sports Interactive / SEGA 无关联；"Football Manager"、"FM" 为 SEGA 及/或其关联方的商标，本文仅在描述兼容性时作指示性使用。

## 结论先行

1. **成员级 DBC v4 字段流已解码**：容器 1,219 个成员中，1,178 个字段流成员全部解析成功且字节完全耗尽（0 失败）；41 个 `fixtures_*.dbc` 是 mode 9 的另一种原始格式，已做结构扫描。
2. **一个预设 = 一个完整赛事的机器可读描述**：赛事类型/层级、赛季日期框架、参赛资格（access list）、阶段（stages）与轮次（rounds）树、抽签与比赛日期、电视转播日期、奖金结构、历年冠军、编辑器分支与子目录路径。它是编辑器 UI "新建赛事" 可选官方模板的游戏侧种子数据。
3. **字段码与编辑器 schema 同族但不等价**（存在同名碰撞，且日期以相对基年存储）；预设码→编辑器字段的映射需要一层转换，**不能把预设 JSON 直接序列化成编辑器格式**。
4. 通过静态分析确认：字段码为 4 字符码的小端存储、语义名为大端 ASCII 解释，与编辑器数据的 property 打包体系一致（见 [DBC_FORMAT.md](DBC_FORMAT.md) §3.3）。

## 1. 容器与成员

- 外壳：DBC v4 / mode 2，偏移 8 起内嵌资源 FMF（目录结构同 [AFE_FORMAT.md](AFE_FORMAT.md) 第 5 节，成员不加密）；1,219 个成员解出。
- 成员头：`03 01 "cbd." + u16 version=4 + u8 mode`。
- 成员名：`comp_<name>_<branch>.dbc` / `nation_<name>_<branch>.dbc` / `fixtures_<n>.dbc`；容器的 `comps.txt` 每行 `name(branch),count`。
- 模式分布（字段流成员）：mode 1×845、3×107、2×53、12×57、10×56、11×56、5×1、8×3；另有 mode 9×41（fixtures，见第 5 节）。

## 2. 字段流文法

```text
payload  = flags(3 字节) + root value + [u32 字段数 + 字段...]   （root 为标量时）
field    = ASCII 码字节串 + 0x01 + value      （0x01 既是码结束符也是 value 标记）
value    = 0x01 + 类型字节 + 载荷
record   = 0x01 0x0A + u32 字段数 + 字段...
list     = 0x01 0x0B + u32 元素数 + value...
```

- **字段码**：小端 u32 存储；语义名 = 大端 ASCII 解释 = 存储字节反序。短码右补空格（存储 `"  di"` → `id`）。
- **root value**：可为标量（int32/int8/uint16/float64/null）或 record/list；标量 root 后跟 u32 字段数与根字段；容器 root 自带计数，其后如仍有 u32+字段也一并解析。
- **flags 3 字节**：观测值以 `000000`/`010000` 为主，罕见 `e80300`(1000)、`f10d00`(3569)；含义未确立，不阻塞解析。
- **typed 子记录**：record 的第一个字段通常名为 `id`，其值是 4 字符 ASCII tag，标明记录用途类型（如 `stnm`=stage name、`dtrn`=赛季日期区间、`drdt`=抽签日期、`date`/`dat2`=比赛日期、`wrnk`/`lrnk`=排名窗口、`wnpz`/`lspz`/`tppr`/`apmn`/`drpz`=奖金、`leag`/`cup `/`team`/`nati`/`grou`=来源对象类型）。语料共 521 个不同 tag。

### 值类型（与编辑器 v6 的差异加粗）

| 类型 | 含义 | 载荷 |
|---|---|---|
| 0x00 | null | 无 |
| 0x01 | int32 | 4 字节（全 ASCII 时是 4 字符 tag） |
| 0x02 | uint32 | 4 字节（同上） |
| 0x03 | boolean | 1 字节 |
| 0x04 / 0x20 | raw4 | 4 字节 |
| **0x05** | **float64** | **8 字节**（奖金字段使用） |
| 0x0A | record | u32 + 字段 |
| 0x0B | list | u32 + value |
| **0x0C** | **路径字符串** | **u32 长度 + 字节**（绝对路径样式） |
| 0x0D / 0x11 / 0x13 | int8 | 1 字节 |
| 0x0F / 0x18 | u64 | 8 字节（复合 id：高 16 位=DBID，观测推断） |
| 0x12 | uint16 | 2 字节（year/time） |
| 0x15 | uint32 | 4 字节 |
| 0x19 | float32 | 4 字节 |
| 0x1A | UTF-8 字符串 | u32 长度 + 字节 |

### 两条全量硬证据

- **`ftye` = 成员 kind**：其值分布与成员 mode 分布 1:1 完全一致，且是（标量 root 文件的）第一个根字段。结论：`ftye` 把容器 mode 字节复述为字段（"file type"）。
- **`XSvC` = comps.txt 第三列**：1,178/1,178 个带名称成员中，根字段 `XSvC` 的值全部等于 `comps.txt` 该行的 `count`（推断为该预设家族产出的比赛条目数；数值全量吻合）。

## 3. 字段映射方法（可复用的方法论）

按优先级对每个字段 occurrence 赋语义：

1. **碰撞修正**：schema 中同名但预设语境证据表明含义不同（观测到 4 条，如 `indx`=列表内序号、`cash`=奖金数额，均与编辑器 schema 同名字段含义不同）。
2. **编辑器 schema 精确匹配**（3,009 个字段码）：`comp/type/year/levl/stgs/styr/ntms/stgn/mont/dyow/stdt/endt/time/nati` 等。
3. **带证据的推断码**（30 条，逐条附证据）：`vers/ygap/bsyr/styr/styo/enyo/stmn/enmn/dyom/dtrn/hssd/drdt/wrnk/stnm/nati/file/EdBr/EdDt/SubF/Bran/DBID/Nnat/comp/ftye/XSvC` 等。
4. **`id` tag 字段**：记为 record type tag，不参与 schema 匹配。
5. 其余如实列入 unknown。

覆盖口径（匿名语料）：1,155 个不同字段码、565,614 次字段出现。schema 精确匹配均值 43.9%（中位 42.6%）；加上推断码与 tag 后"可解释"比例约 54–62%；其余如实列为 unknown。**高频 unknown 码有稳定值域但语义未确认，不猜。**

## 4. 预设的内容形状（匿名描述）

三个已知预设的结构摘要（国际俱乐部杯赛 P1、国内顶级联赛 P2、国内杯赛 P3；数值细节不收录）：

- **P1（洲际俱乐部杯赛）**：`type=21`（编辑器 schema 枚举类别 "Club Champions Cup"）、`levl=0`、相对日期基年 `year=2000`、跨年 `ygap=1`、赛季日期框 `dtrn`（0 基月，推断）；`rkli` access list 13 行（每行 `{levl, ntms, mnsn, type}`，形状与洲际协会排名席位表一致，推断）；`stgs` 4 个 stage，每个含 `indx/type/stnm/rnds`；轮次含队伍数、比赛数、抽签日期、排名窗口、奖金（含币种引用 `curr`）；`hstn` 历史列表（历年冠军国家，推断）；`ftcl` 冬歇分段（推断）。
- **P2（国内联赛）**：`type=1`（"Domestic Division"）；单 stage（tag `leag`），`ntms=20` 队、参赛来源 `tems=[{id, comp}]`、`nrds=2` 双循环、比赛日 `mtdy` 与电视日期 `tvds`、升降级 `relr`；`rkli` 为空。
- **P3（国内杯赛）**：`type=2`（"Domestic Main Cup"）；单 stage（tag `cup `），`rvtm=true`，`rnds` 11 轮淘汰，逐轮队伍数递减（80 场首轮样式），`fnlc` 决赛记录与轮次参数表。
- 编辑器元数据字段：`file`（内部文件名）、`SubF`（输出子目录）、`EdBr`（编辑器分支，如 `"main"`）、`EdDt`（opaque 日期）。

**日期模型（推断，需转换层处理）**：预设日期以相对基年 2000 存储（`year=2000` + 月/日/星期分量），实际赛季需加 start year 偏移；月基（0 基/1 基）未完全确认。

**货币/引用模型**：奖金字段 `cash` + 货币引用 `curr`（数据库记录引用，需查库解析）。

## 5. `fixtures_*.dbc`（41 个辅助成员）

- mode 9，**不是字段流**：`[u32 序号 0..40][u32 记录数 112..552][原始块]`。
- 块内观测：4 字符比赛引用 + 比赛 translation id（约 1.30–1.5M 区间）+ 大量 u16 年份（2000–2079）。
- 用途（推测，静态证据限于字节模式）：跨未来约 50 个赛季的周期性赛程/日历模板（国际大赛轮替、休赛期安排等），供多赛季推进时套用；与 comp 预设通过 translation id/年份数值关联。

## 6. 与编辑器 v6 格式的差异

| 维度 | 编辑器 v6（chcd） | comps 预设 v4 |
|---|---|---|
| 外壳 | mode0 zstd / mode1 AES-CTR；载荷带 `chcd` 头 | 9 字节 `03 01 cbd. v4 mode`；载荷直接是字段流 |
| 顶层结构 | root properties + `files` list + `db_changes` 扁平表 | 一个 root value + 根字段表（无 files/db_changes） |
| 值类型 | 17 种（无 0x05/0x0C） | 同族 + 0x05 float64 + 0x0C 路径字符串 |
| 字段码 | 同一 4 字符大端打包体系 | 同体系，但码表是"预设内部码"，与 schema 有同名碰撞 |
| 记录类型 | db_changes 行 = {table, id, property, value} | typed 子记录（id=4 字符 tag） |
| 用途 | 用户档案的增量变更 | 官方赛事种子模板 |

## 7. 对生成器的可用性

- **可用的**：结构化预设树可回答"某个模板有几个 stage/round、每轮多少队、奖金结构、日期框架"等模板问题；建议把它当作**官方赛事结构参考库**。
- **需要转换层**：预设码→编辑器 schema 字段的映射是"码同族、义有别"；相对日期需加 start year 偏移；奖金/货币是数据库引用。正确姿势是取其结构参数，按编辑器 schema 字段名与依赖生成新配置，而不是全量转写。
- **边界**：unknown 码（约 40–46%）未映射；生成器应以"结构模板 + 显式字段白名单"方式消费预设知识。

## 8. 未解之处（推测项清单）

- `dtrn` 各分量的月基与年偏移解释；`bsyr`=相对日期基年（推断）。
- `rkli`=资格/席位表、`hstn`=历史冠军、`ftcl`=冬歇分段（均为形状吻合的推断）。
- `nmmt`=每对局场次、`nrds`=轮数、`mtdy`=比赛日等高频码语义（值域稳定，未确认）。
- fixtures 为跨赛季日历模板；`comps.txt` 第三列=预设产出比赛条目数（数值全量吻合，语义推断）。
- flags 3 字节与小整数根 id 的含义。
