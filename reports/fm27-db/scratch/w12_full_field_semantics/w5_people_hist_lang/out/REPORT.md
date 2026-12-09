# W5 — FM27 人物、履历与语言字段语义汇总

## 范围与证据

目标档案为 FM27 v27.0.1 / DB version 4000。此报告基于仓库已有的闭合解析、editor.exe 静态反编译/仿真产物与 FM24 对照；**本次未启动或挂载 editor.exe，也没有新增 L4 运行时观察**。原始游戏和编辑器目录保持只读。字段级证据与 VA 位于 `schemas/` 下引用的原始 schema；未解析项保留 unknown/held，不以猜测补全。

## 已有证据闭合

| 数据 | 确认结果 | 限制 |
|---|---|---|
| `basic_people_db.dat` | 701,095 行；types 1–3 为 84B、type 4 为 34B、type 5 为 22B；全量重建 diff=0 | 若干引用/opaque 字段及 bitfield 子位语义仍未知 |
| `people_db.dat` | 701,095 行；payload 445,113,621B；reader EOF closure diff=0；首 5,000 行 Oracle mismatch=0 | 有变长结构逐行解析和 reader VA，但现有导出不是所有 type 1–5 子段的完整语义词典；不能声称合同、偏好、关系等字段全部闭合 |
| 属性 | 球员 54 项 wire/object 映射；静态 GET/SET 和样例验证；教练公开属性映射在属性产物中 | 非球员内部属性 38 项中第 38 项没有经证实的 SET；不补猜 |
| `pl_hist` / `non_pl_hist` | 44B/24B stride；两档结构/链/EOF 闭合，closure diff=0；详情含逐字段偏移 | 字段名、日期和统计值已记录；部分 flags/tail/特殊值语义尚未证实，保留字段名而不扩展解释 |
| 语言档案 | 25 语种 × 16 表类型 × 2 档；800 成员重编码 diff=0，容器重建逐字节一致 | 语言表结构与成员闭合，不代表人物所有语言关系字段语义均已映射 |

## 履历行字段

偏移基于 `history_closure.json` 的 `row_layout`：

- 球员历史（44B）：`year_from` 0/2、`year_to` 2/2、`flags` 4/1、`apps` 5/1、`goals` 6/1、`fee_gbp` 7/4、`club_id` 11/4 与重复值 15/4、`comp_id` 19/4 与重复值 23/4、`seq_in_year` 27/1、join day/year 28/2、30/2、leave day/year 32/2、34/2、tail 36/2、38/2、next-row 40/4。
- 非球员历史（24B）：`club_or_nation_id` 0/4、join day/year 4/2、6/2、leave day/year 8/2、10/2、extra day/year 12/2、14/2、`job_role` 16/1、`job_subcode` 17/1、flags 18/1、19/1、next-row 20/4。

此处列的是已解析 wire 字段与偏移，不将含义未证实的 flags/tail 伪装成已解释枚举。完整统计与样例记录见 `schemas/history_closure.json`。

## 人物属性及类型

`schemas/attributes_fields.json` 与 `attributes_map.json` 保存逐项映射、属性码、中英文（如源数据提供）、wire 偏移、对象偏移及 VA 证据。球员属性块为 wire offset 29、length 69、54 项属性；内部对象偏移覆盖证据为 GET 索引与 SET 首次访问对应。非球员公开属性以及未闭合条目均按源数据原样保留。人物 type 计数：1 非球员 171,034；2 球员 517,459；3 兼任 4,041；4 官方 6,917；5 退役姓名 1,644。

## 本轮新增的实际逆向工作（W5）

### IDA / Hex-Rays

已将只读源 `scratch/ext2_l3_semantics/fm27_editor_work.i64` 复制到本任务 `out/fm27_editor_work.i64`，仅在副本上用 IDA 9.4 idalib/Hex-Rays 分析，成功导出 **26 个函数** 的伪代码至 `hexrays/`，清单为 `idalib_decompilation_manifest.json`。覆盖 BASIC_PERSON reader/getter/setter、表 reader、工厂、PERSON 基类、type 1/2/3 人物主 reader、官方/退役 reader、PLAYER getter/setter 等。副本 SHA-256 见 manifest。

这轮核验出的增量 L3 结论见 `w5_l3_findings.json`，其中：

- `sub_140C3A190 @ 0x140C3A190` 的 `PPlS` getter 确认仅由对象 `+103` 字节的 bit 4–6 解码；三个 bit 组合映射为 enum `11,14,12,13,15`，其余组合映射 `10`。这是代码级枚举转换闭合，**枚举的 UI 名称仍未知**。
- `PLag` getter 直接读取对象 `+106` 的有符号 `char`；reader 对应 wire offset 63。只闭合 wire/对象/访问器关系，不宣称业务含义。
- `sub_140C38DB0 @ 0x140C38DB0` 重新确认第四引用为 wire offset 26 → object `+56`，而不是此前未标出的其他位置；referent 语义仍 held。
- `sub_140D50C40 @ 0x140D50C40` 的 Hex-Rays 主 reader 确认显式 bulk-copy 69B player 属性块；与已有 wire offset 29、54 项 attribute map 相符。临时缓冲地址不能不经 header/base 调整当作绝对 wire 偏移。
- `sub_14109EB30 @ 0x14109EB30` 证实 OFFICIAL reader 存在 count-prefixed repeated subsegment，并有 `OFFICIAL_MATCH_STATS` 初始化路径；此处不把该 control-flow 证据夸大成逐列语义闭合。

### Frida 单点运行尝试

独立启动了第二个 editor.exe（PID 29192），使用参考 harness 的 write-restricted token、独立 profile 与 kill-on-close Job；启动前发现已有用户 editor.exe PID 27880，**未操作该进程**。Frida 16.5.9 attach 在 hooks-ready 前失败，目标以 `0xC0000142` 退出，harness 确认自己的进程已清理。原始档案未重定向、`<game-root>` 未写入。测试后系统出现 PID 33188 的 `editor.exe`（由 `explorer.exe` 启动，非本 harness PID），已确认并保持未触碰。完整失败证据在 `l4_probe_capture.json`；本次没有球员/教练/裁判运行时快照，L4=0。

## 明确未完成（不宣称“彻底解析”）

1. `basic_people_db` 中第四引用、若干 opaque 字段和 `PPlS` 位标签未闭合。
2. `people_db` 各类型合同、租借、偏好、关系、伤病、语言/国籍等所有变长子段，尚无全覆盖且语义闭合的字段字典。FM27 新字段的线索/静态证据仅按源 schema 收录。
3. 非球员第 38 项缺少 SET 证据；34 项公开教练属性可查源 schema，但本报告不推断未映射的 wire 字段。
4. 未做本次用户提出的知名球员/教练/裁判运行时内存对照，未产生动态实测结论。

因此该产物是**基于已有数据的整合包及诚实的进度报告**，不是用户要求的“全部字段语义彻底解析”完成声明。JSON 汇总位于 `people_full_semantics.json`；其 `schemas/` 子目录保存完整机器可读底稿。原始大型 JSONL/全量逐人数据没有重复复制，以避免制造冗余且仍不构成完整语义映射。
