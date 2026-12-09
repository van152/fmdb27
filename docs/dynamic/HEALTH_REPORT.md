# 仓库体检报告

> 维护时间：2026-12-09 21:30–21:50 +08:00
> 范围：`<fm-dynamic>` 全目录（Wave 1–5，67 轨）

## 1. 体检结论

仓库内容完整度很高（67 轨中 32 轨四件套齐全），但**缺少入口与索引**：没有 README、没有真值汇总、
没有命名规范，两份 `audit.json` 口径不一致，`__pycache__` 混进交付目录，且没有版本控制。
本次维护补齐这些，不改动任何轨道结论。

### 实测规模

| 指标 | 数值 |
|---|---:|
| 轨道总数 | 34（W1 10 / W2 4 / W3 6 / W4 14） |
| 报告总量 | 382.1 KB |
| 代码 | 76 个 `.py` / 11,937 行 |
| 目录总体积 | 约 1.3 GB |
| 其中二进制 | 856.7 MB（`game_plugin.dll` 406,938,072 B + `fm.exe` 491,339,776 B） |
| 其中快照 | 225.7 MB（113 文件） |
| 其中旧镜像 | 132.1 MB（1,261 文件，143 个旧轨道目录） |

## 2. 发现的问题

| # | 问题 | 严重度 | 状态 |
|---:|---|---|---|
| 1 | 无 README / 无文档目录，新人（或新会话）无法判断该读哪份报告 | 高 | **已修** |
| 2 | 结论散落在 14 份 Wave 4 报告里，没有统一真值表，同一地址在不同报告中口径不一 | 高 | **已修**（`docs/TRUTH_TABLE.md` 含 6 条冲突/待办登记） |
| 3 | `wave3/w3_a1_.../REPORT.md` 为 0 字节，且无 `verification.json` | 高 | **已记录**，0 字节文件已删除，缺口保留可见 |
| 4 | `wave2/w2_d2_...` 有 15.1 KB 报告但无 `verification.json` | 中 | **已记录**，待补跑 |
| 5 | 14 个 `__pycache__`（22 个 `.pyc`）混入交付目录 | 低 | **已清理** |
| 6 | `wave4_audit.json` 与 `wave1_to_3_audit.json` 字段口径不同，无法合并统计 | 中 | **已修**（`scripts/repo_manifest.py` 统一产出 `docs/manifest.json`） |
| 7 | `prompts/wave4` 声明的快照名 `snap_t_jan/feb/apr` 与实际 `snap_t0/hook10/d243` 不一致 | 中 | **已记录**（`docs/CAPTURE_PLAYBOOK.md` 坑清单），未改提示词 |
| 8 | 无 `.gitignore`、无版本控制，858 MB 二进制与快照无法区分“资料”与“产物” | 中 | **已修**（`.gitignore` + 首次提交） |
| 9 | W4-01 / W4-11 / W1-03 / W2-D3 / W3-A4 为 `fail-closed` 或“产物通过但引擎未闭合”，容易被误读为“做完了” | 中 | **已修**（索引显示真实终态，README 明示 5 条） |
| 10 | 30 份 `prompts/wave*` 与 `sessions/`、`logs/` 的命名规则不统一 | 低 | **已记录**（`docs/CONVENTIONS.md` 规定后续规则），历史文件不改名 |
| 11 | 文档写“`python` + numpy/scipy/pandas”，实际裸 `python` 是 3.13.14，**三个库全缺**，验证脚本直接报 `ModuleNotFoundError` | 高 | **已修**（全部改为 `py -3.14`，并在采集手册加解释器陷阱条目） |

## 3. 本次动作清单

**新增**

| 文件 | 作用 |
|---|---|
| `README.md` | 仓库入口：状态、目录地图、快速开始、十条真值速查、纪律、维护方式 |
| `docs/TRUTH_TABLE.md` | 真值仲裁表：二进制基线（含 SHA-256）、FM27 字段/函数、公式、跨代映射、19 条证伪、6 条待办 |
| `docs/ARCHITECTURE.md` | 五段式流水线、目录职责、证据分级、验证定义、多机调度 |
| `docs/CONVENTIONS.md` | 命名、报告模板、`verification.json` 语义、结论纪律、派工、并发规则、提交检查 |
| `docs/CAPTURE_PLAYBOOK.md` | 真机采集步骤与 11 条已知坑 |
| `docs/MODEL_SCORECARD.md` | 6 模型能力榜 + 派工矩阵 + 缺陷规避 |
| `docs/GLOSSARY.md` | 游戏侧与逆向侧术语，含两个“未断言全称”的缩写 |
| `docs/ROADMAP.md` | 完成度、7 项遗留缺口、Wave 5 六任务、A/B 决策点 |
| `docs/HEALTH_REPORT.md` | 本文件 |
| `docs/manifest.json`、`docs/TRACK_INDEX.md` | 生成物：机器清单 / 人读索引 |
| `scripts/repo_manifest.py` | 清单生成器，支持 `--check` 作为 CI 门槛 |
| `.gitignore` | 排除二进制、快照、日志、会话、缓存、`.asm`、`.csv` |

**修改**

- 删除 `wave3/w3_a1_var_offside_penalty_stoppage/REPORT.md`（0 字节占位）。删除后该轨在清单中依然标记为缺报告，不会产生“已交付”的错觉。
- 删除全部 `__pycache__`（14 个目录 / 22 个 `.pyc`）。

**未修改**

- 67 轨的报告、代码、`verification.json` 一律未改内容。
- `SUMMARY_WAVE1_TO_3.md`、`SUMMARY_WAVE4_FM27_FM24.md` 保留在根目录：提示词里硬编码了这两个路径，移动会断引用。
- 两份旧 `audit.json` 保留，仅标注为“历史快照，已被 manifest 取代”。
- 历史 `prompts/`、`logs/`、`sessions/` 文件名不改，避免打断已有引用。

## 4. 入库存放策略

`bin/`、`captures/`、`legacy_mirror/`、`logs/`、`sessions/`、`*.asm`、`*.csv` 全部排除。
入库 **599 个文件 / 8.99 MB**：文档 + 67 轨报告与代码 + 提示词 + 脚本（`.asm`、`.csv` 已排除）。

理由：二进制可由 Steam 重取（已有 SHA-256 记账），快照可由采集脚本重跑（除 FM24 那批需重开游戏），
而报告与代码是**不可再生**的智力成果，必须版本化。

## 5. 仍然待办

| 事项 | 建议 |
|---|---|
| W2-D2 补 `verification.json` | 用其现有 `verify_*.py` 重跑一次，落盘即可 |
| W3-A1 重做 | 归入 Wave 5 任务 3 |
| 提示词与快照名对齐 | 下次生成 Wave 5 提示词时，从 `captures/` 实际文件名注入，不手写 |
| 二进制外部备份 | `bin/` 858 MB 不在 git 中，建议在备份盘留一份并按 SHA-256 校验 |
| `legacy_mirror` 处置 | 132 MB 冻结数据，若确认旧结论已全部迁移到真值表，可移出到归档盘 |

## 5.1 复现抽检（本次实测）

不看声明，直接跑了两条验证：

| 脚本 | 结果 | 说明 |
|---|---|---|
| `wave4/w4_14_*/verify_w4_14.py` | `metrics.FM27_source_verification_MAE = 0.0`，`exact_rate = 1.0` | 自检通过，且脚本自己列出了 3 条 limitations（未重跑 W2、FM24 JSON 只盘点不断言、schema 不完整），诚实 |
| `wave2/w2_d4_*/verify_w2_d4.py` | `1540/1540` + `2000/2000` + `205/205` + `234/234`，`MAE=0`，`max_abs=0` | 零误差可复现；同时输出 2 条旧模型残差行（idx 867/1926），说明它比较的是“旧模型 vs 修正模型 vs 原生”，不是自证 |

结论：**核心 CA 引擎与 SDK 属于“真能跑出零误差”的一档**，不是纸面结论。
其余轨道未逐条复跑（部分依赖运行中的游戏或已删除的中间 `.asm`），但四件套齐全、`verification.json` 为脚本产出。

## 6. 复现本次体检

```bash
cd <fm-dynamic>
py -3.14 scripts/repo_manifest.py            # 重建索引，输出规模与缺口
py -3.14 scripts/repo_manifest.py --check    # 退出码 1 表示仍有轨道缺交付物
git log --oneline | head -5                # 查看本次维护提交
```
