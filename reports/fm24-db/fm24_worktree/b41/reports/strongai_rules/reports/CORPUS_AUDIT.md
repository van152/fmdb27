# 竞赛规则解释器：全样本回归

来源：官方 basic comps XML + 已生成的 advanced XML + generator .spec.json。
仅只读分析源文件，输出保存在 strongai_rules/reports。
分析结果是静态解释，不等于官方编辑器验证。

样本 66 个，异常解析 0 个；
累计 5717 个事实，487 个杯赛轮次条目。
问题级别计数：{'error': 0, 'review': 71, 'warning': 0}。

## 各家族

| 家族 | 份数 |
| --- | ---: |
| advanced_xml | 5 |
| basic | 56 |
| generator_spec | 5 |

## 需要审查的诊断

- REQUIRED-TEAMS-SENTINEL: 54 次
- LEAGUE-OUTSIDE-REQUIRED-RANGE: 7 次
- SPEC-PASSTHROUGH: 4 次
- DUPLICATE-STAGE-INDEX: 3 次
- SCHEMA-RANGE: 2 次
- DIVISION-LINK-ASYNCHRONOUS: 1 次

## 逐样本

| 来源 | 事实 | 错误 | 复核 | 杯赛轮次 |
| --- | ---: | ---: | ---: | ---: |
| basic/arg.xml | 89 | 0 | 2 | 6 |
| basic/aus.xml | 46 | 0 | 2 | 5 |
| basic/aut.xml | 78 | 0 | 1 | 6 |
| basic/bel.xml | 113 | 0 | 1 | 9 |
| basic/blr.xml | 85 | 0 | 1 | 7 |
| basic/bra.xml | 135 | 0 | 1 | 12 |
| basic/bul.xml | 107 | 0 | 1 | 11 |
| basic/can.xml | 18 | 0 | 0 | 0 |
| basic/chi.xml | 76 | 0 | 1 | 6 |
| basic/chn.xml | 74 | 0 | 1 | 6 |
| basic/col.xml | 72 | 0 | 1 | 7 |
| basic/cro.xml | 80 | 0 | 1 | 6 |
| basic/cze.xml | 94 | 0 | 1 | 8 |
| basic/den.xml | 110 | 0 | 2 | 7 |
| basic/eng.xml | 316 | 0 | 1 | 36 |
| basic/esp.xml | 76 | 0 | 2 | 0 |
| basic/fin.xml | 42 | 0 | 1 | 0 |
| basic/fra.xml | 80 | 0 | 3 | 0 |
| basic/ger.xml | 96 | 0 | 1 | 6 |
| basic/gib.xml | 26 | 0 | 0 | 0 |
| basic/gre.xml | 41 | 0 | 1 | 0 |
| basic/hkg.xml | 104 | 0 | 1 | 12 |
| basic/hun.xml | 44 | 0 | 1 | 0 |
| basic/idn.xml | 75 | 0 | 1 | 6 |
| basic/ind.xml | 30 | 0 | 1 | 0 |
| basic/irl.xml | 145 | 0 | 1 | 19 |
| basic/isl.xml | 116 | 0 | 1 | 12 |
| basic/isr.xml | 97 | 0 | 1 | 7 |
| basic/ita.xml | 141 | 0 | 1 | 13 |
| basic/jpn.xml | 103 | 0 | 1 | 7 |
| basic/kor.xml | 73 | 0 | 1 | 7 |
| basic/lva.xml | 60 | 0 | 1 | 6 |
| basic/mas.xml | 84 | 0 | 1 | 6 |
| basic/mex.xml | 42 | 0 | 1 | 0 |
| basic/ned.xml | 47 | 0 | 1 | 0 |
| basic/nir.xml | 254 | 0 | 1 | 34 |
| basic/nor.xml | 158 | 0 | 1 | 16 |
| basic/per.xml | 22 | 0 | 1 | 0 |
| basic/pol.xml | 85 | 0 | 1 | 7 |
| basic/por.xml | 123 | 0 | 1 | 8 |
| basic/rou.xml | 64 | 0 | 1 | 0 |
| basic/rsa.xml | 136 | 0 | 1 | 16 |
| basic/rus.xml | 56 | 0 | 2 | 0 |
| basic/sco.xml | 165 | 0 | 1 | 16 |
| basic/sgp.xml | 22 | 0 | 1 | 0 |
| basic/sin.xml | 22 | 0 | 1 | 0 |
| basic/srb.xml | 73 | 0 | 1 | 6 |
| basic/sui.xml | 107 | 0 | 1 | 11 |
| basic/svk.xml | 76 | 0 | 1 | 6 |
| basic/svn.xml | 79 | 0 | 1 | 7 |
| basic/swe.xml | 70 | 0 | 1 | 0 |
| basic/tur.xml | 70 | 0 | 3 | 0 |
| basic/ukr.xml | 89 | 0 | 1 | 8 |
| basic/uru.xml | 85 | 0 | 1 | 8 |
| basic/usa.xml | 80 | 0 | 1 | 8 |
| basic/wal.xml | 149 | 0 | 2 | 19 |
| advanced_xml/_demo_placeholder_fa_cup.xml | 64 | 0 | 0 | 11 |
| advanced_xml/comp_eng_fa_cup_1436.xml | 64 | 0 | 0 | 11 |
| advanced_xml/comp_eng_prem_1435.xml | 15 | 0 | 0 | 0 |
| advanced_xml/comp_eur_champions_cup_2024_1442.xml | 100 | 0 | 0 | 14 |
| advanced_xml/patch_demo_fa_cup_params.xml | 252 | 0 | 3 | 18 |
| generator_spec/comp_afr_champions_league_1436.spec.json | 37 | 0 | 1 | 5 |
| generator_spec/comp_eng_fa_cup_1436.spec.json | 64 | 0 | 1 | 11 |
| generator_spec/comp_eng_prem_1435.spec.json | 15 | 0 | 1 | 0 |
| generator_spec/comp_eur_champions_cup_2024_1442.spec.json | 100 | 0 | 1 | 14 |
| generator_spec/patch_demo_fa_cup_params.spec.json | 6 | 0 | 0 | 0 |

## 解释器边界

- 负数上限（尤其 -1）视为未知哨兵，不当成普通大小比较。
- review 是静态疑点，并非游戏文件无效的证明。
- 通用比赛动态行为、跨赛季状态以及 DBC 写入执行器未复现。
- spec 的 passthrough 行为独立警告，不推断原规则被删除。
