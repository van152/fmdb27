# FM27 D2 实验反演套件：使用指南与第3轮自测报告

## 1. 交付内容

| 文件 | 用途 |
|---|---|
| `scripts/w11_fm27_experiment_solver.py` | RCA、训练、估值求解和静态常量字节指纹搜索 |
| `scripts/w11_fm27_experiment_bridge.py` | D1 multi-diff JSON/CSV → 标准求解器输入并立即求解 |
| `out/test_fm27_experiment_solver.py` | 合成真值端到端回归测试，不启动游戏/编辑器 |
| `out/d1_multi_diff.schema.json` | 标准 D1 multi-diff 记录约束 |
| `out/d1_multi_diff_template.json` / `.csv` | 可复制的记录模板（数值为演示值，不是真实 FM27 数据） |
| `out/synthetic_selftest_results.json` | 最近一次综合自测机器可读结果 |
| `out/README.md` / `out/DONE.md` | 快速入口和轮次状态 |

脚本使用 `fm27_config` 定位仓库默认路径；Python 环境依项目约束使用 `py -V:3.12 -B`。依赖 numpy。所有 atlas 访问均 SQLite `mode=ro`，测试 atlas 使用系统临时目录中的合成数据库。

## 2. 第3轮完整测试结果

运行：

```powershell
py -V:3.12 -B scratch/w11_live_diff_kit/d2_experiment_solver_suite/out/test_fm27_experiment_solver.py
py -V:3.12 -B scripts/w11_fm27_experiment_solver.py --selftest
py -V:3.12 -B scripts/w11_fm27_experiment_bridge.py --selftest
```

结果：全部通过，目标误差阈值 `1e-6`。

| 检验 | 合成真值/覆盖 | 实测误差或结果 |
|---|---|---|
| 14×54 RCA | 14 个位置、各54个独立单属性基向量，随机确定真值矩阵；验证全部 756 权重还原 | 最大绝对系数误差 `0.0` |
| 双足线性项 | intercept + left/right/weak/strong 五系数 | 系数还原误差 `<1e-6` |
| 训练成长 | 90 个样本、截距 + 7 个独立 predictor、54 属性 + fatigue/fitness 共56个输出 | 最大绝对系数误差 `1.251e-15`，矩阵满秩 |
| 身价估值 | 60 个 CA 点，真值 `125000 + 34500*log1p(CA)` | 选中 `log1p`，最大预测残差 `1.747e-10` |
| O4/M8 检索接口 | 两个临时只读 SQLite atlas fixture，blob 内嵌精确 float64 权重指纹 | 两库均返回候选匹配；RVA 保持 `null`（fixture 无 RVA 语义映射） |
| 桥接转换 | 标准化 RCA 记录转换为 solver row | 通过 |

此次结果是合成数据的**工具正确性自测**，不是 FM27 机制实测或 L1/L2/L3 游戏证据。临时 atlas 仅验证检索 API 能找到精确指纹；不代表真实 O4/M8 命中任何地址。

## 3. 明天采集后的最短流程

1. D1 multi-diff 导出为 JSON，遵照 `d1_multi_diff.schema.json`，推荐根对象 `{ "format":"fm27-d1-multi-diff-v1", "samples":[...] }`。
2. 每行必须携带 `experiment_type`：`rca`、`training` 或 `valuation`。`uid`、实验/控制组标签和前后时间戳建议保留，便于审计。
3. 执行：

```powershell
py -V:3.12 -B scripts/w11_fm27_experiment_bridge.py run --kind all <D1_MULTI_DIFF.json>
```

只求解一种实验时可将 `all` 换成 `rca`、`training` 或 `valuation`。自定义结果目录可追加 `--out <目录>`。程序为有效类型生成标准化输入 JSON/CSV、拟合 JSON 和残差报告；没有该类型有效行时写入跳过说明，不会伪造数据。

## 4. 记录字段与实验设计

### RCA / 位置权重

记录必须含 `position`（0..13）、54 项属性差分和 `rca_delta`。`attributes` 可为 54 元素数值数组，顺序必须一致；或者使用 `attr_00..attr_53` 命名对象。建议 D1 给属性显式语义标签，不要只给内存地址/字节偏移。

系统按位置分别解 54 元素线性模型。必须确保每个位置的设计矩阵列满秩（至少54条互相独立的控制变化），并检查 `full_column_rank`、残差及跨重复样本一致性；否则 14×54 矩阵标记为 underdetermined，不会填入猜测值。可选双足观测提供 `foot_delta` 与 `foot_features`，模型基为截距、left、right、weak、strong。

默认 atlas 路径从项目 `cfg.SCRATCH_DIR` 下定位 O4 `v2701_plugin_atlas.sqlite` 与 M8 `editor_atlas.sqlite`；可通过求解器 `solve-rca ... --atlas PATH` 指定其他只读库。当前指纹探测搜寻 SQLite BLOB 中与已解系数一致的 float32/float64 字节序列。结果是候选，且除非 atlas schema 有明确 RVA 对照，否则 `rva` 不会被臆造。命中也需核实常量表布局、精度、索引及函数引用关系。

### 训练成长

每个样本含 `features` 数值映射和 `attribute_deltas` 输出映射。推荐 `course`、年龄、8项隐藏人格、教练星级、设施和完整54属性增量；疲劳/体能可作为输出键，例如 `fatigue_delta`、`fitness_delta`。课程名称桥接为 `course::<name>` 类别特征。要恢复课程权重和年龄/人格乘数，样本要覆盖各课程与独立变量组合，并在 `features` 明确提供预编码交互列/年龄曲线基函数（如 `course::technical*age`、年龄分段或样条列）。当前求解器拟合传入数值列的线性关系，不会从少量观察自动推导隐藏非线性结构；秩亏或残差偏大时应扩充控制实验。

### 身价/薪资

样本 predictor 支持 CA、PA、age、reputation、contract_years，以及可选 `features`；结果由 `outputs` 提供，如 `value_delta`、`wage_delta`。当前候选包含线性、非负输入 log1p 及观测分位点单断点 hinge。数值上近乎精确的候选先选参数最少者，避免浮点舍入误差让多余断点胜出；否则以 BIC 选模。断点只代表样本分位点候选，不是已确认游戏阈值。建议单变量控制、重复基线、不同区间采样和独立留出验证。

## 5. D1 输入桥接边界（必须注意）

桥接器认标准字段、已命名 `field` / `semantic_field` 的变化，或已转换的 solver-ready 字段。它不会从任意裸地址/偏移猜测属性名称、CA/RCA 含义或单位，也不会把缺失项补成0。当前 D1 `diff` 只打印字节级变化，尚无结构化 multi-diff 文件导出；采集前需让 D1 生成符合 schema 的语义化记录。缺少 RCA、54 属性映射、课程或估值目标时，相应公式无法求解，应视为输入不完整，而非工具失败后硬拟合。

## 6. 结果判读

- `full_column_rank=true` 是唯一解的重要条件，但不等于真实公式证明。
- `residual_max_abs` / RMSE 需结合原始测量分辨率、浮点量化、控制变量和重复测量判断。
- 高相关 predictor、样本数不足、测量噪声、隐藏状态变化会造成不可辨识或虚假精确。
- 保存原始 D1 快照、hash、实验设计和标准化 solver input；拟合 JSON 保留系数、秩、奇异值、残差及候选模型以便复核。
- 目前完成的测试只覆盖合成真值与模拟 SQLite blobs；无真实 FM27 运行数据时不得把任何输出称作“官方权重”或“真机公式”。
