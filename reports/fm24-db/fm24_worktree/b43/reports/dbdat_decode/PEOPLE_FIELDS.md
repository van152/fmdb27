# b36 — people_db 人物业务字段解码（PEOPLE_FIELDS）

任务书：`prompts/b36_people_fields.txt`。只读研究工作区：不启动游戏/编辑器，所有结论以"本机安装 + 静态证据"为限。

## 证据等级口径（遵循 README）

- **L1**：自家解码器复读安装盘字节（自洽，无独立参照）。
- **L2**：与独立参照等值（公开事实、`pl_hist_dt` 预言机、双源交叉）。
- **L3**：`fm.exe` 静态证据（IDA / 类名字符串）。
- **L4**：游戏/编辑器真实加载验收 —— **本任务 0 项，未尝试**。

脚本 `scripts/modding_people_fields.py`（`python -I` 可重跑）；机读映射 `people_field_map.json`（`--map`）；验证数据 `people_field_verify.json`（`--verify`）；全量实测脚本 `tmp_b36/verify_hw_cex.py`；探针与逐条证据见 `tmp_b36/PROGRESS.md`（P1–P19）。

## 1. 验收线结论

| 任务书验收项 | 目标 | 实测 | 等级 |
|---|---|---|---|
| 身高+体重 | ≥20 人解出且与公开一致 | **22/22 解出**；精确匹配身高 15/22、体重 16/22；\|Δ\|≤2 身高 22/22、\|Δ\|≤6 体重 22/22 | L2 |
| DOB 自检 | 与已解表一致 | 22/22 与公开生日一致 | L2 |
| CA/PA | 合理偏移 + 值域验证 | 5×u16 向量值域 0..200、CA≤PA 98.3%；公开无精确 CA/PA 表，字段**名称**未坐实 | L2 弱 |
| 俱乐部 Pcti | `pl_hist_dt` 预言机 ≥10 人 | variant2 +30：eq_last 208,600 / in_seq 42,385（515,579 可比行） | L2 |
| 合同到期 Pcex | 给到可给置信度 | 249,701/662,324 = 37.7% 真实日期；5 人外部事实吻合 | L2 |
| 位置向量 / 40×PDxx 属性块 | 给到可给置信度 | **未解**（初探见 P19，未定级） | 负结果 |

## 2. 数据结构（已确立）

### 2.1 basic_people_db.dat（摘要行，L1 自洽）
- 解压 54,060,043 B = `<u32 count=658,011><u8 flag>` + 658,011 条变长记录，顺序消费到 54,060,034（余 9 B）。
- 记录 = `<u8 0x11><u8 class>` + class 字段 + `<u32 ordinal><u32 duni><u32 duni>`；ordinal 连续 0..658,010（658,011/658,011），duni 双写（658,011/658,011）。
- class id 1..5 对应 `fm.exe` 内类名字符串：`ACTUAL_NON_PLAYER`(34B/9,839)、`ACTUAL_PLAYER`(83B/646,977)、`ACTUAL_PLAYER_AND_NON_PLAYER`(80B/1)、`OFFICIAL`(34B)、`RETIRED_PERSON_NAME_STRINGS`(22B/1,193)（L3 名称，L1 结构）。
- **负结果**：摘要行 83 列里没有身高/体重的稳定明文偏移（最佳命中 2/22 = 随机水平）。

### 2.2 people_db（完整人物行）
- 解压 400,443,970 B；662,324 条行，每行以 `<u32 ordinal><u32 pid><u32 pid>` 结尾（同 basic trailer）；行均 ~604 B。
- 186,084 个姓名锚点，每个恰好落在 1 行；name/DOB 锚 = `FF FF FF FF 00 | u32 len | UTF-8 name | u32 packed DOB`（b34 已定，未改）。
- 行首 = `u32 ordinal | u8 variant`，字段偏移随 variant 与变长内容漂移（pid 的 duni 相对 DOB 锚偏移 282..1380 B）。

## 3. 字段映射（详见 people_field_map.json）

| 字段 | 偏移（基准） | 类型 | 置信度 | 证据 |
|---|---|---|---|---|
| row ordinal | +0（行首） | u32 | high | 49,210/50,000 行首 = 自身 ordinal（P9，L1） |
| variant | +4（行首） | u8 | high | 全量分布（P1/P2，L1） |
| 声誉/能力向量 | +5（行首） | u16[5] | medium(值)/low(名) | CA≤PA 98.3%，CR7 world=200（P11/P15，L2 弱） |
| **Pcti 当前俱乐部** | +30（行首, v2） | u32 | high | eq_last 208,600 / in_seq 42,385（P14，L2） |
| **身高/体重 R2** | +99/+102/+105（行首, v1） | u8 | high | 10 名 v1 球员（P13，L2） |
| Pcjd 加盟日 | +108（行首, v2） | u32 packed | high | 100,821 人命中 hist joined_day（P17，L1/L2） |
| **身高/体重 R1** | +126（行首, v2） | u16 weight + u16 height | high | 12 名 v2 球员，全量精确 15/22、16/22（P13，L2） |
| Pcti（v1） | +136（行首, v1） | u32 | medium | other 率偏高，疑有子布局（P14） |
| Pcjd（v1） | +148（行首, v1） | u32 | low/medium | 883 命中（P17） |
| **Pcex 合同到期** | rel(DOB)+579 | u32 packed | high | 249,701 真实日期，5 人外部吻合（P16，L2） |
| Pcjd（DOB 相对） | rel(DOB)+108 | u32 packed | high | Messi 2023-07-15 等（P8，L2） |
| Pdob | rel(DOB)+797 | u32 packed | high | 22/22 公开生日（P8，L2） |

packed date = `(year << 16) | 1-based day_of_year`；`1900-01-01`（0x076c0001）为 null 哨兵。

### 身高/体重双规则（P13）
- **R1（variant 2）**：`53 ff 00 00 01 | u16 weight_kg | u16 height_cm`，行首 +126。12 名主球员：Messi 67/169、Mbappé 73/178、Busquets 76/189、De Gea 76/192、Haaland 94/195、Bellingham 75/186、Courtois 96/200、Neuer 93/193、Kimmich 75/177、Salah 72/175、Iniesta 68/171、Ramos 82/184。
- **R2（variant 1）**：`01 00 6c 07 00 ff | flag | 00 | u8 weight | u8 height`，+99/+102/+105（因变长字段漂移）。10 名：Piqué 85/194、Zidane 80/185、Beckham 75/183、Maldini 85/187、Rooney 83/178、Lampard 88/184、Gerrard 79/186、Puyol 80/178、Ferguson 77/182、Drogba 91/189。
- **b34 负结果的成因已定位**：b34 从 DOB 锚往后搜 512 B，而该字段位于 DOB/姓名锚**之前**的行头区，故窗口刚好错过。
- **覆盖率边界**：R1/R2 模式仅 76,090/662,324 行（11.5%）命中——并非全库通用；variant2 玩家行 4.4%、variant1 31.5%、variant3 65.1%、variant4/5 0%。

### 合同到期 Pcex（P16）
- 规则：行内 `ff ff ff ff ff ff ff | u32 packed | 01 00 6c 07 | u16 Pces`。
- 全量：块命中 448,255/662,324；真实日期 249,701（37.7%），null 哨兵 198,554，整块缺席 214,069。到期年 top：2024=134,914 / 2023=53,017 / 2025=31,897 / 2026=12,503。
- 外部事实吻合：Messi/Busquets 2025-12-31、Alba 2024-12-31、Mbappé 2024-06-30（真实夏窗到期）、Haaland 2027-06-30（真实续约）。Pces 类型：3=447,826（主值，疑 Full Time）、0=428。

## 4. 复跑命令

```powershell
cd <work-root>\fm24
py -V:3.12 -I scripts\modding_people_fields.py --selftest   # 结构自检 6/6 true
py -V:3.12 -I scripts\modding_people_fields.py --map --out reports\dbdat_decode\people_field_map.json
py -V:3.12 -I scripts\modding_people_fields.py --verify      # 22 人交叉验证 JSON
py -V:3.12 -I tmp_b36\verify_hw_cex.py                       # 全量身高体重 + 合同普查
```
注：工作区依赖 `zstandard`（cp312）在 `<work-root>\tools\python`，需用 Python 3.12（`py -V:3.12`），不要用 3.13/3.14。

## 5. 残余 unknown / 未定级（如实列）

1. **位置向量（Pgoa..Pace）与 40×PDxx 属性块未解** —— P19 初探（门将 +40..+48 全 0、+49 附近 1..20 数值块）语义未验证，未定级。
2. **CA/PA 字段名称未坐实** —— +5 u16[5] 的值域与单调性成立，但 person.xml 无 CA/PA 码（在 player.xml 侧），只能按值域+人名合理性分级，L2 弱。
3. **行内 Pcwg 工资 / Pmsq / Psnu / Pnti 第二国籍排序**未完全定型。
4. **variant 1 子布局**未穷尽（+136 俱乐部 other 率 33,368，疑另有分支）。
5. **C. Ronaldo 姓名锚**在 `--verify` 报 "name anchor not found"（22 人里 21 人进 checks），属已知样本锚缺失，不影响全量规则。
6. **L4 真机加载 = 0 项**：本任务未加载游戏/编辑器，所有数值等级的边界以 §证据口径为准。
