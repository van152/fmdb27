# T36-05 训话 / 发布会交互矩阵：本轮直接反汇编更新

## 本轮实际执行
在目标 DLL 路径由 `scripts/t25_re_toolkit.py` 直接运行 RTTI vtable 解析和定点反汇编；未只依赖旧报告。分析范围限定于相关 RVA 与目标函数，不扫描全 `.text`。

落盘原始工具输出：
- `vtable_team_talk_manager.json`、`vtable_press_conference_manager.json`、`vtable_media_manager.json`
- `disasm_teamtalk_2b58450.txt`（目录调度器）、`disasm_morale_2511cf0_full.txt`（全函数）、`disasm_sub_11c7c40.txt`、`disasm_sub_12a70c0.txt`
- `disasm_media_2131cc0_full.txt`、`disasm_media_213b2d0.txt`、`disasm_media_213b430.txt`、`disasm_pressconf_2956500.txt`

## vtable 解析与管理器函数
`vtable` 子命令结果：

| RTTI | TD RVA | 主 vtable | 次 vtable | 核心相关 vfunc |
|---|---:|---:|---:|---|
| `.?AVTEAM_TALK_MANAGER@@` | `0x5848B10` | `0x4FA5B28` | `0x4FA5B38` (offset 8) | `0x2B58450` |
| `.?AVPRESS_CONFERENCE_MANAGER@@` | `0x58486F0` | `0x4F97560` | `0x4F97578` (offset 8) | `0x2956500` |
| `.?AVMEDIA_MANAGER@@` | `0x5843420` | `0x4F3F2A0` | `0x4F3F2B8` (offset 8) | `0x2131CC0`；offset-24 vtable `0x4F3F2E8` 还含 `0x213B2D0/0x213B430/0x213C800/0x213CEB0` |

三个管理器的上述函数均通过 toolkit 的 `.pdata` 绑定到有效函数范围并反汇编。`0x2B58450` 是日期/条目调度路径；`0x2956500` 处理发布会记录集合和日期数据；`0x2131CC0` 是媒体关系/响应路径，入口检查 `GMT `、功能标志及第二标志。媒体辅助虚函数 `0x213B2D0` 与 `0x213B430` 也有定点反汇编文件，但没有据此推导未经证实的 tone 数值表。

## 新确认：单球员反应入口及 kind 位图
直接反汇编 `0x01254810`（函数长度 `0x219`）和其上游 `0x011C7C40`（长度 `0x887`）：
- `0x01254810` 入口要求 `[rcx+0x28] == 0x2C`，`[rcx+0x2F] == 0`，且 `[rcx+0x30]` 非空；随后检查 interaction/context 对象。
- selector 记录读取 `[record+0x30]`，限制 `kind <= 0x14`，并使用位图 `0x1001F0` 的 `BT` 测试。该位图对应数值 kind **4、5、6、7、8、20**。
- 同样的位图与 kind 字段也出现在 caller `0x011C7C40`。代码证明这些是参与此 dispatch 分支的数值类别；目前没有足够证据把这些数值命名为“挥拳/叉腰/扔水瓶/鼓励/平静/质疑”中的任何一个。T36 JSON 和 Python 中仅暴露数值位图，不编造标签。
- `0x012A70C0` 是被调用的有效性/可用性谓词路径，检查多个状态位、字段及一个额外子函数；它不是已证实的情绪增量计算器。

## TEAM_TALK 日期 gate 精确片段
对 `0x2B58450` 开头反汇编逐条翻译并在 `reimpl_teamtalk_interaction.py` 实现日期 gate：
- 从 base year（global `0x58268E2`，当前证据为 1900）计算自 1600 年起天数，含 Gregorian `y//4 - y//100 + y//400` 修正，并加当前日序。
- `base_year * 0x5C29` 取低 16 位，与 `0xA3E` 比较后选择掩码 `0xF` 或 `3`；掩码与 base-year 做 `==1` 比较，结果决定加 `-1/-2` 的日偏移；最终余数条件为 5（反汇编 RVA `0x2B584F3..0x2B58557`）。
- Python API `teamtalk_schedule_gate(year, doy)` 只模型此日历 gate；对 2027-d305 返回 false。这个 gate **不是**选项 ID 判定，也不产生士气/自信/压力变化。

## 士气函数与常数：取得的证据及其边界
`0x2511CF0` 完整边界为 `0x2511CF0..0x251A20F`，长度 `0x851F`。在 `0x2511FC4..0x2512005` 加载 100、0.3、0.1、0.5、6.5、90、0.2 及全位掩码；之后大量分支/计算服务于此函数多个任务。不能仅凭常数加载就把它们认定为训话选项的收益乘数。函数确实调用 `0x01254810`（例如 call site `0x2511209C`），但仍需闭合 player/context 参数含义及动作数据写入链。

函数中还能找到其它浮点常量（例如 `1.1`、`9.5`、`6.8`、`0.02`、`0.03`、`2.5`、`5`、`0.5`、`3`、`0.2`、`0.08`、`0.05`、`0.15`、`0.12`、`6.5`、`-0.65`、`-0.25`），但不少处于日期/互动/媒体/游戏其他分支。没有完整 dataflow 标定之前，未将其整理成士气效果表或 `.rdata` 收益表。

## 更正：旧轨道把 cleanup 误称为 shout data consumer
对 `0x4C154D0` 逐层反汇编其五个子函数 `0x4C15520/560/5A0/5E0/620`，每个函数长度均为 `0x37`，共同模式是从各自全局取指针、调用析构/释放例程、释放内存并清空全局。`0x4C154D0` 是对象清理/重置路径，不是喊话效果表读取器。故此前把这五个函数称作静态效果表消费逻辑是不准确的，本报告予以更正。

`.rdata` 对象初始化器 `0x4BF9ED0` 确实复制块 `0x50E17F8 (0x78B)`、`0x50E1870 (0x1C2B)`、`0x50E1A50 (0xEAB)` 等到 `0x398` 对象中，但对这些字节块按 f32 重解释得到大量明显不合理值（并且字段明显打包/混合），因此没有把它们伪装成浮点收益表。静态字节布局可见前序 `shouts_effects_catalog.json`；字段语义仍未闭合。

## 当前无法声称完成的矩阵
选项/手势语义标签、Professionalism/Pressure/Temperament/Ambition/Controversy 对动作反应的具体公式、士气区间、比分差、主客场、赛季阶段修正、士气/自信/压力增量、扔水瓶和批评表现的正面/崩盘阈值，以及发布会 tone-ID 关系增量均未由当前追踪链证明。完整矩阵字段继续以 `null` 表示。

## 验证状态
`verify_teamtalk_interaction.py` 运行后检查 vtable/disasm 输出存在、日期解析、日期 gate 和 kind 位图的本地实现、未知项 fail-closed。其结果不是游戏引擎行为回测。本轮没有声称重新连接实机；旧轨道的只读验证仅验证旧报告列出的对象/常量，不验证新行为模型。故 `verify_result.json` 必须维持 `all_pass=false`（反汇编和本地辅助代码检查通过，所要求的精确互动引擎仍未通过）。
