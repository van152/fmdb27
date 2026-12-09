# 表号 → 实体 绑定基线（协调者实测，2026-11-17）

方法：官方 Editor XML 的 `database_table_type`（记录级表号）+ `property`（大端 4cc 字段码）
→ `master.json#field_codes[code].locations` → 实体 XML 投票。

来源样本：主树与用户 Documents 只读的 40 份官方 XML（含 `世界0.3.6-fixed.xml`、`中国(D6) V24.4.xml`、邀请 v2）。

## 已确立绑定（官方 XML 直接证据）

| 表 | 实体 | 依据 | 置信 |
|---:|---|---|---|
| 0 | award | `AWci/AWmi` → award.xml#awar，151 票 100% | 高 |
| 1 | person | `Pcti/Pnti/Ptyp/Psna/Pfna/Pdob/PcHC/PSJO/PCJO` → person.xml#pers，9943 票 | 高 |
| 2 | city | `Cnam/Clat` → city.xml；另有 56,293×43B 坐标锚 | 已确认 |
| 3 | club | `Cnam/Csnm/Cndi/Cdvi/Csti` → club.xml#club，921 票 | 已确认 |
| 9 | nation? | 语言层 251 行国家名（LANG_LAYER） | 高（语言层） |
| 10 | nation | `Nntp/Ntxr/Nrgi/Nfap/Neu*` → nation.xml#nati，40 票 100% | 高 |
| 18 | city(次级) | 语言层 72 行城镇名（Oulu 等） | 中（语言层） |
| 21 | stadium | `Ssds/Sowi/Shtr/Shbr/Shbl` → stadium.xml#stad，550 票 100% | 已确认 |
| 25 | competition | `ccti/cnam/csnm/cext/dbty/levl/cpcm` → comp.xml#comp，196 票 | 已确认 |
| 56 | agreement | 官方 oracle + DAT 身份字节 + 22 语言层三方 | 已确认（b58） |

## 结构特殊，非实体表

| 表 | 依据 | 结论 |
|---:|---|---|
| 55 | 官方 XML 仅 `ADDR` 单属性，`db_unique_id=4294967297` 固定 | 全局配置/地址表，非实体 |

## 官方 XML 的覆盖边界（重要）

本机全部 40 份官方 XML 只出现表号：**0, 1, 2, 3, 9, 10, 18, 21, 25, 55, 56**。
其余 48 张表（尤其 39 张 server-only）**无法**由官方 XML 直接绑定，
必须靠 DAT 内部结构（行计数/身份重复 u32/语言层/外键命中）推断，
且必须显式标注 `candidate` 或 `unknown`，不得升为 confirmed。

## 行边界现状（b58 ALL_TABLE_FIELD_COVERAGE）

- `raw_traversable` 50/59，`typed` 4/59（t2/t3/t21/t25），`semantic_proven` 14/59。
- 39 张 server-only 表 `row_model=None`（连行边界都没有）。
- 未解边界 9 张：12/24/32/36/45/48/59/71/72。

## 给各路的作业约束

1. 绑定必须写依据（文件/行号/字节），`confirmed` 需至少两条独立证据。
2. 语言层覆盖仅 15 张表：{0,2,3,5,6,7,9,18,19,21,23,25,35,47,56} + person_names。
   无语言字段的实体不应出现在该集合，可作反证。
3. `master.json` 有 2144 个有序字段、56 个语言字段、192 个 client 字段，是字段语义真源。
4. 不得把 `arithmetic_candidate` 行边界说成已解析；不得用分布相关性命名字段。
