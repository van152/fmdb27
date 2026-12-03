DONE type=w3_10_patch_tool
status=complete
selftest=passed
exit_code=0

engine_reuse:
  lang_db=scripts/w1_05_lang_db.py
  table=scripts/w3_01_table_roundtrip.py + scripts/w2_01_fm27_reader.py
  history=scripts/w1_04_history_db.py
  summary=scripts/w3_03_summary_l3.py

safety:
  z_game_root=<BYOG_PATH>
  forbidden_write_blocked=true
  forbidden_test_rc=2
  l4=0
  editor_exe_launched=false
  input_dat_readonly=true

selftest_targets:
  - target=lang_db
    archive=lang_db.dat
    lang_id=1000002
    table_id=3
    dbid=680
    slot=0
    before=曼联足球俱乐部
    after=曼彻斯特联足球俱乐部（补丁演示）
    verified=true
    readback_diff_zero=true
    untouched_members_byte_identical=true
  - target=summary
    section=nations
    uid=5
    field=field_at_148
    before=501
    after=999
    verified=true
    roundtrip_exact=true
    only_target_field_changed=true
  - target=table
    side=server
    table_id=3
    uid=680
    path=6
    field_key=(6,)
    before=Manchester United
    after=Manchester United (Patched)
    verified=true
    readback_roundtrip_exact=true
    untouched_members_byte_identical=true
  - target=history
    family=pl_hist
    person_uid=28049320
    row_index=0
    field=goals
    before=0
    after=99
    offset=78944580
    field_offset=6
    verified=true
    readback_single_byte=true
    size_unchanged=true

patched_files:
  - file=lang_db.dat
    original_sha256=16433fc61fb192d3c05d73cdeec70fe79af026e2825815835fc6ff88ed3a53ea
    patched_sha256=5e9b621c1cbc0112c16ede62dcb82b2bcdad2d9083aacd05812849e7f9d2c113
    byte_delta=-6
  - file=summary.dat
    original_sha256=b58640737e781146e8f104acb6472522b66a2310838ce38aaa13b5b7c2d6a841
    patched_sha256=3ac34d4001312fdd028dcf58fb2827865500f84f1663d40dbd47dfa90511acef
    byte_delta=0
  - file=server_db.dat
    original_sha256=6704314a35f5fa578080d55302cffc3ee8e656c390430984a89e30aa97b736a0
    patched_sha256=081929f2fb24d2754e14038aef2c3b031c434251c68a886a8619c465d937c09f
    byte_delta=125
  - file=pl_hist_dt.dat
    original_sha256=003ae4278075bd38cd416a38c02ad729025b5cf6bdcead9cabee94373bd0e945
    patched_sha256=fc58ea88520dd1e78f40fa40077c4b4788affb335400dccd9d6ba19ee4cef724
    byte_delta=10947969

all_verified=true
deliverables=scripts/w3_10_patch_tool.py; docs/examples/sample_patch.json; scratch/w3_10_patch_tool/out/REPORT.md; scratch/w3_10_patch_tool/out/DONE.md; scratch/w3_10_patch_tool/out/selftest_patched/patch_manifest.json
