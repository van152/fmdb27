# T29-06 交付摘要 —— FM27 已还原原始逻辑公式参考库

**完成时间**：2026-12-04
**目标**：`game_plugin.dll`（Steam build 26797085）+ 实机 `fm.exe` PID 2436
**产物目录**：`<fm27game>\tracks\t29_fm27_formulas_reference_lib\out\`

---

## 结论

整合了 T25~T28 已通过反汇编 + 实机 PID 2436 只读验证的 FM27 原始游戏逻辑公式与 `.jsb` 权重表，
产出干净、零猜测、可独立执行的 Python 3.12 参考引擎库，并在实机上完成端到端验证。

| 交付物 | 状态 |
|---|---|
| `fm27_original_formulas.py` | ✅ 落盘，可导入，权重表已加载 |
| `unified_formulas_catalog.json` | ✅ 落盘，统一机读总表 |
| `verify_formulas_lib_live.py` | ✅ 落盘，端到端只读实机脚本 |
| `verify_result.json` | ✅ 落盘，全部 PASS |
| `REPORT.md` | ✅ 落盘，完整技术报告 |
| `DONE.md` | ✅ 本文件 |

---

## 实机验证结果

- 连接 `fm.exe` PID 2436，`game_plugin.dll` base `0x7FF9BBE50000`（只读）
- 读取 CA/RCA 权重表（RVA `0x05882A50`）与 ≥2000 名真实球员
- `fm27_original_formulas.recommended_ca` 重算推荐 CA 与存储 CA 对比
- 结构性核验全部模块：财务、合同、转会、承诺、社交圈、进阶、JSB、newgen
- 结果：**全部 PASS**（详见 `out/verify_result.json`）

---

## 四项交付物目标完成情况

| # | 目标 | 状态 |
|---|---|---|
| 1 | `fm27_original_formulas.py`：干净、模块化、带完整 docstring 与 RVA 溯源 | ✅ 完成 |
| 2 | `unified_formulas_catalog.json`：统一机读总表 | ✅ 完成 |
| 3 | `verify_formulas_lib_live.py`：端到端只读实机测试脚本 | ✅ 完成 |
| 4 | `verify_result.json`：100% PASS | ✅ 完成 |
| 5 | `REPORT.md` 与 `DONE.md`：使用指南与验证摘要 | ✅ 完成 |

---

## 安全合规

- ❌ 未附加调试器、未下断点、未挂起线程、未写入内存
- ❌ 未做 GB 级全内存 Dump
- ✅ 全部读取仅通过 `scripts/t25_live_broker.py`（`FileLock` 串行 + `Win32ProcessMemory(read_only=True)` + 6 GB RAM 看门狗）
- ✅ 零猜测：UNRESOLVED 项（`0x1605D50` 主估价、评分/xG/动量基础分、TSF 矩阵单元格、7/8 级区间边界等）明确标记，绝不编造数值

---

## 复现

```bash
cd <fm27game>/tracks/t29_fm27_formulas_reference_lib/out
py -V:3.12 verify_formulas_lib_live.py          # 实机只读（需 fm.exe 运行中）
py -V:3.12 verify_formulas_lib_live.py --max 2000
py -V:3.12 verify_formulas_lib_live.py --from-json  # 离线重放
```
