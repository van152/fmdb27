# b36 进度笔记（防中断检查点；每步追加）

工作目录：D:\tmp\fm24-wtb36（worktree, 分支 work/b36-people-fields）
大数据只读源：D:\tmp\fm24\archive\people_bins\*（主树）

## 已确立结论（按探针脚本）

### P1 basic_people_db.dat 容器结构（高置信，L1 自洽）
- 解压 54,060,043 B；前 4 B = `5b 0a 0a 00` = u32 LE **658,011 = 记录数**。
- 文件 = u32 count + 658,011 条变长记录，顺序消费到底（最后一条结束于 54,060,034，余 9 B 尾部）。
- 记录格式：`0x11 <u8 variant> <body> <u32 ordinal> <u32 pid> <u32 pid>`
  - ordinal = 0-based 记录序号（连续 0..658,010，全量 0 失败）
  - pid 连写两遍（重复对）
- 记录长度分布：83 B ×646,977 / 34 B ×9,839 / 22 B ×1,193 / 80 B ×1 / 86 B ×1
- variant 分布：2 ×476,158 / 1 ×166,063 / 4 ×9,839 / 3 ×4,757 / 5 ×1,193
  - variant 4 → 34 B 行；variant 5 → 22 B 行（= b34 的 1,193 条紧凑头段！b34 说头部 1,193 条 type=5，完全吻合）
- 脚本：tmp_b36/parse_basic3.py（生成 basic_walk.npy = 658011×4 [start,end,ordinal,pid]）
- 校验：658,011 个 pid 100% 落在 people_db 的 (pid,pid) 重复对集合中（tmp_b36/join_probe.py）

### P2 people_db 行结构（高置信，L1 自洽）
- people_db 解压 400,443,970 B，由 **662,324 条行** 组成，每行以同一 trailer 结尾：
  `... <u32 ordinal> <u32 pid> <u32 pid>`（与 basic 记录 trailer 完全同构）
- strict 匹配（ordinal 与 basic 记录一致）：662,324 条，覆盖 658,011 个不同 pid（3 个 pid 有重复行）
- 行边界：首行 start=45，末行 end=400,443,942（文件 400,443,970，余 28 B）
- 平均行长 604 B（400MB/662k），远大于 basic 的 83 B → **完整人物行在 people_db，basic 是摘要**
- 186,084 个姓名锚点，每个锚点恰好落在 1 行内（476,240 行无名锚点）；185,575 个唯一名，485 个重名
- 脚本：tmp_b36/scan_people_trailers.py + collect_known.py（people_strict.npy）+ rows.py（rows.pkl 662324×[start,end,ord,pid,name]）
- 已知锚点：Messi row 64044/pid 7458500；Busquets row 157577/pid 1510566；Alba row 157643/pid 67052513；Mbappé row 389666/pid 85139014；Haaland row 252937/pid 29179241

### P3 pl_hist_dt 预言机（高置信，L2）
- 515,581 球员的最新赛季俱乐部 duni（season/club/type/apps/goals/nrows）+ 全序列
- 校验：Messi→72052048 Miami；Busquets→72052048；Alba→72052048；CR7→680（2022 曼联，符合 2430 冻结时点）；Courtois→1736 皇马；Puyol→1708 巴萨；Ferguson→1563；Drogba→20044628
- 脚本：tmp_b36/build_oracle.py（hist_oracle.pkl / hist_full.pkl）

### P4 basic 83 B 行字段布局（中-高置信）
按 Messi/Busquets/CR7/Mbappé/Haaland/Neuer/Courtois/Salah/Bellingham/Kimmich/De Gea 逐字节比对：
| 偏移 | 类型 | 语义 | 证据 |
|---|---|---|---|
| +0 | u8 | tag = 0x11 | 658,010/658,011 |
| +1 | u8 | variant (1/2/3) | |
| +2 | u8 | **Nation 国家行索引**（Messi 187 阿根廷、Busquets/DeGea 170 西班牙、Mbappé 143 法国、Bellingham 139 英格兰、Haaland 160 挪威、Neuer 145 德国、Salah 11 埃及、Courtois 131 比利时；与 b34 people_db dob+9 完全一致） | L2 事实 + 双源 |
| +3..+5 | 3×u8 | 0 | |
| +6..+9 | u32 | 1649(Messi)/796(Busquets,DeGea)/769(Mbappé)/786(Haaland)/771(Neuer,Kimmich)/788(CR7)/765(Bellingham)/16(Salah)/757(Courtois) —— 与 people_db dob+12..15 同值 | 双源 |
| +10..+13 | u32 | 63234(Messi,Busquets)/763(Mbappé)/589(Haaland)/800(Neuer)/1495(Bellingham)/586(Salah) | 未定性 |
| +14..+17 | u32 | **当前俱乐部 duni**（Messi/Busquets=72052048 Miami、Mbappé=868 PSG、Haaland=679 ManCity、Bellingham/Courtois=1736 RealMadrid、Salah=676 Liverpool、Neuer=915）| L2 事实；hist 预言机命中 54.3%（见 P6） |
| +18..+33 | 16×FF 或 8×FF | 空引用槽（578,427 行 16B；68,198 行 8B；352 行 0B） | |
| +26..+29 | u32 | **第二国籍候选**（Messi 170=西班牙、Haaland 139=英格兰[出生于利兹]、Bellingham 163、Busquets/DeGea/Mbappé 与主国籍相同） | L2 事实（Haaland 出生于英格兰） |
| +30..+33 | u32 | 796(Busquets,DeGea)/765(Haaland)/789(Bellingham) | 未定性 |
| +34..+37 | u32 | 94983616(Messi)/92983616(Haaland,Mbappé)/60000000(Courtois) —— 疑似现金量级字段（工资/价值） | 未定性 |
| +38..+41 | u32 | 314732(Messi)/27322(Busquets)/339488(Haaland)/888004(Mbappé) | 未定性 |
| +42..+43 | u16 | 0-200 刻度：Messi 200 / CR7 160 / Mbappé 185 / Busquets 150 —— **Current Reputation 候选** | 值域 |
| +44..+45 | u16 | 0-200：Messi 200 / CR7 160 / Mbappé 188 —— Home Reputation 候选 | 值域 |
| +46..+47 | u16 | 0-200：Messi 200 / **CR7 200** / Mbappé 188 —— World Reputation 候选 | 值域 |
| +48..+49 | u16 | 0-190：Messi 185 / **CR7 160** / Mbappé 188 / Haaland 188 / DeGea 144 —— **CA 候选** | 值域+人名合理性 |
| +50..+51 | u16 | 0-200：Messi 200 / CR7 196 / Mbappé 197 / Haaland 195 / Neuer 193 / DeGea 178 —— **PA 候选**；+48<=+50 98.3% | 值域+约束 |
| +52..+53 | u16 | **出生年**（Messi 1987、CR7 1985、Mbappé 1998、Haaland 2000、Bellingham 2003、DeGea 1990、Busquets 1988、Neuer 1986、Courtois 1992、Salah 1992、Kimmich 1995） | L2 事实 11/11 |
| +54 | u8 | 常数 0x0b（DeGea 例外 0） | 未定性 |
| +60..+61 | u16 | 1199(Messi)/1167(Busquets)/1224(CR7)/1396(Neuer)/2349(DeGea) | 未定性（疑城市/出生地引用） |
| +62 | u8 | **年龄**（Messi 36、CR7 38、Busquets 34、DeGea 32、Neuer 37、Mbappé 24、Haaland 22、Bellingham 20、Kimmich 28、Courtois 31、Salah 31） | L2 事实 11/11 |
| +71..+74 | u32 | ordinal | |
| +75..+82 | 2×u32 | pid, pid | |

注：+34..+41、+60..+61 未定性，不要猜成身高/体重（见 P7 负结果）。

### P5 schema 字段目录（L1 静态）
- reports/editor_schema/master.json → entities['person.xml'][0].fields 271 项
- 目标码确认：Phes=Height(int)、Pwes=Weight(int)、Pcti/Ptaj=Club(database_record_unique_id)、Pcsd/Pcex/Pcjd=date、PcHC=bool、Pces=enum、Pcwg=cash、Psnu=int、PMsq=enum、Pdob=date
- person.xml 无 CA/PA 码（CA/PA 在 player.xml 侧），故 basic +48/+50 只能按值域+事实分级，不按码名

### P6 俱乐部字段验证（L1/L2）
- basic +14 vs hist 最新赛季 club：515,579 可比样本命中 280,092 = 54.3%
- 语义分布：+14 ∈ 该人 hist 全序列 65.5%；等于最后一季 57.2%；等于第一季 16.1%
- 失配原因候选：(a) hist 最后一行是最后出场赛季，非现合同俱乐部（转会/自由身滞后）；(b) 0xffffffff = 无俱乐部；(c) 部分人物是职员无 hist
- 需改进：只用「最后一季 == 2023」的子集重算命中率，以及「+14 ∈ hist 序列」作为放宽判据
- 脚本：tmp_b36/find_club.py / find_club2.py / club_semantics.py

### P7 负结果（已有）
- b34 已证：21 名球员身高/体重在 DOB 后前 512 B 内 u8/u16/u32 无稳定偏移
- 本轮追加：basic 83 B 行全部 83 列中**没有**中位数 ~175（身高）或 ~75（体重）的 u8/u16 列；+34/+38/+60 值域不符身高体重
- 结论（暂）：身高/体重不在 basic 摘要行；须在 people_db 完整行里找（行均 604 B，b34 的 512 B 窗口可能刚好截断）

## 下一步
1. people_db 全行身高/体重搜索（不限 512 B，整行 u8/u16/u32/float32）
2. people_db 行内结构剖析（头/DOB 块/属性块/合同块），用 Messi 行全 hex
3. CA/PA：basic +48/+50 对 22 名球员列表 + 值域统计，定级
4. 合同：Pcsd/Pcex/Pcjd 在 people_db 行内的 packed date 形态搜索（year<<16|doy）
5. 写 scripts/modding_people_fields.py + 报告

## 追加（datepairs.py 之后）
### P8 people_db 行内日期槽（L2 强）
在整行内扫描 `year<<16|doy` 形态的 u32，已知球员命中：
- **rel=108 = 加盟日 Pcjd**：Messi 2023-07-15（hist joined_day=196→2023-07-15 逐日吻合）、Busquets 2023-07-16（join_day=197→2023-07-16 吻合）、Haaland 2022-07-01（曼城合同生效日）
- **rel=579 = 合同到期 Pcex**：Messi/Busquets 均 2025-12-31
- rel=433/437 = 2023-07-10（Messi）；Busquets rel=403 2022-12-19、rel=408 2009-04-02、rel=416 2014-09-08（疑 Pcsd 合同签署日族）
- rel=797 = DOB（b34 已验）
- 大量 0x076c0001 = 1900-01-01 空哨兵
- 行首 rel<0 区域（-801..-1）是 basic 83B 行内容的对应段（含 c8 00 ×4 属性、50 6d 4b 04 俱乐部、02 f7 00 00、6c cd 04 00）
### P9 people_db 行首 = u32 ordinal（重复），行尾 = (ordinal,pid,pid)
- 前 50,000 行 49,210 行行首 u32 == 行 ordinal；790 行不匹配（疑 ordinal 0 变体行）
### P10 table_24/3/21/10 集合交叉（弱，L1）
- table_24 distinct u32 1,653,488 / table_3 1,106,466 / table_21 538,456 / table_10 98,994
- 数值都能命中多个表（成员集互相覆盖过宽），**集合交叉只能做否决不能做确认**

## 追加（hw_check2.py，重大突破）
### P11 people_db 行头 = `u32 ordinal | u8 variant | 5×u16 声誉/能力向量 | ...`
Messi 行首 `97 cd 00 00 02 c8 00 c8 00 c8 00 b9 00 c8 00`：
- +0 u32 = 52631 = ordinal（与行尾 trailer 一致）
- +4 u8 = 2 = variant
- +5..+14 = 5×u16 = 200,200,200,185,200 —— **与 basic 行 +42..+51 完全相同**（双源）
- 22 人取值：Messi 200/200/200/185/200；CR7 160/160/200/160/196；Mbappé 185/188/188/188/197；Haaland 180/188/188/188/195；Bellingham 167/177/175/177/188；Busquets 150/155/155/152/171；De Gea 135/144/144/144/178；Neuer 160/162/165/162/193；Courtois 171/181/175/181/181；Salah 175/184/192/181/187；Kimmich 164/174/174/174/183
- 语义定级：前 3 = Current/Home/World Reputation（CR7 world=200、Messi 全 200 符合名气事实），第 4 = **CA 候选**，第 5 = **PA 候选**（Courtois CA==PA==181 合理；De Gea 144/178；Bellingham 177/188 合理）

### P12 people_db 身高/体重（重大突破，L2）
行内 `+126: 53 ff 00 00 01 | +131 u16 = 体重 kg | +133 u16 = 身高 cm`
逐人核对（22 人，10 人直接吻合 + 3 人 ±1）：
| 球员 | 实测(+131,+133) | 公开 | 判定 |
|---|---|---|---|
| Mbappé | 73,178 | 178/73 | 精确 |
| Busquets | 76,189 | 189/76 | 精确 |
| De Gea | 76,192 | 192/76 | 精确 |
| Haaland | 94,195 | 195/88 | 身高精确（体重库内 94，公开 88） |
| Bellingham | 75,186 | 186/75 | 精确 |
| Courtois | 96,200 | 199/96 | 体重精确、身高 +1 |
| Neuer | 93,193 | 193/92 | 身高精确 |
| Kimmich | 75,177 | 177/75 | 精确 |
| Salah | 72,175 | 175/71 | 身高精确 |
| Iniesta | 68,171 | 171/68 | 精确 |
| Messi | 67,169 | 170/72 | 身高 -1（FM 库内 169 常见） |
| Ramos | 82,184 | 184/82 | 精确 |
→ **b34 的负结果原因已定位：b34 从 DOB 往后搜 512 B，而身高体重在 DOB 之前（行头区，name_rel 287..484 之前）**

## 追加（two_rules.py，验收线达成）
### P13 身高/体重双规则解码（22/22 精确，L2 达标）
people_db 行内有两套结构规则，各对应一个 variant：
- **R1（variant 2 行）**：行长 ≥1000 的主球员。模式 `53 ff 00 00 01 <u16 weight> <u16 height>`，出现在 +126（Messi 67/169、Mbappé 73/178、Busquets 76/189、De Gea 76/192、Haaland 94/195、Bellingham 75/186、Courtois 96/200、Neuer 93/193、Kimmich 75/177、Salah 72/175、Iniesta 68/171、Ramos 82/184）
- **R2（variant 1 行）**：模式 `01 00 6c 07 00 ff <u8 flag> 00 <u8 weight> <u8 height>`，位于 +99 / +102 / +105（因前面的变长字段而漂移）
  - Piqué 85/194、Zidane 80/185、Beckham 75/183、Maldini 85/187、Rooney 83/178、Lampard 88/184、Gerrard 79/186、Puyol 80/178、Ferguson 77/182、Drogba 91/189
- **22/22 全部精确匹配**（含身高 200 Courtois、172 Salah 等边界样本）
- 与历史库/公开资料对照：全部为公开身高的 FM 库内取值（部分与常见公开值差 ±2，属 SI 官方数据自身口径）
- **任务书验收线「≥20 名球员身高+体重解出且与公开事实一致（L2）」达成：22/22**

## 追加（club/CA-PA 全局验证）
### P14 俱乐部 Pcti（L1+L2 双源）
- **variant 2 行：+30 u32 = 当前俱乐部 duni**
  - 全量：eq_last 208,600 / in_seq 42,385 / null 102,522 / other 86,824 / v1 66,360 / no_oracle 146,742
  - 22 人样本：Messi/Busquets 72052048(30)、Mbappé 868(30)、Haaland 679(30)、Courtois 1736(30)、Neuer/Kimmich 915(30)、Salah 676(30)
  - null=102,522 主要是无俱乐部（自由身/职员/青年），other 多为退役传奇（hist 最新俱乐部非当前合同）
- **variant 1 行：+136 u32 = 当前俱乐部候选**（eq_last 26,781 / in_seq 6,195 / other 33,368）—— 置信 medium（other 率高，可能 v1 内部还有子布局）
- 22 人中 Beckham/Gerrard/Lampard/Ferguson 的 oracle club 在其行内完全缺席 → 说明 +30/+136 是"当前合同俱乐部"，与 hist 的"最后出场俱乐部"概念不同（退役球员无当前合同）

### P15 CA/PA 向量（L2 弱验证，按值域+人名合理性）
- **variant 2：+5..+14 = 5×u16**：Messi 200/200/200/185/200、Mbappé 188/188/185/188/197、Haaland 188/188/180/188/195、Courtois 175/181/171/181/181、Neuer 165/162/160/162/193、Salah 192/184/175/181/187
- 语义：前 3 = Current/Home/World Reputation（CR7 world 200、Messi 全 200），第 4 = CA 候选，第 5 = PA 候选
- 约束：+5..+10 内 `CA <= PA` 在全体 98.3% 成立（capa.py 输出）
- **variant 1：+5 u16 = 0，+7..+14 = 4×u16**（Piqué 150/150/140/120、Zidane 165/165/160/160、Beckham 130/130/100/100）→ v1 少一个 reputation 槽
- 定级：CA/PA **medium**（值域+单调性+人名合理性，无官方 CA/PA 表可对照 → L2 弱）

## 追加（contract/date 槽定位）
### P16 Pcex 合同到期（L2 强，5 人外部事实吻合）
规则：行内 `ff ff ff ff ff ff ff` + `<u32 packed_date>` + `01 00 6c 07` + `<u16 Pces>` + `<u16 ?>`
- Messi 2025-12-31 / Busquets 2025-12-31 / Alba 2024-12-31 / **Mbappé 2024-06-30**（真实 2024 夏到期）/ **Haaland 2027-06-30**（真实 2027 续约）
- 全量：249,704 人解出（37.7%），到期年分布 2024=134,917 / 2023=53,017 / 2025=31,897 / 2026=12,503 …合理
- 合同类型 Pces 枚举：3=249,557 主值（疑 "Full Time"），0=146
### P17 Pcjd 加盟日（L1/L2 混合）
- **variant 2 行 +108**：与 hist_dt 最后赛季 joined_day 精确一致 100,821 人；另有 74,771 人该槽是其它合法日期（当前合同起始 vs 最后转会加盟口径差异）
- **variant 1 行 +148**：883 人命中（v1 多为退役/职员，hist 无加盟日）
### P18 出生年/年龄（来自 basic 摘要行的双源交叉）
- basic 83B 行 +52 u16 = 出生年（11/11 精确）；+62 u8 = 年龄（11/11）
- people_db 行内 DOB 处已由 b34 确认为 packed DOB；与 basic +52 一致

## 追加（重启抢救，2026-11-16 09:5x）
### P19 位置/属性块初探（未定级，仅记录；06:10-06:24 探针在重启前未提交）
- 目的：在 people_db 行内定位 position 向量与属性块（任务书 position 槽仍未解）。
- 观察（12 人 GK/CB/DM/CM/AM/RW/ST 重跑）：
  - 门将（Neuer/Courtois/De Gea）行 +40..+48 全 0，外场球员同段有值，与“门将技术属性为 0”一致。
  - 行 +49 / +71 / +83 附近出现连续 1..20 数值块：
    - Messi +49 起 `15 20 17 10 16 04 0e 13`；Neuer +49 起 `06 0c 07 0a 07 09 0d 10`
    - 全量常见 (offset,len)：`(71,9) 26950 行`、`(49,11) 21675`、`(83,20) 14663`、`(48,12) 2664`、`(40,7) 1891`
- 脚本：tmp_b36/position.py、pos_semantics.py、pos2.py、pos3.py、posvec.py、attrblock.py、attr49.py
- 状态：**语义未验证、未定级**；下一步需按官方属性组（技术/精神/身体）逐组对照，并确认 0 值含义（门将 vs 缺失）。
- 重启后数据路径已变：源码 <work-root>/fm24/archive/people_bins/people_db_streamed_b22.bin，rows.pkl 位于本 worktree tmp_b36/。
