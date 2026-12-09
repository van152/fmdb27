# t154 Cross-Archive Consistency Audit

status: complete | sources: lang_db_2400 + lang_update_db (704 members, 22 langs), pl_hist + non_pl_hist (7.73 M career rows), reference: t139 SQLite warehouse.

## 1. Language DB -> core entity UID coverage

| Entity | Lang | Total rows | Matched | Unmatched | Coverage | Dangling DBIDs (top) |
|---|---|---:|---:|---:|---:|---|
| Club | English (8) | 83,837 | 83,778 | 59 | 99.9296% | [2628, 611585, 755708, 1103842, 4300757, 6410641, 8103642, 8105827, 12019358, 12064591] |
| Club | Chinese Simple (1000002) | 83,837 | 83,778 | 59 | 99.9296% | [2628, 611585, 755708, 1103842, 4300757, 6410641, 8103642, 8105827, 12019358, 12064591] |
| Club | Chinese Traditional (1000003) | 83,837 | 83,778 | 59 | 99.9296% | [2628, 611585, 755708, 1103842, 4300757, 6410641, 8103642, 8105827, 12019358, 12064591] |
| Nation | English (8) | 251 | 251 | 0 | 100.0% | [] |
| Nation | Chinese Simple (1000002) | 251 | 251 | 0 | 100.0% | [] |
| Nation | Chinese Traditional (1000003) | 251 | 251 | 0 | 100.0% | [] |
| Comp | English (8) | 7,035 | 7,035 | 0 | 100.0% | [] |
| Comp | Chinese Simple (1000002) | 7,035 | 7,035 | 0 | 100.0% | [] |
| Comp | Chinese Traditional (1000003) | 7,035 | 7,035 | 0 | 100.0% | [] |
| Stadium | English (8) | 48,158 | 48,144 | 14 | 99.9709% | [767559, 980222, 1300082, 1300136, 7547540, 16079316, 18021745, 29075062, 29075064, 29075068] |
| Stadium | Chinese Simple (1000002) | 48,158 | 48,144 | 14 | 99.9709% | [767559, 980222, 1300082, 1300136, 7547540, 16079316, 18021745, 29075062, 29075064, 29075068] |
| Stadium | Chinese Traditional (1000003) | 48,158 | 48,144 | 14 | 99.9709% | [767559, 980222, 1300082, 1300136, 7547540, 16079316, 18021745, 29075062, 29075064, 29075068] |
| City | English (8) | 56,018 | 56,013 | 5 | 99.9911% | [1037207, 8428326, 37081580, 45052321, 85013486] |
| City | Chinese Simple (1000002) | 56,018 | 56,013 | 5 | 99.9911% | [1037207, 8428326, 37081580, 45052321, 85013486] |
| City | Chinese Traditional (1000003) | 56,018 | 56,013 | 5 | 99.9911% | [1037207, 8428326, 37081580, 45052321, 85013486] |

### Per-language rollup (focus languages, all entities)
| Lang | Total | Matched | Unmatched | Coverage |
|---|---:|---:|---:|---:|
| English (8) | 195,299 | 195,221 | 78 | 99.9601% |
| Chinese Simple (1000002) | 195,299 | 195,221 | 78 | 99.9601% |
| Chinese Traditional (1000003) | 195,299 | 195,221 | 78 | 99.9601% |

## 2. Career history -> reference UID hit rate

| File | Field | Real rows | Hit | Hit rate | Dangling distinct | Dangling sample |
|---|---|---:|---:|---:|---:|---|
| pl_hist | person_uid | 4,515,803 | 4,515,803 | 100.0% | 0 | [] |
| pl_hist | club_uid | 4,499,746 | 4,499,746 | 100.0% | 0 | [] |
| pl_hist | comp_uid | 3,646,296 | 3,646,296 | 100.0% | 0 | [] |
| non_pl_hist | person_uid | 3,212,443 | 2,675,146 | 83.2745% | 62257 | [8, 24, 37, 38, 41, 48, 49, 53, 57, 59] |
| non_pl_hist | club_or_nation_id | 3,212,443 | 3,212,443 | 100.0% | 0 | [] |

## 3. Findings

- pl_hist: all non-NULL person/club/comp references resolve (100% hit); only NULL sentinels are absent.
- non_pl_hist: club/nation references 100% valid; person_uid has dangling references to staff absent from people_db.
- lang_db: Nation/Comp full coverage; Club/Stadium/City near-full with a handful of dangling DBIDs.
