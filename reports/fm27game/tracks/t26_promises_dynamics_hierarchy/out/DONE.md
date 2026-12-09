# T26-06 完成摘要

**状态：全部 5 个交付物已落盘；实机只读验证 15/15 项通过（`all_pass=true`，耗时约 0.015 s）。**

## 已确认的关键发现

1. **4 个 Dynamics 全局单件实机 4/4 命中**：`MORALE_MANAGER` `0x587C6D8`/vt `0x4F6CBB8`、`PLAYER_BUYIN_MANAGER` `0x587C550`/vt `0x506BD18`、`DYNAMICS_PIVOTAL_MOMENTS_MANAGER` `0x586FB80`/vt `0x504B148`、`INTERACTION_MANAGER` `0x586BE58`/vt `0x4E6D2F0`。
2. **核心池**：`PLAYER_HAPPINESS`（`0x5881D68`，槽 **28 B**，初始容量 512，实机 used **2,783**）、`INTERACTION_PROMISE`（`0x586C8C0`，槽 **96 B**，初始容量 1,024，实机 used **1,002**）；创建点分别 `0x2F4EC10`、`0x25C6F60`。
3. **承诺理由枚举完整解码**：`u16 [contract+0x1FC]` 经跳转表 `0x51D8AC0` 在 `0x4186590` 中分派 **75 项**，74 项文本已还原（索引 44 走 default）；覆盖 preferred position / captain / stepping stone / expectations / strengthen squad / playing-time pathway 等全部承诺类型。
4. **违约惩罚链**：`0x25C9D80` 以 `reason-0x33` 跳表 `0x4F72F60` 分派；reason `0x33/0x3F/0x45` 调用 `0x1AF61F0` 生成不满记录，输入等级 `30/12` 经 `min(6,max(1,·))` 裁剪为 **6**，source `0x450/0x44C`，flags `0xC`。
5. **不满/氛围等级公式**：`0x154BF92..0x154BFB1` 为 `clamp(round(base × 群体占比), -100, +100)`；`0x1539150` 计算群体占比；`0x154BD60`（7 级，token 表 `0x50ECB88`）与 `0x154D6E0`（8 级，token 表 `0x50ECB96`）为两套等级计算，均由 `0x3BD60C0` 调用。
6. **社交圈**：Core / Secondary(2,2a,2b) / Other（`0x4E57C66`..`0x4E57CDF`）；主圈判定 `byte [person+0xB0]==1`（`0x3E22070`）；圈影响力阈值 `avg(0x1539840 配对分) >= 150`（`0x3E21DF0`）。
7. **影响力配对分常量**（`0x1539840`）：初始 −50、满分 200、360 天归一、clamp [1,10]、0.75/3/5 分段、`100−10·|diff|`、`21−age` 修正。
8. **实机槽字段**：`PLAYER_HAPPINESS` 槽 +0/+4 为 FM 日期、+8/+0xC 为 id、+0x14 reason、+0x16 source、+0x18 等级（504/512 落在 [1,6]，8 槽 `0xFF` 哨兵）、+0x1B flags；静态 clamp 与实机分布一致。

## 文件清单（`out/`）

| 文件 | 说明 |
|---|---|
| `REPORT.md` | 完整逆向报告（安全纪律、类族/vtable、池、承诺枚举、违约链、等级公式、实机验证、未解边界） |
| `dynamics_promises_catalog.json` | 结构化目录：4 单件、6 规则类、5 池、75 项承诺枚举、违约案例、8 个浮点常量、字段名表、社交圈 token |
| `verify_dynamics_live.py` | 可重复运行的实机只读验证脚本（15 项检查） |
| `verify_result.json` | `all_pass=true`，15/15，PID 2436 / base `0x7FF9BBE50000` |
| `DONE.md` | 本文件 |

辅助脚本在 `out/work/`（静态反汇编转储、枚举解码器、目录生成器、实机探针原始 JSON）。

## 未解边界（详见 REPORT.md 第 8 节）

7 级/8 级函数与“更衣室氛围 / 主帅支持度”UI 文案的最终映射（需本地化 bank 解码）、团队凝聚力 cohesion 标量公式、每日/赛后更新调度 RVA、承诺进度计数器与到期阈值、出场时间各档位百分比区间、配对分全部虚调用输入语义、`INTERACTION_PROMISE` 96 B 槽逐字段语义、`level=0xFF` 记录的业务含义——均未臆测，已列出定位锚点。
