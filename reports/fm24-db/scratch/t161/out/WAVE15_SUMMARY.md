# Wave 15（t146–t160）总成果汇总

生成脚本：`scripts/t161_wave15_summary.py`  |  输出目录：`scratch/t161/out`

## 汇总
- 任务总数：15（t146–t160）
- complete：13  | negative：1  | partial：1  | in_progress：0
- 整体状态：partial

## 逐任务明细
| 任务 | 状态 | 关键指标 | 产物 |
|---|---|---|---|
| t146 | complete | rows=49 | club_gaps_v5.json; DONE.md; arms.txt; arms2.txt; disasm_140e5dc10.txt; disasm_1411d3c00.txt; writer_140e5d450.txt; writer_extra_140e5edd0.txt; writer_extra_140e5f3d0.txt; REPORT.md |
| t147 | complete | rows=None | DONE.md; nation_gaps_v5.json; REPORT.md |
| t148 | partial | rows=None | _t25_server.bin; comp_collections_semantic.json; comp_gaps_v5.json; DONE.md; REPORT.md |
| t149 | negative | status=negative, legs=5, closure_nodes=201, xml_fields=['date', 'day_of_week', 'time', 'stadium_rules', 'text', 'highest_division_level', 'lowest_division_level'] | edfx_verdict.json |
| t150 | complete | remaining=62, decoded=42, absent=20 | DONE.md; remaining_tables_semantics.json; REPORT.md |
| t151 | complete | rows=658011, sha256_match=True, diff_bytes=0 | DONE.md; people_db_modified.dat; people_roundtrip_report.json; REPORT.md |
| t152 | complete | tables=27, total_rows=1953268, db_size_bytes=157585408 | DONE.md; fm24_warehouse_v2.sqlite; REPORT.md; warehouse_v2_benchmark.json; warehouse_v2_build_summary.json |
| t153 | complete | members=16, closed=16, payload_bytes=70476675, rows=2027756 | DONE.md; REPORT.md; special_members_catalog.json |
| t154 | complete | lang_members=704, lang_records=4296578 | cross_archive_audit.json; DONE.md; REPORT.md |
| t155 | complete | block_lossless=None, surgery_verified=True | DONE.md; history_roundtrip_report.json; REPORT.md; non_pl_hist_dt.dat; non_pl_hist_id.dat; non_pl_hist_index.dat; pl_hist_dt.dat; pl_hist_id.dat; pl_hist_index.dat; non_pl_hist_dt.dat; non_pl_hist_id.dat; non_pl_hist_index.dat; pl_hist_dt.dat; pl_hist_id.dat; pl_hist_index.dat |
| t156 | complete | rows=None | DONE.md; highfreq_tables_l3.json; REPORT.md |
| t157 | complete | checks_passed=12, checks_total=12, overall_pass=True | DONE.md; REPORT.md; sdk_selftest_report.json; DONE.md; patched_client_db.dat; patched_dual_verify.json; patched_kane_record.bin; patched_server_db.dat; REPORT.md; client_db.dat; server_db.dat; non_pl_hist_dt.dat; non_pl_hist_id.dat; non_pl_hist_index.dat; pl_hist_dt.dat; pl_hist_id.dat; pl_hist_index.dat |
| t158 | complete | L4=0, files=5, anchors=5 | DONE.md; roundtrip_79_report.json; L4_CHECKLIST.md; l4_prep_manifest.json; client_db.dat; DONE.md; patched_client_db.dat; patched_dual_verify.json; patched_kane_record.bin; patched_server_db.dat; REPORT.md; client_db.dat; server_db.dat; non_pl_hist_dt.dat; non_pl_hist_id.dat; non_pl_hist_index.dat; pl_hist_dt.dat; pl_hist_id.dat; pl_hist_index.dat; non_pl_hist_dt.dat; non_pl_hist_id.dat; non_pl_hist_index.dat; pl_hist_dt.dat; pl_hist_id.dat; pl_hist_index.dat; non_pl_hist_dt.dat; non_pl_hist_id.dat; non_pl_hist_index.dat; pl_hist_dt.dat; pl_hist_id.dat; pl_hist_index.dat; pl_hist_dt.dat; pl_hist_id.dat; pl_hist_index.dat; server_db.dat; REPORT.md |
| t159 | complete | wave15_total=9, wave15_passed=9, all_passed=True | DONE.md; REPORT.md; wave15_regression_matrix.json |
| t160 | complete | rows=None | DONE.md; lang_db_2400_patched.dat; lang_roundtrip_report.json; lang_update_db_patched.dat; REPORT.md |

## 台账候选
- 候选条目数：14（已输出 ledger_candidates_wave15.json，未写入 scratch/t01/LEDGER.json）

## 约束与边界
- 未写入 scratch/t01/LEDGER.json（仅输出候选）。
- 所有路径经 fm24_config 派生，未硬编码绝对路径。
- L4=0：t158 为真机预备态，未在 FM24 真机加载。
