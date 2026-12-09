# T02B — 深度逆向 FM27 新版双阵型 `.tac`（`\x03\x01cat.`）与 `.stra`（`\x03\x01rts.`）二进制格式

先阅读 `<fm27game>\AGENTS.md` 以及 `tracks/t02_physics_tactics_xg/out/REPORT.md`、`lib/afe_codec.py`。

## 背景与接力目标
T02 第一轮已通过 `scripts/t02_verify.py --selftest`（`RC=0`），完成了 `simatch/physics/`、`simatch/events/`、`styles.xml` 与 198 个 xG JSB 模型的解析。
同时 T02 发现：
- 全部 **90 个 `.tac`** 均以 `03 01 63 61 74 2e`（`\x03\x01cat.`）开头；
- 全部 **11 个 `.stra`** 均以 `03 01 72 74 73 2e`（`\x03\x01rts.`）开头；
- 注意这是 SI 一贯的倒序文件头家族（正如 `.dbc` → `\x03\x01cbd.`、`.dat` → `\x03\x01tad.`、`.fmf` → `\x02\x01fmf.`）。
- 并且 `simatch/tactics/` 下有 90 个**同一战术风格下仅改有球/无球阵型**的对照样本（例如 `gegenpress` 1/2/3 都是 `4-3-3 DM Wide` 有球，仅无球阵型在 `4-3-3` / `4-4-2` / `4-1-4-1` 之间变化！），这天然是**差分逆向双阵型（IP + OOP）字段编码的绝佳黄金对照组**！

## 本轮硬性目标
你的独占写路径：`lib/tac_codec.py`、`scripts/t02b_tac_verify.py`、`tracks/t02_physics_tactics_xg/tac_deep/`（不要覆盖或破坏 `scripts/t02_verify.py` 和原有 `out/` 文件）。

1. **完全破译 `.tac`（`\x03\x01cat.`）与 `.stra`（`\x03\x01rts.`）容器与记录层格式**：
   - 检查 `\x03\x01cat.` / `\x03\x01rts.` 之后的版本号、是否嵌套了压缩帧（zlib/zstd）或直接是 SI 二进制记录流（对比 `lib/afe_codec.py` 里的 `cbd.` 线格式！）。
   - 解析全量 90 个 `.tac` + 11 个 `.stra` 的完整二进制结构树，确认每个区块边界（禁止 raw_bytes 兜底跳过大块未知数据；如果有极少数无法归名字段，必须精确到字节偏移、类型与值，并在差分表里诚实标注）。
   - 编写 `<fm27game>\lib\tac_codec.py`，实现 `decode_tac(data)` / `encode_tac(ast)`（及 `.stra`），**硬指标：全部 90/90 `.tac` 和 11/11 `.stra` 无损往返 `diff == 0`**！
2. **利用 90 套对照样本做差分逆向，定位 FM27 新版双阵型核心语义**：
   - 利用同风格同有球阵型、不同无球阵型的对照样本（如 `control_possession` 1/2/3、`gegenpress` 1/2/3、`tiki-taka` 1/2/3）做字节/字段级差分：
     - 精确定位 **有球阵型（IP）11 人位置/角色/职责数组** 与 **无球阵型（OOP）11 人位置/角色/职责数组** 的存储位置和编码方式！
     - 精确定位 **心态（Mentality）、球队有球/转守为攻/无球指令（Team Instructions）、定位球/战术风格 ID** 的字段位置，并与 `styles.xml` 中的 `preferred-role` 数字 ID 交叉比对验证！
3. **交付物**：
   - `<fm27game>\lib\tac_codec.py`
   - `<fm27game>\scripts\t02b_tac_verify.py`（支持 `--build` 和 `--selftest`，断言 90/90 `.tac` + 11/11 `.stra` 语义结构解析且往返 `diff=0`，`RC=0`）
   - `<fm27game>\tracks\t02_physics_tactics_xg\tac_deep\tac_binary_schema.json`
   - `<fm27game>\tracks\t02_physics_tactics_xg\tac_deep\ip_oop_diff_matrix.json`（90 套战术的 IP/OOP 位置、角色 ID、指令差分矩阵）
   - `<fm27game>\tracks\t02_physics_tactics_xg\tac_deep\REPORT.md`（简体中文深度逆向报告）
   - `<fm27game>\tracks\t02_physics_tactics_xg\tac_deep\DONE.md`

严格纯离线本地 Python，禁止网络请求、禁止启动游戏。完成后运行 `py -V:3.12 -B scripts/t02b_tac_verify.py --selftest` 确认 `RC=0`。
