# 第2轮：残差归因与非线性验证

有效样本：317,612；采用 5 折 OOF 预测。

## 全样本交叉验证

|模型|MAE|RMSE|P95绝对误差|R²|
|---|---:|---:|---:|---:|
|position_ridge|15.9949|19.5861|36.5912|0.40597|
|hist_gradient_boosting|10.3737|14.2569|30.5768|0.68525|

## 归因限制

- Database source has no footedness/left-foot/right-foot data; foot strength attribution cannot be tested.
- No hidden CA weighting fields are present in player_attributes/basic_people. Correlations cannot establish hidden attributes participate in engine CA.
- DOB_year-derived age uses 2026 as reference year; exact in-game reference date is unavailable.
- All reported effects are predictive associations, not game-engine causal weights.

Top 5,000 误差样本及分组诊断见 `top5000_residuals.csv` 与 `round2_results.json`。非线性模型使用属性、全部位置熟练度、第一/第二位置差、年龄变换和主位置类别；该结果衡量预测增益，不证明机制因果。
