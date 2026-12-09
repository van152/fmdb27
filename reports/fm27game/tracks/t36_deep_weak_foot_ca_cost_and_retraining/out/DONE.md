# T36 状态：部分完成（全库实时 CA / 弱脚敏感度 PASS）

## 已完成
- 定点反汇编 `0x017590D0`、`0x017581E0`、`0x0175C030`，记录脚属性权重表读取、fallback、位置缩放、条件分支和迭代调用位置。
- 补充原始脚属性 1–100 到 1–20 显示尺度的转换逻辑（`0x01660E00`）。
- 搜索 `rtti_all.txt` 和目标 DLL，定位 Position Training action/UI 与 Height Tables 类型并检查对应函数；未把 UI/event 序列化误称为熟练度或成长算法。
- 经只读 broker 对运行中 PID 29412 的 **32,886 / 32,886 球员**全量运行 CA/RCA 验证，并对全库可加点脚属性做左右脚 +1 离散 CA 敏感度统计。
- 已更新 `reimpl_weak_foot_retraining.py`、`REPORT.md`、`verify_result.json`、证据 JSON 和 live 验证脚本。

## 尚未完成（明确未通过）
- 未恢复 position retraining 熟练度每日增长、停训遗忘衰减、年龄/Versatility 系数和 CA 重算调用链。
- 未恢复 15–20 岁身高/体重发育曲线；体重偏移未确认。

`verify_result.json` 中 CA 全库及脚敏感度检查通过，但以上两类公式未恢复，所以 `all_pass` 仍为 `false`。未声称用户要求的全部四项均已完成。
