# QA 审计整改日志（RECTIFICATION_LOG）

执行：2026-11-15（b23_qa_rectify）。上游审计：`FM_FORMAT_ADVERSARIAL_QA.md` + `FMRTE_CLEANROOM_AUDIT.md`；两处硬伤（AFE_FORMAT.md 证据来源更正、DBC_FORMAT.md 0x20 日期同步）已由主调度先行修复，本日志只记剩余整改。约束遵守：未改 AFE_FORMAT.md / DBC_FORMAT.md / SAVE_FORMAT.md / VARLEN_ROWS.md / modding_read_save.py / modding_editor_fmf_crypto.py / modding_decode_dbc.py / modding_encode_dbc.py / modding_varlen_rows.py / modding_census_*.py / fmedit.py / merge_state.py / lang_update_layer.py；FMRTE 目录只读；未启动游戏。

## 1. 证据等级图例 + reports 措辞 sweep —— 已完成

**README.md**：在"已确认的关键事实"前新增"证据等级口径（2026-11-15 QA 整改统一）"小节，定义 L1（构造字节/自家解码器复读）/ L2（与独立参照等值：XML/官方档案/真实事实）/ L3（exe 静态证据 VA）/ L4（游戏或编辑器实际加载验收，全工作区当前 0 项），并规定"未标注默认归最低适用级、跨级混称视为措辞缺陷"。管线图与"用户实测清单"未重写（约束）。

**grep 证据（基线）**：`grep -rnE "验证通过|byte-exact|实锤|确证" --include="*.md" reports/`（排除两份审计文档自身）命中 4 文件 5 句：FMEDIT.md:61、MULTI_FILE_SEMANTICS_V2.md:7/8、qa/SELFTEST_ROUNDTRIP.md:10；另按重点文件扩展检查"验证/核验/全表验证/链路自检"措辞。

就地标注/收紧（只改措辞与口径注，不改结论）：

| 文件 | 修改 |
|---|---|
| reports/FMEDIT.md | :61-62 日期公式"逐一验证通过"后追加口径注：L1 自家双向复读 + L2 与同 stem 用户 XML 等值（replicate diff=0），不含 L4；链接 DATE_BASE_VERDICT 三源裁决 |
| reports/MULTI_FILE_SEMANTICS_V2.md | :7 "IDA 已实锤…"收紧为"已有 exe 静态证据（L3…；不再称'实锤'）"，注明来源实为 `ida/editor_merge_v2.i64`（editor.i64 rc=4）并链接 IDA_PROVENANCE.md；:8 "静态实锤"→"L3 静态证据"；:95 "60/60 通过"追加口径注（L1：对自家解码产物 JSON 的第二遍独立复读） |
| reports/DBDAT_FORMAT.md | 状态段后新增全报告证据等级注（字节结论 L1；fm.i64/editor.exe 结论 L3，登记见 IDA_PROVENANCE；坐标/城市名 L2；无 L4） |
| reports/editor_presets/PRESET_SEMANTICS.md | §1.2 标题下加口径注（文法为 L1：对 1,178 个字段流成员全量消费归纳）；§1.4 加两条"硬证据"的口径注（ftye=L1 结构等值；XSvC=L2 与官方资源 comps.txt 逐行比对；均非 L4） |
| reports/qa/SELFTEST_ROUNDTRIP.md | 标题下加口径注（回环结论 L1；官方 frame header 复现对照 L2 仅限 frame header 字节；无 L3/L4） |

**复查 grep（整改后）**：剩余关键词命中均已带口径注（FMEDIT.md:62/63 为注解本身；SELFTEST_ROUNDTRIP.md:12 为精确限定句 "not byte-exact direct input"）；MULTI_FILE_SEMANTICS_V2.md 的"实锤"仅存于"不再称'实锤'"注解原文。

**重点文件 SAVE_FORMAT.md**：按约束未动。审阅结论：其措辞已自带限定（:37 "这证明样本容器有效，不等同于验证修改版能被游戏接受"；:54 已声明"未声称不存在其他分段"），无需要就地收紧的含混句；若 b25 后续修订可顺手在文件头加一行"证据等级见 README"。→ 记为遗留项 §7.1。

## 2. IDA 证据来源登记表 —— 已完成（新建 reports/qa/IDA_PROVENANCE.md）

登记方法：`grep -rnE "\.i64|ida/" --include="*.md" reports/ README.md opensource/ archive/` + `grep -rlE "editor\.exe|fm\.exe|sub_[0-9A-Fa-f]{8,16}|0x14[0-9A-Fa-f]{7}" --include="*.md" reports/ README.md`，命中 25 个文档（含 qa/baseline 5 个快照镜像）。

登记内容（详见 IDA_PROVENANCE.md）：

- §1 资产表：`ida/fm.i64`（可打开，SHA-256 `00d37232…`）、`ida/editor.i64`（**rc=4 不可用**，SHA-256 `dc499116…`）、`ida/editor_merge_v2.i64`（可用，`7dcd3b57…`）、`input/fm.exe`（哈希与 reports/manifest.json 一致）、`input/editor.exe`（**此前无 manifest 记录——审计缺口，已在表内登记** SHA-256 `b82ebe8e…`；并实测其真实代码在 .rdata/.reloc 两段）。
- §2 逐文档 9 条登记：文档 → 声称来源 → 实际可行方式 → 关键 VA 清单 → 重放命令（`scripts/ida_focus.py`）。登记过程中实测纠正了一处易混点：MULTI_FILE_SEMANTICS(_V2).md 的目录枚举链 VA（0x142D02A80/0x1452EB520/0x140FF3650/0x140FF5510 等）经 unwind 表验证属 **fm.exe**（.sdata/.arch 段），editor_merge_v2.i64 只覆盖 editor.exe 的字符串引用——两库证据不得混同。
- §5 editor.i64（rc=4）加注核对：全仓 6 个引用文档逐一核对，**全部已带"rc=4 不可用/实为 input/editor.exe"加注，无遗漏**（含主调度本轮已改的 AFE_FORMAT.md:65）。
- 支撑性脚本改动（约束未禁、默认行为不变）：`scripts/ida_focus.py` 增加 `--db`/`--pe` 参数；`scripts/focus_disasm.py` 增加 `set_pe()`（默认仍 fm.exe，不影响 pcrel_refs.py）。实测：editor 链 `--db ida/editor_merge_v2.i64 --pe input/editor.exe` 可解出 0x1407C5A20/0x144067A80 等函数边界；4 个 VA 无 unwind 记录（0x141758450、0x1412162C0、0x1419841B0、0x141983F80），已在 §6 重放边界注明。

遗留：§7.2（三个历史 IDA 脚本仍指向损坏的 editor.i64）。

## 3. Ssds indx 术语澄清 —— 已完成

reports/DBDAT_FORMAT.md「`Ssds` 原始 item 布局」节，在 "`indx` 由 `0x1449A0ABC` 分支从 item 索引 byte 读取…" 条目后追加术语澄清注：磁盘序列化槽固定 8 字节 = `capc(i32@+0)+sage(i16@+4)+cond(i8@+6)+flags(u8@+7)`，**没有**逐槽 indx byte；"item 索引 byte" 指 exe 内运行时 item accessor（`sub_1449A06C0`）的槽位序号；磁盘侧 indx 由 8 槽先后顺序推断（"槽位顺序提供 indx=0..7"）；schema 侧 `Ssds.indx` 是编辑器/运行时字段名，并提醒勿把运行时对象布局当磁盘布局。原句与结论未改动。

## 4. .26.2 口径 sweep —— 已完成（无需新增补注，证据留档）

grep `0\.26\.2`（.md 全仓 + scripts/）：涉及"复刻/回环/等值"表述的位置仅有——

- reports/editor_fmf/DBC_FORMAT.md:118/119/128：**已自带** "仅与 .26.1 的 10,053 条前缀可比 / 104 条无 XML 锚点" 限定（主调度本轮已同步，文件按约束未动，复核确认无遗漏）。
- README.md:87-88："用户实测清单"两行（repacked / records-roundtrip）是产物描述而非等值声明；按约束"实测清单不要重写"未动。其中"与原件逐字节相同"指 AFE 重包对照（AFE_FORMAT.md:113 已限定），"端到端回环件"指本地 round-trip（DBC_FORMAT.md:168 已限定 L1）。
- 其余命中（MULTI_FILE_SEMANTICS.md:72-73、MULTI_FILE_SEMANTICS_V2.md:62-63、VALIDATION_V4.md:143、SELFTEST_ROUNDTRIP.md:42/62、QA_REPORT.md:105、scripts 内样例文件名）均为档案名/行数统计/validator 输出/时间线，不构成 .26.2 复刻或 XML 等值声明，无需补注。
- opensource/repo 与 docs 五篇：`grep -rnE "26\.2|\b40[13]\b"` 0 命中。

结论：全仓不存在未注明 ".26.1 前缀 10,053 条可比" 的 .26.2 复刻/回环表述；README 实测清单行的限定由上游 AFE_FORMAT.md/DBC_FORMAT.md 承载。

## 5. 词表 401→403 sweep —— 已完成

实查锚点：`reports/editor_gen/replicate/codec_tables.json` → `id_to_code=403`、`code_to_id=403`（脚本实测）。

grep `\b401\b|400\+`（.md，排除 qa/baseline 快照与两份审计文档）：

- **reports/FMEDIT.md:56（唯一词表规模表述）**：原"当前 400+ 个 id 全部双射无冲突"→ 改为"当前 **403** 个 id 全部双射无冲突（`codec_tables.json` 实查 id_to_code=403、code_to_id=403；旧口径'401/400+'已废弃）"。
- 其余 401 命中均与词表无关，未动：EDITOR_DATA_ANALYSIS.md:27（中国入欧洲统计列）、BATCH_CORNER_STANDS.md:17（行偏移 3,401,909）、qa/baseline/*（历史快照不回写）、两份审计文档原文。
- scripts/、opensource/repo：0 命中。

## 6. 开源防污染检查 —— 已完成

**新建 scripts/check_thirdparty_absence.py**（stdlib-only，`python -I` 可跑，只读扫描 + 写结果 JSON）：

- 扫描 opensource/repo 全部文件，二进制（含 \x00）跳过；模式 5 组：FMRTE 反编译类名 `Ajr/Ajo/Abv/Ahb/Ahn/Aea/Agg`（词边界）、类型名 `BackupSerializer/BackupManager/SaveGamePathStructure/PersonMemoryAddress`、原生 helper `memreader`、命名空间/产品词 `fmrte`（忽略大小写）、任意 `*.cs` 引用；0 命中 → PASS / exit 0。
- **自触发规避**：OPEN_SOURCE_CHECKLIST.md 新增条目不在正文展开模式原文，PATTERNS 以脚本为唯一事实源。
- **运行结果**：`opensource/thirdparty_absence_result.json` —— **PASS**：13 个文本文件、2 个二进制跳过、hits=0、errors=0（2026-11-15）。
- **负样本验证**：向临时目录投放含 `Ajr.cs`/`BackupSerializer`/`namespace Fmrte`/`Abv`/`FMRTE` 的合成文件 → FAIL、6 hits、exit 1（验证后已删除临时目录）；确证检测器有效。
- **opensource/repo/OPEN_SOURCE_CHECKLIST.md** 第 3 节增补 **3.4 第三方反编译特征零命中（发布前必跑）**：核查命令、PASS 判据（hits=0 且退出码 0）、结果 JSON 留维护者侧（衔接 8.3）。

## 7. 遗留项

1. **SAVE_FORMAT.md 证据等级头注未加**（约束：b25 在用不动）。其措辞已自带限定，风险低；建议 b25 收尾时在文件头补一行"证据等级口径见 README（本报告结论 L1/L2，无 L4）"。
2. **reports/SAVE_WRITE_REQUIREMENTS.md（b25 在产文件，本轮窗口内出现/更新，未动）**：grep 发现 10 处"实锤"。其用法多已自带范围限定（如"实锤（4 份全量样本）"、"尚未实锤…完整高层链"），但按新图例建议 b25 收尾时统一加注等级（多为 L1 样本字节事实 + L3 fm.exe 静态证据；"结构实锤"→"L3/L1"）。
3. **三个历史 IDA 脚本指向损坏的 editor.i64**：`scripts/ida_editor_enum.py`、`scripts/ida_editor_afe_scan.py`、`scripts/ida_load_editor_reloc.py` 运行必 rc=4。属退役/历史工具未改；editor 侧 IDALIB 重放改用 `ida_focus.py --db ida/editor_merge_v2.i64 --pe input/editor.exe`。
4. **editor.exe 副本此前无 manifest 登记**：哈希已补录于 IDA_PROVENANCE.md §1；建议后续并入 reports/manifest.json 或独立 editor manifest（manifest.json 本轮按惯例未动）。
5. **fm.i64 正被并行会话占用**（松散 fm.id0/id1 存在）：其哈希仅代表登记时点；需要长期重放锚点时应在会话空档重算哈希。
6. **L4 仍为 0 项**：README 实测清单 5 份产物待用户加载测试；证据等级图例已把 L4 明确为唯一未验证环节。
7. audit 提出的 deeper 项（b17 table_extra_N 行偏移表、people_db 表加载器、save 写回游戏验收）超出本整改范围，维持 FMRTE_CLEANROOM_AUDIT.md 的优先级排序。

## 附：本轮写入清单

- 修改：README.md、reports/FMEDIT.md、reports/MULTI_FILE_SEMANTICS_V2.md、reports/DBDAT_FORMAT.md、reports/editor_presets/PRESET_SEMANTICS.md、reports/qa/SELFTEST_ROUNDTRIP.md、scripts/ida_focus.py（--db/--pe）、scripts/focus_disasm.py（set_pe）、opensource/repo/OPEN_SOURCE_CHECKLIST.md（3.4）
- 新建：reports/qa/IDA_PROVENANCE.md、reports/qa/RECTIFICATION_LOG.md、scripts/check_thirdparty_absence.py、opensource/thirdparty_absence_result.json
- 只读引用：reports/editor_fmf/AFE_FORMAT.md、reports/editor_fmf/DBC_FORMAT.md、reports/save_decode/SAVE_FORMAT.md、reports/qa/FM_FORMAT_ADVERSARIAL_QA.md、reports/qa/FMRTE_CLEANROOM_AUDIT.md、D:\tmp\fmrte\fmrte_legal（未打开文件，仅用审计文档转述特征）
