# T29-04 完成摘要 — FM27 天气 / 球场尺寸 / 主场优势 / 旅途高海拔 逆向

**状态**：全部 5 个交付物已落盘；实机只读验证 **14/14 通过**。

**交付目录**：`<fm27game>\tracks\t29_weather_pitch_home_advantage_travel\out\`

| 文件 | 状态 | 说明 |
|---|---|---|
| `REPORT.md` | 已落盘 | 完整逆向报告（类/vtable/池/字段/函数/未解边界） |
| `weather_pitch_catalog.json` | 已落盘 | 结构化目录（类/RTTI/vtable/池/函数/字段/字符串/验证摘要） |
| `verify_weather_pitch_live.py` | 已落盘 | 实机只读验证脚本（PID 2436，read-only，broker 文件锁） |
| `verify_result.json` | 已落盘 | 实机验证输出，all_pass = true，14/14 |
| `DONE.md` | 已落盘 | 本摘要 |

## 关键已确认结果（实机 + 反汇编交叉）

1. **天气系统**
   - `db::WEATHER`：RTTI `.?AVWEATHER@db@@`，TD 0x5811CF0，**vtable 0x4DF42C8**（实机逐对象匹配 base+vt）
   - `db::WEATHER_MANAGER`：vtable 0x4F92FF8，vfunc[0]=0x28B4130（天气池迭代/生命周期，已反汇编 0xD6 字节）
   - WEATHER 池：RVA **0x5879F70**，slot **136**，used **398**（实机核验）
   - WEATHER vfunc[1]=0x3680190（4-char 码字段设置器）、vfunc[2]=0x36816B0（字节字段设置器，偏移 0x22~0x76）、vfunc[4]=0x367E6F0（降水/风 4-char 码序列化）

2. **球场尺寸（实机 500+ 球场抽样，PID 2436）**
   - `db::STADIUM`：vtable **0x4F52B58**（t27 + t29 双重核验）
   - STADIUM 池：RVA **0x587B760**，slot **192**，used **18,396**，free 34,183
   - **pitch_length @ 0x74 (f32)**，实机约 **96–116 m**（idx ≥1040）
   - **pitch_width @ 0x70 (f32)**，实机约 **55–68 m**（idx 414–430 子集）
   - capacity @ 0x7C (u32)、seating @ 0x80（t27 核验）

3. **主场优势 / 旅途 / 高海拔（lead）**
   - 定位函数 **0x380DEA0**（主客场环境，引用 `"HOME"`/`"AWAY"` + `"pitch_condition"` 字符串 RVA 0x4DFE3A5）
   - 字符串：`"altitude"` 0x4C3830F、`"home advantage"` 0x51CCEF8、`"home_advantage"` 0x50FE5AA、`"travel"` 多处
   - RTTI：`NEGOTIATE_HOME_ADVANTAGE_*`、`HOME_AWAY_DECISION_*`、`CROWD_INFO_SETUP`、`DISTANCE_*`
   - 精确公式、常量、草皮状况/类型字段、**尚未完全还原**（标注 lead / 待确认，未编造）

## 安全红线

- 无调试器、无断点、无线程挂起、无写 fm.exe 内存、无全量 dump；实机仅只读 Win32 通道（t25_live_broker，全局文件锁串行化）；静态仅定点反汇编（未全 `.text`）。

## 实机验证结果

`verify_result.json`：`all_pass = true`，`passed = 14 / total = 14`，耗时 0.35 秒。全部检查项通过（vtable 解析、池头、对象 vtable 匹配、pitch_length/width/capacity 字段、温度类 f32 观测、关键函数入口定位）。

## 未解边界（后续接力）

- WEATHER 字段精确语义（温度/湿度/风力偏移与单位）；PITCH_CONDITION / 草皮类型字段与常量；主场优势精确公式与权重；旅途距离 / 高海拔体能消耗计算函数 RVA 与系数；天气对比赛引擎（球速/传球/体力/高空球/滑铲）影响函数。
