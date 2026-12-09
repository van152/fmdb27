# OPEN_SOURCE_CHECKLIST.md — 发布前风险自查清单

每次发布（含阶段①文档发布）前逐项核对。任一项不过，不发布。
"核查方法"一栏给出可直接执行的命令（在仓库根目录运行）；带 [内部] 标记的核查在维护者侧执行、不随包发布。

## 1. 游戏资产与派生数据

- [ ] **1.1 无游戏文件**：仓库中不存在任何游戏原文件、解密产物、资源包、图片、数据库文件（无论改名与否）。
      核查：`git ls-files | grep -Ei '\.(fmf|dat|dbc|exe|dll|jsb|aom|pak|bin|ltf)$'` 应为空。
- [ ] **1.2 无游戏资产哈希指纹**：文档/代码中不含任何游戏内容文件的 SHA-256/MD5/CRC 摘要（结构哈希除外——即对"本仓库自身生成文件"的哈希允许存在，如 verification.json）。
      核查：`git grep -Ei '[a-f0-9]{64}' -- ':!verification.json'` 人工复核命中项均属本仓库产物。
- [ ] **1.3 无游戏派生数据表**：schema 字段表、枚举表、预设内容、名称池、隐藏规则表等**游戏文件派生数据**不随包分发（改为"工具 + 用户自有文件再生成"模式）。
      核查 [内部]：`git ls-files | grep -Ei '(master|schema|enum|preset|property_map|rule).*\.(json|xml|csv)$'` 逐个确认来源是本仓库生成器或用户样例。
- [ ] **1.4 无真实实体标识**：不出现任何真实 DBID/duni/rdui、真实球场/俱乐部/赛事名称、真实坐标、translation id。
      核查 [内部]：用维护者侧"已知真实值抽查清单"（不随包，与用户档案名清单一同存放）逐一 `git grep`，应为空。

## 2. 用户数据

- [ ] **2.1 无用户档案内容**：不含用户编辑器数据的任何片段、字段值、文件名、描述串。
      核查 [内部]：对照维护者侧用户档案名清单逐一 `git grep`；文档中的档案一律以匿名编号（如 W1..W9、样本 A）指代。
- [ ] **2.2 无用户路径**：不含 `Documents/Sports Interactive` 等具体用户目录路径于默认值中（读取器一律参数化）。
      核查：`git grep -Ei 'Documents|SteamLibrary|steamapps' -- '*.py' '*.md'` 命中项仅允许出现在"参数化说明/免责声明"语境。
- [ ] **2.3 样例全部合成**：format-samples/ 内样例仅由 `generate_samples.py` 产生，且其中所有 ID 是脚本内虚构常量。
      核查：删除样例后重跑 `python format-samples/generate_samples.py`，产物哈希与 verification.json 一致（key/IV/时间字段固定，保证可复现）。

## 3. 逆向痕迹（策略①②红线）

- [ ] **3.1 无 VA/函数名**：不出现可执行文件虚拟地址（如 `0x14xxxxxxxx` 形态）、`sub_XXXXXXXX` 函数名、虚表偏移叙述、指令级证据（操作码/寄存器叙述）。
      核查：`git grep -Eni 'sub_[0-9a-f]{8}|0x1[34][0-9a-f]{8}|\bva\b.*0x14'` 应为空；
      补充：`git grep -Eni '(cmp|mov|push|test|call).*(ptr|rsp|rax)'` 应为空。
- [ ] **3.2 无 exe 内部调用链叙述**：格式结论只写"通过静态分析确认"，不描述可执行文件内部结构、调用顺序或伪代码。
      核查：人工过一遍 docs/ 五篇文档的全部"静态分析"句式；grep `ida|IDA|disasm|反编译|反汇编` 仅允许出现在"排除项说明"语境（NOTICE、README 边界段）。
- [ ] **3.3 无逆向工具产物**：无 IDA 数据库、导出伪代码、函数清单 JSON、地址映射表。
      核查：`git ls-files | grep -Ei '(ida|\.i64|decomp|vtable|xref|pcrel)'` 应为空。
- [ ] **3.4 第三方反编译特征零命中（发布前必跑）**：仓库全部文本不含外部反向工程参照物（第三方存档/内存编辑工具）的反编译特征标识——混淆类/文件名、其备份与存档路径与内存寻址类型名、原生内存读写 helper、命名空间/产品词以及任何 `*.cs` 文件引用。具体模式清单以 `scripts/check_thirdparty_absence.py` 的 `PATTERNS` 为唯一事实源（不在本清单展开原文，避免自触发）。
      核查 [内部]：`python -I D:\tmp\fm24\scripts\check_thirdparty_absence.py --root <仓库检出路径> --output <维护者侧>\thirdparty_absence_result.json`，输出 **PASS（hits=0）**、退出码 0 才算过；结果 JSON 留维护者侧（对应本清单 8.3），不随包发布。脚本只读扫描；对人工投放的污染样本验证过能命中（2026-11-15）。

## 4. 商标与命名

- [ ] **4.1 项目名无商标词**：仓库名/包名/标题不含 "Football Manager"、"FM24"、"SI"、"Sports Interactive"、"SEGA" 及游戏内资产名。
      核查：`git grep -Eni 'football[ _-]?manager' -- ':!README.md' ':!NOTICE' ':!docs/*'` 应为空或仅兼容性引用。
- [ ] **4.2 兼容性引用合规**：正文中对游戏名的引用仅用于描述兼容性（nominative fair use），且 README 法律段、NOTICE 均含归属声明。
      核查：`git grep -c 'SEGA' README.md NOTICE` 均 ≥1。
- [ ] **4.3 首选名可用性**：发布名（建议 editor-data-toolkit）在目标托管平台上未被占用、无同名气混淆。核查 [内部]。

## 5. 法律与免责声明在位

- [ ] **5.1 README 法律段完整**：非官方、需自购游戏、不含游戏资产、仅供单机/编辑器互操作、EULA 风险自担、商标归属、下架政策七项俱全。
- [ ] **5.2 LICENSE 为 MIT 且含补充声明**。
- [ ] **5.3 NOTICE 含第三方依赖清单与排除项说明**（zstandard/cryptography/Pillow/IDA 工具链不进包）。
- [ ] **5.4 五篇格式文档统一头在位**：适用版本（FM24 24.x / DB 2430）、"基于对本地自有安装文件的静态分析"、"与 Sports Interactive/SEGA 无关联"三行俱全。
      核查：`git grep -c '适用范围.*2430\|适用.*24\.x' docs/` 每篇 ≥1；`git grep -c '无关联' docs/` 每篇 ≥1。
- [ ] **5.5 能力边界声明**：README 能力表明确"存档读写：明确不做"；format-samples 明确"未经游戏/编辑器加载验证"。

## 6. 依赖与工程

- [ ] **6.1 依赖清单完整**：安装要求列出 Python 3.12、`zstandard`、`cryptography`（`Pillow` 标注为可选校验依赖）；与代码实际 import 一致。
      核查：`git grep -E '^import |^from ' -- '*.py' | grep -Ev '__(future|main)__'` 人工比对第三方项。
- [ ] **6.2 无工作区耦合**：脚本内无硬编码维护者路径（`D:\tmp\fm24`、vendored `tools/python`）。
      核查：`git grep -En 'D:\\\\tmp|tmp\\\\fm24|tools[/\\\\]python' -- '*.py'` 应为空。
- [ ] **6.3 可复现样例**：生成器固定 key/IV/时间字段，重跑输出哈希不变。
      核查：连续两次运行 `generate_samples.py`，比对 `verification.json` 输出哈希一致。
- [ ] **6.4 Python 隔离模式可用**：`python -I format-samples/generate_samples.py` 可运行（不依赖脚本目录注入）。
- [ ] **6.5 发布物干净**：git 历史无大文件/误提交；发布 tag 附件仅含仓库内容。核查 [内部]：`git log --stat`、`.gitignore` 覆盖 `__pycache__`/样例临时物。

## 7. 能力边界（策略③红线）

- [ ] **7.1 无存档能力**：仓库不含任何读取或写入存档的代码/文档说明。
      核查：`git grep -Eni 'save[_ -]?(game|file)?|存档' -- '*.py'` 命中仅允许"明确不做"的否定性表述。
- [ ] **7.2 不写游戏目录**：无任何写入游戏安装目录的代码路径。
      核查 [内部]：进包脚本逐一审查 `open(..., 'wb')`/`write_bytes` 的目标必须来自用户显式参数。
- [ ] **7.3 无运行时干预**：无进程注入、内存修改、hook 等任何运行时技术。
      核查：`git grep -Eni 'ctypes|WriteProcessMemory|CreateRemoteThread|pdb|debugger' -- '*.py'` 应为空。

## 8. 发布动作

- [ ] **8.1 发布说明引用本清单**：release notes 注明"已按 OPEN_SOURCE_CHECKLIST.md 全项核查，日期 <日期>"。
- [ ] **8.2 观察期约定**：阶段①文档发布后预留观察窗口（建议 ≥2 周）再推进阶段②代码，期间监控权利人反馈（README 法律段第 7 条下架政策呼应）。
- [ ] **8.3 记录**：把本次核查的命令输出摘要留存到维护者侧（不随包）。

---

签署：每次发布由一名维护者逐项勾选并在 release notes 中引用。
