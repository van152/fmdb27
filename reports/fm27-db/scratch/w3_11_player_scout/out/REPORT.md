# W3-11 球探卡与妖人筛选器 — 自测报告

基准日期: 2026-07-01
检查项: 22/22 通过
结果: PASS

## 明细

- [ok] Haaland found: uid=28049320 name=Harry Kane
- [ok] Haaland CA>150: CA=188
- [ok] Haaland has 54 attrs: attrs=54
- [ok] Haaland has positions: positions=['GK', 'SW', 'DL', 'DC', 'DR']
- [ok] Female player UID 2000168051: name=Aitana Bonmatí CA=190 PA=192
- [ok] At least one female player found: 
- [ok] Guardiola found: uid=1120 name=Pep Guardiola
- [ok] wonderkids rc==0: rc=0
- [ok] wonderkids output non-empty: len=847
- [ok] wonderkids has 10 rows: 
- [ok] top-managers rc==0: rc=0
- [ok] top-managers output non-empty: len=830
- [ok] search rc==0: rc=0
- [ok] search finds Messi: 
- [ok] wonderkids export rc==0: 
- [ok] CSV file exists: 
- [ok] CSV starts with UTF-8-SIG BOM: 
- [ok] CSV has header: 
- [ok] CSV has 10 data rows + header: lines=11
- [ok] JSON is valid: 
- [ok] JSON has uid: 
- [ok] JSON has 54 attributes: 

## 产物
- `scripts/w3_11_player_scout.py`
- `<fm27-db>\scratch\w3_11_player_scout\out\selftest_result.json`
- `<fm27-db>\scratch\w3_11_player_scout\out\REPORT.md`
- `<fm27-db>\scratch\w3_11_player_scout\out\DONE.md`
