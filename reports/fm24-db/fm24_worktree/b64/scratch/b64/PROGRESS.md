# b64 进度

- 开始时间（shell）：2026-11-17T18:12:16+0800
- 当前子任务：接手并修复 schema→DAT 对齐引擎。
- 已完成：确认当前分支为 `work/b64-schema-layout`，`git status --short --branch` 显示工作树干净；创建本进度记录。
- 18:14:15+0800 检查点：已读项目入口/状态/布局/索引/脚本目录和协调基线文档；只读检查 b59 引擎、b58 边界及 t56 oracle。已将 b59 脚本复制为本树新文件 `scripts/b64_schema_layout.py`，未触碰 b59。
- 已定位实现缺陷：detector 未先锁锚点；对所有宽度采用 4B FK 扫描；schema 顺序分配无锚字段；恒定窗口可被 detector 认领；锚点 grading 不含 identity slots。
- 18:23:03+0800 检查点：引擎已改为锚点先锁区间、恒定窗口排除、引用宽度按目标行数选 1B/4B、无 schema 顺序回填；补足 identity 锚点 grading 与 13B 零业务表校验。新增合成回归覆盖锁区、常量列、251 行 1B FK 和无顺序回填。
- 已运行 `py -V:3.12 -I scripts/b64_schema_layout.py --selftest`，真实 rc=0，83/83 PASS；初次 rc=1 的负证据保留在 `selftest_initial.log`，发现并修正 t56 13B identity-only 判定及 t21 +1 弱 enum 误认。
- 18:32:25+0800 检查点：`--limit 128 --table 21` 流式小样本 rc=0；128/48,413 行、25 业务字节、16 claimed/9 unknown、row law PASS。用 Windows `GetProcessMemoryInfo` 测得该样本进程 Peak Working Set=96,456,704 B（91.99 MiB）。
- 最终自测 `py -V:3.12 -I scripts/b64_schema_layout.py --selftest` rc=0，86/86 PASS；正式全量 JSON 生成 rc=0（12 个绑定记录，锚点集复现 0/2/5/6/21/23/25/56，无 anchor failure）。附加 JSON 硬校验 19/19 PASS；显式 `--source-root` rc=0；越界 `--out` 拒绝 rc=2 且目标文件不存在；`--limit 0` 拒绝 rc=2；`git diff --check` rc=0。
- 18:35:33+0800 最终检查：HANDOFF、模型 JSON、运行日志与验证记录均已落盘；b59 越界测试目标不存在；`git diff --check` rc=0；仅本任务脚本及报告目录未跟踪，未提交/推送。
- 最终交付/验收详见 `reports/b64_schema_layout/HANDOFF.md`；真实阻塞：无。
