# 工程规范

## 1. 命名

**轨道目录**：`waveN/<轨道ID>_<英文短名>/`，全部小写、下划线分隔。

| 前缀 | 含义 | 示例 |
|---|---|---|
| `wN_nn_` | 编号轨道（波次内顺序） | `w4_08_fm27_me_kinematics_tactics_roles_deep` |
| `wN_dN_` | 数据/差分轨道（Wave 2 风格） | `w2_d1_multiday_diff_growth_retraining` |
| `wN_aN_` | 深水区专题轨道（Wave 3 风格） | `w3_a1_var_offside_penalty_stoppage` |

短名必须能读出“对象 + 子系统 + 深度”，不要用 `misc`、`tmp`、`final2`。

**轨道内文件**

| 文件 | 必需 | 说明 |
|---|---|---|
| `REPORT.md` | 是 | 中文技术报告，唯一叙事入口 |
| `verify_<轨道ID>.py` | 是 | 自测脚本，可独立运行 |
| `verification.json` | 是 | 由上面的脚本产出，**不得手写** |
| `reimpl_*.py` / `*_engine.py` | 视情况 | 重实现，需能被 `verify` 导入 |
| `analyze_*.py`、`*_lib.py` | 视情况 | 分析脚本与共享库 |
| `out/` | 视情况 | 中间产物，可随时删除 |
| `__pycache__/` | **禁止提交** | 已在 `.gitignore` |

**其他**：`prompts/waveN/` 的文件名必须与轨道目录名逐字一致，否则派发脚本对不上。
`logs/` 用 `<track>_<model>.jsonl`，续跑加 `_cont`。

---

## 2. REPORT.md 结构

```markdown
# W4-08｜<一句话结论式标题>

> 任务编号 / 执行模型 / 数据来源 / 完成时间

## 1. 结论摘要（≤10 条，每条带证据标签）
## 2. 基线与方法（二进制 SHA、快照、工具链、样本量）
## 3. 证据（RVA + 反汇编片段 + 原始字节 / 实测分布）
## 4. 公式与实现（可执行形式，注明输入输出范围）
## 5. 量化验证（样本数、通过率、MAE/R²/命中率）
## 6. 旧结论纠偏（旧值 → 新值 → 推翻依据）
## 7. 未闭合项与风险（诚实清单）
## 8. 复现步骤（命令行，从零可跑）
```

硬性要求：

- 每条结论前标 `[L4-真机动态实锤]` / `[L3-静态反汇编确认]` / `[已证伪旧结论]` / `[待进一步动态验证]`。
- 偏移一律写 `+0xNN`，地址一律写 RVA，并注明 ImageBase。
- 量化结论必须给样本量。“大多数”“显著”不是结论。
- 复现步骤不得依赖“上一步已经开着的进程”，除非明确写出进程与存档状态。

---

## 3. verification.json 口径

历史轨道字段不统一，新轨道按下表，旧轨道逐步对齐（`scripts/repo_manifest.py` 能兼容读取）：

```json
{
  "all_pass": true,
  "artifact_verification_pass": true,
  "exact_engine_closed": false,
  "samples": {"native_matrix": 1540, "live_players": 2000},
  "checks": [{"name": "ca_matrix_mae", "pass": true, "value": 0.0}],
  "scope": "说明本验证覆盖什么、不覆盖什么",
  "binary": {"sha256": "...", "build": "26797085"}
}
```

**四个字段的含义必须分清**：

- `artifact_verification_pass`：脚本跑通、产物格式正确、内部自检一致；
- `exact_engine_closed`：游戏引擎的真实公式/分支是否被完整还原；
- `all_pass`：以上两者同时成立才为 `true`；
- `scope`：一句话写清“没验证什么”，这一项比前三项更能防后人误用。

示例：W3-A4 的 `artifact_verification_pass=true` 但 `exact_engine_closed=false`——产物是好的，
但谈话/承诺引擎没有完整闭合。这类轨道在索引里显示为“产物校验 PASS / 引擎未闭合”。

---

## 4. 结论纪律

| 禁止 | 应该 |
|---|---|
| “已完全破解” | “在 N 个样本、构建 X 上闭合，未覆盖 Y” |
| 用 R² 高就宣布公式正确 | 同时给 MAE、最大误差、残差分布 |
| 把 UI 显示值当内存真值 | 以 `.bin` 原始字节为准，UI 仅作旁证 |
| 用旧轨道的偏移直接套新版本 | 先跑一次跳板机/快照核对，再引用 |
| 一个函数名靠 RTTI 猜用途 | 给调用者、xref 计数、参数布局 |
| 没跑通就写 PASS | 写 `fail-closed` + 缺口清单 |

---

## 5. 模型派工

| 任务类型 | 首选 | 禁用 |
|---|---|---|
| 深层反汇编破壁、跨代 ABI 对齐 | `gpt-6.2-astra:high` | `gpt-6-luna:high` |
| 高性价比大批量实现（成本敏感） | `deepseek-v4.1-flash:max`（约 0.11×） | — |
| 多快照差分、数据破案、捉虫 | `muse-ember-1.1-free` | — |
| 稳定重装工程、逐字节校验 | `hy4flash-free:high` | — |
| 真机采集脚本、高难度现场调试 | `minimax-m3.1-flash`（需盯收敛） | — |
| 回归校验、对账、模块打包 | `gpt-6-luna:high` | 深水区逆向 |

细节与实测分数见 [`MODEL_SCORECARD.md`](MODEL_SCORECARD.md)。

---

## 6. 并发与调度纪律

1. **非 GPT 渠道单并发**（CH-E / CH-D / CH-C / CH-F 等），跑完再回调接力下一路。
2. **GPT 渠道最多 2 路先遣**，其余排队。
3. **禁止 `Schedule` 计时器、`sleep` 轮询、重复 poll**；只靠后台任务结束回调推进。
4. 长任务一律后台运行，输出重定向到 `logs/`，不要塞进对话上下文。
5. 单次工具输出 >200 KB 必须落盘再摘要。已知 `CH-C` 通道在 ~892 KB 上下文处会卡死。
6. 轨道并发数上限 14（与 Wave 4 实际峰值一致），再高会互相拖慢 SSD 与模型配额。

---

## 7. 提交前检查

```bash
py -3.14 scripts/repo_manifest.py --check   # 必须退出码 0，或明确知道哪轨是 fail-closed
```

- [ ] 新轨道有 4 件套（报告 / 验证脚本 / verification.json / 结果非空）
- [ ] 结论已登记到 `docs/TRUTH_TABLE.md`，证伪项移入 F 段
- [ ] 没有把 `__pycache__`、`.pyc`、`.asm`、`.bin`、`.csv` 加进 git
- [ ] 若推翻了旧结论，旧值仍在 F 段可检索
- [ ] 若新增缺口，已写入 `docs/ROADMAP.md`
- [ ] 提示词与轨道目录名一致

---

## 8. 大文件与备份

| 类型 | 策略 |
|---|---|
| `bin/`（858 MB） | 不入库；外部备份，按 SHA-256 记账，换构建必须更新 `docs/TRUTH_TABLE.md` A 段 |
| `captures/`（226 MB） | 不入库；同构建快照只增不改，删任何快照前先确认没有轨道引用 |
| `legacy_mirror/`（132 MB） | 不入库；冻结，仅作旧结论追溯 |
| 单轨 `*.asm`（最大 6.4 MB） | 不入库，可由脚本从 `.dll` 重生成 |
| `*.csv` 原始导出（最大 6.8 MB） | 不入库，结论与摘要已进报告 |

入 git 的只有：文档、提示词、脚本、67 轨的报告与代码。实测 **599 个文件 / 7.91 MB**
（`.asm` 与 `.csv` 已按上表排除，否则会到 23 MB）。
