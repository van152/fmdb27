# W5-32｜FM27 与 FM24 的 AI 选人、轮换与出场时间承诺

[L3-静态反汇编确认] 两代均定位到 `select_squad_of_players`，并确认该例程使用相同的槽位输出哨兵。FM27 还复现了选人后的分数导出分支与 `Nrot` 数据读写。

[待进一步动态验证] 完整引擎尚未闭合。`verification.json` 的 `all_pass` 和 `artifact_verification_pass` 对应本报告已声明的构建、指令与交付校验。`exact_engine_closed` 记录完整引擎的覆盖状态。

## 构建与地址

[L3-静态反汇编确认] 输入是 `bin/game_plugin.dll`（FM27）和 `bin/fm24/fm.exe`（FM24）。两版地址均为未加镜像基址的 RVA，FM24 选人指令位于 `.sdata`。构建大小与镜像基址采用 `docs/TRUTH_TABLE.md` A 段。验证器按固定顺序散列允许的节名、映射元数据和原始字节，拒绝与 `.arch` 载荷重叠的读取。`sha256_allowed_sections` 采用独立散列口径。

## 1. 首发与替补选人

| 环节 | FM27 RVA | FM24 RVA | 证据 |
|---|---|---|---|
| 选人入口 | `0x399F490` | `0x4C3E950` | [L3-静态反汇编确认] 异常目录给出边界。FM27 `0x39A455C`、`0x39A4563` 分别引用 `select_squad.cpp`、`static SQUAD_SELECTOR::select_squad_of_players`。FM24 对应 `0x4C4317D`、`0x4C43184`。 |
| 直接调用样本 | `0x39A1956` 递归，另有 12 条外部调用 | `0x4C406CD` 递归，另有 12 条外部调用 | [L3-静态反汇编确认] 两版共 26 条 `call rel32` 地址与目标纳入验证，具体 RVA 见验证结果。调用用途需逐一追踪。 |
| 槽记录步长 | `0x39A0A28`、`0x39A0A2C` | `0x4C3F9C8`、`0x4C3F9CC` | [L3-静态反汇编确认] 槽记录及 `int32` 输出数组分别以 `0x1C` 和 4 字节推进。 |
| 槽输出哨兵 | `0x39A0B74` | `0x4C3FAA4` | [L3-静态反汇编确认] 两版 `mov eax, 0xFFF0B0BB`，即有符号 `-1,003,333`。FM24 在 `0x4C3FAA9` 写入输出数组。 |
| 名单规则检查 | `0x39A58B0` | 未映射 | [L3-静态反汇编确认] FM27 从 `0x39A3218`、`0x39A40CE`、`0x39A4776` 调用；被调范围含 `SQUAD_SELECTOR::check_squad_selection_rules` 源码签名引用，签名含 `TEAM_PICKING_STYLE`、`SSOP_FLAGS` 与 `WEIGHTS_DATA_VERSION`。 |

[L3-静态反汇编确认] FM27 已选槽位在启用分数输出时，`0x39A0A96` 的 `jbe` 处理无符号索引大于或等于边界，`0x39A0AAA` 后的 `je` 处理记录标记为零。这两个分支都选取哨兵。其余情况从标记地址减 7 读取 `int32`，随后在 `0x39A0AC1` 写入结果数组。`fm27_selected_slot_score` 从这一导出边界开始。

[待进一步动态验证] 评分生产者尚未与 CA/`pos15`、Condition、Sharpness、Form、Morale、年龄/PA、身价/声望、红黄牌与停赛接通。真值表中的对象布局提供字段定位依据。两代权重、首发与替补排序、冲突解决及补位优先序仍待确认。

## 2. `Nrot`、赛程及梯队

[L3-静态反汇编确认] FM27 `0x1866D4E` 匹配 FourCC `Nrot`，`0x1866D5B` 对 `[RBX-0xD9]` 执行 `movsx`。写分支 `0x18635AB → 0x186492A` 的虚调用返回 `AL`，`0x1864936–0x186494B` 按有符号字节比较，将数值限制在 1–20 后写回 `[RDI-0xD9]`。`0x2FA4908–0x2FA4918` 匹配内部 FourCC `NDsr`，从另一基址的 `+0x1F` 符号扩展读取。校验分别穷举读取和钳位的 256 种原始字节。

[L4-真机动态实锤] W3-A2 已采集 3,000 名 FM27 职员。以采集指针 `+0x27` 观察，`Nrot` 范围 1–20，中位 11，均值 10.472。本轨只复核该采样结果，原生 AI 首发配对决策新增样本为 0。详见 `wave3/w3_a2_oi_ai_counter_tactics/REPORT.md` 第 3 节。

[L3-静态反汇编确认] FM24 的 `Squad Rotation` 字符串位于 `0x5A569CE`，`0x2320CC2` 有 RIP 引用。

[待进一步动态验证] 两版均未证实 `Nrot` 进入赛程间隔、赛事重要度、轮换人数、休息条件或 U21 提拔门槛的因果链。属性的 1–20 范围无法换算为轮换人数。

## 3. Agreed Playing Time 与不满

[L3-静态反汇编确认] FM27 `0x1203A5` 引用 `simatchshared::TSF_AGREED_PLAYING_TIME`，`0x2559BA3` 读取 `expected_playing_time` 所在字符串块。FM24 `0x27A8ADB` 引用 `PERSON_PC_ITEM_TSF_AGREED_PLAYING_TIME`。FM24 `0x1E735D`、`0x1E756D` 分别引用 `PLAYING_TIME_HAPPINESS_WIDGET`、`PLAYING_TIME_EXPECTATIONS_WIDGET`，后续 `0x1E7364`、`0x1E7574` 的 FourCC 为 `PTHw`、`PTEw`。

[待进一步动态验证] Star Player 至 Breakthrough Prospect 的档位枚举、各档首发和出场期望、替补分钟权重、比赛数或天数窗口及豁免、抱怨与要求转会的阈值均缺少判定指令证据。80% 与 50% 仍是任务书中的假设。已确认的选人哨兵可以跨代对照，出场时间常数尚无可复核的代际对照。

## 复现

在本目录运行 `py -3.14 -B verify_w5_32.py`。脚本检查二进制身份、直接调用、跳转与局部重实现，复核所引用的 W3-A2 数据，并生成 `verification.json`。`reimpl_ai_selection_rotation.py` 可直接导入。
