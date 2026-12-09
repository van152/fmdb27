# 官方 Stadium improvements 写链回环自测

## 结论

**官方形状下写链自洽：记录树重编码出的解压 payload 与官方解密 payload 逐字节一致；字段语义和记录序均无差异。 原始 Zstd frame 也逐字节一致。

- 输入：安装目录 `<steam-lib>\steamapps\common\Football Manager 2024\data\Stadium improvements.fmf`（文件名为 `.fmf`，不是 `.fmc`）；由档案内 AES 信封解密出的 `Stadium improvements/Stadium improvements.dbc`。`reports/editor_fmf/official_index.json` 的指针 `<steam-lib>\steamapps\common\Football Manager 2024\data\Stadium improvements.fmf` 与安装路径吻合。
- 官方 `chcd` 变更记录：16,024 条； decoded JSON 记录数：16,024；Ssds 反向 ASCII marker（uint32 值的解码候选）出现 15,319 次，覆盖 15,319 条变更记录。
- 官方解密 DBC SHA-256：`9ce5d7ac4338bfe83ac45e34aa785b17ebf4b8c1b5c58537353c220889b58bd0`；payload：2,841,925 bytes / `cb9ed3a2a1eefe1e696058d777dabe9cb00b73a7002e2bff6ddc4201e11000ab`。
- 直接调用原始 JSON：exit `0`；encoder 变体：`direct official decoded JSON`；所选诊断输出：`reports/editor_fmf/dbc_encoded/census_official/Stadium improvements.dbc`（存在 `True`）。
- 直接官方输入没有产物时，不把投影 pass 标成回环成功。所选 payload：`逐字节一致`；完整 DBC 容器精确一致：`True`。

## Diff 分类

- 对官方原始 payload 单独做 canonical Zstd level-10 压缩：frame `逐字节一致`（这是 frame-only 对照，不含 DBC writer）。
- 官方 payload vs 重编码 payload：**逐字节一致**（0 个 payload 差异字节）。
- 字段级差异：**0**；记录序差异：**0**。

分类依据：原始官方输入先直接交给现有 writer；失败时保留失败证据，并只在 workspace JSON 副本做明确标注的 field-code 投影，以定位 writer 的损失字节。投影结果按 record span 做 insertion/deletion-aware diff，避免 9-byte 删除造成后续全体偏移误判；frame 参数复现则另用原始官方 payload 独立测试。

## zstd frame header 参数证据

12 份用户 editor-data `.fmf`（Documents 直属目录）与官方档案各自从 AFE envelope 解密 DBC member 后，直接读取其 `cbd.` 内 Zstandard frame header。13/13 共同 profile 为 descriptor `0x04`（无 FCS、非 single-segment、checksum=1、dictID flag=0），window descriptor `0x60` → window log 22 / 4 MiB；无字典。FCS 是 header 明示的 frame content size；Zstandard frame header 本身不编码 compressor level。Python zstandard 0.25.0 的 level-10 encoder 设置精确复现官方 frame（1/1），但不精确复现这 12 个用户 frame（0/12）；有限候选 level/profile 搜索也只有官方精确命中。

| 来源 | frame bytes | descriptor | window descriptor | window bytes | FCS | checksum | dict ID |
|---|---:|---|---|---:|---:|---|---:|
| 世界0.25.fmf | 81804 | 04 | 60 | 4194304 | None | True | 0 |
| 世界0.25a.fmf | 87983 | 04 | 60 | 4194304 | None | True | 0 |
| 世界0.26.1.fmf | 93788 | 04 | 60 | 4194304 | None | True | 0 |
| 世界0.26.2-test.fmf | 95268 | 04 | 60 | 4194304 | None | True | 0 |
| 世界0.26.2.fmf | 95256 | 04 | 60 | 4194304 | None | True | 0 |
| 世界0.26.fmf | 88161 | 04 | 60 | 4194304 | None | True | 0 |
| 世界0.3.1.fmf | 97289 | 04 | 60 | 4194304 | None | True | 0 |
| 世界0.3.2.fmf | 97636 | 04 | 60 | 4194304 | None | True | 0 |
| 世界0.3.3.fmf | 100126 | 04 | 60 | 4194304 | None | True | 0 |
| 世界0.3.4.fmf | 100721 | 04 | 60 | 4194304 | None | True | 0 |
| 世界0.3.5.fmf | 104800 | 04 | 60 | 4194304 | None | True | 0 |
| 世界0.3.6.fmf | 104832 | 04 | 60 | 4194304 | None | True | 0 |
| 世界0.3.61.fmf | 104848 | 04 | 60 | 4194304 | None | True | 0 |
| 世界0.3.6fixed.fmf | 104852 | 04 | 60 | 4194304 | None | True | 0 |
| 世界0.3.fmf | 95268 | 04 | 60 | 4194304 | None | True | 0 |
| 中国入欧洲.fmf | 9636 | 04 | 60 | 4194304 | None | True | 0 |
| 工农杯.fmf | 1745 | 04 | 60 | 4194304 | None | True | 0 |
| 英格兰入欧 无劳工证 12-5.fmf | 25098 | 04 | 60 | 4194304 | None | True | 0 |
| official: Stadium improvements.fmf | 173440 | 04 | 60 | 4194304 | None | True | 0 |

### 重现试验

canonical 基线等同 encoder 设置：Zstd level 10、`write_content_size=False`、`write_checksum=True`。另按每帧 header 的 checksum/FCS/dictionary/window-log 组合，测试 Python `zstandard` 0.25.0 的显式参数化压缩，并尝试 levels `-5, 1, 3, 5, 7, 9, 10, 12, 15, 19, 22`。

| 来源 | encoder level-10 exact | header-profile exact | descriptor | window desc | FCS | checksum |
|---|---|---|---|---|---:|---|
| `世界0.25.fmf` | False | False | 04 | 60 | None | True |
| `世界0.25a.fmf` | False | False | 04 | 60 | None | True |
| `世界0.26.1.fmf` | False | False | 04 | 60 | None | True |
| `世界0.26.2-test.fmf` | False | False | 04 | 60 | None | True |
| `世界0.26.2.fmf` | False | False | 04 | 60 | None | True |
| `世界0.26.fmf` | False | False | 04 | 60 | None | True |
| `世界0.3.1.fmf` | False | False | 04 | 60 | None | True |
| `世界0.3.2.fmf` | False | False | 04 | 60 | None | True |
| `世界0.3.3.fmf` | False | False | 04 | 60 | None | True |
| `世界0.3.4.fmf` | False | False | 04 | 60 | None | True |
| `世界0.3.5.fmf` | False | False | 04 | 60 | None | True |
| `世界0.3.6.fmf` | False | False | 04 | 60 | None | True |
| `世界0.3.61.fmf` | False | False | 04 | 60 | None | True |
| `世界0.3.6fixed.fmf` | False | False | 04 | 60 | None | True |
| `世界0.3.fmf` | False | False | 04 | 60 | None | True |
| `中国入欧洲.fmf` | False | False | 04 | 60 | None | True |
| `工农杯.fmf` | False | False | 04 | 60 | None | True |
| `英格兰入欧 无劳工证 12-5.fmf` | False | False | 04 | 60 | None | True |
| `official: Stadium improvements.fmf` | True | True | 04 | 60 | None | True |

在 19 个来源中，encoder 默认 profile 字节精确复现 1 个；上述候选 profile 搜索字节精确复现 1 个。精确帧一致是复现成功证据；没有匹配只说明该有限 level/profile 搜索未复现，不能排除未试的压缩策略、版本或参数组合。由于压缩等级不在 frame header 中，不能仅凭 header 唯一反推编辑器的 level。

## 可复跑证据

```powershell
python -I scripts\modding_census_selftest.py
```

- 详细 JSON（13 个完整 frame header、hash、所有逐字节差异范围与重现试验）：`reports/qa/SELFTEST_ROUNDTRIP.json`
- 编码器 stdout/stderr：`reports/qa/SELFTEST_ROUNDTRIP_encoder_direct.log`；如有投影 pass，见 `reports/qa/SELFTEST_ROUNDTRIP_encoder_projection.log`。
- 诊断投影输入（若存在）：`reports/qa/SELFTEST_ROUNDTRIP_official_4byte_projection.json`，仅修改工作区副本中的非法 field-code 表示。
- 官方 DBC 帧直接从已安装 game data 读取；脚本未写入游戏目录或用户 Documents。
