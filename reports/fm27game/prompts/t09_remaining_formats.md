# Track T09: 剩余全量未解格式广度扫平（5 个剩余 `.fmf` + `catalog.bin`/`catalog_info.bin` + `.lnc`/`.edt`/`.ddt`/`.dbc`）

## 严格环境与离线规则
- **STRICT RULE: Pure offline local Python (`py -V:3.12 -B`) ONLY. NEVER run curl, wget, pip install, web search, or ANY network request.**
- 只读：`<steam-lib>\steamapps\common\Football Manager 27`（绝不写入、不启动游戏）。
- 所有输出写入 `<fm27game>\tracks\t09_remaining_formats\out\`，可复用库写入 `<fm27game>\lib\`，自检脚本写入 `<fm27game>\scripts\t09_verify.py`。
- 可复用库：`lib/afe_codec.py`, `lib/w2_02_containers.py`, `lib/jsb_codec.py`。

## 具体任务

### 1. 剩余 5 个未拆解 `.fmf` 归档全量剖析与无损回写验证
逐一解包并分析以下 5 个 `.fmf`（验证 `Archive(data).build() == data`）：
- `shared\data\editor.fmf` (200 KB) — 重点！拆解官方编辑器规则/UI/字段定义/格式约束。
- `shared\data\simatchshared.fmf`
- `data\game_simulation\leaderboards.fmf`
- `data\game_simulation\profanity_filter.fmf`
- `data\game_simulation\store.fmf`
输出每个归档的完整文件树、内部格式分类（XML/JSB/TXT/BIN）及关键机制摘要至 `remaining_fmf_catalog.json`。

### 2. Addressables 二进制目录破译（`catalog.bin` + `catalog_info.bin`）
- 解析 `fm_Data\StreamingAssets\aa\catalog.bin` (3.16 MB，Unity Addressables v2 二进制 catalog 格式) 与 `fm_Data\StreamingAssets\AddrData\catalog_info.bin` (5.37 MB)。
- 提取完整逻辑资源地址（key / primary key / internal id / provider / dependency hash）与 813 个 `.bundle` 文件的精确映射关系，统计资源大类（UI、Skin/USS/UXML、Stadium、Kit、Audio、3D Mesh、Animation 等）。
- 输出解析库 `<fm27game>\lib\addressables_catalog.py` 与摘要 `addressables_index_summary.json`。

### 3. `.lnc` (181) / `.edt` (13) / `.ddt` (4) / 安装目录 `.dbc` (39) 全量机制盘点
- 扫描 `shared\data\database\db\2700\` 及其他历史 db 目录下的全部 `.lnc`、`.edt`、`.ddt`、`.dbc` 文件。
- 统计 `.lnc` 指令全集（如 `FAKE_NATIONAL_TEAM`, `CHANGE_PLAYER_NAME`, `CLUB_LONG_NAME_CHANGE`, `COMP_LONG_NAME_CHANGE`, `EXT_NAME_CHANGE` 等）及覆盖的数据库版本（2300/2330/2340/2400/2430/2600/2620/2700）。
- 解析 `.edt` 和 `.ddt` 指令语法，统计 39 个 `.dbc` 的功能分布（含压缩头与主要节区）。
- 输出 `lnc_edt_ddt_dbc_spec.json`。

### 4. 交付物与自检
- `<fm27game>\lib\addressables_catalog.py`
- `<fm27game>\tracks\t09_remaining_formats\out\remaining_fmf_catalog.json`
- `<fm27game>\tracks\t09_remaining_formats\out\addressables_index_summary.json`
- `<fm27game>\tracks\t09_remaining_formats\out\lnc_edt_ddt_dbc_spec.json`
- `<fm27game>\tracks\t09_remaining_formats\out\REPORT.md` & `DONE.md`
- `<fm27game>\scripts\t09_verify.py`（支持 `--selftest`，独立验证 5 个 `.fmf` 无损回写 + `catalog.bin`/`catalog_info.bin` 解析 + `.lnc`/`.edt`/`.ddt`/`.dbc` 统计，退出码 `0`）。完成后自行运行并确认 `RC=0`。
