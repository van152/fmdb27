# format-samples — 合成样例（无游戏数据）

> **来源声明**：本目录全部文件由 `generate_samples.py` **合成生成**，不包含任何游戏原文件、游戏资产、用户数据或真实数据库标识；所有 ID 均为脚本内的虚构常量。
> **独立性声明**：本仓库与 Sports Interactive / SEGA 无关联。

## 内容

| 文件 | 说明 |
|---|---|
| `generate_samples.py` | 自包含生成器：写入器 + 迷你读取器 + 自检；Python 3.12，依赖 `zstandard`、`cryptography` |
| `sample_editor_data.dbc` | 最小合法 `.dbc`：`cbd.` v6 / mode 0 外壳 + Zstd 帧 + `chcd` payload（2 条 db_changes、2 条 file records） |
| `sample_editor_data.fmf` | 最小 `afe.` 容器：26 字节头 + 1 个成员（上面的 .dbc，40 字节信封 + AES-128-CTR，固定合成 key/IV）+ `fmf.` 目录帧 |
| `sample_editor_data.records.json` | 生成器自带迷你读取器对 `.dbc` payload 的解码视图（含 offsets/类型/字段码） |
| `verification.json` | 自检结果、哈希、交叉验证记录 |

重新生成（覆盖上述文件）：

```bash
python format-samples/generate_samples.py
```

## 样例结构对照

`.dbc` payload（对应 [docs/DBC_FORMAT.md](../docs/DBC_FORMAT.md)）：

- 18 字节 `chcd` 头：`root_count_or_version_word=6`、变更计数 `2`、保留位 `0`；
- files 前根属性区：`csed/desc`（描述字符串）、`htua/auth`、`srev/vers=3569`、`ateb/beta=false`、两个空 `frev/verf` 列表、一个**前缀索引词**（值 16，语义未知——刻意保留以演示该结构）、`lrni` 记录、`self` 文件列表（2 条）；
- files 后根属性区：null 描述/作者、`svvs="2430"`（数据库版本串）、`CvSX`（镜像"等于变更数"的观测模式）、`rBdE/EdBr="main"`、opaque 日期 `tDdE`、`srev=3569`、`svGR=1536`、`ateb=false`、空 `smoC` 列表；
- db_changes：2 条记录——
  - 记录 0：关系样式（`yttd/dtty=55`、`inud/duni` 为重复-u32 虚构 DBID、`ytrp/prty`="ADDR" 大端打包、`lvwn/nwvl` 为嵌套 record（含 `yttd/ytcd/inud`）、`srev/vers=3569`、`iudr/rdui`、`FCSI=true`）；
  - 记录 1：字符串更新样式（`yttd=21`（stadium 表，见 docs/DBDAT_FORMAT.md）、`ytrp`="Snam"、`lvwn`=`"Synthetic Sample Stadium"`、`lvdo=0` 等）。

`.fmf` 容器（对应 [docs/AFE_FORMAT.md](../docs/AFE_FORMAT.md)）：

- 头部 `02 01 "afe." 08 00 00` + `data_base=26`；
- 1 个成员：`sample_editor_data/sample_editor_data.dbc`，40 字节信封（key/IV 长度各 16，key=`000102...0f`、IV=`1011...1f`——**刻意固定**以便复现；真实档案每成员随机）+ AES-128-CTR 密文；
- 尾部 `fmf.` 标记 + 不声明 content_size 的 Zstd 目录帧（1 文件、0 子目录、time 字段为 0）。

**与真实档案的差异（有意为之）**：真实编辑器数据档案通常含 3 个成员（`.dbc` + `.jpg` 封面 + `_data/*.aom` 元数据）；本最小样例只含 `.dbc` 成员，且不伪造 JPEG/AOM（`moa.` 格式未完整解析，不猜）。

## 验证声明（诚实的边界）

- **已验证**（每次生成时自动自检，见 `verification.json` 的 `self_check`）：
  - payload 被生成器自带迷你读取器完整消费（零剩余字节）；
  - 读取器解码视图可再编码回**逐字节相同**的 payload（reader/writer 对称性）；
  - Zstd/AES 层回环一致；`packed = size + 40`、目录边界等容器不变量成立。
- **维护者侧交叉验证**（`verification.json` 的 `cross_check_workspace_toolchain`）：样本通过了与本文档同源的完整强度读取器/写入器的复核——完整解码器全量消费、完整编码器从解码树逐字节重建 payload、完整 AFE 读取/解密器逐字节还原成员。
- **未验证**：样本能否被 FM24 或官方赛前编辑器加载。本仓库不做此声明；如需实测，请在自有合法安装上自行进行，并遵守仓库 README 的法律与免责声明。
