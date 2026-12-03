# O7 — FM27 v27.0.1 比赛引擎静态逆向报告（函数级更新）

## 状态摘要

本轮已从“字符串命中”推进至 PE 异常目录函数边界、RIP-relative 字符串交叉引用、精确函数反汇编和有限直接调用图。**有 L3 级机器码证据，但尚未把所有候选函数语义闭合为 xG/评分/战术业务链。** 不把注册/解析函数冒充算法，也不把一个数学形态相似的 evaluator 擅自认定为 xG 消费者。

只读离线检查 `game_plugin.dll`，没有写入游戏目录、启动或附加 `fm.exe`/`editor.exe`。

## 二进制与函数边界证据

- 目标 `game_plugin.dll`：398,661,632 bytes；SHA-256 `f79b0a3413dd0e3f461b0afbc3ff397003f4a26d7525a30717428de6a8b91196`；ImageBase `0x180000000`。
- PE AMD64 exception directory：RVA `0x17999000`，大小 `0x1A77C8`；由 `pefile` 解析到 **144,550** 条 `RUNTIME_FUNCTION` 三元组（BeginAddress/EndAddress/UnwindData）。函数边界全表写入 `o7_function_xrefs.json` 的 `runtime_functions`。
- 其中起始 RVA 位于可执行 `.data` 节的函数 138,649 个、`.ecode` 节的函数 5,901 个。脚本只对可执行节内且长度合理的 runtime function ranges 做反汇编/xref 扫描。
- 函数 VA = `0x180000000 + RVA`。以下代码证据均是目标 DLL 的 RVA，VA 可按该式得到。

## 直接字符串交叉引用（精确边界）

下面是代码中 RIP-relative `LEA` 对字符串首字节的直接引用；因此能证明函数确实取用了相应字符串地址。它仍不自动证明被调代码是某条完整游戏逻辑的 loader 或 consumer。

| 字符串 / JSB 键 | 字符串 RVA | 引用函数 `[start,end)` | 指令 RVA | 可复核指令 |
|---|---:|---:|---:|---|
| `normalised_distance_to_closest_occluding_player` | `0x05085D36` | `[0x00123720, 0x00125ED1)` | `0x00124079` | `lea rdx, [rip + 0x4f61cb6]` |
| `normalised_players_between_shot_and_goal` | `0x05085D66` | 同上 | `0x00124508` | `lea rdx, [rip + 0x4f61857]` |
| `transformed_angle_from_shot_location_to_centre_of_goal` | `0x05085D8F` | 同上 | `0x0012466A` | `lea rdx, [rip + 0x4f6171e]` |
| `transformed_angle_from_player_facing_to_centre_of_goal` | `0x05085DC6` | 同上 | `0x00125713` | `lea rdx, [rip + 0x4f606ac]` |
| `player_ratings_data` | `0x050862E0` | `[0x03A99960, 0x03A99A73)` | `0x03A9996B` | `lea rdx, [rip + 0x15ec96e]` |
| `expected_score_data` | `0x05086348` | 同上 | `0x03A99A5B` | `lea rcx, [rip + 0x15ec8e6]` |
| `oop_pitch_proximity_scores` | `0x050D0F78` | `[0x03E267F0, 0x03E2686B)` | `0x03E267FB` | `lea rdx, [rip + 0x12aa776]` |
| `oop_attributes_scoring` | `0x050D0F93` | 同上 | `0x03E2680E` | `lea rdx, [rip + 0x12aa77e]` |
| `momentum_weightings_data` | `0x04F25698` | `[0x04BCDAC0, 0x04BCE4B9)` | `0x04BCDADA` | `lea rdx, [rip + 0x357bb7]` |

上述 RVA 是经验证的确切 NUL 结尾字符串起点。扫描中曾在 `0x05085C00..0x05086500` 扩展池发现额外 `LEA` 目标，但绝大多数落入跳转表而不是字符串；当前报告/映射只保留经字节验证的字符串首地址，避免把 switch jump table 当作字符串 xref。

### 函数摘要与调用图（有限直接调用）

1. **`0x00123720–0x00125ED1`，10,161 bytes，xG 字段解析候选**
   - 直接引用上表四个 xG 特征键；函数反汇编显示多态值分支、数值转换、容器/键查找和错误/边界分支。直接调用包含 `0x4BDCB20`、`0x4BDCB30`、`0x4BDCD80` 等内部函数。
   - 观测到 `cvtsi2ss` 后 `divss xmm8, xmm6`；`xmm6` 从 RVA `0x04E8D6C8` 读取，IEEE-754 `f32=10,000,000.0`。这是同一通用解析函数中的固定点转换路径；尚不能证明该路径只用于 xG 系数，或证明它对每个 coefficient 都适用。
   - 无直接 call-site caller 命中；可能经函数表/间接调用，但目前没有闭合该边。
2. **`0x03A99960–0x03A99A73`，275 bytes，评分表键引用函数**
   - 引用 `player_ratings_data`、`expected_score_data`；多次调用 `0x356A500` 与 `0x352BDC0`，并把返回值存入全局/静态位置。形态符合资源键/字段句柄初始化，但函数名称和最终运行时更新函数仍未知。
   - 当前直接 call 扫描没有发现调用者（间接注册/初始化表引用不在直接 call 图覆盖范围内）。
3. **`0x03E267F0–0x03E2686B`，123 bytes，OOP 两张表键引用函数**
   - 引用两张 OOP 表名，两次调用 `0x356A500`，之后调用 `0x352BDC0` 并保存返回值。支持资源键绑定/初始化的候选解释；不含足以还原 OOP 比赛修正数学的证据。
4. **`0x04BCDAC0–0x04BCE4B9`，2,553 bytes，momentum 表键引用函数**
   - 引用 `momentum_weightings_data`，伴随大量 helper 调用/静态条目初始化样式；目前不能解释为 momentum 更新/衰减 consumer。

## 数值计算候选：加权和与 exp/logistic 形态

### 函数 `0x00016B30–0x00017ADE`（4,014 bytes；VA `0x180016B30`）

- 直接调用者：`0x00014AC0`（VA `0x180014AC0`）和 `0x0615D3F0`。函数入口本身不是已确认的 xG 特征名引用点；其域归属仍未证实。
- 指令级观测：重复执行 `mulss`/`addss` 将一组 float 与权重相乘并累加；随后按一个字节键在 16-byte stride 项中二分查找。匹配项读取 `[rdx+0x0C]`、`[rdx+0x08]`、`[rdx+0x04]`。接着出现对 `[rdx+8]` 的符号位翻转（XOR mask RVA `0x04C019B0`，16 bytes 为 `00000080000000800000008000000080`），与累计值/偏置组合；计算 exp 近似，分母加 1，最后执行 `divss`。
- 可复核的尾段核心形态：
  - `0x17722: addss xmm0, dword ptr [rdx+0x0C]`
  - `0x1772C: xorps xmm1, xmmword ptr [rip+0x4BEA27D]`（符号位翻转）
  - `0x17733: mulss xmm1, xmm0`
  - `0x17757..0x177CD`：double 精度范围缩减、指数近似、转回 single；`0x177D1: addss xmm0, [rip+...]`，常量为 `1.0`
  - `0x177D9: movss xmm1, dword ptr [rdx+4]`; `0x177DE: divss xmm1, xmm0`
- 从控制流可写成**结构伪代码**（参数的业务含义尚 unknown）：

```text
weighted = sum(feature[i] * weight[i])
row = binary_search(sorted_16_byte_rows, byte_key)
z = -row.f32_at_8 * (weighted + row.f32_at_12)
exp_z = exp_approx(z)                  # 有范围缩减/查表/多项式路径
result = row.f32_at_4 / (1.0 + exp_z)
```

这是一条经 `game_plugin.dll` L3 反汇编支持的**logistic 形态数值路径**；并非仅凭资源猜出的公式。需要强调：没有证据证明此函数消费的是 198 个 xG 模型（其直属 caller 语义和结构参数仍未命名），因此不得将上述伪代码标为“已证实的 FM27 xG 公式”。

### exp 路径常量（目标 RVA → IEEE-754）

- `0x04F28570` f32 `88.72283172607422`
- `0x04F28574` f32 `-103.97207641601562`
- `0x04F28578` f32 `2.524354896707238e-29`
- `0x04F2857C` f32 `1.5845632502852868e+29`
- `0x04F28580` f64 `46.16624130844683`
- `0x04F28598` f64 `1.6938359250920212e-06`
- `0x04F285A0` f64 `0.00023459809789509004`
- `0x04F285A8` f64 `0.021660849396613134`
- 两个与 `1.0` 相等的 f64/f32 常量分别在 `0x04C00790`、`0x04BFF6F4`。

这些常数及 exp 型控制流与指数函数范围处理一致；函数把该近似用于何种业务输出，仍需由 `0x14AC0`、`0x0615D3F0` 的结构/调用上下文继续闭合。直接 caller `0x14AC0` 包含空间/角度相关浮点常量（如 -60、90、180、±3.66、0.0005），但仅凭这些也不能确认它是 xG 路径。

## 仍未还原的内容

- xG 版本与射门类型选择、全部 8 个系数项的字段到特征映射、特征构造、实际调用 `0x16B30` 的业务链、缺失的 3 个 xG 特征字符串在运行时如何取得。
- 球员评分基准分、事件加减分如何结合 `expected_score_data`、multiplier 1000 缩放与舍入；评分表键初始化函数尚未追到更新 consumer。
- momentum 的累加/衰减/限幅，OOP/IP 修正，体能消耗与伤病判定公式。
- 表名引用函数没有直接 call-site caller，尚未追溯初始化注册表、函数指针或间接调用边；候选函数名均保持 unknown。

## 产物及复验

- `o7_function_xrefs.json`：完整 exception `RUNTIME_FUNCTION` 边界表、9 个验证字符串的 RIP-relative 引用、6 个候选函数全量 Capstone 反汇编、标量浮点常量、直接 caller/callee 与证据限制。
- `o7_jsb_function_map.json`：已更新为 `o7-function-xref-map-v2`，包括函数节点和 `LEA→字符串` 边；所有边明确标出语义角色未证实。
- `o7_match_engine_probe.json`：DLL 身份及资源/字符串原始扫描。
- 脚本：`scripts/o7_match_engine_disasm.py`（异常表扫描/反汇编/xref）及 `scripts/o7_match_engine_probe.py`（资源与字面量扫描）；均 `import fm27_config as cfg`。
- 验证：`py -V:3.12 -B scripts/o7_match_engine_disasm.py --selftest` → `functions=144550 xrefs=9 candidate_functions=6`，退出码 0；probe 脚本 `--selftest` 也通过。
- 证据等级：字符串交叉引用、函数边界及伪代码数值路径为 L3；业务模型映射部分仍是未闭合的 L3 候选。没有 L4 声称。
