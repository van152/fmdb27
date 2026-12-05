# T37 — 弱脚 CA、位置重训与青少年身高体重成长

> Public research snapshot: local paths and process identifiers were removed. This report reflects the source workspace record and was not independently rerun for this repository.

## 结论 / 完成度

本轨道整理并独立校验了已有 FM27 Steam build `26797085` 的只读全库 CA/RCA 与弱脚敏感性证据；没有声称位置重训日增减或身高/体重成长方程已闭环。后两项维持 `未闭环`，原因是现有静态/RTTI证据没有找到实际每日更新函数及纵向实机数据。`verify_result.json: all_pass=false` 是预期且如实的完成状态。

验证数据来自既有实机快照和只读采集文件，不是本次新 attach 或重新扫描。没有使用调试器、断点、写内存或覆盖存档。快照中的球员数为 32,886，全库敏感性差分已覆盖所有可用球员；具体原始证据副本见本目录 `live_ca_verify.json`、`live_foot_sensitivity.json`、`weak_foot_retraining_evidence.json`。

## 1. 弱脚到 RCA/CA 的机器逻辑

链路为 `0x01762EE0` -> `0x0175CC50` -> `0x017590D0`，权重构建经 `0x017581E0`，位置槽惩罚经 `0x0175C030`。静态 listing 原件位于 `tracks/t25_ca_rca_engine/out/dis/f17581e0.txt`、`f17590d0.txt`、`f175c030.txt`；下列 RVA 来自这些定点反汇编及既有证据记录。

- `person69+0x17..0x4C` 含 54 个属性，左右脚是索引 24/25（球员字段 `+0x177/+0x178`）。原始属性范围 1..100。
- `0x017581E0`：`0x017583B9` 与 `0x017583BF` 分别读取位置权重记录 `+0x2F/+0x30`；`0x0175841E..0x01758425` 比较、选较大值。两脚权重均无正值时，使用 `0x04E98ED8` 的位置 fallback。已捕获的 14 个实时位置记录中两脚权重字节均为 0。
- 权重乘位置因子 `(position_rating-10)/10` 后累加到属性向量：相关指令 `0x01758351..0x01758378`、`0x01758370..0x0175837F`。fallback（15 项）为 `[3,5,4,4.5,4,5,5,6,5,5.5,7,5.5,7.5,4,4]`。
- `0x01758433..0x01758478` 有脚槽位条件跳过：脚为 100 时的左右脚特殊分支影响槽位是否参与。应以机器分支为准，不能化约成恒定 CA/点。
- `0x017590D0` 在 `0x017595B8..0x01759963` 执行非线性固定点迭代；`0x017592DB`、`0x0175947B` 调用位置惩罚 `0x0175C030`。`0x0175C030` 在 `0x0175C041..0x0175C07E` 聚合位置组，在 `0x0175C152..0x0175C184` 计算惩罚并 clamp。它不直接读取脚属性；脚通过 `0x017581E0` 的向量影响 CA/RCA。
- raw-to-display 转换：`clamp(1,20,(raw*0x6667+0xCCCE)>>17)`，关联转换 RVA `0x01660E00`。这是展示/分档尺度，不是 CA 权重。

### 全库敏感性验证

对 32,886 个实机球员的 native-equivalent 推荐 CA 进行基线与单点差分，逐人将可增加的左右脚 raw 值加 1 后重算；不修改进程内存。基线与存储 CA：MAE `1.1237`、RMSE `1.5225`、误差绝对值不超过 2 的比例 `92.40%`。这衡量求解器与存储值一致性，不表示逐人完全相等。

| 属性 | 可加 1 样本 | CA 差分直方图 | MAE | 最大绝对误差 |
|---|---:|---|---:|---:|
| 左脚 | 25,398 | 0: 19,847；1: 5,550；2: 1 | 0.2186 | 2 |
| 右脚 | 7,482 | 0: 5,804；1: 1,678 | 0.2243 | 1 |

命中率（CA差分为 0）分别为左脚 78.14%、右脚 77.57%；样本未计入已达 raw 100 的球员。结果反证“弱脚每点固定消耗 CA”的线性说法。

实现入口 `reimpl_weak_foot_retraining.py` 将 T25 经反汇编移植的 CA solver 作为依赖，提供权重选择、raw 映射、CA敏感性函数；未自行重写/伪称包含整个 `0x017590D0` 求解器。权重表从既有 `tracks/t25_ca_rca_engine/out/weights_extracted.json` 读取。

## 2. 位置重训日增减：未闭环

现有发现：`PLAYER_TRAINING_NEW_POSITION_ACTION` RTTI（TD `0x058228E0`、vtable `0x04E2EE68`），相关 vfunc `0x03BA9640`、`0x03BA9710`、`0x03BA97E0` 检查为 action/event 参数解析、序列化与分发；未识别为熟练度每日 tick。`Versatility` 位于 player `+0x190`，但尚无证据闭合它到每日位置熟练度变化的消费路径。

因此日增量、遗忘/停训衰减、年龄系数、Versatility 系数、clamp 与 CA/RCA 重算触发条件均未恢复。RTTI 名称或 UI 规则实体不足以推出公式；没有提供伪公式。

## 3. 15–20 岁身高/体重：未闭环

已知身高候选字段为 player `+0x22E`（u16 cm，见 `tracks/t25_training_growth/out/verify_training.py`）。`HEIGHT_TABLES@db` RTTI/vtable `0x04DF6D28` 的 `0x00BEF6E0` 是初始化/分配辅助路径，不是已识别成长方程。`+0x230` 前 5,000 条探测值落在 1..5，不能据此解释为 kg。没有确认体重字段、纵向生长样本、更新函数及随机项。

故身高与体重增长曲线、触发时点、年龄门槛、clamp、随机/遗传系数均未闭环；不得从静态年龄截面推导成公式。

## 验证与交付

运行 `python tracks/t37_weakfoot_retraining_growth/out/verify_weak_foot_retraining.py`。预期返回码为 1，因为两个未闭环检查失败；`verify_result.json` 记录 `all_pass=false`，其余已验证项及样本指标均列出。当前报告依赖既有只读证据和 T25 solver，不表示本次重新读取游戏进程。

目录内交付：`reimpl_weak_foot_retraining.py`、`verify_weak_foot_retraining.py`、`verify_result.json` 及所列 JSON 证据文件。
