# b57 HANDOFF — people_db 人员字段

更新时间：2026-11-17T15:20+08:00（真实本机时间）
工作树：`<work-root>\fm24_worktree\b57`；主树只读源：`<work-root>\fm24`。
本轮未启动游戏/Editor/pi/子代理，未 attach，未提交/推送。

## 1. 交付（可复现）

| 产物 | 路径 | 说明 |
|---|---|---|
| CLI | `scripts/b57_people_fields.py` | `--help/--source-root/--out/--selftest/--scan/--person/--tests/--hist-check/--limit/--ids/--seed` |
| 覆盖索引 | `reports/b57_people_fields/FIELD_COVERAGE.json` | proven=21 / candidate=11 / unknown=7 |
| 全表普查 | `reports/b57_people_fields/SCAN_FULL.json` | 658,011 行，含输入 sha256 与未知 span 指纹 |
| 行为测试 | `reports/b57_people_fields/TEST_REPORT.json` | 13/13 PASS，rc=0 |
| 自检 | `scratch/b57_people_fields/selftest.json` | 17/17 PASS，rc=0 |
| 独立对照 | `reports/b57_people_fields/HIST_CHECK.json` | pl_hist_dt 样本 2000 行，rc=0 |
| 单人样例 | `person_7458500.json`、`person_mbappe.json`、`person_v5_sample.json` | 字段级输出 + unknown span 指纹 |

真实命令与退出码：

```powershell
py -V:3.12 -I scripts/b57_people_fields.py --help                                                      # rc=0
py -V:3.12 -I scripts/b57_people_fields.py --selftest --out scratch/b57_people_fields/selftest.json    # rc=0 17/17
py -V:3.12 -I scripts/b57_people_fields.py --coverage --out reports/b57_people_fields/FIELD_COVERAGE.json  # rc=0
py -V:3.12 -I scripts/b57_people_fields.py --tests --out reports/b57_people_fields/TEST_REPORT.json    # rc=0 13/13, 44.7s
py -V:3.12 -I scripts/b57_people_fields.py --scan --out reports/b57_people_fields/SCAN_FULL.json       # rc=0, 38.3s
py -V:3.12 -I scripts/b57_people_fields.py --hist-check --limit 2000 --out reports/b57_people_fields/HIST_CHECK.json  # rc=0, 17.6s
py -V:3.12 -I scripts/b57_people_fields.py --person 7458500 --out reports/b57_people_fields/person_7458500.json       # rc=0
```

输入固定（默认校验 sha256；`--no-hash-check` 仅审计用）：

- `archive/people_bins/people_db_streamed_b22.bin` 400,443,970 B
  sha256 `21686a985e32ebaf8ced73478058e69720be061d08be499be89e4d441f0f2fbd`
- `archive/people_bins/basic_people_db.uncompressed.bin` 54,060,043 B
  sha256 `16709b0b5dda358179313c19ef58d0f78bff259cde68a0dcd1bb01c9589d35a5`

`--hist-check` 额外只读游戏安装目录的 `db/2430/2430_fm/pl_hist_*.dat`（zstandard 用 `<work-root>\tools\python`），不修改。

## 2. 本轮新增/修正的证据

### 2.1 v1 两个子布局全部解开（新，全表验证）

v1 行 `row+5` 是 u16 flag，5×u16 元组位于 **`row + 7 + 3*flag`**，与 basic 表置换相同：

- flag==0 → +7：164,175 行；
- flag 1..11 → +10/+13/…/+40：1,889 行；
- **合计 166,064/166,064 v1 行全部命中，0 例失配**。

这取代了上一版本“flag!=0 未解”的结论。flag 的语义仍未解（candidate）。

### 2.2 v5（RETIRED_PERSON_NAME_STRINGS）名字字段（新）

`row+9 u32 字节长度 | row+13 UTF-8 名字`，**1,192/1,193 行解出可打印 UTF-8**；
唯一例外是 ordinal 657989 的空占位行（长度 0）。全表校验通过。

### 2.3 5×u16 元组跨表对照（强化）

- v2/v3 476,158+4,757、v1 166,064 全部等于 basic `record+42..+51` 的 `(2,1,0,3,4)` 置换；
  全表 **0 例多重集失配**（tuple_rows=646,979）。
- 但 `basic` 槽 4 是**有符号**值：165,614 行出现 65,471..65,535（即 -65..-1），
  槽 0 仅取 0..30。**槽位名仍是 unknown**，不能叫 CA/PA。

### 2.4 `basic+38` / `row+30` 的定位（本轮修正，重要）

之前版本把它写成“第二个俱乐部引用”，本轮用三个独立方向证伪：

1. **不是俱乐部**：2,000 行 pl_hist_dt 对照中 `basic+38` **0/2000** 属于该球员的俱乐部链。
2. **不是城市 DUNI**：client `table_2`（City，56,293 行，stride 43）的 DUNI 集合，`basic+38` 在
   `≥100k` 区间命中率 **0%**；`<200` 区间的 89.8% 命中只是密度假象（table_2 本身覆盖 200 个 id 中的 180 个）。
3. **不是城市行号**：著名球员的 `basic+38`（314732/340000/888004…）远超 56,293 行数。

事实：`basic+38` 取值覆盖 0..199 全部 200 个整数，共 50,770 个不同值，`0xFFFFFFFF` 占 277,449 行，
行为像**枚举/索引**（与国籍分组强相关，但同一值跨 3,431 个俱乐部，故不是俱乐部级别）。
语义仍 unknown，只登记为 candidate。

对 `row+30`（旧称 Pcti）的连带修正：

- 365,997/476,158 行 `row+30 == basic+14`（76.8%），65,387 行 `== basic+38`，44,774 行在 basic 空俱乐部时也 `== basic+38`。
- pl_hist_dt 2000 行：`basic+14 == 历史最后俱乐部` 63.4%，`row+30 == 最后俱乐部` 50.1%；
  两者不一致时 `row+30` **0/2000** 在俱乐部链内。
- 因此 `row+30` 的字段名 **Pcti 不再算 proven**，降为 candidate（`row30_value`）；
  俱乐部锚点应使用 `basic record+14`。

### 2.5 合同 Pcex 口径修正

- 只有“签名 + 可解 packed 日期”才算命中：447,871 行（其中 1900-01-01 null 198,555）。
- 另有 89,062 行有签名但日期段不可解（88,858 行为 0），旧报告把它计入 hit；
  本 CLI 不计入，且 `--scan.contract_rows` 明确只统计可解日期。

### 2.6 身高/体重覆盖内的异常子群（新，保留为 unknown）

- v2 有 30,445 行含 `53 FF 00 00 01` marker，其中 20,661 行通过正值门；
- 剩余 **1,869 行**两个 u16 是**负数补码**（如 -75/-190），取绝对值后落在合理身高/体重区间；
- 具体：941 行两者皆负、910 行仅体重为负、18 行仅身高为负。
  典型样本（含姓名）：Kenjok Wal Athiu 71/201、Ajak Chol Riak 71/190、David Majak Chan 71/198、
  Yagoub Murghani Mustafa 75/174、Majak Maling Mawith 63/194。
- 分布高度集中：|weight| 75 占 1,189 行、71 占 478 行；|height| 182 占 498 行、190 占 292 行。
  这些行**没有**第二个有效 marker，也不与“坏 tuple”子群重合（1,533 行 tuple 正常）。
- 由于没有独立真值证明“负值 = 有效值”，**不纳入 proven**，只在 `--scan.hw_abs_candidate_rows` 计数保留。
  下一检验点：挑 3–5 个有公开身高资料的样本名，核对 75 kg/190 cm 这类取值是否只是符号编码差异。

### 2.7 v4 仍未知

9,839 行，长度 120..186，只有行头/尾结构已证；`+5..+12` 是 `FF×8`（4,125 行）或两个递增 id，
未找到姓名/日期锚。保持 unknown，未命名任何字段。

## 3. 仍未闭合

1. **PDxx 40 核心属性：0/40 byte index**。v2/v3 `+49..+102` 54 B 窗口全表 99.09% ≤20、
   79.62% cell 为 0、存在 252..255 越界，仅范围候选，本轮仍未命名。
2. **位置 14 槽**：结构 480,915/480,915 合规；仅 `Pdmc/Pmce/Pamr/Pace` 有精确 Natural-20 锚，
   `Pgoa/Pdce` 弱，其余 8 码未定。
3. **CA/PA 名称**：元组值可跨表复核，但槽位语义无独立精确源。
4. **身高/体重**：76,089/658,011（11.56%）；v4/v5 为 0；1,869 行负值编码未定。
5. **短名 `+217/+221`**：仅 13,255/480,915（2.8%）可解，保持 candidate。
6. **v2 `+104/+108/+112/+116/+120/+122`**：只有分布事实（+112 是 2023-11-17 或 null，
   +116 恒 10000，+120/+122 形态像位掩码），未命名。
7. **v4 行体**、**Pcwg/Pmsq/Psnu/Pnti**、**v1 flag 语义** 未解。
8. **L4 = 0**：无任何游戏/Editor 实测。CUA 已由协调者停止，人员 GUI oracle 只列待办，不唤醒 Terra。

## 4. 下一步（有根据，按优先级）

1. 取任一 FM24 同版本 **原始 1..20 属性表**（非范围、非归一化），用 `--ids` 对 54 B 窗口逐值比对；
   在拿到之前 PDxx 保持 unknown。
2. 对 1,869 行负值身高体重，用 `--ids` 取样后与公开球员资料核对（若能找到对应球员），
   决定“负值=有效值”还是“负值=未设置”。
3. v4 9,839 行按 `+5..+12` 分组（`FF×8` vs id 对）分别聚类，找共同结构。
4. `basic+38` 已排除俱乐部/城市/城市行号三种解释；下一检验点是与 `page`/`Ptyp`/`Peth` 等
   schema 枚举做联合分布（需要 editor 枚举定义，属 b59 范围，可读不修改）。
5. 若协调者恢复 CUA：发**单变量** oracle（对象 duni 7458500 / GUI 字段 CA / 现值 / 预期变化），
   仅读取样本。

## 5. 边界声明

- 本包全部为 L1/L2；无 L3、无 L4。统计全表行数不等于字段语义完成。
- 未修改 `scripts/modding_people_fields.py`、`modding_people_attrs.py`、`modding_varlen_rows.py`。
- 未改共享 `docs/STATUS.md`、`README.md`、`scripts/README.md`、`run_regression.py`、`codec_tables.json`。
- 旧 b36/b41 报告保留原样；本轮修正只写在本目录，避免覆盖他人历史结论。
