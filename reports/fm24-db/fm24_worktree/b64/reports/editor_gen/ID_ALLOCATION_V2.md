# FM24 ID 发号模型 V2：熵源、跨表身份与条件安全区间

状态：静态/只读结论；没有启动游戏或编辑器。IDA 证据为 L3，DBDAT 字节结构扫描为 L1，官方档案碰撞核对为 L2。全量机读结果：[`id_allocation_v2_audit.json`](id_allocation_v2_audit.json)。

## 结论摘要

1. `0x141758450` 的间接目标是 `MSVCP140.dll!?_Random_device@std@@YAIXZ`；FM24 安装目录的 `msvcp140.dll` 实现该导出时调用 `rand_s`。这是 OS 安全随机源，不是固定常量、时间、QPC 或 TEB 种子。`sub_1415F7F50` 的 LCG 初值因此不可预测。
2. **重要范围界定：这条 RNG 只证实 AFE key/IV 生成，不能据此判定 DBC `db_changes.rdui` 的熵源。** LCG 的唯一两处调用点是 AFE 读/写路径；没有静态调用链连接到 `rdui` 发号。官方 `rdui` 不做伪回测；其唯一性与范围统计见 §1.4。
3. 全量 client/server 目录共 108 个资源项，其中 79 个 `table_N.dat`（client 20、server 59）。按“固定行宽 + 全行 0-based serial + serial 后 repeated-u32 DUNI 且全行唯一”逐项检验，38 个表类型形成完整的行身份模型；另有 31 个 numeric-table/archive 实例无法以此模型闭合，具体状态逐项列在 JSON。`table_3`/`table_24` 变长身份仍是部分/候选模型。
4. DUNI **不是跨实体全局唯一**：38 个表类型之间有 642 对非空交集；`table_21` 与 `table_25` 本身有 3 个相同 DBID，语言层还证实 club 与 stadium 可共用键 676。发号必须按 table type 隔离，不能用全局 max/全局去重。
5. b11 的 590 个新身份（person 544、club 32、competition 14）与官方 15,319 条 Ssds 记录按 `dtty` 比较，**同类型 DUNI 冲突 0**。全量 DBDAT literal 扫描无 exact DUNI 命中；另有 2 个 competition DBID 以普通 u32 形式出现在未解的 `server table_49` row+4，作为歧义引用保留警告，不能谎称全局零命中。
6. **可以启用的安全候选**：competition 从完整 client `table_25` + 已分析 ADDR 集的 max+1 得到 `2,000,341,020`；stadium `table_21` 的候选为 `2,000,342,655`。Person/club 的安装库身份全集仍不完整，provider 继续 fail-closed：必须由调用方传完整 `seen_duni`，不能把新增 DBC 块当作基础库高水位。

## 1. RNG 熵源裁决（VA 级）

### 1.1 间接目标

对 `input/editor.exe` 使用 `scripts/ida_focus.py --db input/editor.exe --pe input/editor.exe` 静态加载；原 `ida/editor.i64` 仍不可用，不作为证据。

| 地址 | 观察 | 结论 |
|---|---|---|
| `0x1415F7F50` | LCG/PCG 风格的 48 字节生成器；Hex-Rays 全文在 `reports/reverse_engineering/decompiled/function_1415f7f50.c` | AFE key/IV byte-stream |
| `0x141758450` | 原始字节 `FF 25 92 F4 1E 00`，即 `jmp qword ptr [rip+0x1ef492]`；目标槽为 `0x1419478E8` | import thunk，不是时间/计数器读取函数 |
| `0x1419478E8` | `input/editor.exe` PE import table 对应 `MSVCP140.dll!?_Random_device@std@@YAIXZ` | `std::random_device` 外部实现 |
| bundled `msvcp140.dll` `RVA 0x39770` | 导出 `_Random_device` 首段在 `0x180039779` 调用 IAT `0x180056690`，其符号为 `api-ms-win-crt-utility-l1-1-0.dll!rand_s`；成功返回随机 u32，失败走错误抛出路径 | MSVC secure-random 调用链 |

`sub_1415F7F50` 初值混合为：

```text
state0 = (0xA4E7735A4C957F2D * uint32(_Random_device())
          + 0x5851F42D4C957F2E) mod 2^64
state[n+1] = (0x5851F42D4C957F2D * state[n] + 1) mod 2^64
```

然后通过 rotate/xorshift 输出字节。熵源裁决为 **OS 安全随机，单次调用不可预测**；不是固定常量、墙钟、QPC 或 TEB 派生值。`rand_s` 的下游 OS/UCRT 实现不在允许读取的游戏目录副本中，本次静态证据止于 CRT secure-random API 边界；该链不支持从进程时间或固定种子重建 AFE key/IV。

### 1.2 对 DBC `rdui` 的边界

IDA xref：`sub_1415F7F50` 仅有 `0x144067AA7`（AFE read）与 `0x14408E3D4`（AFE write）两个调用点；`sub_141758450` 仅由 `sub_1415F7F50` 调用。写入侧反编译见 `reports/reverse_engineering/decompiled/function_14408e3b0.c`。因此这次恢复的是 **AFE RNG**，不是 `db_changes.rdui` producer。它不能证明编辑器的 rdui 每会话随机，也不能证明可复现；后者仍未恢复。

官方 `Stadium improvements` 全档 16,024 个 `db_changes.rdui` 全部互异，范围 `36,916–999,969,085`；其中 Ssds 行 15,319 条。**历史回测未执行**（15,319 的命中分子为 N/A，不是 0），因为没有证据表明上述 AFE LCG 产生这些 rdui。provider 对新变更仍采用独立的 `secrets.randbelow(1..999,999,999)`、目标文件碰撞检查；给 seed 时可复现的是本工具的候选，不声称复现官方编辑器。

## 2. client/server 跨表身份普查

重跑审计会对两个目录全部 108 项解压后只读扫描；`modding_varlen_rows.py` 仅 import 并调用，未修改。对每个 numeric table 检验：

1. payload 是否满足 `14 + count × stride + 8`；
2. 某行内 u32 是否逐行精确等于 `0..count-1`；
3. 紧邻 serial 后的 u64 是否每行 `hi32 == lo32` 且全行唯一。

38 个类型通过完整组合检验，48 个 archive/table 实例包含这些模型；其中 10 个 client/server 同表 DUNI 集合完全相同。只有 `table_21` 的 serial 语义已独立确认为 `rdui=row_index`；其它表这里只称“row-index serial candidate”，不擅自把它们都命名成 rdui。

| 表类型 | client/server | 行数 | stride | serial 偏移 | DUNI 偏移 | DUNI DBID min–max | 区间内空隙 |
|---:|---|---:|---:|---:|---:|---:|---:|
| 0（award） | client=server | 3,545 | 77 / 77 | 64 / 64 | 68 / 68 | 102,406–2,000,327,414 | 2,000,221,464 |
| 2（city） | client=server | 56,293 | 43 / 43 | 30 / 30 | 34 / 34 | 5–2,000,341,156 | 2,000,284,859 |
| 5 | client / server | 7 | 34 / 48 | 21 / 35 | 25 / 39 | 1–7 | 0 |
| 6 | client / server | 115 | 16 / 40 | 3 / 27 | 7 / 31 | 1–133 | 18 |
| 19 | client / server | 28 | 45 / 46 | 32 / 33 | 36 / 37 | 1–29 | 1 |
| 21（stadium） | client / server | 48,413 | 38 / 181 | 25 / 168 | 29 / 172 | 600–2,000,342,654 | 2,000,293,642 |
| 22 | client / server | 449 | 13 / 79 | 0 / 66 | 4 / 70 | 1–449 | 0 |
| 23 | client=server | 278 | 14 / 14 | 1 / 1 | 5 / 5 | 1–2,000,313,236 | 2,000,312,958 |
| 25（competition） | client | 7,047 | 127 | 114 | 118 | 1–2,000,340,046 | 2,000,332,999 |
| 26 | server | 90,128 | 69 | 56 | 60 | 1–98,081,958 | 97,991,830 |
| 29 | server | 13,278 | 75 | 62 | 66 | 1–13,278 | 0 |
| 30 | server | 72,473 | 34 | 21 | 25 | 1–72,473 | 0 |
| 31 | server | 37,283 | 21 | 8 | 12 | 1–37,283 | 0 |
| 33 | server | 32,409 | 79 | 66 | 70 | 1–32,409 | 0 |
| 34 | server | 7,115 | 44 | 31 | 35 | 103–98,041,869 | 98,034,652 |
| 35（row model） | client=server | 890 | 15 / 15 | 2 / 2 | 6 / 6 | 1–2,000,254,886 | 2,000,253,996 |
| 37 | server | 465,712 | 40 | 27 | 31 | 1–98,206,088 | 97,740,376 |
| 38 | server | 5,241 | 39 | 26 | 30 | 1–5,241 | 0 |
| 39 | server | 117 | 42 | 29 | 33 | 1–117 | 0 |
| 42 | server | 17,721 | 26 | 13 | 17 | 1–17,721 | 0 |
| 43 | server | 535 | 46 | 33 | 37 | 1–535 | 0 |
| 46 | server | 7 | 25 | 12 | 16 | 1–7 | 0 |
| 49 | server | 792,149 | 36 | 23 | 27 | 1–792,149 | 0 |
| 50 | server | 45 | 26 | 13 | 17 | 1–45 | 0 |
| 51 | server | 59 | 23 | 10 | 14 | 1–59 | 0 |
| 56（agreement candidate） | client=server | 6 | 13 / 13 | 0 / 0 | 4 / 4 | 1–6 | 0 |
| 58 | server | 8 | 45 | 32 | 36 | 1–8 | 0 |
| 60 | server | 59 | 23 | 10 | 14 | 1–59 | 0 |
| 61 | server | 16 | 20 | 7 | 11 | 1–16 | 0 |
| 62 | server | 37,214 | 42 | 29 | 33 | 1–37,214 | 0 |
| 63 | server | 2 | 20 | 7 | 11 | 1–2 | 0 |
| 64 | server | 6,946 | 21 | 8 | 12 | 1–6,946 | 0 |
| 65 | server | 1,417 | 31 | 18 | 22 | 1–1,417 | 0 |
| 66 | server | 753 | 24 | 11 | 15 | 1–753 | 0 |
| 67 | server | 6,826 | 31 | 18 | 22 | 1–6,826 | 0 |
| 68 | server | 138 | 31 | 18 | 22 | 1–138 | 0 |
| 69 | server | 230 | 31 | 18 | 22 | 1–230 | 0 |
| 70 | server | 10,075 | 40 | 27 | 31 | 1–10,075 | 0 |

表中非表21的 serial 仅为逐行数据证据，字段业务语义未解。server `table_25` 虽然行边界未恢复，但 client 已验证的 7,047 个 DUNI 全部能在 server payload 中找到（7,047/7,047；仅作跨档案字面交叉，不伪称 server 字段布局已解）。完整目录中未闭合的 numeric table 实例：client `{3,7,8,9,10,18,27,41,47}`；server `{3,7,8,9,10,12,18,24,25,27,32,36,41,45,47,48,52,57,59,71,72,73}`。`table_41` 有 currency 行解析但没有证实的 DUNI 字段；`table_10` 有 nation DUNI locator 但没有完整行边界；`table_8` 的 126 行语言 ordinal 见 `LANG_LAYER.md`，是 ordinal 序列，不等同于实体 duni。

### Club/Team 变长表边界

- `table_3` header 84,259；b22 候选锚点只发出 84,250 片段、缺 9 行，身份锚点尚有已知跨字节/移位误读（b14 勘误例：Liverpool 172,800 应为 676；Dalian Yifang 23,325,084 应为 23,325,085；Dalian Chaoyue 23,245,626 应为 23,245,672）。因此这批锚点**不用于 high-water 或默认发号**。
- 语言层 club key union 84,315 个，范围 57–2,000,339,171；client inline 名称子集 55,711 个；这与 `table_3` 84,259 行数不相等，不能宣称完整。
- server `table_24` 有 84,507 行；重复-u32 全负载扫描得到 118,734 个候选值，但无通用行边界，候选值不当作完整 ID 集。`table_3` 与 `table_24` 的同 club key 交叉证据可用于匹配，不能替代完整 parser。

### 空间是否全局共享

按 38 个完整 row-DUNI 集求两两交集，有 **642 对表类型非空**。例如 `table_2 × table_21` 有 461 个重叠 DBID，`table_21 × table_25` 有 3 个（214,403、1,300,580、1,300,886）。语言层还独立验证 club/stadium 可同键（676 同时对应 Liverpool 与 Anfield）。因此必须按 `table_type` 保存、碰撞检查；同数值跨实体并非自动冲突。`table_21` 的 client/server 两份则是同一 48,413 个身份集合，不应视作两个 ID 空间。

## 3. 新建 ID 候选与安全区间

策略：**只取目标表完整 `seen_duni` 的 max+1，保留所有低位空隙，且每次检查候选碰撞**；不跨表取 max，不把未占用洞当作可用号。`allocation_window(table_type, seen_duni, complete=...)` 返回动态 `[max+1, 0xFFFFFFFF]` 候选区间及观察空隙；“安全”只在 same-table identity set 完整时成立，不是对未观察预留号的数学保证。

| 实体/table type | 已观察身份范围与数量 | 区间内空隙 / 其它证据 | 下一候选 | 判定 |
|---|---|---|---:|---|
| person / 1 | b11 ADDR 块 2,002,250,001–2,002,250,544（544 个连续） | 400,443,970 B `people_db.dat` + 54,060,043 B `basic_people_db.dat` 解压后，590 个新身份的低 u32 / exact duni 均 0 字面命中；但 person 身份字段及 high-water 未恢复 | 2,002,250,545（仅续观察块） | **不可默认发号**；provider 要完整 `seen_duni` |
| club / 3 | 语言层 key union 84,315 个（57–2,000,339,171）+ b11 ADDR 32 个连续（2,001,250,001–2,001,250,032）；观察并集 84,347 个 | 表3仍差 9 个 row boundary；候选锚点有已证移位误读；区间内空隙数不表示可用号 | 2,001,250,033（仅候选） | **不可默认发号**；provider 要完整 `seen_duni` |
| competition / 25 | client table25 7,047 个（1–2,000,340,046）；加 ADDR 14 个后 max=2,000,341,019 | base max+1=2,000,340,047 与首个 ADDR 精确吻合；base min–max 内有 2,000,332,999 个未占用值。ADDR 后的已观测空隙包括 2,000,340,048–057、2,000,340,059–2,000,341,000、2,000,341,003–2,000,341,009；有两个非 repeated-u32 DUNI 例外 | **2,000,341,020** | 有完整 table25/分析语料时可用条件 append 区间；不填洞 |
| stadium / 21 | client/server 各 48,413 个，600–2,000,342,654 | 2,000,293,642 个区间洞；48,413/48,413 `rdui==row_index`，server/client identity 集相等 | **2,000,342,655** | 完整 table21 的条件 append 候选；物理行 rdui 仍取下一行号 48,413，不是 change rdui |

注意：table10 是 nation 数据表候选，table9 是 nation localized-name stream；provider 别名已修正为 `nation -> table_type 10`，`nation_name -> 9`。JSON 也为其它 38 个可验证表给出 min/max/holes/max+1 候选；实体语义未知或结构不闭合的表不应照搬为新记录。

### 590 身份与官方/安装库碰撞核对

- 新身份按类型：person 544、club 32、competition 14。官方档案 15,319 条 `Ssds` 变更中，type 21 有 1,217 个唯一 duni、type 3 有 10 个唯一 duni；与 590 个新身份按相同 `dtty` 比较：**0 个冲突**。
- client/server 全部 108 个目录项的 raw payload 扫描：590 个完整 DUNI 值 **0 命中**；同一批低 u32 在 `people_db.dat`/`basic_people_db.dat` **0 命中**。table25 完整身份表也与 14 个新 competition DUNI 无同类型冲突。
- 额外歧义：`2,000,341,017` 在 server `table_49` row 768,665 的 row+4 命中一次；`2,000,341,018` 在 row 348,285、428,453、578,061 的 row+4 命中三次。它们只是普通 u32 literal，不是 exact DUNI，也不是已验证 table25 identity；row+4 字段语义未解，报告为歧义引用/标量，不冒称碰撞已确证。它们属于已观测 ADDR 块，不影响本次 max+1 候选 2,000,341,020，但新扫描继续保留警告。

## 4. Provider 行为与使用

`editor_id_provider.py` 扩展：

- `allocation_window(table_type, seen_duni, complete=False)` 输出表内 min/max、洞数、max+1、候选区间及完整集条件。
- `OBSERVED_NEW_ID_BLOCKS` 记录 590 个已分配观察块；目标 overlay 若包含这些记录，调用方必须把它们并入 `seen_duni`。table25 默认集合已包含该 ADDR 块；person/club 因基础全集不完整而拒绝默认发号。
- table25 的默认集合含完整 client table25 DUNI + 分析到的 type25 ADDR；下一 DBID 实测为 2,000,341,020。
- person/club 默认集合仍 `complete=false`，`provide_id()` 无完整 `seen_duni` 会拒绝；调用者应提供目标库完整集合及目标文件 `seen_rdui`。rdui 是独立字段，不能拿新增实体 DBID 或 DBDAT row serial 代替。

```python
from editor_id_provider import allocate_ids, allocation_window

# seen_duni 必须来自目标表的完整基础库 + 已叠加修改；seen_rdui 为目标 DBC 的已用变更 ID。
window = allocation_window(25, complete_table25_duni, complete=True)
duni, rdui = allocate_ids(25, complete_table25_duni, target_file_rdui,
                          seed="my-mod-v1")

# 新 person/club 在缺少完整 seen_duni 时不应调用默认 hook；传完整集合后再分配。
```

### 可重跑

```powershell
# 全表普查、ID 字面碰撞扫描、safe interval 与 JSON 证据；输出只在工作区
python -I scripts/editor_id_provider.py --audit --output reports/editor_gen/id_allocation_v2_audit.json

# editor.exe 静态 RNG 路线（本机 IDALIB 启动器；IDA 数据库/报告输出均留工作区）
python -I -c 'import os,sys,runpy; os.environ["IDADIR"]=r"<ida-root> Professional 9.4"; os.environ["IDAUSR"]=r"D:\tmp\fm24\.ida_user"; sys.path.insert(0,r"<ida-root> Professional 9.4\idalib\python"); sys.path.insert(0,r"D:\tmp\fm24\scripts"); sys.argv=["scripts/ida_focus.py","--db","input/editor.exe","--pe","input/editor.exe","0x1415F7F50","0x14408E3B0","0x144067A80"]; runpy.run_path("scripts/ida_focus.py",run_name="__main__")'
```

审计 JSON 包含 client/server 每个目录项、全部固定行身份模型、未解表、跨表 overlap、官方碰撞、table49 歧义 literal、people 文件扫描及动态候选区间。游戏安装目录和用户 Documents 均只读；所有新报告只写入工作区。
