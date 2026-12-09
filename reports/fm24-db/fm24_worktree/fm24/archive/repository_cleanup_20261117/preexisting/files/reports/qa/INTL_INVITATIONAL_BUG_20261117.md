# 两个消失赛事的配置诊断（国际邀请 / 超级杯）

日期：2026-11-17
范围：只读检查 `<home>\Documents\Sports Interactive\Football Manager 2024\editor data\世界0.3.6.xml` / `世界0.3.6.fmf`；所有产物写入本工作区。

## 1. 国际邀请赛（DBID 23359921 / uid 100330096755503537）

原为 `中国业余联赛青岛赛区甲级联赛`，0.3.6 改名并把 `dbty` 从 28（Inactive）改成 13（Friendly），但规则文件仍为：

- `type="other_division"`（cmty=14，Domestic Other Division）
- 缺少 `level`（其余 12 个 comp 文件都有）

参赛队是青岛甲级联赛前 4 + 4 支越南俱乐部（河内、体工、广南、岘港），属于俱乐部邀请赛，应归为 Friendly Comp。

修正：`type` → `friendly_comp`，补 `level=0`。预期在游戏“友谊赛/Friendly Competitions”中出现。

## 2. 超级杯（DBID 2000340058 / uid 821952632447485007）

对比 0.3.5 与 0.3.6 的 FMF 解码结果，唯一被改动的规则文件类型是 file_records[12]：

| 版本 | `type` | cmty 含义 |
|---|---|---|
| 0.3.3 / 0.3.5 | `cup` | 4 = Cup |
| 0.3.6 | `friendly_comp` | 13 = Friendly Comp |

该赛事的 db_changes 只有 `ccti`（Continent）变更，没有 `dbty` 变更；0.3.5 一直用 `cup` 且正常。因此 0.3.6 把规则类型改成 `friendly_comp` 后，规则类型与数据库记录类型不一致，导致赛事不再被加载/显示。

修正：`type` 回到 `cup`（恢复 0.3.5 行为）。

## 修正汇总（语义 diff：2 条记录 / 3 个字段）

| 记录 | 路径 | 原值 | 修正后 |
|---|---|---|---|
| DBID=2000340058 | `/type` | friendly_comp | cup |
| DBID=23359921 | `/level` | 缺失 | 0 |
| DBID=23359921 | `/type` | other_division | friendly_comp |

## 产物

- 修正 XML：`reports/editor_gen/fix_international_invitation/世界0.3.6-fixed.xml`
- 可加载 FMF：`reports/editor_gen/fix_international_invitation/replicate/世界0.3.6-fixed-replicated.fmf`
- 复制链报告：`reports/editor_gen/fix_international_invitation/replicate/世界0.3.6-fixed-replicate-report.json`（PASS，语义 diff=0）
- 校验：0 ERROR / 124 warning；生成的 FMF 内 file_records[12].type=cup(4)、file_records[13].type=friendly_comp(13)、level=0。

## 验证口径

- L1/L2：schema 校验、跨版本对比、语义 diff、XML→DBC→FMF→解码回环均通过。
- L4：**未做**。本工作区红线禁止启动游戏/编辑器，需用户把生成的 FMF 放入 editor data 后新建存档实测。
