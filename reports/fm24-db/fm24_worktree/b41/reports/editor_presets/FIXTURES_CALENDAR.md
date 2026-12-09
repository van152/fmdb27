# `fixtures_*.dbc`：固定赛程记录格式与 calendar 假设裁决

## 结论

- **已解出 41/41 个 mode-9 成员。** 9-byte DBC 头后是 `u32 fixture_index + u32 record_count + record_count × 25-byte rows`；所有成员均满足 `payload_size == record_count × 25`，共 **12,926** 行，无尾随字节。
- 25-byte 行含两个 participant reference ID、绝对 year、HHMM、day/month、round-index 候选和保留字节。日期以 `year`/`day`/`month` 解码后，**12,926/12,926 均为有效 Gregorian 日期**；year 字段的真实位置在记录偏移 8，值域只为 **2022–2024**（year 分布：2022=`1,306`、2023=`7,712`、2024=`3,908`）。
- **“跨 50 个赛季的周期性日历模板”假设已证伪。** 这些是带实际赛季日期的具体 fixtures/schedule 数据，不是 `year=2000..2079` 的循环模板。此前 2000–2079 的候选来自对任意 u16 偏移做扫描：例如 `fixtures_9` 首行 offset 8 的 `e7 07` 是 **2023**，offset 10 的 `d0 07` 是 **HHMM 20:00**，旧扫描把时间 2000 当作年份。所谓“比赛 translation id 字段”也没有被确认；新解码显示记录前两个 u32 是组成成对赛程的 participant ID 候选，没有额外显式 competition translation-id 字段。
- 月份字节在 offset 14，实际值 1..12；和 `DATE_BASE_VERDICT.md` 的日历月份基准一致。此格式里的 year 是具体年份（2022–2024），不应套用预设 `fxds/dats` 的 2000/2001 相对基年。

## 固定记录结构

头部 `03 01 "cbd." 04 00 09` 后：

| 文件偏移 | 大小 | 当前解码 | 证据/状态 |
|---|---:|---|---|
| `0x09` | 4 | `fixture_index` (0..40) | 与 `fixtures_N.dbc` 文件名 N 一致 |
| `0x0d` | 4 | `record_count` (112..552) | 41 个成员均满足 `len(payload[17:]) == count × 25` |
| row+`0x00` | 4 | participant-A ID 候选 (`u32le`) | 与下一列构成赛程对阵；具体 DB 表/俱乐部名未解析 |
| row+`0x04` | 4 | participant-B ID 候选 (`u32le`) | 同上 |
| row+`0x08` | 2 | year (`u16le`) | 2022–2024；全部在此固定位置 |
| row+`0x0a` | 2 | kickoff HHMM (`u16le`) | 0 表示未给出时间候选；非零值均是有效 HHMM |
| row+`0x0c` | 1 | 保留/未知 | 全部为 `00` |
| row+`0x0d` | 1 | day of month | 1..31，和 year/month 组成的日期全部合法 |
| row+`0x0e` | 1 | month | 1..12 |
| row+`0x0f..0x13` | 5 | opaque bytes | 12,743 行为 `ff ff ff ff ff`；180 行末 byte 为 `01`；3 行其他值，逐行原样保留 |
| row+`0x14` | 1 | 保留/未知 | 全部为 `00` |
| row+`0x15` | 1 | round-index 候选 | 常规值为 0-based round index；`fixtures_40` 全为 `ff`（无轮次分组） |
| row+`0x16` | 1 | 固定值 | 12,926 行均为 `01`，具体语义未知 |
| row+`0x17..0x18` | 2 | trailing sentinel | 12,926 行均为 `ff ff` |

participant ID 命名和 round-index 的用途是由矩阵/轮次不变量支持的语义推断；decoder 同时保留每条记录的 `raw_hex` 与不确定字段，不将未知 sentinel 伪装成已知业务字段。

## 三个完整赛程样例

选取的三个样例均具备完整双循环结构：每一对 participant 恰好出现两次，A/B ID 顺序相反各一次；每轮参赛者不重复。这里不把 A/B 直接定名为主客场，因为尚未完成球队 ID 对照。

| 成员 | participants | rows | rounds / matches per round | 配对验证 | 日期范围 |
|---|---:|---:|---|---|---|
| `fixtures_6.dbc` | 16 | 240 | 30 / 8 | 120 对全部 A/B 方向各一次 | 2023-07-28 … 2024-03-16 |
| `fixtures_9.dbc` | 24 | 552 | 46 / 12 | 276 对全部 A/B 方向各一次 | 2023-08-04 … 2024-05-04 |
| `fixtures_16.dbc` | 20 | 380 | 38 / 10 | 190 对全部 A/B 方向各一次 | 2022-08-07 … 2023-06-03 |

`fixtures_9` 首行解码为 participant IDs `709 / 713`，日期 **2023-08-04 20:00**；该文件全表覆盖 24 队、46 轮、552 场，末场日期为 2024-05-04。EFL 官方资料称 2023/24 Championship 首场于 2023-08-04 20:00 开球，常规赛最后比赛日为 2024-05-04：

- [EFL：2023/24 opening weekend](https://www.efl.com/news/2023/august/04/how-to-watch-and-follow-the-efl-on-the-opening-weekend/)
- [EFL：2023/24 Championship final day](https://www.efl.com/news/2024/may/03/how-to-watch-the-sky-bet-championship-final-day-in-the-uk/)

这对日历范围和 kickoff 是独立的强交叉验证；但本轮未把 ID `709/713` 映射到俱乐部名，因此不宣称完成了逐队 ID join。

并非 41 份全是标准双循环：例如 `fixtures_4` 是 13 个 participant、39 轮、每对 3 次；`fixtures_25` 是 10 个 participant、36 轮、每对 4 次。`fixtures_40` 有 476 行、28 个 participant、日期 2022 年，但 round byte 全为 `ff`，属于无 round 分组的变体。固定 25-byte row 结构共用，不应将所有成员强行归类成同一个联赛赛制。

## 与 preset 的 `dats / fxds / cftp` 关系

| preset 容器 | 已裁决职责 | 与 mode-9 rows 的关系 |
|---|---|---|
| `dats` | schedule-date 条件/规则（weekday、月日、offset、if-day 条件等） | 给定或限制“什么时候可排”，不含这份赛程每场的两个 participant ID |
| `fxds` | fixture-date 日期集合/定义 | 与 mode-9 共用具体日历维度（year/month/day/time 概念）；但 preset 样例是 2000/2001 模板年份，mode-9 是 2022–2024 实际日期 |
| `cftp` | `t001..tNNN` 对手矩阵/round-robin pairing 结构 | 同属“谁对谁、按轮次组织”的层面；cftp 用槽位/矩阵值，mode-9 物化为 participant ID 对并绑定实际日期/时间 |
| mode-9 `fixtures_N` | 带日期/时间的具体 schedule rows | 更接近每场比赛的 materialized fixture calendar，而非通用日期规则 |

这是**层次互补**，不是已证明的字节级一一来源关系：mode-9 行目前没有查到直接关联 `comps.txt` 预设名的外键，participant IDs 也未映射到 `cftp` 的队伍槽位；因此不能声称某个 `fixtures_N` 就是某一份 `comp_*.dbc` 的生成结果。创建新赛事时可优先用其 `dats/fxds` 生成允许日期，用 `cftp` 生成抽象配对；只有在找到赛事/赛季/participant ID 对照后，才应将 mode-9 数据作为可选的官方实际日历覆盖。不要直接复制旧 participant IDs 或 2022–2024 日期到新赛事。

### 生成器接口建议（未实现）

新增可选 calendar provider，不改现有转换层：

```text
resolve_fixture_calendar(competition_key, season, participant_id_map)
    -> list[{participant_a_id, participant_b_id, date, time, round_index}]
```

provider 应要求显式的 `fixture_index → competition/season` 与 participant-ID crosswalk；命中并全部解析后才返回 mode-9 日历，否则回退到 preset `cftp + dats/fxds` 规则生成。这样将“固定历史赛程”与“新建赛事模板”隔离，不会把一季具体赛程误当成多年周期。

## 重跑与产物

```powershell
python -I scripts\modding_decode_presets.py
```

脚本仍会处理全部 1,219 个成员；字段流 1,178 个，mode-9 fixture calendar 41 个。所有完整 rows（包括原始 25-byte hex、偏移、日期/时间候选和全文件统计）写入：

- `reports/editor_presets/presets_semantics/fixtures_0.json` … `fixtures_40.json`
- `reports/editor_presets/presets_semantics/presets_semantics_index.json`

输入只读 `reports/editor_presets/comps_fmf/comps/fixtures_*.dbc`，输出只写工作区。