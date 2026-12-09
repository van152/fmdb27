# FM27 `.tac` / `.stra` 二进制结构深度静态分析（T02B）

> 严格离线：仅用 Python 读取只读 `simatch.fmf`，没有联网、运行游戏或写入安装目录。
> 重要范围声明：本次闭合了完整字节覆盖与无损编码，不把未知二进制数值臆断成位置、角色、职责或指令。

## 1. 来源与验证

- 输入：`<steam-lib>\steamapps\common\Football Manager 27\shared\data\simatch.fmf`；外层 FMF 由 `lib/afe_codec.py` 解析。FMF SHA-256：`6fc7b8a856b08d485d90a4287340a02324e39921415d38d3a1c38d80ae05c745`。
- `simatch/tactics/`：90 个 `.tac`（90/90 往返 `diff=0`）+ 11 个 `.stra`（11/11 往返 `diff=0`）+ `styles.xml`。
- TAC 大小范围 1849–3691 字节；本轮 TAC/STRA 总字节数 236309。
- 可执行验证：`py -V:3.12 -B scripts/t02b_tac_verify.py --selftest`。脚本逐一检查来源签名、AST 全字节覆盖、回编码逐字节相同和样本数量。

## 2. 已闭合的容器/记录边界

### `.tac`

- 固定签名为 `03 01 63 61 74 2e`（`\x03\x01cat.`）。偏移 `0x06..0x08` 为三字节前导，之后在偏移 `0x09` 出现 `44 00`（`D\x00`）记录标记。
- 对全部 90 份资产，按每个 `D\x00` 划分记录，并以 u8 原子保存标记间所有字节；记录数分布 `{23: 45, 24: 36, 27: 9}`。每份 AST 的前导、记录标记和负载字节首尾连续覆盖文件，无未收录间隙。
- 开头不是 zlib/Zstandard 外层帧；不同于 `cbd.` 线格式，未发现可验证的 `.tac` 显式 `cbd` 版本字段。这里只能确认已观察到的签名和记录边界，不将字节 6..8 命名为版本。

### `.stra`

- 固定签名为 `03 01 72 74 73 2e`（`\x03\x01rts.`）。11/11 文件均可闭合为：签名 + 逐字节前导 + `FF` + little-endian u32 ASCII 字节长度 + ASCII 标签 + 4 字节尾码。
- 标签为 `LATEST_<style-folder>`（10 个普通风格）或 `clean_slate`；长度字段与 ASCII 字节数一致，尾部 4 字节作为原样尾码保存，不推断其枚举语义。
- AST 不含未解码大块 `raw_bytes`；TAC 负载逐 u8 显式保存，STRA 前导逐 u8 保存，编码器可无损重建。

## 3. 双阵型差分：证据与边界

- 90 个官方 `.tac` 路径名均可提取 IP/OOP 阵型标签，且每个风格有 1..9 共 9 份。矩阵保存每份的路径、两套文件名标签、D\x00 记录偏移/长度、同风格同 IP 文件的参考样本、变化记录序号和逐字节差异区间。
- 文件名明确给出阵型名称，但不能据此证明二进制里的 11 个球员槽、角色/职责 ID 与哪段记录对应。变长及变化记录不能在缺少字段字典/类型长度证据下强行命名。
- `gegenpress`（同一文件名 IP 标签组）：1: OOP=4-3-3 DM Wide, records=23, changed_records_vs_ref=0, byte_hunks=0; 2: OOP=4-4-2 2DM, records=23, changed_records_vs_ref=8, byte_hunks=19; 3: OOP=4-1-4-1 DM, records=23, changed_records_vs_ref=5, byte_hunks=12。差异仅为文件级/记录序号级字节事实，不等于 OOP 位置/角色语义解码。
- `control_possession`（同一文件名 IP 标签组）：1: OOP=4-3-3 DM Wide, records=23, changed_records_vs_ref=0, byte_hunks=0; 2: OOP=4-4-2 2DM, records=23, changed_records_vs_ref=8, byte_hunks=23; 3: OOP=4-1-4-1 DM, records=23, changed_records_vs_ref=6, byte_hunks=17。差异仅为文件级/记录序号级字节事实，不等于 OOP 位置/角色语义解码。
- `tiki-taka`（同一文件名 IP 标签组）：1: OOP=4-3-3 DM Wide, records=24, changed_records_vs_ref=0, byte_hunks=0; 2: OOP=4-4-2 2DM, records=24, changed_records_vs_ref=8, byte_hunks=21; 3: OOP=4-1-4-1 DM, records=24, changed_records_vs_ref=6, byte_hunks=14。差异仅为文件级/记录序号级字节事实，不等于 OOP 位置/角色语义解码。

## 4. `styles.xml` 交叉验证

- 按 `folder` 将每个 `.tac` 风格路径与 `styles.xml` 风格记录关联。以下 preferred-role ID / TPRF 名称直接取自 XML 注释与整数值；它们是风格资源中的声明，不是已在 TAC 字节流内定位的角色 ID。

| 风格目录 | XML style id | tactical_style_id | XML preferred-role IDs（符号名=数字） |
|---|---:|---|---|
| control_possession | 0 | CONTROL_POSSESSION | ADVANCED_PLAYMAKER=17, DEEP_LYING_FORWARD=10, BALL_PLAYING_DEFENDER=24, SWEEPER_KEEPER=12 |
| gegenpress | 1 | GEGENPRESS | PRESSING_FORWARD=31, INSIDE_FORWARD=27, SHADOW_STRIKER=41, BOX_TO_BOX_MIDFIELDER=16, SWEEPER_KEEPER=12 |
| tiki-taka | 2 | TIKI_TAKA | BALL_PLAYING_DEFENDER=24, DEEP_LYING_FORWARD=10, FALSE_NUMBER_NINE=40, ADVANCED_PLAYMAKER=17, SWEEPER_KEEPER=12 |
| vertical_tiki-taka | 3 | VERTICAL_TIKI_TAKA | REGISTA=39, MEZZALA=47, WING_BACK=3, INSIDE_FORWARD=27, DEEP_LYING_PLAYMAKER=15 |
| wing_play | 4 | WING_PLAY | WINGER=7, WING_BACK=3 |
| route_one | 5 | ROUTE_ONE | TARGET_MAN=18, NO_NONSENSE_CENTRE_BACK=29 |
| fluid_counter-attack | 6 | FLUID_COUNTER_ATTACK | BOX_TO_BOX_MIDFIELDER=16, WING_BACK=3, SWEEPER_KEEPER=12 |
| direct_counter-attack | 7 | DIRECT_COUNTER_ATTACK | PRESSING_FORWARD=31 |
| catenaccio | 8 | CATENACCIO | LIBERO=14 |
| park_the_bus | 9 | PARK_THE_BUS | PRESSING_FORWARD=31, DEFENSIVE_WINGER=30 |
| clean_slate | 10 | — | 无 |

- 因而无法声称已精确定位 Mentality、球队有球/转换/无球指令、定位球 ID 或 IP/OOP 11 人位置/角色/职责数组。也没有从出现某个小整数就映射 XML role ID；这是避免误报的必要限制。

## 5. 产物与重复验证

- `lib/tac_codec.py`：`decode_tac` / `encode_tac`，并提供 `decode_stra` / `encode_stra` 别名 API；识别两种签名，拒绝未知格式。
- `tracks/t02_physics_tactics_xg/tac_deep/tac_binary_schema.json`：文件级完整 byte-accounted AST、格式边界和 XML 风格表。
- `tracks/t02_physics_tactics_xg/tac_deep/ip_oop_diff_matrix.json`：90 行 IP/OOP 文件名标签与记录/字节差异矩阵。
- `scripts/t02b_tac_verify.py`：支持 `--build`、`--selftest`；不会改动既有 T02 输出。

## 6. 尚未破解项

当前交付达到 90/90 + 11/11 的无损往返，但不等价于语义完全逆向。下一步若需确认球员位置/角色职责、Mentality、Team Instructions 与定位球字段，需要独立枚举/字段字典，或受控单变量官方样本及可验证的格式语义来源。此报告与 JSON 明确标为未解，不虚构字段含义。
