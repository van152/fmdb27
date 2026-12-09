# fm_dynamic — FM27 / FM24 黑箱逆向真值库

Football Manager 27（Steam build `26797085`）与 FM24（Steam AppID `2252570`）游戏逻辑的
黑箱逆向工作区。流程固定为五步：

**真机内存采集 → 静态反汇编定位 → 可运行重实现 → 自测验证落盘 → 汇入统一真值 SDK**

五波（Wave 1–5）共 **67 条独立轨道**，产出 **739.4 KB 中文技术报告 + 192 个 Python 文件 / 36,026 行代码**，
每条结论都带证据分级（`L4-真机动态实锤` / `L3-静态反汇编确认` / `已证伪旧结论` / `待进一步动态验证`）。

本仓库不是游戏模拟器，也不 redistributing 游戏资源；它是“哪些字段、哪些函数、哪些公式已被证实”的账本，
以及能复现这些结论的脚本。

---

## 1. 当前状态

| 对象 | 版本 / 度量 | 完成度（估计口径） | 说明 |
|---|---|---:|---|
| FM27 逻辑整体 | `game_plugin.dll` 406,938,072 B，ImageBase `0x180000000` | **88–90%** | CA/RCA 引擎已零误差闭合；剩 VAR/越位/点球/补时等 2 块深水区 |
| FM24 逻辑 | `fm.exe` 491,339,776 B，ImageBase `0x140000000` | **~80%** | 真机跳板机打通，跨代对比进行中 |
| FM24 ↔ FM27 跨代对比 | — | **80–90%** | 比赛引擎换代已定案；DB 静态表 4CC 桥接未补完 |

逐子系统完成度、已证实/已证伪结论见 [`docs/TRUTH_TABLE.md`](../../docs/dynamic/TRUTH_TABLE.md)，
未完成事项见 [`docs/ROADMAP.md`](../../docs/dynamic/ROADMAP.md)。

**交付缺口（2 处，未经修饰）**

- `wave3/w3_a1_var_offside_penalty_stoppage`：无 `REPORT.md`、无 `verification.json`，仅有 85 行脚本。
- `wave2/w2_d2_match_engine_hotpaths_rip_bp`：有 15.1 KB 报告，但未落 `verification.json`。

---

## 2. 目录地图

| 路径 | 内容 | 体积 | 是否入 git |
|---|---|---:|---|
| `bin/` | `game_plugin.dll`（FM27）、`fm24/fm.exe`（FM24） | 856.7 MB | 否（需自备） |
| `captures/` | 五波真机快照：球员/俱乐部/合同/职员 JSON + 对象池 `.bin` | 225.7 MB | 否 |
| `legacy_mirror/` | 前代项目镜像：`fm27game` T01–T37（143 轨）、`fm27db`、`fm24db` | 132.2 MB | 否 |
| `logs/` | 各轨无头代理运行日志（`.jsonl`） | 77.6 MB | 否 |
| `sessions/` | 代理会话原文，按 `wave/track` 归档 | 8.8 MB | 否 |
| `prompts/` | 五波任务提示词（由 `scripts/gen_wave*.py` 生成） | 0.2 MB | 是 |
| `scripts/` | 采集器、提示词生成器、审计器、清单工具 | 0.2 MB | 是 |
| `wave1/` … `wave5/` | **34 条轨道的交付物**：报告、代码、验证结果 | 23.0 MB（入库约 9 MB） | 是 |
| `docs/` | 导航、架构、规范、真值表、排期、体检报告 | — | 是 |
| `SUMMARY_WAVE1_TO_3.md` | Wave 1–3（20 轨）总账 | 11 KB | 是 |
| `SUMMARY_WAVE4_FM27_FM24.md` | Wave 4（14 轨）总账 | 14.7 KB | 是 |
| `wave1_to_3_audit.json`、`wave4_audit.json` | 历史审计快照（口径不一，已被 `docs/manifest.json` 取代） | 8 KB | 是 |

媒体文件、二进制、快照一律不入库；克隆后只有文档与代码可用，复现需要自备游戏二进制与快照。

---

## 3. 快速开始

```bash
cd <fm-dynamic>

# 重建索引与统计（唯一可信的数字来源，替代两份旧 audit.json）
py -3.14 scripts/repo_manifest.py
py -3.14 scripts/repo_manifest.py --check    # 有轨道缺交付物则退出码 1

# 跑 SDK 自带校验
py -3.14 wave4/w4_14_fm_unified_sdk_and_truth_registry/verify_w4_14.py

# 复跑 CA 引擎（实测 1540/1540 + 2000/2000 + 205/205 + 234/234 全零误差）
py -3.14 wave2/w2_d4_native_14x54_ca_matrix_closure/verify_w2_d4.py
```

依赖：**Python 3.14**（`py -3.14`）+ `pefile`、`capstone`、`numpy`、`scipy`、`pandas`。
本机裸 `python` 指向 3.13.14 且**没有 numpy/scipy/pandas**，直接用它跑验证脚本会 `ModuleNotFoundError`。
采集脚本另需 Windows + 已安装的 Steam 版游戏，以及管理员权限（读进程内存）。

---

## 4. 建议阅读顺序

1. 本文件（仓库边界与状态）。
2. [`docs/TRUTH_TABLE.md`](../../docs/dynamic/TRUTH_TABLE.md) — 已定案的地址、偏移、公式、证伪表。**只信这张表**。
3. [`docs/ARCHITECTURE.md`](../../docs/dynamic/ARCHITECTURE.md) — 五步流水线、证据分级、各目录由谁写入。
4. `SUMMARY_WAVE4_FM27_FM24.md` → `SUMMARY_WAVE1_TO_3.md` — 两波战役的完整叙事。
5. 需要细节时进 `waveN/<track>/REPORT.md`；报告内的偏移必须以 `docs/TRUTH_TABLE.md` 为准。
6. [`docs/ROADMAP.md`](../../docs/dynamic/ROADMAP.md) — 下一步做什么。

---

## 5. 文档索引

| 文档 | 用途 |
|---|---|
| [`docs/TRUTH_TABLE.md`](../../docs/dynamic/TRUTH_TABLE.md) | 二进制基线、FM27/FM24 字段与函数地址、公式、跨代映射、已证伪结论 |
| [`docs/ARCHITECTURE.md`](../../docs/dynamic/ARCHITECTURE.md) | 采集→反汇编→重实现→验证→SDK 的流水线与数据流 |
| [`docs/CONVENTIONS.md`](../../docs/dynamic/CONVENTIONS.md) | 轨道命名、报告结构、验收口径、模型派工与并发纪律 |
| [`docs/CAPTURE_PLAYBOOK.md`](../../docs/dynamic/CAPTURE_PLAYBOOK.md) | 真机采集操作手册与已知坑（含快照命名漂移） |
| [`docs/TRACK_INDEX.md`](../../docs/dynamic/TRACK_INDEX.md) | 67 轨索引（**自动生成**，勿手改） |
| [`docs/MODEL_SCORECARD.md`](../../docs/dynamic/MODEL_SCORECARD.md) | 6 个可用模型的实测能力与派工建议 |
| [`docs/GLOSSARY.md`](../../docs/dynamic/GLOSSARY.md) | CA/PA/RCA/OI/QME/JPA/JPP 等术语 |
| [`docs/ROADMAP.md`](../../docs/dynamic/ROADMAP.md) | 剩余缺口与 Wave 5 收官计划 |
| [`docs/HEALTH_REPORT.md`](../../docs/dynamic/HEALTH_REPORT.md) | 2026-12-09 仓库体检结果与本次维护动作 |

---

## 6. 十条最常用的真值（速查）

> 完整版与证据出处见 `docs/TRUTH_TABLE.md`。

1. FM27 CA/RCA 入口 `0x017590D0`，从 `RCX+8` 读 69 字节 `pos15+attrs54`；FM24 对应 `0x019CA010`，从 `RCX+0` 读——**跨代差 8 字节**。
2. FM27 球员字段：CA `+0x264`、PA `+0x266`、市场身价 int32 `+0x234`、身高 `+0x22E`。
3. `+0x1F4..+0x1FC` **不是身价**，是 `9×int8` 训练类别累加器，钳位 `[-100, 50]`。
4. 真正写市场身价的公共估价引擎是 `0x166E970`；`0x1407F20` 是 `NATIONAL_TEAM_CONTAINER` 的 16 槽更新器，误传球员指针会写坏 `CA/PA@+0x264`。
5. 声望报价 `0x1685FB0`：21 档表 `@0x4E8A06C`，位置封顶 `120M/90M/60M/65M/60M`，哨兵 `300,000,000` 与 `-1`。
6. 动量公式 `2A/(A+B) - 1`；`MATCH_MOMENTUM_MANAGER@simatch` 位于 `0x586CA08`。
7. 球体空气密度实时按理想气体定律：`ρ = max(p·0.0289644 / (8.31446·(T+273.15)), 0.95)`，温度钳位 `[-30, +43] °C`；比赛物理时间步 **24 Hz**。
8. 训练核心 `0x16DB2A0`；疲惫乘数 `f = 1.4 - 0.0016 × min(j, 500)`，仅当 `j ≥ 251` 生效。
9. 合同 `0x1DCD6500` 是 **5 亿**工资上限，不是旧说的 3,000 万；合同对象 200 字节，实测 vtable `0x4C5DFB8`。
10. FM24 → FM27 偏移迁移：CA/PA/身价统一 `+0x64`，`pos15+attrs54` 从 `+0x208` 前移到 `+0x150`（`-0xB8`），训练类别 11 类 → 9 类。

---

## 7. 工作纪律（摘要，完整版见 `docs/CONVENTIONS.md`）

- **无证据不下结论**：每条结论必须标 `L3`/`L4`；推翻旧结论必须附原始字节或反汇编指令。
- **Fail-closed**：跑不通就写 `fail-closed` 并说明缺口，不写“基本可用”。本仓库现有 5 条 `fail-closed` 记录是特性，不是缺陷。
- **一轨一目录**：代理只写自己的 `waveN/<track>/`，禁止跨轨改写。
- **验证必须真跑**：`verification.json` 只能由 `verify_*.py` 真实运行产出。
- **非 GPT 渠道单并发、禁止计时器**：靠后台任务结束回调接力，不用 sleep/poll 轮询。
- 不触碰 DRM / Denuvo / 反作弊 / 加壳保护区段，只分析纯游戏模拟逻辑与实机业务数据。

---

## 8. 维护

```bash
py -3.14 scripts/repo_manifest.py     # 新增/修改轨道后必须重跑，索引与统计才会更新
```

- `docs/TRACK_INDEX.md` 与 `docs/manifest.json` 是生成物，手改会在下次运行被覆盖。
- 新增轨道：`waveN/<wN_nn_slug>/`，交付 `REPORT.md` + `verify_*.py` + `verification.json`，然后重跑清单。
- 大文件（`.dll`/`.exe`/`.bin`/`.asm`/`.csv`）走 `.gitignore`，另有外部备份，不入库。
- 维护记录追加到 `docs/HEALTH_REPORT.md` 末尾，不要新建流水账文件。
