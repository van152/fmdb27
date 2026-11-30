# W3-07 — `server/simple_vars`（66,669 B）与 `server/table_extra_9`（267,948 B）L3 精确闭合

> **目标**：接力 `W3-05` 已完成的 4/7 闭合成果，专注把剩余 3 个 held 成员中体量最小、证据最清晰的两个——`server/simple_vars`（66,669 B，已读到 55,506/66,669 B）和 `server/table_extra_9`（267,948 B，502 行）——按 `editor.exe` 真实 L3 反编译代码逐字节闭合到 `diff == 0` 且逐字段重编码 SHA-256 精确相等！

## 0. 严格纪律与路径边界

1. **禁止修改任何外部只读目录**（`<game root>/...`、`<fm27 worktree>/fm27main`、`<fm24 worktree>`）。
2. **禁止启动 `editor.exe` / `fm.exe`**（纯静态 IDA + 离线数据验证，L4=0）。
3. **禁止修改其他任务的文件**（不要改 `scripts/w3_05_extra_l3.py` 或 `scratch/w3_05_extra_l3/`！只读引用它们即可）。
4. **IDA 数据库隔离**：如需调用 `idalib` 补充反编译新函数，必须从 `<fm27 worktree>/fm27main\ida\fm27_editor.i64` 复制到任务私有目录 `scratch/w3_07_simple_vars_extra9/fm27_editor_work.i64`，严禁打开只读源 IDB 或其他任务的 `.i64`。
5. **可只读复用已反编译的 C 文件**：`scratch/w3_05_extra_l3/ida/` 中已有 83 个 Hex-Rays `.c` 文件（包含 `1406e40f0.c`、`140f350f0.c`、`140f33440.c`、`140ed0c70.c`、`140eed940.c`、`140a6c150.c` 等），先直接读取它们，缺哪些子函数再用私有 IDB 补反编译！
6. **诚实原则**：严禁任何猜测、启发式跳过、opaque blob 糊弄！如果某子分支真的无法完全还原，必须标 `held` 并给出精确 VA + 文件偏移。但本任务只有 2 个小成员，务必优先把每个被调子函数反编译透彻，追求真正 100% 逐字段闭合！

---

## 1. 目标 A：`server/simple_vars`（66,669 B，`editor.exe 0x1406E40F0`）

### 已有断点（来自 `scratch/w3_05_extra_l3/out/REPORT.md` & `scripts/w3_05_extra_l3.py`）
- `client/simple_vars`（44 B）已 `diff == 0`。
- `server/simple_vars`（66,669 B，SHA-256 `16f44f00f4c48e3c539f75f53c9b5017747477d3def4482ccd08f332c446dc44`）在 `scripts/w3_05_extra_l3.py` 中已读到 offset `55506`（进度 83%！），失控点是 `sub_140F350F0` 读到异常长度 `0x88000000`（说明 `sub_140F33440` / `sub_140F34E10` / `sub_140F350F0` / `sub_140ED0C70` / `sub_140EED940` 中某个分支的字节读取与真实 C 逻辑有偏差）。
- **必须核对的完整函数链**（先读 `scratch/w3_05_extra_l3/ida/` 里的 `.c`，缺的立刻用私有 IDB 反编译）：
  - `sub_1406E40F0`（注意参数 `a3=1, a5=1, a6=0` 以及 DB 版本 `0x0FA0 = 4000`、成员版本 `0x0EA9` 走哪些 `if` 分支！）
  - `sub_140EE31D0`、`sub_140ED2250`、`sub_140ED1690`
  - `sub_140F33440`（及其全部子函数，如 `sub_140CA3110` 等）
  - `sub_140F34E10`
  - `sub_140F350F0`（及其全部子函数，如 `sub_140F353F0` 等）
  - `sub_140ED0C70`（及其全部子函数，如 `sub_140ED0FC0` 等）
  - `sub_140001A00`
  - `sub_140EED940`（字符串插槽表读取器及其子函数 `sub_140777D50` 等）
- **也可利用 Unicorn 验证**：必要时可直接在 Unicorn 中对 `0x1406E40F0`（或其单个子函数如 `sub_140F33440`/`sub_140F350F0`）记录精确的字节读取序列（偏移 + 长度），与 C 反编译代码 100% 交叉验证！
- **验收标准**：
  - `decode_server_simple_vars(raw)` 消费完全部 `66,669` 字节（`diff == 0`，无任何未解释 opaque blob）。
  - `encode_server_simple_vars(obj)` 逐字段重编码后 `SHA-256 == 16f44f00f4c48e3c539f75f53c9b5017747477d3def4482ccd08f332c446dc44`。
  - 输出可读结构摘要（每个子段计数、字符串表样本、关键全局配置变量）。

---

## 2. 目标 B：`server/table_extra_9`（267,948 B，502 行，`editor.exe 0x140A6C150`）

### 已有断点（来自 `scratch/w3_05_extra_l3/out/REPORT.md` & `scripts/w3_05_extra_l3.py`）
- `client/table_extra_9`（229,037 B，502 行）已 `diff == 0`。
- `server/table_extra_9`（267,948 B，502 行，SHA-256 `bf15ea42527a2fdb3a64c7a04f86e166e2182b04c5fbef90e14dc1d1f86c8d44`）在 `offset 551` 处遇到多态容器计数 = `1`（旧代码硬断言 `== 0`）。
- **必须核对的完整函数链**：
  - `sub_140A6C150`（NTC 国家队容器 `table_extra_9` 读取器）及其 server 分支。
  - `sub_141018940`（或其他多态对象工厂/容器读取器）：只针对 `server/table_extra_9` 的 502 行中**实际出现的 tag / 子对象类型**，把每一个实际触发的 C 分支完整反编译并逐字段实现！
  - 同时输出 502 行中出现过的全部多态 tag 清单、每个 tag 对应的 `editor.exe` 工厂/读取器 VA 与 RTTI 类名（若有），以及 251 男足容器 + 251 女足容器的对比统计。
- **验收标准**：
  - `decode_server_table_extra_9(raw)` 消费完 502/502 行、全部 `267,948` 字节（`diff == 0`，逐字段结构化，零 opaque blob）。
  - `encode_server_table_extra_9(obj)` 逐字段重编码后 `SHA-256 == bf15ea42527a2fdb3a64c7a04f86e166e2182b04c5fbef90e14dc1d1f86c8d44`。
  - 做至少 1 处受控内存级 Stage 2 变长修改回写自检（修改某国家队容器的字符串或标量 → 重编码 → 独立回读验证仅该字段变化且 `diff == 0`）。

---

## 3. 交付物与 CLI 规范

1. **主脚本**：`scripts/w3_07_simple_vars_extra9.py`
   - 支持 `--help`、`--build`、`--selftest`（退出码 `0` 表示 2/2 均 `diff == 0` 且 SHA-256 一致；若有任何 held 必须诚实返回非 0 并在 DONE.md 写 `status=partial_honest`）。
   - 暴露干净可导入 API：
     - `decode_server_simple_vars(raw: bytes) -> dict`
     - `encode_server_simple_vars(obj: dict) -> bytes`
     - `decode_server_table_extra_9(raw: bytes) -> dict`
     - `encode_server_table_extra_9(obj: dict) -> bytes`
   - 所有路径通过 `scripts/fm27_config.py` 派生，严禁硬编码绝对路径。
2. **输出产物目录**：`scratch/w3_07_simple_vars_extra9/out/`
   - `closure_summary.json`（含两个成员的原始/重编码 SHA-256、`diff`、逐段统计、多态 tag 清单、Stage 2 变长修改验证结果）
   - `REPORT.md`（中文详细逆向报告，附全部关键函数 VA、字段文法、男足/女足 NTC 对比与样本）
   - `DONE.md`（机器可读总结：`DONE type=w3_07_simple_vars_extra9`、`status=complete` 或 `partial_honest`、逐成员闭合指标）
3. **验证命令**：
   ```powershell
   py -V:3.12 -B scripts/w3_07_simple_vars_extra9.py --build
   py -V:3.12 -B scripts/w3_07_simple_vars_extra9.py --selftest
   ```
