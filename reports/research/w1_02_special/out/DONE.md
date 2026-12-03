DONE type=w1_02

- 成员：30（server 特殊成员 + client 特殊成员 + 独立 summary.dat）
- 字节精确闭合：24/30
- 解码载荷合计：138,394,409 B
- 记录/行合计：4,615,386
- name_table_0/1/2 行数（server == client 字节恒等）：321,665 / 644,956 / 96,549
- common_name_links 行数：5,435（sentinel 281）
- club_links 行数：13,384
- simple_vars server：34B 前导 + 24,255 条记录，尾差 19 B；client 44B 无记录
- summary.dat：32 个 body + 32,765 B 尾块，容器层 diff == 0
- table_for_old_save_23：288×14B + 7B 尾； table_for_old_save_25：8084 变长行（唯一 DP 路径）+ 9B footer
- fantasy_draft_future_regens：40 行 + 31 B 尾块
- manager_player_preferences：18×22B 定长
- table_extra_24：100930×82B 定长，diff == 0
- table_extra_3 / table_extra_9：变长复杂表，未闭合余下字节如实报告

产出：`special_members_schema.json`、`REPORT.md`、`DONE.md`
