# FM27 CA / RCA 实证代理模块 — 总报告（第 1–5 轮）

## 交付

- `fm27_rca_engine.py`：可复用的 Python 模块。
- 系数输入：同目录 `results.json`，使用第 1 轮按 14 个主位置拟合的 NNLS CA/PA 模型；54 属性顺序与 `ATTRIBUTE_ORDER` 一致。
- 既有研究产物：`ROUND2_REPORT.md`、`ROUND3_REPORT.md`、`ROUND4_STATIC_TRACE.md`、`weights.csv`、`player_arrays.npz` 及相应 JSON。

## API

```python
from fm27_rca_engine import estimate_player, attribute_value_efficiency, evaluate_batch

attrs = {name: 10 for name in ATTRIBUTE_ORDER}  # 54 个 0..20 属性
pos = {name: 0 for name in POSITION_ORDER}       # 15 个 0..20 位置熟练度
pos['ST'] = 20
result = estimate_player(attrs, pos, target='CA')
# result['position_estimates']: 14 个位置的模型估值
# result['recommended_position']: 最高位置熟练度（同分时按模型估值打破平局）
# result['attribute_plus1_marginal_ca_proxy']: 各属性 +1 的线性模型边际变化

# 批量输入 numpy 数组，形状分别为 (N,54)、(N,15)：
batch = evaluate_batch(attribute_matrix, position_matrix, target='CA')
```

`target='PA'` 返回 PA 代理值，并非已证实的 RCA 引擎公式。模块也提供 `attribute_value_efficiency()`。所谓“+1 性价比”在数据中仅能估计属性增加对模型输出的边际变化；没有训练所需 CA 消耗表，故不代表真实 CA 成本效率。

## 验收测试

- `py -V:3.12 -B scratch/w9_marathon/m1_ca_rca_exact_solver/out/fm27_rca_engine.py --selftest`：通过。覆盖 54/15/14 维度、单球员接口、推荐、属性边际、批量预测和形状错误校验。
- 全库批量验收：从 SQLite 加载 521,500 条 `player_attributes` 并与 15 个位置向量对齐；按第 1 轮有效样本筛选后，对 **317,899** 条记录完成批量预测。输出形状 `(317899,14)`，全为有限值。
- 全库预测验收仅验证接口、维度、范围和数值可计算性；不应解释为独立测试集精度。模块系数在同一数据库拟合，属于样本内评估。

## 实证结果与限制

- 第 2 轮 5 折 OOF 对比：按主位置 Ridge CA MAE `15.9949`；加入位置熟练度及年龄特征的 HistGradientBoosting MAE `10.3737`。后者没有被序列化为本模块系数；模块为易携带的线性 NNLS 代理。
- 第 3 轮回归系数指纹扫描产生大量精确字节巧合，未确认真实静态权重表。
- 第 4 轮在 editor.exe 找到 CA/PA 命名字符串，但没有相应 RIP-relative 代码引用，未还原 CA/RCA 计算函数或虚函数算法。
- 数据缺少脚型信息，无法估计左右脚强度；缺少可证实的隐藏属性或 CA 消耗表。
- `SW` 接受并保留在 15 位置输入，但第 1 轮没有足量独立 SW 目标模型，故不输出 SW 估值，也不将 SW 选为推荐位置。
- 因此本模块应称为“FM27 数据驱动 CA/PA 代理”，不应作为游戏内真实 RCA/CA 计算器、编辑器等价物或精确 CA 成本工具使用。
