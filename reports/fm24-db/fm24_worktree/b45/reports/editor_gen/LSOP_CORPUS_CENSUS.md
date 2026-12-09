# LSOP 2/4/5 语料搜捕（b45）

本文件由 `scripts/lsop_corpus_census.py` 生成，**请勿手工编辑**；重跑命令：

```powershell
py -V:3.12 -I scripts/lsop_corpus_census.py       # 六范围普查（本文件 + 摘要 JSON）
py -V:3.12 -I scripts/lsop_xml_crosscheck.py       # 二进制 ↔ 编辑器 XML 直方图 L2 对照
```

全部访问只读（游戏 Z: 与用户 Documents 严格只读）；产物只写本工作区。
证据等级按 README 口径：**L1** 自家回环 / **L2** 独立参照 / **L3** exe 静态 / **L4** 真机加载。
**本任务 L4 = 0 项**（禁止启动游戏/编辑器）。

## 结论先行

- **找到真实语料**：lsop=2 共 **2,549** 条、lsop=4 共 **32** 条、lsop=5 **0** 条。
  - 用户 Documents 36 个档案：lsop=2 **2,503** 条、lsop=4 **32** 条。
  - 游戏 `data/` 官方 DBC：lsop=2 **46** 条、lsop=4 0 条。
- **形状与静态执行器一致**：全部目标记录都是 `nwvl={lsop,olvl}` 或 `{id,lsop,olvl}`，`olvl` 是非空 record，**没有** `valu`——删除/合并语义，不是字段写入。
- **L2 独立对照通过**：同目录 `.xml`（编辑器自己的序列化）与二进制直方图逐值相同，见 `lsop_xml_binary_crosscheck.json`。
- lsop=5 在全部六个范围内**仍为 0 条**（穷尽性负结果，见 §7.4）。

## 六范围总表

| # | 范围 | 方法 | 容器/成员 | 记录数 | lsop 分布 | 2/4/5 命中 |
|---|---|---|---:|---:|---|---:|
| 1 | reports/editor_fmf/dbc_decoded -- decoded editor DBC JSON | §1 | 14 | 105,501 | `{"0": 1081, "1": 15704, "3": 40}` | 0 |
| 2 | user Documents 'editor data' -- .fmf binary truth + .xml GUI reference | §2 | 36 | 277,184 | `{"0": 20838, "1": 19884, "2": 2503, "3": 8019, "4": 32}` | 2,535 |
| 3 | game install data/ -- .dbc files + .fmf/.afe archive members + all other file types byte-scanned | §3 | 71 | 30,733 | `{"0": 6, "1": 16086, "2": 46}` | 46 |
| 4 | reports/save_decode/samples -- save-game .fm containers | §4 | 12 | 140,986 | `{"ADDR": 3264, "COPY": 0, "DELE": 32}` | 0 |
| 5 | reports/editor_presets -- 1,220 JSON member dumps + 5 .txt trees + preset_field_map.json | §5 | 1,220 | 675,345 | `{}` | 0 |
| 6 | reports/strongai_save -- decode artifacts, extracted members, and save samples | §6 | 111 | 0 | `{}` | 0 |

## 汇总 lsop 直方图（全部二进制来源）

| lsop | 条数 | 执行器分支 |
|---:|---:|---|
| 0 | 21,925 | `sub_141430CE0` case 0 |
| 1 | 51,674 | `sub_141430CE0` case 1 |
| 2 | 2,549 | `sub_141430CE0` case 2 |
| 3 | 8,059 | `sub_141430CE0` case 3 |
| 4 | 32 | `sub_141430CE0` case 4 |

## 1. reports/editor_fmf/dbc_decoded -- decoded editor DBC JSON

**方法**：json.load each decoded dump; every db_changes_table.records row inspected for a nested nwvl.lsop; where dbc_expanded/ holds the source payload the parsed lsop count is cross-checked against a b'posl' byte count

```json
{
  "scope": "1. reports/editor_fmf/dbc_decoded -- decoded editor DBC JSON",
  "method": "json.load each decoded dump; every db_changes_table.records row inspected for a nested nwvl.lsop; where dbc_expanded/ holds the source payload the parsed lsop count is cross-checked against a b'posl' byte count",
  "containers": 14,
  "records": 105501,
  "lsop_totals": {
    "0": 1081,
    "1": 15704,
    "3": 40
  },
  "byte_checked_files": 12,
  "byte_check_unavailable": 2,
  "byte_check_mismatches": [],
  "target_record_count": 0
}
```

## 2. user Documents 'editor data' -- .fmf binary truth + .xml GUI reference

**方法**：every *.fmf opened as afe. / resource-fmf. / block-zstd AFE; every .dbc member expanded through all four cbd. variants and decoded; every *.xml additionally scanned for <integer id="lsop" value="N"/> as an independent rendering

```json
{
  "scope": "2. user Documents 'editor data' -- .fmf binary truth + .xml GUI reference",
  "method": "every *.fmf opened as afe. / resource-fmf. / block-zstd AFE; every .dbc member expanded through all four cbd. variants and decoded; every *.xml additionally scanned for <integer id=\"lsop\" value=\"N\"/> as an independent rendering",
  "fmf_containers": 36,
  "dbc_payloads_decoded": 36,
  "non_dbc_members": 72,
  "non_dbc_posl_byte_hits": 0,
  "non_dbc_members_with_posl": [],
  "records": 277184,
  "lsop_totals": {
    "0": 20838,
    "1": 19884,
    "2": 2503,
    "3": 8019,
    "4": 32
  },
  "target_record_count": 2535,
  "xml_snapshots": {
    "files": 6,
    "identical_to_live": 4,
    "divergent_from_live": 1,
    "lsop_245": {
      "2": 2,
      "4": 0,
      "5": 0
    }
  },
  "xml_reference": {
    "files_with_lsop": 38,
    "lsop_totals": {
      "0": 17773,
      "1": 15034,
      "2": 1852,
      "3": 4004,
      "4": 13
    },
    "live_files_with_lsop": 33,
    "live_lsop_totals": {
      "0": 17773,
      "1": 15034,
      "2": 1852,
      "3": 4004,
      "4": 13
    },
    "files": [
      {
        "file": "123.xml",
        "lsop_counts": {},
        "snapshot": false
      },
      {
        "file": "_debug_Csti_alias.xml",
        "lsop_counts": {},
        "snapshot": false
      },
      {
        "file": "_debug_Ssds_exchange_test.xml",
        "lsop_counts": {
          "0": 1
        },
        "snapshot": false
      },
      {
        "file": "_debug_Ssds_nested_full.xml",
        "lsop_counts": {
          "0": 1
        },
        "snapshot": false
      },
      {
        "file": "backup\\China Rules Champions Diagnostic.xml",
        "lsop_counts": {
          "0": 16,
          "1": 34
        },
        "snapshot": false
      },
      {
        "file": "backup\\China Super Independent Test.xml",
        "lsop_counts": {
          "0": 16,
          "1": 34
        },
        "snapshot": false
      },
      {
        "file": "backup\\China(D6) V24.4.xml",
        "lsop_counts": {
          "0": 2787,
          "1": 8661,
          "2": 117,
          "3": 55,
          "4": 13
        },
        "snapshot": false
      },
      {
        "file": "backup\\China-champions-diagnostic.xml",
        "lsop_counts": {
          "0": 16,
          "1": 34
        },
        "snapshot": false
      },
      {
        "file": "backup\\China-current-resume-backup.xml",
        "lsop_counts": {
          "0": 16,
          "1": 34
        },
        "snapshot": false
      },
      {
        "file": "backup\\China-diagnostic-db-fixed.xml",
        "lsop_counts": {
          "0": 16,
          "1": 34
        },
        "snapshot": false
      },
      {
        "file": "backup\\China-diagnostic-source0.xml",
        "lsop_counts": {
          "0": 16,
          "1": 34
        },
        "snapshot": false
      },
      {
        "file": "backup\\China-diagnostic-source1.xml",
        "lsop_counts": {
          "0": 16,
          "1": 34
        },
        "snapshot": false
      },
      {
        "file": "backup\\China-diagnostic-source2.xml",
        "lsop_counts": {
          "0": 16,
          "1": 34
        },
        "snapshot": false
      },
      {
        "file": "backup\\China-diagnostic-source3.xml",
        "lsop_counts": {
          "0": 16,
          "1": 34
        },
        "snapshot": false
      },
      {
        "file": "backup\\China-full-db-fixed.xml",
        "lsop_counts": {
          "0": 16,
          "1": 34
        },
        "snapshot": false
      },
      {
        "file": "backup\\China-round-names-fixed.xml",
        "lsop_counts": {
          "0": 16,
          "1": 34
        },
        "snapshot": false
      },
      {
        "file": "backup\\China-rules-engine-pass2.xml",
        "lsop_counts": {
          "0": 16,
          "1": 34
        },
        "snapshot": false
      },
      {
        "file": "backup\\China-rules-group-schema.xml",
        "lsop_coun
```

## 3. game install data/ -- .dbc files + .fmf/.afe archive members + all other file types byte-scanned

**方法**：each *.dbc expanded via expand_dbc_any (v5 zlib+AES, v6 mode0 zstd, v6 mode1 AES+zstd) then decoded; each *.fmf/.afe opened as resource-FMF or block-zstd AFE, every member decompressed, any cbd./chcd member decoded; a raw b'posl' byte count per archive is recorded as a byte-level cross-check on the parsed counts; every remaining file under data/ (.lnc/.edt/.ddt/.dat/.fim/.json/.xml/...) byte-scanned for b'posl'

```json
{
  "scope": "3. game install data/ -- .dbc files + .fmf/.afe archive members + all other file types byte-scanned",
  "method": "each *.dbc expanded via expand_dbc_any (v5 zlib+AES, v6 mode0 zstd, v6 mode1 AES+zstd) then decoded; each *.fmf/.afe opened as resource-FMF or block-zstd AFE, every member decompressed, any cbd./chcd member decoded; a raw b'posl' byte count per archive is recorded as a byte-level cross-check on the parsed counts; every remaining file under data/ (.lnc/.edt/.ddt/.dat/.fim/.json/.xml/...) byte-scanned for b'posl'",
  "other_files_scanned": 3790,
  "other_file_bytes": 2165047935,
  "other_posl_byte_hits": 0,
  "dbc_files": 35,
  "dbc_records": 14709,
  "dbc_decoded": 19,
  "dbc_payload_only": 16,
  "dbc_container_failed": 0,
  "dbc_posl_byte_hits": 779,
  "dbc_without_posl_bytes": 23,
  "fmf_files": 36,
  "fmf_members_scanned": 69719,
  "fmf_member_bytes": 6374636826,
  "fmf_archives_walked": 34,
  "fmf_archives_raw_only": 2,
  "fmf_archives_failed": 0,
  "fmf_member_errors": 0,
  "fmf_raw_posl_byte_hits": 2,
  "fmf_raw_cbd_markers": 1,
  "lsop_totals": {
    "0": 6,
    "1": 16086,
    "2": 46
  },
  "target_record_count": 46,
  "other_files": [
    {
      "file": "database\\db\\2300\\2300_fm\\2300_fm.xml",
      "bytes": 836,
      "posl_byte_hits": 0
    },
    {
      "file": "database\\db\\2300\\2300_fm\\basic_people_db.dat",
      "bytes": 12073096,
      "posl_byte_hits": 0
    },
    {
      "file": "database\\db\\2300\\2300_fm\\client_db.dat",
      "bytes": 12555117,
      "posl_byte_hits": 0
    },
    {
      "file": "database\\db\\2300\\2300_fm\\lang_db.dat",
      "bytes": 71710764,
      "posl_byte_hits": 0
    },
    {
      "file": "database\\db\\2300\\2300_fm\\non_pl_hist_dt.dat",
      "bytes": 24368622,
      "posl_byte_hits": 0
    },
    {
      "file": "database\\db\\2300\\2300_fm\\non_pl_hist_id.dat",
      "bytes": 5628080,
      "posl_byte_hits": 0
    },
    {
      "file": "database\\db\\2300\\2300_fm\\non_pl_hist_index.dat",
      "bytes": 5692844,
      "posl_byte_hits": 0
    },
    {
      "file": "database\\db\\2300\\2300_fm\\people_db.dat",
      "bytes": 72042878,
      "posl_byte_hits": 0
    },
    {
      "file": "database\\db\\2300\\2300_fm\\pl_hist_dt.dat",
      "bytes": 48405154,
      "posl_byte_hits": 0
    },
    {
      "file": "database\\db\\2300\\2300_fm\\pl_hist_id.dat",
      "bytes": 3897560,
      "posl_byte_hits": 0
    },
    {
      "file": "database\\db\\2300\\2300_fm\\pl_hist_index.dat",
      "bytes": 3897564,
      "posl_byte_hits": 0
    },
    {
      "file": "database\\db\\2300\\lnc\\all\\carpi.lnc",
      "bytes": 106,
      "posl_byte_hits": 0
    },
    {
      "file": "database\\db\\2300\\lnc\\all\\chinese comps.lnc",
      "bytes": 947,
      "posl_byte_hits": 0
    },
    {
      "file": "database\\db\\2300\\lnc\\all\\chinese team names.lnc",
      "bytes": 10462,
      "posl_byte_hits": 0
    },
    {
      "file": "database\\db\\2300\\lnc\\all\\euro and vanarama names.lnc",
      "bytes": 2594,
      "posl_byte_hits": 0
    },
    {
      "file": "database\\db\\2300\\lnc\\all\\fake.lnc",
      "bytes": 584,
      "posl_byte_hits": 0
    },
    {
      "file": "database\\db\\2300\\lnc\\all\\fake.lnc.bak",
      "bytes": 580,
      "posl_byte_hits": 0
    },
    {
      "file": "database\\db\\2300\\lnc\\all\\greek name change.lnc",
      "bytes": 288,
      "posl_byte_hits": 0
    },
    {
      "file": "database\\db\\2300\\lnc\\all\\greek team names.lnc",
      "bytes": 17328,
      "posl_byte_hits": 0
    },
    {
      "file": "database\\db\\2300\\lnc\\all\\korean name change.lnc",
      "bytes": 486,
      "posl_byte_hits": 0
    },
    {
      "file": "database\\db\\2300\\lnc\\all\\lic_dan_swe_fra.lnc",
      "bytes": 1756,
      "posl_byte_hits": 0
    },
    {
      "file": "database\\db\\2300\\lnc\\all\\nleague.lnc",
      "bytes": 511394,
      "posl_byte_hits": 0
    },
    {
      "file": "database\\db\\2300\\lnc\\all\\roma.
```

## 4. reports/save_decode/samples -- save-game .fm containers

**方法**：parse_save() for the fmf. directory, then every .cmt member decompressed with the save reader's own Zstandard frame path and parsed as a tmc. typed record stream to EOF

> tmc. rows carry dtty/duni/prty/nwvl/vers/UpAC; the DBC nwvl={lsop,...} envelope does not exist here. Only members whose tmc. header matches the version+count layout (12 of 107) can be walked as a record stream; the other 95 use a different header layout and are covered instead by the unconditional b'posl' byte scan, which covers all 107 decompressed members with 0 hits.

```json
{
  "scope": "4. reports/save_decode/samples -- save-game .fm containers",
  "method": "parse_save() for the fmf. directory, then every .cmt member decompressed with the save reader's own Zstandard frame path and parsed as a tmc. typed record stream to EOF",
  "saves": 8,
  "cmt_members": 12,
  "cmt_records": 140986,
  "cmt_members_seen": 107,
  "cmt_parse_failures": 95,
  "cmt_posl_byte_hits": 0,
  "opcode_totals": {
    "ADDR": 3264,
    "COPY": 0,
    "DELE": 32
  },
  "lsop_totals": {},
  "target_record_count": 0,
  "note": "tmc. rows carry dtty/duni/prty/nwvl/vers/UpAC; the DBC nwvl={lsop,...} envelope does not exist here. Only members whose tmc. header matches the version+count layout (12 of 107) can be walked as a record stream; the other 95 use a different header layout and are covered instead by the unconditional b'posl' byte scan, which covers all 107 decompressed members with 0 hits."
}
```

## 5. reports/editor_presets -- 1,220 JSON member dumps + 5 .txt trees + preset_field_map.json

**方法**：json.load each preset member dump and walk every node, testing for a field code of 'lsop' (stored 'posl'); trees/*.txt are byte-scanned; preset_field_map.json (named in the task book, one level up) is walked structurally for lsop keys/values

> comps.dbc preset members are competition *definitions*, not change rows: they carry no db_changes envelope and therefore no lsop field at all. Directory holds 1,220 *.json plus a trees/ subfolder of 5 *.txt renderings; the 1,221 figure in the task book counts the subfolder itself as one entry.

```json
{
  "scope": "5. reports/editor_presets -- 1,220 JSON member dumps + 5 .txt trees + preset_field_map.json",
  "method": "json.load each preset member dump and walk every node, testing for a field code of 'lsop' (stored 'posl'); trees/*.txt are byte-scanned; preset_field_map.json (named in the task book, one level up) is walked structurally for lsop keys/values",
  "member_files": 1220,
  "nodes_scanned": 675345,
  "text_tree_files": 5,
  "text_tree_posl_byte_hits": 0,
  "sidecar_file": "preset_field_map.json",
  "sidecar_lsop_node_count": 0,
  "files_with_lsop_field": 0,
  "lsop_totals": {},
  "target_record_count": 0,
  "sidecar": {
    "file": "preset_field_map.json",
    "bytes": 1176589,
    "parsed": true,
    "posl_byte_hits": 0,
    "lsop_nodes": [],
    "lsop_node_count": 0
  },
  "note": "comps.dbc preset members are competition *definitions*, not change rows: they carry no db_changes envelope and therefore no lsop field at all. Directory holds 1,220 *.json plus a trees/ subfolder of 5 *.txt renderings; the 1,221 figure in the task book counts the subfolder itself as one entry.",
  "text_trees": [
    {
      "file": "trees/comp_eng_fa_cup_1436.txt",
      "bytes": 69256,
      "posl_byte_hits": 0
    },
    {
      "file": "trees/comp_eng_prem_1435.txt",
      "bytes": 59118,
      "posl_byte_hits": 0
    },
    {
      "file": "trees/comp_eur_champions_cup_2024_1442.txt",
      "bytes": 175969,
      "posl_byte_hits": 0
    },
    {
      "file": "trees/fixtures_0.txt",
      "bytes": 138,
      "posl_byte_hits": 0
    },
    {
      "file": "trees/nation_rsa_comps_1440.txt",
      "bytes": 8314,
      "posl_byte_hits": 0
    }
  ]
}
```

## 6. reports/strongai_save -- decode artifacts, extracted members, and save samples

**方法**：every text-like artifact read once and byte-scanned for the stored field code b'posl' (little-endian 'lsop'); every .fm save decompressed member by member and each .cmt member byte-scanned, because a raw scan of a compressed container proves nothing

```json
{
  "scope": "6. reports/strongai_save -- decode artifacts, extracted members, and save samples",
  "method": "every text-like artifact read once and byte-scanned for the stored field code b'posl' (little-endian 'lsop'); every .fm save decompressed member by member and each .cmt member byte-scanned, because a raw scan of a compressed container proves nothing",
  "files_scanned": 111,
  "files_with_posl": 1,
  "save_files": 8,
  "save_cmt_members_decompressed": 100,
  "save_cmt_posl_byte_hits": 0,
  "lsop_totals": {},
  "target_record_count": 0,
  "posl_hits": [
    {
      "file": "references\\schema\\codec_tables.json",
      "posl_byte_hits": 2
    }
  ],
  "saves": [
    {
      "file": "inputs\\samples\\1 1- 失​业中 (v02).fm",
      "size": 51056821,
      "members": 1122,
      "decompressed": 13,
      "posl_byte_hits": 0
    },
    {
      "file": "inputs\\samples\\1 1- 失​业中 (v03).fm",
      "size": 45086193,
      "members": 1120,
      "decompressed": 11,
      "posl_byte_hits": 0
    },
    {
      "file": "inputs\\samples\\1 1- 失​业中.fm",
      "size": 53582218,
      "members": 1126,
      "decompressed": 16,
      "posl_byte_hits": 0
    },
    {
      "file": "inputs\\samples\\1 1-大连人.fm",
      "size": 25277174,
      "members": 1092,
      "decompressed": 10,
      "posl_byte_hits": 0
    },
    {
      "file": "reports\\save_decode\\samples\\1 1- 失​业中 (v02).fm",
      "size": 51056821,
      "members": 1122,
      "decompressed": 13,
      "posl_byte_hits": 0
    },
    {
      "file": "reports\\save_decode\\samples\\1 1- 失​业中 (v03).fm",
      "size": 45086193,
      "members": 1120,
      "decompressed": 11,
      "posl_byte_hits": 0
    },
    {
      "file": "reports\\save_decode\\samples\\1 1- 失​业中.fm",
      "size": 53582218,
      "members": 1126,
      "decompressed": 16,
      "posl_byte_hits": 0
    },
    {
      "file": "reports\\save_decode\\samples\\1 1-大连人.fm",
      "size": 25277174,
      "members": 1092,
      "decompressed": 10,
      "posl_byte_hits": 0
    }
  ]
}
```
