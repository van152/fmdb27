# W5-EXT5-RESUME — 收尾闭合 FM27 `server/table_extra_3`（CLUB 服务端扩展全量 L3）

> 执行模型：`deepseek-v4.1-flash-free@CH-G`（Wave 1 #2，并发 1/3）
> 目标工作区：`<fm27-db>`
> 严守 `AGENTS.md` 硬约束：外部目录只读、严禁启动 `editor.exe`/`fm.exe`、如用 IDA 仅限打开本任务专属副本 `scratch/ext5_server_extra/fm27_editor_work.i64`、严禁任何 opaque blob 跳过字节、Python 使用 `py -V:3.12 -B`。

---

## 1. 当前精确断点（已实测确认）

`scripts/ext5_server_extra_l3.py` 的 `validate()` 实测结果如下：
- `server/simple_vars` (66,669 B)：**已闭合**（`diff=0`, 0.011s）
- `client/table_extra_9` (229,037 B, 502 rows)：**已闭合**（`diff=0`, 0.045s）
- `server/table_extra_9` (267,948 B, 502 rows)：**已闭合**（`diff=0`, 0.053s）
- `client/table_extra_3` (17,205,714 B, 100,432 rows)：**已闭合**（`diff=0`, 4.116s）
- **`server/table_extra_3` (43,356,551 B, 100,432 rows)**：当前仅闭合 **586 / 100,432 行**，在 `row 586 / ordinal 586 / offset 1249812` 报错：
  `poly tag 255 unimplemented at offset 1249811`（剩余 42,106,739 B）；
- 脚本末尾目前缺少 `main()` CLI（`--help` / `--build` / `--selftest`）。

---

## 2. 已有本地资产（全部在 `scratch/ext5_server_extra/`，直接复用）

- `scratch/ext5_server_extra/ida/`：已有 233+ 份 Hex-Rays `.c` 反编译文件
- `scratch/ext5_server_extra/poly_tag_map.json`、`poly_vtables.json`、`poly_readers.json`
- `scratch/ext5_server_extra/fm27_editor_work.i64`（本任务独享 IDB 工作副本）
- `scripts/ext5_ida_batch.py`、`scripts/ext5_unicorn_trace.py`（可直接批量补反编译缺失 VA 或 Unicorn 追踪单行字节消费）
- `prompts/EXT5_SERVER_EXTRA_CLOSURE_TASKBOOK.md`（原任务书完整验收口径）

---

## 3. 本轮必完成事项

1. **补全 `scripts/ext5_server_extra_l3.py` 中 `server/table_extra_3` 剩余全部未实现分支**：
   - 先查清 `offset 1249811` 处 `poly tag 255`（注意核查是合法多态 tag=255 / 哨兵 `-1`，还是前序某 tag 的字节偏移差了几字节导致读错位！用 `ext5_unicorn_trace.py` 跑 `row 586` 即可秒级定位精确对齐点！）；
   - 按 `editor.exe` 精确反编译 + Unicorn 行级验证，依次补齐全部 **100,432 行**中实际出现的所有 poly tags / 子对象读取器，每条分支在代码注释标明精确 `editor.exe` VA；
   - 注意性能：全量 100,432 行编解码使用 `memoryview` / `struct.unpack_from`，控制耗时在合理范围；
   - 目标：`server/table_extra_3` 全部 100,432 行 `decode -> encode` 达到 **`diff == 0`，SHA-256 逐字节一致**。

2. **提取真实业务字段（做联赛急需）**：
   - 从闭合解码后的 `server/table_extra_3` 提取并关联俱乐部名称（结合 `server_db` / `lang_db`）：
     - 至少 **15 家知名俱乐部**的 `Cyfn`（成立年份，如 Arsenal 1886、Man Utd 1878、Liverpool 1892、Chelsea 1905、Barcelona 1899、Real Madrid 1902、Bayern 1900、Juventus 1897 等）及已确证的其他扩展业务字段（如球衣/财政/设施等，有 L3 证据的标明字段语义，未确证字段诚实标 `unmapped`）；
     - 统计 `server/table_extra_9` 男足 251 vs 女足 251 容器扩展差异；
     - 汇总 `server/table_extra_3` 中所有出现过的 `poly tag` 分布统计（tag 号 → 对应类名/VA → 出现次数 → 语义简述）。

3. **补全标准 CLI 并全部跑通退出码 0**：
   - `--help`（退出码 0）
   - `--build`：执行 5 个成员全量编解码校验（含 `server/table_extra_3` 100,432 行 `diff=0`），在 `scratch/ext5_server_extra/out/` 生成：
     - `ext5_closure_summary.json`（5 成员全量 SHA-256、`diff=0`、poly tag 全量统计）
     - `club_founded_years_sample.json`（≥15 家知名俱乐部 `Cyfn` 实测对照）
     - `REPORT.md`（中文完整逆向报告）
     - `DONE.md`
   - `--selftest`：除 5 成员全量 roundtrip (`diff=0`, SHA-256 一致) 外，必须包含 `server/simple_vars`、`server/table_extra_9`、`server/table_extra_3` 三个服务端目标成员的 **Stage 2 内存变长修改回读验证**（修改变长字段后 `encode -> decode` 精确读回新值，且不写任何外部文件），全部通过退出码 `0`。

4. **实测跑通**：
   - `py -V:3.12 -B scripts/ext5_server_extra_l3.py --build`（rc=0）
   - `py -V:3.12 -B scripts/ext5_server_extra_l3.py --selftest`（rc=0）
