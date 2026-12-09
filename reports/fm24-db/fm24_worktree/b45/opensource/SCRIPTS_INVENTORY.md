# SCRIPTS_INVENTORY.md — scripts/ 脚本开源取舍清单（评估记录，不改代码）

维护用途：记录工作区 `scripts/` 中每个脚本"进包 / 不进包"的决定与理由。本清单只是评估记录，仓库 `opensource/repo/` 当前不含任何脚本。

> **b45 核对更新（2026-11-16）**：原版清单只覆盖 61 个脚本，而 `scripts/` 实际有 **105** 个。
> 已补入 **44 个遗漏脚本**的分类（见 §D），并修正 5 处依赖/路径标注错误。
> 机器核对入口：`py -V:3.12 -I scripts/opensource_inventory_audit.py`（只读，输出
> `reports/editor_gen/opensource_inventory_audit.json`）。工作区现行路径是
> `<work-root>\fm24`，旧路径 `D:\tmp\fm24` 已退役（下称"旧路径"）。

判定基线（与用户确定的三档策略一致）：

- **不进包（硬边界）**：任何 exe/PE 逆向工具（含商业 IDA 依赖）、存档读取能力、写入游戏安装目录的能力。
- **条件进包**：脚本本身合法但硬编码了本工作区路径/报告目录，或依赖游戏派生数据（需先解耦或改为用户自生成）。
- **进包**：格式读写核心 + 用户文件工具，配合文档与合成样例。

## A. 进包清单

### 第一批（格式核心，直接对应 docs/ 五篇文档）

| 脚本 | 决定 | 理由（含进包前置改造） |
|---|---|---|
| `modding_read_fmf.py` | 进包 | 只读资源 FMF 读取器，`DirectoryReader` 是 afe. 容器目录解析的基础；需把硬编码游戏盘路径改为用户参数 |
| `modding_editor_fmf_crypto.py` | 进包 | 编辑器数据 afe. 解析/解密（AFE_FORMAT.md 的读取参照实现）；依赖 `modding_read_fmf`；需把 Documents 路径/输出目录改为参数 |
| `modding_editor_fmf_write.py` | 进包 | afe. 写入器（随机 key/IV + 回环自检），能力表"写入"项的主体；依赖前两者 |
| `modding_decode_dbc.py` | 进包 | cbd./chcd 解码器（DBC_FORMAT.md 的读取参照实现，12/12 全量消费）；需剥离工作区 XML 对齐/报告目录逻辑，保留纯解码 |
| `modding_encode_dbc.py` | 进包 | JSON→DBC 编码器（12/12 字节级回环）；依赖 `modding_decode_dbc` |
| `modding_editor_xml.py` | 进包 | 编辑器 XML 全字段解析器，纯 stdlib、无工作区耦合，最干净的进包件 |
| `modding_read_dbdat.py` | 进包 | tad. 表族只读读取器（DBDAT_FORMAT.md 的参照实现：固定行/查找/扫描） |
| `modding_db_names.py` | 进包 | DBID→本地化名称查询（语言更新资源索引）；依赖 `modding_read_dbdat`，**并隐性依赖 `lang_update_layer` 与 `modding_ltf`（b45 核对新增；原清单漏标，二者必须同批进包或做降级路径）**；只读用户自有文件 |
| `modding_club_stadium.py` | 进包（带条件） | 俱乐部↔球场关联（table_3/24/21）；依赖 `modding_read_dbdat`，`club_row_candidate` 分支另导入 `modding_varlen_rows`（b45 核对新增，原清单漏标）；其 save 模式涉及存档样本，进包时仅保留 base 模式或整体移后确认 |

### 第二批（生成/校验/比较链；随阶段②③发布）

| 脚本 | 决定 | 理由（含进包前置改造） |
|---|---|---|
| `editor_data_common.py` | 进包 | XML 工具公共库，是 `editor_gen/editor_validate` 的硬依赖，不进则第二批不成立 |
| `editor_validate.py` | 进包（带条件） | 编辑器数据校验器（能力表"校验"项）；但其依赖 `editor_db_tests/editor_change_checks/editor_dep_checks` 内嵌游戏资源镜像规则（见 C 表条件项），需先做数据边界切割或降级运行 |
| `editor_diff.py` | 进包 | 两份编辑器 XML 的语义 diff，纯用户文件工具，无逆向耦合 |
| `editor_gen.py` | 进包 | 紧凑 JSON spec → 编辑器 XML 生成/修补（"代码化生成"核心）；依赖 `editor_data_common`。**b45 核对：`--out` 的 help 文案仍写旧路径（第 344 行），须改** |
| `modding_merge_semantics.py` | 进包 | 多档案叠加候选比较/冲突矩阵（MULTI_FILE_SEMANTICS.md 的配套工具）；无 exe 依赖 |
| `editor_id_provider.py` | 进包（候选） | duni/rdui 发号器（写入链组成部分）；**b45 核对：有 `numpy` 硬依赖（原清单"纯算法"不准确），并导入 `modding_db_names`/`modding_read_dbdat`/`modding_varlen_rows`**；与第二批写入链一起发布 |
| `fmedit.py` | 进包（候选） | 统一 CLI 总装，用户体验入口；**b45 核对：传递闭包最大，直接导入 11 个本地模块**，需改造成包内相对导入。**该文件第 24 行注释仍写旧路径，进包前须清除** |

## B. 条件进包（需改造或等数据边界决定）

| 脚本 | 决定 | 理由 |
|---|---|---|
| `modding_editor_schema.py` | 条件进包 | schema 提取器本身是合法工具（用户可从自有文件再生成 schema）；是否进包取决于"提取出的 schema 数据是否随包分发"这一未决问题——建议"进工具、不进数据" |
| `modding_editor_presets.py` | 条件进包 | comps.dbc 容器解出器，纯格式工具；需把输出目录参数化并从用户游戏目录读 |
| `modding_decode_presets.py` | 条件进包 | 预设 v4 字段流解码器（PRESET_SEMANTICS.md 的实现）；当前从研究产物目录读已解出成员，需重构为从用户目录取 comps.dbc |
| `editor_preset_to_spec.py` | 条件进包 | 预设语义→生成 spec 的转换层；依赖 presets_semantics 研究产物 JSON，进包需改为用户可再生成 |
| `editor_property_map.py` | 条件进包 | property 码→schema 字段映射构建器；依赖 schema master.json（游戏派生数据），随 schema 决定 |
| `modding_editor_schema_doc.py` | 条件进包 | schema 浏览文档生成器；同上，随 schema 数据决定 |
| `editor_db_tests.py` | 条件进包 | 编辑器数据库测试 schema 的静态镜像——内容源自游戏资源 XML（派生数据），需评估按"工具重建"还是"不随包" |
| `editor_change_checks.py` | 条件进包 | db_changes 信封审计（校验器 v3 核心）；含格式行为知识，需确认规则表来源可由用户文件重建 |
| `editor_dep_checks.py` | 条件进包 | 校验器 v4 规则层（含 exe 镜像的隐藏测试规则）——exe 派生规则表是灰色地带，进包前必须先剥离或证明可从用户自有文件重建 |

## C. 不进包

### exe/PE 逆向工具链（硬边界：策略③同类，永不进开源包）

| 脚本 | 理由（一行） |
|---|---|
| `ida_focus.py` | 商业 IDA 驱动脚本，构建逆向数据库；逆向工具链不进包 |
| `ida_decompile_functions.py` | IDA 反编译导出器；同上 |
| `ida_decompile_vtables.py` | IDA 虚表反编译；同上 |
| `ida_editor_afe_scan.py` | editor.exe 的 afe. 例程扫描；同上 |
| `ida_editor_enum.py` | editor.exe 枚举表提取（exe 派生数据来源之一）；同上 |
| `ida_editor_rules.py` | editor.exe 隐藏规则提取；同上 |
| `ida_load_editor_reloc.py` | editor.exe 重定位静态加载器；同上 |
| `ida_vtable_inspect.py` | editor.exe 虚表检查；同上 |
| `focus_disasm.py` | capstone 定点反汇编器（VA 级证据生产）；逆向工具链 |
| `pcrel_refs.py` | PE 相对引用扫描（RIP-relative 证据）；逆向工具链 |
| `static_scan.py` | 通用 PE 分诊（字符串/节区/导入扫描）；逆向工具链 |
| `scan_afe_code_refs.py` | afe./fmf. 字面量的代码交叉引用扫描；逆向工具链 |
| `scan_editor_vtables.py` | editor.exe 虚表扫描（含未加载数据段）；逆向工具链 |
| `editor_rule_scan.py` | editor.exe 隐藏校验规则扫描器（校验器 v4 证据收集）；逆向工具链 |
| `exe_enum_probe.py` | editor.exe 枚举 blob 引用探针；逆向工具链 |
| `probe_editor_payload_cipher.py` | AES 模式试探（一次性密码学探针，研究已完成）；历史探针 |
| `build_enum_extras.py` | 从 exe 提取物构建枚举补充表（exe 派生数据加工）；不进 |
| `merge_enum_extras.py` | 把 exe 恢复的枚举表合并进 schema（同上）；不进 |

### 存档能力（硬边界：策略③"存档写入能力不进开源包"）

| 脚本 | 理由（一行） |
|---|---|
| `modding_read_save.py` | 存档 fmf. 读取/解包——存档能力整体不进开源包（用户数据风险最高） |

### 待用户确认

| 脚本 | 理由（一行） |
|---|---|
| `batch_corner_stands.py` | 批量看台生成器原型：功能合法（写工作区、合成数据）但绑定具体批量用例与配置，作为"批量产品层"代表是否随阶段③发布留待用户确认 |

### 一次性研究/盘点工具（无开源价值，保留在工作区）

| 脚本 | 理由（一行） |
|---|---|
| `analyze_editor_dbc.py` | DBC 框架探针（研究期一次性分析，结论已固化进文档） |
| `modding_extract_editor.py` | 编辑器资源包解出器（一次性提取，输出为游戏派生文件） |
| `modding_extract_xml_packs.py` | 大包文本资源抽取（同上） |
| `modding_inventory.py` | mod 面盘点报告生成（一次性） |
| `modding_probe_fmf.py` | Zstd 帧级探针（一次性，指向已废弃的 resources_probe 区） |
| `modding_decode_jsb.py` | 二进制-JSON 值解码研究（结论已固化，输入为研究产物） |
| `modding_read_summary.py` | summary.dat 结构读取器（格式未全解，只读研究件；可随 DBDAT 文档后续评估） |
| `modding_varlen_rows.py` | 变长表实验（table_extra/people_db 候选锚点，只读研究件，结论未固化） |
| `modding_translation_index.py` | translation_id 索引构建（一次性，依赖本地语言资源） |
| `modding_rule_templates.py` | 官方 basic comps 规则模板库构建（输出为游戏派生模板数据） |
| `modding_preset_fieldmap.py` | 预设字段语义增量映射（消费 presets_semantics 研究产物，一次性） |
| `editor_data_analysis.py` | 编辑器数据/schema 覆盖率对比（一次性分析） |
| `editor_v4_regression.py` | 校验器 v4 回归跑批（研究回归，非用户工具） |
| `render_editor_data_report.py` | 研究报告渲染器（工作区专用） |
| `modding_editor_fmf.py` | 兼容入口（对 `modding_editor_fmf_crypto` 的薄封装），包内无存在必要 |
| `pi_compact_sessions.py` | 会话日志压缩整理，与项目本体无关 |

## 统计（b45 核对后重算）

- 进包：16（第一批 9 + 第二批 7，其中 2 个候选）
- 条件进包：9（多数卡在"游戏派生数据是否随包"这一未决问题上）
- 不进包（明确判定）：36（exe/PE 逆向 18、存档写入 1、待确认 1、一次性研究 16）
- **b45 补入：45 个此前无分类的脚本**（exe/PE 逆向工具链 14 + 工作区研究/基建 31，见 §D）
- 覆盖 `scripts/` 全部 **106** 个脚本（原清单只覆盖 61 个；`__pycache__` 除外；**遗漏 0**）
- 机器核对：`py -V:3.12 -I scripts/opensource_inventory_audit.py`
  当前结果：`help failures = 0`（21 个进包/候选脚本 `--help` 全部 exit 0）、
  `retired-root path = 4`、`absolute drive path = 24`、`import cascade gaps = 0`。

> 口径说明：审计器现在会先剔除 markdown 表格行再做路径扫描。否则一个仅把
> “旧路径 `D:\tmp\fm24` 待修”写进表格的渲染器，会被自己误判为含旧路径。
> 该修正后 `retired-root` 从 5 降回 4（剩下 4 个均逐行核实为**真实代码缺陷**）。

## D. b45 核对补入的 45 个脚本（原清单遗漏）

原清单覆盖 61 个，`scripts/` 实际 106 个；下列脚本此前没有分类，本轮逐一补上。
分组依据是脚本**实际导入的模块**（`idapro`/`ida_*` = IDA 工具链，`capstone`/`pefile` = PE 工具链），不是名字前缀。
复现：`py -V:3.12 -I scripts/opensource_inventory_audit.py` → `scripts/opensource_unlisted_section.py`。

> 本节起初是 44 个；后续两个轮次又新增了 `lsop_corpus_census` / `lsop_xml_crosscheck` /
> `opensource_inventory_audit` / `opensource_unlisted_section` 四个脚本，其中前三个已同时
> 归入 §D.2，最后一个本轮补入，故合计 45 个。

### D.1 exe/PE 逆向工具链（不进包，硬边界）—— 14 个

| 脚本 | 归类理由 |
|---|---|
| `b38_ida_rebuild.py` | b38 轮次的 PE/exe 静态基建（使命已完成，结论已固化） |
| `b38_idb_census.py` | b38 轮次的 PE/exe 静态基建（使命已完成，结论已固化） |
| `ida_decompile_targets.py` | IDA 驱动脚本（逆向工具链硬边界） |
| `ida_load_chain.py` | IDA 驱动脚本（逆向工具链硬边界） |
| `ida_lsop_trace.py` | IDA 驱动脚本（逆向工具链硬边界） |
| `ida_people_decompile.py` | IDA 驱动脚本（逆向工具链硬边界） |
| `ida_save_chain.py` | IDA 驱动脚本（逆向工具链硬边界） |
| `ida_save_probe.py` | IDA 驱动脚本（逆向工具链硬边界） |
| `b38_crrp_probe.py` | b38 轮次的 PE/exe 静态基建（使命已完成，结论已固化） |
| `b38_exe_map.py` | b38 轮次的 PE/exe 静态基建（使命已完成，结论已固化） |
| `b38_pe_common.py` | b38 轮次的 PE/exe 静态基建（使命已完成，结论已固化） |
| `editor_pe_disasm.py` | capstone/pefile 反汇编工具链（逆向工具链硬边界） |
| `pe_call_graph.py` | capstone/pefile 反汇编工具链（逆向工具链硬边界） |
| `pe_xref_scan.py` | capstone/pefile 反汇编工具链（逆向工具链硬边界） |

### D.2 其余工作区研究 / 基建件 —— 30 个

| 脚本 | 归类理由 |
|---|---|
| `analyze_extra_tables.py` | table_extra 布局裁决（研究期一次性分析） |
| `b38_exe_baseline.py` | b38 轮次的 PE/exe 静态基建（使命已完成，结论已固化） |
| `check_thirdparty_absence.py` | 开源包第三方污染检查（进包前合规工具，**可随包**） |
| `cmt_replay_probe.py` | 存档/成员结构探针（只读研究件，结论已固化进 save_decode 文档） |
| `editor_b39_dump.py` | b39 轮次的反汇编批量转储器 |
| `editor_lsop_census.py` | lsop 语料普查 / 形状回归（研究回归，非用户工具） |
| `editor_lsop_regression.py` | lsop 语料普查 / 形状回归（研究回归，非用户工具） |
| `editor_preflight.py` | 产档前静态预检器（**b44 独占维护**；本轮只记录，不改动） |
| `editor_resource_roots.py` | `special folders.xml` 资源根普查（工作区专用研究件） |
| `editor_root_archive_map.py` | `special folders.xml` 资源根普查（工作区专用研究件） |
| `extra_tables_verdict.py` | table_extra 布局裁决（研究期一次性分析） |
| `game_info_census.py` | 存档/成员结构探针（只读研究件，结论已固化进 save_decode 文档） |
| `lang_layer_probe.py` | 工作区研究 / 基建件 |
| `lang_update_layer.py` | 语言更新层解码（**`modding_db_names` 的隐性依赖**，原清单漏收） |
| `lsop_corpus_census.py` | b45 本轮新增：lsop 语料普查（研究件） |
| `lsop_xml_crosscheck.py` | b45 本轮新增：二进制↔XML 直方图 L2 对照（研究件） |
| `member_prefix_census.py` | 存档/成员结构探针（只读研究件，结论已固化进 save_decode 文档） |
| `merge_audit.py` | 多档叠加候选器与对抗审计（研究件，见 MULTI_FILE_* 文档） |
| `merge_state.py` | 多档叠加候选器与对抗审计（研究件，见 MULTI_FILE_* 文档） |
| `modding_census_containers.py` | 容器普查与官方回环自检（工作区回归基建） |
| `modding_census_selftest.py` | 容器普查与官方回环自检（工作区回归基建） |
| `modding_editor_fmf_aom_smoke.py` | AOM 冒烟回环（依赖 PIL；基建自检） |
| `modding_edt.py` | edt/ddt 解析器；格式已解但与编辑器链无耦合，可按需评估 |
| `modding_hist_dt.py` | 历史库 tadc 解码器（只读研究件） |
| `modding_ltf.py` | ltf 语言文本层（**`modding_db_names` 的隐性依赖**，原清单漏收） |
| `modding_people_fields.py` | 人员业务字段解码（**b41 独占维护**；本轮只记录，不改动） |
| `opensource_inventory_audit.py` | b45 本轮新增：本清单的机器核对器（只报告，不改任何脚本） |
| `opensource_unlisted_section.py` | b45 本轮新增：把审计结果渲染成清单 §D（避免手抄出锚）；只报告，不改任何脚本 |
| `run_regression.py` | 工作区回归总装（**b44 独占维护**；本轮只记录，不改动） |
| `save_write.py` | 存档写回原型 —— **存档能力硬边界，确定不进包** |
| `xml2dbc.py` | XML→DBC/FMF 直构器（生成链；与 `editor_gen` 功能重叠，可评估合并） |

### D.3 本轮核对发现的 5 处清单缺陷（均已在本文件正文修正）

| # | 缺陷 | 位置 | 处理 |
|---|---|---|---|
| 1 | `modding_db_names` 漏标 `lang_update_layer` + `modding_ltf` 依赖 | §A 第一批 | 已补 |
| 2 | `modding_club_stadium` 漏标 `modding_varlen_rows` 依赖 | §A 第一批 | 已补 |
| 3 | `editor_id_provider` 标“纯算法”，实有 `numpy` 硬依赖 + 3 个本地模块 | §A 第二批 | 已补 |
| 4 | `fmedit` / `editor_gen` 源码仍写旧路径 `D:\tmp\fm24` | §A 第二批 | 已标注须改 |
| 5 | 统计口径 61 个 vs 实际 105 个 | §统计 | 已重算 |

## E. b45 依赖矩阵（21 个进包/候选脚本，机器生成）

完整矩阵（第三方依赖 + 本地导入 + `reports/` 数据依赖 + `--help` 状态）见
`reports/editor_gen/opensource_inventory_audit.json` 的 `packaging_dependency_matrix`。

第三方依赖汇总：

| 依赖 | 需要的进包脚本 |
|---|---|
| `zstandard` | `modding_read_fmf` / `modding_editor_fmf_crypto` / `modding_editor_fmf_write` / `modding_decode_dbc` / `modding_encode_dbc` / `modding_read_dbdat` / `modding_editor_presets` |
| `cryptography` | `modding_editor_fmf_crypto` / `modding_editor_fmf_write` / `modding_decode_dbc` |
| `PIL`（可选） | `modding_editor_fmf_crypto`（仅 JPEG 成员完整性校验；`Image = None` 时降级） |
| `numpy` | `editor_id_provider`（**原清单未记录**） |
| 无第三方 | `modding_editor_xml` / `editor_data_common` / `editor_diff` / `editor_gen` / `editor_validate` / `modding_merge_semantics` / `fmedit` / `modding_editor_schema` / `modding_decode_presets` / `editor_preset_to_spec` / `editor_property_map` |

关键数据依赖（进包后必须由用户自生成或改为参数）：

- `reports/editor_schema/master.json`（3,009 字段码）—— `editor_validate` / `editor_property_map` / `modding_ltf`
- `reports/editor_presets/presets_semantics/`（1,221 件）—— `modding_decode_presets` / `editor_preset_to_spec` / `modding_editor_presets`
- `reports/editor_fmf/dbc_decoded/` —— `fmedit` / `modding_editor_fmf_write` / `xml2dbc`

## 进包前通用改造清单（记录用，本轮不改代码）

1. 去除全部 `ROOT = Path(r"D:\tmp\fm24")` 类硬编码；输入/输出改为用户参数。
2. 输出目录安全约束（现限制在 reports/ 子树）改为"限制在用户显式给出的目录"。
3. `sys.path` 对 `tools/python`（vendored zstandard）的依赖改为标准 `pip install zstandard`。
4. 模块名统一为包结构（`modding_*` → 工具链模块），`python -I` 用法写入文档。
5. 每个脚本头部加 MIT 许可头与免责指针（README 法律段）。
