# b61 — 官方 Editor FMF 容器/Zstd profile 与自家生成器的不兼容点（离线 L1/L2）

更新时间：2026-11-17。证据等级：**L1（自家编码/解码自检）+ L2（与官方 Editor 产物逐字节对照）**。
**没有任何 L4**：本轮没有 hook 成功运行（Frida 17 在本机原生层 abort，见总线 `RUNTIME_BLOCKER_1432.md`），
也没有游戏加载测试。本文所有“官方”都指官方 Pre-Game Editor 保存出的文件，不含游戏运行时行为。

重跑：

```powershell
py -V:3.12 -I scripts/b61_frame_profile.py selftest
py -V:3.12 -I scripts/b61_frame_profile.py profile --input-dir "<home>\Documents\Sports Interactive\Football Manager 2024\editor data" --glob "*.fmf"
```

机读：`reports/b61_save_hook/frames/frame_profiles.json`、`reports/b61_save_hook/container_diag.json`、
`reports/b61_save_hook/frames/selfgen_verify.json`（7 个自家产物逐个的 conforms/偏差项）。

校正校验：

```powershell
py -V:3.12 -I scripts/b61_frame_profile.py verify --input <任意.fmf>
# 官方 18/18 用例全部 conforms=true；自家 7/7 个产物全部 conforms=false
```

## 0. 一句话结论

官方 Editor 的容器是**确定的、可复现的**：18/18 个用户档案的 `fmf.` 目录帧、10/18 的 `.dbc` 成员帧可以用
开源 zstd 逐字节复现。自家生成器与官方产物有 **4 处结构性不兼容**（不是随机 salt、不是压缩器版本差异），
其中 3 处是容器/目录层面，1 处是帧参数层面。这些点可以直接对照修复，不需要猜。

## 1. 官方帧 profile（L2，逐字节复现）

| 帧 | 参数 | 复现率 |
|---|---|---:|
| `fmf.` 尾部目录帧 | stream, chunk 16384, `window_log=20`(wd `0x50`), level 2, checksum **on**, content_size **off** | **18/18** |
| `.dbc` 成员帧 | stream, chunk 16384, `window_log=22`(wd `0x60`), level **10**（1 例 level 9）, checksum **on**, content_size **off** | **10/18** |
| `.jpg` | **不压缩**，直接 JFIF 明文（`ffd8ffe0`），14542 B，SHA-256 `640568b3…` | 18/18 |
| `.aom` | 不压缩，`03016d6f612e0400` = `03 01 "moa." 04 00` 明文 | 18/18 |

“逐字节复现”指：解密解压出明文 payload 后，用上表参数重新压缩，得到的 frame 与官方 frame **完全相同**。
这证明 key/IV 随机且 Zstd 帧确定性 —— 归档 SHA 不同**不是**不兼容的证据，帧参数才是。

未复现的 8 个 `.dbc`（世界0.3.1–0.3.6fixed）是另一个现象，见 §4：它们的前 5 个 block 与 level 10 输出
**逐字节相同**，之后分叉。

## 2. 自家生成器的 4 个具体不兼容点

用 `scripts/b61_frame_profile.py verify` 对 7 个自家产物逐个核对（`frames/selfgen_verify.json`）：
**0/7 符合官方 profile**，偏差项计数
`directory_frame_header` 7、`directory_checksum` 7、`directory_window_log` 7、
`dbc_window_log` 6、`missing_data_update_jpg` 3。官方 18/18 全部 `conforms=true`。
下面 4 点即这些偏差项的来源。

对照样本：
官方 `世界0.26.2.fmf`（用户 Documents，只读）vs 自家 `reports/editor_fmf/generated/世界0.26.2-records-roundtrip.fmf`
与 `reports/editor_fmf/generated/xml2dbc/world-0.3.2-xml2dbc.fmf`、`reports/editor_fmf/repacked/世界0.26.2-repacked.fmf`。

### ① 目录帧关了 checksum（所有自家产物）

| | FHD | checksum | window descriptor |
|---|---|---|---|
| 官方（全部 18 个档案） | `0x04` | **有** | `0x50` (window_log 20) |
| 自家 generated / repacked / xml2dbc | `0x00` | **无** | `0x00` (window_log 10) |

来源：`scripts/modding_editor_fmf_write.py:296` 用
`zstd.ZstdCompressor(level=compress_level, write_content_size=False)`，
既没开 `write_checksum`，也没设 `window_log`，所以 FHD 的 checksum 位为 0、window 落到默认最小值 10。

**这一位是容器契约的一部分**：官方目录帧一律带 XXH64 校验和。自己的读取器 `parse_archive` 只检查
“不声明 content size”，所以自家回环通过 —— 这正是“自家 decode 自家 encode”不能证明格式正确的地方。

### ② 目录帧 window_log 10 vs 官方 20

同一处：官方目录帧 window descriptor 恒为 `0x50`（1 MiB），自家为 `0x00`（1 KiB）。
目录 payload 只有 227 B，所以 window 大小在**数据上**无影响，但帧头字节不同，且解密后成员边界之外
任何按字节比较的检查都会失败。

### ③ 目录条目顺序与物理顺序不一致（成员未按目录序落盘）

| 档案 | 目录顺序 | 各成员 offset |
|---|---|---|
| 官方 `世界0.26.2.fmf` | dbc, jpg, aom | **148, 95453, 0** → aom 在最前 |
| 官方 `世界0.3.6.fmf` | dbc, jpg, aom | **0, 104881, 119463** → 按目录序 |
| 自家 `世界0.26.2-records-roundtrip.fmf` | **jpg, dbc, aom** | 0, 14582, 109892 |
| 自家 `world-0.3.2-xml2dbc.fmf` | dbc, aom（**少 `data update.jpg`**） | 0, 98427 |

两点可分离的事实：

1. **目录顺序**在官方样本里恒为 `*.dbc`, `data update.jpg`, `_data/details.aom`；自家 roundtrip/xml2dbc
   把 `data update.jpg` 排到了第一，说明目录树是按 `sorted(directories)` + 文件列表拼接的，
   与官方顺序不同。官方**物理顺序**允许任意（`世界0.26.2` 里 aom 物理第一），所以物理顺序不是契约，
   但**目录项顺序**在 18/18 官方样本里完全一致。
2. 自家 `xml2dbc` 产物**只有 2 个成员**，缺 `data update.jpg`。官方 18/18 都是 3 成员
   （`*.dbc` + `data update.jpg` + `_data/details.aom`）。这是内容缺失，不是编码参数问题。

### ④ `.dbc` 成员帧 window_log 20 vs 官方 22

| | FHD | window descriptor | window_log |
|---|---|---|---|
| 官方 `.dbc`（全部） | `0x04` | **`0x60`** | **22** |
| 自家 `世界0.26.2-records-roundtrip` | `0x04` | `0x50` | 20 |
| 自家 `world-0.3.2-xml2dbc` | `0x04` | `0x50` | 20 |
| 自家 `世界0.26.2-repacked`（成员原样复制） | `0x04` | `0x60` | 22 ✔ |

repacked 那个之所以对，是因为它**直接复制了官方成员的密文 body**（
`modding_editor_fmf_write.py --source-archive-stem`），没有重新编码 DBC。
凡是自家重新生成 `.dbc` 的路径（xml2dbc / encode）都用 `modding_encode_dbc.py:224`
的 `zstd.ZstdCompressor(level=zstd_level, write_content_size=False, write_checksum=True)`
—— checksum 开了，但 **window_log 没设**，落到 zstd 按 level/输入大小推的默认值（此样本得 20）。

payload 770771 B 时，window 20 (1 MiB) 与 window 22 (4 MiB) 都能覆盖全量输入，所以**解码结果相同**；
差别只在帧头字节。但这正是“自家解码自家”看不出来的地方。

## 3. 这些不兼容点为什么可能是真问题

必须诚实区分三档：

| 发现 | 确定性 | 影响面 |
|---|---|---|
| 目录帧缺 checksum | **高**（18/18 官方一致，自家全部不一致） | 若官方读取器校验 FMF 目录帧的 XXH64，则自家产物必被拒；若忽略，则无害 |
| 目录帧 window_log 10 | 高 | 数据上无影响，纯帧头字节 |
| 目录项顺序 | **高**（18/18 官方同序） | 若读取器按目录项顺序做语义假设（如“第 0 项是主 dbc”），自家顺序会错位 |
| `.dbc` 帧 window_log 20 | 高 | 数据上无影响，纯帧头字节 |
| 缺 `data update.jpg` 成员 | **高** | 内容缺失，官方档案 18/18 都有 |

**没有证据**说明上述任一项是用户“赛事不出现”的直接原因。它们只是与官方产物的结构差异。
把“结构差异”说成“已知 bug 根因”是越权结论；本文只给可复现的差异清单与最小修复候选。

## 4. 另一类现象：8 个官方 `.dbc` 帧复现不了（负证据）

`世界0.3.1`–`世界0.3.6fixed` 这 8 个档案的 `.dbc` 成员帧**无法**用任何 level × window_log × chunk
组合复现（已扫 level 1–19、window_log 10/19–23、chunk 4 KiB–1 MiB、strategy fast/dfast/greedy/lazy/lazy2/
btlazy2/btopt/btultra/btultra2、threads 1–8）。

进一步观察（`世界0.3.6`，payload 894802 B）：

```
官方 blocks:  [18180, 16035, 16022, 15914, 15902, 13003, 9745]   (7 blocks)
level10 out:  [18180, 16035, 16022, 15914, 15902, 11042, 1501, 9745]  (8 blocks)
```

**前 5 个 block 的压缩字节完全相同**，从第 6 块起分叉：官方把更多输入合进了第 6 块。
官方 = 前 5 块逐字节相同 + 尾部不同，说明**压缩参数（level 10、window 22、checksum、chunk 16384）是对的**，
差异来自输入的喂入边界或 flush 时机 —— 典型的“写入端按自己的 buffer 边界 flush”而不是“按固定 chunk”。

对照：同一批里 `世界0.26.2`、`世界0.3`、`中国入欧洲`、`工农杯` 等 10 个档案能用固定 chunk 16384 复现。
所以官方保存器**不是**单一固定分块；它会随内容改变 block 边界。这意味着：

> **不能**把“帧字节完全不等于官方”当作自家生成器有 bug 的证据。分块边界是允许变化的。
> 真正稳定的契约只有：FHD 的 checksum 位、content_size 位、window descriptor、以及容器/目录层结构。

这条负证据正好用来校正 §2 的措辞：③④ 里的“字节不同”本身不是错误，可比较的是 **帧头字段** 与 **目录结构**。

## 5. 最小修复候选（独立 patch，不动主树 codec_tables）

**已实现并验证**：`scripts/b61_container_repair.py` 是一个只改 writer 参数的原型，把上述
5 个偏差中的 4 个结构性偏差全部消除，且**语义（解密解压后的 payload）逐字节不变**。

按投入产出排序；全部只改自家 writer 的参数，不碰共享 `codec_tables.json`：

```python
# scripts/modding_editor_fmf_write.py build_archive()
# 目录帧：与官方 18/18 一致
frame = zstd.ZstdCompressor(
    compression_params=zstd.ZstdCompressionParameters.from_level(
        2, window_log=20, write_content_size=0, write_checksum=1, write_dict_id=0)
).compress(directory_payload)
```

```python
# scripts/modding_encode_dbc.py build_dbc()
# .dbc 帧：与官方成员一致（window 22 / level 10 / checksum on / no content size）
zstd.ZstdCompressor(
    compression_params=zstd.ZstdCompressionParameters.from_level(
        zstd_level, window_log=22, write_content_size=0, write_checksum=1, write_dict_id=0)
).compress(payload)
```

目录项顺序：把自有序列化器的成员顺序固定为官方的 `root .dbc → data update.jpg → _data/details.aom`
（先根目录文件、再子目录，子目录按官方命名顺序），不要用 `sorted()` 决定顺序。

缺 `data update.jpg`：`xml2dbc` 路径要显式带上官方 14542 B 的 `data update.jpg`
（SHA-256 `640568b393e4e321359054db8676db2fa02d8df5ae3e3cfa5ad9fc97d4c43139`），
或明确声明“该产物不完整，不作为交付”。

**给 b59 的 XML-wire 相关事实**（不越权改其字典）：官方小档案（b56 baseline / eu-shortname）
的 `chcd` payload **没有 `self` 文件列表**，严格 `parse_payload` 会报 `files/self list not found`。
b61 的仪器因此降级到 lenient 字段流扫描并记录 `scan_mode`，比对时能看到两边口径不同 ——
这一点在 b59 做 XML-wire 映射时同样会遇到。

## 5b. 修复原型实测结果（L1/L2）

```powershell
py -V:3.12 -I scripts/b61_container_repair.py selftest      # ok=true
py -V:3.12 -I scripts/b61_container_repair.py repair --input <自家.fmf>
py -V:3.12 -I scripts/b61_frame_profile.py verify --input <修完后.fmf>   # conforms=true
```

| 输入 | 修复后 conforms | 关键结果 |
|---|---|---|
| `世界0.26.2-records-roundtrip.fmf` | ✅ true | `.dbc` 明文从 95270 B/`1ec4fd0a…` 变成 **95265 B/`5ace410d…`，与官方 `世界0.26.2.fmf` 的 `.dbc` 明文逐字节相同** |
| `批量-世界0.3.2-边角看台.fmf` | ✅ true | payload `517451c3…` 70057 B **前后完全一致**（只改帧参数与目录顺序） |

修复做的事正好是 §2 的 3 项：目录帧 checksum+window_log 20、`.dbc` 帧 window_log 22、
目录项按官方顺序。**未做**：不伪造缺失的 `data update.jpg`（这是内容问题，仪器只报告不创造）。

第一行结果值得单独强调：自家 roundtrip 产物的 `.dbc` **语义本来就是对的**（payload 相同），
仅因帧参数导致 95270 vs 95265 的差别；按官方 profile 重编码后**整块明文与官方逐字节相同**。
这说明该样本的不兼容是纯编码参数问题，而不是 DBC 内容或 XML→wire 映射问题。

> 仍然不是交付：conforms=true 只表示帧头/容器结构与官方一致，
> 官方 Editor 是否接受、游戏是否加载，本轮都**未测**。

## 6. 未做 / 边界

1. **无 L4**：没有 hook 运行（Frida 17 原生 abort）、没有 Editor 重新打开自家产物、没有游戏加载。
2. 目录项顺序“官方 18/18 一致”只是观测规律，**没有**证据表明读取器依赖它。
3. 目录帧 checksum 是否被官方读取器验证 —— **未知**，本轮无法测（需要 hook 或编辑器实测）。
4. §4 的 block 边界现象只做了 `世界0.3.6` 的逐块对比，其余 7 个只记录“未复现”，未逐块展开。
