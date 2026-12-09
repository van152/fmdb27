# T32-02：传球/射门/盘带/抢断/争顶逻辑深挖报告

## 状态与结论

本次只记录可由项目现存证据及本轮只读实机读取支持的结论。**五类对抗所要求的准确度误差分布、球速/弧线、过人/抢断/犯规转换、空中争顶胜负公式均未闭合**；不把属性关联、QME 统计分布或 xG 结果偷换为可玩比赛动作公式。统一的公式级结论见 `me_core_duels_formulas.json`。

本轮动态验证 `fm.exe` PID 29412，观察到 game_plugin 模块基址 `0x7FF9BEDE0000`。按 T25 只读 broker 获取 `MATCH_PLAYER::accumulate_position_distance` 入口及运算块、`MATCH_COORDINATOR` vtable 和单件对象；实机链路/签名共 6 项与 5,000 向量软件自检共 7/7 PASS。验证只证明列明的运算字节与静态 RVA 对应，**不证明五类对抗公式已验证**。

## 已能确证的内容

1. **比赛引擎数据根及配置消费范围**：T28 资料将 `0x586B5B8` 定位为多个比赛评分/权重提供者共同引用的配置/资源根；它不是可直接解释为命中率的算术常量。`0x348B00` 为 xG 查询/数据键消费区域。前序报告明确标注 xG link function / 特征缩放未确认，因此这里不补写 logistic 或其他猜测公式。
2. **动作决策架构边界**：T27 已确认 `MATCH_PLAYER`、`MATCH_WEIGHTS_PROVIDER`、`MATCH_OOP_SCORING_PROVIDER` 等 RTTI 类；PASS/SHOOT/DRIBBLE/TACKLE/INTERCEPT 并未作为独立 RTTI 类找到，动作逻辑表现为比赛对象的分支/内联逻辑。这只是定位边界，不意味着函数已完整识别。
3. **属性映射**：T27 属性 ID 表中 Passing `0x16`、Vision `0x19`、Decisions `0x21`、Technique `0x26`、Finishing `0x11`、Dribbling `0x10`、Agility `0x3D`、Acceleration `0x31`、Composure `0x43`。这证明属性标识存在，不足以推出它们在动作公式中的权重、归一化、压迫/逆足惩罚。
4. **可独立还原的相邻物理量（本轮逐指令纠正）**：`MATCH_PLAYER` vfunc[1] RVA `0x1B6640`，算术块 `0x1B6691–0x1B66BE`。`movsd` 加载两个 packed-f32 分量，`subps`/`mulps` 后 `movshdup` 选 lane 1，`addss` 汇总 lane0 与 lane1 的平方，`sqrtss` 开方，再累加至 `[this+0x1E20]+0x68`。因此该块使用前两个位置分量，不应再描述成 xyz 三维距离。执行公式按 SSE 单精度舍入，见 `reimpl_me_duels_engine.py`。本轮 live-read 验证入口签名；具体运算块也可由验证脚本按需校验。它是位移统计，不是持球对抗概率或球路模型。

## 五类目标的闭合程度

| 子系统 | 本次结论 | 未闭合边界 |
|---|---|---|
| 传球 | 未找到可核验的完整传球目标评分及落点误差消费公式 | Passing/Vision 等的权重，受压/逆足分支，误差分布、球速和弧线均未证实 |
| 射门 | xG 表消费路径已定位 | 射门选择、命中门框/偏出误差、球速/弧线和属性权重未还原 |
| 盘带 | 未闭合 | 变向/过人成功率与防守方属性竞争公式未还原 |
| 抢断/拦截 | 未闭合动作成功率 | 下脚时机、犯规转化、拦截判定未与裁判处罚后处理混为一谈 |
| 空中争顶 | QME 可见 headers 统计与属性相关性（见 T28） | 统计相关性不证明比赛中起跳高度或争顶胜负判定；公式未还原 |

## 本轮深挖增量：调用叶子与可执行重实现

- RVA `0x348B00` 的调用点 `0x348DAC` 调用 `0x014C8700`（xref-call 核验）。逐指令观察该 helper：遍历 `[rcx+0x98, rcx+0xA0)` 的指针项，比较对象 `+0x10` 与键 `rdx+0xB4`；匹配项加入输出动态数组。扩容时经过 `0x000C62B0`（对象/区域分配辅助路径）及 `0x04C35210`（间接跳板）。`0x000C62B0` 分支涉及池记录/分配，不是概率计算。该段属于按键筛选/收集 helper，不是可证实的 xG 概率、插值或物理公式，不能据此推断 link function。
- `0x04C15760` 反汇编展示的另一消费点主要是析构/释放路径（`0x04C15970`、`0x04C157F0`、`0x04C15850` 等），同样不是动作计算叶子。
- 盘带/动作函数尝试边界：`0x2B02030` 不在其所在 RVA 的有效 .pdata 函数起始处，直接从中线性解码会落入非指令数据/跳板；故不将误对齐反汇编当作证据。
- `reimpl_me_duels_engine.py` 只精确实现已经闭合的二维 packed-f32 距离/累计块及其单精度舍入；它不是五类 duel 的 1:1 模拟器。测试覆盖 5,000 个确定性输入向量是软件自检，不是对游戏输出做的 5,000 样本回测，也不报告 MAE/RMSE/R²。

## 证据与限制

- 参考既有 T25–T29 总报告、T27 `match_ai_decision_pass_shoot`、T28 simatch JSB 表及 QME 报告；本任务不重复离线数据层格式研究。
- 实机验证由 `verify_me_core_duels_live.py` 调用 `scripts/t25_live_broker.py --pid 29412`，只读 ReadProcessMemory。读取核验项：RVA `0x1B6640` 字节签名、vtable `0x4E1D4E0` 首项、全局 `0x586B690` 指针可读性及其对象 vtable。一律不写内存、不调试、不挂起、不 dump。
- `verify_result.json` 的 `all_pass=true` 只针对这 5 项链路/签名检查；不是本任务全部动作数学公式 PASS。剩余公式标为 `unresolved`，需要进一步从活跃比赛对象路径隔离对应决策/执行函数并逐分支反汇编，才能可靠补全。

## 交付物

见同目录 `me_core_duels_formulas.json`、`verify_me_core_duels_live.py`、`verify_result.json`、`DONE.md`。
