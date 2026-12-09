# W5-29｜FM27 + FM24 球场上座率、门票/季票定价、球迷基数、草皮损耗与气候海拔表跨代全提取

> 专属独立输出目录：`<fm-dynamic>\wave5\w5_29_fm27_fm24_stadium_attendance_tickets_and_weather_tables`
> 所有脚本、中间文件、`REPORT.md`、`verify_w5_29.py`、`verification.json` 必须全部写入此目录（注意 `verification.json` 必须落盘在轨道根目录而非 `out/`）。

## 核心任务目标
批量扫描与反汇编 `bin\game_plugin.dll`（FM27）与 `bin\fm24\fm.exe`（FM24，严禁触碰 `.arch` 等保护区段），完整提取球场运营与环境模拟常量/公式：
1. **球场上座率（Attendance）与门票/季票收入模型**：定位单场上座率计算函数（俱乐部声望、对手声望、德比加成、近期战绩/联赛排名、票价弹性、天气惩罚、电视转播影响、球场容量上限）与季票续订率公式。
2. **球场扩建/新建球场（New Stadium）触发条件**：定位董事会批准扩建或新建球场的上座率红线、球龄门槛、资金/贷款比例与建造周期。
3. **草皮状况（Pitch Condition）损耗与气候/温度/海拔（Altitude）环境表**：结合 `W4-08` 发现的理想气体定律空气密度（`ρ = max(p·0.0289644 / (8.31446·(T+273.15)), 0.95)`, `T ∈ [-30, +43] °C`），定位球场海拔、雨雪/风速/温度抽样表及草皮等级对比赛传球/体能/伤病的影响入口，并对比 FM24 vs FM27 常数差异。
4. **交付**：`stadium_weather_catalog.json`、`verify_w5_29.py`、`verification.json`（轨道根目录，含 `all_pass`, `artifact_verification_pass`, `exact_engine_closed`, `samples`, `checks`, `scope`, `binary`）与 `REPORT.md`。

## 通用工程规范
- 必须使用 **`py -3.14`** 运行全部脚本与验证；单次输出勿超 200 KB。
- 权威真值表：`<fm-dynamic>\docs\TRUTH_TABLE.md`。
- 每条结论标 `[L3-静态反汇编确认]` / `[L4-真机动态实锤]`；确保 `REPORT.md` 与 `verification.json` 均非空落盘在轨道根目录后再结束。
