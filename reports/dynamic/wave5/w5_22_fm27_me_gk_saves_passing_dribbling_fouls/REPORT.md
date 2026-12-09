# W5-22　FM27 门将扑救、传球、盘抢与判罚

[待进一步动态验证] 已还原门将属性标志、球门投影、候选球员评分与排序、单坐标扰动及裁判对象掩码。扑救、传球、盘抢和判罚的同回合原生对照为 0，未取得三组动作的最终属性权重。下文区分每个函数实际写回的值和仍缺失的场上输出。

## 构建与方法

[L3-静态反汇编确认] game_plugin.dll，Steam build 26797085，406,938,072 字节，ImageBase 0x180000000，SHA-256 为 4781439443abfb4b8197de03f1bed5b76063c862d014cfe01c5f54d83c9875ee。依 docs/TRUTH_TABLE.md 使用 RVA，核心搜索区间为 [0x4700000,0x49B0000)。验证器从 PE 异常目录取得指令边界，回读调用目标、跳表和 RIP 常量。区外函数另行注明。逐指令原始字节见 instructions.txt。

## 门将扑救与出击

[L3-静态反汇编确认] 0x48BC3F0 的调用点包括 0x48B6AC4、0x48D74BF、0x4908AAD、0x490A3CB。0x48C0FC6 分支先将 [r15] 除以 xmm5，再乘 3.66f；单精度舍入后以两次 ucomiss 和 cmova 夹到 [−3.66,+3.66]。0x48C1005 写入输出指针。边界位型为 0xC06A3D71 和 0x406A3D71，对应半个球门宽度。goal_projection 实现该投影。

[L3-静态反汇编确认] 区外 0x1DAADAC 的直接字节路径等权累加 Aerial Reach +0x16B、Command of Area +0x16C、Handling +0x16A、Kicking +0x16E、One on Ones +0x172、Reflexes +0x174、Rushing Out +0x17F。当 r12b=0，0x1DAAFFA 再加 Throwing +0x16F。0x1DAB001 检查有符号和至少 118，0x1DAB008 检查有符号声望字 [rdi+0x262] 大于 7249。两者成立后装入 0x1000000000 标志。

[L4-真机动态实锤] 真值表 B 段已用历史实机快照确认 ACTUAL_PLAYER+0x22E 是厘米身高，类型 u8。

[L3-静态反汇编确认] 完整核心区内，小端字节 2E 02 00 00 匹配 20 处。显式 +0x22E 内存操作数见 0x47E32EE 和 0x47E3A5E，均以 rsp 为基址，分别写 2 字节和读 16 字节。JSON 的 height_search 保存逐项结果。

[L3-静态反汇编确认] 区外 0x7DA0A0 使用描述跳表 0x4CA5C7C 和名称跳表 0x4CA5D30。0x7DA100 将动作 ID、描述和名称传入登记函数 0x81FFF0。0x7DA3EB 加载接住动作名，0x7DA1A5 加载扑挡动作名。名称和指令地址逐项见 verification.json。

[待进一步动态验证] 缺少把 Reflexes、Handling、One on Ones、Aerial Reach、Command of Area、Positioning、Agility 和身高配对到出击时刻、可达半径、首次触球和随后球权的消费者。无法给出扑出、脱手、没收概率。

## 候选评分、名次与传球扰动

[L3-静态反汇编确认] 0x4868170 枚举 [[rsi+0x288]+0x208+i×8] 并跳过自身，+0x724 为有符号计数。0x48681C9 调用 0x4874650 刷新其他对象的分数，结果写 +0x23AC，缓存标志写 +0x23D9。自身在 0x4868C7A 调同一函数。0x487467F 以候选 +0x140 的前两维减参考记录的 XY，经逐步 f32 平方、相加、开方得基础分，记录步长为 96。

[L3-静态反汇编确认] 令 S 为候选 +0x1300 状态字，C 为 [[r9+0x298]+0x1925]，F 按队上下文 +0x718 选取 +0x1350 或 +0x1278 的字。S.bit23 或 (S.bit34 且 C 为 6 或 7) 或 F & 0x1F800 成立时，若 F & 0x7C 且 (F & 0x60)==0，加 −0.1f 乘 0x475C9B0 的有符号返回值，否则减 20f。普通路径在 (S & 0x6200000 或 S.bit34 且 C 为 1 或 2) 且 (F & 0x300)==0 时加 20f。

[L3-静态反汇编确认] 0x4874754 后，F & 0x90 非零加 20f，其中 bit4 置位再加 20f。其余分支若 (F & 0x6D)==0 且上下文 +0x3430 指针不同于候选，减 10f。横向修正在 F & 0x60，或 F & 0x7C 且 (F & 0x6490)==0 时生效。令 g 为 [r8+0x170] 与 [r9+0x140] 的单精度差的绝对值。g<20 时减 15f，其余仅当 g 大于上下文 +0x278 时加 20f。candidate_score 实现逐次舍入，外部 helper 返回值由调用者提供。

[L3-静态反汇编确认] 0x48667BC 取 t=[[rsi+0x298]+0x34E5]，L=clamp(ebx,t−1,t+2)。L 达到队数据 +0x722 的下限后，0x4868194 用 ucomiss/seta 比较缓存分数，自己的名次等于 1 加严格高于自己的同组人数。平分和 unordered 不加。0x486C9E5 检查名次是否不超过 L，随后置或清栈中字的 bit1。可追踪到的输出是自身资格位。

[L3-静态反汇编确认] 0x477A818 取两对象 +0x144 的单精度分量，s=3f×abs(y1−y2)，B=trunc(100f×s)。s=0 时跳过抽样，否则旧状态经 PCG32 XSH-RR 得 U，新状态为 (state×0x5851F42D4C957F2D+increment) mod 2^64。q=−B+floor(2B×U/2^32)，再逐次以 f32 除 100 和 10。B=0 且 s>0 时仍推进状态。在到达 0x477A9B3 的普通写回路径，将扰动夹到 [−2,+2]，0x477A9CB 写 [r15+0x44]=f32(f32(xmm7−xmm0)+扰动)。对象身份和方向差可使执行分流。

[待进一步动态验证] 尚缺短传、直塞、长传、传中各自的动作标识、获选接球人、期望落点和实测落点，无法把评分资格位或单分量扰动归因为传球选择或二维误差锥。Passing、Vision、Technique、Crossing、Decisions、Flair、距离、角度与压迫的传球专用系数均未确定。

## 盘抢与犯规判罚

[L3-静态反汇编确认] 0x486699E 直接调用 OI 铲球消费者 0x489DEA0 后检查 AL。0x489E427 取字节低三位，等于 3 或后续状态 bit29 置位时进入 0x489EC71，装入 −8。另一入口 0x489E448 先取 −12，bit28 清零或 [rsi+0x1E9C]==0 时转公共后续。这些寄存器初值仅描述对应路径。动作表另登记站立抢断、滑铲、双脚飞铲、拉球衣、推人以及常规和快速出牌。

[L3-静态反汇编确认] 区外 0x3195A20 读取有符号字节 A、C、D、E、F，分别对应 +0x4A、+0x4C、+0x4D、+0x4E、+0x4F。E<3 初值 0x100，E 在 3..6 初值 4，其余为 0。若 C≥15、E<16、第一虚槽返回≥15 且 (D≥13 或 F<15)，置 2。否则若 F≥15 置 1。其余在 A<11 或 (D<12 且 C<13) 时置 0x20。

[L3-静态反汇编确认] 0x3195ACB 若 D<8 且 E<8 置 0x200，否则若 E≥15 且第二虚槽返回≥15 置 0x10。其余在 F≤5、C≥15 且 (mask & 0x104)==0 时置 0x80。零掩码取 0x40。若模式低字节非零、附属标志 bit3 清零且结果含 0x304 中任一位，则返回 (result & ~0x305)+1。调用点 0x187344C 之后还有按字段阈值 OR 8 的路径。

[待进一步动态验证] 缺从攻击方 Dribbling、Agility、Pace、Acceleration、Flair 与防守方 Tackling、Marking、Positioning、Anticipation、Strength 到触球、拦截、球权变化的同回合证据。裁判掩码与实际牌色及犯规原因的桥接未证实，Strictness、黄牌、第二黄、直红、DOGSO 和危险铲球的判定公式仍开放。

## 验证与复现

[L3-静态反汇编确认] 验证器检查区块哈希、指令边界、直接调用、RIP 常量、名称表及模型边界向量。replay_score.py 从 DLL 解码评分函数，以合成内存和寄存器重放控制流，对比 candidate_score 的 f32 位型。外部 helper 使用给定返回值。逐项检查、比较数和差异数见 verification.json。

[待进一步动态验证] 本次进程查询未发现 fm.exe。现有材料没有可供本轨对照的逐回合原生结果。artifact_verification_pass 表示交付物和局部检查结果，all_pass 还要求最终动作公式闭环。

在本目录运行 py -3.14 -B reimpl_gk_pass_duels.py 和 py -3.14 -B verify_w5_22.py。

## 已核对的动作编号

[L3-静态反汇编确认] 以下名称来自第二跳表的 RIP 字符串引用。

|ID|名称|
|---|---|
|0x13|GK_SAVE_CATCH|
|0x14|GK_SAVE_CATCH_DIVE|
|0x15|GK_SAVE_PARRY|
|0x16|GK_SAVE_PARRY_DIVE|
|0x17|GK_SAVE_SPREAD|
|0x18|GK_SAVE_KBLOCK|
|0x19|GK_SAVE_BEATEN|
|0x1C|TACKLE_STANDING|
|0x1D|TACKLE_SLIDING|
|0x1E|TACKLE_TWO_FOOTED_LUNGE|
|0x1F|TACKLE_SHIRT_PULL|
|0x20|TACKLE_PUSH_OPPONENT|
|0x2A|REFEREE_GIVE_CARD|
|0x2B|REFEREE_GIVE_CARD_QUICK|
|0x2D|GK_SAVE_STRETCH|
