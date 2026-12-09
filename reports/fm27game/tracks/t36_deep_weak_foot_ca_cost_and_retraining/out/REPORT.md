# T36 — 弱脚 CA 消耗、位置重训与青少年体格成长

## 状态摘要

已经在当前运行中的 FM27 Steam build `26797085` 上经 `scripts/t25_live_broker.py` 完成 32,886 人只读 CA/RCA 复算，并对全库球员实际弱脚原始属性做了 +1 点边际 CA 测试。**CA/弱脚消耗路径与全库测试完成；位置熟练度增长/遗忘以及 15–20 岁身高体重曲线未能从二进制证据中恢复。** 因此 `verify_result.json` 的 `all_pass=false`，不声称四项任务全部完成。

## 1. 左右脚在 RCA / CA 链中的精确路径

### 布局与尺度

- `person69+0x17..0x4C` 是 54 个属性字节，属性索引 24/25 为 Left Foot/Right Foot，对应 player `+0x177/+0x178`。
- 存储原始值为 1–100；原生代码 `0x01660E00` 内含读取这两个字段的逻辑，并通过 `imul 0x6667; add 0xCCCE; sar 17` 再 clamp `[1,20]` 转成 1–20 显示/分档尺度。该换算不是 CA 权重。

### `0x017581E0` 的足部权重指令

函数范围 `0x017581E0..0x0175887B`。每个待累加属性由 `r11=0..0x35` 遍历；两脚特殊分支如下：

1. `0x01758393..0x017583AB` 计算属性索引；`cmp r12b,1 / ja 0x017583D0` 将索引 24/25 转入足部权重记录分支。
2. `0x017583B9..0x017583C5` 用 `movzx` 读权重记录字节 `[record+0x2F]`、`[record+0x30]`；`0x0175841E..0x01758425` 比较并选择较大值（普通非脚属性的 weight 路径另用 `movsx`）。
3. 如该最大值不为正，`0x0175842A..0x01758433` 取 `FALLBACK[position]`；数组 RVA `0x04E98ED8`。本次读到的 14 个有效实时 position weight record 中，Left Foot/Right Foot 两格全部为 0，所以实际走 fallback。
4. 原始位置因子为 `(rating-10)/10`：`0x01758351..0x01758378` 做 `rating-10`、转 float、除以 RVA `0x04C58C08` 的 `10.0f`；`0x01758370..0x0175837F` 将脚权重乘位置因子并累加到属性向量。
5. 特殊排除分支位于 `0x01758433..0x01758478`：右脚原始值为 100 时跳过右脚槽位；左脚原始值为 100 且右脚低于 100 时跳过左脚槽位。准确条件以该分支为准，不是简单将弱脚“从 1 到 20 线性扣 CA”。

fallback 15 项为 `[3,5,4,4.5,4,5,5,6,5,5.5,7,5.5,7.5,4,4]`。左右脚只以该位置相关系数参与 `0x017590D0` 的非线性迭代；其周围还包含位置掩码惩罚 `0x0175C030`、阈值调整、迭代与整数取整。因此不存在一个适用于每名球员的固定 CA/弱脚点换算率。

### `0x017590D0` / `0x0175C030` 与关键原生指令

- `0x017590D0` 范围 `0x017590D0..0x01759BFE`；位置掩码两处调用 `0x0175C030` 的 call site 为 `0x017592DB`、`0x0175947B`，位置加权器调用点为 `0x017594A7`。加权输出随后进入 `0x017595B8..0x01759963` 固定点迭代。
- 定点关键指令：`0x017595C2 mov eax,ebp; 0x017595C4 imul rax,rax,0x55555556; 0x017595CB shr rax,0x20`（位置惩罚缩减）；`0x017595D9 xor edx,edx`；`0x01759656..` 用 `dx` 计算 `min(dx/4,K)` 并以 `5*(6+e/20)` 构造目标；`0x017597F4 divsd xmm11,xmm12` 得到加权均值，之后 `0x01759879..0x01759963` 迭代修正/退出。
- `0x0175C030` 范围 `0x0175C030..0x0175C19D`，输入为位置掩码和位置熟练度聚合；`0x0175C041..0x0175C07E` 按 GK/后卫/中场/前锋组设置计数，`0x0175C0E5..0x0175C106` 基于掩码分支调整组数，`0x0175C152..0x0175C169` 计算平方/立方惩罚，`0x0175C16B..0x0175C184` clamp `[40,140]` 后减 40。本函数不读取脚属性。脚影响经 `0x017581E0` 进入 CA 属性向量，而非通过该位置惩罚直接扣减。

足部路径原始指令（由 `t25_re_toolkit.py disasm` 对固定 RVA 定点反汇编）：

```text
0x017583B9 movzx r13d, byte ptr [r12 + 0x2f]
0x017583BF movzx r12d, byte ptr [r12 + 0x30]
0x0175841E cmp   r13b, r12b
0x01758421 cmovg r12d, r13d
0x01758425 test  r12b, r12b
0x01758428 jg    0x01758450       ; 正权重转 float；否则使用 position fallback
0x01758433 cmp   r11, 0x18        ; 左脚槽位
0x01758437 cmp   byte ptr [r14+r11+0x17], 0x64
0x0175843D jne   0x01758370
0x01758462 cmp   byte ptr [r14+0x2f], 0x64
0x01758467 jne   0x01758370
0x0175846D cmp   byte ptr [r14+0x30], 0x64
0x01758472 jl    0x01758386       ; skip left slot in this condition
0x01758351 add   r10b, 0xf6        ; position rating - 10
0x0175835C cvtsi2ss xmm3, r10d
0x01758368 ...                     ; compute position factor
0x01758370 mulss xmm4, xmm3
0x01758374 divss xmm4, xmm1        ; 10.0f
0x01758378 addss xmm4, dword ptr [rsi+r11*4+0x3c]
0x0175837F movss dword ptr [rsi+r11*4+0x3c], xmm4
```

右脚的 `0x01758433` 一支在进入左脚特殊分支前先比较索引 25，`0x01758433` 后的 byte==100 检查会将右脚 100 的槽位跳过。更完整字节级跳转上下文见原始 DLL 定点反汇编；摘要保留真正造成读取、选择、缩放、skip 的 RVA。

### 全库弱脚边际验证

脚本 `verify_live_foot_sensitivity.py` 使用 broker 只读读取 32,886 名球员；对每名球员分别将原始 Left/Right Foot 加 1（仅值小于 100 时），用 T25 native-equivalent `recommended_ca()` 重算并记录 CA 差。无写内存。

| 属性 | 可加 1 的人数 | CA 差值分布 |
|---|---:|---|
| Left Foot | 25,398 | 0: 19,847；+1: 5,550；+2: 1 |
| Right Foot | 7,482 | 0: 5,804；+1: 1,678 |

未达 100 的脚属性才计入相应分布；每人同时进行完整最佳位置 RCA 重算。这说明 raw +1 的 CA 效应依球员上下文离散变化，绝非线性常数。全体人数、方法和统计详见 `live_foot_sensitivity.json`。

## 2. 位置重训 / Versatility 搜索

检索 `runtime/live_t25/rtti_all.txt` 及 DLL 的有关符号/字符串，定位到：

- `PLAYER_TRAINING_NEW_POSITION_ACTION`：Type Descriptor `0x058228E0`，vtable `0x04E2EE68`。相关 `0x03BA9640`、`0x03BA9710`、`0x03BA97E0` 的反汇编显示通用 action/event 参数解析、序列化/分发；不是熟练度每日增减循环。
- `PERSON_TRAINING_NEW_POSITION_UI_HANDLER`、`PLAYER_CAN_DISCUSS_TRAINING_NEW_POSITION_PROGRESS_RULE` 等 RTTI 类型只证明 UI/规则实体存在，不能证明增长数学。
- `Versatility` 是 `player+0x190` 的原始属性（1–100）；CA 引擎读取属性向量，但实时 `15×54` CA position 权重表中的 Versatility 项为 0。没有定位到该字段对 position-training tick 的消费函数。
- 字符串查找发现 6 个 `new_position`，但没有 `Position Training` 或 `Retraining` 精确字符串。名称/handler 并不足以确定每日公式。

**未恢复**：每日增加量、何时 clamp、停训衰减、年龄与 Versatility 系数、多位置变化触发 RCA/CA 重算的完整调用链。不能由 UI 行为或字段布局外推这些常数。

## 3. 15–20 岁身高/体重发育搜索

- 已知身高字段 `player+0x22E` 为 u16 厘米（见 `tracks/t25_training_growth/out/verify_training.py`）。RTTI 有 `HEIGHT_TABLES@db`、`PLAYER_HEIGHTS_TEMPLATE@db`、`DEBUG_PLAYER_HEIGHTS_TEMPLATE@db` 与 `PLAYER_PHYSIQUE_DATA@simatch`。
- `HEIGHT_TABLES@db` vtable `0x04DF6D28` 的 `0x00BEF6E0` 只调用 `0x00BEF170` 与通用 `0x04997CF0` 分配/销毁辅助程序，不是识别出的成长方程。
- 对前 5,000 个实时球员只读探测 `+0x230` 得到的 u16 值集中在 1–5，故**不能**当作 kg 字段。没有确认体重偏移，也没有纵向体重/身高变化样本。

**未恢复**：15–20 岁身高/体重随日期的变更 routine、发育曲线、随机项、阈值与体重存储格式。静态年龄截面不能构成发育公式。

## 4. 全库实时 CA/RCA 验证

- broker 自动发现 PID `29412`，FM27 build `26797085`，只读获取 player array raw count **32,886**；有效解码 **32,886/32,886**。
- live native-equivalent CA/RCA vs stored CA：MAE `1.1237`、RMSE `1.5225`、`|delta|≤2` 比率 `92.40%`。该值是 solver 与存储 CA 的一致性，不应误写成绝对逐人相等。
- 无 debugger、无断点、无暂停线程、无写内存；数据来自 `scripts/t25_live_broker.py` 的 `PROCESS_VM_READ` 通道。
- 文件：`live_ca_verify.json`、`live_foot_sensitivity.json`、`verify_result.json`。
