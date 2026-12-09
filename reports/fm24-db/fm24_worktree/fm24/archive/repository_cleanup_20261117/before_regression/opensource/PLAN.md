# PLAN.md — 开源资料包筹备报告（"格式文档先行"策略落地）

位置：`D:\tmp\fm24\opensource\`。本报告是维护者内部记录；`opensource/repo/` 是拟发布的仓库内容。

## 1. 产物清单与落点

```text
opensource/
├── PLAN.md                    本报告（策展决策/路线/未决问题）
├── SCRIPTS_INVENTORY.md       scripts/ 全部 61 个脚本的进包/不进包清单（每项一行理由）
├── crosscheck_samples.py      维护者侧样例交叉验证脚本（不进 repo）
└── repo/                      拟发布仓库（阶段①内容）
    ├── README.md              定位/能力表/命名建议/法律与免责/安装要求/发布路线
    ├── LICENSE                MIT + 补充声明
    ├── NOTICE                 第三方依赖（zstandard/cryptography/Pillow）+ 排除项（IDA 工具链等）+ 商标归属
    ├── OPEN_SOURCE_CHECKLIST.md  发布前逐项风险自查清单（含可执行核查命令）
    ├── docs/
    │   ├── AFE_FORMAT.md          afe. 容器（头/信封/目录/写入）
    │   ├── DBC_FORMAT.md          cbd. v6/chcd 记录树、类型编码、编码方法
    │   ├── DBDAT_FORMAT.md        tad. 表族只读格式（table_21/25、Ssds、名称索引、summary.dat）
    │   ├── MULTI_FILE_SEMANTICS.md 多档案叠加：4 条可采用规则 + 诚实未知清单
    │   └── PRESET_SEMANTICS.md    comps.dbc v4 字段流文法与语义
    └── format-samples/
        ├── README.md              样例说明
        ├── generate_samples.py    自包含合成样例生成器（写入器+迷你读取器+自检）
        ├── sample_editor_data.dbc 合成 .dbc（2 条 db_changes / 2 条 file records）
        ├── sample_editor_data.fmf 合成 afe. 容器（1 成员）
        ├── sample_editor_data.records.json  迷你读取器的解码视图
        └── verification.json      自检（9/9）+ 工作区工具链交叉验证（3/3 通过）
```

## 2. 策展决策记录（为什么这样改写）

**总原则**：策展 = 从 `reports/` 复制结构 + 改写，不搬运原文；reports/ 与 scripts/ 一字未动。

1. **脱敏规则执行（严格执行）**：
   - 删除全部 VA 地址与函数名（源报告中的全部 `sub_XXXXXXXX` 实例与 `0x14xxxxxxxx` 形态地址）、IDA 数据库引用、指令级证据段（DBDAT 报告中整节字节级指令证据）、伪代码文件引用（`reports/function_*.c`）。具体被删值清单存维护者侧 `audit_values.txt`。
   - exe 内部调用链叙述一律压缩为一句"通过静态分析确认 <格式结论>"；密钥生成例程、枚举委托、VFS 枚举器等逆向细节只保留对工具行为有用的结论。
   - 删除游戏资产哈希（如 12 个 JPEG 的 SHA-256）、真实实体信息（大庆球场 DBID/坐标、真实球场名称核验清单、真实赛事名称与奖金值）、exe 内嵌字符串（如质量告警串、源码路径串）。
   - 用户数据脱敏：文档中的用户档案一律匿名编号（W1..W9 / 样本 A / 档案 X/Y/Z）；用户 mod 的具体字段值、文件名不进开源包。聚合统计数字（记录数/冲突键数）保留——它们是结构性观察，不指向具体内容。
2. **统一头**：五篇文档顶部三行（适用版本 FM24 24.x / DB 2430；基于本地自有安装文件的静态分析；与 SI/SEGA 无关联 + 商标指示性使用），并统一"未解之处如实标注、推断与结论分开"的行文纪律。
3. **文档裁剪**：
   - AFE：保留头/信封/目录/写入要点/未解清单；删静态证据节与 JPEG 内容指纹；"12/12 样本"级验证结论保留。
   - DBC：保留外壳家族表、chcd 结构、类型表（含 0x04/0x20 opaque 陷阱）、property 编码、编码方法与 12/12 回环结论；样本覆盖表改为匿名汇总（12 份、27–10,309 条变更、2–41 file records）。
   - DBDAT：保留 tad. 头、表族表、table_21/25 布局、Ssds 8 字节槽位与 flags 位表（这是文档化价值最高的逆向结论之一，改为"通过静态分析确认"）、名称索引、历史索引、summary.dat 布局；删全部指令证据、真实地名、DBID 样例。
   - MULTI_FILE：保留规则 A–D、匿名统计表、25/25 抽样验收、"未恢复语义"诚实清单。
   - PRESET：保留容器/成员、字段流文法、值类型表（0x05/0x0C 扩展）、两条全量硬证据（ftye/XSvC）、映射方法论、覆盖率口径、v4 vs v6 差异表；预设匿名化（P1/P2/P3），删真实赛事名、translation id、奖金数值。
4. **样例策略**：样例必须是合成产物——由 `format-samples/generate_samples.py`（自包含、可复现、固定合成 key/IV）生成最小合法对：1 个 `.dbc`（chcd，2 条 db_changes，刻意覆盖前缀索引词/嵌套 record/字符串更新等结构特性）+ 1 个 `afe.` 容器。生成器自带迷你读取器自检（9/9），并通过维护者侧 `crosscheck_samples.py` 用完整强度工作区工具链交叉验证（全量消费、逐字节重编码、逐字节解密还原，3/3）。真实档案的 3 成员结构（.dbc+.jpg+.aom）在样例 README 中说明但不伪造（moa. 未完整解析，不猜）。
5. **脚本清单**：见 `SCRIPTS_INVENTORY.md`——16 进包（第一批 9 + 第二批 7）、9 条件进包（多数卡在"游戏派生数据是否随包"）、36 不进包（exe/PE 逆向 18、存档 1、待用户确认 1、一次性研究 16），覆盖 scripts/ 全部 61 个脚本。要点：
   - `modding_read_fmf / editor_fmf_crypto / editor_fmf_write / decode_dbc / encode_dbc / editor_xml / read_dbdat / db_names / club_stadium` 进第一批（含进包前置改造注记：去硬编码路径、参数化输出目录）。
   - `editor_validate/diff/gen` + 公共库 `editor_data_common` 进第二批；`fmedit.py`、`editor_id_provider.py` 为候选。
   - `modding_read_save.py` 明确不进（策略③存档红线）；`batch_corner_stands.py` 留待用户确认；`ida_*`/`pcrel_refs`/`static_scan`/`editor_rule_scan`/`scan_*`/`focus_disasm`/`exe_enum_probe` 等逆向工具链全部不进。
6. **README/法律**：中性命名三候选（editor-data-toolkit / pregame-data-kit / football-db-interop，按风险排序）；法律段七要素（非官方/自购游戏/不含资产/单机与编辑器互操作/EULA 风险自担/商标归属/下架政策）；能力表按发布阶段标注并写明"存档：明确不做"。

## 3. 建议的分阶段发布路线

```text
阶段① 文档投石问路（本包，当前就绪）
  内容：docs/ 五篇 + format-samples/ 合成样例 + README/LICENSE/NOTICE + 自查清单
  发布前：跑 OPEN_SOURCE_CHECKLIST.md 全项
  观察期：建议 ≥2 周；监控 issue/权利人反馈；期间零代码发布
阶段② 核心代码（宽松许可）
  内容：第一批 9 个脚本（改造后）+ 最小打包（单目录或 pyproject）
  准入：观察期无负面反馈；脚本去硬编码完成；解码器剥离研究耦合；
        schema 数据随包问题有结论（建议"进工具不进数据"，用户从自有文件再生成）
阶段③ 演示样例与批量工具
  内容：editor_gen/validate/diff 链 + 端到端演示（合成数据）+ 可选批量生成器原型
        （batch_corner_stands 是否发布届时由用户确认）
  持续红线：存档能力、exe 逆向工具、游戏目录写入永不进包
```

每阶段发布物都重新过一遍 `OPEN_SOURCE_CHECKLIST.md`（8 大项 24 小项）。

## 4. 未决问题清单（需用户/权利人反馈后决策）

| # | 问题 | 现状与建议 |
|---|---|---|
| 1 | **afe. 解密代码是否首批发**：解密器（`modding_editor_fmf_crypto`）本质是"读取用户自己文件内的明文 key/IV"，不含任何全局密钥/绕过技术；但它是格式文档的敏感邻居 | 倾向：随阶段②与文档同发（文档已完整披露算法，代码不增加新信息量）；若观察期有反馈风险，可只发写入器+文档、读取器后置。待用户拍板 |
| 2 | **schema/枚举等游戏派生数据是否随包**：master.json（3009 字段/304 枚举）、property_map、规则模板、editor_db_tests 资源镜像均为游戏文件派生 | 建议"进工具、不进数据"（提取器进包、数据由用户从自有文件再生成）；待确认 |
| 3 | **项目名定名**：三候选中定哪个（editor-data-toolkit 为默认建议） | 待用户确认 |
| 4 | **批量产品层是否进阶段③**：`batch_corner_stands.py` 及其配置 | 功能合法但绑定具体用例；待用户确认 |
| 5 | **游戏/官方编辑器加载验证**：所有产物（含合成样例、回环件）从未被游戏加载实测 | 需用户在自有安装上按实测清单执行；文档已按"结构级验证"口径措辞 |
| 6 | **多档案真实加载顺序**：候选模型 25/25 但未证 | 文档已按"未知"披露；不阻塞发布 |
| 7 | **英文翻译**：README/法律段发布前需等义英文版（免责条款以哪一语为准） | 阶段①发布前完成 |
| 8 | **`moa.`（aom 成员）格式**：未完整解析 | 保持"不猜"原则；样例不含 aom 成员 |
| 9 | **modding_read_summary / varlen_rows 等半成品格式件**：是否随 DBDAT 文档后续补充 | 不阻塞；等格式固化 |
| 10 | **仓库托管平台与仓库名**：GitHub 公开 vs 先私下镜像 | 待用户确认；发布名确定后同步处理 CHECKLIST 4.3 |

## 5. 本轮验证结果摘要

- 合成样例生成：自检 9/9 通过（payload 全量消费、reader/writer 逐字节对称、Zstd/AES 回环、容器不变量）。
- 工作区工具链交叉验证：3/3 通过（`modding_decode_dbc` 全量消费、`modding_encode_dbc` 逐字节重建、`modding_editor_fmf_crypto` 逐字节解密还原成员）。样例为可复现生成（固定合成 key/IV/时间字段，重跑哈希不变）。
- 脚本清单覆盖核对：61/61（程序化核对 inventory 表与 scripts/ 目录一一对应）。
- **脱敏终审（模式扫描 + 人工复核）**：对 `opensource/` 全部产物做程序化扫描——
  - VA/函数名模式（`sub_XXXXXXXX`、`0x14xxxxxxxx`）：0 命中；
  - 已知真实值/资产哈希/用户档案名/真实实体（对照维护者侧 `audit_values.txt`）：repo/ 内 0 命中；
  - 工作区路径与逆向产物引用（`function_*.c`、`.i64`）：repo/ 内 0 命中；
  - 唯一保留的 "IDA/.i64" 字样位于 `OPEN_SOURCE_CHECKLIST.md` 第 3 节**排除项核查命令**（"确认仓库中没有这些文件"的否定性检查），与文档声明的措辞边界一致，予保留；
  - 结论：repo/ 可进入阶段①发布审查。
