# W3-06 selftest 报告

- 任务: w3_06 FM27 数据库 CLI 工具箱
- 结果: passed
- 检查: 18/18 通过
- 退出码: 0
- L4: 0 (未启动游戏或编辑器)

## 逐项检查

| 检查 | 通过 | 详情 |
|---|---|---|
| status 退出码 | 是 | code=0 err= |
| status 输出非空 | 是 |  |
| club 680 退出码 | 是 | code=0 |
| club 680 曼联 | 是 |  |
| nation 765 退出码 | 是 | code=0 |
| nation 765 英格兰 | 是 |  |
| comp 11 退出码 | 是 | code=0 |
| comp 11 英超 | 是 |  |
| person 28049320 退出码 | 是 | code=0 |
| person CA/PA | 是 |  |
| top-players 退出码 | 是 | code=0 |
| top-players 5 行 | 是 |  |
| summary 退出码 | 是 | code=0 |
| summary 国家 | 是 |  |
| export-csv clubs 退出码 | 是 | code=0 err= |
| export-csv clubs 文件 | 是 |  |
| export-csv top_players 退出码 | 是 | code=0 |
| export-csv top_players 文件 | 是 |  |

## 被验证的子命令

- status: 13 个 .dat 档案清单 + 子系统状态
- club 680: 俱乐部详情（曼联，中英文译名、国家、城市、联赛、球场、club_links）
- nation 765: 国家 + 男女双 NTC 容器（英格兰）
- comp 11: 赛事详情（英超）
- person 28049320: 人物基础卡 + w1_04 历史履历（Harry Kane，27 条记录）
- top-players --limit 5: CA/PA 排序榜单
- summary: summary.dat 全库统计 Top 15
- export-csv clubs|top_players --out ... --limit 5: UTF-8-SIG CSV 导出

## 边界说明

- 人物姓名与 name_table_extra 的 UID 映射当前为 held（basic_people_db 不直接存储姓名）。
- person <姓名> 返回名汽匹配，不自动关联人物基础卡；建议使用 person <UID>。
- 仅向 scratch/w3_06_cli/ 写入；全部 .dat 输入严格只读。
