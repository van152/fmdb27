# W5-05｜FM27 训练到属性暂存增量

FM27 Steam build `26797085`，`bin/game_plugin.dll`，406,938,072 B，ImageBase `0x180000000`，SHA-256 `4781439443abfb4b8197de03f1bed5b76063c862d014cfe01c5f54d83c9875ee`。下文代码和表地址均为 RVA。

## 结论与方法

[L3-静态反汇编确认] 已重实现九类训练字节到 54 项属性暂存增量的投影。以真值表、W4-10、W2-D1 和 W4-07 为基线，直接读取 DLL 业务指令和表，以独立定宽算术重放核验。

[待进一步动态验证] 课程和个体训练的最终成长权重、属性写回与 CA 预算、教练星级及负载和设施乘数仍未闭合。`exact_engine_closed=false`。

## 二进制证据与公式

[L3-静态反汇编确认] `0x2F1F3A3` 的 `e8 f8 be 7b fe` 调用训练核心 `0x16DB2A0`。`0x3776303` 的 `4d 8d 87 f4 01 00 00` 取得 `player+0x1F4`，`0x3776314` 的 `e8 67 7a 75 ff` 把九类缓冲交给 `0x2ECDD80`。`0x2ECDE66` 的 `4c 8d 05 4b 43 16 02` 引用 `0x50321B8` 的 9×19 字节表。每行首字节为项数，索引 `i` 对应球员 `+0x150+i` 及属性列 `i-15`。

[L3-静态反汇编确认] `v=0` 跳过整行，`v=-100` 贡献 `-20`。其他输入按下式计算，`id` 是 `0x2ECDDFF` 读取的有符号标识，`s8` 表示字节回绕，`trunc` 向零截断。

```text
r = id - 11 * trunc(id / 11)
d = r - 3 if v > 0 else 3 - r
q = trunc(s8(v + d) / 5)
```

[L3-静态反汇编确认] `0x2ECDDF0` 的 `3c 0f` 比较虚表槽 `+0x348` 的返回字节。返回量低于 15 时跳过类别 1。达到 15 时，其他类别遇到首个 `22 <= i <= 68` 且命中 `0x60000001AC09` 的第 `i-22` 位的成员，`0x2ECDF80` 的 `31 c9` 清零当前项及后续项贡献。重叠列按 8 位累加。下表列出系数为 1 的成员，其他列为 0。完整矩阵与列顺序见 `category_matrix`。

| 偏移 | 类别 | 虚表值 <15 | 虚表值 ≥15 |
|---|---|---|---|
| `+0x1F4` | physical | work_rate, acceleration, strength, stamina, pace, jumping_reach, balance, agility, natural_fitness | work_rate, acceleration, strength, stamina, pace, jumping_reach, balance, agility, natural_fitness |
| `+0x1F5` | goalkeeping | — | passing, vision, handling, aerial_reach, command_of_area, communication, kicking, throwing, anticipation, decisions, one_on_ones, positioning, reflexes, first_touch, technique, rushing_out, composure, concentration |
| `+0x1F6` | defending_tactical | positioning, aggression, concentration | aggression |
| `+0x1F7` | defending_technical | marking, tackling | marking, tackling |
| `+0x1F8` | possession_tactical | vision, anticipation, decisions, teamwork | — |
| `+0x1F9` | possession_technical | dribbling, heading, passing, first_touch, technique | dribbling |
| `+0x1FA` | attacking_tactical | off_the_ball, flair, composure | — |
| `+0x1FB` | attacking_technical | crossing, finishing, long_shots | crossing, finishing, long_shots |
| `+0x1FC` | set_pieces | penalty_taking, corners, long_throws, free_kicks | penalty_taking, corners, long_throws, free_kicks |

[L3-静态反汇编确认] 疲惫 `j` 位于 `+0x25A`，低于 251 时乘数为 1，其余按 float32 顺序执行 `1+((min(j,500)-250)/(-250))*0.4`。

## 快照与 CA/PA

[L4-真机动态实锤] Wave 2 两段排除已知扰动对象，Wave 4 使用自身基线。纳入 `shift=0`，按同进程指针配对并检查 `+0x294` 身份字段。各段两端的类别字节均在 `[-100,50]`，`pos0<14` 的类别 1 均为 `-100`。端点相同的球员仍可能经历区间内变化。

| 天数 | 配对 | CA 变化 | CA 差值范围 | PA 变化 | 属性字节变化 | 属性变化且九类端点相同 |
|---|---:|---:|---|---:|---:|---:|
| 8 | 13,316 | 870 | -4 至 9 | 0 | 2,628 | 400 |
| 33 | 13,324 | 4,276 | -4 至 9 | 0 | 12,193 | 1,999 |
| 46 | 13,314 | 4,763 | -8 至 17 | 0 | 12,600 | 1,997 |

[L4-真机动态实锤] 两名 CA 扰动对象干预后超过 PA，46 天后均等于 PA。W2-D1 两名双足干预对象 CA 保持稳定，其余属性原始字节分别净减 89 和 120。逐属性差值频数及年龄和 PA 余量分层见 `dynamics`。

[L3-静态反汇编确认] 类别投影后 `0x3776323` 调用 `0x2ECF040`。`0x37765EA`、`0x37765F9` 分别读 `+0x264` CA 和 `+0x266` PA。

[待进一步动态验证] 已确认 `/5` 量化暂存值。实际属性跨档、写回和不同年龄及 PA 余量下的 CA 预算尚缺原生单事件输出。

## 课程、个体训练与教练

[L4-真机动态实锤] T25 历史导出有 59 条活动 Session 和 62 项名称到 ID 映射。`session_inputs()` 提供门将、防守、中场、进攻单元的类别权重与目标属性。

[L3-静态反汇编确认] `0x1722948` 的 `48 8b 87 98 01 00 00` 读取球员 `+0x198`，`0x1722958` 的 `0f b6 40 06` 读取焦点记录 `+0x06`，随后检查 `0xFF`。`0x3E6C070` 构造教练描述，`0x3E6C32E` 委托 `0x36761B0`。`0x16C8530` 读取类别上下文，另一路读取俱乐部声望 `+0xA8`。

[L4-真机动态实锤] 3,000 条职员记录的五项冗余字段与 `+0x20..+0x5F` 原始字节对照 15,000 次，误差均为 0。原生星级标签为 0，误差不可估计。

[待进一步动态验证] Session 与单元、Additional Focus、Position Role Training 到最终属性的权重，以及 DDM 和专项教练评分、1–5 星阈值、工作负载和设施乘数仍待闭合。对应 API 抛出 `NotImplementedError`。

## 旧结论纠偏

[已证伪旧结论] `+0x1F4` 为九个有符号训练字节的基址，真实身价在 `+0x234`。外场类别 1 的原始值为 `0x9C`。疲惫阈值 `0xFB` 用 32 位立即数编码，对应 251。

## 复现与验收

```powershell
py -3.14 -B reimpl_training_full.py
py -3.14 -B verify_w5_05.py
```

[L3-静态反汇编确认] 23 处机器码锚点和 125,028 组算术重放。逐组最大绝对误差频数为 `{'0': 125028}`。制品检查 11/11 通过。
