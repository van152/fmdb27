# FM24 存档 `.fm` 读取与静态结构对齐

> 证据等级口径见 README「证据等级口径」：本报告结论为 L1（自家解析器对 4 份样本的字节事实）与 L3（fm.exe IDA 静态证据），**无 L4**——修改版存档未经游戏实际加载验证，报告中"可行/可重建"表述均不含游戏接受含义。

## 样本、只读边界与复跑

样本为 `1 1-大连人.fm`。按约束，分析前先将用户存档复制到工作区：

- 工作副本：`reports/save_decode/samples/1 1-大连人.fm`
- 大小：25,277,174 bytes；SHA-256：`c95d47e935f2b83d0885a99aef64ce12b7f4930577c70dbab599f218cb15ced2`

新增 `scripts/modding_read_save.py`。若传入的存档不在 `samples/`，脚本先复制到该目录，再解析；源存档只读。输出都限制在 `reports/save_decode/`。

```powershell
python -I scripts\modding_read_save.py --list "reports/save_decode/samples/1 1-大连人.fm"
python -I scripts\modding_read_save.py --toc "reports/save_decode/samples/1 1-大连人.fm"
python -I scripts\modding_read_save.py --extract "reports/save_decode/samples/1 1-大连人.fm" "1 1-大连人/game_db.dat"
```

- 完整 1,092 项成员清单：`reports/save_decode/lists/1 1-大连人.members.json`
- 已解出 `game_info.dat`、`memory_pools.dat`、`save_game_summary.dat`、`game_db.dat`、`humans.dat`、`person_db_changes.cmt` 至 `reports/save_decode/extracted/1 1-大连人/1 1-大连人/`；每个成员有单独的提取/hash 记录，见 `reports/save_decode/extractions/`。

## 外层容器

样本是**未加密的 fmf. 容器**，没有 AFE 的 AES envelope：

| 位置 | 观察值/解释 |
|---|---|
| `0..8` | `02 01 "fmf." 08 00 00` |
| `@9` u64 | 存储值 `25,263,310`；按 `9 + value` 得嵌套目录 marker 的绝对偏移 `25,263,319` |
| `@17` u64 | 存储值 `17`；按 `9 + value` 得成员 data base `26` |
| `@25` byte | `0x03`；**不是**本样本的叶成员数（目录解析出 1,092 项），语义未解 |
| TOC marker | 绝对偏移 `25,263,319` 处为第二个 `fmf.` magic；Zstd directory frame 从其后 9 bytes 开始，即 `25,263,328` |

旧版报告把 `toc-9..toc` 的 9 bytes 称作“前缀”；全量重验显示它们不是独立 footer：4 份样本的最后一个成员 frame 均恰好结束于 TOC marker，因此这 9 bytes 是末成员 frame 的尾部。嵌套 `fmf.` marker 后立即是目录 Zstd frame，且该 frame 延伸到 EOF。

目录 wire 格式：递归目录节点为 `u32le UTF-8 folder-name length + folder-name`、`u32le file_count`、文件条目、`u32le child_folder_count`、子节点。每个文件条目为 `u32le name length + UTF-8 name`、`u32le extension length + UTF-8 extension`，再接 40-byte 固定区：`u64le offset`（相对 data base）、`u64le packed_size`、`u64le unpacked_size`、`u64le time1`、`u64le time2`。没有 hash 或独立 type 字段；扩展名仅是名称字符串的一部分。每份样本成员数据区无空洞、无重叠，条目按各自 offset 定位。

新增 `--toc SAVE` 会完整导出字段与每项解压 SHA-256，并以 `allow_extra_data=False` 要求单个完整 Zstd frame、核验目录声明长度和 frame checksum。4 份本机真实存档共 4,460 个成员全部通过：每成员都是直接 Zstd frame、checksum flag 开启、`window_size=1,048,576`、`dict_id=0`、frame content size 未声明；全部 4,460 项均成功解压且长度匹配。完整报告位于 `reports/save_decode/toc/*.toc.json`。这证明样本容器有效，不等同于验证修改版能被游戏接受。

## `game_db.dat` 与 client/server 表对齐

存档 `game_db.dat` 解压后为 83,432,017 bytes，SHA-256 `9214658821afcac569095580bea9ea87e03f981c3537dc08b01a2f6f41e0a3df`。开头是 `03 01 "tad."`，u16 version `3569`，因此确认它属于 TAD 数据族；但它**不是**一个普通 `table_N.dat` 的 14-byte 表头：@8 的 u32 是 `0x42420000`，随后还出现 `BB`、`0x000f`、重复版本及 `2430K2` 等 preamble 字段。尚未恢复整份 game_db 的 table directory/总表数。

与安装版 2430 数据库对照：

| 文件 | Directory entries | `table_*.dat` 前缀项 | 精确 `table_N.dat` 项 | table_21 rows | table_25 rows |
|---|---:|---:|---:|---:|---:|
| `client_db.dat` | 31 | 24 | 20 | 48,413 | 7,047 |
| `server_db.dat` | 77 | 64 | 59 | 48,413 | 7,047 |

安装版 server `table_21.dat` 的验证布局为 14-byte payload header、181-byte rows：`rdui@168`、`duni@172`、Ssds payload `@64`，8 个 8-byte 槽位；client 表的 table_21 是 38-byte 行，`duni@29`，没有完整 server Ssds 区。client table_25 为 127-byte rows，`duni@118`。

### 存档中的 table_21：强对齐证据

在 `game_db.dat` 中找到一个连续的 181-byte 行区，起始偏移 `27,837,785`，长度 `3,812,584` bytes，共 **21,064 rows**。对全部行验证：`rdui` 从 0 到 21,063 连续递增，`duni` 的两个 u32 重复；行区之后该模式立即失效。它与 server table_21 的身份字段、坐标字段、Ssds 槽位位置完全吻合，强烈支持 game_db 内嵌的是 live table_21 行布局。已识别的连续区块为 21,064 rows（安装版两端各 48,413）；由于 game_db 总目录尚未恢复，未声称不存在其他分段。

存档名和 game_db 文本均含“大连人足球俱乐部”。按 Dalian 城区坐标筛选，并要求 duni 在安装版 server table_21 与 game_db 行中唯一匹配、坐标 float32 完全相同，得到 5 个候选；以下至少 3 个有非零 Ssds capc，而对应安装版 server 行的 8 个 capc 全为 0：

| DBID | 存档 `rdui`/行索引 | 坐标（lat, lon） | 非零 capc 槽数 |
|---:|---:|---|---:|
| 23,098,527 | 10,046 | 39.10368, 121.81771 | 4/8 |
| 23,226,024 | 10,299 | 39.03778, 121.80021 | 4/8 |
| 23,226,085 | 10,305 | 39.09553, 121.81441 | 4/8 |
| **23,226,089** | **10,309** | **39.02054, 121.56171** | **8/8** |

DBID 23,226,089 是大连体育中心一带的球场候选；其存档槽位 capc 为 `12474, 5100, 7326, 5100, 12474, 5100, 7326, 5100`，安装版对应 8 槽 capc 均为 0。**注意：这 5 个候选的 exis 位均为 false**；证据是 Ssds payload 中 capc/sage 等字段非零，不代表“现存看台”已由游戏状态语义确认。当前没有解出俱乐部记录到具体 stadium DBID 的直接外键，因此 23,226,089 是基于位置的高相关候选，不声称已证明它是该存档俱乐部的 home-ground 关联。

行对齐与候选完整数据见 `reports/save_decode/game_db_alignment.json`。其 `table_25` 部分只做了 client competition（赛事/competition）表 duni byte-pattern 粗查：多个样本 ID 在 game_db 中单次出现；未找回 save table_25 的边界、stride 或总 row count，不能把这些命中当作完整解码。

## `humans.dat`、summary 与 memory pools

- `humans.dat`：1,340 bytes，`tad.` v19；头部不符合已经恢复的普通 table_21/table_25 行格式，记录布局未解。
- `memory_pools.dat`：12,105 bytes，`tad.` v0；已从样本完整解析为 `u16le entry_count@8` 后重复的 `u32le name_len + UTF-8 pool/type name + u32le value`，465/465 项恰好消费到 EOF。四份存档均按此结构完整消费；内容是 pool/type 的计数/元数据，不是对象字段堆快照。计数具体语义（容量、占用或分配游标）及其与 game_db 生成关系仍未解。
- `save_game_summary.dat`：1,678 bytes，`tad.` v22；含可读摘要文本/版本等字段，整体 serializer 未解。
- `game_info.dat`：2,950 bytes，`tad.` v42；含 24.3.0+0 等版本/patch 标记及管理器 patch 文本。

这些 `.dat` 成员不共享单一的 TAD 子版本或普通表 payload 结构；仅凭 `tad.` magic 不应把它们都当成 `table_N.dat`。

## `person_db_changes.cmt`

解压后的成员 725,050 bytes，magic `03 01 "tmc."`、version 3569、header count 10,646。复用 DBC `PayloadReader` 的通用 typed-value 解码，从偏移 12 起逐条读 record，**10,646/10,646 完整消费到 EOF**。统一外层 raw 字段序列为 `yttd/inud/ytrp/lvwn/srev/CApU`（逻辑字段 `dtty/duni/prty/nwvl/vers/UpAC`）；`nwvl` 值主要是 UTF-8 string（10,639），少量 boolean/byte/opaque 类型。

结论：`.cmt` 是 database-change 类数据，并与 DBC 共用 `01 + wire type`、record/field 和基础值编码族；但它的 magic/header 是 `tmc.`，行字段序列与 DBC `chcd` 变更信封不同，不能直接当作 DBC 或认为可互换。完整类型/属性统计见 `reports/save_decode/integrity_cmt_assessment.json`。

## 完整性与改档风险

- 本样本外层 TOC **没有成员 SHA-256/MD5 字段**，主 header/TOC 中也未发现 archive-level hash。所有成员 Zstd frame 的 checksum flag 开启，提供 frame 内容校验，但不是密码学签名；重新压缩可重新生成该 checksum。
- 对 memory_pools 与 save summary 的头尾/可读结构做了浅层检查，没有识别出单独的 cryptographic digest/checksum 字段；这**不能证明**内部不存在未识别的校验字段。
- 因此只能说“外层看不出全档 hash 阻止重打包”，不能推出修改存档后游戏一定接受。`game_db`/memory pool 引用一致性、summary、CMT 以及未解的内部校验均可能使存档失效。没有修改或重打包存档，也没有启动游戏测试。

## 未解项

1. game_db 头部 `BB`/`0x000f` 等字段含义、完整表目录/表总数、各表边界与总 row counts 尚未恢复；table_21 是依据重复-u32 duni、连续 rdui、181-byte stride 和坐标对齐定位的。
2. save table_25 仅有个别 duni 命中，比赛/competition 行的 save-side layout/count 未解。
3. Dalian 城区球场候选与俱乐部的直接 stadium 外键尚未解析；所有候选当前 `exis=false`，非零 capc 的实际显示/使用含义未验证。
4. humans、memory pools、save summary 的完整数据模型，以及任何隐藏的跨成员一致性校验未解。
5. `.cmt` 与 DBC 的具体应用语义、`UpAC` 含义未解。

以上均为从工作区样本副本和本机安装版数据库得到的静态证据；没有写用户目录、修改存档或启动游戏。写侧清单与 IDA checksum 结论见 [`reports/SAVE_WRITE_REQUIREMENTS.md`](../SAVE_WRITE_REQUIREMENTS.md)。
