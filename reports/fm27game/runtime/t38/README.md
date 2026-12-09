# T38 全权限动态工具链

把之前的"只读红线"全部拆掉：读写内存、挂调试器、下断点、改寄存器、远程分配、
桌面驱动全部可用。**唯一的保留是写前自动备份**——它不阻止任何操作，只保证改坏了能一键还原。

## 文件

| 文件 | 作用 |
|---|---|
| `scripts/t38_frida.py` | **Frida 插桩（首选）**：Hook 抓参数/返回值、Stalker 追调用、远程调用函数 |
| `scripts/t38_kernel.py` | 全权限内核：读写/线程/寄存器/断点/调试器/特征码 |
| `scripts/t38_trace.py` | 函数调用追踪：抓参数、调用者、栈参、指针解引用 |
| `scripts/t38_rip_sampler.py` | RIP 采样剖析：不断点也能看哪段代码在跑 |
| `scripts/t38_snapshot.py` | 全进程快照 / 回滚 / 跨快照差分 |
| `scripts/t38_desktop.py` | 窗口驱动：自动推进游戏日期 |
| `scripts/t38_selftest.py` | 端到端自检（合成靶子，不需要 FM） |

自检状态：**9/9 通过**。Frida 远程调用/Hook 已验证（`7+35=42`，参数与返回值正确）。

## 最重要的一条：用 Frida 直接调用游戏函数造 oracle

之前所有轨道卡在"没有 ground truth"。`t38_frida.py call` 直接解决：
把任意输入喂给游戏自己的函数，拿它的返回值当真值。

```bash
# 给 CA 求解器 0x17590D0 造 oracle
# 输入：69 字节块（15 个位置熟练度 + 54 个属性）
python scripts/t38_frida.py --name fm.exe call --rva 0x17590D0 \
    --alloc-hex 0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c<54个属性字节> \
    --arg1 150 --arg2 12 --arg3 0
```

这意味着：**不需要存档、不需要打比赛、不需要真实球员**，就能无限量生成
"属性向量 → RCA" 的配对，用来回归任何一个还没闭合的纯函数
（身价裁剪、星级评分、位置惩罚、熟练度系数……）。

注意：只能调用**无副作用**的纯计算函数。有全局状态/会写对象的函数不要直接 call，
改用 `hook` 观察真实调用。

## Frida 三种用法

```bash
# 1. Hook：抓参数 + 返回值 + 调用链（无 4 槽限制）
python scripts/t38_frida.py --name fm.exe hook --rva 0x1605D50 \
    --max 200 --deref 2 --deref-size 128 --ret

# 2. Stalker：记录目标函数调用了谁（追调用图）
python scripts/t38_frida.py --name fm.exe stalk --rva 0x34B0E0 --seconds 15

# 3. Patch：改指令（自动处理页保护，回读校验）
python scripts/t38_frida.py --name fm.exe patch --rva 0x1605D50 --hex 31c0c3
```

## 快速开始

```bash
# 找到进程
python scripts/t38_kernel.py --name fm.exe probe

# 读一段内存
python scripts/t38_kernel.py --pid 21872 read --addr 0x7ff6... --size 64

# 写（自动备份，可撤销）
python scripts/t38_kernel.py --pid 21872 write --addr 0x... --hex 90909090
python scripts/t38_kernel.py --pid 21872 rollback

# 特征码扫描
python scripts/t38_kernel.py --pid 21872 scan --pattern "48 8B ?? E8" --module game_plugin.dll
```

## 三个攻击配方

### 配方 A：身价 `0x1605D50` —— 把"参数语义未闭合"变成数据

这条是投入产出比最高的。已经有 39,210 条指令的拆解和 32,881 个真实身价当 oracle，
缺的只是"这个函数到底收到什么参数"。

```bash
# 1. 抓 300 次调用的全部参数
python scripts/t38_trace.py --pid 21872 --rva 0x1605D50 --max 300 --deref 2 --deref-size 96

# 2. 看调用者分布——谁在调它，决定了触发场景
#    （输出里 callers 就是答案）

# 3. 抓一次"单个球员估值"的调用，把 rcx 指向的 person 结构 dump 出来，
#    和 32,881 个已知身价做回归。参数语义自然浮现。
```

关键点：`rcx` 大概率是 person 对象指针。`--deref 1 --deref-size 512` 直接把对象头抓下来，
和已知偏移表对齐，就能确认它读的是 CA、PA、年龄、合同还是声望。

### 配方 B：比赛 AI —— 先用 RIP 采样缩小包围圈

完整逐帧 FSM 靠静态读不出来，但可以先知道"比赛时哪些函数在热跑"。

```bash
# 比赛进行中执行，30 秒采样
python scripts/t38_rip_sampler.py --pid 21872 --seconds 30 --interval 0.005 \
    --module game_plugin.dll --top 40 --csv hot.csv

# 对比：暂停/菜单状态再采一次，差集就是比赛专属逻辑
python scripts/t38_rip_sampler.py --pid 21872 --seconds 30 --module game_plugin.dll --json idle.json
```

拿到热函数列表后，对 Top 10 逐个下断点抓参数：

```bash
python scripts/t38_trace.py --pid 21872 --rva 0x34B0E0 --max 200   # 动量处理区
python scripts/t38_trace.py --pid 21872 --rva 0x35D890 --max 200   # 四字符 key 分派
```

### 配方 C：每日 Tick —— 跨日差分直接给出"哪个字段变了"

```bash
# 一次跑完：推进 7 天，每 7 天抓一次快照
python scripts/t38_desktop.py --pid 21872 advance --days 7 \
    --snapshot-every 7 --snap-dir runtime/t38/diff

# 差分
python scripts/t38_snapshot.py diff runtime/t38/diff/T0_2027-d305.fmsnap \
    runtime/t38/diff/T7_2027-d312.fmsnap --min-delta 4 --top 60 \
    --json runtime/t38/diff/day7.json
```

差分结果就是"7 天里游戏改了哪些内存"。球员 CA、体能、训练进度、转会兴趣
全在里面，按地址归属到模块/对象后，字段语义可以直接读出来。

## 断点用法

```python
from t38_kernel import Kernel

k = Kernel.attach("fm.exe")
k.bp_sw(addr)                                  # 软件断点
k.bp_hw(addr, kind="write", size=8)            # 硬件写断点（找"谁改了这个字段"）
k.debug_loop(seconds=30, on_event=lambda e: print(e))
```

硬件写断点特别适合回答"谁把球员年龄改了"这类问题——不用扫全 DLL。

## 安全网

每次写入自动：
1. 备份原字节到 `runtime/t38/backup/<时间>_<pid>_<地址>_<长度>.bin`
2. 追加 WAL 到 `runtime/t38/wal.jsonl`
3. 写完回读校验，不一致直接抛错

撤销：
```bash
python scripts/t38_kernel.py --pid 21872 rollback     # 本次会话全部写入
python scripts/t38_snapshot.py --pid 21872 restore runtime/t38/diff/T0_2027-d305.fmsnap
```

**建议**：任何批量修改前先 `snapshot take`，比逐个 rollback 可靠。

## 已知限制

- **RIP 采样抓不到极短函数**（执行时间 < 采样间隔）。FM 的核心逻辑函数通常几百到几千条
  指令，能抓到；6 字节的小函数抓不到，这是采样法的固有限制。
- **硬件断点只有 4 个槽**，且对所有线程生效。
- **`t38_desktop.py advance` 需要交互式桌面会话**。非交互（服务/后台）下窗口枚举会返回 0，
  这是 Windows 会话隔离，不是代码问题。
- **快照体积**：FM 进程约 4 GB 常驻，全量快照约 2–3 GB（压缩后更小）。用 `--only-module`
  或调小 `--max-region` 可以只抓关心的区域。
