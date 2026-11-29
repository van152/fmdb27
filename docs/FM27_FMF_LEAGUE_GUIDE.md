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

## 2. 用 JSON 写基础国家规则覆盖

```powershell
py -V:3.12 -B scripts/w4_01_league_builder.py validate docs/examples/demo_custom_league.json
py -V:3.12 -B scripts/w4_01_league_builder.py build docs/examples/demo_custom_league.json --out .work/w4_01_fmf/my_league
```

让 AI 从示例改写 JSON，不要让它发明规则节点。`template` 是 `basic comps.fmf` 内的国家模板，`nation_uid` 与 `comp_uid` 须在只读 SQLite 中匹配。`references` 可提供只需核对、不写入规则的对象，例如 `[{"club_uid": 676}]`。报告给出匹配名称（仓库无唯一名称时为 `null`）。`author`、`description` 写入构建报告。`2700` 是目录版本，不是 `.dat` 二进制版本 4000，也不是规则节点的内部 `version`。

可覆盖现有赛事的 `number_rounds`、`promotion_places`、`relegation_places`、`start_date`/`end_date`；可改现有 `bottom_playoff` 的整数项、现有杯赛轮次的回合/重赛/奖金，或已有显式日期的 `transfer_windows`（用零基 `index` 加 `start_date`/`end_date`，格式 `YYYY-MM-DD`）。不支持新建球队/赛事、任意指定参赛队、变更 DB 对象、洲际/高级规则、外援和全套报名限制。不支持的声明会报错，而不是跳过。

构建物有 `.xml`、`.resource.fmf` 和 `build_report.json`。需要真实用户补丁时传入 `--require-user-fmf`，当前会在写文件前明确阻断。模板 `use_game_rules` 原样保留，内置规则可能优先于候选字段。若要人工验证，请在独立的编辑器工作环境中尝试导入 XML，再用官方「验证规则」并由编辑器保存真正的 `.fmf`。仓库未验证该导入步骤，也不建议将资源 FMF 直接放进游戏的 editor data。

## 3. FM24 体检与候选迁移

```powershell
py -V:3.12 -B scripts/w4_01_fm24_migrator.py audit my_fm24.xml --out .work/w4_01_fmf/fm24_audit
py -V:3.12 -B scripts/w4_01_fm24_migrator.py migrate my_fm24.xml --out .work/w4_01_fmf/fm24_candidate
```

支持明文基础规则 XML，或含一个这类 XML 成员的已识别 FMF v8。不能解码的旧 `.fmf` / `.dbc` 请先用对应版本编辑器导出明文；原补丁不会被覆盖。报告列出已识别 UID 的行号、跨库匹配、56 个移除码 / 2 个类型变化码命中，以及不在 FM27 基础模板对应父路径中的节点。`RENAMED_OR_REUSED` 不区分改名和 ID 重用；缺少同口径名称时报告 `NAME_UNVERIFIED`；不会臆断任何女足 ID 冲突。`Nfrp` / `lpnd`、`nation`→NTC、未知节点和 `db_changes` 需人工核对。

对独立 `cbd.` v5/v6 流，移植器会解码并逐行核对 `prty` 与 412 项 4CC 差异目录，保留原始 `dtty` 和 `duni` 对。它不会猜测二进制 UID 的表、性别或归属；该输入始终只做体检，不生成迁移补丁。

没有阻塞项时才生成迁移候选。唯一自动版本动作是在受支持的基础 XML 根部将字符串 `svvs` 的 `2400` 改为 `2700`；保留 `orvs`、比赛年份和原字段。命令退出码：`0` 成功（包括自测）；`1` 校验失败/体检有阻塞；`2` 参数、I/O 或致命错误。
