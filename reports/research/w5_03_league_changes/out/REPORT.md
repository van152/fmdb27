# W5-03 REPORT

## 覆盖

- 实体：8 个核心 + person 子集，字段总数 1918。
- property 双向索引：2215 项。
- 官方 DBC：16126 条，102 个属性。
- 硬枚举：15 个，分级 {'STATIC_EXACT': 5, 'L3_MAPPING_EXTRACTED': 5, 'STATIC_RULE': 1, 'STATIC_PARTIAL': 2, 'WAVE2_HOOK_REQUIRED': 2}。

## 验收口径

- `--selftest` 校验实体字段零漏、4CC↔整数精确、官方 DBC 16126 条、15 硬枚举 100% 定级/Hook。
- 所有证据均来自只读外部资产；L4=0，未启动 editor.exe/fm.exe。

## 硬枚举分级

- Posi: STATIC_EXACT — 0x1401bdbc0 LABEL near 0x1401bf8e0: v252=1 then doubling loop to 0x4000
- afms: L3_MAPPING_EXTRACTED — l3 extracted
- crrp: STATIC_RULE — 0x1401bdbc0 LABEL_144: 19 generated ranges 1-10..181-190
- dfms: L3_MAPPING_EXTRACTED — l3 extracted
- foms: L3_MAPPING_EXTRACTED — l3 extracted
- mdbj: STATIC_EXACT — 0x1401c1a50 LABEL_18 common LOWORD collector block
- mdjc: STATIC_PARTIAL — 0x1401bdbc0 LOWORD 63/62 before sub_1405DAF40
- mdjz: STATIC_EXACT — 0x1401c1a50: a2==mdjz adds leading 0 to common block
- mdnj: STATIC_PARTIAL — 0x1401bdbc0 86-value collector tail before sub_1405DAE50
- mj+c: STATIC_EXACT — 0x1401c1a50: a2==mj+c appends 63,62
- nprl: WAVE2_HOOK_REQUIRED — registration at 0x1401bf021; candidates built by 0x1405DB130/0x1401C6090 helpers
- ovrl: WAVE2_HOOK_REQUIRED — registration at 0x1401becee; candidates built by 0x1401C5C20/0x1405DAF40 helpers
- pfms: L3_MAPPING_EXTRACTED — l3 extracted
- sfms: L3_MAPPING_EXTRACTED — l3 extracted
- subs: STATIC_EXACT — 0x1401c2520 v16=0..90 (91 values)
