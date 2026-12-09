# Track T15: `.tac` / `.pkm` / `.bta` 剩余未解字段语义二轮深挖（联合 T06/T07 交叉破译）

## 重要工作风格指令（解除保守限制）
- **不要过度防御！放开手脚大胆提出字节/位域/结构体语义假说，并用数据差分、位分布、统计学和跨文件交叉验证来确认或证伪！**
- 禁止以「缺运行时证据」为由停在 `unknown_*` 敷衍了事：凡是能通过多样本对照、位域单调性、T06/T14 枚举或 `styles.xml`/`match_events.xml` 交叉印证推导出来的语义，**必须给出明确命名、公式/解码逻辑和置信度分级（`confirmed` / `high_confidence` / `hypothesis`）**。

## 已有基线（直接复用，不重复造轮子）
- T07 成果：`lib/tac_semantic.py`, `lib/pkm_codec.py`, `lib/bta_codec.py` 及 `tracks/t07_tac_pkm_bta/out/{REPORT.md, tac_semantic_spec.json, pkm_format_spec.json, bta_physics_spec.json}`
- T06 成果：`tracks/t06_gameassembly_il2cpp/out/subsystems_dump.json`（含 32 个 Tactics 枚举与 Match 类）
- 若 `tracks/t14_il2cpp_enums_types/out/tactics_match_enums.json` 已生成，优先直接读取使用！

## 三大攻坚目标

### 1. `.tac` 角色/职责/团队指令/定位球语义破译
- 针对 T07 留下的 3 个核心区域做彻底拆解：
  1. **18 字节风格设置块**（90 份 `.tac` + 11 份 `.stra` + `styles.xml` 的 `NPT_*` / 倾向参数交叉比对）。
  2. **球员槽的 `n × 24B` 子记录（相对偏移 22 为 `FF`）+ 15 字节后缀**：通过跨风格固定阵型（198 对）和 `styles.xml` 中每个风格的预期角色（如 `TPRF_FALSE_NUMBER_NINE`、`TPRF_BALL_PLAYING_DEFENDER` 等）及 `oop_attributes_scoring.jsb` 中的角色列表做精确关联，破译每个 24B 子记录的含义（个人指令/角色/职责/特质）与 15B 后缀的字节语义！
  3. **`opaque_tail`（292–582 B）**：剖析内部查找表、定位球/边路/压迫/转换团队指令结构。

### 2. `.bta` 791,071 个 32-bit 打包字位域（Bitfield）完整破译
- T07 已发现核心突破：表 0/2/4/5/6 中，每个 32-bit 字的低 `26 / 20 / 10 / 14 / 20` 位在行内严格单调递增！
- 深入剖析 7 张表各自 32-bit 打包字的**精确位域切分**（高几位是什么？低几位是单调量吗？还是定点小数 / 时间 t / 水平距离 x / 高度 z / 速度 v / 弹跳次数？），结合物理抛物线/阻力方程与 `C` 轴 `[5, 45)` 步长 `0.2`（极可能是初速 m/s）、`A`/`B` 轴范围（仰角/旋转/高度/摩擦系数）进行**数值拟合与物理量反演**，还原出 7 张表的真实物理意义与位域解码公式！

### 3. `.pkm` 剩余未知区块（42,878 B / 67,114 B）深挖
- 剖析 `match.pkm`（Arsenal vs Man City）和 `match_female.pkm`（Wolfsburg vs Bayern）中除伤病字典/球队/首发/内嵌战术以外的剩余全部区块：
  - 区分赛前快照区、裁判/教练/替补席区、球场/天气/草皮参数区、以及是否存在**压缩/变长编码的比赛事件或时间轴流**（检查是否无头 raw deflate / bit-packed stream / delta-varint）。
  - 精确定位比赛元数据（比分/半场/赛季/日期/天气/主客队标志）。

## 交付物与自检
- `<fm27game>\lib\bta_bitfields.py`（`.bta` 位域解码与物理量还原）
- `<fm27game>\tracks\t15_deep_semantics\out\tac_roles_instructions.json`
- `<fm27game>\tracks\t15_deep_semantics\out\bta_bitfields_physics.json`
- `<fm27game>\tracks\t15_deep_semantics\out\pkm_deep_blocks.json`
- `<fm27game>\tracks\t15_deep_semantics\out\REPORT.md` & `DONE.md`
- `<fm27game>\scripts\t15_verify.py`（支持 `--selftest`，退出码 `0`）。纯离线 `py -V:3.12 -B`，严禁修改游戏安装目录或其他 Track 已验收文件。
