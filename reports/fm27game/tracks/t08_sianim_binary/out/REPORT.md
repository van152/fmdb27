# T08：FM27 `sianim` AMD/CAT 静态格式分析

## 1. 范围与结论摘要

分析对象为游戏只读目录 `shared/data/sianim/animations/` 下的 8 个目标文件。解析器与验证均为离线 Python，不启动游戏、不写入源目录。

已确认的结构层：

- 三份完整 `.amd` 有可重复验证的 3 字节前导区、11 字节定长表项、重复计数与一个尾随 `f32`；逐项输出了每个 raw row。
- 四份 `.cat` 均以 `CAT\0` 开始，偏移 `0x04` 的 little-endian `u32` 均为 `38`。
- `pack.cat` 末尾可完整提取 5,820 个 NUL 分隔资源路径。
- `.cat` 主体的 clip 记录边界、压缩/量化、时长、帧率、骨骼和轨道语义，以及 AMD 到 CAT/name 的逐条映射，**本次没有破译到可验证程度**。因此下文不会把路径数写成 clip 数，也不会猜测字段含义。

全部文件合计 **113,975,232 bytes**（约 108.70 MiB，113.98 MB）。文件大小、SHA-256、完整 AMD 表项及识别出的路径均收录于 `sianim_inventory.json`。

## 2. 证据来源与可复现脚本

- 二进制源（只读）：`<steam-lib>\steamapps\common\Football Manager 27\shared\data\sianim\animations\`
- 解析器：`lib/sianim_codec.py`
- 自检与 JSON 生成器：`scripts/t08_verify.py`
- 文件清单和逐项结果：`tracks/t08_sianim_binary/out/sianim_inventory.json`
- 格式摘要：`amd_format_spec.json`、`cat_format_spec.json`

复核命令：

```text
py -V:3.12 -B scripts/t08_verify.py --selftest
```

自检对 8 个文件执行读取和解析，并校验文件大小、AMD 行数与重复计数、行边界、CAT 头、pack 路径数/分类和男女路径后缀比较。通过输出 `T08 selftest: PASS`，进程返回码为 `0`。

## 3. `.amd` 已确认格式

### 3.1 三份完整文件共有的字节布局

偏移均相对文件起点；多字节值为 little-endian：

| 偏移 | 长度 | 观察到的表示 | 说明 |
|---|---:|---|---|
| `0x00` | 1 | `u8`，三份完整文件均为 `0x04` | 含义未知，不擅自称为版本/魔数 |
| `0x01` | 2 | `u16` | 三份完整文件中等于随后解析出的 row 数 |
| `0x03` | `11 × count` | 定长表 | row 布局如下 |
| `3 + 11×count` | 2 | `u16` | 值重复表头计数 |
| `5 + 11×count` | 4 | `f32` | 数值可解码，但语义未知 |
| `9 + 11×count` | 剩余字节 | opaque payload | 不将其投影结果冒称为姿态/特征/动画帧 |

每个 11-byte row 的字段及 row 内偏移：

| row 内偏移 | 长度 | 解码名称 | 已确认范围 |
|---:|---:|---|---|
| 0 | 4 | `start` (`u32`) | raw 数值范围端点；实际单位未知 |
| 4 | 4 | `end` (`u32`) | raw 数值范围端点；实际单位未知 |
| 8 | 2 | `tag` (`u16`) | 离散 raw 值；语义未知 |
| 10 | 1 | `flags` (`u8`) | 三份文件的全部 row 均为 0 |

所有已解析 row 均满足 `start <= end`。`start` 序列在三份文件中各有 3 次下降，故它不是简单全局单调偏移表。

### 3.2 AMD 实测统计

| 文件 | 字节数 | row 数 | table end | echoed count | 尾随 `f32` | payload 起点 | `start` 范围 | 最大 `end` | `Σ(end-start)` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `locomotion_male.amd` | 8,259,025 | 1,447 | 15,920 | 1,447 | 0.0019332850 | 15,926 | 32–172,190 | 172,238 | 51,824 |
| `locomotion_female.amd` | 7,076,130 | 1,503 | 16,536 | 1,503 | -0.0257288087 | 16,542 | 2–186,812 | 186,845 | 45,100 |
| `locomotion_official.amd` | 648,569 | 2,550 | 28,053 | 2,550 | 0.0120127089 | 28,059 | 131–187,068 | 187,126 | 68,775 |

表项 `tag` 分布（只表示原始数值及频数，不赋予骨骼/动作类别含义）：

- 男：`22:6, 23:10, 48:3, 278:487, 279:197, 302:401, 304:343`。
- 女：`64:2, 75:3, 86:3, 100:3, 320:418, 331:432, 342:334, 356:308`。
- 官方：`0:13, 3:12, 6:5, 9:7, 256:814, 259:851, 262:442, 265:406`。

三个 payload 起点分别为 `0x3E36`、`0x409E`、`0x6D9B`（十进制见上表）。这些统计只验证表边界与数值分布，不足以推导 `start/end` 的单位、`tag` 的类别含义或 CAT 中的具体索引。

### 3.3 5 字节小文件

`locomotion.amd` 长度仅 5 bytes，原始字节为 `04 00 0c 40 71`。虽然偏移 1 的两个字节可读成 `0x0c00`，但该候选计数要求表至少延伸到偏移 33,801，而文件只有 5 bytes。因此解析器将它标记为 `short_opaque_stub`，不把 `3072` 当作有效动画条目数，也不称它为空文件。

## 4. `.cat` 已确认格式与路径目录

### 4.1 文件头

4 个 `.cat` 文件都满足：

- `0x00–0x03`：字节 `43 41 54 00`（`CAT\0`）。
- `0x04–0x07`：little-endian `u32 = 38`（字节 `26 00 00 00`）。
- 主体从 `0x08` 开始；主体内部 clip 条目及压缩/轨道结构仍未解出。

| 文件 | 字节数 | CAT header | 本次确认的路径数 | 实际 clip 数 |
|---|---:|---|---:|---|
| `locomotion_male.cat` | 35,442,004 | `CAT\0`, 38 | 未提取到可确认路径目录 | 未知 |
| `locomotion_female.cat` | 29,717,081 | `CAT\0`, 38 | 未提取到可确认路径目录 | 未知 |
| `locomotion_official.cat` | 3,026,725 | `CAT\0`, 38 | 未提取到可确认路径目录 | 未知 |
| `pack.cat` | 29,805,693 | `CAT\0`, 38 | 5,820 个资源路径 | 未知；5,820 不是 clip 计数 |

### 4.2 `pack.cat` 可读路径区

解析器按已验证的根前缀、可打印 ASCII 和 NUL 分隔规则提取：

- 路径区起点：文件偏移 **29,385,961**（`0x01C064E9`）。
- 路径区终点：**29,805,689**（exclusive，`0x01C6CC79`）。
- 区间长度：419,728 bytes；包含 5,820 个以 NUL 结尾的路径。
- 紧随其后的 `u32` 位于偏移 **29,805,689**，值为 **419,732**；它与所取路径区长度相差 4。这里只报告可复验的数值关系，不推断它的字段意义。
- 根分类：`male/` 3,292、`female/` 1,607、`cutscene/` 876、`game/` 44、`STABcutscene/` 1。合计 5,820，路径无重复。

路径提供可读资源名称，但本次未找到从这些路径到 `locomotion_*.amd` row 或相应 `.cat` payload 的可靠键/偏移映射。

## 5. 男/女/官方库差异

1. **AMD 行数**：男 1,447、女 1,503、官方 2,550。它们是解析出的 AMD 表行数，不等同于已确认的 CAT clip 数。
2. **原始 tag 取值不同**：分布见第 3.2 节。没有 schema、偏移或解码证据支持将 tag 命名为骨架 ID、动作类型或骨骼映射。
3. **pack 路径名的性别前缀比较**：去掉首级 `male/` 与 `female/` 后按完整后缀字符串精确比较，得到 5 个共同后缀、3,287 个 male-only、1,602 个 female-only。五个共同后缀为：
   - `actions/get_tackled/tackled_stop/move_run_tripped_stand`
   - `actions/miscellaneous/player/stand/stand_protest_to_official/stand_appeal_for_foul_18b`
   - `actions/miscellaneous/player/stand/stand_protest_to_official/stand_appeal_for_foul_and_card_for_opposition_18c`
   - `contexts/stand_in_wall/idle_stand_in_wall_14a`
   - `contexts/stand_in_wall/stand_in_wall_as_free_kick_taken_18a`

   这是 `pack.cat` 路径名的词法比较，不能据此声称动作数据相同或骨架映射相同。
4. `pack.cat` 没有独立 `official/` 根目录统计；官方裁判库的 CAT/AMD 名称表及骨架映射未建立。不得用 male 路径里的裁判字样代替官方 CAT 索引。
5. 源目录上级已有的 T04 清单记录 44 个 JSON schema、每个 16 个 feature；这些 schema 是独立 JSON 配置上下文。本次没有证明其某个 feature 与 AMD row、CAT 轨道或 clip 元数据一一对应。

## 6. 未破译内容及边界

以下项目仍标为未知，避免把猜测写成格式规范：

- CAT 内部实际条目总数、逐 clip 边界以及与 AMD row 的索引/偏移/ID 关联。
- `.cat` 是否使用自定义压缩、量化格式，及其解码参数。
- 单条动作时长、帧率、骨骼数、骨骼名称/映射、轨道类型和关键帧结构。
- AMD `start/end/tag` 的单位、`trailing_f32` 含义，以及 payload 中浮点投影的字段语义。
- `pack.cat` 的路径目录如何关联到三个 locomotion `.cat` 和 AMD 表。

因此本交付是**已验证的 AMD 表结构 + CAT 头部/路径名目录解析器和完整清单**，而不是声称已经完全解码 CAT 动画数据。进一步破译需要找到并验证 CAT 的块目录/解码规则后，再做逐条动画统计；本报告没有虚构 clip 数、骨架或时长。
