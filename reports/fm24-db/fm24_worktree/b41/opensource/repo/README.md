# editor-data-toolkit（工作名）

针对《Football Manager 2024》**赛前编辑器数据（pre-game editor data）的代码化读写工具链**：把"用官方编辑器界面点出来的改动"变成可审查、可 diff、可批量生成、可校验的代码与数据文件。

> 当前仓库处于**第一阶段（格式文档先行）**：本仓库先发布格式文档与合成样例，代码随后分阶段进入（见下文"发布路线"）。

- 状态：格式研究完成度见 [docs/](docs/)；样例见 [format-samples/](format-samples/)
- 许可：MIT（见 [LICENSE](LICENSE)）；第三方组件见 [NOTICE](NOTICE)
- 平台：Python 3.12，Windows（游戏安装所在平台）；其他平台仅限做纯格式研究

---

## 1. 项目定位

官方赛前编辑器把一次编辑保存为一个 `.fmf` 档案（内嵌一个 `.dbc` 数据库变更载荷）。这个工具链的目标是：

1. **读**：把 `.fmf`/`.dbc`/编辑器 XML 解码成结构化 JSON，供审查与 diff；
2. **写**：把结构化 JSON/规范（spec）编码回合法的 `.dbc`/`.fmf`，供游戏在下一局新档读取；
3. **校验**：在写之前按编辑器 schema 与已知规则拦截非法修改；
4. **批量**：以代码方式生成大量同类修改（如为上百座球场批量添加看台数据），这是界面操作无法规模化完成的部分。

## 2. 能力表（按目标发布阶段标注）

| 能力 | 状态 | 说明 | 文档 |
|---|---|---|---|
| 编辑器数据 `.fmf`（`afe.` 容器）读取/解密 | 已验证 | 每成员 40 字节信封内含 key/IV，AES-128-CTR；12/12 本地样本全成员解密 | [docs/AFE_FORMAT.md](docs/AFE_FORMAT.md) |
| 编辑器数据 `.fmf` 写入（含随机 key/IV） | 已验证（结构级回环） | 3/3 成员逐字节回环；**未经游戏/官方编辑器加载验证** | [docs/AFE_FORMAT.md](docs/AFE_FORMAT.md) |
| `.dbc`（`cbd.` v6 mode0 / `chcd`）解码 → 有序记录树 JSON | 已验证 | 12/12 样本完整消费至 EOF | [docs/DBC_FORMAT.md](docs/DBC_FORMAT.md) |
| `.dbc` 编码（JSON → 容器） | 已验证 | 12/12 payload 逐字节一致；12/12 整文件 SHA-256 回环 | [docs/DBC_FORMAT.md](docs/DBC_FORMAT.md) |
| 编辑器数据 XML（编辑器另存格式）全字段解析/生成/diff/校验 | 已验证 | 与 3009 个字段码的 schema 对齐；`db_changes` 信封审计 | （随代码发布） |
| 多档案叠加语义（候选顺序 + 冲突矩阵） | 部分验证 | 单例键 LWW 候选模型 25/25 抽样一致；游戏真实顺序未确认 | [docs/MULTI_FILE_SEMANTICS.md](docs/MULTI_FILE_SEMANTICS.md) |
| 游戏数据库 `.dat`（`tad.` 表族）只读查询 | 部分验证 | `table_21`（stadium）/`table_25`（competition）固定行解码、DBID 查找、名称索引 | [docs/DBDAT_FORMAT.md](docs/DBDAT_FORMAT.md) |
| 官方预设 `comps.dbc`（v4 字段流）解码 | 已验证 | 1,178/1,178 成员字节耗尽；约 54–62% 字段可解释 | [docs/PRESET_SEMANTICS.md](docs/PRESET_SEMANTICS.md) |
| 合成样例（无游戏数据） | 本仓库已含 | `format-samples/generate_samples.py` 生成最小合法 `.dbc` + `.fmf` | [format-samples/README.md](format-samples/README.md) |
| 存档（save game）读写 | **明确不做** | 见下文法律与免责声明 | — |

## 3. 项目命名建议（避开工商标记）

项目名避开 "Football Manager"、"FM"（SEGA/SI 商标）以及任何游戏内资产名。按风险从低到高排序的候选：

| # | 名称 | 说明 |
|---|---|---|
| 1 | **editor-data-toolkit** | 最直白、完全中性；描述"编辑器数据工具箱"，不含任何游戏词汇（本文档以此作为工作名） |
| 2 | **pregame-data-kit** | 中性；"赛前数据套件"，保留领域含义而不指向具体游戏品牌 |
| 3 | **football-db-interop** | "football" 为通用词汇，风险低但不为零（会与足球类游戏检索混叠）；保留作备选 |

> 说明：README/文档正文中的 "Football Manager 2024" / "FM24" 仅用于**兼容性指示**（nominative fair use），不作为项目名或品牌使用；商标归属声明见下文与 [NOTICE](NOTICE)。

## 4. 安装要求

```text
Python 3.12+
pip install zstandard cryptography   # 容器压缩与 AES-128-CTR
pip install Pillow                   # 可选：样例图像成员的完整性自检
```

- **用户需自备合法购买的游戏安装目录**：本仓库不附带、也不代取任何游戏文件；读取器以只读方式打开用户自己的游戏目录与用户自己的编辑器数据。
- 不需要游戏运行中：所有工具均为静态文件处理；本仓库**不提供、也不应被用于**在游戏运行时注入或修改进程。
- 平台：Windows（路径与游戏目录布局）；在非 Windows 平台仅格式研究部分可用。

## 5. 法律与免责声明（重要）

> 以中文为准；发布前将补充等义英文版本。

1. **非官方**：本项目与 Sports Interactive Limited、SEGA Corporation 及其关联方**无任何关联**，未获其认可、赞助或授权。
2. **需要自购游戏**：本项目不附带任何游戏内容；使用本项目读取/写入的功能均以用户**合法拥有**的游戏安装副本为前提。
3. **不含游戏资产**：本仓库不包含任何游戏数据文件、图像、数据库内容、解密产物、可执行代码片段或其哈希指纹；全部格式知识来自对本地自有安装文件的静态分析；仓库内的样例全部为脚本**合成**产物。
4. **用途边界**：本项目仅供**单机游戏内容编辑与编辑器数据互操作**（个人存档自定义、编辑器数据制作与交流）。不得用于在线/联机环境（线上验证、网络对战、官方在线服务），不得用于破坏游戏完整性校验、绕过 DRM、或任何违反游戏最终用户许可协议（EULA）的用途。
5. **风险自担**：修改游戏数据可能导致存档损坏、成就失效或违反 EULA；使用本项目产生的任何后果由使用者自行承担。项目按 "AS IS" 提供（见 [LICENSE](LICENSE)），作者与贡献者不对数据损坏、账号处罚或其他损失负责。
6. **商标**："Football Manager"、"FM" 及相关标志是 SEGA Corporation 和/或 Sports Interactive Limited 的商标；本项目对其引用仅为描述兼容性。
7. **下架政策**：若权利人提出合理请求，维护者将配合移除争议内容。

## 6. 发布路线（三阶段）

| 阶段 | 内容 | 风险控制 |
|---|---|---|
| ① 格式文档（本阶段） | `docs/` 五篇格式文档 + 合成样例 | 无代码、无游戏资产；投石问路，观察权利人反应 |
| ② 核心代码 | 容器/DBC 读写器、XML 工具、校验器、名称查询 | 宽松许可（MIT）+ 免责声明 + 中性命名；不包含 exe 逆向工具与存档写入能力 |
| ③ 演示样例与批量工具 | 端到端示例（合成数据）、批量生成器原型 | 仅处理用户自有文件；不进开源包：存档写入、游戏目录写入、exe 静态分析工具 |

各阶段准入条件与脚本取舍清单（含每项理由）在维护者内部的发布计划中维护；本仓库当前只含阶段①产物。

## 7. 目录结构

```text
repo/
├── README.md                  本文件
├── LICENSE                    MIT
├── NOTICE                     第三方依赖与排除项说明
├── docs/
│   ├── AFE_FORMAT.md          .fmf（afe.）容器：文件头/信封/目录/写入
│   ├── DBC_FORMAT.md          .dbc（cbd. v6/chcd）外壳与记录树、类型编码、编码方法
│   ├── DBDAT_FORMAT.md        游戏数据库 .dat（tad. 表族）只读格式
│   ├── MULTI_FILE_SEMANTICS.md 多档案叠加：已确认规则与诚实未知清单
│   └── PRESET_SEMANTICS.md    官方预设 comps.dbc（v4 字段流）文法与语义
└── format-samples/
    ├── README.md              样例说明与生成方法
    ├── generate_samples.py    自包含合成样例生成器（可重跑、可自检）
    ├── sample_editor_data.dbc 合成 .dbc 样例
    ├── sample_editor_data.fmf 合成 afe. 容器样例
    └── verification.json      生成与交叉验证记录（哈希/解析结果）
```

## 8. 贡献须知

- 不提交任何游戏文件、游戏目录路径下的产物、存档、或含真实数据的样例；样例一律用 `format-samples/generate_samples.py` 生成。
- 不提交逆向可执行文件得到的代码、补丁、偏移表；格式结论请写进 `docs/` 并注明验证方法（"通过静态分析确认"即可，无需贴内部细节）。
- 每个格式文档顶部的三行声明（适用范围/来源声明/独立性声明）必须保留。
