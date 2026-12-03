---
task: w4_01_fmf
status: partial
prompt_gate_passed: false
l4: 0
selftest_exit_codes:
  w4_01_fmf_codec: 0
  w4_01_league_builder: 0
  w4_01_fm24_migrator: 0
demo_build_exit_code: 0
official_samples:
  total: 26
  structured_archive_byte_exact: 4
  dbc_v5_wrapper_byte_exact: 1
  dbc_v6_opaque_byte_preserved: 21
  total_raw_bytes_equal: 26
  editor_db_changes_semantic_closed: 0
  editor_db_changes_expected: 22
sicomps:
  members: 1340
  members_diagnostic_xml_json_byte_exact: 1340
  rule_streams: 1272
  fixture_blocks: 68
  fixture_rows: 16724
  uefa_champions_cup_comp_value: 1301394
  uefa_champions_cup_stage_items: 4
artifacts:
  - fm27_rules_schema_catalog.json
  - sicomps_dbc_inventory.json
  - codec_evidence.json
  - REPORT.md
held:
  - cbd_v5_inner
  - cbd_v6_payload
  - xml_dot_wire_dialect
  - editor_data_fmf_writer
  - unrestricted_league_compilation_and_migration
---

三个自测退出 `0`。不将 held 档案原样保存算作语义验收。
