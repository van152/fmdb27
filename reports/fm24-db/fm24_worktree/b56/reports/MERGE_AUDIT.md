# MERGE_AUDIT：b18 冲突仲裁对抗性抽审（丁16）

> 结论范围：独立重读 dbc_decoded JSON、复现候选状态并与保存的 b18 输出核对；不把结构相符升级为引擎语义证实。未启动游戏。

## 结论摘要

- 档案：12；源行：89464；外层键并集：9787；跨档案冲突：1706。
- 独立抽样：96 / 1706；覆盖 8 个非空“冲突模式 × 版本跨度”分层单元，未覆盖单元 0。
- 抽样与 b18 候选最终值：96/96 一致；全 9787 状态复核：9787/9787 一致；分歧 0。
- 0.3.2 的 53 组重复键逐组回测：53 组；结构矛盾 0 组；引擎真值仍未证实。
- Editor.exe：新建 IDA 数据库后两目标可完整反编译，找到 `.fmf` 过滤字符串 xref 与 UI 回调调用链；没有发现多档案合并/仲裁证据，结论仍为**未证实**。

## 1. 抽样设计与独立复核器

`scripts/merge_audit.py` 只依赖 Python 标准库；不 import `merge_state.py` 或 `modding_merge_semantics.py`。按 `(dtty,duni,prty)` 独立解析源记录，保留源档案次序与档案内记录次序，自己计算语义值 SHA-256、候选身份、冲突集合和最终候选状态。b18 结果仅作为被测输出读取。

- 固定种子：`fm24-merge-audit-b18-ding16-v1`；请求抽样 96，实际 96。每个非空 `dtty:property:independent-resolution × world-version-span bucket` 分层格先确定性选 1 键，再轮转补足样本，避免高频字段族垄断抽样。
- 版本跨度按 9 个世界档案的真实版本序列分桶；standalone 是否参与另行保留。完整分层矩阵见 `reports/merge_audit.json` 的 `sampling.matrix`。
- 分歧口径：同一外层键的 resolution + winner hash / child identity→final hash 顺序 / ordered operation hash 序列三者均相同才算一致。SHA-256 比的是解码结构化 payload（忽略偏移元数据），不是只比 source record index。
- 对照结果为实现间一致性，不是独立执行器真值；复核器与 b18 共用同一 dbc_decoded 来源 JSON，但身份提取、状态重推导由本脚本独立实现。

### 分层覆盖

| 冲突模式 | 版本跨度 | 总体 | 抽样 |
|---|---|---:|---:|
| `1:PSJO:singleton_lww_candidate` | `0.25_to_0.3.2_full` | 64 | 22 |
| `1:Pcna:singleton_lww_candidate` | `0.25_to_0.3.2_full` | 544 | 22 |
| `1:Pfna:singleton_lww_candidate` | `0.25_to_0.3.2_full` | 544 | 21 |
| `1:Psna:singleton_lww_candidate` | `0.25_to_0.3.2_full` | 544 | 21 |
| `25:c3ln:singleton_lww_candidate` | `0.25_to_0.3.2_full` | 3 | 3 |
| `25:cnam:singleton_lww_candidate` | `0.25_to_0.3.2_full` | 3 | 3 |
| `25:csnm:singleton_lww_candidate` | `0.25_to_0.3.2_full` | 3 | 3 |
| `55:ADDR:child_identity_lww_candidate` | `0.25_to_0.3.2_full` | 1 | 1 |

### 分歧统计

| 比较范围 | 一致 | 分歧 | 备注 |
|---|---:|---:|---|
| 分层样本 | 96 / 96 | 0 | sampled key final signature |
| 全部外层键 | 9787 / 9787 | 0 | 与 merge_state 输出逐键比较 |
| 外层键集合 | True | 0 | b18 与输入键并集相同 |
| 跨档案冲突键集合 | True | 0 | 独立从源档案序列重建 |
| 档案顺序匹配 | True | — | baseline order: `世界0.25, 世界0.25a, 世界0.26.1, 世界0.26.2-test, 世界0.26.2, 世界0.26, 世界0.3.1, 世界0.3.2, 世界0.3, 中国入欧洲, 工农杯, 英格兰入欧+无劳工证+12-5` |

分歧键（若有）详见 `reports/merge_audit.json` 的 `comparison.mismatch_keys`；不把空分歧隐藏成通过率表述。

## 2. 53 组重复键逐组回测

规则由源记录重新判定：`Ssds`→`valu.indx`；`COPY`→目标三元组；`Nntp`→`nwvl.id + olvl.nati.Nnat`；`Ntxr`→id + interval 字段；`ADDR`→关系目标三元组；`ctms`→old/new `Ttea` 对；无子结构标量→record-index 顺序候选 LWW；其它复杂结构→保留有序操作。每条下表结论只表示结构数据与该分类相容。

| # | 外层键 `(dtty,duni,prty)` | 行数 / index形态 | 规则 | 身份检查 | 组内变化字段 | 版本轨迹（重复组数 / 序列） | 结论 |
|---:|---|---|---|---|---|---|---|
| 1 | `(0,98830590528134630,COPY)` | 3 / dispersed `10060,10112,10130` | `COPY_TARGET_SET` | 3/3 有身份; distinct 3; 重复额外 0 | `duni` | 0.26.2-test:x3, 0.26.2:x3, 0.3:x3, 0.3.1:x3, 0.3.2:x3; seq stable | 结构相符 |
| 2 | `(0,98841791802845206,COPY)` | 3 / dispersed `10059,10111,10131` | `COPY_TARGET_SET` | 3/3 有身份; distinct 3; 重复额外 0 | `duni` | 0.26.2-test:x3, 0.26.2:x3, 0.3:x3, 0.3.1:x3, 0.3.2:x3; seq stable | 结构相符 |
| 3 | `(0,99174355415619213,COPY)` | 3 / dispersed `10062,10110,10132` | `COPY_TARGET_SET` | 3/3 有身份; distinct 3; 重复额外 0 | `duni` | 0.26.2-test:x3, 0.26.2:x3, 0.3:x3, 0.3.1:x3, 0.3.2:x3; seq stable | 结构相符 |
| 4 | `(0,99174359710586510,COPY)` | 3 / dispersed `10061,10109,10133` | `COPY_TARGET_SET` | 3/3 有身份; distinct 3; 重复额外 0 | `duni` | 0.26.2-test:x3, 0.26.2:x3, 0.3:x3, 0.3.1:x3, 0.3.2:x3; seq stable | 结构相符 |
| 5 | `(0,99174364005553807,COPY)` | 3 / dispersed `10063,10108,10134` | `COPY_TARGET_SET` | 3/3 有身份; distinct 3; 重复额外 0 | `duni` | 0.26.2-test:x3, 0.26.2:x3, 0.3:x3, 0.3.1:x3, 0.3.2:x3; seq stable | 结构相符 |
| 6 | `(0,99174368300521104,COPY)` | 3 / dispersed `10065,10107,10135` | `COPY_TARGET_SET` | 3/3 有身份; distinct 3; 重复额外 0 | `duni` | 0.26.2-test:x3, 0.26.2:x3, 0.3:x3, 0.3.1:x3, 0.3.2:x3; seq stable | 结构相符 |
| 7 | `(0,100518547035594006,COPY)` | 3 / dispersed `10064,10106,10136` | `COPY_TARGET_SET` | 3/3 有身份; distinct 3; 重复额外 0 | `duni` | 0.26.2-test:x3, 0.26.2:x3, 0.3:x3, 0.3.1:x3, 0.3.2:x3; seq stable | 结构相符 |
| 8 | `(0,100518555625528600,COPY)` | 3 / dispersed `10066,10105,10137` | `COPY_TARGET_SET` | 3/3 有身份; distinct 3; 重复额外 0 | `duni` | 0.26.2-test:x3, 0.26.2:x3, 0.3:x3, 0.3.1:x3, 0.3.2:x3; seq stable | 结构相符 |
| 9 | `(0,100518564215463194,COPY)` | 3 / dispersed `10067,10104,10138` | `COPY_TARGET_SET` | 3/3 有身份; distinct 3; 重复额外 0 | `duni` | 0.26.2-test:x3, 0.26.2:x3, 0.3:x3, 0.3.1:x3, 0.3.2:x3; seq stable | 结构相符 |
| 10 | `(0,100518577100365085,COPY)` | 3 / dispersed `10068,10103,10139` | `COPY_TARGET_SET` | 3/3 有身份; distinct 3; 重复额外 0 | `duni` | 0.26.2-test:x3, 0.26.2:x3, 0.3:x3, 0.3.1:x3, 0.3.2:x3; seq stable | 结构相符 |
| 11 | `(0,100518585690299679,COPY)` | 3 / dispersed `10070,10102,10140` | `COPY_TARGET_SET` | 3/3 有身份; distinct 3; 重复额外 0 | `duni` | 0.26.2-test:x3, 0.26.2:x3, 0.3:x3, 0.3.1:x3, 0.3.2:x3; seq stable | 结构相符 |
| 12 | `(0,100858605366301278,COPY)` | 3 / dispersed `10069,10101,10141` | `COPY_TARGET_SET` | 3/3 有身份; distinct 3; 重复额外 0 | `duni` | 0.26.2-test:x3, 0.26.2:x3, 0.3:x3, 0.3.1:x3, 0.3.2:x3; seq stable | 结构相符 |
| 13 | `(0,100858644021006951,COPY)` | 3 / dispersed `10071,10100,10142` | `COPY_TARGET_SET` | 3/3 有身份; distinct 3; 重复额外 0 | `duni` | 0.26.2-test:x3, 0.26.2:x3, 0.3:x3, 0.3.1:x3, 0.3.2:x3; seq stable | 结构相符 |
| 14 | `(0,100858652610941545,COPY)` | 3 / dispersed `10058,10113,10129` | `COPY_TARGET_SET` | 3/3 有身份; distinct 3; 重复额外 0 | `duni` | 0.26.2-test:x3, 0.26.2:x3, 0.3:x3, 0.3.1:x3, 0.3.2:x3; seq stable | 结构相符 |
| 15 | `(3,8595303414789489129,Cnam)` | 2 / dispersed `10296,10299` | `SCALAR_SEQUENCE_LWW` | 0/2 有身份; distinct 0; 重复额外 0 | `$` | 0.3.2:x2; one-version | 结构相符 |
| 16 | `(3,8595303414789489129,Csnm)` | 2 / dispersed `10297,10300` | `SCALAR_SEQUENCE_LWW` | 0/2 有身份; distinct 0; 重复额外 0 | `$` | 0.3.2:x2; one-version | 结构相符 |
| 17 | `(10,472446402670,Nntp)` | 24 / contiguous `0,1,2,3,4,…,21,22,23 (n=24)` | `NESTED_CHILD_SEQUENCE` | 24/24 有身份; distinct 23; 重复额外 1 | `id,olvl.mina,olvl.nati.Nnat,olvl.rati,valu` | 0.25:x24, 0.25a:x24, 0.26:x24, 0.26.1:x24, 0.26.2-test:x24, 0.26.2:x24, 0.3:x24, 0.3.1:x24, 0.3.2:x24; seq stable | 结构相符 |
| 18 | `(10,472446402670,Ntxr)` | 10 / contiguous `24,25,26,27,28,29,30,31,32,33` | `RANGE_CHILD_SEQUENCE` | 10/10 有身份; distinct 9; 重复额外 1 | `olvl.leve,olvl.lowa,olvl.perc,olvl.txty,olvl.uppa,valu` | 0.25:x10, 0.25a:x10, 0.26:x10, 0.26.1:x10, 0.26.2-test:x10, 0.26.2:x10, 0.3:x10, 0.3.1:x10, 0.3.2:x10; seq stable | 结构相符 |
| 19 | `(21,563254896230471,Ssds)` | 4 / contiguous `10043,10044,10045,10046` | `INDEXED_CHILD` | 4/4 有身份; distinct 4; 重复额外 0 | `valu.indx` | 0.26.1:x4, 0.26.2-test:x4, 0.26.2:x4, 0.3:x4, 0.3.1:x4, 0.3.2:x4; seq stable | 结构相符 |
| 20 | `(21,563555543941261,Ssds)` | 4 / contiguous `9931,9932,9933,9934` | `INDEXED_CHILD` | 4/4 有身份; distinct 4; 重复额外 0 | `valu.indx` | 0.26.1:x4, 0.26.2-test:x4, 0.26.2:x4, 0.3:x4, 0.3.1:x4, 0.3.2:x4; seq stable | 结构相符 |
| 21 | `(21,4312589547819591,Ssds)` | 4 / contiguous `10047,10048,10049,10050` | `INDEXED_CHILD` | 4/4 有身份; distinct 4; 重复额外 0 | `valu.indx` | 0.26.1:x4, 0.26.2-test:x4, 0.26.2:x4, 0.3:x4, 0.3.1:x4, 0.3.2:x4; seq stable | 结构相符 |
| 22 | `(21,4447584664931598,Ssds)` | 4 / contiguous `9979,9980,9981,9982` | `INDEXED_CHILD` | 4/4 有身份; distinct 4; 重复额外 0 | `valu.indx` | 0.26.1:x4, 0.26.2-test:x4, 0.26.2:x4, 0.3:x4, 0.3.1:x4, 0.3.2:x4; seq stable | 结构相符 |
| 23 | `(21,24138321799528877,Ssds)` | 4 / contiguous `10035,10036,10037,10038` | `INDEXED_CHILD` | 4/4 有身份; distinct 4; 重复额外 0 | `valu.indx` | 0.26.1:x4, 0.26.2-test:x4, 0.26.2:x4, 0.3:x4, 0.3.1:x4, 0.3.2:x4; seq stable | 结构相符 |
| 24 | `(21,24160926212412988,Ssds)` | 4 / contiguous `9927,9928,9929,9930` | `INDEXED_CHILD` | 4/4 有身份; distinct 4; 重复额外 0 | `valu.indx` | 0.26.1:x4, 0.26.2-test:x4, 0.26.2:x4, 0.3:x4, 0.3.1:x4, 0.3.2:x4; seq stable | 结构相符 |
| 25 | `(21,24177453246571844,Ssds)` | 4 / contiguous `10003,10004,10005,10006` | `INDEXED_CHILD` | 4/4 有身份; distinct 4; 重复额外 0 | `valu.indx` | 0.26.1:x4, 0.26.2-test:x4, 0.26.2:x4, 0.3:x4, 0.3.1:x4, 0.3.2:x4; seq stable | 结构相符 |
| 26 | `(21,24181615069882637,Ssds)` | 4 / contiguous `10011,10012,10013,10014` | `INDEXED_CHILD` | 4/4 有身份; distinct 4; 重复额外 0 | `valu.indx` | 0.26.1:x4, 0.26.2-test:x4, 0.26.2:x4, 0.3:x4, 0.3.1:x4, 0.3.2:x4; seq stable | 结构相符 |
| 27 | `(21,98913590771149155,Ssds)` | 4 / contiguous `9959,9960,9961,9962` | `INDEXED_CHILD` | 4/4 有身份; distinct 4; 重复额外 0 | `valu.indx` | 0.26.1:x4, 0.26.2-test:x4, 0.26.2:x4, 0.3:x4, 0.3.1:x4, 0.3.2:x4; seq stable | 结构相符 |
| 28 | `(21,99008019922140997,Ssds)` | 4 / contiguous `9963,9964,9965,9966` | `INDEXED_CHILD` | 4/4 有身份; distinct 4; 重复额外 0 | `valu.indx` | 0.26.1:x4, 0.26.2-test:x4, 0.26.2:x4, 0.3:x4, 0.3.1:x4, 0.3.2:x4; seq stable | 结构相符 |
| 29 | `(21,99207418073871519,Ssds)` | 4 / contiguous `9935,9936,9937,9938` | `INDEXED_CHILD` | 4/4 有身份; distinct 4; 重复额外 0 | `valu.indx` | 0.26.1:x4, 0.26.2-test:x4, 0.26.2:x4, 0.3:x4, 0.3.1:x4, 0.3.2:x4; seq stable | 结构相符 |
| 30 | `(21,99220835551707347,Ssds)` | 4 / contiguous `9939,9940,9941,9942` | `INDEXED_CHILD` | 4/4 有身份; distinct 4; 重复额外 0 | `valu.indx` | 0.26.1:x4, 0.26.2-test:x4, 0.26.2:x4, 0.3:x4, 0.3.1:x4, 0.3.2:x4; seq stable | 结构相符 |
| 31 | `(21,99245183721314040,Ssds)` | 4 / contiguous `10015,10016,10017,10018` | `INDEXED_CHILD` | 4/4 有身份; distinct 4; 重复额外 0 | `valu.indx` | 0.26.1:x4, 0.26.2-test:x4, 0.26.2:x4, 0.3:x4, 0.3.1:x4, 0.3.2:x4; seq stable | 结构相符 |
| 32 | `(21,99245200901183228,Ssds)` | 4 / contiguous `9943,9944,9945,9946` | `INDEXED_CHILD` | 4/4 有身份; distinct 4; 重复额外 0 | `valu.indx` | 0.26.1:x4, 0.26.2-test:x4, 0.26.2:x4, 0.3:x4, 0.3.1:x4, 0.3.2:x4; seq stable | 结构相符 |
| 33 | `(21,99303500787272706,Ssds)` | 4 / contiguous `9983,9984,9985,9986` | `INDEXED_CHILD` | 4/4 有身份; distinct 4; 重复额外 0 | `valu.indx` | 0.26.1:x4, 0.26.2-test:x4, 0.26.2:x4, 0.3:x4, 0.3.1:x4, 0.3.2:x4; seq stable | 结构相符 |
| 34 | `(21,99543361825908265,Ssds)` | 4 / contiguous `9923,9924,9925,9926` | `INDEXED_CHILD` | 4/4 有身份; distinct 4; 重复额外 0 | `valu.indx` | 0.26.1:x4, 0.26.2-test:x4, 0.26.2:x4, 0.3:x4, 0.3.1:x4, 0.3.2:x4; seq stable | 结构相符 |
| 35 | `(21,99564054978345211,Ssds)` | 4 / contiguous `10023,10024,10025,10026` | `INDEXED_CHILD` | 4/4 有身份; distinct 4; 重复额外 0 | `valu.indx` | 0.26.1:x4, 0.26.2-test:x4, 0.26.2:x4, 0.3:x4, 0.3.1:x4, 0.3.2:x4; seq stable | 结构相符 |
| 36 | `(21,99692530335100372,Ssds)` | 4 / contiguous `10019,10020,10021,10022` | `INDEXED_CHILD` | 4/4 有身份; distinct 4; 重复额外 0 | `valu.indx` | 0.26.1:x4, 0.26.2-test:x4, 0.26.2:x4, 0.3:x4, 0.3.1:x4, 0.3.2:x4; seq stable | 结构相符 |
| 37 | `(21,99754794476004981,Ssds)` | 4 / contiguous `9971,9972,9973,9974` | `INDEXED_CHILD` | 4/4 有身份; distinct 4; 重复额外 0 | `valu.indx` | 0.26.1:x4, 0.26.2-test:x4, 0.26.2:x4, 0.3:x4, 0.3.1:x4, 0.3.2:x4; seq stable | 结构相符 |
| 38 | `(21,99755009224369831,Ssds)` | 4 / contiguous `10027,10028,10029,10030` | `INDEXED_CHILD` | 4/4 有身份; distinct 4; 重复额外 0 | `valu.indx` | 0.26.1:x4, 0.26.2-test:x4, 0.26.2:x4, 0.3:x4, 0.3.1:x4, 0.3.2:x4; seq stable | 结构相符 |
| 39 | `(21,99757972751804761,Ssds)` | 4 / contiguous `9999,10000,10001,10002` | `INDEXED_CHILD` | 4/4 有身份; distinct 4; 重复额外 0 | `valu.indx` | 0.26.1:x4, 0.26.2-test:x4, 0.26.2:x4, 0.3:x4, 0.3.1:x4, 0.3.2:x4; seq stable | 结构相符 |
| 40 | `(21,99914451295336362,Ssds)` | 4 / contiguous `9967,9968,9969,9970` | `INDEXED_CHILD` | 4/4 有身份; distinct 4; 重复额外 0 | `valu.indx` | 0.26.1:x4, 0.26.2-test:x4, 0.26.2:x4, 0.3:x4, 0.3.1:x4, 0.3.2:x4; seq stable | 结构相符 |
| 41 | `(21,99925639685145047,Ssds)` | 4 / contiguous `9987,9988,9989,9990` | `INDEXED_CHILD` | 4/4 有身份; distinct 4; 重复额外 0 | `valu.indx` | 0.26.1:x4, 0.26.2-test:x4, 0.26.2:x4, 0.3:x4, 0.3.1:x4, 0.3.2:x4; seq stable | 结构相符 |
| 42 | `(21,99925648275079641,Ssds)` | 4 / contiguous `10007,10008,10009,10010` | `INDEXED_CHILD` | 4/4 有身份; distinct 4; 重复额外 0 | `valu.indx` | 0.26.1:x4, 0.26.2-test:x4, 0.26.2:x4, 0.3:x4, 0.3.1:x4, 0.3.2:x4; seq stable | 结构相符 |
| 43 | `(21,99925656865014235,Ssds)` | 4 / contiguous `10031,10032,10033,10034` | `INDEXED_CHILD` | 4/4 有身份; distinct 4; 重复额外 0 | `valu.indx` | 0.26.1:x4, 0.26.2-test:x4, 0.26.2:x4, 0.3:x4, 0.3.1:x4, 0.3.2:x4; seq stable | 结构相符 |
| 44 | `(21,100107235197429504,Ssds)` | 4 / contiguous `9947,9948,9949,9950` | `INDEXED_CHILD` | 4/4 有身份; distinct 4; 重复额外 0 | `valu.indx` | 0.26.1:x4, 0.26.2-test:x4, 0.26.2:x4, 0.3:x4, 0.3.1:x4, 0.3.2:x4; seq stable | 结构相符 |
| 45 | `(21,100150957964512964,Ssds)` | 4 / contiguous `9991,9992,9993,9994` | `INDEXED_CHILD` | 4/4 有身份; distinct 4; 重复额外 0 | `valu.indx` | 0.26.1:x4, 0.26.2-test:x4, 0.26.2:x4, 0.3:x4, 0.3.1:x4, 0.3.2:x4; seq stable | 结构相符 |
| 46 | `(21,100150962259480261,Ssds)` | 4 / contiguous `9975,9976,9977,9978` | `INDEXED_CHILD` | 4/4 有身份; distinct 4; 重复额外 0 | `valu.indx` | 0.26.1:x4, 0.26.2-test:x4, 0.26.2:x4, 0.3:x4, 0.3.1:x4, 0.3.2:x4; seq stable | 结构相符 |
| 47 | `(21,100150966554447558,Ssds)` | 4 / contiguous `9995,9996,9997,9998` | `INDEXED_CHILD` | 4/4 有身份; distinct 4; 重复额外 0 | `valu.indx` | 0.26.1:x4, 0.26.2-test:x4, 0.26.2:x4, 0.3:x4, 0.3.1:x4, 0.3.2:x4; seq stable | 结构相符 |
| 48 | `(21,100150979439349449,Ssds)` | 4 / contiguous `9951,9952,9953,9954` | `INDEXED_CHILD` | 4/4 有身份; distinct 4; 重复额外 0 | `valu.indx` | 0.26.1:x4, 0.26.2-test:x4, 0.26.2:x4, 0.3:x4, 0.3.1:x4, 0.3.2:x4; seq stable | 结构相符 |
| 49 | `(21,100606641109822773,Ssds)` | 4 / contiguous `9955,9956,9957,9958` | `INDEXED_CHILD` | 4/4 有身份; distinct 4; 重复额外 0 | `valu.indx` | 0.26.1:x4, 0.26.2-test:x4, 0.26.2:x4, 0.3:x4, 0.3.1:x4, 0.3.2:x4; seq stable | 结构相符 |
| 50 | `(21,100606795728645465,Ssds)` | 4 / contiguous `10039,10040,10041,10042` | `INDEXED_CHILD` | 4/4 有身份; distinct 4; 重复额外 0 | `valu.indx` | 0.26.1:x4, 0.26.2-test:x4, 0.26.2:x4, 0.3:x4, 0.3.1:x4, 0.3.2:x4; seq stable | 结构相符 |
| 51 | `(25,563181881786422,ctms)` | 4 / contiguous `10278,10279,10280,10281` | `OLD_NEW_PAIR_SET` | 4/4 有身份; distinct 4; 重复额外 0 | `valu.nwvl.Ttea,valu.odvl.Ttea` | 0.3.1:x4, 0.3.2:x4; seq stable | 结构相符 |
| 52 | `(25,821952632447485018,dbty)` | 2 / contiguous `51,52` | `SCALAR_SEQUENCE_LWW` | 0/2 有身份; distinct 0; 重复额外 0 | `$` | 0.25:x2, 0.25a:x2, 0.26:x2, 0.26.1:x2, 0.26.2-test:x2, 0.26.2:x2, 0.3:x2, 0.3.1:x2, 0.3.2:x2; seq stable | 结构相符 |
| 53 | `(55,4294967297,ADDR)` | 589 / dispersed `45,62,71,89,98,…,9888,9905,9914 (n=589)` | `RELATION_SET_APPEND` | 589/589 有身份; distinct 589; 重复额外 0 | `dcty,dtty,duni` | 0.25:x589, 0.25a:x589, 0.26:x589, 0.26.1:x589, 0.26.2-test:x589, 0.26.2:x589, 0.3:x589, 0.3.1:x589, 0.3.2:x589; seq stable | 结构相符 |

### 反例与跨版本变形：0 组

- 未发现 53 组内部身份缺失（对身份规则组）、Ssds/COPY/ADDR/ctms 身份冲突、身份字段模式跨版本变化、分类随版本改变，或已检出的同身份 old/new 链断裂。没有可如实列出的结构反例。
- 另未见内层字段形状或候选身份集合在相邻 present 版本间变化；序列哈希轨迹仍逐组保留在 JSON。
- 这不是“53 组执行器规则全部证实”：最多说明既定身份假设在各版本观测中没有被这些反证器击穿。
- 同身份链实测：`Nntp` record_index 12→13 的值为 0→6，下一条 `olvl.sckn=0`；`Ntxr` index 24→28 的 `perc` 为 90→99，下一条 old `perc=90`。两类在 9 个世界版本的链检查均连续（各 9/9）；JSON 保留逐版本检查明细。
- 0.3.2 53 组版本首见：世界0.25=4; 世界0.26.1=32; 世界0.26.2-test=14; 世界0.3.1=1; 世界0.3.2=2。

## 3. 可疑模式清单（执行器任务输入）

以下 JSON 同步写入 `reports/merge_audit.json` 的 `executor_queue`；每项有可直接定位的 outer key、优先级、源数据观察与可证伪问题。优先核对 `lsop`、old-level 与删除/无效标记，而非根据最终数据库外观反推。

| 模式 | 优先级 | 键数 | 候选解释需验证 |
|---|---|---:|---|
| `COPY_TARGET_SET` | HIGH | 14 | 重复 COPY 行是累积三个目标操作，还是存在覆盖/先后依赖？dtty+dcty+duni 是目标身份还是操作身份？ |
| `INDEXED_CHILD` | HIGH | 32 | 同一外层 Ssds 键下，lsop 是否以 nwvl.valu.indx 为槽位更新键，exis=0 是否删除/停用槽位？ |
| `NESTED_CHILD_SEQUENCE` | HIGH | 1 | 同一 (id,nati.Nnat) 重复项是否按顺序只更新该子项？0→6 / old=0 的链是否是执行器实际读写？ |
| `OLD_NEW_PAIR_SET` | MEDIUM | 1 | ctms old/new Ttea pair 是否按 pair 身份并存，还是每行执行时删除/替换旧队伍关联？ |
| `RANGE_CHILD_SEQUENCE` | HIGH | 1 | 同一 Ntxr interval identity 的 perc 90→99 是否为原位字段更新，且其它区间行保持？ |
| `RELATION_SET_APPEND` | HIGH | 1 | ADDR 对关系目标是集合追加/按目标更新，还是整组替换？特别核验 standalone 工农杯单行是否保留世界 589 项。 |
| `SCALAR_SEQUENCE_LWW` | HIGH | 3 | dbty/Cnam/Csnm 的同键标量多写是否真按 record_index 顺序最后写入，字段级 old-value 条件是否会阻止覆盖？ |
| `CROSS_ARCHIVE_1:PSJO:singleton_lww_candidate` | HIGH | 64 | 对每个键验证跨档案单条 new_value 是整记录替换，还是按 DBC op/field/old-value 条件应用；核对 caller 顺序改变时胜者与字段副作用。 |
| `CROSS_ARCHIVE_1:Pcna:singleton_lww_candidate` | HIGH | 544 | 对每个键验证跨档案单条 new_value 是整记录替换，还是按 DBC op/field/old-value 条件应用；核对 caller 顺序改变时胜者与字段副作用。 |
| `CROSS_ARCHIVE_1:Pfna:singleton_lww_candidate` | HIGH | 544 | 对每个键验证跨档案单条 new_value 是整记录替换，还是按 DBC op/field/old-value 条件应用；核对 caller 顺序改变时胜者与字段副作用。 |
| `CROSS_ARCHIVE_1:Psna:singleton_lww_candidate` | HIGH | 544 | 对每个键验证跨档案单条 new_value 是整记录替换，还是按 DBC op/field/old-value 条件应用；核对 caller 顺序改变时胜者与字段副作用。 |
| `CROSS_ARCHIVE_25:c3ln:singleton_lww_candidate` | MEDIUM | 3 | 对每个键验证跨档案单条 new_value 是整记录替换，还是按 DBC op/field/old-value 条件应用；核对 caller 顺序改变时胜者与字段副作用。 |
| `CROSS_ARCHIVE_25:cnam:singleton_lww_candidate` | MEDIUM | 3 | 对每个键验证跨档案单条 new_value 是整记录替换，还是按 DBC op/field/old-value 条件应用；核对 caller 顺序改变时胜者与字段副作用。 |
| `CROSS_ARCHIVE_25:csnm:singleton_lww_candidate` | MEDIUM | 3 | 对每个键验证跨档案单条 new_value 是整记录替换，还是按 DBC op/field/old-value 条件应用；核对 caller 顺序改变时胜者与字段副作用。 |
| `ORDERED_EXCEPTION_ALL_OUTPUT_KEYS` | HIGH | 8 | 未识别复杂 new_value 的重复操作必须保序；执行器应识别 lsop/old-level 约束，不可擅自整组折叠。 |

### 重点不确定点

1. **ADD R / 关系目标**：跨档案同键候选有 589 个世界关系目标及 `工农杯` 额外目标；identity union 得到 590 个候选目标。但 DBC 是否是逐条关系更新、追加还是整组快照，静态数据不能判定。
2. **Ssds/COPY**：槽位 `indx` 和目标三元组均稳定且组内唯一；执行器是否按槽位覆盖、是否把 `exis=0` 当删除、COPY 是否有序副作用仍未知。
3. **标量序列**：dbty 两条不同 wire 标量（字符串/整数），Cnam/Csnm 各两条字符串写入；Record-order LWW 是重推导规则，不是引擎证据。
4. **Nntp/Ntxr**：同身份的 old/new 值链是最强的顺序证据，但需要执行器任务验证 old-level 是否为比较条件、更新粒度是否限制于内层成员。
5. **缺席语义**：状态候选假设 absence=no-op；本文数据无法排除全表/列表快照、隐式删除或旧值条件失败。

## 4. Editor 合并视图再攻（editor.exe 静态）

- 首次重用 `ida/editor_merge_v2.i64` 失败：IDA 返回 rc=4，提示恢复 unpacked ID0 时 `Permission denied`。未覆盖该库；为避免打开冲突，将 `input/editor.exe` 复制到工作区临时名，按 `python -I` + IDA 9.4 `idalib` 执行 `scripts/ida_focus.py --db input/editor_audit.exe --pe input/editor.exe 0x14022CC10 0x140234290`，新建 `ida/editor_audit_focus.i64`。临时 PE 副本之后移除；原 exe 未改。
- 两个目标在新建数据库中均从 `JUMPOUT` 恢复为完整 Hex-Rays 函数：`sub_14022CC10` 范围 `0x14022CC10–0x14022DF30`；`sub_140234290` 范围 `0x140234290–0x140234B10`。目标/xref 摘要在 `reports/merge_audit_ida_probe.json`，完整伪码在 `reports/reverse_engineering/decompiled/function_14022cc10.c`、`reports/reverse_engineering/decompiled/function_140234290.c`。
- 有限调用链进展：`sub_140234290` 是 UI/event dispatch 路径；指令 `0x140234A02` 直接调用 `sub_14022CC10`（IDA xref type 17）。`sub_140234290` 的处理路径多处引用 VA `0x1419081DD`；其 3 个引用点为 `0x14022D919`、`0x1402344DD`、`0x140234977`。PE section 映射确认它属于 `.debug` 节的 raw offset `0x19077DD`、RVA `0x19081DD`，字节串以 `.fmf\0` 起始；这支持文件类型过滤/路径处理线索。
- 两个函数更像事件/UI 处理：反编译显示 `.fmf` 字符串传入字符串/控件转换 helper（含 `sub_1408094C0`、`sub_1407D3AD0`、`sub_1407D31D0`）；event 分支再调 `sub_14022CC10`。其中未恢复出“枚举所有档案→按档案排序→逐个 apply DBC”的调用链；目标函数也未显示 `.dbc` 加载循环。
- **结论仍未证实**：本轮确实消除了 JUMPOUT 并得到一个 UI 回调链，但这个链不足以证明 Editor 自动多档案合并显示；也不足以否认。既有 `.fmf` / `afe.` / Database Changes 字符串只是格式与界面词汇证据。

## 5. 限制与重跑

- 本复核基于已解码 JSON，同一源产物的独立第二实现；它能暴露仲裁代码与 b18 输出不一致，不能验证 decoder 无偏差，也不能替代引擎执行器语义真值。
- 档案次序只按输入参数保留。抽样跨跨度只用于代表性覆盖，不能证明 FM 的真实档案加载顺序。
- 未启动游戏；未修改游戏/用户 Documents；所有新产物位于工作区。
- 重跑：`python -I scripts/merge_audit.py`；自定义顺序：`python -I scripts/merge_audit.py --files <workspace-json-1> <workspace-json-2> ...`。抽样规模参数不可低于 60。
- 机读结果：`reports/merge_audit.json`；本报告：`reports/MERGE_AUDIT.md`。
