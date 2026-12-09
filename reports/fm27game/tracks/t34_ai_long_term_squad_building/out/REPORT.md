# T34-06 深挖补充：跨赛季建队、转会目标与俱乐部财务危机

**Build** FM27 Steam 26797085；模块 `game_plugin.dll`，SizeOfImage `0x1849A000`。**本轮状态：部分深入，业务级完整链条未还原。** 本文只把能由二进制指令/已完成轨道支撑的部分作为结论；没有把 RTTI 名称猜成规则，也没有声称具备全库精度。

## 1. 本轮新增静态定位与指令证据

### 1.1 `CLUB_SQUAD_NEEDS_STRENGTHENING_RULE`

RTTI 查询定位类型描述符 `0x5828ED0`、vtable `0x4E72628`，两个 vfunc 槽指向 `0x15F3890`、`0x3E0E590`。`0x15F3890` 是跳板，跳至 `0x0C1B7880`；后者指令仅检查 `edx`，非零时以 `edx=0x10` 调用分配/处理 helper，返回原对象。`0x3E0E590` 则：从 `rdx+4` 取 byte 传给 `0x428E3E0`，成功且输出对象非空时调用 `0x2541450`，返回值按 `cmp eax,1; mov al,2; sbb al,0` 映射；否则返回 0。**这只还原了一个规则类型的薄包装与调用关系，不能据此认定是位置需求分数，也没有得出目标人数或 CA/PA 门槛。**

### 1.2 Squad-strengthening predicate 的可见枚举循环

`0x3E3EB70` 反汇编：

```asm
mov edi,1
movabs rbx,0x30038000182000b7
loop: lea rax,[rdi-6]
      cmp rax,0x3d
      ja  next
      bt  rbx,rax
      jae next
      mov edx,edi
      call 0x3E38FB0
      cmp al,2
      je  return_1
next: inc rdi
      cmp rdi,0x54
      jne loop
return_2: mov al,2
return_1: ... ret
```

由此可精确确认：循环索引 `i=1..83`；只有 `i-6` 在 `[0,61]` 且 `0x30038000182000B7` 对应 bit 为 1 时才调用 `0x3E38FB0`；任一调用返回 `AL=2` 则返回 1，否则遍历完返回 2。对应枚举值由机器码直接筛得：`[6,7,8,10,11,13,27,33,34,53,54,55,66,67]`。这不是已经命名的游戏位置枚举；具体 case 语义仍未知。

`0x3E38FB0` 的可见逻辑：调用 `0x3E38F20` 获得对象；若对象 `+0x2F` 非零则返回 0；依记录 byte `+0x3B` / `+0x53` 的高位标记选择 `+0x38` 或 `+0x50` 子结构；通过 `0xB8FD20`、`0x4C35160`、对象虚函数 `+0x6A0`、`0xF71210` 逐步解析数据；之后遍历指针列表，并比较元素 `+0x43` 与传入枚举 byte，且仅接受元素 `+0x38` 为非负者，命中返回 2，否则返回 1 或 0（分支依赖）。该 leaf 的资源/对象结构语义未闭合，不能映射成球员年龄或 CA/PA 规则。

实现边界：`reimpl_ai_squad_building.py` 只精确复现可证的 `0x3E3EB70` 位掩码遍历及其返回折叠；下层 predicate 通过显式输入传入，不伪造其业务含义。

### 1.3 TARGET_DATA 候选评估器边界

既有 T28 报告定位 `0xED23F0`（`.pdata` 函数范围 `0xED23F0..0xEDAFFC`，约 `0x8C0C` 字节），内含目标集合清理/迭代、调用间接比较器和多个生命周期分支。新查看入口的真实指令包含：

- `0xED2449` 读取全局 `0x586B5B8`；
- `0xED2469` 比较集合标志，`0xED2477` 由 begin/end 求元素数；
- `0xED2483..0xED248A` 取目标指针并空指针检查；
- `0xED248C` 读取 `[rdi+0x78]`；`0xED2492` 将 `rdi+0x20` 传给间接函数 `[0x52CDD40]`；
- `0xED249C` 检查 `[rdi+0x48] == 1`；`0xED24A2` 对 `[rdi+0x40]` 做原子引用计数递减；`0xED24A8` 检查 `[rdi+0x61] == 1`，满足时调用 `0x5B80`。

这些指令证明目标容器遍历/比较/引用生命周期行为；不能证明 `[+0x78]` 是可比较的 CA 或引援评分，更不能推出竞价上限。T28 原报告中的 TARGET_DATA 池摘要和字段解释有些为探索性推断，本轮不提升其证据等级。

### 1.4 Administration 与 points deduction

静态 RTTI 可搜到 `CLUB_CLOSE_TO_ADMINISTRATION`、`ADMINISTRATOR_RELEASES_PLAYERS_NEWS`、`LEAGUE_FATE_ACTION_TEAM_POINTS_DEDUCTED`、`LEAGUE_POINTS_DEDUCTED_NEWS`。它们证明类型存在，不证明它们参与可执行的金融状态机，也未定位托管阈值、扣分数值或禁令期限。第一轮 Finance Manager 与 Transfer Manager 全局槽实时非空也只是对象存活证明。

## 2. 既有可复用逻辑与明确区隔

- T26-03：team-picker 入口 `0x1200F0`，TSF 因子含 `TSF_CA`、`TSF_PA`、`TSF_YOUNG_PLAYERS`、`TSF_CONDITION`、`TSF_AGREED_PLAYING_TIME`；其报告已说明精确权重未完整反编译。它是比赛阵容选择因子，不应等同于跨赛季 squad planner。
- T26-01：财务对象 `CLUB_FINANCE`/`CLUB_FINANCE_BASE` vtable、余额/预算字段已验证；财务字段不是托管规则本身。
- T28：TARGET_DATA 池 header 在旧 PID 2436 快照中标为 151,811 used。该快照不能代替当前 PID 29412 的 151,811 条逐记录实机核验，也不能用作算法精度对照集。

## 3. Python 实现和测试范围

`reimpl_ai_squad_building.py` 复现位掩码筛选及“任一 predicate 返回 2 即返回 1，否则返回 2”的明确机器码行为。没有 CA/PA、转会报价、工资总包、出售/外租或托管公式，因此不输出 MAE/RMSE/R²：不存在可比的已证标签/原生结果。把业务模拟误差报告为零会是伪造。

## 4. 验证及迭代记录

- 静态核验：对 `0x3E0E590`、`0x3E3EB60`、`0x3E38FB0`、`0x2541450` 和 `0xED23F0` 做了实际工具反汇编；RTTI 核验 squad-strengthening、transfer-target、administration、扣分相关类型。
- 实时验证：既有 verify 检查 3/3 PASS（PID 29412 上 Finance Manager/Transfer Manager 全局槽非空、date=`0x07EB0131`）。这不检查该规则函数的实时结果。
- Python 验证：`reimpl_ai_squad_building.py` 可自行运行；其位掩码位数应为 14，遍历范围为 1..83。无业务结果回测，故不宣称已迭代至原生精度。
- 未完成：按用户所要求的大规模目标数据/俱乐部全库算法回测、异常值迭代、完整 callee depth 链、所有枚举语义与 administration 状态机。缺少已知的规划器完整入口、函数语义与可观测结果标签时，强行完成会造成不可核验的猜测。

## 5. 安全

只读静态 PE 分析与只读 broker；无调试器、断点、线程挂起、内存写入或全进程 dump。