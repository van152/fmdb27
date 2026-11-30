# FM27 联赛与编辑器数据：离线工具指南

这套工具不启动游戏或编辑器。22 个官方 `cbd.` v5/v6 档（16,126 条变更）已完成二进制明文和**诊断 XML**字节闭合。但标准编辑器 XML、用户补丁 `.fmf` 和 `02 01 xml.` 方言尚未完整核证。**`.resource.fmf` 是资源容器预览，不是已证实可载入的编辑器补丁；L4=0。**

所有命令在仓库根目录运行。读取游戏、编辑器和 SQLite 均为只读。输出按脚本写入对应输出目录（基础规则工具为 `.work/w4_01_fmf/`，W4-03 为 `.work/w4_03_user_fmf/`）。首次使用基础规则工具前请生成静态目录：

```powershell
py -V:3.12 -B scripts/w4_01_fmf_codec.py --build-catalog
```

## 1. 看官方规则、解包与回存

```powershell
$comps = '<FM27_GAME_DIR>\shared\data\sicomps\comps.dbc'
py -V:3.12 -B scripts/w4_01_fmf_codec.py --inspect $comps
py -V:3.12 -B scripts/w4_01_fmf_codec.py --unpack $comps --out .work/w4_01_fmf/comps
py -V:3.12 -B scripts/w4_01_fmf_codec.py --pack .work/w4_01_fmf/comps --representation xml --out .work/w4_01_fmf/comps_repacked.dbc
```

- `manifest.json` 按索引列出 FMF 的官方成员路径；`0000/` 等目录按这个索引对应成员。保留 `archive.bin`，重打包要用它恢复物理帧顺序、TOC 与元数据。不按档案内的文件名写磁盘。
- `document.xml` 是官方明文，原样保留 BOM、换行及注释。`wire.xml` 和 `wire.json` 是 `cbd.` v4 的诊断表示，可任选其一编辑；默认打包使用 JSON。XML 中以 `hex` / `key_hex` 为准，`id` / `preview` 只是显示。**`<si-cbd-v4>` 不是官方编辑器导入 XML**。不确定的标量语义和 25 字节赛程记录保留原始位模式。
- 未识别负载保存为 `held.bin`；v5 额外输出 `held-inner.bin`。不得改写 held 内容。未覆盖 `02 01 xml.` 等其他签名或 FMF 版本时，不把它们误判成 v4。
- `.work/w4_01_fmf/out/fm27_rules_schema_catalog.json` 区分 XML schema 声明及基础规则模板实际出现的父路径/标签；其中 `db_changes` 是编辑器声明，**不等于**已证实的变更指令负载。

`comps.dbc` 有 **1,340 个成员**：1,272 个规则流、68 个赛程块（16,724 条固定长记录）。成员不是去重后的赛事：例如欧冠成员 `comp_eur_champions_cup_2024_1454.dbc`（赛事值 `1301394`，4 个 stage 项），还有 CAF 冠军联赛（`127299`）、AFC 冠军联赛（`127286`）、解放者杯（`102415`）、英足总杯（`1301426`），并存男/女足、按赛季或分支的版本。逐成员来源路径、尺寸、SHA-256 与可读取的元数据见 `sicomps_dbc_inventory.json`。

### 检查用户数据候选与 CBD v5/v6

```powershell
py -V:3.12 -B scripts/w4_03_user_fmf_xml.py inspect-fmf sample.fmf
py -V:3.12 -B scripts/w4_03_user_fmf_xml.py to-xml sample.dbc --diagnostic --out .work/w4_03_user_fmf/sample.wire.xml
```

检查按签名而非文件后缀分类；可列出 FMF v8 的成员，但不认证其为用户补丁。`--diagnostic` 输出 `<cbd_wire>`，可由 `w4_02_dbc_fmf_codec.py pack` 编回 DBC，**不能导入编辑器**。未加 `--diagnostic` 的 `to-xml` 和 `to-fmf` 返回 `held`，不生成文件。`editor.exe:0x14086E500` 的通用 `float` 导出使用 `%f`，可把两个不同的二进制浮点值输出成相同文本。不能把诊断 XML 的零字节差异等同于标准 XML 无损。

## 2. XML-first：直接编辑官方规则 XML

官方编辑器 XML 是联赛制作的主格式。先使用自己的编辑器导出或复制基础规则 XML，再直接编辑节点；不要先扩展一套 JSON 格式。

```powershell
py -V:3.12 -B scripts/w4_06_xml_validator.py validate .work/my_league.xml
py -V:3.12 -B scripts/w4_06_xml_validator.py explain number_rounds
py -V:3.12 -B scripts/w4_06_xml_validator.py coverage .work/my_league.xml --manifest docs/examples/fmf_required_fields.json
```

校验器使用从官方 `basic comps.fmf` 提取的实例路径目录，检查 `rule_group` / `rule_group_female` 下的字段路径、XML 类型和标量值。完整 XML 信封中 `rule_group` 之外字段目前只列出、不校验；结构通过也不等于原生编辑器验收通过。

`docs/examples/fmf_required_fields.json` 是初始的“基础国家规则”工作流清单。后续每增加一种 FMF 制作场景，应先声明该场景真正需要的字段，再统计结构覆盖率、词典语义候选覆盖率和原生证据覆盖率。

### 可选：JSON 预设编译器

`w4_01_league_builder.py` 仅作为少量基础规则覆盖的可选预设，不是主编辑流程：

```powershell
py -V:3.12 -B scripts/w4_01_league_builder.py validate docs/examples/demo_custom_league.json
py -V:3.12 -B scripts/w4_01_league_builder.py build docs/examples/demo_custom_league.json --out .work/w4_01_fmf/my_league
```

它支持现有赛事的轮次、升降级名额、日期、杯赛轮次/重赛/奖金和转会窗口覆盖；不支持新建球队/赛事、任意指定参赛队或完整 `db_changes`。构建结果仍应先用 XML 校验器检查，再交给官方编辑器做原生验收。

## 3. FM24 体检与候选迁移

```powershell
py -V:3.12 -B scripts/w4_01_fm24_migrator.py audit my_fm24.xml --out .work/w4_01_fmf/fm24_audit
py -V:3.12 -B scripts/w4_01_fm24_migrator.py migrate my_fm24.xml --out .work/w4_01_fmf/fm24_candidate
```

支持明文基础规则 XML，或含一个这类 XML 成员的已识别 FMF v8。不能解码的旧 `.fmf` / `.dbc` 请先用对应版本编辑器导出明文；原补丁不会被覆盖。报告列出已识别 UID 的行号、跨库匹配、56 个移除码 / 2 个类型变化码命中，以及不在 FM27 基础模板对应父路径中的节点。`RENAMED_OR_REUSED` 不区分改名和 ID 重用；缺少同口径名称时报告 `NAME_UNVERIFIED`；不会臆断任何女足 ID 冲突。`Nfrp` / `lpnd`、`nation`→NTC、未知节点和 `db_changes` 需人工核对。

对独立 `cbd.` v5/v6 流，移植器会解码并逐行核对 `prty` 与 412 项 4CC 差异目录，保留原始 `dtty` 和 `duni` 对。它不会猜测二进制 UID 的表、性别或归属；该输入始终只做体检，不生成迁移补丁。

没有阻塞项时才生成迁移候选。唯一自动版本动作是在受支持的基础 XML 根部将字符串 `svvs` 的 `2400` 改为 `2700`；保留 `orvs`、比赛年份和原字段。命令退出码：`0` 成功（包括自测）；`1` 校验失败/体检有阻塞；`2` 参数、I/O 或致命错误。
