# T25 交付摘要 —— FM27 原生 CA / RCA 引擎逆向

**完成时间**：2026-12-04
**目标**：`game_plugin.dll`（Steam build 26797085）+ 实机 `fm.exe` PID 2436
**产物目录**：`<fm27game>\tracks\t25_ca_rca_engine\out\`

---

## 结论

从 `game_plugin.dll` 逐行还原了 FM27 的 CA / 推荐CA（RCA）原生计算引擎，
并用实机只读读取的 **32,881 名真实球员**完成验证。

| 指标 | 结果 |
|---|---|
| 重算 RCA vs 存储 CA（32,881 人） | **MAE 1.124 / RMSE 1.558 / max\|d\| 59 / 完全相等 30.48%** |
| `\|d\| ≤ 1` | **67.65%** |
| `\|d\| ≤ 2` | **92.37%** |
| 求解器退出不变量 `dx < root` | **32,476 / 32,476 = 100.000%** |
| 求解器退出不变量 `root−2 < dx < root` | **32,455 / 32,476 = 99.935%** |

---

## 四项任务目标完成情况

| # | 目标 | 状态 |
|---|---|---|
| 1 | 定位核心 RCA/CA 权重函数 RVA 链，给出精确机器码 / 伪代码 | ✅ 完成。5 个函数全部 capstone 反汇编 + 逐行 Python 移植 |
| 2 | 提取真实位置权重表、双脚权重、位置熟练度权重、最终归一化/取整/钳位公式 | ✅ 完成。15×54 `int8` 权重表 + 全部静态常量 |
| 3 | 实机只读读取 ≥2000 名球员重算并给出误差分布 | ✅ 完成。**32,881 人**（远超要求） |
| 4 | CA↔星级换算、PA `-1..-10` 映射 | ⚠️ **未定位**，见下 |

---

## 核心 RVA 链

```
0x01762EE0  入口（rcx=player, edx=CA@player+0x264）
0x0175CC50  最佳位置 / 推荐CA 选择器
0x017590D0  属性 → CA 求解器（101 次阻尼不动点迭代）
0x017581E0  逐位置权重累加器
0x0175C030  位置槽位惩罚
```

权重表来源：全局 `std::vector<Record*>` @ RVA `0x05882A50`，
每条记录 0x60 字节，属性权重 `int8[54]` @ `record+0x17`。
`SW`（索引 1）在向量中**无有效指针**，与引擎处处跳过 SW 一致。

---

## 关键发现

1. **`k_eff` 不恒为 0**。`pos_slot_penalty` 的 `mask` 由**全部**位置的熟练度算出，
   因此多位置球员 `k_eff > 0`（实测 7,117 / 32,476 = 21.9%）。

2. **存储 CA 不是 `0x017590D0` walk 的直接输出**。
   walk 因 `±0.5` 死区可证明地停在 `root−2 < dx < root`，
   而存储 CA 以连续不动点 `round(root)` 为中心（mean +0.070 vs walk 的 -0.945）。

3. **`0x0175CC50` 内含第二份求解器**（`0x0175D6C0..0x0175DA00`），
   读取 **int16** 属性向量、上限 **1000** 次迭代——存储 CA 写入者的最可能候选（未证明）。

4. **`0x04E98EA0` 阈值阶梯 `[70,75,80,85,90,95,100]` 零 xref**，是死数据，不是星级阈值。

---

## 未完成 / 边界

- **CA ↔ 星级换算未定位**。`game_plugin.dll` 中 8 个相关字符串（ASCII + UTF-16）**全部 0 命中**；
  阈值阶梯零 xref；扫描 4,949 名非教练球员 0x300 字节窗口内所有 `u16`，
  **不存在**任何随 CA 单调阶梯变化的字段。→ 极可能在托管 / IL2CPP 层。
- **PA `-1..-10` 映射无法观测**。本存档 PA 范围 1..197，**负值 0 个**。
- **存储 CA 的真正写入者未证明**（见关键发现 3）。

---

## 安全合规

- ❌ 未附加调试器、未下断点、未挂起线程、未写入内存
- ❌ 未做 GB 级全内存 Dump
- ✅ 全部读取仅通过 `scripts/t25_live_broker.py`
  （`FileLock` 串行 + `Win32ProcessMemory(read_only=True)` + 6 GB RAM 看门狗 + 16 MB 单次读取上限）
- ✅ 实机运行 free RAM 41.32 GB，全程无异常

---

## 交付文件

| 文件 | 说明 |
|---|---|
| `REPORT.md` | 完整技术报告（RVA 链、伪代码、权重表、误差统计、已证明/未证明边界） |
| `weights_extracted.json` | 权重表 + 静态常量 + RVA 链 + pos_factor 表 + PA 观测（机器可读） |
| `verify_rca_live.py` | 一键实机只读验证脚本（含 `--from-json` 离线重放） |
| `verify_result.json` | 上述脚本的实机运行输出（32,881 人） |
| `fm27_ca_engine.py` | 引擎的逐行 Python 移植 |
| `build_weights_json.py` | 重新生成 `weights_extracted.json` |
| `extract_weights_live.py` | 实机只读提取权重表 |
| `dis/f175cc50.txt` `f17590d0.txt` `f17581e0.txt` `f175c030.txt` `f1762ee0.txt` `f175d6c0.txt` | 六个函数的完整 capstone 反汇编 |
| `DONE.md` | 本文件 |

---

## 复现

```bash
cd <fm27game>/tracks/t25_ca_rca_engine/out
py -V:3.12 verify_rca_live.py            # 实机只读（需 fm.exe 运行中）
py -V:3.12 verify_rca_live.py --from-json # 离线重放
py -V:3.12 build_weights_json.py          # 重新生成 weights_extracted.json
```
