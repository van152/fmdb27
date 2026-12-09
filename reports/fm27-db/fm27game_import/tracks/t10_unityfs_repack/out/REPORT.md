# T10：UnityFS / SerializedFile 深度解析与重打包验证

## 1. 范围与安全边界

- 外部样本只读自 `<steam-lib>\steamapps\common\Football Manager 27\fm_Data\StreamingAssets\aa\StandaloneWindows64`；所有产物均写入仓库内 `tracks/t10_unityfs_repack/out/`。
- 未启动游戏、未访问网络、未使用第三方解析/压缩库；实现仅依赖 Python 标准库。
- 解压、修改、压缩均在内存/仓库输出副本执行，安装目录源文件保持只读。

## 2. UnityFS v8 容器结构与实测

- `lib/unityfs_codec.py` 解析 UnityFS 头、压缩的 BlocksInfo、16 字节 block hash、block 记录、DirectoryInfo 和各压缩数据块；支持 None/LZMA/LZ4/LZ4HC（LZ4HC 使用同格式 raw LZ4 block 编码）。
- 0x0243 的低 6 位为 3（LZ4HC）；format>=7 会先将 header 末尾对齐到 16 字节，0x0200（BlockInfoNeedPaddingAtStart）再将 BlocksInfo 后的数据块起点对齐到 16 字节。若只将 info 长度直接加到 info 偏移，会错读 15 字节 padding；本实现按 `align16(info_offset + info_size)` 取 data 起点。
- 实测 `CAB-e5fc96f80d62dcd1dc7df6a5cd21a4a4` 所在 `ui-styles_assets_.bundle`：format=8，header flags=0x0243，header 结束偏移=57，BlocksInfo offset=64、压缩/解压尺寸=65/91，对齐后数据 offset=144；1 个 data block，CAB=CAB-e5fc96f80d62dcd1dc7df6a5cd21a4a4，size=4588。
- DirectoryInfo 的 offset/size 作用于连接后的未压缩块流；`.resS`/`.resource` 是同一目录表下独立 CAB 区段，可由 Texture2D/AudioClip 的 stream path 与 offset/size 交叉验证。

## 3. SerializedFile v22 / TypeTree 与对象树

- 样本 CAB `CAB-e5fc96f80d62dcd1dc7df6a5cd21a4a4`：长度 4588；SerializedFile version=22，Unity=`6000.3.18f1-custom`，platform=19，endian=little，v22 header=48 bytes，metadata size=3977，dataOffset=4032；metadata parser 消耗 3977 bytes，与声明大小完全相等。
- 该 CAB 解析出 2 个类型、2 个对象、1 个 ScriptType、1 个 External、0 个 ReferenceType。对象记录：[(1, 142, 0, 260, 4032), (8390209347735627751, 114, 272, 284, 4304)]。
- v22 header 中 metadata_size/file_size/dataOffset/unknown 分别由偏移 0x14/0x18/0x20/0x28 的大端数值给出；metadata 内容由 endian byte 决定字节序。ObjectInfo 按 4 字节对齐后读取 pathID(i64)、byteStart(u64)、byteSize(u32)、typeIndex(i32)。
- TypeTree v19+ node record 为 32 字节 (`hBBIIiiiQ`)；v21+ SerializedType 末尾依类型追加 dependency 数组（reference type 则追加类名/namespace/assembly）；脚本索引、外部 GUID/path 和 Unity common strings 均被解析。
- TypeTree 解码器递归解释 primitive、对齐字符串、数组/映射、TypelessData 和普通结构。所有 8 个 UI style CAB、背景贴图 CAB、audio CAB 对象均逐对象成功解码，没有 `decode_error`。

## 4. UI Styles / StyleSheet 数据

- 共读取 8 个 `ui-styles_assets_*.bundle`：对象合计 153；classID 分布 `{'142': 8, '114': 81, '28': 60, '21': 2, '128': 2}`；其中 81 个 object 的 TypeTree 解出 StyleSheet 字段或 stylesheet config 字段。
- `ui-styles_assets_common.bundle` 的 `SIStyles` classID=114 对象：m_Rules=632、floats=1108、dimensions=1086、colors=343、strings=642、assets=6、imports=2；`m_ImportedWithErrors=0`、warnings=1。
- 同 CAB 中解出 `UnityDefaultRuntimeTheme`，以及 Font classID=128 的 `NotInter-Regular`；样本 `ui-styles_assets_.bundle` 中 config 对象名为 `MatchWCCompetitionStylesheetConfig`，字段树包含 `m_binding` 和 `m_stylesheetData`，均有具体数组/StyleSheetRef 值。
- 已解出 StyleSheet/config 名称样本：MatchWCCompetitionStylesheetConfig, FMControllerIconsIOS_1x, FMControllerIconsPC_1x, FMControllerIconsPlaystation_1x, FMCImages_1x, FMControllerIconsNintendo_1x, FMImages_1x, FMControllerIconsXbox_1x, FMCImages_2x, FMImages_2x, FMControllerIconsIOS_2x, FMControllerIconsNintendo_2x, FMControllerIconsXbox_2x, FMControllerIconsPC_2x, FMControllerIconsPlaystation_2x, FMControllerIconsIOS_3x, FMControllerIconsPC_3x, FMControllerIconsXbox_3x, FMCImages_3x, FMImages_3x, FMControllerIconsPlaystation_3x, FMControllerIconsNintendo_3x, FMImages_4x, FMControllerIconsNintendo_4x。对象表、类型树字段、pathID、payload SHA256 和核心数组计数详见 `ui_styles_objects_dump.json`。

## 5. 背景贴图与音频样本

- 全部 6 个 `ui-backgrounds_assets_*.bundle` 共解析 153 个对象：Texture2D=147，Sprite(classID=213)=0；所有 TypeTree 均成功。代表 `ui-backgrounds_assets_.bundle` 的 CAB `CAB-d4dfddb366121e50e6f91feb55a21597` 中有 46 个对象、45 个 Texture2D。首个纹理 `fm27_skin_uefa-womens-champions league` 解出 3840×2160、format=10；inline image data 长度为 0，外置到 `CAB-d4dfddb366121e50e6f91feb55a21597.resS`，offset=0、size=4147200，范围校验通过。

- `audio_assets_all.bundle`：CAB `CAB-4872e92357ef4a1a3d0e31ec6ba1d7bc` 含 370 个对象，其中 AudioClip classID=83 有 205 个；所有 StreamedResource 的 offset+size 均不越过 `CAB-4872e92357ef4a1a3d0e31ec6ba1d7bc.resource`（48512160 bytes）。样本：`FM_crowd_boos_strong`，offset=0，size=317888。

## 6. 修改对象 → UnityFS LZ4 重打包 → 读回闭环

- 内存中仅将 pathID=8390209347735627751 的 MonoBehaviour `m_Name` 从 `MatchWCCompetitionStylesheetConfig` 改为 `MatchWCCompetitionStylesheetConfiG`：CAB 固定长度 4588 bytes，仅 CAB offset 0x1111 一个字节改变。
- 通过纯 Python LZ4 block encoder 按原 block 分块重压缩，输出 `tracks/t10_unityfs_repack/out/t10_repacked_style_probe.bundle`；再解析整个输出 UnityFS 和 SerializedFile，读回 CAB 与修改后的内存 CAB 逐字节相等。
- 读回对象表仍为 2 个，pathID/classID/byteStart/byteSize 全部一致；变更对象仅有 1 byte 差异、解码名称为 `MatchWCCompetitionStylesheetConfiG`，另一个 AssetBundle 对象 payload 完全未变。源文件未被写入。闭环证据见 `repack_closure.json`。

## 7. 自检与文件

- LZ4 raw block 编解码自测输入长度：`[0, 1, 10000, 102400, 12000, 8100]`，均精确 round-trip。
- `py -V:3.12 -B scripts/t10_verify.py --selftest`：全部断言通过。
- 产物：`lib/unityfs_codec.py`、`scripts/t10_verify.py`、`out/unityfs_serialized_spec.json`、`out/ui_styles_objects_dump.json`、`out/repack_closure.json`、`out/t10_repacked_style_probe.bundle`。

## 8. 解析边界

- 本次深解析实测 UnityFS v8、flags=0x0243 与 Unity SerializedFile v22（Unity 6000.3.18f1）；TypeTree value decoder 针对上述真实 assets 做了逐对象验证。代码对 UnityFS 6–8 和 CAB 版本 9–30 保留通用结构分支，但旧式非 blob TypeTree（v<12 且非 v10）明确报 unsupported，不宣称对所有历史 Unity 序列化版本完全覆盖。
- 本次样本无 CRC：block hash 原样保留（测试样本为零值）；LZ4HC 是压缩器选择，LZ4 block 编码格式相同。本次重新压缩后文件大小可与原包不同，验证依据是完整容器重读、CAB 字节精确相等、对象表/对象 payload 级断言，而不是压缩字节相等。
