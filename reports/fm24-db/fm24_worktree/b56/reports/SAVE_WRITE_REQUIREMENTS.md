# FM24 存档写入要求（静态/只读结论）

> 证据等级口径见 README「证据等级口径」；本报告内"实锤"均已加注等级（L1 = 样本字节事实/自家解码器，L3 = fm.exe IDA 静态证据）。全报告**无 L4**：任何写入产物未经游戏实际加载验证，"可行/建议"均不含游戏接受含义。

## 结论先行

- **容器本身可重建**：`.fm` 是未加密的 `fmf.` 外壳；目录没有成员 hash/type 字段。成员数据是直接 Zstandard frame，目录也是一个独立 Zstandard frame。
- **必须更新的校验**：`fm.exe` 内置 Zstd 解码器有明确的 frame checksum 验证路径：帧头 checksum flag 开启时，计算 XXH64 派生的 32-bit checksum 并与帧尾 4 bytes 比较。改写压缩 frame 必须重新生成 checksum；仅替换解压数据、沿用旧 checksum 不行。高层 save reader 是否能关闭该验证选项，尚未追到调用处。
- **只改 `game_db.dat` 是否可行**：对于**原位、等长、既有记录字段修改**，没有证据表明 `memory_pools.dat` 会把旧字段值覆盖回来；它不是对象堆快照，而是按类型记录的 pool/计数元数据。这个路线在容器和 pool 层面**可行但未获游戏接受验证**，不能声称 fm.exe 一定接受。
- **高层加载链仍有缺口**：IDA 已追到 Zstd frame 解析/解压/checksum，但未将 `.fm` 魔数、目录遍历、成员名 `game_db.dat` 与 runtime `GAME_DB_RECORD` 建成一条有调用/xref 证明的完整链。故“改后游戏认不认”最终仍为**未知**。

## 证据样本与全量校验

四份用户 Documents 存档只读复制到 `reports/save_decode/samples/`；脚本输出只写本工作区。执行：

```powershell
python -I scripts\modding_read_save.py --toc "reports/save_decode/samples/<save>.fm"
```

每份 `--toc` 都解压并校验全部成员，完整 TOC 与逐项 SHA-256 在 `reports/save_decode/toc/*.toc.json`。

| 样本 | 文件 bytes | TOC 成员 | 全部解压 bytes | `game_db.dat` 解压 bytes | `memory_pools.dat` bytes |
|---|---:|---:|---:|---:|---:|
| `1 1-大连人.fm` | 25,277,174 | 1,092 | 126,470,562 | 83,432,017 | 12,105 |
| `1 1- 失业中.fm` | 53,582,218 | 1,126 | 201,890,367 | 110,153,142 | 13,808 |
| `1 1- 失业中 (v02).fm` | 51,056,821 | 1,122 | 195,369,669 | 109,530,117 | 13,659 |
| `1 1- 失业中 (v03).fm` | 45,086,193 | 1,120 | 181,467,501 | 106,968,099 | 13,581 |

共 **4,460/4,460** 个成员均以一个完整 Zstd frame 解压成功、长度与 TOC 一致；frame checksum flag 均开启。四份样本所有成员及目录 frame 参数均为 `window_size=1,048,576`、`dict_id=0`、`content_size=unknown`、checksum=true。各样本成员数据区无重叠/空洞，最后一个成员 frame 恰好结束于目录 marker。

## `.fm` / TOC 可写格式

### 外层头和尾部

- `0..8`：`02 01 66 6d 66 2e 08 00 00`（`fmf.` magic/header）。
- `u64le @9`：`toc_absolute - 9`；目录 marker 的绝对位置为 `9 + field`。
- `u64le @17`：`data_base_absolute - 9`；四份样本均为 `17`，故 data base 为 `26`。
- `byte @25`：四份均为 `0x03`，不是 TOC entry count；语义未解，重建时保留。
- TOC marker 是第二个 9-byte `fmf.` magic；目录 Zstd frame 从 `marker + 9` 起并延伸至 EOF。
- 旧报告所称 `toc_prefix_9_bytes` 实际是**末成员 frame 的最后 9 bytes**，不是额外 footer/gap：四份样本中 `last_member_end == toc_absolute`。

### 解压目录的递归结构

按 `scripts/modding_read_fmf.py::DirectoryReader` 和四份真实目录全量消费结果：

```text
DirectoryNode := string(folder_name), u32le(file_count), FileEntry[file_count],
                 u32le(child_folder_count), DirectoryNode[child_folder_count]
string       := u32le(UTF-8 byte length), UTF-8 bytes
FileEntry    := string(name), string(extension), u64le(offset),
                 u64le(packed_size), u64le(unpacked_size),
                 u64le(time1), u64le(time2)
```

每条固定尾部为 **5 × u64le = 40 bytes**。`offset` 相对 data base；`packed_size` 是完整直接 Zstd frame 长度；`unpacked_size` 是解压长度。`time1/time2` 是两个原始 u64 元数据值（常见哨兵，也有正常变化值），语义未解。**不存在 per-entry hash 或独立 type 字段**；扩展名只是单独存放的 UTF-8 字符串。

因此，换入新的 `game_db.dat` 压缩 frame 时：

1. 更新该 entry 的 `packed_size`、`unpacked_size`（若解压长度变了）。
2. 若压缩长度变化，更新其后所有成员的相对 `offset`；样本成员区是紧密连续布局。
3. 重建/重压缩目录 Zstd frame，并把它放在第二个 `fmf.` marker 后。
4. 重算 `u64 @9` 指向新的目录 marker；`@17` 在保持 data base=26 时仍是 17；`@25=0x03` 保留但语义未知。
5. 保留未修改成员的 `time_fields`；不存在需要更新的 TOC hash。

### Zstd frame 参数约束

真实存档成员都是一个直接 Zstd frame（无额外长度壳、无字典、无 declared content size、checksum 开启）。目录 frame 同样有 checksum，样本 window 为 1 MiB。安全写入选择应至少满足：单 frame、无 trailing bytes、dict id 0、checksum enabled；建议使用与样本等价的 unknown content size/checksum 配置。1 MiB window 是样本观察值，不是已证明的 fm.exe 固定要求。

## IDA：fm.exe 的校验链和边界

IDA 输入为工作区 `input/fm.exe` / `ida/fm.i64`，image base `0x140000000`。关键静态产物：`reports/save_decode/ida/probe.json`、`reports/reverse_engineering/decompiled/function_1452a5dd0.c`、`reports/reverse_engineering/decompiled/function_1452a6080.c`、`reports/reverse_engineering/decompiled/function_1452ae890.c`、`reports/reverse_engineering/decompiled/function_145293bd0.c`、`reports/reverse_engineering/decompiled/function_145293db0.c`。

### 已实锤（L3，fm.exe IDA 静态证据）：Zstd 内部解码与 frame checksum

1. **帧头/魔数**：`sub_1452A5DD0`（VA `0x1452A5DD0`）。其代码在 `0x1452A5EAF` 比较 `0xFD2FB528`（Zstd magic `28 b5 2f fd`）；也识别 skippable magic `(magic & 0xfffffff0) == 0x184d2a50`。解析 frame descriptor、可选 content size、dict-ID 字段和 window descriptor；拒绝 reserved bit `0x08`，window descriptor `>0xAF` 返回错误。checksum-presence 来自 descriptor bit `0x04`。
2. **流式解码**：`sub_1452AE890`（VA `0x1452AE890`）调用帧头解析，并在 `0x1452AF767` 调 `sub_1452A6080` 解码 frame/block。`sub_1452A5DD0` 的 xrefs 包含 `0x1452AEB57`、`0x1452AEC87`、`0x1452AEFDE`、`0x1452AF6B9`；`sub_1452A6080` 的调用点为 `0x1452AF767`。
3. **checksum 对比**：`sub_1452A6080`（VA `0x1452A6080`）先检查 frame 的已解压长度；checksum-present 时要求至少 4 bytes。它调用 `sub_145293DB0`（XXH64 派生 checksum finalizer，call @`0x1452A6935`），随后在 `0x1452A694B` 执行 `cmp [rdi], eax`，不匹配则在 `0x1452A694D` 分支到错误路径（返回 `-22`）。hash 状态由 `sub_145293BD0` 累积。该验证受 context 开关控制：`a1+30108 == 0` 时计算并比较；高层调用是否设置为跳过，尚未追到。
4. **结论**：fm.exe 有明确的 Zstd **XXH64-derived 32-bit frame checksum 验证代码**，不是 CRC32/Adler32。它是损坏检测，不是签名/认证。静态扫描命中两处 IEEE CRC 多项式数据（`0x14584A3B0`、`0x145D43A80`），但没有 xref/调用链证据把它们连到 save；不能据此说 `.fm` 另有 CRC。

### 高层 `.fm` 加载链目前的边界

| 阶段 | 证据 | 状态 |
|---|---|---|
| 外层 magic/header | 真实文件 offset 0 的 9 bytes、`u64@9/@17` 与目录 marker 已由四份样本全量解析 | **数据实锤（L1 样本字节）**；fm.exe 中对应比较点未定位 |
| TOC 解析/逐成员 dispatch | 目录树和成员范围由 `modding_read_save.py` 全量解码，1,092–1,126 条/存档 | **格式实锤（L1 自家解码器）**；IDA 中高层 parser/dispatch VA 未定位 |
| 每成员 Zstd 解压 | IDA `ZSTD_INPUT_STREAM` RTTI VA `0x14634C6B0`；Zstd parser/stream/checksum 函数见上一节 | **Zstd 内部路径实锤（L3）**；与 `.fm` archive caller 的直接 xref 未实锤 |
| `game_db.dat` 到运行库 | `GAME_DB_RECORD` RTTI VA `0x1463313A0`、`GAME_DATABASE_RECORD` VA `0x146331EB30`；真实 member 是 `tad.` v3569 | **组件/数据各自实锤（L3 RTTI + L1 数据）**；member→runtime 的直接调用链未知 |

IDA 字符/常量扫描没有发现完整 9-byte `fmf.` magic、ASCII/UTF-16 `game_db.dat`、`memory_pools.dat` 或 `person_db_changes.cmt` 的直接引用；高层 TOC 解析函数和逐成员 dispatch 尚未定位。
- 仍可确认同一二进制中有 RTTI `SAVE_SYSTEM`（字符串 VA `0x146332830`）、`LOAD_GAME_FINISHED_EVENT`（`0x146332BA0`）、`ZSTD_INPUT_STREAM`（`0x14634C6B0`）、`GAME_DB_RECORD`（`0x1463313A0`）及 `GAME_DATABASE_RECORD`（`0x146331EB30`）。另有字符串 VA `0x145ACB00A`=`..\\..\\generic\\main\\save_system.cpp`、`0x145ACB078`=`save_game`、`0x145ACB0DB`=`save_game_internal`、`0x145ACB522`=`load_game_oldest_version`、`0x145ACB53B`=`load_game_move_to_path_on_success`、`0x145ACB55D`=`auto_load_game`。当前 IDB 对这些字符串未给出有效 xrefs，故它们只能证明相关组件/符号字符串存在，不是可定位的函数地址，也不是这些类之间的调用链证据。
- 所以已追实的是“fm.exe 的 Zstd 解码器会按条件校验 frame checksum”；**尚未实锤 `.fm magic → TOC → 成员解压调用 → game_db.dat → GAME_DB_RECORD` 的完整高层链**。没有游戏进程/修改版存档加载测试。

## `memory_pools.dat`：不遮蔽字段值，但会影响结构性写入

四份 `memory_pools.dat` 均严格按以下结构解析到 EOF：`tad.` v0、`u16le entry_count@8`，后续重复 `u32le name_len + UTF-8 pool/type name + u32le value`。Dalian 样本 465/465 项、360 个不同名称、105 条 `SMALL_OBJECT_POOL`；另外三份 entry count 为 522、517、515。值是 per-type/pool 数字元数据，例如 Dalian 样本 `STADIUM=48,556`、`STADIUM_SIDE_LIST=48,555`、`STADIUM_CHANGE=465`、`PERSON_NAME=873,847`。

**结论（结构实锤 L1：四样本一致；精确语义未知）**：这不是包含对象实例字段的 heap snapshot，也不是 `game_db.dat` 的副本，不能直接把已修改字段覆盖回去；更像 pool/类型的分配计数或容量目录。数字究竟是当前对象数、容量还是分配游标，以及 fm.exe 会否从 game_db 重建它们，仍属未知。仅改既有记录字段时保留原文件是合理首选；新增/删除对象、改变记录族数量时，不应假定旧计数安全。

## `game_info.dat`、版本与 CMT 联动

- 四份 `game_info.dat` 都是 2,950 bytes、`tad.` v42；offset 12 有 `24.3.0+0`，offset 21 附近有 `mf.` 标记，offset 258 起可见相同的 manager patch 名称列表（42 个可读项）。
- 四份对应 `game_db.dat` 都是 `tad.` v3569，头部含 `2430K2`。这能证明版本族一致，但不是 game_info 与 game_db 的 fingerprint 绑定。
- 对四份样本比较，`game_info.dat` 中未发现对应的完整 `game_db.dat` SHA-256；offset 25–257 等字段仍有大量不透明/变化数据。**存在版本信息已实锤（L1）；是否还有内部指纹、时间戳，以及它们是否与 game_db 联动：未知**。写入时保留原 game_info 全字节，除非另有字段级证据。
- `person_db_changes.cmt` 是独立的 person database-change 成员（旧报告已解出 10,646 条）；加载时是否会重放并覆盖 `game_db.dat` 的同一字段尚无静态调用链证据。编辑人物值时应把 matching `duni/prty/nwvl` 冲突列为阻断风险；不能笼统断言 cmt 必须重写，也不能断言它无关。

## 写侧检查清单（置信度）

| 要求/风险 | 状态 | 写入建议 |
|---|---|---|
| 外层 magic、header offsets、嵌套目录 marker | **实锤（L1 样本）** | 重建时按新 TOC marker 重算 `@9`；维持 data base 时 `@17=17`；`@25=0x03` 原样保留。 |
| entry 字段、相对 offset、packed/unpacked size、两个 time fields | **实锤（L1：4 份全量样本）** | 重新写目录；无 hash/type 需要计算。 |
| 成员 Zstd checksum | **实锤（L3 fm.exe 解码代码 + L1 4,460 帧）** | 任何重压缩 frame 生成新 checksum；保持单 frame、无 trailing bytes。 |
| `game_db.dat` 自身版本/内部表目录/引用完整性 | 版本 **实锤（L1）**；完整 serializer **未知** | 不改 magic/version/表布局；优先固定长度、原位改字段，避免新增/删除记录。 |
| `memory_pools.dat` 会否覆盖 game_db 字段 | **“不是字段快照”实锤（L1）；加载语义推测** | 固定记录数编辑先原样保留；改变 pool 人数/类型时暂停并解析计数语义。 |
| `game_info.dat` fingerprint/time 与 game_db 联动 | 版本 **实锤（L1）**；fingerprint/time **未知** | 暂不改；没有证据要求为字段修改同步版本或 hash。 |
| `person_db_changes.cmt` 对人物值的重放/覆盖 | **未知** | 非人物修改先保留；人物修改需按 `duni/prty` 检查冲突，必要时同步设计。 |
| `save_game_summary.dat`、`humans.dat` 等成员的依赖 | **未知** | 首轮修改均原样保留，不删成员。 |
| fm.exe 接受修改后的存档 | **未知（本任务未加载测试，且禁止启动游戏）** | 不能宣称可接受；只得出“容器与 Zstd 可正确重建”。 |
| 外层签名/档案级 hash | **未观察到；高层链不完整** | TOC 无 hash 字段；仍保留“未定位的高层校验”风险，不把静态搜索未命中当成数学证明。 |

## 推荐首个写侧原型

1. 只对工作区副本操作；解压并保留所有非目标成员的原始压缩 frame。
2. 仅在 `game_db.dat` 已知记录中做**等长字段原位修改**，不增删条目、不改 ID/索引；重新压缩该成员并启用 Zstd checksum。
3. 按新 frame 长度重算 `packed_size` 和后续相对 offsets，重建目录 frame/checksum，并更新外层 `@9`；其余成员（含 pool/info/summary/CMT）原样保留。
4. 产物先做本脚本的全量 TOC/frame/长度/checksum 验证。这个验证只证明容器结构有效，**不证明 fm.exe 完整加载成功**；后者仍需不在本任务约束内的独立验证。

## 独立验证注记（2026-11-15 收官合并）

外部强 AI 工作区（现 `reports/strongai_save/`，原 fm24editor）对同一批问题独立得出了与本报告一致或互补的结论：
- 4 份存档 4,460 成员全解压（合计 705,198,099 bytes）、frame checksum 全过、成员数据区连续无空洞——与本文"证据样本与全量校验"一致；
- `memory_pools.dat` 独立结论："pool 描述/计数元数据表，不是对象堆快照"——与本文结论一致（独立交叉验证，置信度提升）；
- 独立 `tmc.` 解码器消费全部 10,646 条 `person_db_changes.cmt` 到 EOF，且 4 存档 CMT 解码哈希一致（版本级共享覆盖层）——本文 CMT 联动判断的外部印证；
- 其列为 writer 阻塞项的四处（fm.exe 加载调用链、9 字节 TOC 前缀、pool 双 u32 语义、CMT 应用顺序/DELE/UpAC）与本文"高层加载链边界"一致，两处证据合并使用。
