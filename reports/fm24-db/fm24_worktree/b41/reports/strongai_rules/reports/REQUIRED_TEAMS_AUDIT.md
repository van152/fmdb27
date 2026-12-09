# required_teams / Fallback Teams 证据审计

- 国家样本：56
- required_teams 记录：1224

## 结构分布

| 结构 | 条数 |
| --- | ---: |
| minimum_only_or_sentinel | 606 |
| fixed | 236 |
| range | 228 |
| missing | 154 |

## 交叉统计

| 指标 | 条数 |
| --- | ---: |
| dynamic_total | 834 |
| dynamic_backup_positive | 79 |
| range | 228 |
| range_backup_positive | 56 |
| required_league_range_differs | 51 |
| league_range_contained_in_required_range | 115 |
| required_equals_league_range | 82 |
| dynamic_backup_not_positive | 755 |
| max_negative | 606 |
| max_negative_backup_not_positive | 583 |
| range_backup_not_positive | 172 |
| use_min_or_max_true | 35 |
| endpoint_constraint_ok | 15 |
| max_negative_backup_positive | 23 |
| required_max_negative_league_comp_has_range | 25 |
| min_only_league_meets_min | 21 |
| min_only_league_below_min | 4 |
| league_range_outside_required_range | 3 |

## 规则交叉解读

国家级 required_teams 与具体 league_comps 的 min/max 不要求逐字段完全相等：
- 33 条人数范围虽然不相等，但仍落在国家允许范围内。
- 15 条 use_min_or_max 端点约束符合最小/最大端点。
- 仅 3 条普通范围超出国家范围；另有 4 条 min-only 候选低于最小人数。
- 21 条 min-only 候选满足最小人数。
以上超界只作为静态 review，不等于已经证明游戏文件无效。

## maximum_number_teams 分布

- -1: 606
- <missing>: 154
- 16: 70
- 18: 53
- 20: 53
- 10: 49
- 14: 46
- 12: 43
- 0: 22
- 13: 17
- 15: 16
- 11: 14
- 8: 11
- 24: 10
- 7: 8
- 19: 8
- 17: 7
- 6: 7
- 21: 6
- 9: 5

## backup_teams 分布

- <missing>: 1045
- 16: 33
- 14: 24
- 12: 21
- 18: 21
- 20: 18
- 0: 11
- 10: 10
- 24: 6
- 15: 4
- 28: 3
- 13: 3
- 84: 3
- 5: 3
- 48: 2
- 19: 2
- 37: 1
- 38: 1
- 17: 1
- 1: 1

## 动态范围且有备用球队的样本

| 国家 | competition | min | max | backup | use_min_or_max |
| --- | ---: | ---: | ---: | ---: | --- |
| arg.xml | 102421 | 26 | 28 | 28 | False |
| arg.xml | 102422 | 37 | 38 | 38 | False |
| bel.xml | 1 | 16 | 18 | 16 | False |
| bel.xml | 2 | 12 | 16 | 16 | False |
| bel.xml | 8154824 | 17 | 20 | 18 | False |
| blr.xml | 7483354 | 15 | 16 | 15 | True |
| blr.xml | 7483366 | 17 | 18 | 17 | True |
| bul.xml | 7500000 | 14 | 16 | 16 | False |
| bul.xml | 7500118 | 18 | 20 | 18 | False |
| chi.xml | 5250793 | 16 | -1 | 16 | False |
| chn.xml | 130931 | 16 | 18 | 15 | True |
| chn.xml | 130931 | 16 | 18 | 16 | True |
| chn.xml | 131126 | 16 | 18 | 13 | True |
| chn.xml | 131126 | 16 | 18 | 16 | True |
| cro.xml | 129646 | 10 | 12 | 12 | False |
| cro.xml | 145436 | 15 | -1 | 16 | False |
| cze.xml | 131287 | 16 | 18 | 16 | False |
| cze.xml | 131288 | 14 | 16 | 16 | False |
| cze.xml | 136041 | 16 | -1 | 1 | False |
| cze.xml | 145433 | 0 | -1 | 50 | False |
| cze.xml | 145434 | 0 | -1 | 84 | False |
| den.xml | 8 | 11 | 12 | 12 | False |
| den.xml | 1702406 | 40 | -1 | 40 | False |
| eng.xml | 150990 | -1 | -1 | 48 | False |
| fin.xml | 33000118 | 9 | 12 | 12 | False |

## 解释边界

- Read-only observations of official basic-comps XML.
- Advanced required-teams schema: if maximum exceeds minimum, any value in range is acceptable; if only minimum is set, it must meet the minimum.
- The executable explicitly emits an error for changing-size divisions lacking a backup-team count.
- The raw -1 value is not treated as an ordinary maximum; its exact engine semantics remain unproven by this audit.
- A populated backup count does not alone prove the next-season roster outcome.
