# 脚本与模块目录

由 `repository_inventory.py` 根据当前源码 AST 自动生成，不导入或执行研究模块。

当前 **114 个顶层 Python 文件**（包含公共模块、一次性探针及依赖 IDA 的脚本，不是相同数量的可直接使用命令）。分组按名称维护，仅用于导航。

- 主入口：[`fmedit.py`](fmedit.py)。XML 读取、静态校验、diff 与格式研究分别看待。
- **FMF 写入/复制链仍是研究能力，不作为当前可靠交付**；参见 [当前状态](../docs/STATUS.md)。
- 常规脚本固定 `py -V:3.12 -I scripts/<name>.py --help`；IDA 驱动脚本须先读源码和证据文档，不要批量试运行，它们有额外环境要求及 IDB 写入风险。
- 下表依赖仅列源码中可见的本地 import，不包含动态加载、游戏资源、第三方库或文件路径依赖。
- 保留平铺路径以兼容现有导入；新临时输出写 `scratch/<任务>/`。

更新：`py -V:3.12 -I scripts/repository_inventory.py`；只检查：`py -V:3.12 -I scripts/repository_inventory.py --check`。

## 入口、回归与仓库维护（4）

| 文件 | 源码说明 | 本地依赖 |
|---|---|---|
| [`check_thirdparty_absence.py`](check_thirdparty_absence.py) | Third-party (FMRTE) decompilation contamination check for the open-source repo. | — |
| [`fmedit.py`](fmedit.py) | fmedit - unified FM24 editor-data CLI (总装 ⑩). | `editor_data_common`, `editor_diff`, `editor_gen`, `editor_preset_to_spec`, `editor_validate`, `modding_decode_dbc`, `modding_editor_fmf_crypto`, `modding_editor_fmf_write`, `modding_editor_xml`, `modding_encode_dbc`, `modding_read_dbdat` |
| [`repository_inventory.py`](repository_inventory.py) | Generate or check the scripts catalogue without importing research modules. | — |
| [`run_regression.py`](run_regression.py) | FM24 modding workspace one-click regression suite (ji-23). | — |

## XML、字段字典与规则工具（21）

| 文件 | 源码说明 | 本地依赖 |
|---|---|---|
| [`batch_corner_stands.py`](batch_corner_stands.py) | Generate verified FM24 Ssds corner-stand DBC updates from stadium DBIDs. | `modding_decode_dbc`, `modding_editor_fmf_crypto`, `modding_encode_dbc`, `modding_read_dbdat` |
| [`editor_change_checks.py`](editor_change_checks.py) | db_changes envelope audit for FM24 editor-data XML (validator v3 core). | — |
| [`editor_data_analysis.py`](editor_data_analysis.py) | Static FM24 editor-data/schema comparison. Run with: python -I scripts/editor_data_analysis.py | — |
| [`editor_data_common.py`](editor_data_common.py) | Shared helpers for FM24 editor-data XML tools (stdlib only). | — |
| [`editor_db_tests.py`](editor_db_tests.py) | Static mirror of the FM24 editor database-test schemas. | `editor_change_checks`, `editor_data_common` |
| [`editor_dep_checks.py`](editor_dep_checks.py) | Validator v4 rule layers: schema dependencies, schema value bounds and | `editor_change_checks`, `editor_data_common` |
| [`editor_diff.py`](editor_diff.py) | Semantic diff for two FM24 editor-data XML files. | `editor_data_common` |
| [`editor_gen.py`](editor_gen.py) | Generate or patch FM24 editor-data XML from a compact JSON specification. | `editor_data_common` |
| [`editor_id_provider.py`](editor_id_provider.py) | Evidence-based FM24 DBID/duni/rdui candidate provider. | `modding_db_names`, `modding_read_dbdat`, `modding_varlen_rows` |
| [`editor_lsop_census.py`](editor_lsop_census.py) | Census DBC lsop and record-operation opcodes across the task corpus. | `modding_decode_dbc` |
| [`editor_lsop_regression.py`](editor_lsop_regression.py) | Bidirectional good-corpus and malformed-shape regression for editor_preflight. | `editor_preflight`, `modding_decode_dbc` |
| [`editor_preflight.py`](editor_preflight.py) | Static editor.exe preflight for decoded DBC db_changes archives. | — |
| [`editor_preset_to_spec.py`](editor_preset_to_spec.py) | Convert an FM24 comps.dbc preset semantics JSON into an editor_gen spec. | — |
| [`editor_property_map.py`](editor_property_map.py) | Build the FM24 editor-data property-code -> schema-field map (property_map.json). | `editor_data_common` |
| [`editor_v4_regression.py`](editor_v4_regression.py) | Validator v4 regression runner. | `batch_corner_stands`, `editor_data_common`, `editor_validate` |
| [`editor_validate.py`](editor_validate.py) | Validate FM24 editor-data XML against the extracted editor schema. | `editor_change_checks`, `editor_data_common`, `editor_db_tests`, `editor_dep_checks` |
| [`modding_editor_schema.py`](modding_editor_schema.py) | Extract the complete FM24 Comp Editor field schema from the extracted | — |
| [`modding_editor_schema_doc.py`](modding_editor_schema_doc.py) | Generate a browsable all-fields document from reports/editor_schema/master.json. | — |
| [`modding_editor_xml.py`](modding_editor_xml.py) | Full-field parser for FM24 editor-data XML files (the format the pre-game | — |
| [`modding_rule_templates.py`](modding_rule_templates.py) | Parse FM24 official basic competition examples into a schema-aligned template library. | — |
| [`render_editor_data_report.py`](render_editor_data_report.py) | Render the human report from coverage.json and enum_usage.json. Run with python -I. | — |

## FMF、DBC 与预设格式研究（18）

| 文件 | 源码说明 | 本地依赖 |
|---|---|---|
| [`analyze_editor_dbc.py`](analyze_editor_dbc.py) | Probe DBC framing and compressed payloads from decrypted editor archives. | — |
| [`merge_audit.py`](merge_audit.py) | Independent adversarial audit of the b18 decoded-DBC overlay candidate. | — |
| [`merge_state.py`](merge_state.py) | Deterministic candidate overlay for decoded FM24 editor-data DBCs. | — |
| [`modding_census_containers.py`](modding_census_containers.py) | Read-only FM24 installed-data and save-member container census. | `modding_decode_dbc`, `modding_editor_fmf_crypto`, `modding_read_fmf`, `modding_read_save` |
| [`modding_census_selftest.py`](modding_census_selftest.py) | Read-only official DBC round-trip and editor Zstandard frame census. | `modding_decode_dbc`, `modding_editor_fmf_crypto` |
| [`modding_decode_dbc.py`](modding_decode_dbc.py) | Decode FM24 editor DBC payload records for static research. | — |
| [`modding_decode_presets.py`](modding_decode_presets.py) | Decode FM24 comps.dbc preset members (DBC v4 member-level field streams). | — |
| [`modding_editor_fmf.py`](modding_editor_fmf.py) | Compatibility entry point for the verified editor-data AFE decryptor. | `modding_editor_fmf_crypto` |
| [`modding_editor_fmf_aom_smoke.py`](modding_editor_fmf_aom_smoke.py) | Rebuild and self-verify the minimal XML -> DBC -> generated AOM -> FMF smoke case. | `modding_editor_fmf_write` |
| [`modding_editor_fmf_crypto.py`](modding_editor_fmf_crypto.py) | Inspect/extract FM24 editor-data AFE and installed resource-FMF archives. | `modding_read_fmf` |
| [`modding_editor_fmf_write.py`](modding_editor_fmf_write.py) | Write and self-verify FM24 editor-data afe. archives. | `modding_editor_fmf_crypto`, `modding_read_fmf` |
| [`modding_editor_presets.py`](modding_editor_presets.py) | Read-only extractor/analyser for FM24 data/sicomps/comps.dbc. | — |
| [`modding_encode_dbc.py`](modding_encode_dbc.py) | Encode decoded FM24 chcd records back to cbd. DBC containers. | `modding_decode_dbc` |
| [`modding_merge_semantics.py`](modding_merge_semantics.py) | Compare DBC db_changes across FMF archives without claiming an engine load order. | — |
| [`modding_preset_fieldmap.py`](modding_preset_fieldmap.py) | Incrementally map FM24 competition-preset fields using the decoded corpus. | — |
| [`modding_probe_fmf.py`](modding_probe_fmf.py) | Inspect individual Zstandard frames, not an FMF directory-format implementation. | — |
| [`modding_read_fmf.py`](modding_read_fmf.py) | Read-only FM24 resource-FMF reader for this installation's Zstd variant. | — |
| [`xml2dbc.py`](xml2dbc.py) | Build a new FM24 editor DBC/FM F archive directly from editor-data XML. | `modding_decode_dbc`, `modding_editor_fmf_crypto`, `modding_encode_dbc` |

## 数据库、语言与关联字段（13）

| 文件 | 源码说明 | 本地依赖 |
|---|---|---|
| [`lang_layer_probe.py`](lang_layer_probe.py) | Re-run probe for the lang_update_db.dat language-update layer. | `lang_update_layer`, `modding_read_dbdat` |
| [`lang_update_layer.py`](lang_update_layer.py) | Decode layer for FM24 lang_update_db.dat (read-only). | `modding_read_dbdat` |
| [`modding_club_stadium.py`](modding_club_stadium.py) | Resolve a club's stadium through the raw table_3/table_24/table_21 records. | `modding_read_dbdat`, `modding_varlen_rows` |
| [`modding_db_names.py`](modding_db_names.py) | Read-only FM24 DBID-to-name lookup over the language-resource layers. | `lang_update_layer`, `modding_ltf`, `modding_read_dbdat` |
| [`modding_edt.py`](modding_edt.py) | Parser / emitter / round-trip tool for the FM24 ''.edt''/''.ddt'' plaintext | — |
| [`modding_hist_dt.py`](modding_hist_dt.py) | Read-only decoder for the FM24 player/non-player history library (tadc family). | — |
| [`modding_ltf.py`](modding_ltf.py) | FM24 .ltf language text file layer: reader, stats, enum-name coverage, | — |
| [`modding_people_attrs.py`](modding_people_attrs.py) | Read-only FM24 people_db position/attribute probe. | `modding_people_fields` |
| [`modding_people_fields.py`](modding_people_fields.py) | Decode FM24 person business fields from people_db.dat / basic_people_db.dat. | `modding_hist_dt`, `modding_varlen_rows` |
| [`modding_read_dbdat.py`](modding_read_dbdat.py) | Read-only exploratory reader for FM24 database .dat containers. | — |
| [`modding_read_summary.py`](modding_read_summary.py) | Read-only structural reader for FM24 database summary.dat. | — |
| [`modding_translation_index.py`](modding_translation_index.py) | Build an editor-focused translation_id index from local FM24 static data. | — |
| [`modding_varlen_rows.py`](modding_varlen_rows.py) | Read-only experiments for FM24 variable-length database tables. | `modding_read_dbdat` |

## 存档研究（7）

| 文件 | 源码说明 | 本地依赖 |
|---|---|---|
| [`analyze_extra_tables.py`](analyze_extra_tables.py) | Layout verdicts for every table_extra_N / name_table_extra_N payload (b37). | `modding_decode_dbc`, `modding_read_dbdat`, `modding_read_save` |
| [`cmt_replay_probe.py`](cmt_replay_probe.py) | b37: replay-risk probe for the ''.cmt'' save members (person_db_changes and friends). | `modding_decode_dbc`, `modding_read_save` |
| [`extra_tables_verdict.py`](extra_tables_verdict.py) | b37: layout-model verdicts for every ''table_extra_N.dat'' in the installed DBs. | `modding_read_dbdat` |
| [`game_info_census.py`](game_info_census.py) | b37: per-offset census of the opaque ''game_info.dat'' region (bytes 25..257). | `modding_read_save` |
| [`member_prefix_census.py`](member_prefix_census.py) | Member typed-header census for FM24 '.fm' saves (b37, read-only). | `modding_read_save` |
| [`modding_read_save.py`](modding_read_save.py) | Read and extract unencrypted FM24 save-game fmf. containers. | `modding_read_fmf` |
| [`save_write.py`](save_write.py) | FM24 save write-back prototype (b37): container-level rebuild of a ''.fm'' save. | `modding_read_save` |

## 逆向、IDA 与阶段性探针（46）

| 文件 | 源码说明 | 本地依赖 |
|---|---|---|
| [`b38_crrp_probe.py`](b38_crrp_probe.py) | b38: close the crrp enum table from static evidence alone (no IDA, no game). | `b38_pe_common` |
| [`b38_exe_baseline.py`](b38_exe_baseline.py) | b38: editor.exe PE baseline dump (sections / imports / exports / relocs / resources / | `b38_pe_common` |
| [`b38_exe_map.py`](b38_exe_map.py) | Build a string/RTTI -> subsystem -> anchor-function map for input/editor.exe. | `b38_pe_common` |
| [`b38_ida_rebuild.py`](b38_ida_rebuild.py) | b38: rebuild an IDA database for editor.exe with IDA 9.4 idalib (worktree copy only). | — |
| [`b38_idb_census.py`](b38_idb_census.py) | b38: same-scale census of an *existing* IDA database (read-only, never saved). | — |
| [`b38_pe_common.py`](b38_pe_common.py) | Shared read-only PE helpers for the b38 editor.exe static campaign. | — |
| [`b42_validator_map.py`](b42_validator_map.py) | Generate b42's 59 x 9 validator mapping index (read-only inputs). | — |
| [`b43_crrp_unicorn.py`](b43_crrp_unicorn.py) | Isolated Unicorn replay of crrp's native range arithmetic in editor.exe. | — |
| [`b43_official_user_merge_probe.py`](b43_official_user_merge_probe.py) | Compare official Stadium improvements DBC keys with user archive keys. | — |
| [`b43_pe_callers.py`](b43_pe_callers.py) | Read-only census of direct x86-64 call sites in editor.exe unwind functions. | `b38_pe_common` |
| [`b46_tables_small.py`](b46_tables_small.py) | Read-only census of FM24 client_db small tables and auxiliary name pools. | `lang_update_layer`, `modding_read_dbdat` |
| [`b47_tables_big.py`](b47_tables_big.py) | Evidence-weighted probes for the large client_db/server_db tables in b47. | `modding_db_names`, `modding_read_dbdat`, `modding_varlen_rows` |
| [`b50_serverdb_census.py`](b50_serverdb_census.py) | Read-only census of FM24 server_db.dat table and auxiliary payloads. | — |
| [`b51_nonpl_hist_index.py`](b51_nonpl_hist_index.py) | Audit FM24 non-player history index/id/dt alignment (read-only). | — |
| [`b51_rare_hist.py`](b51_rare_hist.py) | Census and sample rare player-history row_type values (read-only). | — |
| [`b51_summary_fields.py`](b51_summary_fields.py) | Map observed summary.dat record fields and preserve unresolved semantics. | — |
| [`build_enum_extras.py`](build_enum_extras.py) | Build reports/editor_schema/enum_extras.json from extracted editor.exe data. | — |
| [`editor_b39_dump.py`](editor_b39_dump.py) | Dump linear disassembly of the function(s) that carry editor resource-root | `editor_pe_disasm` |
| [`editor_pe_disasm.py`](editor_pe_disasm.py) | IDB-free disassembly / pointer inspection for editor.exe or fm.exe. | — |
| [`editor_resource_roots.py`](editor_resource_roots.py) | Read-only inventory of the special-folder resource roots declared by | — |
| [`editor_root_archive_map.py`](editor_root_archive_map.py) | Map every 'special folders.xml' root to the on-disk location that actually | — |
| [`editor_rule_scan.py`](editor_rule_scan.py) | editor.exe hidden test-rule scanner (validator v4 evidence collection). | — |
| [`exe_enum_probe.py`](exe_enum_probe.py) | Scan editor.exe for references into the enum-table blob (read-only analysis). | — |
| [`focus_disasm.py`](focus_disasm.py) | PE unwind-table lookup used by ida_focus.py in this workspace. | — |
| [`ida_decompile_functions.py`](ida_decompile_functions.py) | Decompile selected functions and list direct call targets from the editor IDB. | — |
| [`ida_decompile_targets.py`](ida_decompile_targets.py) | Create transient function boundaries and decompile targets in a workspace IDB. | — |
| [`ida_decompile_vtables.py`](ida_decompile_vtables.py) | Resolve virtual-method stubs in selected editor.exe vtables and decompile them. | — |
| [`ida_editor_afe_scan.py`](ida_editor_afe_scan.py) | Disassemble/decompile editor.exe code containing afe./fmf. magic constants. | — |
| [`ida_editor_enum.py`](ida_editor_enum.py) | Build focused IDA database for editor.exe and analyse enum-table lookup code. | — |
| [`ida_editor_rules.py`](ida_editor_rules.py) | Decompile editor.exe functions that reference hidden test-rule strings. | — |
| [`ida_focus.py`](ida_focus.py) | Build a focused IDA database, never launch the game or apply patches. | `focus_disasm` |
| [`ida_load_chain.py`](ida_load_chain.py) | Read-only IDA static analysis for the FM24 save/member load chain (b37). | `focus_disasm` |
| [`ida_load_editor_reloc.py`](ida_load_editor_reloc.py) | Map editor.exe's discardable-but-referenced .reloc code into its IDB. | — |
| [`ida_lsop_trace.py`](ida_lsop_trace.py) | Read-only IDA trace for db_change opcode/lsop dispatch in editor.exe. | — |
| [`ida_people_decompile.py`](ida_people_decompile.py) | Read-only IDA helper: force-define + decompile VAs that IDA has no function for. | — |
| [`ida_save_chain.py`](ida_save_chain.py) | Read-only IDA queries for the FM24 save-loading chain (b37). | `focus_disasm` |
| [`ida_save_probe.py`](ida_save_probe.py) | Read-only static triage of FM24's existing IDA database for save loading. | — |
| [`ida_vtable_inspect.py`](ida_vtable_inspect.py) | Dump selected vtables and direct data/code references from editor.i64. | — |
| [`merge_enum_extras.py`](merge_enum_extras.py) | Merge exe-recovered enum tables (reports/editor_schema/enum_extras.json) | — |
| [`pcrel_refs.py`](pcrel_refs.py) | Scan relative displacements, then validate instruction boundaries with unwind records. | `focus_disasm` |
| [`pe_call_graph.py`](pe_call_graph.py) | Direct-call reachability over a PE, independent of any IDA database state. | — |
| [`pe_xref_scan.py`](pe_xref_scan.py) | IDB-independent xref scan for a PE (FM24 fm.exe / editor.exe). | — |
| [`probe_editor_payload_cipher.py`](probe_editor_payload_cipher.py) | Probe stream-like AES modes using the 32-byte per-member envelope as key/IV. | — |
| [`scan_afe_code_refs.py`](scan_afe_code_refs.py) | Find x64 RIP-relative code references to afe./fmf. literals in PE images. | — |
| [`scan_editor_vtables.py`](scan_editor_vtables.py) | Inspect vtables in editor.exe raw bytes, including unloaded data sections. | — |
| [`static_scan.py`](static_scan.py) | Read-only FM24 PE triage. All output stays under the analysis workspace. | — |

## 资源提取与其他研究辅助（5）

| 文件 | 源码说明 | 本地依赖 |
|---|---|---|
| [`modding_decode_jsb.py`](modding_decode_jsb.py) | Decode observed FM24 binary-JSON values for static research, not game code. | — |
| [`modding_extract_editor.py`](modding_extract_editor.py) | Extract the editor-facing resource packs (comp editor.fmf, resources.fmf) | `modding_read_fmf` |
| [`modding_extract_xml_packs.py`](modding_extract_xml_packs.py) | Extract only .xml (and .txt/.cfg) members from the editor's remaining | `modding_read_fmf` |
| [`modding_inventory.py`](modding_inventory.py) | Read-only inventory of FM24 mod surfaces; writes only workspace reports. | — |
| [`pi_compact_sessions.py`](pi_compact_sessions.py) | 批量压缩已完成的 pi agent 会话（pi --mode rpc, type=compact）。 | — |
