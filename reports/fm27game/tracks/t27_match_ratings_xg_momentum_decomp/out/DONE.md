# T27 交付摘要 — FM27 比赛评分 / xG / 动量 机器码还原

## 目标达成情况

| 交付物 | 路径 | 状态 |
|---|---|---|
| 1. 完整技术报告 | `out/REPORT.md` | ✅ 已交付 |
| 2. 公式/常量/RVA/vtable 目录 | `out/match_formulas_catalog.json` | ✅ 已交付 |
| 3. 实机只读验证脚本 | `out/verify_match_formulas_live.py` | ✅ 已交付 |
| 3b. 实机验证结果 | `out/verify_result.json` | ✅ 已生成（全部 18 断言通过） |
| 4. 交付摘要 | `out/DONE.md` | ✅ 本文 |

## 核心结论

### 反汇编发现（3 个 T25 定位位点）

所有 3 个位点已完成 capstone 逐行反汇编，并与实机 `fm.exe`（PID 2436）内存做了只读逐字节比对（代码完整性一致）：

| 位点 | 区域 | 真实功能 | 纯计算核心是否在区域内 |
|---|---|---|---|
| 比赛评分 | `0x1C5CA0–0x1C60D7` | 评分**显示/序列化**（字段片段 `o(m_position)=`/`o(m_colour)=` 拼接，`0x1C0AA0` 追加） | ❌ 否（算术核心未隔离） |
| xG | `0x348B00–0x349815` | 射门数据**属性访问/分发**（键值分支表、`0xA4*`/`0x14C*` 表 API） | ❌ 否（sigmoid/缩放 S 未在区域内） |
| 动量 | `0x34B0E0–0x34D3F8` | 动量**累加/分发主循环**（读全局 `0x586B5B8`、遍历集合、字典 API） | ❌ 否（衰减/clamp 未在区域内） |

### 关键纠正（对 T25）
T25 标注的部分字符串 RVA 实际指向代码而非字符串，已重新定位真实字符串：
- `Calculated performance rating` @ `0x4DFB3D4`（非 `0x1C5FD4`）
- `xg_map`/`xg_table`/`momentum` @ `0x4F7E05A/61/6A`（非 `0x348C5A/61/6A`）
- `?momentum_weightings_data`/`MOMENTUM`/`maximise_tactical_understanding` @ `0x4F81C9F/CE9/F99`

### 评估等级
- **CONFIRMED**：3 个位点代码区域 & 字节、3 个管理器 vtable & 首 vfunc、全局 `0x586B5B8`、关键字符串、代码完整性（实机==磁盘）。
- **RECONSTRUCTED**：评分/xG/动量公式（基于 decoded `.jsb` 系数重构），乘法顺序、基础分、clamp、舍入、link function、缩放 S、动量衰减等 **未在原生代码独立确认** → 标记 UNCONFIRMED / UNRESOLVED。

### vtable 实机验证
- `MATCH_PLAYER_RATINGS_MANAGER` `0x50E0DA8` → `0x4C2BFF0`（VA `0x7FF9C0A7BFF0`）✅
- `MATCH_MOMENTUM_MANAGER` `0x4F81D88` → `0x4C25FC0`（VA `0x7FF9C0A75FC0`）✅
- `XG_SHOT_DATA` `0x4F94388` → `0x1B6490/0x28D6F60/0x28D6FB0` ✅

### 实机只读验证（`verify_match_formulas_live.py`）
全部 **18 个断言通过**：模块基址/大小、3 个 vtable、全局 `0x586B5B8`、7 个关键字符串、3 个区域代码完整性、重构计算器单元测试 12/12。

## 安全红线遵守

- 未附加调试器、未下断点、未挂起线程、未写入 `fm.exe` 内存、未全内存 dump。
- 全部实机读取通过 `t25_live_broker.py`（只读 `PROCESS_VM_READ | PROCESS_QUERY_INFORMATION`、全局文件锁单通道、RAM watchdog <6 GB 中止）。
- PID 2436 `fm.exe` 保持运行，未受干扰。

## 后续建议

1. 对出区域数学 helper `0x34E240 / 0x34E360 / 0x34EA50`（xG/动量）及评分上游调用方做进一步反汇编，将 RECONSTRUCTED 提升为 CONFIRMED。
2. 隔离体能/疲劳（`fatigue @0x257399`、`Stamina @0x257ACC`）精确计算入口。
3. 确认 xG link function 与缩放 S（不在 `.jsb`，需在原生代码中定位）。

## 文件清单

```
<fm27game>/tracks/t27_match_ratings_xg_momentum_decomp/out/
  REPORT.md
  match_formulas_catalog.json
  verify_match_formulas_live.py
  verify_result.json
  DONE.md
```
