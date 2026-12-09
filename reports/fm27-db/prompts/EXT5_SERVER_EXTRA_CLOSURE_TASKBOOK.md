# EXT-5 任务书（强模型 / 外部编辑器 通道）：FM27 最后 3 个服务端扩展成员 L3 彻底闭合（`server/simple_vars` + `server/table_extra_9` + `server/table_extra_3`）

> **定位**：目前 FM27 全库 30 个特殊成员中已有 **27/30** 实现 100% 字段级闭合与 SHA-256 位级重编码一致（含 `client/simple_vars`、`client/table_extra_9`、`client/table_extra_3`、`server/table_extra_24`）。
> 仅剩最后 **3 个服务端扩展成员**因涉及深层 C++ 多态对象图，轻量模型已诚实标注 `held`：
> 1. **`server/simple_vars`**（66,669 B — **已读通前 54,895 B / 82.3%，仅剩最后 11,774 B！**）
> 2. **`server/table_extra_9`**（267,948 B，502 行 NTC 容器，在 offset 551 遇到多态容器计数 `1`）
> 3. **`server/table_extra_3`**（43,356,551 B，100,432 行 CLUB 扩展，含豪门大行与 `Cyfn` 成立年）
>
> 攻克这 3 个成员后，FM27 **30/30 特殊成员将 100% 实现零 opaque blob 字段级闭合**！

---

## 0. 严格纪律与已有资产（直接接力，省掉 70% 工作量）

1. **外部目录严格只读**：`<game-root>\...`、`<work-root>\fm27\fm27main`、`<fm24-db>`。
2. **禁止启动 `editor.exe` / `fm.exe`**（纯静态 IDA + Unicorn + 离线数据验证，L4=0）。
3. **IDA 数据库隔离**：如需调用 `idalib` 补反编译，必须从 `<work-root>\fm27\fm27main\ida\fm27_editor.i64` 复制到任务私有目录 `scratch/ext5_server_extra/fm27_editor_work.i64`（严禁直接打开源 IDB 或其他任务的 `.i64`）。
4. **可直接只读复用的前序反编译成果**：
   - `scratch/w3_05_extra_l3/ida/`（**已有 83 份 Hex-Rays `.c` 文件！** 包含 `1406e40f0.c`、`140f350f0.c`、`140f33440.c`、`140ed0c70.c`、`140eed940.c`、`140a6c150.c`、`1408ccdc0.c` 等）
   - `scripts/w3_05_extra_l3.py`（已闭合 4/7 的成熟代码，可只读参考或复用 `client` 前缀解码器）
   - `scratch/w3_05_extra_l3/out/REPORT.md`（精确失控偏移与子函数清单）
   - `scripts/w1_01_unicorn_master.py`（现成的 Unicorn 模拟读表框架，可用来直接追踪任意子读取器的精确字节消费序列！）
5. **严禁修改其他并行任务的文件**；仅写入 `scripts/ext5_server_extra_l3.py`（及辅助 `scripts/ext5_*.py`）与 `scratch/ext5_server_extra/`。
6. **诚实原则**：严禁任何 opaque blob 填充或启发式跳过字节；每条分支都必须有精确 `editor.exe` VA 依据。

---

## 1. 三大目标与精确断点

### 目标 A：`server/simple_vars`（66,669 B，SHA-256 `16f44f00f4c48e3c539f75f53c9b5017747477d3def4482ccd08f332c446dc44`）
- 入口：`editor.exe 0x1406E40F0`（调用参数 `a3=1, a5=1, a6=0`，DB 版本 `0x0FA0=4000`）。
- 已有进展：公共前缀（44 B）+ `sub_140EE31D0` + `sub_140ED2250` + `sub_140F33440` + `sub_140F34E10` 已推进至 **offset 54,895**（还剩 **11,774 B**）。
- 攻坚重点：完整核对 `sub_140F33440`、`sub_140F350F0`（及其子函数 `sub_140F353F0` / `sub_140CA3110`）、`sub_140ED0C70`（`sub_140ED0FC0`）、以及末尾 `sub_140EED940`（字符串插槽去重表，`sub_140777D50`）。建议对 `0x1406E40F0` 或单个子函数结合 Unicorn 字节级读轨迹 + Hex-Rays 对照，几分钟即可精确定位偏差点！
- 验收：`decode_server_simple_vars` / `encode_server_simple_vars` 消费全部 `66,669 B`（`diff == 0`，SHA-256 精确一致）。

### 目标 B：`server/table_extra_9`（267,948 B，502 行，SHA-256 `bf15ea42527a2fdb3a64c7a04f86e166e2182b04c5fbef90e14dc1d1f86c8d44`）
- 入口：`editor.exe 0x140A6C150`（NTC 国家队容器，251 男足 + 251 女足）。
- 已有进展：`client/table_extra_9`（229,037 B）已 100% 闭合；`server` 侧在 `offset 551` 处遇到多态容器计数 `= 1`，涉及多态对象工厂 `sub_141018940`。
- 攻坚重点：只需完整还原 `server/table_extra_9` 502 行中**实际出现过的多态 tag 分支**（统计所有出现的 tag 列表并逐一反编译对应读取器 VA），实现 502/502 行结构化解码与无损重编码。
- 验收：`decode_server_table_extra_9` / `encode_server_table_extra_9` 全量 502 行 `diff == 0`，SHA-256 精确一致，输出男足 251 vs 女足 251 扩展差异统计。

### 目标 C：`server/table_extra_3`（43,356,551 B，100,432 行，SHA-256 `221e7895834e439cc3031c06950a46af27dc909943382c60325681b6abc77a44`）+ `Cyfn` 成立年
- 入口：`editor.exe 0x1408CCDC0`（CLUB 扩展读取器）。
- 已有进展：`client/table_extra_3`（17,205,714 B）已 100% 闭合；`server` 侧绝大多数行以 `6c 07 01 00` 开头，少数豪门俱乐部（如行 16/17/19，高达 1.1 MB）展开复杂子对象图（财务/球衣/设施/合同/历史等）。
- 攻坚重点：逐分支反编译 `0x1408CCDC0` server 扩展及其多态子对象，打通全部 100,432 行（注意用 `memoryview` + `struct.unpack_from` 保证全量编解码在 20 秒以内）；同时明确提取并验证至少 10 家知名俱乐部成立年 `Cyfn`（Arsenal 1886、Man Utd 1878、Liverpool 1892、Chelsea 1905、Barcelona 1899、Real Madrid 1902、Bayern 1900、Juventus 1897 等）！
- 验收：`decode_server_table_extra_3` / `encode_server_table_extra_3` 全量 100,432 行 `diff == 0`，SHA-256 精确一致，产出 `club_founded_years_sample.json`。

---

## 2. 交付物与验证命令

1. 主脚本：`scripts/ext5_server_extra_l3.py`（支持 `--help`、`--build`、`--selftest`，暴露 6 个 `decode_*` / `encode_*` API，全量 3/3 通过且含 Stage 2 内存变长修改回读验证才退出码 `0`）。
2. 输出目录：`scratch/ext5_server_extra/out/`：
   - `ext5_closure_summary.json`（3 个成员 SHA-256、`diff`、耗时、多态 tag 分布、Stage 2 回写校验）
   - `club_founded_years_sample.json`（10+ 知名俱乐部 `Cyfn` 实测核对样本）
   - `REPORT.md`（中文完整逆向报告，附全部函数 VA、字段文法、男足/女足 NTC 对比与俱乐部成立年对照表）
   - `DONE.md`
3. 验收命令：
   ```powershell
   py -V:3.12 -B scripts/ext5_server_extra_l3.py --build
   py -V:3.12 -B scripts/ext5_server_extra_l3.py --selftest
   ```
