# D2 实验反演套件与 D1 数据桥

## 一句命令

D1 multi-diff JSON 应按 `d1_multi_diff.schema.json` 输出，需含 `experiment_type`（rca/training/valuation）与语义化变化。将快照差分和实验元数据合并后运行：

```powershell
py -V:3.12 -B scripts/w11_fm27_experiment_bridge.py run --kind all <D1_MULTI_DIFF.json>
```

JSON 中有 experiment_type 的样本会自动分组；CSV 也可输入。只跑某一类时用 `--kind rca|training|valuation`。可另加 `--out PATH`。程序生成 `<kind>_solver_input.json/.csv`、`<kind>_from_d1.json` 及残差报告；RCA 自动只读查询 O4/M8 atlas。

示例及 schema：`d1_multi_diff_template.json`、`d1_multi_diff_template.csv`、`d1_multi_diff.schema.json`。模板中的数值是**合成占位数据，不是 FM27 实测结论**。RCA `attributes` 数组顺序固定为数据库 PD 属性序；建议 D1 输出该54数组或明确映射 `attr_00..attr_53`。原始 byte offset 不会被擅自解释成属性，未知字段会忽略/报缺失，需 D1 在 diff 记录中携带 `field`/`semantic_field` 标签及 `before`,`after` 或 `delta`。

## 输入字段

- RCA：每行 `{experiment_type:"rca", uid, position:0..13, attributes:[54 delta], rca_delta}`；足/弱足试验另带 `foot_delta` 与 `foot_features:{left,right,weak,strong}`。需各位置独立满秩才能给出完整14×54矩阵。
- Training：每行 `{experiment_type:"training",uid,features:{...},attribute_deltas:{...}}`。课程作为类别自动 one-hot；可提供年龄、8项人格、教练、设施及54属性和疲劳/体能增量。对课程×年龄/人格乘法以及年龄曲线必须有独立编码/控制组支持，否则结果只作为相关拟合，不自动宣称公式。
- Valuation：每行 `{experiment_type:"valuation",uid,ca,pa,age,reputation,contract_years,outputs:{value_delta,wage_delta}}`。比较线性、log1p、单断点 hinge 候选并按 BIC 选择；样本分位数断点只是候选，不是确认的引擎阈值。

D1 现有只读引擎的 `diff` 命令目前仅打印字节变化，尚未落盘结构化 multi-diff；明天采集时需由 D1 导出符合上述 schema 的语义化 multi-diff JSON（桥不会从裸快照/未知内存偏移猜测属性标签）。

求解器入口：`scripts/w11_fm27_experiment_solver.py`；自测：

```powershell
py -V:3.12 -B scripts/w11_fm27_experiment_bridge.py --selftest
py -V:3.12 -B scripts/w11_fm27_experiment_solver.py --selftest
```
