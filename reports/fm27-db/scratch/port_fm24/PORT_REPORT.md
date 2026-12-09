# GNCL / 世界1.2.1 → FM24 移植研究记录

> **已废弃（2026-12-08）**：FM24→FM27 迁移方向取消。本目录的 GNCL 移植、FM24 编辑器 hook 与相关产物停止维护，仅作历史记录保留，不要作为可用迁移链引用。

日期：2026-12-07　输入均为只读，输出仅在本目录 `out/`。

## 1. 结论速览

| 目标 | 结论 | 产物 |
|---|---|---|
| GNCL v7 → FM24 | 可行，语义已完整还原，已生成 FM24 基本国际规则 XML（待编辑器导入验证） | `out/GNCL_FM24_v1.xml` |
| 世界 1.2.1 → FM24 | **不需要反向移植**。1.2.1 是 0.3.8 在 FM27 上的「重编 UID 重建版」，唯一实质增量是大洲归属；已在 0.3.8 上做等价最小改动 | `out/世界0.3.8_亚洲版_1.2.1状态.xml` |

## 2. GNCL v7 到底是什么

`GNCL_v7_roster_knockout_candidate.fmf`（1,715 B）用 `w4_04_user_fmf_codec` 解码后是 2 个 file + 6 条 db_changes：

- file 0：`file_type=international`，`competitions` 只有 1 个引用（2003100001）
- file 1：`file_type=comp`，`type=6 (international_finals)`，year=2000，year_interval=1
  - stage 0：group，`ngps=8`、`ntms=32`、`ngrt=4`、`nrds=1`，32 支 `get_specific_team`，3 个日期（6/10、6/14、6/18 15:00），`qurl` 8 队晋级
  - stage 1：cup，队伍来自 stage 0，`rnds` 4 轮：DBID 17（8 队/4 场）、18（4 队/2 场）、19（2 队/1 场，季军）、20（2 队/1 场，决赛）
- db_changes：`ADDR`(table 55) + `cnam`/`csnm`/`c3ln`/`crep=20`/`dbty=6`

32 支球队 UID **全部存在于 FM24 数据库**（teams.flag=11 国家队），可 1:1 复用，无需重映射。

## 3. 为什么用「基本国际规则」形态

- FM24 与 FM27 的 `format/rule group/basic international {rules,cup,stage}.xml` **逐字节相同**（diff 仅根标签 `<properties>` vs `<record>`）。
- GNCL_v2.xml 就是这个形态，FM27 编辑器导入后自动转成 advanced 规则并跑通准备/模拟。
- 因此 FM24 侧沿用同一元素集合，只换外壳：`svvs 2700→2430`、`version 3754→3569`、`rule_group_version 1684→1536`。

已对 FM24 schema 做字段名核对（947 个合法字段名），本 XML 用到的规则字段全部命中；
`ten_from_eleven` / `extra_time, pen` / `neutral` / `international` / `group` / `cup` 均在 `世界0.3.8.xml`、`中国入欧洲.xml` 中实际出现过。

## 4. 已知差异与风险

1. **韩国 U23**：v7 里韩国带 `rst1=9`（U23）。`reserve_type_1` 属于 advanced 的 stage-teams 记录，
   基本规则的 `binc.teams` 列表项不含该字段，故本文件用韩国成年队（135）。要 U23 需走 advanced 形态。
2. `seeding_method` 未写，交给编辑器默认值（basic 的枚举是 `1/2`，advanced 是 `same_seeding` 等，两套并存）。
3. **未经过 FM24 编辑器**。GNCL 在 FM27 侧本身也还是候选：v5 能过准备+3 赛季但回验失败，v6 准备规则就失败。
4. 新赛事 DBID 2003100001 在 FM24 数据库中未被占用（当前最大 2000340046）。

## 5. 世界 1.2.1 的真实增量

按 `db_changes` 逐键对比（1.2.1 10,247 行 vs 0.3.8 11,452 行）：

- 共同键 9,391，仅 1.2.1 有 856，仅 0.3.8 有 2,061，共同键中值不同 8,100
- 值不同的 8,100 里，绝大多数是 `Pdob/Pfna/Pcna...` 人物字段 —— 因为 1.2.1 重建时**重新分配了对象 UID**
  （例：0.3.8 的 comp uid 形如 `821952632447485018`，1.2.1 是 `42033224<<32|42033224`）
- 所以**按 UID 反向 diff 没有意义**，1.2.1 不是 0.3.8 的增量补丁

唯一有语义的差异是赛事大洲：

| | 行数 | 目标大洲 |
|---|---|---|
| 世界1.2.1 (FM27) | 174 条 `ccti` | 全部 = 2（亚洲） |
| 世界0.3.8 (FM24) | 21 条 `ccti` | 全部 = 3（欧洲，China-in-Europe 实验） |

174 个目标里 151 个 UID 在 FM24 数据库中存在；另外 23 个是 FM27 专有/已删除。
其余 153 条对 FM24 是空操作（这些赛事本来就在亚洲）。

因此 FM24 想要「1.2.1 的亚洲状态」= 把 0.3.8 那 21 条 `ccti=3` 改成 `ccti=2`，
已在 `out/世界0.3.8_亚洲版_1.2.1状态.xml` 完成（其余 4,956,000+ 字节原样保留）。

涉及赛事：5628191、130931、135941、131126、23043714、1001961、191375760(China Champions Super Cup)、
130932、23356308、23356307、2000066026、2000341012、2000341001、1002873、2000341010、
2000341019、2000341018、2000341016、1002872、2000341002、2000341014。

## 6. 下一步

1. 在 FM24 编辑器导入 `GNCL_FM24_v1.xml`，看报错文本 → 据此定位是字段、枚举还是「新建国际赛事」本身的限制。
2. 若基本规则被拒，退到 advanced 形态：以 `中国入欧洲.xml` 的 1301388（6 组+淘汰）为骨架改写，
   `stage teams` 用 `get_specific_team` + `Ttea/DBID`，`cup round` 用 stage_name 17/18/19/20。
3. 若 FM24 根本不允许新建国际赛事，备选是把某个闲置的国际赛事改成 GNCL（改 cnam + 覆盖规则）。
