# 真机采集操作手册

> 本文只写“怎么跑”和“踩过的坑”。结论一律以 [`TRUTH_TABLE.md`](TRUTH_TABLE.md) 为准。

## 1. 环境

| 项 | 要求 |
|---|---|
| 系统 | Windows x64，管理员权限（`OpenProcess` + `ReadProcessMemory`） |
| 游戏 | Steam 版 FM27（build `26797085`）/ FM24（AppID `2252570`），两者都要能离线进存档 |
| Python | **3.14（`py -3.14`）**，`pefile`、`capstone`、`numpy`、`scipy`、`pandas` |
| 解释器陷阱 | 本机裸 `python` 是 3.13.14，缺 `numpy/scipy/pandas`，跑 CAS 重实现会直接报模块缺失；所有采集/验证命令统一用 `py -3.14` |
| 磁盘 | 快照落在本地 SSD（`<fm-dynamic>\captures\`），不要直接写网络盘 |
| 内存 | 采集时留 ≥6 GB 空闲；FM24 失业档实测占 `2,792.9 MB` |

二进制来源：从 Steam 安装目录拷贝到 `bin/`。换构建后必须重算 SHA-256 并更新 `TRUTH_TABLE.md` A 段，
旧 RVA 全部作废。

---

## 2. FM27 采集

```bash
# 启动 + 探针自检（确认进程、模块基址、存档已加载）
python scripts/s1_probe_fm27.py

# 全量遍历：球员 / 俱乐部 / 合同 / 职员 / 角色注册表 / 池
python scripts/wave1_dynamic_collector.py

# 原生函数直调：2000 名实机球员过 CA/RCA 求解器
python scripts/wave1_live_oracles_pass2.py

# 断点与热路径（赛中 RIP）
python scripts/wave2_live_debug_suite.py

# 干净存档差分：先 7 天，再推进到 30 / 46 天
python scripts/wave2_clean_7day_diff.py
python scripts/wave2_live_bp_and_30day.py

# Wave 4：零阻塞 inline detour + 跨夏窗快照
python scripts/wave4_fm27_halfseason_and_hook.py
```

**保存与推进要点**

- 用**纯净未就业档**（`test_unemployed.fm`）做长周期推进，避免 AI 转会/赛事噪声污染差分。
- 推进用游戏内“继续”，不要用调试器强制改日期；强制改日期会让 CA 结算链跳过。
- 每个里程碑 dump 一次全量快照，文件名带游戏内日期（`snap_t_d243` = 2026-d243，夏窗截止日）。
- 采集结束先校验 `meta.json` 里的对象计数与游戏内界面一致，再开始分析。

---

## 3. FM24 采集

```bash
# 静态锚点：PE 布局、RTTI、CA 权重表、全局符号
python scripts/scan_fm24_anchors.py

# 真机：Steam 拉起失业档 + 跳板机直调 + 对象池自动发现
python scripts/wave4_fm24_live_capture.py
```

**与 FM27 的三处关键差异**

1. CA 入口 `0x019CA010` 从 `RCX+0` 读 `pos15+attrs54`；FM27 从 `RCX+8` 读。**按 FM27 的读法在 FM24 上会整体错 8 字节**。
2. 代码在 `.sdata`（`VA 0x1000..0x557F000`），不是常规 `.text`；反汇编器要手动指定段。
3. 对象池地址每次会话都变，必须现场扫描发现（Wave 4 一次会话发现 3 个池：42,708 / 30,994 / 4,259 对象）。

`.arch` 等加壳/DRM 保护区段**不读、不 dump、不分析**。

---

## 4. 快照格式

| 文件 | 内容 |
|---|---|
| `players_sample.bin` | 球员对象原始字节（权威） |
| `players_sample.json` | 解析视图（可重生成） |
| `clubs_sample.bin` / `.json` | 俱乐部对象 |
| `pools_live.json` | 运行时对象池：起止地址、步长、对象数 |
| `singleton_*.bin` | 管理器单例（tactics / training / retirement / game_ui） |
| `meta.json` | 构建号、游戏内日期、对象计数、采集参数 |
| `*_hooks.json` | inline detour 命中统计与采样参数 |

**没有 `meta.json` 的快照不可用于结论**——无法证明它属于哪个构建、哪个日期。

---

## 5. 坑清单（都是实际踩过的）

| 坑 | 现象 | 处理 |
|---|---|---|
| 误把球员指针传给 `0x1407F20` | 第 15 槽会把球员 `CA/PA@+0x264` 直接写坏 | 该函数吃的是 `NATIONAL_TEAM_CONTAINER`，调用前核对对象类型 |
| 阻塞式 hook | 游戏卡死、跨天推进失败 | 一律用零阻塞 ring-buffer detour，主线程只写环形队列 |
| “0 命中”就判定函数无用 | 16 天推进 `0x1605D50`/`0x1407F20` 均 0 命中，但身价确实变了 6,138 次 | 0 命中只说明不在日常推进路径；真实写回入口是 `0x166E970` |
| 快照命名与提示词不一致 | 提示词写 `snap_t_jan/feb/apr`，实盘是 `snap_t0`/`snap_t_hook10`/`snap_t_d243` | **以 `captures/` 实盘为准**；派发前先 `ls` |
| 把 `+0x3F0` 当球员字段 | 读出 1216 B “异常数据” | 那是越过 `0x3C8` 对象尾部读到了相邻对象的 vtable |
| 单例 dump 当计数器 | `retirement_manager` 数值跨会话漂移 51% | 里面是堆指针，不是标量；别做跨会话比较 |
| 采集器重复计数 | 22 条热 RIP 每条都恰好命中 67 次 | 轮次伪影；按轮次去重后再统计 |
| 长输出撑爆通道 | minimax@CH-C 通道在 ~892 KB 上下文处卡死 | 工具输出写盘，只回摘要；单次输出 >200 KB 必须落盘 |
| 超长会话收尾异常 | astra 在尾声吐裸 `tool_call` 文本而非调用 | 用脚本从文本无损提取参数后重放，不要重跑整轨 |
| 把 luna 派去深挖 | 3 分钟写出“证据受限”报告就收工，判 fail-closed | luna 只做回归/对账/打包 |

---

## 6. 采集后的第一件事

不要直接开分析。先做三项核对：

1. `meta.json` 的对象计数 vs 游戏内界面数字；
2. 随机抽 20 个球员，`.bin` 里的 CA/PA 与游戏界面一致；
3. 二进制 SHA-256 与 `TRUTH_TABLE.md` A 段一致。

三项任一不过，这批快照不进分析，直接重采。
