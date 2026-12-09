# T17 — 黑盒机制攻坚手册（FM27 `game_plugin.dll`）

- 日期：2026-11-30
- 前置：T16（DLL 结构体检）、T01–T05（外围数据）、T12/T14（存档/枚举）
- 红线：只读静态分析；不启动 `fm.exe`、不附加调试器、不做脱壳/绕过
- 工具：`scripts/t17_anchor_scan.py`、`scripts/t17b_facade_calls.py`
- 产物：`out/module_map.json`、`out/facade_calls.json`

---

## 0. 先分清"黑盒"是哪一种

| 类型 | 特征 | 例子 | 打法 |
|---|---|---|---|
| **A. 规则不在数据里** | 表能读，但表怎么被用不知道 | CA→属性的分配、成长曲线、训练增益 | 静态定位 + 存档差分 |
| **B. 只有结果没有中间量** | 输入输出可见，过程不可见 | 比赛引擎的跑位/决策/实际 xG 计算 | 定位函数 + 事件流复算 |
| **C. 数据在但语义未知** | 字节有了，单位/轴不知道 | `ball_physics_22_0_5_0.bta` 的 7 张稀疏表 | 反查读取代码的索引顺序 |

三类都**不能只靠反汇编**。反汇编只回答"代码长什么样"，不回答"数值对不对"。

---

## 1. 核心：三源定标

```
        静态代码（本 DLL）          ← 提供结构、常量、分支
                ×
        输入数据（.jsb/.tac/.xml）  ← 提供已知量、量纲
                ×
        观测输出（存档 / .pkm）      ← 提供 oracle，唯一能证伪的东西
```

**没有 oracle 的逆向只是在猜。** 有 oracle，就可以把"读懂 300 MB"降级成"拟合一个公式"。

---

## 2. 五步闭环（每个机制都按这个跑）

1. **把问题写成可证伪的形式**
   ❌ "搞懂 CA/PA 怎么算"
   ✅ "同一 CA 下，速度属性的期望值是否随位置权重线性变化？斜率是多少？"
2. **定位函数**（四类锚点，见第 3 节）
3. **提常量与结构**：`.rodata` 浮点常量表、switch 跳转表、结构体偏移
4. **用 oracle 复算**：同球员不同 CA、同联赛多年、两次存档对比 → 回归
5. **收敛判定**：误差 ≤ 1 个最小刻度（属性是 1–20，就要求整数级吻合）才算打通；否则回第 3 步换假设

---

## 3. 四类锚点（按性价比排序，前两类本仓库已实跑）

### 3.1 `__FILE__` 锚 —— 最便宜，已产出

DLL 里 `assert`/日志把完整 native 路径塞进 `.data`，代码用 `lea r64,[rip+disp32]` 取址。

实测（`t17_anchor_scan.py`）：
- 183 条完整 native 源码路径（不是文件名，是**全路径**）
- 1,364 处引用 → **529 个函数 / 160 个模块**
- 覆盖最密的：`actual_comp.cpp` 62 个、`match_ball.cpp` 32、`league_stage.cpp` 26、`cup_stage.cpp` 20

顺带把原生源码树重建出来了：

```
C:\TeamCity\work\fm27-native\
├─ apps\game\plugin\generic\game_plugin_impl.cpp
├─ apps\game\libraries\game_simulation\generic\{main,match,engine,...}
└─ shared\libraries\si\
   ├─ sicomps\code\comp\*.cpp        （赛事/赛程/规则）
   ├─ match\simatch\generic\engine\*.cpp  （比赛引擎）
   └─ core\{sicore,sidistribution,simultiplayer,siservices}\...
```

结论：这个 DLL 是 `game_simulation + sicomps + simatch + sicore` 的**全量静态链接**，不是一个薄插件。

用法：`module_map.json` 里 `模块 → [函数 RVA]`，先按模块圈定区间，再在 IDA 里只分析这些区间。

### 3.2 接口调用链锚 —— 一步进引擎，已产出

141 KB 门面区（RVA `0x1D02B0–0x1F3730`）里 219 个接口函数，扫 `call rel32`：

- 2,709 条直接调用
- 1,745 条落在低地址引擎区（< 16 MB）
- **781 条直接落进 300 MB 引擎正文**（> 16 MB）
- 183 条是门面内部互调（399 个函数，含非导出辅助函数）

用法：`facade_calls.json` 给"接口 → 引擎函数 RVA"，想查某个对外能力（例如 `i_matches_get_ball_velocity`）实现落在哪，直接查表，不用全库搜索。

### 3.3 RTTI 虚表锚

1,325 条类型描述符（`db` 150、`sicore` 77、`sidistribution` 45、`simatch` 28…）。每个类型描述符前 8 字节是 vtable 起点，vtable 里是一串函数指针 → 一次拿到"这个类有哪些虚函数、地址在哪"。
适合：面向对象结构清晰的子系统（`db` 数据库层、`sidistribution` 商店/账号）。
不适合：模板化/内联严重的引擎核心（那部分没 RTTI）。

### 3.4 常量锚

从 `.jsb` 里已知的数值（例如 `momentum_weightings_data` 的 48 条规则、`player_ratings_data` 的 11 档乘数 1000/1200）反查代码：
- 整型：搜 `mov/cmp/add` 的 imm32
- 浮点：先在 `.rodata` 找 IEEE754 字节，再找 `lea`/`movss` 引用它的位置
命中即得到"处理这张表的函数"。这是唯一能把 `.jsb` 和 DLL 精确缝起来的手段。

---

## 4. 逐个黑盒的可行性

| 机制 | 原生锚点模块 | oracle | 难度 | 备注 |
|---|---|---|---|---|
| 球员生成（随机人） | `regeneration_manager.cpp`、`player.cpp` | 存档里的随机人属性集 | ★★★☆ | 样本量大，适合回归 |
| 成长/衰退 | `player.cpp` | 同球员跨赛季属性差 | ★★★★ | 受训练/年龄/伤病多重耦合 |
| **赛程生成** | `fixture_manager.cpp`、`league_fixture_plan.cpp`、`league_tv_date_scheduler.cpp` | 存档赛程 + 规则 XML | ★★☆ | **推荐入门**：输出是离散日期，误差可判定 |
| 比赛引擎 | `match.cpp`、`match_ball.cpp`、`pathing.cpp`、`match_player.cpp` | `.pkm`（T07 已解开容器） | ★★★★★ | 最难，但事件流可复算 |
| 转会/合同 AI | `transfer_rules.cpp`、`trade_manager.cpp` | 存档转会记录 | ★★★★ | 含随机与俱乐部策略 |
| 财政 | `ksa_money_helper.cpp`、`turkish_money_helper.cpp` | 存档财政页 | ★★★ | 国家特化逻辑是突破口 |
| 天气 | `weather_manager.cpp` | 存档/比赛环境 | ★★ | 小，适合练手 |
| 训练 | 训练 `.jsb` + `player.cpp` | 存档训练进度 | ★★★★ | 表已知，缺的是叠加顺序 |

---

## 5. 反模式（别这么干）

- ❌ 把 398 MB 直接丢 IDA 全量自动分析（跑很久，且 90% 结果没用）
- ❌ 从 `DllMain` 或 `i_game_plugin_initialise` 往下顺读（会掉进初始化/序列化的汪洋）
- ❌ 没有 oracle 就猜公式（典型后果：拟合出一个"看起来像"但边界全错的模型）
- ❌ 动态调试（红线，且导入表里有 `IsDebuggerPresent` / `NtQueryInformationThread` / 计时校验）

---

## 6. 建议的下一步

**从"赛程生成"切入**，理由：输出是离散日期集、存档里直接可比对、规则在 XML 里已知、模块锚点已定位（`fixture_manager.cpp` 8 个函数、`league_fixture_plan.cpp`）。跑通一次完整闭环（定位 → 提常量 → 复算 → 误差收敛），后面再啃比赛引擎就有模板了。

具体动作：
1. 从 `module_map.json` 取 `fixture_manager.cpp` 的 8 个函数 RVA
2. 在 IDA 里只加载这几段（配合 `.rodata` 常量），反编译成 C
3. 用一场真实存档的联赛赛程做输入，复算日期，对齐误差
4. 对齐后再看 `league_tv_date_scheduler.cpp`（电视转播日调整，是赛程的第二层）

---

## 7. 更优思路（重排优先级，2026-11-30 补）

上一版的默认假设是"黑盒 = 要去读 300 MB 汇编"。这个假设本身就是最大的成本项。按性价比重排：

### 7.1 第 0 步永远是"分类"，不是"逆向"

| 机制类型 | 判据 | 正确工具 | 反汇编占比 |
|---|---|---|---|
| 查表型 | 表已在 `.jsb`/`.bta` 解出 | 直接读表（已完成 295 张） | 0% |
| 统计型 | 输出可从存档批量取样 | 回归 / 分布拟合 | 5% |
| 真算法型 | 无表可查、无样本可拟合 | 反汇编 + 常量提取 | 100% |

实测：FM 的规则绝大多数是前两类。把"能拟合的"和"必须读代码的"分开，工作量能砍掉一大半。

### 7.2 主战场可能不在 `game_plugin.dll`，而在 C# 侧

`GameAssembly.dll` 是 IL2CPP 产物，**类型名、方法名、字段名、异常信息全在**，可读性比 300 MB 无符号 C++ 高一个数量级。实测托管侧（`global-metadata.dat`，20,024 类型 / 142,810 方法）里与机制直接相关的方法：

| 关键词 | 方法数 | 样例 |
|---|---:|---|
| `ability` | 33 | `get_Adaptability`、`TryCheckAvailability` |
| `potential` | 15 | **`get_PotentialFull`、`get_ActualHalfPotential`、`get_PotentialHalfEmpty`** |
| `rating` | 22 | `FormatPlayerRating`、`get_RatingBindingPath` |
| `fixture` | 16（类型 24 个） | `get_HumanFixtureTeam`、`get_CurrentManagerFixtureTeam` |
| `reputation` | 4 | **`CalculateTotalReputation`** |
| `transfer` | 14 | `get_TransferOffersOptions`、`TransferStylePropertyHandles` |

界面显示的计算经常在 C# 侧重复实现，甚至就是真算法。**先 C# 后 C++**，能用名字就不猜地址。
工具链：Il2CppDumper（导 dummy DLL + `script.json` 方法→地址）+ ILSpy/dnSpy 反编译，成本一小时。

### 7.3 版本差分：把 300 MB 缩成 3 MB

FM 每年引擎微调。拿到 24/25/26 任一版本的 `game_plugin.dll`（社区有），BinDiff / Diaphora 做二进制比对：
- 相同函数（≥95%）直接跳过
- 只分析"新增/改动"的函数，通常占总量的 1–5%
这是**唯一能把 30 万函数量级压到可读规模**的手段，且不需要任何符号。

### 7.4 `.pkm` 优先于反汇编

`.pkm` 是引擎的逐帧 I/O 记录 —— 等于免费的"内部状态 dump"：球位置、速度、事件、时间片全在里面。T07 已解开容器（4 组首发 XI、伤病字典、33 份内嵌战术），剩下的是事件流。
一旦事件流解出来，比赛引擎就从"黑盒"变成"有观测的黑盒"，很多结论可以**先验后证**：先用 pkm 反推规则，再拿反汇编确认。

### 7.5 断言字符串当语义字典

DLL 里 44,181 段可读字符串，除了 `.cpp` 还有大量 `assert`/日志格式串，往往直接写出变量名、单位、上下界（`"player %d CA %d > max %d"`）。先把这些格式串全量提出来建字典，比读代码快得多，且能直接告诉你"这个函数在检查什么不变量"。

### 7.6 模型提取（够用就好）

引擎本质是 if-else 树。用存档/编辑器造几千组输入输出，训一棵浅决策树或 GBDT，得到**近似规则**；再用反汇编只验证关键分裂点（阈值是多少、边界怎么处理）。
代价：只能近似，拿不到精确魔数。收益：当你只需要"预测"，不需要"复刻"时，这是成本最低的路。

### 7.7 官方编辑器 = 合法的对照实验台

`shared/data/editor.fmf` 在，游戏自带编辑器。改 CA/属性/联赛结构 → 跑一季 → 读存档，这就是**控制变量实验**，完全不需要碰内存或调试器。造样本的速度决定拟合路线的上限。

### 7.8 不建议的路

符号执行（300 MB 规模不可行）、对 DLL 做 fuzz（红线 + 反调试）、动态调试（`IsDebuggerPresent` + `NtQueryInformationThread` + 计时校验）、试图整体还原源码。

---

### 重排后的执行顺序

1. **第 0 周**：把所有待解机制按 7.1 分类，标出"其实不用逆向"的部分
2. **第 1 周**：C# 侧通读（Il2CppDumper + 反编译），先把 `PotentialFull` / `ActualHalfPotential` / `CalculateTotalReputation` 这类有名字的读完
3. **第 2 周**：`.pkm` 解事件流，比赛引擎转为"有观测"
4. **第 3 周**：只对剩下的"真算法"下钻 C++，用 T17 的锚点 + 版本差分聚焦
