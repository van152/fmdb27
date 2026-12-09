# FM27 医疗团队、运动科学与伤病恢复逻辑：原生 DLL 逆向报告

## 1. 摘要与边界

目标为 Steam build **26797085** 的 `game_plugin.dll`（`SizeOfImage=0x1849A000`，preferred image base `0x180000000`）。本报告只讨论 DLL 静态逻辑及经授权的只读实机读取；不涉及存档/数据库格式、UI实现或应用封装。实机核验使用唯一批准通道 `scripts/t25_live_broker.py` 的 `read-rva` / `read-va`，无调试器、断点、写内存或 dump。

已能闭合的内容包括：职员属性字段与俱乐部医疗名单布局；队医/运动科学候选打分的主要定点算术；伤病更新中恢复日数的字段写入、4.5 分支、日期 getter/setter 的调用关系；几个可验证的浮点常数。仍未闭合伤病概率的完整输入链、旧伤复发、注射风险、设施曲线及货币 ROI。因此 `reimpl_medical_sports_science.py` 是可运行的**已证实算术片段**，不是完整 1:1 日常伤病模拟器；验证结果保留未通过项，绝不把局部重构宣称为完整 ROI 公式。

## 2. 二进制、实机及证据

- 模块文件：`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`
- 模块基址：本次只读进程 PID 29412，`0x7ff9bede0000`；当前存档日期会变化，不将其硬编码为逻辑常量。
- 静态工具：`scripts/t25_re_toolkit.py`（pdata 函数边界、反汇编、xrefs、常量读取）；反汇编文本收录在本目录 `out/disasm/`。
- 实机工具：`scripts/t25_live_broker.py`；执行权限只请求 `PROCESS_VM_READ | PROCESS_QUERY_INFORMATION`，单读上限 16 MiB。
- 布局：`<work-root>\fmrte\fmrte2.0\profiles\fm27\layout.toml` 和 `steam-26797085.toml`。
- 实机数组：players 32,886；staff 20,722；clubs 19,064；manager singleton `0x586F868` 可读。实测 globals/数组值详见 `verify_result.json`。

所有地址均为 **RVA**，除非特别标注。PE image base 与当前加载基址不同不影响 RVA 解释。

## 3. 关键对象字段

| 对象 | 偏移 | 含义与证据 |
|---|---:|---|
| club | `+0x60` | medical staff `(begin,end,capacity)` 指针三元组，8-byte 指针成员；布局文件注释及 `0x11D7AC0`/`0x11D8150` 遍历均相符 |
| club | `+0x78` | coaching staff 三元组；此处非医疗名单 |
| staff | `+0x30` | physiotherapy 原始属性 |
| staff | `+0x2E` | people management 原始属性 |
| staff | `+0x3F` | sports science 原始属性 |
| staff | `+0xDA` | CA 字段（unsigned word 读取，代码中按有符号符号扩展/右移处理） |
| staff | `+0x1A8` | contract 指针 |
| player | `+0x18F` | injury proneness |
| player | `+0x191` | natural fitness |
| player | `+0x258` | match sharpness |
| player | `+0x25A` | jadedness |
| player | `+0x25C` | condition |
| player | `+0x26C` | morale |
| player | `+0xF8` | injury record 指针 |
| injury | `+0x08/+0x18` | injury kind / associated team |
| injury | `+0x20` | started packed date |
| injury | `+0x28/+0x2A` | longest / shortest recovery days (u16) |
| injury | `+0x33` | duration split 的附加 ratio byte |

职员属性在实机抽样值域合法（0..100），staff 主 vtable RVA 样本为 `0x4EECF08`，派生 vtable 可见 `0x50EAAE0`。UI 的星级换算属于显示逻辑；这里按 native 函数实际使用的原始字段讨论。

## 4. 函数与调用关系

### 4.1 `0x2F09930` -> `0x2F1F1A0`

`0x2F09930`（长度 `0x8F77`）是 INJURY_MANAGER 每日 tick 候选，遍历经理内部记录、日期并调用 `0x2F1F1A0`（多处调用，如 `0x2F0B256`）。manager RTTI 描述符 RVA `0x584D100`，主 vtable `0x5035848`，单例全局 `0x586F868`。tick 的大段上下文与分支尚未逐一闭合，故主日常调用身份是高可信候选，不据此宣称所有路径已经恢复。

### 4.2 `0x2F1F1A0`：每日伤病更新

长度 `0xA25F`；入口受 `[0x0587919A] == 1` 门禁控制。函数读取 `natural_fitness`，在恢复计算中两次调用 `0x2F36F40`（`0x2F1F94A`、`0x2F1FAD6`），并把返回值用于后续状态/持续时间计算。对 injury record 的主要写点：

1. `0x2F1FDA7..0x2F1FDD0` 写 `longest` (`+0x28`) 和 `shortest` (`+0x2A`)。shortest 初值路径读取 `[r15+0x70]` 的 signed byte，按 `value/100 * longest` 转换并截断写 u16。
2. `0x2F1FDE2..0x2F1FE17` 在 duration `>=14` 的路径以 f32 `4.5`（常量 RVA `0x04DDA254`）生成候选减少量，再调用 `0x305EE10` 更新日期相关值。
3. `0x2F1FE41..0x2F1FE84` 分别调用 `0x305E560` 和 `0x305EE10`，两结果相加达到 14 时，以 `0x4925` 定点乘数生成 ratio；把 `7*ratio` 写到 `+0x28/+0x2A`，ratio byte 写到 `+0x33`。日期按 packed day/year 表示，跨年使用 365 天回绕处理。
4. 函数还读取 `injury_proneness`、`natural_fitness`、sharpness、jadedness、condition 等字段；单凭这些读取不能推导概率系数。`0x2F1F1A0` 的调用参数 `r8/r9` 涉及从上游上下文带入的数据，并非已证明为直接职员列表指针。

`0x305E560`（`0x8B0`）和 `0x305EE10`（`0x5B1`）是日期/恢复值 getter/setter 候选，读写 `injury+0x33` 相关状态，包含 packed date 解码与 365 日历回绕。它们仍需要更多独立输入输出对照才能给出完整高层语义。

### 4.3 `0x2F36F40`：伤病上下文调整 helper

长度 `0xA88`；传入的 `r14`（本函数从 `r14+0xDA/+0x30/+0x2E` 取值）提供 staff CA、physio、people management；player 的 injury proneness (`+0x18F`) 与 natural fitness (`+0x191`) 另在函数后段读取。该函数也大量访问 injury-kind/context 信息并更新 TLS 随机状态，因此下列技能表达式只是其中一个可解释分量：

- `raw/5` 用 `imul 0x6667; add 0xCCCE; sar 17` 和符号校正实现，再 clamp `[2,20]`。
- `physioStars*4 + peopleManagementStars`。
- CA word 先以符号校正后算术右移 1；和加权技能相乘，再用 `0x51EB851F` 的 signed fixed-point 序列除以 100，clamp `[2,70]`。
- `100 - clampedValue` 转为 f32，后续与伤病/类型/上下文相关数值结合。此分量不等于已经证明的“伤病概率百分比”。
- 在 `0x2F37911..0x2F3793C`，`(100 - CA/2)/100 * 0.15 + 0.9`（0.15 RVA `0x04C5ED60`，0.9 RVA `0x04DFD068`）乘一个上下文 signed word。该局部算式已由指令闭合，具体业务名和作用对象仍标为未决。

### 4.4 医疗名单选择器 `0x11D7AC0`

长度 `0x690`。遍历 `[club+0x60]` 列表，并先后应用岗位/合同及其他上下文筛选。一个可见路径对每名候选计算 CA 与 physio/people-management 权重，选择最高技能分候选；函数返回员工指针或空值。另一条分支也读取相同字段。常量的机器级说明：`0x6667` 为除 5 习惯用法，`0x51EB851F` 为除 100 的 fixed-point 习惯用法。由于此函数有多个 job/context 分支，不能简单说所有医疗人员都参与所有伤病的计算。

### 4.5 运动科学名单选择器 `0x11D8150`

长度 `0x61F`。同样遍历 club medical staff list，角色筛选经 `0x2499100` 等 helper，核心分数路径在 `0x11D8220..0x11D8293`：sports science raw `+0x3F` 转星级并 clamp 2..20，乘 5，再乘 signed `CA/2`，除 100；函数据此记录最佳候选。它证明运动科学能力可参与候选排序，但没有证明该分数直接乘入 `0x2F1F1A0` 伤病率。

### 4.6 `0x2F2C5A0` 与评分 thunk

`0x2F2C5A0` 长度 `0xD7C`，处理 `rdi+0x38..0x40` 的候选列表，调用 `0x2F2D3B0`，返回 float 与 `2.5` (`0x04C609BC`) / `1.5` (`0x04C83E10`) 比较并分流到不同容器。这是人员/职能评分或汇总候选，不是已隔离的伤病风险公式。

`0x2F2D3B0` 的 RVA 实际只是 thunk：首条指令跳转到 `0x125519F0`。评分主体从 Injury Manager 的 `0x2F2D980`、`0x12556AA0` 等 helper 取分，接着可乘 1.1 (`0x04C5D400`) 或 1.2 (`0x04C5BFE0`)，并与 1.5 比较；经理/俱乐部上下文含义还未完全归属。不得把 2.5/1.5 当成医疗ROI或概率常量。

## 5. 已核验常量与未归因常量

| RVA / 值 | 证据与限制 |
|---|---|
| `0x04DDA254 = 4.5f` | `0x2F1F1A0` 的 `divss`，恢复持续时间长分支 |
| `0x04C58A78 = 100.0f` | 除数/比例基数，多个路径使用 |
| `0x04C5ED60 = 0.15f` | `0x2F36F40` 恢复上下文 float 算式 |
| `0x04DFD068 = 0.9f` | 同上，`addss` 常量 |
| `0x04C609BC = 2.5f`、`0x04C83E10 = 1.5f` | `0x2F2C5A0` 评分门槛 |
| `0x04DFEF00 = 30.44f`、`0x03497890 = 8.8469925f`、`0x04DFA0A8 = 0.8f` | 存在于扫描到的代码/常量中，未证明为特定伤病公式，不作业务归属 |
| `0x5851F42D4C957F2D` | TLS RNG 更新乘数；thread state 可见 `+0x850/+0x858/+0x860`，门禁 `+0x868`。精确 RNG 分布与调用顺序未完全模拟 |

## 6. 尚未闭合（UNRESOLVED）

1. 医疗/运动科学人数、技能聚合是否、以及如何进入“新伤”概率；尚未找到一条完整从俱乐部名单至概率返回值的闭合数据流。
2. `0x2F36F40` 的 injury-kind、负荷、状态、随机数与参数分支没有整体符号化；其返回值不是只由已展示 staff 因子决定。
3. 训练与比赛负荷 -> injury probability 的系数链、旧伤独立复发增量未定位。
4. 注射止痛针风险增量未定位。RTTI 确有 `PHYSIO_CONCERN_AT_INJECTIONS_NEWS_ITEM` 和 `REQUEST_PHYSIO_REPORT_ACTION`，但它们并不自动证明风险公式。
5. club training/facilities (`club_info+0x120`) 的医疗恢复曲线未定位。属性偏移读取扫描含有大量无关代码，不能以常量共现推断设施加成。
6. 伤病恢复 ETA 日历 helper 的全部边界/编码语义未独立确认。
7. 不存在已证明的“聘用一位员工可节省多少钱/积分”计算；无可报告的定量 ROI 公式。

## 7. 重实现与验证结果

`reimpl_medical_sports_science.py` 对 signed raw->stars、候选效率 score、局部恢复乘数及恢复日数分支实现可运行代码和 smoke tests，并在完整 tick API 上显式抛出 `NotImplementedError`，避免把未知值编成公式。

`verify_medical_roi_live.py` 以只读 broker 检查当前日期、三个数组结构、职员抽样属性/vtable、俱乐部医疗名单、manager/pool globals 和球员伤病记录。真实结果见 `verify_result.json`；其中包括一个明确失败的完整公式闭合项。即便所有内存布局检查通过，`all_pass` 仍应为 `false`，除非真正补闭所有逻辑，不能据验证脚本的结构检查宣称逻辑正确。

## 8. 复现材料索引

- `out/disasm/0x2F1F1A0_injury_daily.txt`
- `out/disasm/0x2F36F40_injury_severity_physio.txt`
- `out/disasm/0x11D8150_sports_science_best.txt`
- `out/disasm/0x2F2C5A0_medical_dept_audit.txt`
- `out/disasm/0x125519F0_physio_score_real.txt`
- `out/disasm/0x2F33A40.txt`、`0x2F34DA0.txt`
- 机器可读函数、布局、常数及 unresolved 项：`medical_sports_science_catalog.json`
