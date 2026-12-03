请接力完成 EXT-5 任务（`prompts/EXT5_SERVER_EXTRA_CLOSURE_TASKBOOK.md`），并严格遵守 `AGENTS.md` 所有硬约束（外部目录只读、严禁启动 `editor.exe`/`fm.exe`、如用 IDA 仅限打开 `scratch/ext5_server_extra/fm27_editor_work.i64`、严禁任何 opaque blob 填充或跳过字节）。

## 当前精确断点（已实测确认）
`scripts/ext5_server_extra_l3.py` 已有 `validate()`，当前实测状态：
- `server/simple_vars` (66,669 B): **已闭合** (`diff=0`, SHA-256 一致, 0.013s)
- `client/table_extra_9` (229,037 B, 502 rows): **已闭合** (`diff=0`, 0.047s)
- `server/table_extra_9` (267,948 B, 502 rows): **已闭合** (`diff=0`, 0.064s)
- `client/table_extra_3` (17,205,714 B, 100,432 rows): **已闭合** (`diff=0`, 4.788s)
- `server/table_extra_3` (43,356,551 B, 100,432 rows): 目前闭合到第 586 行，在 row 586 / offset 634919 处报 `poly tag 55 unimplemented`；且脚本末尾缺少 `main()` CLI（`--help` / `--build` / `--selftest`）。

## 已有本地资产（直接复用）
- `scratch/ext5_server_extra/ida/` 已有 233 份 Hex-Rays `.c` 反编译文件（含 `141023a80.c` 等），以及 `scratch/ext5_server_extra/poly_tag_map.json`、`poly_vtables.json`。
- `scripts/ext5_ida_batch.py`、`scripts/ext5_unicorn_trace.py` 可直接用于补充反编译缺失 VA 或用 Unicorn 追踪行级字节消费。
- `scratch/ext5_server_extra/fm27_editor_work.i64` 已存在，如需 `idalib` 直接使用该工作副本。

## 你需要完成的全部工作
1. 补全 `scripts/ext5_server_extra_l3.py` 中 `server/table_extra_3` 剩余所有未实现分支（从 tag 55 `SALARY_CAP_BANKING` 开始，依次排查并实现全部 100,432 行中实际出现的 poly tags / `v268` / `v269` / 子对象读取器，每条分支注释精确 `editor.exe` VA），直到 `server/table_extra_3` 全部 100,432 行 `diff=0`、SHA-256 精确一致（注意性能优化，尽量使用 `memoryview`/`struct.unpack_from` 控制全量编解码耗时）。
2. 为 `scripts/ext5_server_extra_l3.py` 补全符合 `AGENTS.md` 与任务书要求的 CLI：
   - `--help`
   - `--build`：执行全量编解码校验，提取并验证至少 10 家知名俱乐部 `Cyfn` 成立年（如 Arsenal 1886, Man Utd 1878, Liverpool 1892, Chelsea 1905, Barcelona 1899, Real Madrid 1902, Bayern 1900, Juventus 1897 等，从 `server_db` 俱乐部名称表对照俱乐部行关联出真实俱乐部名与 `Cyfn`），统计 `server/table_extra_9` 男足 251 vs 女足 251 扩展差异，并在 `scratch/ext5_server_extra/out/` 生成：
     - `ext5_closure_summary.json`
     - `club_founded_years_sample.json`
     - `REPORT.md`（中文完整逆向报告）
     - `DONE.md`
   - `--selftest`：除全量 roundtrip (`diff=0`, SHA-256 一致) 外，还必须包含 3 个目标服务端成员的 Stage 2 内存变长修改回读验证（修改变长字段后 encode -> decode 精确读回修改值），全部通过才返回退出码 `0`。
3. 跑通并验证：
   - `py -V:3.12 -B scripts/ext5_server_extra_l3.py --build`
   - `py -V:3.12 -B scripts/ext5_server_extra_l3.py --selftest`
   确保两命令均退出码 `0`。
