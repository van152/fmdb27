# T34-05：主教练生涯、董事会与老板/收购逻辑审计

## 结论摘要

本轨道先审阅 T25–T29 总报告及 T26/T27 相关交付，再对现存证据作边界审计。**本次没有证据支持把招聘评分、解雇线或老板注资模型写成精确公式**；对应内容继续标为未解，不以 UI 文案、RTTI 类型名或离线数据库字段替代原生逻辑。交付 catalog 记录已确认的数据、出处和明确缺口。

## 已确认的主教练/职员数据

依据 `t26_staff_coaching_medical_logic`、`t27_coach_star_injury_morale_decomp` 的 DLL 静态分析与当时实机读取：职员对象 coaching 属性存储区为 `+0x10..+0x2B`（28 字节）；JPA/JPP raw 分别为 `+0x2C/+0x2D`；home/current/world reputation 分别为 `+0xD4/+0xD6/+0xD8`（u16）；CA/PA 为 `+0xDA/+0xDC`（i16）。既有报告的样本声望值域为 0–10000。这里是字段布局，不代表声望变化或主教练成长公式。

### 训练星级（不是执照或职业属性成长）

既有反汇编将 `0x3E6C070`（大小 `0x4AB`）定位为 `TRAINING_CATEGORY_DESCRIPTION_COACH_FORMATTER` 训练星级计算入口。函数读取训练类别并经 `0x512BD9C` 的 9 项跳转表分支，类别基分依次为 3003、3011、3019、3023、3027、3031、3035、3039、3303；之后进入 `0x0B37740` 阈值查找，取条目 `+0x0C` 的 u32 阈值和 `+0x20` 的 u8 星级，写入职员 `+0x20`。属性缺失哨兵会造成基分惩罚（0–3）。运行时阈值数组的完整数值没有随可复核来源交付，因此不声称已还原逐项阈值。该管线不能外推为教练执照加成、主教练成长或声望变化公式。

## 招聘、下课与信心

T27 既有报告明确指出 `JOB_CENTRE_MANAGER` 的主 vfunc `0x1014440` 是析构/清理路径，不是招聘候选人排序逻辑。它遍历并释放对象列表，引用共享全局 `0x586B5B8`；现存证据没有招聘评分业务函数地址、权重表或排序组合公式。对声望、战术理念、国籍/语言和奖杯的独立权重均**未证实**。

同理，未定位董事会信心跌破后的解雇门槛、连败计数/时间窗、目标失败判定时点或多条件优先级。T26 的董事会信心汇总函数 `0x21CBDD0` 有已报告公式：`w=(rating-1)*0.55/19+0.05`，`score=clamp(trunc(A*w)+trunc(B*(1-w)),1,1000)`，合并为 `0.6A'+0.4B'`。这是信心值的聚合，不是下课阈值，不可混为一谈。

## 老板性格、收购与注资

T27 `t27_job_security_takeover_backroom` 已确认 `BOARD_TAKEOVER_MANAGER` 单件历史全局 RVA `0x587C6F8`、主 vtable RVA `0x5091D68`；但其唯一主虚函数 `0x3715610` 是析构路径。既有报告明确把老板状态/类型枚举、收购触发条件、新注资概率、注资金额、换帅概率与关键业务偏移列为 `PENDING_LIVE_BINARY`。Foreground/Background Sugar Daddy 等候选类别只来自概念性名称列表，不能由此认定枚举值/字段标识。当前没有年度注资金额公式或收购触发概率的可信反汇编证据。

## 实机核验

本会话对用户指定 PID 29412 通过 broker 进行小范围只读读取。模块基址为 `0x7FF9BEDE0000`。全局地址 `base+0x586B868` 读出对象指针 `0x8248F93650`；再读对象首 qword 得到 vtable VA `0x7FF9C3C054D8`，换算 RVA 为 `0x4E254D8`，匹配 `JOB_CENTRE_MANAGER` 期望值。另读取 `base+0x587C6F8` 的 `BOARD_TAKEOVER_MANAGER` 全局、对象和 vtable，实测 vtable RVA `0x5091D68`，匹配期望值。两项是对象锚点验证，不表示招聘/解雇/收购行为本身已动态触发验证。

脚本 `verify_manager_owner_live.py` 本次结果 `all_pass=true`；验证包括 DLL 文件大小、`0x1014440` 静态反汇编特征、当前 PID 的 JOB_CENTRE_MANAGER 与 BOARD_TAKEOVER_MANAGER 二级指针/vtable 匹配。历史 PID 2436 的快照另见 T27 既有报告。没有尝试写入或调试。

可复核命令：

```bash
python scripts/t25_live_broker.py --pid 29412 read-rva 0x586B868 8
python scripts/t25_live_broker.py --pid 29412 read-va 0x8248F93650 8
python scripts/t25_live_broker.py --pid 29412 read-rva 0x587C6F8 8
python scripts/t25_re_toolkit.py disasm 0x1014440 --max 800
```

注意 `probe-vtable` 的参数是**全局变量的 VA**，不是 RVA。历史 PID 2436 结果见 `tracks/t27_job_security_takeover_backroom/out/verify_result.json`，其当时通过不构成本会话对 PID 29412 的复验。

## 明确未解项

1. 主教练属性和声望的生命周期成长/衰减、执照学习的增益与时序。
2. 俱乐部招聘经理的候选生成、评分维度、权重、裁剪及并列规则。
3. 董事会信心解雇阈值、短期连败和未达赛季目标的精确触发条件。
4. 老板类型字段/枚举、Foreground/Background Sugar Daddy 分类及稳健型字段标识。
5. 年度注资金额算法、收购触发概率及概率受声望/财务影响的方式。
6. 招聘/解雇/收购事件本身未在当前静态锚点验证中动态触发；虽已验证对象身份，行为模型仍需单独闭合。

完整字段与可证伪状态列于 `manager_board_owner_catalog.json`；可执行只读检查与汇总见 `verify_manager_owner_live.py`、`verify_result.json`。

## 深挖增补：信心评分 dispatcher、可重现数值内核及全量 live 分布

### 1. `0x21CBDD0` dispatcher 的新增反汇编证据

对 build 26797085 DLL 实际重新反汇编，函数区间 `0x21CBDD0..0x21CCE37`，长度 `0x1067`。入口有共享对象/初始化检查，随后循环七个槽位：`0x21CBFC1 cmp r12,7`。类别索引字节表 RVA `0x4F44034` 实读为 `00 01 03 04 07 0B 0E`；15 项相对跳转表 RVA `0x4F45154` 解码如下（相同目标保留为不同原始 case，不合并隐去）：

| index | 类别码 | case 目标 RVA | 注释 |
|---:|---:|---:|---|
|0|0|`0x21CBFED`|进入 `0x21B5A70` 评分调用分支|
|1|1|`0x21CC0A2`|进入 `0x21B8EB0` 评分调用分支|
|2|2|`0x21CBFBE`|跳过本轮后续评分计算|
|3|3|`0x21CC1ED`|进入 `0x21BC930`/`0x21BEAD0` 分支|
|4|4|`0x21CC2B4`|检查/组合若干状态数据|
|5|5|`0x21CBFBE`|skip|
|6|6|`0x21CBFBE`|skip|
|7|7|`0x21CC2DD`|另一路加权子分计算|
|8|8|`0x21CBFBE`|skip|
|9|9|`0x21CBFBE`|skip|
|10|10|`0x21CBFBE`|skip|
|11|11|`0x21CC023`|读两个 accessor 的返回值并混合|
|12|12|`0x21CBFBE`|skip|
|13|13|`0x21CBFBE`|skip|
|14|14|`0x21CC13D`|计数并平均对象列表数据|

真实 `movzx r15d,byte ptr [r12+0x4F44034]` 后以 `r15` 索引 jump table，说明循环索引与类别码不同。除 7 项映射外，跳表其余 8 case 均明确跳过。单凭这些类码/调用行为不能赋予“比赛/转会/财务”等业务名；对象 token 只显示 `confidence_subject_id`、`combined_confidence_score`、`confidence_score`、`club_linked_id`、`is_additional_manager`、`no_sacking`、`board_score`。因此仍不把 case 直接命名为用户列出的五大维度。

确定参与评分的二进制单精度常量与指令位置：`0.55f @ 0x4DFD140`、`19.0f @ 0x4DDA248`、`0.05f @ 0x4C5BFDC`、`100.0f @ 0x4C58A78`、`0.6f @ 0x4CBDC80`、`0.4f @ 0x4DDA288`、`1.0f @ 0x4C58A74`、`500.0f @ 0x4E216C8`。`0x21CC046..50` 对 rating 做 `(rating−1)*0.55/19 + 0.05`；`0x21CC313..34E` 对两个整型子分分别乘 `w` 与 `1−w`，`cvttss2si` 截断后相加，再按 `0x21CC350..369` clamp `[1,1000]`；组合值路径在 `0x21CC5D1..5E7` 对两个值分别乘 0.6/0.4 并分别转换截断再相加。精确舍入和截断已在 `reimpl_manager_board_owner.py` 用逐步 f32 舍入和 `math.trunc` 编码。注意 native 最终混合不是把两个项相加后统一四舍五入。

### 2. callee 深度与未闭合路径

已追加查看 `0x21B9910`（长度 `0x2319`）及其相关的 confidence dispatcher 调用；这是大量条件/权重分支，而不是一个简单 getter。dispatcher 中也出现 `0x21B5A70`、`0x21B8EB0`、`0x21BC650`、`0x21BEC00`、`0x21BC930`、`0x21BEAD0`、`0x21AF5B0`、`0x21B9910`、`0x21BBE00` 等 callee。`0x21B5A70`/`0x21B8EB0` 开头呈代码跳板/混淆式入口，工具识别到的 `.pdata` 单函数边界并不能安全当作普通函数体；`0x21B9910` 自身也有多种前置状态/日期/对象列表路径。尽管确定了跳表和常量，本增补**没有**把所有 callee 的对象字段语义、全部数据来源与状态分支闭合，故不得宣称还原了比赛/转会/财务/战术/更衣室每个子分公式或下课规则。

老板侧新增确认仍仅限 vtable 层：`BOARD_TAKEOVER_MANAGER` 主 vfunc `0x3715610`（size `0x153`）逐项释放 vector，调用释放 helper，切换 MANUAL_SINGLETON wrapper vtable；secondary `0x3715770` 调整 `rcx-8` 后进入析构；`0x36FE290` 是较大对象回调/业务函数候选，但本次只确认其确实有日期、全局玩家向量与随机数路径，没有证明为收购年度注资业务，也未提取/归属其 RNG 到 owner 金额公式；`0x7AEF00`、`0x7AEF10` 就是 `ret`。所以不能把 `0x36FE290` 当作完成的 owner 核心算法。

### 3. 全库只读扫描结果

新增 `reimpl_manager_board_owner.py --pid 29412 --scan-live`，使用官方 build profile 的数组 RVA，以 `t25_live_broker.connect_fm()` 只读通道逐一遍历对象指针与必要对象头/职员字段（不写内存、不 dump 全进程）。运行结果保存 `live_full_population.json`：

- 职员：20,719/20,719 可读；不可读/无效指针 0。虚表计数 `0x4EECF08:17104`、`0x50EAAE0:3613`、`0x4E2170C:2`。
- 俱乐部：19,064/19,064 可读；不可读/无效指针 0。虚表 `0x4E3C1C8:19060`、`0x5085808:4`。
- 当前进程 staff 字段取值 min/max：home/current/world rep `1..9468 / 9..9139 / 1..9226`；CA/PA `1..189 / 1..200`；JPA/JPP `1..100 / 1..100`。
- 对 `0x10..0x2B` 每个 byte 全量统计后发现若干偏移取值至 100（例如 `+0x1D`、`+0x2A`、`+0x2B`），因此不能将整段 28 字节一概视作 1–20 coaching attributes。原始布局报告中“连续块”描述应视为存储区，不是每个偏移的语义证明。

这是一轮全量分布/布局一致性核验，不是公式预测对比。增长公式没有可用于预测的 label/跨季前后配对，因此 MAE/RMSE/R² 不适用；招聘或收购概率也没有样本事件真值。没有人为造出误差指标或做伪造的“2–3轮逼近引擎精度”。

### 4. 复现与产物状态

```bash
python tracks/t34_manager_career_board_owner/out/reimpl_manager_board_owner.py --pid 29412 --scan-live --out tracks/t34_manager_career_board_owner/out/live_full_population.json
python tracks/t34_manager_career_board_owner/out/verify_manager_owner_live.py --pid 29412 --out tracks/t34_manager_career_board_owner/out/verify_result.json
```

本次完整 live run 在 `verify_result.json` 中以全量 20,719 staff/19,064 clubs 的 pointer-array scan 通过；`all_pass` 仅表示文件/代码锚点、对象 vtable、数量与完整可读性检查通过。它不表示未闭合状态机或注资逻辑“通过”。深挖产物包括 `reimpl_manager_board_owner.py`、`live_full_population.json`、本报告和 `verify_result.json`；剩余业务未解项继续在 catalog `unresolved` 下明确列出。
