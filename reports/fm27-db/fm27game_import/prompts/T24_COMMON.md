# T24 共享契约（FM27 人物属性成长逻辑）

## 唯一目标

搞清 FM27 的**人物属性成长逻辑**：训练课程 → 属性增量 → CA/PA 变化的完整数据链与公式。

## 红线（绝对不可违反）

1. **不 attach 任何进程**（rizin/x64dbg/ollydbg 全部禁止）。已实测：attach 会直接杀死 fm.exe。
2. **不下断点、不暂停线程、不注入 DLL**。
3. **一次 `WriteProcessMemory` 都不许**。全程只读磁盘文件。
4. 只写本仓库 `<fm27game>/` 内的文件；绝不改 `<game-root>\` 下任何内容。
5. 不联网下载。

## 已验证事实（直接用，不要重新验证）

### 1. 游戏是 Unity IL2CPP，符号完整

- `<game-root>/Football Manager 27 v27.0.1/fm_Data/il2cpp_data/il2cpp.usym`
  - 87,607,881 B，magic `sym-`，version 2，**record_count = 3,616,385**，record_size 24，header 24
  - `strings_offset = 24 + record_count*24 = 86,793,264`，strings_size 814,617
  - 每条记录：`address(u64 RVA) | method_index(u32) | file_offset(u32) | line(u32) | parent(u32)`
  - 字符串表 = **6,187 个唯一 `.cs` 源文件**
- `<game-root>/Football Manager 27 v27.0.1/fm_Data/il2cpp_data/Metadata/global-metadata.dat`
  - 15,699,808 B，sanity `0xFAB11BAF`，version 39，31 张表
  - typeDefinitions: 表19，count 20,104，stride 76
  - methods: 表5，count 143,695，stride 30
  - fields: 表11，count 91,932，stride 10
  - string: 表2，offset 983,708，size 2,877,112；**string_index 是 blob 内字节偏移，不是数组下标**
- **已实测**：`usym + metadata` 联合可以拿到任意 C# 方法的 `RVA + 符号名 + 源文件 + 行号`。
  示例：Training 34 文件/3,517 条，Ability 6/1,070，Person 45/25,915，Attribute 62/5,647。

**⇒ 不要用"特征扫描猜函数"。用 usym 直接查符号。**

### 2. 数据文件已解密到明文

- `.fmf` 归档：`lib/afe_codec.py` 的 `Archive(data)` → `.entries`（path/size/packed_size）、`.content[i]`（解压后明文）
- `.jsb` 序列化：`lib/jsb_codec.py` 的 `decode_jsb` / `to_plain_json` / `to_nested_json`
- 已解出的训练数据（**直接读，别重复解**）：
  - `runtime/fmf_out/training_training_sessions.jsb.json` — **59 门训练课程**
  - `runtime/fmf_out/training_training_session_categories.jsb.json` — **6 个类别**
  - `runtime/fmf_out/training_training_schedule_templates.jsb.json` — **99 个日程模板**
  - `runtime/fmf_out/constants_generated_training_constants.jsb.json` — **13 条训练常量**
- 课程字段：`name`、`attributes{attacking/defensive/goalkeeping/midfield → [category]}`、`condition`、`fatigue`、`happiness`、`injuries`、`sharpness`、`max_sessions_per_week`
- **注意**：`attributes` 只给"类别"，**不含数值权重**。权重不在此文件。

### 3. 数据库已解压成明文

- `runtime/db/people_db.plain` = **445,113,621 B**（由 `people_db.dat` 76,492,617 B 解压，zstd 单流，跳过前 12 字节内层头）
- 已定位：`Haaland` @ `0x09FD3EF6`（全名 "Erling Braut Haaland"，20 字节长度前缀）、`Bellingham` @ `0x04E54C24`、`Mbapp` @ `0x0F371F37`
- 名字前后是**定长 16 B 记录数组**：`03 01 | 3B id | ff | u32 | u32`
- 距 Haaland 名字 −0x292 处有 **20 个连续 1–20 值**：
  `[17,10,18,14,19,18,13,9,16,15,16,15,16,14,10,7,19,20,17,15]`
- **未解**：51 属性的顺序与边界、CA/PA 字节位置、权重 f32 位置、记录模板总长

### 4. 其它数据库（已解压路径）

- `server_db.dat` 68,764,863 → 解压 285,320,114 B（FMF-v8，77 成员）
- `client_db.dat` 15,995,917 → 解压 62,993,055 B（FMF-v8，31 成员）
- `basic_people_db.dat` 12,541,437 → 解压 58,444,216 B（single-Zstd）
- 解压方法见 `lib/db2700_reader.py`

### 5. C++ 引擎无符号（别浪费时间）

- `game_plugin.dll` 只有 **282 个导出**，全是 `game_plugin__fm__gameplugin__i_game_plugin_*` 插件接口
- `.debug$P` 全零填充，本地无 `game_plugin.pdb`
- 内部实现在 `.ecode`（RVA 0x5A8D000，约 300 MB 代码）
- **⇒ C++ 侧只能反汇编，不要指望符号。**

## 可用工具（全部已存在，不要重写）

```python
import sys; sys.path.insert(0,'lib')
from usym_parser import USymParser          # .header() .record(i) .source_files() .attach_method_names(names)
from il2cpp_v39 import MetadataV39          # .types() .methods() .fields() .type_methods(ty) .enums()
import afe_codec as A                       # A.Archive(data)
import jsb_codec as J                       # J.decode_jsb / to_plain_json / to_nested_json
import db2700_reader as D
import live_mem as LM                       # 仅磁盘/离线用；禁止 attach
```

- `USymParser.record(i)` 返回键名：`index / address / method_index / symbol / file_offset / source_file / line / parent`
- 批量取地址用 `u.method_indices`、`u.addresses`（不要逐条 `record()`，3.6M 条会慢）

## 产出规范

每个轨道在 `tracks/<id>/out/` 下产出：

1. **`DONE.md`** — 10 行以内：做了什么、结论、置信度、未解项
2. **`<name>.json`** — 机器可读结果，必须含 `method`（怎么做的）、`evidence`（关键字节/地址/行号）
3. 脚本放 `scripts/<id>.py`，必须能 `--selftest` 跑通并打印 `rc=0`

## 反冗余要求

- **不要重新解压已有明文**（`runtime/db/people_db.plain`、`runtime/fmf_out/*.json` 直接读）
- **不要重写 codec**（`lib/` 里都有）
- **不要做"候选枚举"式扫描**（T23H 给过 19,814 个候选、零命中，是反面教材）
- **先出最小可用结果再优化**：能定位 1 个球员的 CA/PA 就立刻落盘，再扩到 200 个
- 时间预算：**单轨道 40 分钟内必须落第一版 JSON**，超时就落"部分结果 + 卡点"

---

# 补充：<work-root>\fm27db 已有资产（必读，别重复造轮子）

`<work-root>\fm27db` 是一个已完成大量数据库语义分析的项目。**优先复用，不要重做。**

## 直接可用的结论

### 1. BASIC_PERSON 84 字节布局（L3，基于 editor.exe Hex-Rays 反编译）

来源：`<work-root>/fm27db/reports/ext1_people_l3_schema.json` → `basic_person.layouts.full`

```
+0  B marker            (实测 0x11)
+1  B person_type
+2  Q nation_ref
+10 Q club_ref
+18 Q secondary_nation_ref
+26 Q fourth_ref
+34 I mem72_u32
+38 I mem76_u32
+42 H world_reputation
+44 H current_reputation
+46 H home_reputation
+48 H current_ability      <-- CA
+50 H potential_ability    <-- PA
+52 H dob_compact_year
+54 H primary_job
+56 H secondary_job
+58 H job_nested
+60 H international_apps
+62 B pls_bits
+63 b plag_signed
+64 Q person_base_opaque_u64
+72 I ordinal
+76 I dbid
+80 I uid
```
另有 `layouts.official` = 34 B、`layouts.retired_name_strings` = 22 B。

### 2. 54 个属性的代码 / 名字 / 类别 / 偏移（已定名）

来源：`<work-root>/fm27db/scripts/ext1_people_attributes_l3.py`

```python
PD_OFFSETS = dict(zip(PD_CODES, range(23, 77)))   # 54 个，helper-relative
```
`PD_CODES` 顺序（即 offset 23..76）：
```
PDcr PDdr PDfn PDhd PDls PDmr PDmv PDps PDpn PDtk
PDvs PDhn PDae PDca PDcm PDkc PDth PDan PDdc PDoo PDpt PDrf PDft PDtc PDlf PDri
PDfl PDcs PDtm PDwr PDlt PDec PDro PDtp PDac PDfk PDst PDsm PDpc PDjm PDld PDdt
PDbl PDbr PDcy PDag PDal PDim PDij PDvt PDnf PDde PDcp PDcc
```
`PD_NAMES` 给出 code → (英文名, 类别)，类别含 Technical/Mental/Physical/Goalkeeping/Foot/Hidden。
**⇒ 属性顺序问题已经解决，不要重新枚举。**

### 3. 其它现成表

- `reports/ext2_master_l3_schema.json`（13 MB，79 张表 + 4CC 映射）
- `reports/fm27_field_dictionary.json`（字段字典）
- `reports/ext3_hard_enums_l3.json`（硬枚举）
- `schemas/fm27_field_dictionary/`
- `scripts/ext1_people_ida.py`（IDA 静态分析）、`scripts/ext5_unicorn_trace.py`（Unicorn 模拟）
- `scripts/w7_01_db2700_reader.py`（DB2700 读取器）

## 本轮新发现的记录结构（重要）

`basic_people_db.dat` 解压 58,444,216 B，payload_header 5 B（row_count u32 @0 = 701,095，reserved u8 @4）。

**记录是变长的，宽度由 `person_type` 决定：**

| 事实 | 证据 |
|---|---|
| row 0–779 全是 `ptype=1`，宽度 **84**，marker=0x11，CA≤PA，ordinal 0..779 连续 | 实测逐条 |
| row 780 是 `ptype=4`，宽度 **68**（65525 → 65593 处出现 `11 04`） | 实测 |
| `people_readers`：type1 有 5 个 reader、type2 有 5 个、type3 有 6 个、**type4 只有 3 个、type5 只有 2 个** | `ext1_people_l3_schema.json` |

**⇒ 固定 84 步长只能覆盖 ptype=1 段；必须按 ptype 分派宽度。**

## 已知产出位置

- `runtime/db/people_db.plain` = 445,113,621 B（完整人员表，含名字）
- `runtime/db/basic_people.plain` = 58,444,216 B（BASIC_PERSON，CA/PA 在这里）
- `runtime/fmf_out/*.json`（训练课程/类别/模板/常量，已解码）
