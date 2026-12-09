# SCRIPTS_INVENTORY 核对报告（b45 子目标 B）

**性质**：本报告只做核对与记录，**不修改任何脚本代码**。审计器只读源码、只跑 `--help`，
不导入执行、不写工作区外文件。

**可重跑**：

```powershell
py -V:3.12 -I scripts/opensource_inventory_audit.py        # 审计 → reports/editor_gen/opensource_inventory_audit.json
py -V:3.12 -I scripts/opensource_unlisted_section.py       # 渲染清单 §D（stdout 或 --output）
```

两个脚本退出码：0 = 进包脚本无硬缺陷；1 = 有硬缺陷（`--help` 失败或旧路径残留）；
2 = 用法错误。

## 1. 覆盖核对（清单 vs 磁盘）

| 指标 | 数值 | 说明 |
|---|---|---|
| `scripts/` 实际 `*.py` | **105** | 任务书说“80+”，实际 105；`__pycache__` 不计 |
| 原清单列名 | 61 | 反引号内 `.py` 名提取 |
| **清单遗漏** | **44** | 见 `SCRIPTS_INVENTORY.md` §D |
| 清单有、盘上无 | **0** | 无幽灵条目 |

44 个遗漏按**实际导入**分组（不是按名字前缀）：

- **IDA 工具链 8 个**（导入 `idapro`/`ida_hexrays`/`idautils` 等）：
  `b38_ida_rebuild` `b38_idb_census` `ida_decompile_targets` `ida_load_chain`
  `ida_lsop_trace` `ida_people_decompile` `ida_save_chain` `ida_save_probe`
- **PE 工具链 6 个**（导入 `capstone`/`pefile`）：
  `b38_crrp_probe` `b38_exe_map` `b38_pe_common` `editor_pe_disasm`
  `pe_call_graph` `pe_xref_scan`
- **工作区研究/基建 30 个**：其余全部，逐条归类见清单 §D.2

> 顺带修正一处旧口径：清单原写“exe/PE 逆向 18”，按**实际导入**机器判定是
> **IDA 16 + PE 13 = 29 个**（其中已列出 8 + 7 = 15，未列出 8 + 6 = 14）。
> 原数字“18”既非导入判定也未说明口径，此处以机器判定为准；差异不影响任何进包决定
> （两类全在硬边界内，均不进包）。

## 2. 抽查：`py -V:3.12 -I` 可重跑 + `--help` 完整

抽查范围 = **全部 21 个进包/候选脚本**（任务书要求 ≥10）。

| 结果 | 数值 |
|---|---|
| `--help` exit 0 | **21 / 21** |
| `--help` 失败 | **0** |

脚本名单：`modding_read_fmf` `modding_editor_fmf_crypto` `modding_editor_fmf_write`
`modding_decode_dbc` `modding_encode_dbc` `modding_editor_xml` `modding_read_dbdat`
`modding_db_names` `modding_club_stadium` `editor_data_common` `editor_validate`
`editor_diff` `editor_gen` `modding_merge_semantics` `editor_id_provider` `fmedit`
`modding_editor_schema` `modding_editor_presets` `modding_decode_presets`
`editor_preset_to_spec` `editor_property_map`

## 3. 硬编码旧路径（`D:\tmp\fm24`）

现路径是 `<work-root>\fm24`，旧路径 `D:\tmp\fm24` 已退役。命中 **4 个脚本**：

| 脚本 | 位置 | 归属 | 处理 |
|---|---|---|---|
| `editor_gen.py` | 第 344 行 `--out` 的 help 文案 | 本通道 | 已在清单标注须改；**未改代码**（清单只记录） |
| `fmedit.py` | 第 24 行 docstring | 本通道 | 同上 |
| `modding_rule_templates.py` | 注释 | 非进包 | 记录 |
| `run_regression.py` | 第 63 行拼子进程命令行 | **b44 独占** | **只记录，不动** |

> 注意：这 4 处不影响运行（`run_regression.py` 那处是拼命令字符串给人工看的示例），
> 但进包前必须清掉，否则用户复制到自己的机器上会看到错误路径。

另有 **24 个脚本**含硬编码绝对盘符（`<steam-lib>/...`、`<home>`、
`<work-root>/...`），其中 **6 个是进包/候选件**，属真实可移植性缺陷：

| 进包脚本 | 硬编码路径 |
|---|---|
| `modding_read_fmf` | `<steam-lib>\...\Football Manager 2024` |
| `modding_read_dbdat` | `<steam-lib>/.../data/database/db/2430/2430_...` |
| `modding_editor_presets` | `<steam-lib>\...\Football Manager 2024` |
| `editor_id_provider` | `<steam-lib>\...\db\2430\2430_...` |
| `editor_gen` | `D:\tmp\fm24`（旧路径） |
| `fmedit` | `D:\tmp\fm24`（旧路径） |

前四个是游戏根目录默认值，后两个是旧工作区路径。进包前统一改为“必填参数 + 环境变量可选”。
其余 18 个全在研究件里，不进包。

## 4. 依赖标注错误（清单写错，已修正）

| # | 脚本 | 清单原文 | 实际 | 后果 |
|---|---|---|---|---|
| 1 | `modding_db_names` | 只依赖 `modding_read_dbdat` | 还导入 `lang_update_layer` + `modding_ltf`（第 39、571、589 行） | **两个模块都不在进包清单里 → 进包版必然 ImportError** |
| 2 | `modding_club_stadium` | 只依赖 `modding_read_dbdat` | `club_row_candidate` 分支导入 `modding_varlen_rows`（第 603 行） | 该分支在包内会 ImportError |
| 3 | `editor_id_provider` | “纯算法” | `numpy` 硬依赖（`np.arange`/`np.ndarray`/`np.array_equal`，第 590–611 行） | 依赖矩阵漏一项；numpy 是纯 Python 包里最重的一档 |
| 4 | `fmedit` | 无依赖说明 | 直接导入 **11 个**本地模块 | 传递闭包最大，进包改造量被低估 |

`modding_editor_fmf_crypto` 的 `PIL` 是**软依赖**（`Image = None` 时降级跳过 JPEG 校验），
清单未区分软硬，已在 §E 标注为“可选”。

## 5. 依赖矩阵（进包视角）

第三方：

| 依赖 | 进包脚本 | 备注 |
|---|---|---|
| `zstandard` | 7 个（read_fmf / fmf_crypto / fmf_write / decode_dbc / encode_dbc / read_dbdat / editor_presets） | 必需；AGENTS 提到现在走 `tools/python` vendored，进包改 `pip install` |
| `cryptography` | 3 个（fmf_crypto / fmf_write / decode_dbc） | 必需（AES-128-CTR） |
| `numpy` | 1 个（`editor_id_provider`） | 原清单未记录 |
| `PIL` | 1 个（fmf_crypto，可选） | 降级可用 |
| 无第三方 | 11 个 | 最干净的进包件是 `modding_editor_xml` |

数据依赖（必须由用户自生成或改为参数）：

| reports/ 产物 | 规模 | 消费脚本 |
|---|---|---|
| `editor_schema/master.json` | 3,009 字段码 / 304 枚举 | `editor_validate` `editor_property_map` `modding_ltf` |
| `editor_presets/presets_semantics/` | 1,220 JSON | `modding_decode_presets` `editor_preset_to_spec` `modding_editor_presets` |
| `editor_fmf/dbc_decoded/` | 12 用户 + 官方 | `fmedit` `modding_editor_fmf_write` `xml2dbc` |

## 6. 未处理项（明确记录，不越权）

- `editor_preflight.py`、`run_regression.py` —— **b44 独占**，只记录（前者未在清单里列为进包件，后者是回归总装）。
- `modding_people_fields.py` —— **b41 独占**，只记录。
- 其余 41 个未列脚本已归类但**未逐个跑 `--help`**（任务书只要求抽查进包件）；如需全量健康度，
  审计器支持 `--no-help` 反向关闭，扩展成全量跑只需去掉 `PACKAGING` 过滤。
