# FM24 editor-data `afe.` / `.fmf` 格式（逆向结果）

状态：容器目录与条目加密已解析。覆盖用户 Documents 中全部 12 个 `.fmf`；36 个成员全部解密，12 个 JPEG 均通过完整图像解码。分析只读游戏/用户数据，所有导出写入本工作区。

## 外层容器

### 文件头

偏移 0 的 9 字节签名为：

```text
02 01 61 66 65 2e 08 00 00   = 02 01 "afe." 08 00 00
```

此后是两个小端 `u64`，以及偏移 25 的一个字节选项：

| 绝对偏移 | 大小 | 含义 | 观测值（`世界0.26.2.fmf`） |
|---|---:|---|---:|
| `0x00` | 9 | AFE 签名/版本字段 | `02 01 "afe." 08 00 00` |
| `0x09` | 8 | `toc = 9 + value` | value=`0x1ade4` (=110,052)，TOC=`110,061` |
| `0x11` | 8 | `data_base = 9 + value` | value=`0x11` (=17)，base=`26` |
| `0x19` | 1 | 解析器读取的选项字节，语义未完全确认 | `00` |

注意：`0x1ade4` 的十进制是 **110,052**，不是 109,540。样本 TOC 偏移 110,061 与目录项数据区终点吻合。

### 尾部目录

TOC 处不是 `afe.`，而是资源归档标记及单个流式 Zstandard 帧：

```text
02 01 66 6d 66 2e 08 00 00   = 02 01 "fmf." 08 00 00
28 b5 2f fd ...               = 单个 Zstandard frame，content_size 未声明
```

解压输入为 `file[toc+9:]`，帧一直延伸到文件末尾。`世界0.26.2.fmf` 的帧从偏移 110,070 开始，长 159 字节，目录解压后 227 字节。

### `fmf.` 资源包变体与 `game/ads.fmf`

`.fmf` 扩展名覆盖不同容器家族，不能只凭扩展名推断加密：

- 官方普通资源包的文件头本身为 `02 01 "fmf." 08 00 00`，尾部目录也以相同的 `fmf.` 标记开始。其目录和成员均使用 `u32` 长度前缀的 Zstandard block 序列；**没有 40-byte per-entry AES envelope，也未加密**。成员 `packed_size` 因 block 压缩而不等于 `size`。`modding_editor_fmf_crypto.parse_archive()` 已接受 `afe.` 与 `fmf.` 两种外层 magic；对 `fmf.` 只解析/校验目录和成员边界，按需解块提取。
- b24 对安装目录 `data/` 普查到 34 个普通 `fmf.` 资源包，目录均可读；它们与下述 `ads.fmf` 不同，不走 per-entry 解密。
- `game/ads.fmf` 是例外：文件头仍为 `02 01 "afe." 08 00 00`，每个成员带 40-byte AES-128-CTR envelope；但目录及解密后的成员 body 都是长度前缀的 Zstandard blocks，而不是普通 AFE 的单一目录流 / 未压缩密文长度。这是 **AFE + block-Zstd** 变体，由 `modding_census_containers.py` 的独立只读 block reader 处理，不应归入普通未加密 `fmf.` 资源包。

因此，官方 `data/` 里虽有 34 个 `fmf.` 资源包和两个 `afe.` 档案，只有 `game/ads.fmf` 是加密资源包例外；`Stadium improvements.fmf` 则是另一个用途不同的加密 editor-data AFE 档案。

目录 payload 可由资源读取器 `scripts/modding_read_fmf.py` 中的 `DirectoryReader` 解析：UTF-8 字符串为 `u32` 长度前缀；目录包含文件数量、文件名/扩展名、五个小端 `u64`（offset、packed size、size、两个时间字段），随后是子目录数量及递归目录。偏移相对 `data_base`。

样本根目录 `世界0.26.2` 有 3 项：

| 路径 | offset | packed | size |
|---|---:|---:|---:|
| `世界0.26.2.dbc` | 148 | 95,305 | 95,265 |
| `data update.jpg` | 95,453 | 14,582 | 14,542 |
| `_data/details.aom` | 0 | 148 | 108 |

所有 12 个样本均为 3 项，且每项精确满足 `packed_size = size + 40`。数据区起点 26；成员绝对偏移为 `data_base + offset`，末端不超过 TOC。

## 条目 40 字节 envelope 与解密

每项以如下 40 字节开始，后续 body 长度等于目录中的 `size`：

| envelope 偏移 | 大小 | 含义 |
|---|---:|---|
| `0x00` | 4 | 小端 key 长度，观测值 `16` |
| `0x04` | 4 | 小端 IV 长度，观测值 `16` |
| `0x08` | 16 | AES-128 key |
| `0x18` | 16 | AES counter 初始值 / IV |
| `0x28` | `size` | AES-128-CTR 密文 body |

算法为 **AES-128-CTR**，key=`envelope[8:24]`、IV=`envelope[24:40]`。CTR 不改变长度，也不需要 padding。header 中没有额外 tag/MAC；当前格式因此不提供可验证的完整性保护。解密公式对应标准 AES-CTR 大端 counter 递增。

### 静态证据与 key 来源

> **证据来源更正（2026-11-15 交叉审计）**：`ida/editor.i64` 在后续轮次持续以 rc=4 无法打开（见 DBDAT_FORMAT.md 与 MULTI_FILE_SEMANTICS_V2.md，后者另建 `ida/editor_merge_v2.i64`）。本节函数证据应理解为对 `input/editor.exe` 的独立静态加载结果，而非 editor.i64 库证据；全部 VA 可用 `scripts/ida_focus.py` 对 `input/editor.exe` 重放核验。

定位到：

- `sub_1407C5A20`（VA `0x1407C5A20`）读取并接受 `fmf.`/`afe.` 头。
- `sub_1407C9180` 的 AFE 路径进入 `sub_1412162C0`；该入口跳转到 `sub_144067A80`。
- `sub_144067A80` 读取两个 `u32` 长度，要求均为 16，再读取两段 16 字节材料；`sub_144068C00` 将其作为 16 字节 key 与 16 字节 IV 建立加密流。
- 写入侧 `sub_14408E3B0` 调用 `sub_1415F7F50` 生成 48 字节临时状态，只把状态偏移 `[0:16]` 与 `[32:48]` 写入 envelope，然后使用对应加密流处理 body。
- `sub_1415F7F50` 使用 64 位 LCG/PCG 风格递推：初值由 `sub_141758450()` 返回值参与计算；后续状态乘数为 `0x5851F42D4C957F2D`、增量为 1，并通过 rotate/xorshift 输出字节。`sub_141758450` 最终调用位于 `0x1419478E8` 的间接函数指针；该指针的具体熵源/初始化过程尚未解析。

关键点：**解密不依赖未找到的全局密钥**。每项最终 key 与 IV 都明文写在 40 字节 envelope 中；seed 源未解析不影响解密。

AES-128-CTR 不是仅凭头部猜测：以样本 `data update.jpg` 的 header 解密后，CTR 得到完整有效 JPEG；AES-CFB/OFB 虽碰巧产生相同的首块/JPEG 魔数，但无法完整解码。脚本使用 AES-128-CTR，并对 12 个 JPEG 执行了完整 Pillow 解码。

## 成员类型观测

- `.jpg`：解密后为 JFIF/Exif JPEG，尺寸 358×358；12 份明文内容相同，SHA-256=`640568b393e4e321359054db8676db2fa02d8df5ae3e3cfa5ad9fc97d4c43139`。
- `.dbc`：解密后是独立 DBC 封装，样本以 `03 01 "cbd." 06 00 00` 开始，随后是 Zstandard frame；详见 `DBC_FORMAT.md`。
- `.aom`：解密后以 `03 01 "moa." 04 00` 开始，包含长度前缀 handler、档案显示名、固定 sentinel、作者标签与 13-byte 尾部。字段表、未知语义及从零生成验证见 `AOM_FORMAT.md`。

## 重现与产物

```powershell
python -I scripts\modding_editor_fmf_crypto.py --extract
```

解密器使用系统 Python 3.12；`zstandard` 从 `tools/python` 加入 `sys.path` 后导入。输出：

- `reports/editor_fmf/index.json`：12 个归档、36 个成员、偏移、envelope、hash 与输出路径。
- `reports/editor_fmf/decrypted/`：`.dbc`、`.jpg`、`.aom` 明文。
- `reports/editor_fmf/raw/`：可选 `--dump-raw` 的原始密文样本。

未解部分：`sub_141758450` 的间接 seed/熵提供者、AFE 选项字节 `0x19` 的语义，以及 AOM 尾部 profile-ID/未知标记的精确业务含义。AOM v4 的可重建字节结构和样本形状已解析；AES 算法和文件内 key/IV 已足以无依赖解密全部样本。

## AFE 写入器与 round-trip 验证

新增 `scripts/modding_editor_fmf_write.py`，实现工作区专用的 `.fmf` 写入器。它递归读取一个明文目录，生成 `afe.` 头、连续成员区和 `fmf.` 目录帧；每个成员使用随机 16-byte key 与 IV，构造 40-byte envelope，并以 AES-128-CTR 加密。目录写入文件名/扩展名、相对 `data_base` 的 offset、packed size、明文 size 和两个 64-bit time 字段；目录压缩使用不声明 content size 的 Zstandard frame，与本地读取器要求一致。`--source-index` / `--source-archive-stem` 可从既有索引复制两项 time 字段。

示例（参数均为工作区路径；输出仅允许位于 `reports/editor_fmf/repacked/` 或端到端生成区 `reports/editor_fmf/generated/`）：

```powershell
python -I scripts\modding_editor_fmf_write.py `
  --input-dir "reports/editor_fmf/decrypted/世界0.26.2/世界0.26.2" `
  --output "reports/editor_fmf/repacked/世界0.26.2-repacked.fmf" `
  --root-name "世界0.26.2" `
  --source-archive-stem "世界0.26.2"
```

已对真实 `世界0.26.2.fmf` 的三个解密成员原样重打包：源档 110,229 bytes，新档 110,222 bytes；两者 `data_base=26`、`toc_offset=110,061`。随机 key/IV 和不同大小的 Zstd 尾帧导致 archive SHA-256 不同（源 `082c4216e418235febf2e2055ed62561bec648760db8746e8c3bf4c4e983af91`；新 `0cc32e684cd3d3375548220e89eb01a2aa6515f699a9938507b3ecb30cc57b63`）。写入后调用本项目 `modding_editor_fmf_crypto.py` 的 `parse_archive` 与 `decrypt_body` 复读，路径集合完全相同，3/3 成员逐字节相同，byte differences=0；DBC/JPEG/AOM 的 size 与 SHA-256 记录在 `reports/editor_fmf/repacked/世界0.26.2-repacked.fmf.verification.json`。

`--generate-aom` 可在内存中生成 `_data/details.aom`（显示名必须等于 `--root-name`；作者/尾部 ID 默认使用观测样本对 `VAN♂` / `0x34eb2875`，可覆盖）。三成员的从零 smoke archive 为 `reports/editor_fmf/generated/aom-from-zero.fmf`，验证记录为同名 `.verification.json`，详细说明见 `AOM_FORMAT.md`。

**重要限制：**这是容器结构、自解密/自解码与静态 DBC 解析验证，不是 FM24 的游戏或 Pre-Game Editor 加载测试；产物尚未由官方编辑器/游戏实际加载验证，需要另行实测。
