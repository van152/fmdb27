# T23H 完成笔记

## 定位结果
- 目标镜像：`<game-root>/Football Manager 27 v27.0.1/fm_Data/Plugins/x86_64/game_plugin.dll`，398,661,632 B（新构建，与主调度漂移一致）。
- 成长函数主候选：`0x01407A80`（在 `.data`/`.ecode` 可执行区，RUNTIME_FUNCTION 边界 `0x01407A80–0x0141149B`，约 7.8K 条指令）。
- 三张索引跳转表：`0x04DF59B4`、`0x04DF57B4`、`0x04DF5A74`（`movsxd + jmp reg` 分发），入表目标共 192 个；课程 ID 取自对象字节偏移 `0xB9`，课程对象表 stride 8。
- 识别 f32 常量 ≥3：50.0、0.25、0.5、0.3、0.2、200.0（CA 上限，[rip]=0x04DC4878）、100.0、1.0、2.21 等。

## 产物
- `scripts/t23h_growth_code.py`（`--build` / `--selftest`）
- `tracks/t23h_growth_code/out/growth_code.json`（候选清单、常量、证据、公式假设）
- `tracks/t23h_growth_code/out/REPORT.md`（带机器码/汇编的反汇编证据片段）
- `tracks/t23h_growth_code/out/deep_01407A80.txt|json`（主候选全量反汇编、跳转表、常量、比较直方图）
- `tracks/t23h_growth_code/out/selftest.json`（9 检查全绿）

## 结论状态
- 已证实：成长分发入口及其课程/属性跳转表、基础系数 0.25、CA 上限常量 200.0、年龄分支（16/22 等）。
- ⚠ 推测：精确乘数链与各课程权重表条目未经运行时验证，标注为静态推测，未编造完整公式。
