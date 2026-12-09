# O5 深度静态反汇编：case 跳表与全局训练字符串交叉引用

## 镜像/运行结果
- DLL `<game-root>\Football Manager 27 v27.0.1\fm_Data\Plugins\x86_64\game_plugin.dll`；大小 398,661,632；SHA-256 `f79b0a3413dd0e3f461b0afbc3ff397003f4a26d7525a30717428de6a8b91196`；ImageBase `0x180000000`。仅读磁盘 PE，不执行 DLL、不启动游戏，L3 静态，L4=0。
- 函数 RVA `01407A80–0141149B`；完整线性反汇编 7,778 条。
- 全局扫描 executable 节中 RUNTIME_FUNCTION 范围 144,550 个；实际解码 18,771,718 条指令、约 77,855,385 bytes（不是整个 300MB+ `.ecode` 节的裸线性扫）。候选函数 RIP 引用到 315 个唯一非执行区常量地址（含 315 地址级表项与 use sites 详见 JSON）。

## 训练字符串硬锚点
训练管理器字符串 `max_sessions_per_week`、`ignores_category_limits`、`sharpness`、`fatigue` 等引用于 `0x01702100`；该函数把 `training/training_sessions`、session category/schedule/template 路径及多项字段名交给通用注册 helper，形态符合字段注册/配置映射，而非成长数值更新。O4 图谱纠正了早先对字符串精确匹配的遗漏：有 RIP xref 的是带路径的 `training/training_sessions`，不是裸字符串 `training_sessions`。`match_sharpness` 仍未见 literal。未发现对 `0x01702100` 的 direct CALL caller；初始化间接路径仍需追踪。

## 三张跳表逐项解码
`deep_case_and_xref.json` 记录三表共 192 个 signed-rel32 delta 与 RVA/VA；`case_blocks.asm` 对每个槽输出目标处首个基本块；JSON 另含跳表种子基于直接控制流构造的可达 CFG 汇总（截至 500 blocks 上限，遇到其它跳表种子停止），含字段偏移、潜在写操作数、RIP 常量引用和 direct calls。下列是逐项分析的范围，不把寄存器偏移误称为已知语义字段：每条 `mem` 记录保留 base/index/scale/displacement；只有通过结构体基址追踪验证后才可命名字段。

| 跳表 RVA | 槽位 | 用途判断 |
|---|---:|---|
| `0x04DF59B4` | 64 | 主候选中归一化属性/类别值后 dispatch；细节逐 case 在 JSON/ASM |
| `0x04DF57B4` | 64 | 另一范围值 dispatch；语义未逐项证实 |
| `0x04DF5A74` | 64 | 高端范围分支 dispatch；语义未逐项证实 |

## 所有引用审计
- 函数入口直接 `CALL rel32` caller 数：3 sites；来自 2 个 caller 函数。具体 site/±12 指令参数准备上下文与 callee 清单写入 JSON。
- 精确 RIP-relative 对函数入口引用：0。
- 非执行节中 qword 等于入口绝对 VA 的槽：0。这是保守检索，不能排除尾调用、寄存器间接调用或相对/编码 vtable。
- 训练锚点字符串出现数：107；其精确 RIP xref 数：24。全量字符串命中及引用映射见 JSON；仅搜明确关键词，不覆盖资源被哈希/加密或动态构造情况。

## 是否训练成长函数？
**它处于有实质调用边的数值处理链，但训练成长语义仍未证实。** 全局 direct-call 扫描找到 3 个 call sites：`0x01406EB1`（caller `0x01405D10`）、`0x01AA6A93` 与 `0x01AA6FE0`（caller `0x01AA5D30`）。caller 在调用前准备多个 byte/word 参数，并传 `r8` 指向栈上输出区，之后读取结果；±12 指令上下文保存在 JSON。`0x01AA5D30` 另有来自 `0x01AA4540`、`0x01AABB10`、`0x023B6400`、`0x038D2F70` 的 direct-call 边。调用/数据模式支持它是共享的 context-sensitive 数值计算 helper；但调用者未命名，仍不能单独归属训练成长而非其它球员/比赛模拟逻辑。

## O4 全量 SQL 图谱交叉审计（新增）
- 只读查询 `scratch/w8_deep_overnight/o4_plugin_v2701_rva_atlas/out/v2701_plugin_atlas.sqlite`；seed 为六个指定 RVA 加 `0x01407A80` 与 `0x01702100`，合并调用图上下游、最多 3 跳。产物 `atlas_training_audit.json` 保留 53,186 个函数节点、301,411 条邻域内调用边及 64,066 条精确字符串起始地址 refs；摘要在 `atlas_training_audit_summary.json`。
- `0x01407A80` 的直接 callers 与 O5 修正扫描一致：`0x01405D10`、`0x01AA5D30`。沿三跳图及 strings/ref 审计未找到足以把这些数值 helper 调用归因为训练成长的直接语义证据；caller 中未见训练课程/个体训练字段的硬锚点。周边同一大图存在训练/幸福度/属性相关的其他节点，但图邻接本身不证明与目标调用属于同一语义链。因此目标函数仍只能定性为**共享数值处理 helper，训练成长归属 held**；也不能据此反向断言它是比赛或球探函数。
- `0x016D0000–0x017A0000` 范围共 932 个函数；有 Training/Attributes_CA_PA 标记字符串 xref 的仅 4 个函数、20 条 refs：`0x016E7800`（`player_id`、`individual_focus`、`club_training_intensity`、`national_training_intensity`）、`0x01702100`（训练 manager 配置/字段注册）、`0x01723D60`（`sort_attributes_using_english`）、`0x0174C750`（赛季/训练营等日期规则标签）。抽取到的 `0x016E7800` 是字段访问/序列化形态，`0x01702100` 是注册映射，另两个是排序和时间规则配置；没有一个经现有证据证明为每日/每周训练更新或属性成长核心。
- **当前未定位核心算法**：该窗口的字符串 xref 结果不等于全库无算法（算法可能没有可用字符串锚点）；本轮未闭合从 schedule/session 加载到日/周更新、属性写回、condition/fatigue/sharpness/happiness 方程的调用链。不得把未定位写成不存在。窗口函数反汇编见 `training_window_functions.asm`。

## 明确的证据局限
- CFG 由直接分支目标和 fallthrough 重建；每个 case 以其它跳表入口为边界收集可达块。间接跳转目标、异常边、间接调用目标和别名汇合没有完全建模，不能视为形式验证 CFG。
- 对 192 项可精确报告 RVA、原始 delta、CFG 可达路径中内存偏移、RIP 常量引用、direct calls；并未将寄存器/对象布局语义化。潜在写操作数按指令目的操作数启发式标识，不代表对象字段写回已证实。
- 字符串扫描是关键词 literal 搜索 + runtime function RIP-relative xref；不是完备资源字符串反编译。
- 本轮没有证明每日/每周成长、condition/fatigue/injury/sharpness 更新或属性写回公式。

## 产物与复现
- `deep_case_and_xref.json`：结构化结果。
- `case_blocks.asm`：每个跳表 case 首块反汇编。
- `growth_function_disassembly.asm`：候选函数全量汇编。
- `training_manager_registration.asm`：训练管理器字符串 xref 函数 `0x01702100` 的全量汇编。
- `atlas_training_audit.json`、`atlas_training_audit_summary.json`：O4 SQLite 图谱的三跳调用邻域、字符串 refs、训练窗口标签 xref。
- `training_window_functions.asm`：窗口内 4 个字符串锚点函数的全量反汇编。
- `py -V:3.12 -B scripts/o5_atlas_training_audit.py --build`；`--selftest`。
- 原 O5 复现：`py -V:3.12 -B scripts/o5_training_growth_algo.py --build`；`--selftest`。
