# DBC field-code 根因报告：官方 `srev` 的 7-byte 假象

## 结论

裁决为**假设 A：decoder 把上一字段的值少读了 3 bytes**，不是官方的扩展 7-byte field-code。

三个 `9e70ff` / `c80dff` / `b853ff` 都是前一字段 `nwvl`（原始 field code `lvwn`）的 wire type `0x0d` 值的后三个 bytes。官方实例的 `0x0d` 值实际占 4 bytes；旧 decoder 按 1 byte 读取，导致这 3 bytes 被 `field_key()` 并入后一个 `srev` 的代码。`srev` 本身仍是标准 4-byte field-code，对应版本值 3569。

`0x0d` 的**语义仍未解**，因此不将其武断解释为 int32、float 或其他数值；现按 opaque 4 bytes 解码/编码并保留原始 hex。未发现合法扩展 field-code 形状的证据。

## 字节证据

每个目标记录的实际字节都能在 `01 0d` 后取满 4 bytes，再从标准 `srev` 边界继续解析：

| db_changes 记录 | record 起点 | `nwvl` field 起点 | `0x0d` 原值 bytes | 旧 decoder 假 key 起点 | 正确 `srev` 起点 | 完整局部 wire bytes（空格分组） |
|---:|---:|---:|---|---:|---:|---|
| #12764 | `0x227e0e` | `0x227e31` | `f0 9e 70 ff` | `0x227e38` | `0x227e3b` | `6c76776e 01 0d f0 9e 70 ff 73 72 65 76 01 12 f1 0d` |
| #15474 | `0x29e52e` | `0x29e551` | `49 c8 0d ff` | `0x29e558` | `0x29e55b` | `6c76776e 01 0d 49 c8 0d ff 73 72 65 76 01 12 f1 0d` |
| #15512 | `0x29f941` | `0x29f964` | `53 b8 53 ff` | `0x29f96b` | `0x29f96e` | `6c76776e 01 0d 53 b8 53 ff 73 72 65 76 01 12 f1 0d` |

字段边界解释：`6c76776e` 是 4-byte `nwvl`/`lvwn` key；`01 0d` 是值 marker/type；后续 4 bytes 是值；随后 `73 72 65 76` 才是 4-byte `srev` key；`01 12 f1 0d` 是 uint16 小端值 `0x0df1 = 3569`。旧解析器从 0x0d 值之后只前进 1 byte，所以读出的假 field-code 分别为 `9e70ff73726576`、`c80dff73726576`、`b853ff73726576`。

原始 record hex（record 内字段附近）分别为：

```text
#12764 @ 0x227e0e
... 79 74 72 70 01 02 6c 63 73 53 6c 76 77 6e 01 0d f0 9e 70 ff 73 72 65 76 01 12 f1 0d 69 75 64 72 ...

#15474 @ 0x29e52e
... 79 74 72 70 01 02 6c 63 73 53 6c 76 77 6e 01 0d 49 c8 0d ff 73 72 65 76 01 12 f1 0d 69 75 64 72 ...

#15512 @ 0x29f941
... 79 74 72 70 01 02 6c 63 73 53 6c 76 77 6e 01 0d 53 b8 53 ff 73 72 65 76 01 12 f1 0d 69 75 64 72 ...
```

旧的 12 份用户 DBC 中没有 `0x0d`，故此前将其按 byte 处理没有被用户样本覆盖。修正后官方 Stadium improvements payload 中有 3 个 `0x0d` opaque4 值，分别是 `f09e70ff`、`49c80dff`、`53b853ff`；全部 field-code 长度为 4，16,024 条记录均完整解析。另一个独立交叉验证来自 CONTAINER_CENSUS 中可按 `chcd` 完整解析的 15 个官方散装 game DBC：合计观察到 3,735 个 `0x0d` 值，均按 4-byte raw 读取后完整消费；如 `Licensing2.dbc` 每份有 570 个（示例 `0000e0ff`、`f8f8f8ff`），`italy.dbc` 有 420 个，`japan.dbc` 有 45 个。另 20 个散装 DBC 属于不支持的 v5/mode2、压缩或非标准 `chcd` 形状，不据此推断。

## 与 12 份用户档案的同字段对照

直接从 Documents 下 12 个 `.fmf` 读出 DBC payload。根属性 `vers`（wire 中反向存为 `srev`）在所有样本中都是同一组 8 bytes：`73 72 65 76 01 12 f1 0d`，即 4-byte key + uint16 3569；没有额外 3-byte 前缀。

| 用户档案 | payload 中字段起点 | 序列化 bytes |
|---|---:|---|
| `世界0.25.fmf` | `0xa1` | `737265760112f10d` |
| `世界0.25a.fmf` | `0xa1` | `737265760112f10d` |
| `世界0.26.1.fmf` | `0xac` | `737265760112f10d` |
| `世界0.26.2-test.fmf` | `0xac` | `737265760112f10d` |
| `世界0.26.2.fmf` | `0xac` | `737265760112f10d` |
| `世界0.26.fmf` | `0xa1` | `737265760112f10d` |
| `世界0.3.1.fmf` | `0xac` | `737265760112f10d` |
| `世界0.3.2.fmf` | `0xac` | `737265760112f10d` |
| `世界0.3.fmf` | `0xac` | `737265760112f10d` |
| `中国入欧洲.fmf` | `0x26` | `737265760112f10d` |
| `工农杯.fmf` | `0x26` | `737265760112f10d` |
| `英格兰入欧 无劳工证 12-5.fmf` | `0x38` | `737265760112f10d` |

这 12 份样本只用于对照 `srev/vers` 的标准形状；它们没有 `0x0d`，不能单独证明 `0x0d` 的宽度。决定性证据来自官方 raw bytes 中 `01 0d` 后的四字节跨度，以及读取四字节后恰好落在 `srev` 的标准位置。

## A/B 假设裁决

- **A：前一字段值少读 3 bytes——成立。** 实际 wire type 是前一字段明确写出的 `0x0d`；4-byte opaque 值正好包含旧解析产物的 3-byte 前缀。调整宽度后后续 `srev` 立即恢复为已在 12 份用户档案验证过的 4-byte 形状，整份官方 payload 可以无损回写。
- **B：官方扩展 field-code `[3B 标记]+4cc`——不支持。** 三个前缀各不相同且紧邻 `01 0d` 的值区域；没有其他 field-code 扩展语法、稳定标记或第二个扩展 key 样本。若按 B 解释，必须让标准 `srev` 仅在这三个 `nwvl/0x0d` 值后变成 7 bytes；而 A 同时解释前一 wire value、标准 4CC 和原始边界，且经字节精确回环验证。故按已观察语法裁决为 decoder width bug，不给 encoder 增加 7-byte key 特例。
- `0x1a` 字符串需要长度前缀、`0x05` 并非观察到的 wire type；float64/8-byte 大整数也会越过紧随其后的 `srev` 与 uint16 数据。三处的 marker 明确是 `01 0d`，实际可证的值宽度是 4 bytes，不是这些候选形式。

## 修复 diff

- `scripts/modding_decode_dbc.py`：把 `0x0d` 从单字节候选改为 `opaque4_type0d_unresolved`，读取四字节并保存 `raw_hex`。不再让值尾部被 `field_key()` 扫描吞入 key。
- `scripts/modding_encode_dbc.py`：`0x0d` 写回四字节 `raw_hex`；`0x11` / `0x13` 仍按一字节写回。field-code 仍严格要求 4 bytes，没有放宽成 7 bytes。
- `reports/editor_fmf/DBC_FORMAT.md`：修订 `0x0d` 的宽度与不确定语义说明。
- `scripts/modding_editor_fmf_crypto.py`：外层 parser 接受 `afe.` 与普通资源 `fmf.`；资源包目录按 block-Zstd 读取、成员无 envelope，按需解块。`ads.fmf` 的加密 block-Zstd AFE 仍由 census 的专用 reader 处理。`reports/editor_fmf/AFE_FORMAT.md` 补充普通 `fmf.` 与 `ads.fmf` 边界说明。
- 未修改 `modding_census_*.py`、`fmedit.py`、`merge_state.py`、`lang_update_layer.py`、`modding_read_save.py`、`modding_varlen_rows.py`；无游戏启动。

## 官方回环与用户回归

- 官方 payload：16,024 条；重编码 SHA-256 与原始一致：`cb9ed3a2a1eefe1e696058d777dabe9cb00b73a7002e2bff6ddc4201e11000ab`，2,841,925 bytes；payload diff 0，树/记录序一致。
- canonical Zstd（level 10、`write_content_size=False`、`write_checksum=True`）frame SHA-256=`78979af66d181fe31b6754b95e36214b7673c43001bfab14d6f818b52f334c81`，与官方 frame 173,440 bytes 逐字节一致。DBC 容器 173,449 bytes，SHA-256=`9ce5d7ac4338bfe83ac45e34aa785b17ebf4b8c1b5c58537353c220889b58bd0`，整文件 byte-exact。
- 12 份用户 DBC：编码器报告 payload byte-exact **12/12**；加 `--reuse-source-frame` 后整文件 byte-exact **12/12**。机器结果：`reports/editor_fmf/dbc_encoded/user_regression_reuse/index.json`。
- `python -I scripts/modding_census_selftest.py` 成功并生成 `SELFTEST_ROUNDTRIP.json`（status `ok`）。`python -I scripts/modding_census_containers.py` 成功重新普查 3,861 data 文件、36 个 FMF 与 1,092 个 save member；报告分类保持为 34 个普通 `fmf.`、2 个 `afe.`。

## `CONTAINER_CENSUS.json` 中的 35 个散装 `cbd.` 文件

路径相对于游戏 `data/`，从 JSON 的 `data_files` 数组筛选 `magic_category == "cbd."` 得到；不是 FMF archive 成员清单。语料整体是按数据库版本组织的 game database / permanent / current-extraction DBC 更新集合，含地区/许可/球队等补丁；并非全是本工具可按 editor-data `chcd` 解码的同一种容器。头部计数为 v6 mode 1 的 25 个、v5 mode 0 的 9 个，以及 `sicomps/comps.dbc` v4 mode 2 的 1 个。部分 v5、mode 2 与非 `chcd` 语料需要其他外壳/解析路径。

**附加 round-trip 样本**：`database/db/2430/dbc/current_extraction/japan wages 1.dbc`（v6 mode 1），payload 解码为 `chcd`、13 条变更记录；修复后编码器重新解码成功，payload SHA-256 `41c3bc4cc26ed846731565babb5ce4f70320af0ad4b0fcd9cbe552e545b4f5f3` 与源 payload 一致。由于源 DBC 是 mode 1、验证输出为默认 mode 0，容器层不声称 byte-exact。解码 JSON 与编码验证分别在 `reports/editor_fmf/dbc_decoded/game_cbd_corpus/`、`reports/editor_fmf/dbc_encoded/game_cbd_corpus/index.json`。

完整相对路径：

```text
database/db/2300/dbc/permanent/Licensing2.dbc
database/db/2300/dbc/permanent/Licensing2_chn.dbc
database/db/2330/dbc/permanent/Licensing2.dbc
database/db/2330/dbc/permanent/Licensing2_chn.dbc
database/db/2340/dbc/permanent/Licensing2.dbc
database/db/2340/dbc/permanent/Licensing2_chn.dbc
database/db/2400/dbc/permanent/1_japan_removed_clubs.dbc
database/db/2400/dbc/permanent/brazil_kits.dbc
database/db/2400/dbc/permanent/create a club.dbc
database/db/2400/dbc/permanent/forbidden names.dbc
database/db/2400/dbc/permanent/germany.dbc
database/db/2400/dbc/permanent/italy.dbc
database/db/2400/dbc/permanent/j league non player.dbc
database/db/2400/dbc/permanent/japan.dbc
database/db/2400/dbc/permanent/japan_fake.dbc
database/db/2400/dbc/permanent/japan_loans.dbc
database/db/2400/dbc/permanent/language/Licensing2.dbc
database/db/2400/dbc/permanent/language/Licensing2_chn.dbc
database/db/2400/dbc/permanent/license.dbc
database/db/2400/dbc/permanent/swear_words.dbc
database/db/2430/dbc/current_extraction/japan wages 1.dbc
database/db/2430/dbc/current_extraction/spain.dbc
database/db/2430/dbc/permanent/1_japan_removed_clubs.dbc
database/db/2430/dbc/permanent/argentina.dbc
database/db/2430/dbc/permanent/brazil_kits.dbc
database/db/2430/dbc/permanent/create a club.dbc
database/db/2430/dbc/permanent/forbidden names.dbc
database/db/2430/dbc/permanent/italy.dbc
database/db/2430/dbc/permanent/j league non player.dbc
database/db/2430/dbc/permanent/japan_fake.dbc
database/db/2430/dbc/permanent/language/Licensing2.dbc
database/db/2430/dbc/permanent/language/Licensing2_chn.dbc
database/db/2430/dbc/permanent/license.dbc
database/db/2430/dbc/permanent/swear_words.dbc
sicomps/comps.dbc
```
