# T02：FM27 物理、比赛事件、战术与 xG 静态分析报告

> 范围：只读取安装目录中的 `shared/data/simatch.fmf`，离线解包；没有启动游戏/编辑器，也没有联网。
> 结论按证据分层：XML 和 JSB 已解析；`.bta`、`.tac`、`.stra` 对未能闭合的字段仅报告实测字节结构，不编造物理量或角色 ID 语义。

## 1. 来源与完整性

- 源文件：`<steam-lib>\steamapps\common\Football Manager 27\shared\data\simatch.fmf`，大小 `1,346,521` 字节，SHA-256 `6fc7b8a856b08d485d90a4287340a02324e39921415d38d3a1c38d80ae05c745`。
- `afe_codec.Archive` 成功解析 FMF v8 目录与所有成员；把未修改成员重新组装后，与源 FMF 完全相同（`diff=0`）。
- `simatch/physics/` 共 2 项，`events/` 共 2 项；`tactics/` 共 90 个 `.tac`、11 个 `.stra` 和 1 个 `styles.xml`。
- 预期进球目录共 199 项：实际是 **198 个 `.jsb` + 1 个 `config.xml`**，不是 199 个 `.jsb`。自检按实际 199 项核实，并逐一解析 198 个 JSB。

## 2. Physics 与比赛事件

### 2.1 `simatch/physics/`

- `config.xml`（归档成员偏移 `1195437`，223 字节）只提供资源目录选项：`[{'tag': 'boolean', 'id': 'store_resource_list', 'value': 'true'}, {'tag': 'boolean', 'id': 'preload', 'value': 'false'}]`。其中没有球速、质量、摩擦、空气阻力或弹跳系数。
- `ball/ball_physics_22_0_5_0.bta`：3,277,236 字节，SHA-256 `d3e9510f8b84fb04a2714a8a8659d7fcd9e60ddbb9693d9e8c91c6b26a83b745`，256 种字节值，熵 `7.440508` bit/byte。开头 64 字节为 `0908000016000104c80a19000000000a000000000000001900000032000000c201000008c80a1908805c150585e054018a24950156a8140261dc94026d9c1403`。
- BTA 未发现可识别的语义字符串，是高熵二进制数据。偏移 0..32 的 little-endian u32 和“去掉 36 字节后可被 8 整除”只是原始/算术观察；没有证据把这些值映射到具体 header、维度、物理参数或单位。因此不能据此声称可精确调整球速/阻力/弹跳。
- 可验证的可调面：该 FMF 暴露了 BTA 资源本身的替换入口（资源文件级）；其内部字段、索引、量纲和安全重建规则尚未解出，**不应做字段级修改**。XML 的 `preload`/`store_resource_list` 是资源加载设置，不是物理常数。

### 2.2 `simatch/events/`

- `match_events.xml`：4,440,869 字节，解析出 1237 个事件，ID 连续为 0..1236 且无重复；事件变体数分布 `{'0': 164, '1': 130, '2': 148, '3': 168, '4': 132, '5': 78, '6': 75, '7': 32, '8': 44, '9': 30, '10': 32, '11': 32, '12': 32, '13': 23, '14': 18, '15': 25, '16': 22, '17': 16, '18': 8, '19': 13, '20': 7, '21': 1, '22': 2, '23': 1, '24': 3, '25': 1}`。字段计数 `{'dely': 6466, 'game': 4687, 'lgam': 1779, 'lrpy': 355, 'prob': 6466, 'rply': 4815}`。
- 每个变体里可见字段主要是 `game/rply/lgam/lrpy` 翻译文本、`prob` 和 `dely`。`prob` 取值计数 `{'0': 19, '1': 1, '4': 1, '5': 2, '10': 5860, '13': 16, '15': 17, '20': 122, '25': 10, '26': 3, '30': 218, '40': 144, '50': 14, '60': 1, '80': 1, '100': 31, '250': 5, '1000': 1}`；`dely` 取值计数 `{'0': 19, '2': 436, '3': 3695, '4': 907, '5': 115, '6': 479, '8': 481, '9': 20, '10': 27, '12': 253, '15': 10, '16': 5, '18': 15, '20': 2, '24': 2}`。这些是事件资源中的显示/选择参数；仅凭 XML 不能把它们解释为裁判犯规阈值或引擎决策条件。JSON 中保存全部 1,237 个 ID 和所有变体值。
- `match_sounds.cfg`：186 条、每行 6 列（ID、WAV 基名、循环、类型、chance、预缓存）。类型码为 `{0: 'MST_BACKGROUND', 1: 'MST_CROWD', 2: 'MST_PITCH_EVENT', 3: 'MST_REF_EVENTS', 4: 'MST_OPP_CROWD', 5: 'MST_BACKGROUND_OPP_CROWD'}`；chance 注释说明仅在同 ID 有多个候选音效时影响抽取。它是音效混音/选取配置，不是比赛事件物理规则。

## 3. `.tac` / `.stra` 与双阵型

- 所有 `.tac` 均以字节 `03 01 63 61 74 2e`（`\x03\x01cat.`）开头，大小范围 1849–3691 字节；11 个 `.stra` 以 `03 01 72 74 73 2e`（`\x03\x01rts.`）开头。每个原始成员都记录在 `tac_format_spec.json`，含长度、哈希、前缀 hex 及可打印字符串偏移。
- 官方战术文件名提供 `IP 阵型 _ OOP 阵型` 标签。下列摘要的两种阵型名是从文件名解析，不是从二进制角色阵列推断；90 个文件、10 个风格目录，每个目录序号 1..9 均覆盖。`.tac` 中观察到 `D\x00` token 数分布 `{23: 45, 24: 36, 27: 9}`；spec 按文件保存偏移，但不将该 token 命名为已确认的语义记录分隔符。
- `styles.xml` 有战术风格 ID、属性/倾向 min/max 和 preferred-role 数字 ID，可作为已验证的风格模板数据；角色 ID 的含义仍依赖外部枚举/字典，不从数字臆测。
- 格式边界：当前证据支持识别签名、长度、原始数据及字符串片段，但没有闭合 `.tac` / `.stra` 二进制 schema。没有证明角色/职责、球队指令或定位球编码字段，也没有做“解析后重建”往返。FMF 容器整体重组 `diff=0` 不等于 TAC 内层语义解码成功。精确 mod 面目前仅确认资源级替换；不可据本报告宣称单独改角色/定位球一定有效。

### 官方双阵型战术清单

| 风格目录 | 文件序号 | 有球阵型（文件名） | 无球阵型（文件名） | 字节 |
|---|---:|---|---|---:|
| catenaccio | 1 | 5-2-3 DM Wide | 5-2-3 DM Wide | 2362 |
| catenaccio | 2 | 5-2-3 DM Wide | 5-2-2-1 DM AM | 2481 |
| catenaccio | 3 | 5-2-3 DM Wide | 4-3-3 DM Wide | 2674 |
| catenaccio | 4 | 5-2-1-2 DM AM | 5-2-1-2 DM AM | 2330 |
| catenaccio | 5 | 5-2-1-2 DM AM | 5-3-2 DM WB | 2449 |
| catenaccio | 6 | 5-2-1-2 DM AM | 4-4-2 Diamond Narrow | 2665 |
| catenaccio | 7 | 5-2-2-1 DM AM | 5-2-2-1 DM AM | 2529 |
| catenaccio | 8 | 5-2-2-1 DM AM | 5-2-3 DM Wide | 2601 |
| catenaccio | 9 | 5-2-2-1 DM AM | 4-3-2-1 DM AM Narrow | 2841 |
| control_possession | 1 | 4-3-3 DM Wide | 4-3-3 DM Wide | 2504 |
| control_possession | 2 | 4-3-3 DM Wide | 4-4-2 2DM | 2631 |
| control_possession | 3 | 4-3-3 DM Wide | 4-1-4-1 DM | 2633 |
| control_possession | 4 | 4-2-3-1 DM AM Wide | 4-4-2 2DM | 2473 |
| control_possession | 5 | 4-2-3-1 DM AM Wide | 4-4-1-1 2DM | 2475 |
| control_possession | 6 | 4-2-3-1 DM AM Wide | 4-3-3 DM Wide | 2593 |
| control_possession | 7 | 5-2-3 DM Wide | 5-2-3 DM Wide | 2793 |
| control_possession | 8 | 5-2-3 DM Wide | 5-2-2-1 DM AM | 2881 |
| control_possession | 9 | 5-2-3 DM Wide | 4-3-3 DM Wide | 3095 |
| direct_counter-attack | 1 | 4-4-2 2DM | 4-4-2 2DM | 2183 |
| direct_counter-attack | 2 | 4-4-2 2DM | 4-4-1-1 2DM | 2214 |
| direct_counter-attack | 3 | 4-4-2 2DM | 5-3-2 DM WB | 2471 |
| direct_counter-attack | 4 | 4-3-3 DM Wide | 4-3-3 DM Wide | 2366 |
| direct_counter-attack | 5 | 4-3-3 DM Wide | 4-4-2 2DM | 2463 |
| direct_counter-attack | 6 | 4-3-3 DM Wide | 4-1-4-1 DM | 2390 |
| direct_counter-attack | 7 | 5-2-3 DM Wide | 5-2-3 DM Wide | 2414 |
| direct_counter-attack | 8 | 5-2-3 DM Wide | 5-2-2-1 DM AM | 2486 |
| direct_counter-attack | 9 | 5-2-3 DM Wide | 4-3-3 DM Wide | 2703 |
| fluid_counter-attack | 1 | 4-3-3 DM Wide | 4-3-3 DM Wide | 2140 |
| fluid_counter-attack | 2 | 4-3-3 DM Wide | 4-4-2 2DM | 2243 |
| fluid_counter-attack | 3 | 4-3-3 DM Wide | 4-1-4-1 DM | 2260 |
| fluid_counter-attack | 4 | 4-2-3-1 DM AM Wide | 4-4-2 2DM | 2299 |
| fluid_counter-attack | 5 | 4-2-3-1 DM AM Wide | 4-4-1-1 2DM | 2299 |
| fluid_counter-attack | 6 | 4-2-3-1 DM AM Wide | 4-3-3 DM Wide | 2419 |
| fluid_counter-attack | 7 | 5-2-2-1 DM AM | 5-2-2-1 DM AM | 3187 |
| fluid_counter-attack | 8 | 5-2-2-1 DM AM | 5-2-3 DM Wide | 3235 |
| fluid_counter-attack | 9 | 5-2-2-1 DM AM | 4-3-2-1 DM AM Narrow | 3451 |
| gegenpress | 1 | 4-3-3 DM Wide | 4-3-3 DM Wide | 2087 |
| gegenpress | 2 | 4-3-3 DM Wide | 4-4-2 2DM | 2207 |
| gegenpress | 3 | 4-3-3 DM Wide | 4-1-4-1 DM | 2209 |
| gegenpress | 4 | 4-2-3-1 DM AM Wide | 4-4-2 2DM | 2441 |
| gegenpress | 5 | 4-2-3-1 DM AM Wide | 4-4-1-1 2DM | 2443 |
| gegenpress | 6 | 4-2-3-1 DM AM Wide | 4-3-3 DM Wide | 2537 |
| gegenpress | 7 | 4-2-4 DM Wide | 4-4-2 2DM | 2551 |
| gegenpress | 8 | 4-2-4 DM Wide | 4-4-1-1 2DM | 2577 |
| gegenpress | 9 | 4-2-4 DM Wide | 5-3-2 DM WB | 2863 |
| park_the_bus | 1 | 4-4-2 2DM | 4-4-2 2DM | 2884 |
| park_the_bus | 2 | 4-4-2 2DM | 4-4-1-1 2DM | 2915 |
| park_the_bus | 3 | 4-4-2 2DM | 5-3-2 DM WB | 3203 |
| park_the_bus | 4 | 5-2-3 DM Wide | 5-2-3 DM Wide | 3403 |
| park_the_bus | 5 | 5-2-3 DM Wide | 5-2-2-1 DM AM | 3500 |
| park_the_bus | 6 | 5-2-3 DM Wide | 4-3-3 DM Wide | 3691 |
| park_the_bus | 7 | 4-3-3 DM Wide | 4-3-3 DM Wide | 3347 |
| park_the_bus | 8 | 4-3-3 DM Wide | 4-4-2 2DM | 3515 |
| park_the_bus | 9 | 4-3-3 DM Wide | 4-1-4-1 DM | 3539 |
| route_one | 1 | 4-2-4 DM Wide | 4-4-2 2DM | 2114 |
| route_one | 2 | 4-2-4 DM Wide | 4-4-1-1 2DM | 2144 |
| route_one | 3 | 4-2-4 DM Wide | 5-3-2 DM WB | 2385 |
| route_one | 4 | 4-3-3 DM Wide | 4-3-3 DM Wide | 2241 |
| route_one | 5 | 4-3-3 DM Wide | 4-4-2 2DM | 2337 |
| route_one | 6 | 4-3-3 DM Wide | 4-1-4-1 DM | 2360 |
| route_one | 7 | 5-3-2 DM WB | 5-3-2 DM WB | 2608 |
| route_one | 8 | 5-3-2 DM WB | 5-2-1-2 DM AM | 2680 |
| route_one | 9 | 5-3-2 DM WB | 4-4-2 2DM | 2921 |
| tiki-taka | 1 | 4-3-3 DM Wide | 4-3-3 DM Wide | 2727 |
| tiki-taka | 2 | 4-3-3 DM Wide | 4-4-2 2DM | 2847 |
| tiki-taka | 3 | 4-3-3 DM Wide | 4-1-4-1 DM | 2849 |
| tiki-taka | 4 | 4-2-3-1 DM AM Wide | 4-4-2 2DM | 2969 |
| tiki-taka | 5 | 4-2-3-1 DM AM Wide | 4-4-1-1 2DM | 2993 |
| tiki-taka | 6 | 4-2-3-1 DM AM Wide | 4-3-3 DM Wide | 2960 |
| tiki-taka | 7 | 5-2-3 DM Wide | 5-2-3 DM Wide | 3007 |
| tiki-taka | 8 | 5-2-3 DM Wide | 5-2-2-1 DM AM | 3151 |
| tiki-taka | 9 | 5-2-3 DM Wide | 4-3-3 DM Wide | 3319 |
| vertical_tiki-taka | 1 | 4-3-3 DM Wide | 4-3-3 DM Wide | 2450 |
| vertical_tiki-taka | 2 | 4-3-3 DM Wide | 4-4-2 2DM | 2569 |
| vertical_tiki-taka | 3 | 4-3-3 DM Wide | 4-1-4-1 DM | 2569 |
| vertical_tiki-taka | 4 | 4-4-2 Diamond Narrow | 4-4-2 Diamond Narrow | 2481 |
| vertical_tiki-taka | 5 | 4-4-2 Diamond Narrow | 4-3-3 DM Wide | 2577 |
| vertical_tiki-taka | 6 | 4-4-2 Diamond Narrow | 4-4-2 2DM | 2529 |
| vertical_tiki-taka | 7 | 4-2-3-1 DM AM Wide | 4-4-2 2DM | 2762 |
| vertical_tiki-taka | 8 | 4-2-3-1 DM AM Wide | 4-4-1-1 2DM | 2713 |
| vertical_tiki-taka | 9 | 4-2-3-1 DM AM Wide | 4-3-3 DM Wide | 2833 |
| wing_play | 1 | 4-2-4 DM Wide | 4-4-2 2DM | 1849 |
| wing_play | 2 | 4-2-4 DM Wide | 4-4-1-1 2DM | 1872 |
| wing_play | 3 | 4-2-4 DM Wide | 5-3-2 DM WB | 2136 |
| wing_play | 4 | 4-3-3 DM Wide | 4-3-3 DM Wide | 1920 |
| wing_play | 5 | 4-3-3 DM Wide | 4-4-2 2DM | 2113 |
| wing_play | 6 | 4-3-3 DM Wide | 4-1-4-1 DM | 2136 |
| wing_play | 7 | 4-2-3-1 DM AM Wide | 4-4-2 2DM | 2401 |
| wing_play | 8 | 4-2-3-1 DM AM Wide | 4-4-1-1 2DM | 2448 |
| wing_play | 9 | 4-2-3-1 DM AM Wide | 4-3-3 DM Wide | 2520 |

## 4. 官方 xG 系数资产

- 数据版本目录有 17 个版本（`24_5_2_2` 至 `27_0_3_26`），每个 11 种射门类型；另有 `configs/` 的 11 份无系数模板。按版本共 187 份实际模型 + 11 份模板 = 198 JSB。
- 全部实际模型字段全集：`fraction_of_goal_visible, intercept, normalised_distance_to_closest_occluding_player, normalised_distance_to_goal, normalised_height_of_ball, normalised_players_between_shot_and_goal, transformed_angle_from_player_facing_to_centre_of_goal, transformed_angle_from_shot_location_to_centre_of_goal`。已观察到 `0x02 + little-endian signed int32` 数值字段；另有 `0x82/0xa2/0xe2` 等单字节编码，原样保留且不擅自解释。系数缩放比例未在 JSB 中给出，所以只对已解出的 int32 值比较符号/排名，不能仅据此计算绝对 log-odds。
- 数据直接支持“命名特征 + intercept + 数值权重”的线性模型形态。候选线性项为 `eta = b0 + Σ((raw_i / S) × x_i)`，其中统一缩放 `S`、预处理和 link function 均未出现于资源。logistic `p = 1/(1+exp(-eta))` 是合理候选而非已证实公式；这些文件不能独立给出可计算的最终 xG。距离/角度特征的变换、截断范围及单位亦未编码。
- 以下为最新目录 `27_0_3_26` 各类型按非截距系数排序的 Top 正负特征；系数正负只说明在线性 predictor 上的方向，实际影响需结合 feature 编码和链接函数。

| 射门类型 | Top 正向系数 | Top 负向系数 | Intercept |
|---|---|---|---:|
| free_kicks | normalised_distance_to_goal (7.6997e+07), normalised_players_between_shot_and_goal (2.2263e+07), transformed_angle_from_player_facing_to_centre_of_goal (8.3682e+06) | normalised_distance_to_closest_occluding_player (-3.7667e+07), transformed_angle_from_shot_location_to_centre_of_goal (-3.4546e+06) | -6.90565e+07 |
| headers | normalised_distance_to_goal (2.9184e+08), transformed_angle_from_shot_location_to_centre_of_goal (8.3124e+06), transformed_angle_from_player_facing_to_centre_of_goal (8.0624e+06) | normalised_players_between_shot_and_goal (-5.8596e+07), fraction_of_goal_visible (-8.9361e+06), normalised_height_of_ball (-6.8548e+06) | -2.64045e+08 |
| obscured_headers | normalised_distance_to_goal (3.3466e+08), transformed_angle_from_shot_location_to_centre_of_goal (5.8198e+06), normalised_height_of_ball (1.7117e+06) | normalised_players_between_shot_and_goal (-5.5328e+07), transformed_angle_from_player_facing_to_centre_of_goal (-2.8034e+06), fraction_of_goal_visible (-6.3236e+05) | -3.03206e+08 |
| obscured_regular | normalised_distance_to_goal (1.5943e+08), transformed_angle_from_shot_location_to_centre_of_goal (2.9309e+07), fraction_of_goal_visible (2.5386e+07) | normalised_players_between_shot_and_goal (-1.1197e+08), normalised_distance_to_closest_occluding_player (-7.1087e+06) | -1.54009e+08 |
| obscured_volleys | normalised_distance_to_goal (1.2122e+08), transformed_angle_from_shot_location_to_centre_of_goal (1.8664e+07), fraction_of_goal_visible (3.4211e+06) | normalised_players_between_shot_and_goal (-8.6388e+07), normalised_height_of_ball (-1.2452e+07), normalised_distance_to_closest_occluding_player (-9.3046e+06) | -1.115e+08 |
| open_goal_headers | normalised_distance_to_goal (1.6521e+08), fraction_of_goal_visible (1.3057e+07), transformed_angle_from_player_facing_to_centre_of_goal (1.0764e+07) | normalised_players_between_shot_and_goal (-6.4754e+07), normalised_distance_to_closest_occluding_player (-1.0327e+07), normalised_height_of_ball (-6.1194e+06) | -1.55414e+08 |
| open_goal_regular | normalised_distance_to_goal (7.4039e+07), fraction_of_goal_visible (4.2526e+07), transformed_angle_from_player_facing_to_centre_of_goal (8.6594e+06) | normalised_players_between_shot_and_goal (-1.2535e+08), normalised_distance_to_closest_occluding_player (-2.1002e+07) | -1.03053e+08 |
| open_goal_volleys | normalised_distance_to_goal (9.4583e+07), fraction_of_goal_visible (2.9187e+07), transformed_angle_from_shot_location_to_centre_of_goal (4.0585e+06) | normalised_players_between_shot_and_goal (-5.1672e+07), normalised_distance_to_closest_occluding_player (-2.4555e+07), normalised_height_of_ball (-2.7458e+06) | -1.05342e+08 |
| penalties | normalised_distance_to_closest_occluding_player (38) |  | 1.60656e+07 |
| regular | normalised_distance_to_goal (1.2656e+08), transformed_angle_from_shot_location_to_centre_of_goal (2.8397e+07), transformed_angle_from_player_facing_to_centre_of_goal (1.15e+07) | normalised_players_between_shot_and_goal (-6.6651e+07), fraction_of_goal_visible (-3.6465e+07), normalised_distance_to_closest_occluding_player (-2.096e+07) | -1.14156e+08 |
| volleys | normalised_distance_to_goal (1.2144e+08), transformed_angle_from_shot_location_to_centre_of_goal (2.1991e+07), transformed_angle_from_player_facing_to_centre_of_goal (6.1028e+06) | normalised_players_between_shot_and_goal (-6.3079e+07), fraction_of_goal_visible (-2.9297e+07), normalised_distance_to_closest_occluding_player (-1.9805e+07) | -1.04203e+08 |

### 版本演进和系数分布

`xg_models_summary.json` 保存每个模型的 SHA-256、完整系数、按类型版本哈希矩阵、相邻版本逐特征差异计数/最大绝对变化，以及全集特征 min/max/mean/总体标准差。下表变化量按可比较的连续版本系数计算；不把版本号差异直接解释为训练数据或模型算法改变。

| 目录版本 | 模型数 | 对前版变化的系数项数 | 最大绝对原始整数差 |
|---|---:|---:|---:|
| 24_5_2_2 | 11 | — | — |
| 25_0_0_4 | 11 | 77 | 43690678 |
| 25_0_5_13 | 11 | 77 | 76567799 |
| 26_0_5_1 | 11 | 77 | 51948065 |
| 26_1_4_1 | 11 | 77 | 62931255 |
| 26_8_0_45 | 11 | 77 | 39556859 |
| 26_8_1_41 | 11 | 77 | 42177049 |
| 26_8_2_32 | 11 | 77 | 34488450 |
| 26_8_4_1 | 11 | 77 | 33867845 |
| 26_8_4_27 | 11 | 77 | 13837734 |
| 26_8_4_34 | 11 | 77 | 19478210 |
| 27_0_0_2 | 11 | 77 | 25882915 |
| 27_0_1_11 | 11 | 77 | 25882915 |
| 27_0_1_33 | 11 | 77 | 25882915 |
| 27_0_1_42 | 11 | 77 | 35348800 |
| 27_0_2_18 | 11 | 77 | 24754526 |
| 27_0_3_26 | 11 | 77 | 28405318 |

差异统计保留原始整数尺度，并单独在 JSON 中提供逐射门类型/逐模型细节；第一个目录没有前版，因此显示为 —。

## 5. 验证范围与限制

- `--selftest` 会重新从只读 FMF 解包、验证 FMF 字节往返、XML 可解析、事件 ID 连续、声音配置字段、90/11 战术签名/摘要、199 个 xG 资源数量、198 个 JSB 系数段解析，以及三个 JSON 与本次分析结果一致。
- 本任务按要求纯离线本地 Python 完成，没有运行网络命令；没有执行 `fm.exe`，也没有触碰受保护程序。
- 未解决点需保留为后续静态逆向事项：BTA 数值 schema/单位、TAC/STRA 字段边界与角色/职责枚举、定位球结构、xG 运行时链接函数/特征预处理。
