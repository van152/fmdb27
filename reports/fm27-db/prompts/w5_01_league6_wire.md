# W5-01 — FM27 联赛 6 大主表非 `this` 子对象/数组 Wire Join 深挖（L3）

> 执行模型：`gpt-6.2-sol@CH-B`（Wave 1 #1）
> 目标工作区：`<fm27-db>`
> 严守 `AGENTS.md` 所有硬约束：外部目录严格只读、禁止启动 `editor.exe`/`fm.exe`、不碰其他并行任务的脚本/目录、所有脚本 `import fm27_config as cfg`、使用 `py -V:3.12 -B`、证据诚实分级（L3，L4=0），禁止猜测或跳字节。

---

## 1. 背景与痛点

当前 `reports/ext2_master_l3_schema.json` 与 `scratch/w3_03_summary_named/out/fm27_named_columns_79of79.json` 在**做联赛最核心的 6 张编号表**上字段具名率严重偏低：

| 表 | 实体类 | `w2_01` Wire 列数 | 当前明确具名 (`w3_03`) | `reads_this / reads_total` |
|---|---|---:|---:|---:|
| `server/25` | `COMP` | 188 | 10 (5.3%) | 732 / 3,383 (21.6%) |
| `server/3` | `CLUB` | 131 | 9 (6.9%) | 84 / 599 (14.0%) |
| `server/24` | `TEAM` / `NATIONAL_TEAM` | 91 | 12 (13.2%) | 432 / 648 (66.7%) |
| `server/10` | `NATION` | 108 | 5 (4.6%) | 492 / 3,084 (16.0%) |
| `server/9` | `NATIONAL_TEAM_CONTAINER` | 281 | 27 (9.6%) | 1,200 / 5,439 (22.1%) |
| `server/21` | `STADIUM` | 78 | 27 (34.6%) | 492 / 948 (51.9%) |
| **合计（6 表）** | — | **877** | **90 (10.3%)** | — |

（同步也顺带覆盖对应的 client 镜像表 `client/25`, `client/3`, `client/10`, `client/9`, `client/21`。）

**根因已查明**：
1. `ext2_join_wire.py` 只匹配直接写入行对象 `this` 内存范围的读操作（`reads_this`），**把 60%～85% 写向行内子对象、vector/数组、字符串池、指针解引用的读操作（`reads_non_this`）全部丢弃了**；
2. `ext2` 的 `global_exact_primary` 跨类兜底造成了明显误挂（例如 `CLUB` 偏移 `0x8` 被误挂为 `APPEARANCE_MONEY_INFO` 的 `play`）；
3. `array_region` 区间启发式把十几个不同偏移粗暴挂成同一个 4CC（例如 `COMP` 把十余个偏移全挂成 `CPdl`）。

---

## 2. 已有本地资产（直接复用，避免重复造轮子）

- `scratch/w1_01_unicorn/out/wire_traces_79of79.json`（62.9 MB 原始 Unicorn 读流轨迹）
- `scripts/w2_01_fm27_reader.py`、`scripts/w2_01_layouts.py`、`scripts/w2_01_grammar.py`（6 表精确 wire 列路径定义，含 `0/0`, `0/1`, `10/3` 等路径）
- `scratch/ext2_l3_semantics/out/fourcc_mem_map.json`、`static_read_plan.json`、`big3_field_rows.json`、`fm27_vtable_index.json`
- `scratch/ext2_l3_semantics/out/ida/funcs/`（1,308 份 Hex-Rays `.c` 反编译，只读复用）
- `scratch/ext3_deep_closure/out/ida/funcs/`（122 份补齐 `.c` 反编译，只读复用）
- `reports/ext3_master_l3_schema_v2.json`、`scratch/ext3_deep_closure/out/big3_deep_closure_v2.json`
- `scratch/w3_03_summary_named/out/fm27_named_columns_79of79.json`（旧版基线）
- `cfg.FM27_SCHEMA_INDEX`（官方 106 XML 字段英文名与枚举）
- 如上述 1,430 份 `.c` 仍有缺失的子读取器 VA，允许复制 `cfg.SRC_EDITOR_I64` 到本任务专属 `scratch/w5_01_league6_wire/fm27_editor_work.i64` 用 `idalib` 补反编译（严禁打开源 IDB）。

---

## 3. 核心任务要求

1. **编写 `scripts/w5_01_league6_wire_join.py`**（可按需要拆辅助模块 `scripts/w5_01_*.py`）：
   - 针对 **6 大主表 + 5 张 client 镜像表**（共 11 张：`server/25, client/25, server/3, client/3, server/24, server/10, client/10, server/9, client/9, server/21, client/21`）：
   - **彻底解决非 `this` 读流对齐**：结合 `w2_01` 精确 wire 列路径、`slot[17]` 反编译代码（`static_read_plan` + `ida/funcs/`）以及必要时定向 Unicorn/静态追踪，还原每一条 wire 列（包括子对象字段、数组/vector 元素、长度前缀字符串、外键 ordinal/dbid 引用）对应的：
     - 归属类（本类 / 基类如 `TEAM_BASE`、`TEAM_CONTAINER` / 嵌套子对象类）
     - `mem_off`（或 `subobj_ptr_off + inner_off` / `vector_off[i].inner_off`）
     - 精确 4CC（禁止任何跨类 `global_exact_primary` 误挂！）
     - 官方英文名 + 中文业务含义 + 枚举取值（来自 `FM27_SCHEMA_INDEX`）
     - 精确 L3 证据链（`reader_va:line` + `prop_handler_va:line` + 必要时的外键命中率）
   - **清理历史误挂与歧义**：
     - 显式清除 `global_exact_primary` 跨类误挂（如 `CLUB` `0x8` 误挂 `play`）；
     - 拆细 `array_region`（逐偏移核对 `slot[17]` 与 `slot[2]`，能精确区分的拆出各自真实 4CC，确实属于同一数组的标明数组角色与元素索引/语义，而不是重复贴假主键）。
   - **诚实保留负证据**：确实在 425 类属性处理器中无 4CC 的内部持久化字段，明确标 `internal_persisted`（写明 reader VA + mem_off）；确实尚未确证的标 `held`（写明阻塞 VA），绝不猜字段名。
   - **真数据抽样核验**：对每张主表抽样真实著名实体（如英超 `COMP`、曼联/阿森纳/巴萨 `CLUB`、英格兰/中国 `NATION` 及男女足双 `NTC`、老特拉福德 `STADIUM`、一线队 `TEAM`），把新解码出的具名字段值打印成可读卡片做 L2 常识交叉核验（例如联赛级别、球场容量、国家/城市外键、声望、颜色、男女足标识等）。

2. **CLI 与验收标准**：
   - `py -V:3.12 -B scripts/w5_01_league6_wire_join.py --help`（rc=0）
   - `py -V:3.12 -B scripts/w5_01_league6_wire_join.py --build`（产出全部 JSON + REPORT + DONE，rc=0）
   - `py -V:3.12 -B scripts/w5_01_league6_wire_join.py --selftest`（校验零跨类误挂、6 表覆盖率跃升统计、著名实体抽样断言全部通过，rc=0）

3. **输出目录（仅写本任务专属目录）**：
   - `scratch/w5_01_league6_wire/out/league6_wire_schema.json`（11 张表每条 wire 列的完整语义绑定，兼容供 Wave 2 数仓与词典直接消费）
   - `scratch/w5_01_league6_wire/out/league6_showcase_samples.json`（著名联赛/俱乐部/国家/NTC/球队/球场真实抽样卡片）
   - `scratch/w5_01_league6_wire/out/coverage_delta.json`（每张表 old vs new 具名列数、覆盖率跃升、清除误挂数、剩余 `internal_persisted`/`held` 明细）
   - `scratch/w5_01_league6_wire/out/REPORT.md`（中文完整报告）
   - `scratch/w5_01_league6_wire/out/DONE.md`

---

## 4. 量化目标

- 6 大 server 主表（877 列）明确具名率从 **10.3% (90/877)** 显著跃升（目标 **≥ 55%～70%+**，若某表因大量纯内部/未名字段无法达到，逐条给出 L3 负证据，确保 `named + internal_persisted_proven` 接近闭合）；
- `global_exact_primary` 跨类误挂数 = **0**；
- 所有 `--selftest` 退出码 = **0**。
