# Track T27-12: FM27 球员隐藏性格分类表（模范公民等40+性格）、习惯动作（PPM）位掩码与大赛/稳定性逻辑逆向

你是 FM27 资深逆向工程师。目标：**结合静态反汇编（`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`，Steam build 26797085）与实机只读内存（`fm.exe` PID 2436，32,881 名球员已加载）**，完整挖出 FM27 球员性格、习惯动作（Player Traits / Preferred Moves）与隐藏赛场属性（Consistency 稳定性、Important Matches 大赛发挥、Dirtiness 肮脏、Versatility 全面性）的**原始游戏逻辑**：

## 核心任务清单
1. **隐藏性格属性偏移与性格描述分类器（Personality Description Classifier）精确还原**：
   - 在 `db::PLAYER` / `db::PERSON` 中定位全部 8 项隐藏性格属性（Adaptability、Ambition、Controversy、Loyalty、Pressure、Professionalism、Sportsmanship、Temperament）以及 Consistency、Important Matches、Dirtiness、Versatility、Injury Proneness（已知 `player+0x18F`）的精确内存偏移。
   - 反汇编性格描述判定函数（例如 `Model Citizen`、`Model Professional`、`Perfectionist`、`Resolute`、`Professional`、`Driven`、`Determined`、`Spirited`、`Light-Hearted`、`Temperamental`、`Mercenary`、`Fickle` 等 30–40 种性格分类），提取**每一档性格的精确属性上下界阈值与优先级顺序**！
2. **球员习惯动作（Player Traits / Preferred Moves, PPM）位掩码与互斥表**：
   - 定位球员结构体中的 PPM 位掩码偏移（u64/u128）与 `PLAYER_TRAIT` / `PREFERRED_MOVE` 相关 RTTI、字符串表及互斥冲突规则（例如“喜欢长传”与“喜欢短传”冲突、“喜欢射门发力”与“喜欢推射角落”冲突）或教练组建议学习习惯的判定函数。
3. **稳定性（Consistency）与大赛发挥（Important Matches）对赛场表现的调制**：
   - 搜索引用 Consistency / Important Matches 字段偏移或字符串的代码，定位其在比赛引擎或表现波动中的系数常量。
4. **实机只读验证脚本**：
   - 编写 `verify_personality_traits_live.py`（落盘在 `out/` 目录内），在实机 PID 2436 上抽样 **2,000+ 名球员**，验证全部隐藏性格属性与 PPM 位掩码偏移、值域（1–20）、并运行还原的性格分类器统计实机 2,000 名球员的性格分布（如模范公民占比、雄心勃勃占比等），输出 `verify_result.json`。

## 安全红线与证据纪律
1. **严禁**附加调试器、下断点、挂起线程、写 `fm.exe` 内存、全进程 dump。实机仅限只读通道（PID 2436 正在运行）。
2. 所有性格阈值、PPM 位索引、字段偏移、RVA 必须来自真实反汇编指令与实机只读核验，禁止照搬网传攻略或编造数字。

## 必须产出的文件（全部写入 `<fm27game>\tracks\t27_player_traits_personality_consistency\out\`）
1. `REPORT.md`
2. `personality_traits_catalog.json`
3. `verify_personality_traits_live.py`
4. `verify_result.json`
5. `DONE.md`

请自主推进，直到全部 5 个交付物落盘且实机验证通过。
