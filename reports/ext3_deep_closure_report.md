# EXT-3 Deep Closure Report (FM27 editor.exe, 静态 L3, L4=0)

生成: `ext3_master_merge` @ 2026-11-28 21:09:45, 工作区 `<source repo>`, 复用 EXT-2 的 `fm27_editor_work.i64` 语料 + 122 个新补反编译函数 (`scratch/ext3_deep_closure/out/ida/funcs/`, 0 miss)。

## EXT-2 -> EXT-3 覆盖率跃升总表

| 目标 | 指标 | EXT-2 | EXT-3 |
|---|---|---|---|
| Wire Join(79表) | 未匹配 wire 读取 | 432 / 12,930 (3.34%) | **0 / 12,930 (0%)** — 36 个 (表,偏移) 簇全部逐条闭合 |
| Wire Join(79表) | 4CC 具名匹配率 | 96.66% | 96.66%（负证据：31 个偏移在全部 425 类 handler 中无 4CC，FM24 同位亦无名）；**resolved_ratio = 1.0000** (matched+annotated) |
| 大三主表 soft 悬案 | helper_computed/delegated/computed 待定 | 279 | **0（全部终局裁决）**: 28 closed_mem_off + 4 closed_subobj + 43 confirmed_computed_or_ui + 204 delegated_or_empty |
| — club | 净覆盖率 (closed/db_codes) | 196/453 | **216/453 (net=0.4768)**, soft 剩 142 (全部带停止 VA, 0 悬案) |
| — nation | 净覆盖率 (closed/db_codes) | 16/36 | **16/36 (net=0.4444)**, soft 剩 5 (全部带停止 VA, 0 悬案) |
| — national_team_container | 净覆盖率 (closed/db_codes) | 132/205 | **137/205 (net=0.6683)**, soft 剩 20 (全部带停止 VA, 0 悬案) |
| — comp | 净覆盖率 (closed/db_codes) | 114/266 | **121/266 (net=0.4549)**, soft 剩 80 (全部带停止 VA, 0 悬案) |
| Extra 表 | table_extra_3/9/24 | L1 语法 | L1 closure diff=0 + 行数=主表行数全对齐 (100,432/502/100,930) + 22 个 cnst 投影 4CC 绑定 + 模板串 VA 证据 |
| 硬枚举 | 15 个 FM27 硬枚举 | XML 空/缺失 | 15/15 注册证据 VA + 5 个二进制 int 映射 (foms=0, pfms=0, sfms=1, afms=2, dfms=3), 10 个 registered_runtime_loaded |

## 目标 1: 279 soft 字段终局裁决

方法：对每个 soft 码的 Hex-Rays case 体做分支门控的 2/3-hop 委托链解析（case const 精确定位, 禁止盲目首 store 回退）。

| 实体 | closed 转正 | confirmed_computed_or_ui | delegated_or_empty |
|---|---|---|---|
| club | 20 (20) | 29 | 113 |
| nation | 0 (0) | 3 | 2 |
| national_team_container | 5 (5) | 2 | 18 |
| comp | 7 (7) | 9 | 71 |

每条裁决带函数 VA + 行窗 + 逐跳 trail（含断链原因），见 `big3_deep_closure_v2.json`。

## 目标 2: 432 未匹配 wire 读取闭合

* 读函数: NATIONAL_TEAM_CONTAINER `0x140ad46f0` (server+client 共用), NATIONAL_TEAM `0x140f9d460`。
* 36 个 (表,行内偏移) 全部 closed: capstone 反汇编确认写入偏移 35/36 (余 1 个为版本兼容拷贝路径, 由 Hex-Rays 精确行佐证); 21 个 NTC 偏移为 FM27 新增区 (FM24 上限 0x7b5), 10 个 TEAM 前缀偏移含版本门 (`>= 0xE93` / `< 0xE94`)。
* 负证据: 全部 31 个偏移在 425 类 property-handler 4CC 映射中无绑定 (含跨类拒绝, 如 COMP:HKEt@0xEC), FM24 master L3 同位亦无名 → 归类 `internal_persisted_field`（游戏侧持久化、编辑器不具名）。

## 目标 3: 三大 Extra 表

* `table_extra_3` (server): rows=100432, owner_match=True, closure=diff=0
* `table_extra_3` (client): rows=100432, owner_match=True, closure=diff=0
* `table_extra_9` (server): rows=502, owner_match=True, closure=diff=0
* `table_extra_9` (client): rows=502, owner_match=True, closure=diff=0
* `table_extra_24` (server): rows=100930, owner_match=True, closure=diff=0
* cnst 投影: 22 个 4CC (Ccsp..Ccdr) + 编辑器 handler 引用。
* 编辑器加载路径: `table_for_old_save_`@0x141d3b008 / `name_table_extra_`@0x141d4104f 模板存在; 全镜像无 `table_extra_<N>` 字面量 → 结构化分发 (目录序/运行期拼名), 如实记录为负证据。

## 目标 4: 15 硬枚举

| code | XML 状态 | int_value | verdict |
|---|---|---|---|
| Posi | missing | None | registered_runtime_loaded |
| afms | missing | 2 | l3_int_mapping_extracted |
| crrp | empty_placeholder | None | registered_runtime_loaded |
| dfms | missing | 3 | l3_int_mapping_extracted |
| foms | missing | 0 | l3_int_mapping_extracted |
| mdbj | empty_placeholder | None | registered_runtime_loaded |
| mdjc | empty_placeholder | None | registered_runtime_loaded |
| mdjz | empty_placeholder | None | registered_runtime_loaded |
| mdnj | empty_placeholder | None | registered_runtime_loaded |
| mj+c | empty_placeholder | None | registered_runtime_loaded |
| nprl | missing | None | registered_runtime_loaded |
| ovrl | missing | None | registered_runtime_loaded |
| pfms | missing | 0 | l3_int_mapping_extracted |
| sfms | missing | 1 | l3_int_mapping_extracted |
| subs | missing | None | registered_runtime_loaded |

注册链示例: `sub_1401BD500` → `sub_1401BD560(a1+72, <4CC>)` 注册 foms/pfms/sfms/afms/dfms; `sub_1401BD560` switch: sfms→1, afms→2, dfms→3, default(含 foms/pfms)→0。

## 产物清单

* `reports/ext3_master_l3_schema_v2.json`
* `reports/ext3_hard_enums_l3.json`
* `reports/ext3_deep_closure_report.md` (本文)
* `scratch/ext3_deep_closure/out/{wire_closure_v2, big3_deep_closure_v2, extra_tables_l3, ida_fill_result}.json`
* `scratch/ext3_deep_closure/out/DONE.md`