# T21B 完成

- 已现场确认 `0x0172F5E0` 的 player_id、club/national intensity、individual_focus 字段读取布局。
- DLL 课程名→ID 共 62 项；JSB 顶层课程 59 项。
- 名称匹配 58/62 DLL ID（93.55%）。
- JSB 分类内的已匹配课程 ID 顺序均升序。
- 按课程 ID 索引的浮点成长权重表：未定位。
- 教练质量/潜力/年龄乘算公式：未定位。
- 验收命令：`py -V:3.12 -B scripts/t21b_training_growth.py --selftest`。
- 脚本从 DLL/JSB 现场重推导结论，不依赖 `training_chain.json`。
- 留白：全 DLL / `.tls$` 的穷尽索引数组扫描与成长公式反向追踪。
