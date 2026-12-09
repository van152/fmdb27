# 官方赛事预设 → ⑤ 生成器 spec 转换层（PRESET_CONVERSION）

## 结论先行

1. **转换层已建成并验收通过**：`scripts/editor_preset_to_spec.py` 把
   `presets_semantics/<预设>.json` 转成 ⑤（editor_gen.py）可消费的 skeleton spec。三个命名
   预设（欧冠 1442、英超 1435、足总杯 1436）经 `editor_gen.py` + 预设专属 id-provider 实际
   生成 XML，`editor_validate.py` 全部 **0 ERROR**（PASS_WITH_WARNINGS，警告类型与真实
   编辑器文件相同，见 §6）。
2. **结构保真 100%**（可机验）：stages 数、每 stage 的 rounds 数、rkli 席位表行数、
   stage0 奖金/排名行数、typz 行数、历史条目数——spec 的
   `conversion_report.fidelity` 同时记录 source/emitted 两侧并逐项相等（§4）。
3. **字段级诚实账本**：未知字段不进 XML，全部进 spec 的 `passthrough` 区（ occurrence 计数
   + 样本路径 + 原值），三个预设的未映射率为 50-73% occurrence（欧冠 66.4% / 英超 73.2% /
   足总杯 50.2%），集中在少数大容器：联赛日程细则 `dats`/`stvd`、备选比赛日 `AfxD`、
   自定义赛程表 `cftp`、根级 `fxds`/`MtTv`/`hlps` 等（§5）。补一条映射规则重跑即增量提升。
4. **DB 引用可插拔、不虚构**：所有 ID 形状值（competition DBID/uid、rkli 的 stage-name
   DBID、nation Nnat）通过 editor_gen 的 `--id-provider` 钩子解析。每预设生成 faithful
   provider（返回官方模板自己的引用值——它们指向真实官方 DB 记录）；`placeholder_id_provider.py`
   是同契约的占位分配器演示（预留 3.00e9 区段）。两种模式均已实际跑通 0 ERROR。
5. **日期参数化**：预设日期与编辑器 XML 使用同一套"相对基年 2000"约定（编辑器文件里
   `base_year=2000` + 日期分量 2000/2001），因此日期记录原样转移；只有赛季起始年
   `styr` → comp `year` 参数化为 `parameters.season_year`（`--season-year` 可覆盖）。
   星期枚举经交叉验证为 **1=sun…7=sat**；日历 `mont` 与 season-window `stmn/enmn` 均为 **1 基月份 ID**（§3.2）。

## 1. 管道与产物

```
presets_semantics/<preset>.json                (上轮语义解码)
  │ scripts/editor_preset_to_spec.py           (本轮: 结构+枚举+日期+DB 引用转换)
  ▼
preset_specs/<preset>.spec.json                (⑤ 可消费 spec + 账本)
preset_specs/<preset>.id_provider.py           (生成的 faithful provider)
  │ scripts/editor_gen.py --spec ... --id-provider ...
  ▼
preset_specs/output/<preset>.xml               (编辑器格式 XML)
preset_specs/validation/<preset>.json          (editor_validate 报告)
```

| 预设 | spec | provider 调用 | XML | 校验 |
|---|---|---:|---:|---|
| comp_eur_champions_cup_2024_1442 | 204,553 B | 8 | 66,242 B | 0 err / 34 warn |
| comp_eng_prem_1435 | 66,674 B | 3 | 16,946 B | 0 err / 19 warn |
| comp_eng_fa_cup_1436 | 109,843 B | 10 | 39,562 B | 0 err / 16 warn |

另有两个演示：`output/patch_demo_fa_cup_params.xml`（patch 模式：FA 杯预设参数经
`--base 中国入欧洲.xml` 增量打入既有用户文件，5 操作 0 ERROR，base 文件只读未动）、
`output/_demo_placeholder_fa_cup.xml`（placeholder provider 端到端）。

## 2. 转换规则总表（有静态证据的映射）

目标格式 = 编辑器 advanced comp（`file_type="comp"` + `stages`/`rounds`），即真实用户文件
（中国入欧洲.xml / 世界0.3.2.xml）使用的形状；字段名即 schema 码。

### 2.1 根级（comp 记录）

| 预设码 | 编辑器码 | 变换 | 证据 |
|---|---|---|---|
| `comp` | `competition` record | `{unsigned id=comp tag, [large competition=uid], integer DBID}`，uid 取自树内 `ncmp` 复合引用、DBID 走 provider | 用户文件 competition 记录同形；ncmp 含 uid+DBID |
| `type` | `type` string | cmty 枚举：21→`club_champions_cup`，1→`division`，2→`main_cup` | cmty 枚举表；世界0.3.2 `type="division"` |
| `levl` | `level` integer | 直传 | 用户文件 |
| `styr` | `year` integer | **参数化** `parameters.season_year`（默认=styr） | 用户文件 year=2016(欧洲杯) |
| `ygap` | `year_interval`=1 | 语义不同（跨年数≠间隔年数），partial 记录 | — |
| `bsyr` | `base_year` | 直传 | 用户文件 base_year=2000 |
| `dtrn{stmn,styo,enmn,enyo}` | `date_range{start_month,start_year_offset,end_month,end_year_offset}` | 月 ID 1 基→字符串 | 英超 stmn=7→jul、欧冠 6→jun；用户文件同形，三源裁决见 §3.2 |
| `desc` | `description` | 直传 | — |
| `inac` | `comp_inactive` boolean | **推断**（语义注释为 Disable Test） | 布尔值恒 false，无风险 |
| `rkli` | `ranking_level_info` list | 行级映射见 2.3 | 用户文件 rlvi 行同形 |
| `stgs` | `stages` | 见 2.2 | — |
| `typz{levl,przm}` | `typical_prize_money{level,prize_money}` | 逐行 | 用户文件同形（该码不在 schema，警告与真实文件一致） |
| `natl` | `nation_list`（`large Nnat`，provider） | 逐项（三预设均空） | 用户文件 Nnat 同形 |
| `crgt` | `registered_teams`（空） | — | — |
| `tems` | `teams`（StTy 枚举字符串） | id: 6→`get_qualified_teams_for_comp` | StTy 枚举；用户文件 teams 项同形 |
| `hstn` / `ftcl` | —（spec `structured.history` / `season_splits`） | 编辑器 advanced 格式无落点 | — |
| `vers`/`ftye`/`fxri`/`file`/`XSvC`/`EdBr`/`EdDt`/`SubF` | —（spec `meta.preset_metadata`） | 预设信封元数据 | — |
| `branch`（comps.txt 第二列） | `branch` integer | 沿用预设族号，`--branch` 可覆盖 | 用户文件 branch=1436/1437 等 |
| — | `version`=1000 | 默认值（众数观察），`--version` 可覆盖 | 用户文件 999/1000 |

### 2.2 stage / round

| 预设码 | 编辑器码 | 变换 | 证据 |
|---|---|---|---|
| stage `id`（4 字符 tag） | `id` string | 原样（`chpr`/`bppr`/`leag`/`cup `） | 用户文件 stage id="leag"/"cup " |
| `indx` | `index` | 直传 | — |
| stage `type` 0/1 | `type` string `cup`/`league` | **推断**；英超 leag=1→league、欧冠 league phase=1→league（36 队新赛制）、足总杯=0→cup，与用户文件一致 | — |
| `ntms` | `number_teams` | 直传 | — |
| `stnm`（record 或标量） | `stage_name{unsigned id=stgn tag, stgn}` | 标量包装成 record | 用户文件 stage_name 同形 |
| `rnds` | `rounds` | 逐轮 | — |
| round `stnm` | `stage_name` | 同上 | — |
| `ntms`/`nmmt`/`nmlg`/`nmrp`/`nmxt`/`nchd` | `number_teams`/`number_matches`/`number_legs`/`number_replays`/`number_extra_teams`/`number_check_days` | 改名（nchd 见 dfrn） | 用户文件同形 |
| `drdt{time,dyow,dyom,mont,year}` | `draw_date` record | `{unsigned id=drdt tag, time, day_of_week, day_of_month, month, year}` | 用户文件 draw_date 同形 |
| `date{time,mtrl,mnsn,sbsn,ofsd}` | `date` record | `mtrl` 位域→`match_rules` 逗号串；`mnsn/sbsn`→`main/sub_stage_name`；`ofsd`→`offset_dates` | mtrl=3→"pen, extra_time" 与用户文件字面一致；drls/mtrl 位域枚举表见 §3.1 |
| `dat2{dyof,time,mnsn,sbsn,ofsd}` | 并入该轮 `date.offset_dates` 项 | `{day_offset, time, main/sub_stage_name}` | editor 第二腿用 offset_dates 表达；dat2.mtrl 保值 passthrough |
| `wrnk/lrnk{crk,hgrk,lwrk}` | `winner/loser_ranking_levels{id,current,high,low}` | tag 原样写回 `id` child | 用户文件同形（id=wrnk tag 值） |
| `rank{team,crk,hgrk,lwrk}` | `ranking_levels{team,current,high,low}` | 改名 | 用户文件同形 |
| `wnpz`/`lspz`/`apmn{cash,curr}` | `winner/loser_prize_money`/`appearance_money` record（`integer cash`） | advanced 格式轮次级无原生奖金字段，按 basic-stage 形状落点（partial 注记）；`curr` 保值 | csst 字段名；世界0.3.2 stage 级 appearance_money 同形 |
| `prio` | `priority` string | prio 枚举 1 基：6→`continental_cup_low`，2→`league_low` | prio 表 |
| `drrl` | `draw_rules` string | drls **位域**分解 | 32788=32768+16+4 → `display_seeds_during_draw, avoid_teams_from_same_nation, seeded_draw` |
| `cdes` | `draw_environment_size` | cdes 枚举 0→small/1→medium/2→large | cdes 表 |
| `strl`（轮次级） | `stadium_rules` | strl 枚举 1→home、16→ask_competition | strl 表；cprn.stadium_rules enum_ref=strl |
| `subr` | `subs_rules` | subs 枚举 58→`five_from_nine_max_three_stoppages`、61→`five_from_twelve_max_three_stoppages` | subs 表（exe .rdata） |
| `tvds{nmmt,ndow,tvty,tvmt,ntim,tvrp,fsdi,lsdi,dyow}` | `tv_dates{number_matches,new_day_of_week,tv_type,matches_type,new_time,televise_replay,first/last_date_index,day_of_week}` | 改名+枚举（tvts/tvmt） | cprn tv_dates li 字段 1:1 对应；tvts: 2→national；tvmt: 35→english_prem_matches |
| `vlgr{type,sed1,sed2}` | `valid_rules{type,seeding_1,seeding_2}` | type 保持 integer（枚举拼法未证实，注记） | — |
| `ctmp{ctin,hlct,hlti,alct,alti}` | `cup_tie_mappings{cup_tie_index,home/away_team_index,home/away_last_cup_tie}` | **推断** | cprn li 字段名对应 |
| `ofsd{dyof,time,nmmt,strl}` | `offset_dates{day_offset,time,number_matches,stadium_rules}` | 改名 | cprn offset_dates li 同字段 |
| `fxor` | `fixture_order` | fixture_order 枚举：4→reverse、6→very_random | fixture_order 表 |
| stage `sche{chcl,mtdy,tvds,brpd,…}` | `schedule` lgsh 项 | `chcl`→check_clashes(1→all)、`mtdy`→`match_days{day_of_week,time}`、`tvds`→`tv_dates`、`brpd`→`break_periods` | lgsh 字段；世界0.3.2 schedule 项同形 |
| `brpd{stdt,endt,enyr}/{sdfd,edfd,blpm,AlSd}` | `break_periods{start_date,end_date,end_year}/{start/end_date_fixture_date,block_postponed_matches,allow_specified_date}` | 改名 | lgsh li 字段名对应 |
| `tvDd{d2lA,stdt,tvDp}` | `tv_decision_dates{days_to_look_ahead,start_date,tv_decision_period}` | 改名 | leag 字段名对应 |
| `przm{posn,cash}` | `prize_money{position,cash}` | 逐行 | 用户文件 prize_money 行同形 |
| `relr{id:rlgr,nrpl,comp}` | `relegation{id,number_places,competition}` | rlgr tag 原样写回 | 世界0.3.2 relegation 同形 |
| `sort`（整型列表） | `sort_rules` 字符串列表 | srrl 枚举 0→goal_difference、1→goals_for、3→own_match、39→goals_for_away_not_own_match | srrl 表；用户文件同值 |
| `nrds` | `number_rounds` | 直传 | 用户文件 |
| `strq{stag,pref,iEsT}` | `requirements{stage,process_early_finish,check_if_empty_stage}` | **推断**；stag 解析为 stage 序号（tag→index，index 直用） | 用户文件 requirements 项形状 |
| `ldos` | `last_day_of_season_stage_index` | 直传 | 用户文件同码 |

### 2.3 rkli → ranking_level_info（席位表，逐行）

| 预设码 | 编辑器码 | 说明 |
|---|---|---|
| `levl` | `level` | 协会联赛层级 0..12 |
| `ntms` | `number_teams` | 该层级席位数（欧冠：1,1,2,4,8,8,12,7,11,13,14,1,2） |
| `type` | `type` | 保值 integer——rlvi type 枚举拼法未证实（partial 注记） |
| `mnsn`（标量 stgn） | `main_stage_name{unsigned id=mnsn tag, stgn}` | 小整数＝本地 stage-name 引用 |
| `mnsn`（record {stgn u48, DBID}） | `main_stage_name{unsigned id, large stgn, integer DBID(provider)}` | 复合 DB 引用，与用户文件 bottom_playoff.next_stage_main_stage_name 同形 |
| `cts1`/`cts2` | `count_teams_from_stage_1/2` | 改名 |

### 2.4 有意不映射（保值 passthrough 的容器）

`dats`（联赛日期细则，dtfl/hdty/cchp/rmic/idwi/amst 无已证实拼法）、`stvd`、`AfxD`（备选
比赛日）、`FxSt`（指定球场池）、`Cdpc`（关联赛事）、`cftp`（36 队自定义赛程表）、`FtDt`、
`exlg`、`pspl`/`tppr`/`lwpz`/`drpz`（位置附加赛/奖金变体）、`fxds`（根级比赛日规则组）、
`MtTv`（场次电视分成）、`hlps`（helpers）、`mstc`/`iqum`/`dcin`/`ttac`/`mtrl`(stage 级)、
`ACfl`（actual_comp_flags 位域）等。全部带 occurrence 计数与样本路径（§5）。

## 3. 关键解码结论（本轮新增证据）

### 3.1 位域枚举：mtrl / drls

预设的 `mtrl`（match rules）、`drrl`（draw rules）、`ACfl` 是 uint32 位域，其位值与
schema 枚举表 `mtrl`/`drls` 的 `enum_id` 一一对应（如 drrl=1073774612 =
1073741824 teams_play_within_same_group + 32768 + 16 + 4）。转换器按 2 的幂子集分解
（二进制表示唯一），残差≠0 时整段保值。**实测字面吻合**：预设 mtrl=3 →
`"pen, extra_time"`，而中国入欧洲.xml 的 date.match_rules 恰为 `"extra_time, pen"`（同集）。
预设的位域体系与编辑器序列化就是同一套——这把 PRESET_SEMANTICS §9 里 `mtrl`/`drrl` 的
推测升级为硬证据。

### 3.2 日期字段基准终裁（calendar `mont` 与 season window 分离）

- **具体日历字段 `mont`：1 基，`1=Jan … 12=Dec`。** 用户原始 `世界0.3.2.xml` 有 89 个完整年月日记录（5 个带 weekday）；`中国入欧洲.xml` 有 175 个（174 个带 weekday）。直接 XML 用 `month="jan"…"dec"` 人类可读月份；按 Gregorian 日期解释，所有有 weekday 的完整记录均匹配（0 mismatch）。
- **`dyow`：`1=Sun … 7=Sat`。** 上述原始用户 XML 日期+weekday 交叉核验 179 条；editor.exe `.rdata` 的 16-byte `{string pointer, enum_id}` 表另有 `1=sun, 2=mon, …, 7=sat`。
- **赛季窗口 `dtrn.stmn/enmn`：同为 1 基，`1=Jan … 12=Dec`。** 语义仍不同于具体日期的 `mont`，但二者月份编号同基准。fully-consumed field-stream preset 中的 1,003 组 `stmn/enmn` 均落在 1..12，0 值未出现；`enmn=12` 有 216 次，直接反驳旧的 0..11 假设。`comp_arg_primera_nacional` 等年历模板的 `{stmn=1,enmn=12}` 对应 Jan–Dec。
- **第三源（官方赛事月份）**：UEFA 2024/25 官方赛历的联赛阶段于 9 月 17–19 日开始、决赛为 2025-05-31；联赛阶段抽签为 8 月 29 日（不与本模板的 2000 年资格轮抽签记录混为一谈；来源：[UEFA 2024/25 dates](https://www.uefa.com/uefachampionsleague/news/0290-1bae124dbd1a-4a9fc08cd25c-1000/)）。UCL preset 有 `mont=9` 的 9 月日期、`mont=6` 的 6 月模板决赛，以及 `dtrn.stmn=6` 的 6 月赛季窗口；若对任一月份误用 0 基偏移，月份都会后移一月。
- **exe 静态表**：`input/editor.exe` `.rdata` file offset `0x18669c0` 的月表逐项为 `1=jan…12=dec`；weekday 表 `0x18670f0` 为 `2=mon…7=sat,1=sun`。按 `EXE_ENUMS.md` 的 pointer+enum-id 反序信封表方法直接解码，原始表和三源对照见 `reports/editor_presets/DATE_BASE_VERDICT.md`。
- 转换器现以共同的 1 基 helper 译 `mont/stmn/enmn`；它们仍在各自结构路径中映射，含义不混淆。`PRESET_FIELDS_V2.md` 与 `SPEC_FORMAT.md` 同步为本节终裁。

### 3.3 同名码碰撞的处置（对照 PRESET_SEMANTICS §2/§7）

| 码 | 预设语义 | schema 同名码 | 处置 |
|---|---|---|---|
| `indx` | 列表序号 | （Kit 等） | → `index`，仅 stage 级使用 |
| `cash` | 奖金数额 | Fine Amount | 上下文内改名（prize_money/cash 落点），无冲突 |
| `curr` | 货币引用 | Current Ranking | 保值 passthrough + partial 注记 |
| `date`/`dat2` | 日期记录 | Initial Market Pool Payment Date | → 轮次 `date` record（tag 原样），dat2 并入 offset_dates |
| `type` | 各层类型枚举 | 37 处 enum | 按上下文分别译码（cmty/fixture_order/valid_rules 整型） |
| `id` | record type tag | Meta | 原样写回 `id` integer child |
| `year`/`mont`/`time` 等 | 日期分量 | 同名同义 | 直接同名转移 |

## 4. 保真核对（source vs emitted，机验）

| 计数项 | 欧冠 | 英超 | 足总杯 |
|---|---|---|---|
| stages | 4 = 4 | 1 = 1 | 1 = 1 |
| rounds/stage | [6,3,0,5] = [6,3,0,5] | [0] = [0] | [11] = [11] |
| rkli 席位表行 | 13 = 13 | 0 = 0 | 0 = 0 |
| stage0 奖金行（przm） | 0 = 0 | 20 = 20 | 0 = 0 |
| stage0 排名行（rank） | 0 = 0 | 0 = 0 | 0 = 0 |
| typz 行 | 13 = 13 | 20 = 20 | 12 = 12 |
| 历史条目（hstn→structured） | 3 = 3 | 0 | 0 |

差异清单（有意为之，非丢失）：
1. `dat2` 不再是独立节点，并入该轮 `date.offset_dates`（编辑器形状）——腿数信息保留
   （`number_legs`/`offset_dates.day_offset`）。
2. `curr`（货币）不进 XML：advanced 格式无货币字段；金额全保留，货币值在 passthrough。
3. 轮次级奖金按 basic-stage 记录形状落点（`winner_prize_money` 等），编辑器是否读取待
   官方编辑器导入实测（TOOLS.md 边界 1 同款声明）。
4. 星期/月份/枚举从整数译成编辑器字符串拼法；`rlty`（rkli.type）与 `vlgr.type` 无已证实
   拼法，保持整数 + 注记。
5. `ygap`→`year_interval=1` 是近似（语义不同），spec partial 区注记。

## 5. unknown / passthrough 清单（如实计数）

| 预设 | occurrence 未映射率 | 未映射码数 | 主要容器（约占比） |
|---|---:|---:|---|
| 欧冠 | 1754/2643 = 66.4% | 113 | stage0 轮次参数（~531：iqum/mstc/strl 等轮次细节、tems 种子位）、AfxD 备选比赛日（~476）、stage2 联赛（~457：dats 8 项 + cftp 8×36 表 + FtDt）、OdDt/hlps/updy（根级日期与 helpers） |
| 英超 | 616/841 = 73.2% | 86 | stage0（~460：dats 15 项、stvd 9、Igcp 8、pspl、tvds 细节码）、fxds 根级规则组（~100） |
| 足总杯 | 484/965 = 50.2% | 42 | stage0（~192：hidl/lwdl 让球限制、tvds 细节、ctmp 已映射除外）、fxds（~176）、MtTv（~65） |

高频未映射码（三预设并集前几名）：`id`（passthrough 容器内的 record tag）、`dyom/mont/year/
dyow/time`（几乎全部来自 dats/fxds/AfxD 的日期细则）、`in_1/in_2`、`hidl/lwdl`、`mtrl`、
`nmmt`（细则容器内）。完整逐码账本在每份 spec 的 `passthrough` 区（occurrences + 样本路径
+ 原值），可直接用于下一轮增量映射。

## 6. 校验报告口径（0 ERROR 达成，警告构成）

三份生成 XML 的警告类型与真实用户文件（中国入欧洲.xml 179 条、世界0.3.2.xml 120 条）同族：

- `enum_table_unavailable`：`type`/`priority`/`subs_rules`/`tv_type` 等 code 在 schema 有多
  来源 enum 定义，校验器按设计跳过值检查（真实文件同样触发）。
- `field_code_not_in_schema`：`comp_inactive`/`registered_teams`/`typical_prize_money`/
  `winner/loser_ranking_levels`/`relegation` 等——schema 抽取缺口，但全部见于真实编辑器
  文件（中国入欧洲.xml 同样使用这些码）。
- `dependency_not_satisfied`：`date_range.start_month` 依赖 `start_day_of_month`（真实文件
  也不写该字段）；`ranking_levels` 在 cpfa 上下文为 boolean 的歧义。
- `field_type_mismatch`：`ranking_levels`（schema 有 boolean/list 两个变体，list 用法与
  真实文件一致）。

## 7. id-provider 接口设计（供总装⑩）

契约：`provide(kind: str, context: dict) -> str | int`，editor_gen 在解析
`{"generate_id": "<kind>"}` 节点时调用；`context` 含 `mode/parent_tag/parent_id/node_tag/
node_id`。键 = `(kind, parent_id, node_id)`，同键多次调用按文档序发生（转换器以同一顺序
生成，调用序列确定）。

- kinds：`competition_uid`（large）、`competition_dbid`（integer）、`stage_name_dbid`
  （integer）、`nation_nnats`（large）。
- 三种实现：
  1. **faithful**（每预设生成，验收所用）：返回预设自带记录值——官方模板对真实官方 DB
     记录的引用（如 rkli 的协会 stage-name DBID=2000223074、欧冠 DBID=1301394），不虚构
     协会 ID；适合"覆写官方赛事"类 mod。
  2. **placeholder**（`preset_specs/placeholder_id_provider.py`）：预留区段顺序分配，仅作
     占位演示，值不是真实 DB id。
  3. **总装分配器**（待 ⑩）：从本机 DB 快照分配新赛事 id；注意 rkli 复合引用的
     `stgn`(u48) 与 `DBID` 必须成对重写（spec `db_references` 列出全部值对，含来源路径）。
- spec 的 `db_references` 数组是全部引用的清单（kind/provider_key/fallback 值/来源路径），
  可作为分配器的输入表。

## 8. 重跑

```powershell
# 转换（默认 season_year=styr；--season-year/--branch/--version 可覆盖）
python -I scripts/editor_preset_to_spec.py reports/editor_presets/presets_semantics/comp_eur_champions_cup_2024_1442.json

# 生成 + 校验（skeleton 模式）
python -I scripts/editor_gen.py --spec reports/editor_gen/preset_specs/comp_eur_champions_cup_2024_1442.spec.json `
  --out reports/editor_gen/preset_specs/output/comp_eur_champions_cup_2024_1442.xml `
  --id-provider reports/editor_gen/preset_specs/comp_eur_champions_cup_2024_1442.id_provider.py:provide `
  --validation-out reports/editor_gen/preset_specs/validation/comp_eur_champions_cup_2024_1442.json

# patch 模式演示（预设参数打入既有用户文件；base 只读）
python -I scripts/editor_gen.py --base "<editor data>\中国入欧洲.xml" `
  --spec reports/editor_gen/preset_specs/patch_demo_fa_cup_params.spec.json `
  --out reports/editor_gen/preset_specs/output/patch_demo_fa_cup_params.xml
```

输入只读：`reports/editor_presets/presets_semantics/`、`reports/editor_schema/master.json`、
用户 editor data 目录（仅 --base 读取）。输出全部在工作区
`reports/editor_gen/preset_specs/`。未启动游戏或编辑器。

## 9. 边界与遗留

1. 未映射容器（§5）是下一步增量映射的明确清单；补规则在 `editor_preset_to_spec.py` 的
   对应 handler 中加一行即可，账本自动收敛。
2. `rlty`/`vlgr.type` 的枚举拼法、`actual_comp_flags` 位值表、`nmlg`（legs）与 `nmmt`
   （matches）的生成语义，建议在官方编辑器面板中人工确认一次后固化。
3. 生成的 XML 是"编辑器格式正确"（schema 校验 0 ERROR + 真实文件同形），"官方编辑器导入
   并运行"仍待实测（与 TOOLS.md 边界声明一致）。
4. 41 个 `fixtures_*.dbc`（跨赛季日历）不在本层范围内；若总装需要周期性赛程模板，另立转换。
