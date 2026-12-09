# T04 — FM27 Unity Addressables 资产与 sianim 动画系统深度分析报告

## 1. 范围与方法

- 严格只读源目录：`<steam-lib>\steamapps\common\Football Manager 27`。
- 扫描根：`fm_Data/StreamingAssets/aa/StandaloneWindows64/`、`fm_Data/StreamingAssets/AddrData/`、`fm_Data/StreamingAssets/aa/`。
- 纯 Python 离线解析：UnityFS 头、blocksInfo、CAB 目录、catalog 二进制字符串层、settings.json、sianim 全量 JSON/XML/二进制头部。
- 未启动游戏、未联网、未使用外部解包器；LZ4 block 解压为脚本内约 30 行纯 Python 实现。

## 2. Unity Addressables Bundle 全量测绘

- Bundle 总数：**813**，总字节数：**6,201,379,470**。
- 全部 UnityFS format：`{'8': 813}`。
- Unity target 分布：`{'6000.3.18f1-custom': 585, '6000.3.18f1': 228}`。
- 压缩分布：`{'LZ4HC': 813}`；flags 分布：`{'0x0243': 813}`。
- CAB 条目总数：**1318**；数据块总数：**88312**。
- 头布局证据（示例 `aa/StandaloneWindows64/art-characters-3d_assets_all.bundle`）：
  - offset 0x00: ASCII `UnityFS\0`；offset 0x08: big-endian u32 `0x00000008`（format 8）。
  - offset 0x0C/0x11: C 字符串 `5.x.x` / `6000.3.18f1-custom`。
  - strings 结束于 offset 0x25(37)；随后 20 字节为 `file_size(Q), compressed_size(I), uncompressed_size(I), flags(I)`。
  - flags `0x243`：低 6 位 `3`=LZ4HC，`0x200`=blocksInfo 头后 16 字节对齐；blocksInfo 起点 offset 0x40(64)。
  - blocksInfo 解压后布局：16 字节 block_hash + u32 block_count + N×10 字节 block 记录 + u32 CAB count + 每项 20 字节头 + NUL 结尾 CAB 名。
  - 该 bundle：1 个数据块、1 个 CAB `CAB-2ca3c4197c7b5f824d0b7d18be6e1fe9`，脚本校验 consumed=91 == uncompressed_size=91。

### 2.1 领域分类统计

| 分类 | bundle 数 | 字节数 | 子类计数 |
|---|---:|---:|---|
| 角色/球衣 | 276 | 1,916,586,268 | characters:276 |
| AddrData 授权资产包 | 228 | 1,771,876,600 | adboards(广告牌):1, balls(比赛用球):2, club(俱乐部标识):41, comp(赛事标识):35, kits2d(2D球衣):49, kits3d(3D球衣):43, other:18, players(球员模型/头像):38, portraits(球员头像):1 |
| 光照/环境 | 60 | 783,252,545 | lighting-environment:60 |
| 其他 | 77 | 515,173,750 | other:77 |
| 过场动画/场景 | 19 | 355,457,734 | cutscene-scene:19 |
| 球场/草皮 | 17 | 352,302,303 | stadium-pitch:17 |
| UI/皮肤 | 67 | 204,445,092 | ui:67 |
| 奖杯 | 1 | 155,753,362 | trophies:1 |
| 观众 | 6 | 90,761,256 | crowd:6 |
| 音频 | 1 | 45,581,448 | audio:1 |
| 着色器 | 54 | 10,087,462 | shaders:54 |
| 游戏模块 | 7 | 101,650 | gamemodules:7 |

### 2.2 体积 Top 10

| 路径 | 分类 | 字节 | Unity target | CAB 数 |
|---|---|---:|---|---:|
| `aa/StandaloneWindows64/art-environments-cityassets_assets_all.bundle` | 光照/环境/lighting-environment | 193,123,394 | 6000.3.18f1-custom | 2 |
| `aa/StandaloneWindows64/art-props-trophies_assets_all.bundle` | 奖杯/trophies | 155,753,362 | 6000.3.18f1-custom | 2 |
| `aa/StandaloneWindows64/art-props-stadiums_assets_common.bundle` | 球场/草皮/stadium-pitch | 135,251,591 | 6000.3.18f1-custom | 2 |
| `AddrData/portraits_assets_all.bundle` | AddrData 授权资产包/portraits(球员头像) | 115,125,650 | 6000.3.18f1 | 2 |
| `AddrData/players-jpn_assets_all.bundle` | AddrData 授权资产包/players(球员模型/头像) | 108,868,843 | 6000.3.18f1 | 2 |
| `aa/StandaloneWindows64/art-characters-female-outfits_assets_assets_art_materials_characters_female_clothes_manager.bundle` | 角色/球衣/characters | 105,089,942 | 6000.3.18f1-custom | 2 |
| `AddrData/players-eng_efl_assets_all.bundle` | AddrData 授权资产包/players(球员模型/头像) | 104,403,063 | 6000.3.18f1 | 2 |
| `aa/StandaloneWindows64/art-environments-tiles_assets_stadiums.bundle` | 球场/草皮/stadium-pitch | 92,238,545 | 6000.3.18f1-custom | 2 |
| `aa/StandaloneWindows64/match-crowd_assets_assets_data_match_crowd_fm27_runtime.bundle` | 观众/crowd | 90,282,689 | 6000.3.18f1-custom | 2 |
| `aa/StandaloneWindows64/match-cutscenes_assets_all.bundle` | 过场动画/场景/cutscene-scene | 89,772,324 | 6000.3.18f1-custom | 2 |

## 3. Addressables Catalog 与 Key→Bundle 映射

- `catalog.bin`：3,315,302 字节；magic hex `4289e30d`；version u32 `2`；offset table count `36`（起始 offset 12）。
- `catalog.hash`：ASCII `bc824c385acb3bc352c9e5844c19aadc`（32 字节文件）。
- `settings.json`：Addressables `2.7.0`；buildTarget `StandaloneWindows64`；local catalog in bundle=`False`；disable catalog update on start=`False`。
- 字符串层：`RuntimePath` 引用 537 处；`32hex.bundle` 形式 hashed 引用 647 处，唯一 key stem 553 个；其中可与本地 bundle 文件名匹配 585 处。
- 关键 Key 模式摘要（均来自 catalog.bin 中可定位的 32hex.bundle 字符串，括号为字节 offset）：
  - **UI/皮肤**：`ui-backgrounds_assets_` @ 395332 → `ui-backgrounds_assets__870b84035ab93724e5609073d4f00b58.bundle` → local `aa/StandaloneWindows64/ui-backgrounds_assets_.bundle`; `ui-backgrounds_assets_1x` @ 395600 → `ui-backgrounds_assets_1x_e44c5e595b8f993d3d42589715321904.bundle` → local `aa/StandaloneWindows64/ui-backgrounds_assets_1x.bundle`; `ui-backgrounds_assets_2x` @ 395872 → `ui-backgrounds_assets_2x_02906b70c06fc1a081344add57705cea.bundle` → local `aa/StandaloneWindows64/ui-backgrounds_assets_2x.bundle`; `ui-backgrounds_assets_3x` @ 396144 → `ui-backgrounds_assets_3x_2f58b9c188ff38ac8b8184e665a8f93d.bundle` → local `aa/StandaloneWindows64/ui-backgrounds_assets_3x.bundle`
  - **光照/环境**：`art-environments-buildings_assets_all` @ 334232 → `art-environments-buildings_assets_all_085a251af6c4e02572ddb4dd8831e5c1.bundle` → local `aa/StandaloneWindows64/art-environments-buildings_assets_all.bundle`; `art-environments-cityassets_assets_all` @ 334530 → `art-environments-cityassets_assets_all_341dd003f87217e57cce7abf206b288f.bundle` → local `aa/StandaloneWindows64/art-environments-cityassets_assets_all.bundle`; `art-environments-modularkit_assets_all` @ 334830 → `art-environments-modularkit_assets_all_2327062229ef9a1da978061f0d20c11b.bundle` → local `aa/StandaloneWindows64/art-environments-modularkit_assets_all.bundle`; `art-environments-tiles_assets_` @ 335130 → `art-environments-tiles_assets__b0ca80822e7ab183668cf6fa501157ea.bundle` → local `aa/StandaloneWindows64/art-environments-tiles_assets_.bundle`
  - **其他**：`art-common_assets_all` @ 328412 → `art-common_assets_all_fd35df6b16af5978a004793b66fcb9a5.bundle` → local `aa/StandaloneWindows64/art-common_assets_all.bundle`; `1990-2010` @ 328678 → `1990-2010_190cf36e45c6f8b9d1d07f545adbfca0.bundle` → local `aa/StandaloneWindows64/art-environments-ambientocclusionmaps_assets_0-5k/1990-2010.bundle`; `2010-present` @ 329058 → `2010-present_e4eb9a0bfcdb53996d203b12da6840b1.bundle` → local `aa/StandaloneWindows64/art-environments-ambientocclusionmaps_assets_0-5k/2010-present.bundle`; `pre-1990` @ 329245 → `pre-1990_cce8a86ba458a0d9d8a49d5a74e8848b.bundle` → local `aa/StandaloneWindows64/art-environments-ambientocclusionmaps_assets_0-5k/pre-1990.bundle`
  - **奖杯**：`art-props-trophies_assets_all` @ 357732 → `art-props-trophies_assets_all_f4325e02b25288ffc80f56ce6ad5881a.bundle` → local `aa/StandaloneWindows64/art-props-trophies_assets_all.bundle`
  - **游戏模块**：`gamemodules_assets_` @ 360462 → `gamemodules_assets__650fe703bc9e92c04aa8d1e3bf8f4275.bundle` → local `aa/StandaloneWindows64/gamemodules_assets_.bundle`; `gamemodules_assets_gameworld` @ 360724 → `gamemodules_assets_gameworld_492a8ce11fabc416df54867c36a9a7fe.bundle` → local `aa/StandaloneWindows64/gamemodules_assets_gameworld.bundle`; `gamemodules_assets_gameworldintro` @ 361004 → `gamemodules_assets_gameworldintro_a4ca2a70e8927b8795c7663f64b79226.bundle` → local `aa/StandaloneWindows64/gamemodules_assets_gameworldintro.bundle`; `gamemodules_assets_gameworldintromatch` @ 361294 → `gamemodules_assets_gameworldintromatch_3eb5443691722fd5e8d7087717a0ad1c.bundle` → local `aa/StandaloneWindows64/gamemodules_assets_gameworldintromatch.bundle`
  - **球场/草皮**：`art-environments-tiles_assets_changingroomsstadiums` @ 335724 → `art-environments-tiles_assets_changingroomsstadiums_90d0a9668f5c956f1c6814a34d486384.bundle` → local `aa/StandaloneWindows64/art-environments-tiles_assets_changingroomsstadiums.bundle`; `art-environments-tiles_assets_stadiums` @ 336346 → `art-environments-tiles_assets_stadiums_dadfa408fbd1b89f0a5fdd26c06a8af0.bundle` → local `aa/StandaloneWindows64/art-environments-tiles_assets_stadiums.bundle`; `art-props-stadiums_assets_` @ 356874 → `art-props-stadiums_assets__fc8220fb527887cdc00b29365870608e.bundle` → local `aa/StandaloneWindows64/art-props-stadiums_assets_.bundle`; `art-props-stadiums_assets_common` @ 357150 → `art-props-stadiums_assets_common_042e1e7a246c08d3b173a3911cb79810.bundle` → local `aa/StandaloneWindows64/art-props-stadiums_assets_common.bundle`
  - **着色器**：`shaders_assets_adboard` @ 368886 → `shaders_assets_adboard_284e453904c0bfaf9fb7eab0142e100d.bundle` → local `aa/StandaloneWindows64/shaders_assets_adboard.bundle`; `shaders_assets_animskinnedarrayed` @ 369154 → `shaders_assets_animskinnedarrayed_bb6cf63fd8ffc1510a665ebf99444eeb.bundle` → local `aa/StandaloneWindows64/shaders_assets_animskinnedarrayed.bundle`; `shaders_assets_animskinnedhair` @ 369444 → `shaders_assets_animskinnedhair_222a46eec45977a1edc8706a349f6791.bundle` → local `aa/StandaloneWindows64/shaders_assets_animskinnedhair.bundle`; `shaders_assets_ball2d` @ 369728 → `shaders_assets_ball2d_19579bebed87cd28f1d86fa4c2779896.bundle` → local `aa/StandaloneWindows64/shaders_assets_ball2d.bundle`
  - **观众**：`match-crowd_assets_assets_data_match_crowd_fm27_runtime` @ 363510 → `match-crowd_assets_assets_data_match_crowd_fm27_runtime_f45c9cb749d3a617793a1cf0bec42dfa.bundle` → local `aa/StandaloneWindows64/match-crowd_assets_assets_data_match_crowd_fm27_runtime.bundle`; `shaders_assets_crowdcomputeshader` @ 373376 → `shaders_assets_crowdcomputeshader_2c2ea29499ad53b747c152c2295853ad.bundle` → local `aa/StandaloneWindows64/shaders_assets_crowdcomputeshader.bundle`; `shaders_assets_crowdpeopledirectinstanced` @ 373666 → `shaders_assets_crowdpeopledirectinstanced_be89679e4e11a36df6e4ab7c02ec5391.bundle` → local `aa/StandaloneWindows64/shaders_assets_crowdpeopledirectinstanced.bundle`; `shaders_assets_crowdpeopleindirectinstanced` @ 373972 → `shaders_assets_crowdpeopleindirectinstanced_f2b606b9a7a91be1989010bcbcc7b0d8.bundle` → local `aa/StandaloneWindows64/shaders_assets_crowdpeopleindirectinstanced.bundle`
  - **角色/球衣**：`art-characters_assets_` @ 233537 → `art-characters_assets__8dd53d99a49494275f2b69676f401208.bundle` → local `aa/StandaloneWindows64/art-characters_assets_.bundle`; `art-characters_assets_common` @ 233914 → `art-characters_assets_common_2cfc16566dd6c394aa45a4a6f46714fb.bundle` → local `aa/StandaloneWindows64/art-characters_assets_common.bundle`; `art-characters_assets_female` @ 234194 → `art-characters_assets_female_e697f414d535a4957f20eabf07026fab.bundle` → local `aa/StandaloneWindows64/art-characters_assets_female.bundle`; `art-characters_assets_male` @ 234474 → `art-characters_assets_male_6cea658f6d8b14b8e9e4a6ed5745708b.bundle` → local `aa/StandaloneWindows64/art-characters_assets_male.bundle`
  - **过场动画/场景**：`art-props-electricals_assets_changingroomscutscenes` @ 353836 → `art-props-electricals_assets_changingroomscutscenes_54e6a411af0f0da3aa2498bc13ef382f.bundle` → local `aa/StandaloneWindows64/art-props-electricals_assets_changingroomscutscenes.bundle`; `art-props-electricals_assets_cutscenes` @ 354456 → `art-props-electricals_assets_cutscenes_42c83ad364eb859424a498c7eb8c80a1.bundle` → local `aa/StandaloneWindows64/art-props-electricals_assets_cutscenes.bundle`; `art-props-sportsaccessories_assets_changingroomscutscenes` @ 356536 → `art-props-sportsaccessories_assets_changingroomscutscenes_743aa17383e00452a27a16e19d81dd32.bundle` → local `aa/StandaloneWindows64/art-props-sportsaccessories_assets_changingroomscutscenes.bundle`; `match-cutscenes_assets_all` @ 363844 → `match-cutscenes_assets_all_92e5ad29a7749ed930718c7b76051b54.bundle` → local `aa/StandaloneWindows64/match-cutscenes_assets_all.bundle`
  - **音频**：`audio_assets_all` @ 358864 → `audio_assets_all_f8ab975dc13cc7f9f49f5e6c8f49d614.bundle` → local `aa/StandaloneWindows64/audio_assets_all.bundle`
- 例：`ui-styles_assets__3d385c702502625f452ad3ea9f6a8530.bundle` @ offset 407984，去掉末尾 32hex 后 key stem 为 `ui-styles_assets_`，与本地 `aa/StandaloneWindows64/ui-styles_assets_.bundle` 对应。
- 例：`art-props-trophies_assets_all_f4325e02b25288ffc80f56ce6ad5881a.bundle` @ offset 357742，key stem `art-props-trophies_assets_all`，对应本地奖杯 bundle。
- AddrData：本地扫描到 228 个 bundle（包括 portraits/players-*/kits2d-*/kits3d-*/adboards），但 catalog.bin 中 `AddrData`=False、`portraits_assets`=False、`players-`=False、`kits2d-`=False。
- aa/catalog.bin 中未出现 AddrData/portraits_assets/players-/kits2d- 字符串；AddrData 的 228 个 bundle 由游戏侧独立加载逻辑管理，本静态扫描只能给出本地文件名 key 模式，不能声称 catalog 内存在对应 Key。 本地 key 模式样例：`_unitybuiltinassets`, `adboards_assets_all`, `balls2d_assets_all`, `balls3d_assets_all`, `catalog_info_assets_all`, `club-arg_assets_all`。

## 4. CRC / Hash 校验与 Modding 可行性

- 全量 813 个 UnityFS 头均无 CRC 字段；blocksInfo 16 字节 block_hash 非零数量 = **0**。
- catalog.bin 字符串层 `crc`/`crc32` 字段名出现次数 = **0**；`settings.json` 顶层显式 CRC 开关 = `False`。
- `catalog.hash` 不匹配 catalog.bin 的标准摘要：MD5 `a3ef1f2c9f93e4c22407eef397e6d254`、SHA1 `d884d464f9a2f39a9b51b33afc26b5f7562decd1`、SHA256 `bbd96d1b55378db1e6ec85f8e5ea4fd69931924304e4019e4bbeb7cf131edd8b`。
- 结论：settings.json 与 catalog.bin 未发现显式 CRC 开关或 CRC 字段；catalog.hash 的 32 位十六进制值不等于 catalog.bin 的 MD5/SHA1/SHA256/BLAKE2b。catalog.bin 中的 32hex.bundle 名称与 RuntimePath 引用构成 Addressables 内容哈希/缓存键。UnityFS 头无 CRC 字段，blocksInfo 的 16 字节 block_hash 在本样本中均为零。
- 推荐替换路径：
  1. 静态读取目标 bundle 的 UnityFS 头与 blocksInfo，确认 Unity 版本、compression_code 与 CAB 清单。
  2. 在仓库内制作同结构 UnityFS（format=8、flags=0x243、blocksInfo 16 字节对齐、LZ4HC 块）。
  3. 保持 CAB 名称/内部 asset path 与 Addressables Key 一致，避免破坏 catalog 中的 key→bundle 索引。
  4. 若仅本地替换同名 bundle 且未启用显式 CRC，可优先验证运行时加载；若涉及 catalog.hash/内容哈希，需同步更新 catalog.bin 与 catalog.hash。
  5. sianim JSON 为明文 UTF-8，可直接编辑；修改骨骼数量/名称必须同步 Unity 侧 Avatar/skinning，单纯改权重风险较低。
- 风险：catalog.bin 为 Unity Addressables 二进制序列化格式，完整重建需要 Unity 编辑器或等价序列化器；本工具只做静态映射摘要。；AddrData 的 players/kits/portraits bundle 与授权/地区强绑定，替换可能影响版权与地区加载逻辑。；sianim 的 .cat/.amd 为二进制动画缓存，未发现公开字段文档，本工具只记录头部与大小，不宣称可安全改写。

## 5. sianim 动作 / 骨骼 / 表情系统

- 文件总数 71：JSON 62、XML 1、二进制 8。
- schema 数 **44**；feature_count 分布 `{16: 44}`；fallback_cost_threshold 取值 `[150.0]`。
- schema 文件的顶层键仅见 features 与可选 fallback_cost_threshold；未发现时间戳/帧号/事件触发点字段。动作事件由 schema 文件名标识，16 个命名特征的权重向量用于动作匹配代价计算。
- 事件族计数：celebrate:1, drop:1, elbow:1, get:7, gk:10, handball:1, header:2, hold:1, jump:1, kick:7, linesman:1, picking:1, place:1, referee:2, sit:1, tackle:5, throw:1
- 典型 schema：`schemas/kick_skill_flair.json`，16 个特征；`Root Position Direction` weight=6.514301776885986、`Ball Outgoing Direction` weight=1.545046329498291、`fallback_cost_threshold=150.0`。
- 参数与事件字段：每个 schema 记录 `parameter_count`、`parameter_ranges`（`feature_weight` 与可选 `fallback_cost_threshold`）；显式 `event_trigger_points` 全为空，字段清单见 `sianim_catalog.json` 的 `schemas.parameter_schema`。
- JSON 字段总清单唯一键 50 个；BlendShape 命名字段 0 个。sianim JSON 中未发现名为 BlendShape/blend_shape 的字段；更精细的面部控制通过 manager_facialexpressions 骨骼层级实现。
### 5.1 男女 / 角色骨骼与表情对比

| 角色 | 男性骨骼数 | 女性骨骼数 | 骨骼名集合相同 | 男性面部骨 | 女性面部骨 |
|---|---:|---:|---|---:|---:|
| skeleton.json | 91 | 91 | True | 7 | 7 |
| player_m.json | 86 | 86 | True | 7 | 7 |
| manager_m.json | 98 | 98 | True | 15 | 15 |
| manager_facialexpressions_m.json | 126 | 126 | True | 43 | 43 |
| crowd.json | 30 | 30 | True | 0 | 0 |
- 角色层级：`crowd` 30 骨（无面部骨）；`player_*` 86 骨（7 面部骨）；`manager_*` 98 骨（15 面部骨）；`manager_facialexpressions_*` 126 骨（43 面部骨，含 brow/mouth/cheek/jaw 链）。
- 体型参数：男性 `skeleton.json` height=1.7699999809265137、weight=72.0；女性 height=1.6899999380111694、weight=65.0；男女骨骼名集合一致，差异集中在 bind_transform/体型参数而非关节数量。
- `manager_facialexpressions_*` 额外包含 `ik_contact_nodes`：hips/left_foot/left_hand/right_foot/right_hand（5 项）。
- dev UI 数据 8 份，全部为 `ball_contact_nodes` 的恢复系数/质量分数；dev_ui JSON 仅含 ball_contact_nodes 的恢复系数与质量分数，供开发 UI 调参。
- 二进制动画缓存：`animations/locomotion_male.cat` 35,442,004 字节、`locomotion_female.cat` 29,717,081 字节、`pack.cat` 29,805,693 字节，头部 magic `CAT\0`；`.amd` 首字节 `0x04`。本工具仅记录头部，不推断内部帧结构。

## 6. 交付物与自校验

- `tracks/t04_assets_sianim/out/bundles_catalog.json`：全量 bundle、分类统计、UnityFS 头/块/CAB 清单。
- `tracks/t04_assets_sianim/out/sianim_catalog.json`：全量 schema、骨骼/表情对比、dev_ui 与二进制头部。
- `tracks/t04_assets_sianim/out/modding_feasibility.json`：CRC/hash、catalog 结构、可替换资产与工作流。
- `scripts/t04_verify.py --selftest`：重新解析全部 bundle 与 sianim JSON，核对输出文件，RC=0。
