# T01 — FM27 `.jsb` 二进制格式完全破译 & 比赛/评分/无球/动量/训练底层数学全解析

先阅读 `<fm27game>\AGENTS.md` 并严格遵守所有只读边界与隔离规则。

## 任务目标（深度长任务）
你是 **Track 01** 负责人，独占写路径：`lib/jsb_codec.py`、`scripts/t01_jsb_verify.py`、`tracks/t01_jsb_core/`。
你的任务是对 FM27 游戏本体（`<steam-lib>\steamapps\common\Football Manager 27`）中全部 `.jsb` 二进制配置文件进行 **100% 无损编解码器破译（原字节重建 `diff=0`）**，并对核心比赛引擎数学表进行深度解析，产出一份全网独家的《FM27 比赛/评分/OOP 无球/动量/训练底层数值白皮书》。

## 具体工作项
1. **收集全游戏所有 `.jsb` 样本**（通过 `lib/afe_codec.py` 只读解包，不写入游戏目录）：
   - `shared/data/simatch.fmf`（约 208 个 `.jsb`）
   - `shared/data/simatchshared.fmf`（约 75 个 `.jsb`）
   - `shared/data/shared/tables.fmf`（`aerial_reach.jsb`, `jumping_reach.jsb`）
   - `data/game_simulation/constants.fmf`（4 个 `.jsb`）
   - `data/game_simulation/training.fmf`（4 个 `.jsb`）
   - 检查游戏 `data/` 和 `shared/data/` 下是否还有其他 `.fmf` 包含 `.jsb`，全部纳入覆盖。
2. **完全破译 `.jsb` 二进制线格式 → 编写生产级 `lib/jsb_codec.py`**：
   - 精确破译每个 tag/type 字节（对象、数组、短/长字符串、int8/16/32/64、uint、float32/float64、bool、null、key 长度编码等）。
   - 实现 `decode_jsb(data: bytes)`（支持输出标准 JSON + 可选保真 AST）和 `encode_jsb(ast)`。
   - **硬指标**：在全游戏 **100% 的 `.jsb` 文件（预计 290+ 个）**上完成 `decode → encode` **字节级精确往返 `diff == 0`**，并且对解包出来的 `.fmf` 也验证 `Archive(data).build() == data`。
3. **深度数学与玩法机制解析**（全部基于实际解码出的真实 JSON 数值，禁止猜测）：
   - `simatch/momentum_weightings_data.jsb`：FM27“动量/势头”机制完整权重表与影响因子。
   - `simatch/oop_attributes_scoring.jsb` & `simatch/oop_pitch_proximity_scores.jsb`：FM27 全新**无球阵型（OOP）**各位置/角色的属性评分权重与站位邻近度评分矩阵。
   - `simatch/player_ratings_data.jsb`：赛后 6.0~10.0 评分公式（不同位置、进球/助攻/扑救/关键传球/失误的精确加减分）。
   - `simatch/qme_distribution_data.jsb` & `simatch/qme_stat_relevant_attribute_data.jsb`：快速模拟引擎（QME）的统计分布与属性权重（揭示哪些属性在度假/快速模拟中权重最高）。
   - `simatch/weights.jsb` & `simatch/constants/generated_*.jsb`（战术复杂度、战术有效性、训练贡献度常量）。
   - `training.fmf`（`training_sessions.jsb`, `training_schedule_templates.jsb`, `training_session_categories.jsb`）+ `constants.fmf`（`generated_training_constants.jsb`, `generated_match_crowd_constants.jsb`, `generated_shuffle_draft_constants.jsb`）。
   - `tables.fmf`（`jumping_reach.jsb`, `aerial_reach.jsb`）：身高与弹跳/制空权完整曲线。
   - 导出这些核心表的可读 JSON 到 `tracks/t01_jsb_core/out/decoded_core/`（便于后续查阅与 Mod 制作）。

## 必须交付物
1. `<fm27game>\lib\jsb_codec.py`（干净可复用模块，支持 CLI 解码/编码单个 `.jsb`）。
2. `<fm27game>\scripts\t01_jsb_verify.py`（支持 `--build` 和 `--selftest`，`--selftest` 必须断言全量 `.jsb` 往返 `diff=0` 且 `RC=0`）。
3. `<fm27game>\tracks\t01_jsb_core\out\jsb_format_spec.json`（完整 tag 字典、统计分布、边界案例）。
4. `<fm27game>\tracks\t01_jsb_core\out\core_tables_analysis.json`（上述核心表的结构化摘要与 Top 权重排名）。
5. `<fm27game>\tracks\t01_jsb_core\out\REPORT.md`（简体中文深度技术与玩法解析白皮书，含具体数值表、公式结论、Mod 改法建议）。
6. `<fm27game>\tracks\t01_jsb_core\out\DONE.md`（验收清单与 `--selftest` 实际输出）。

完成后请运行 `py -V:3.12 -B scripts/t01_jsb_verify.py --selftest` 确认 `RC=0` 后再结束。
