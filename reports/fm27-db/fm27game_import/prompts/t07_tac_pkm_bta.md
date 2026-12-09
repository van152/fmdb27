# Track T07: SI 专有核心二进制语义打穿（`.tac`/`.stra` + `.pkm` 比赛录像 + `ball_physics.bta`）

## 目标与定位
本任务属于 `<fm27game>` Wave 2「深度打穿」核心攻坚，**不做应用层**，专注用纯离线静态逆向把 SI 三个最硬核的未解专有二进制格式彻底打穿：
1. **`.tac` / `.stra` 战术二进制语义全破译**（`shared\data\simatch.fmf` 内 90 个 `.tac` + 11 个 `.stra` + `styles.xml` 对照）
2. **`.pkm` 比赛录像二进制格式破译**（`data\game_simulation\test match\match.pkm` + `match_female.pkm`）
3. **`ball_physics_22_0_5_0.bta` (3.27 MB) 物理查表格式破译**（`shared\data\simatch.fmf` 内 `physics/ball/ball_physics_22_0_5_0.bta`）

## 严格红线
- 只读：`<steam-lib>\steamapps\common\Football Manager 27`（绝不写入、不启动游戏/编辑器、不动态调试）。
- 所有输出严格写入 `<fm27game>\tracks\t07_tac_pkm_bta\out\`，可复用库写入 `<fm27game>\lib\`，自检脚本写入 `<fm27game>\scripts\t07_verify.py`。
- 严禁编造字段语义：每个已命名字段必须给出**统计/差分/对照证据**（例如 90 个 `.tac` 阵型文件名 `4-2-3-1` vs `4-3-3`、`IP` vs `OOP`、`tiki_taka` vs `gegenpress`、`styles.xml` 对照；`match.pkm` vs `match_female.pkm` 差分；`.bta` 头部/维数/浮点数分布/单调性校验）。尚未确定的字节明确标注 `unknown_*` 并给出候选假说与字节范围。
- Python 环境：`py -V:3.12 -B`。可复用的现有库：`lib/afe_codec.py`, `lib/w2_02_containers.py`, `lib/tac_codec.py`, `lib/jsb_codec.py`。

## 具体交付物

### 子任务 1：`.tac` / `.stra` 语义全破译（最高优先级）
- 先读取 `<fm27game>\lib\tac_codec.py` 与 `<fm27game>\tracks\t02_physics_tactics_xg\tac_deep\REPORT.md`，避免重复造轮子。
- 利用 90 个官方 `.tac`（涵盖多阵型、多风格、FM27 独有的 IP 有球阵型 + OOP 无球阵型双配置）与 `simatch.fmf` 中的 `styles.xml` / `tactical_styles` / `instructions` 等文本/XML/JSB 资源进行**大规模受控变量差分分析**：
  - 破译 `D\x00` 记录内部的 TLV / 定长字段 / ID-Value 结构。
  - 精确识别：阵型名称/ID、11 名球员的 **IP（有球）与 OOP（无球）位置坐标 / 角色 ID / 职责 ID**、球队心态（Mentality）、控球/转换/无球团队指令位图或枚举、定位球/边路/压迫参数。
  - 破译 11 个 `.stra` 文件（`\x03\x01rts.`）的内部结构。
- 输出 `<fm27game>\lib\tac_semantic.py`（提供 `decode_tac_semantic(raw)` 与 `encode_tac_semantic(obj)` 或无损回写能力，验证 90/90 `.tac` + 11/11 `.stra` `roundtrip_diff == 0`，并能语义修改至少 1 个核心字段如心态/角色后重编码再解码验证）。
- 输出 `tracks/t07_tac_pkm_bta/out/tac_semantic_spec.json`（完整字段表、偏移/类型/取值分布、90 个 `.tac` 的结构化语义导出样本）。

### 子任务 2：`.pkm` 比赛录像二进制破译（第二优先级）
- 分析 `<steam-lib>\steamapps\common\Football Manager 27\data\game_simulation\test match\match.pkm` 与 `match_female.pkm`。
- 检查其压缩层（是否 `zlib` / `zstd` / `FMF` / `BTA` / `PKM` magic）、头部元数据（版本、比赛时间、球场、双方俱乐部/球员名单、比分、男/女足标识 `female` flag）、以及内部区块（比赛事件流、3D 位置轨迹帧、关键帧/delta 编码、统计数据）。
- 输出 `<fm27game>\lib\pkm_codec.py`（支持完整解包与尽可能深度的区块/结构解码，包含 `match.pkm` 与 `match_female.pkm` 双向对比）。
- 输出 `tracks/t07_tac_pkm_bta/out/pkm_format_spec.json`（格式规范 + 两个官方 `.pkm` 样本的完整解包摘要：球队、球员、时间轴、区块布局）。

### 子任务 3：`ball_physics_22_0_5_0.bta` (3.27 MB) 逆向破译（第三优先级）
- 从 `shared\data\simatch.fmf` 提取 `physics/ball/ball_physics_22_0_5_0.bta`（同时对比同目录其他物理/事件文件）。
- 检验文件头、魔数、可能的压缩/编码（zlib/zstd/lz4/quantized floats/fixed-point/lookup table）、维度结构、采样步长、物理量特征（初速度、仰角、旋转/马格努斯效应、草皮摩擦/弹跳系数、风阻轨迹表等）。
- 若可解压/解表，输出解码函数至 `<fm27game>\lib\bta_codec.py` 并在 `tracks/t07_tac_pkm_bta/out/bta_physics_spec.json` 中给出完整结构、维度与样本数据；若某部分为高熵密文/未知压缩，给出严谨的熵/字节分布/压缩尝试矩阵与最可能的格式推断。

### 汇总与验证（必须完成）
- 编写 `<fm27game>\scripts\t07_verify.py`（支持 `--selftest`，退出码 `0`）：
  - 独立验证 90/90 `.tac` + 11/11 `.stra` 语义解码与无损回写 `diff=0`；
  - 独立验证 `match.pkm` 与 `match_female.pkm` 解析无报错且关键结构断言通过；
  - 独立验证 `ball_physics_22_0_5_0.bta` 结构解析/断言通过；
  - 核对所有 JSON 产物完整性。
- 编写简体中文技术报告 `<fm27game>\tracks\t07_tac_pkm_bta\out\REPORT.md` 与 `DONE.md`。
- 完成后自行运行 `py -V:3.12 -B scripts\t07_verify.py --selftest` 并确保 `RC=0`。
