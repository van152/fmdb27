# 轨道索引

> **范围说明**：本索引仅覆盖 T01–T21 与其子轨道，不包含 T25 及之后的逻辑研究。较新轨道入口见[项目总导航](../reports/PROJECT_GUIDE.md)、[T25–T36 总报告](../reports/T25_T36_FM27_COMPLETE_ORIGINAL_LOGIC_MASTER_REPORT.md)及其中单独索引的 T37。

以下条目按仓库内对应 `DONE.md` 登记；每个主题只概括其完成记录，不扩写未验证结论。报告链接相对于本文件所在的 `tracks/` 目录。并行轨道未出现 `out/DONE.md` 前不列为已交付条目。

| 轨道号 | 目录（相对 `tracks/`） | 主题 | 验收脚本 | 报告 | 状态 |
|---|---|---|---|---|---|
| T01 | `t01_jsb_core` | JSB 语义编解码与核心表 | `scripts/t01_jsb_verify.py --selftest` | [REPORT](t01_jsb_core/out/REPORT.md) | DONE 存在；结果见 DONE |
| T02 | `t02_physics_tactics_xg` | xG、物理与战术容器 | `scripts/t02_verify.py --selftest` | [REPORT](t02_physics_tactics_xg/out/REPORT.md) | DONE 存在；结果见 DONE |
| T02B | `t02_physics_tactics_xg/tac_deep` | TAC/STRA 字节覆盖与往返 | `scripts/t02b_tac_verify.py --selftest` | [REPORT](t02_physics_tactics_xg/tac_deep/REPORT.md) | DONE 存在；结果见 DONE |
| T03 | `t03_il2cpp_unity_bridge` | IL2CPP v39 与原生桥接 | `scripts/t03_verify.py --selftest` | [REPORT](t03_il2cpp_unity_bridge/out/REPORT.md) | DONE 存在；结果见 DONE |
| T04 | `t04_assets_sianim` | UnityFS bundle 与 sianim JSON | `scripts/t04_verify.py --selftest` | [REPORT](t04_assets_sianim/out/REPORT.md) | DONE 存在；结果见 DONE |
| T05 | `t05_media_languages` | media、隐藏设置与语言资源 | `scripts/t05_verify.py --selftest` | [REPORT](t05_media_languages/out/REPORT.md) | DONE 存在；结果见 DONE |
| T06 | `t06_gameassembly_il2cpp` | USYM、GameAssembly 与 IL2CPP 子系统 | `scripts/t06_verify.py --selftest` | [REPORT](t06_gameassembly_il2cpp/out/REPORT.md) | DONE 存在；结果见 DONE |
| T07 | `t07_tac_pkm_bta` | TAC、PKM 与 BTA 结构 | `scripts/t07_verify.py --selftest` | [REPORT](t07_tac_pkm_bta/out/REPORT.md) | DONE 存在；结果见 DONE |
| T08 | `t08_sianim_binary` | sianim AMD/CAT 二进制 | `scripts/t08_verify.py --selftest` | [REPORT](t08_sianim_binary/out/REPORT.md) | DONE 存在；结果见 DONE |
| T09 | `t09_remaining_formats` | FMF、catalog 与 LNC/EDT/DDT/DBC | `scripts/t09_verify.py --selftest` | [REPORT](t09_remaining_formats/out/REPORT.md) | DONE 存在；结果见 DONE |
| T10 | `t10_unityfs_repack` | UnityFS v8 解析与重打包 | `scripts/t10_verify.py --selftest` | [REPORT](t10_unityfs_repack/out/REPORT.md) | DONE 存在；结果见 DONE |
| T11 | `t11_unity_serialized` | SerializedFile v22 与 TypeTree | `scripts/t11_verify.py --selftest` | [REPORT](t11_unity_serialized/out/REPORT.md) | DONE 存在；结果见 DONE |
| T12 | `t12_db_evolution` | FM23–FM27 DB 容器演化 | `scripts/t12_verify.py --selftest` | [REPORT](t12_db_evolution/out/REPORT.md) | DONE 存在；结果见 DONE |
| T13 | `t13_ltf_ltc_engine` | LTF/LTC 往返与 Token DSL | `scripts/t13_verify.py --selftest` | [REPORT](t13_ltf_ltc_engine/out/REPORT.md) | DONE 存在；结果见 DONE |
| T14 | `t14_il2cpp_enums_types` | IL2CPP 枚举与桥接类型 | `scripts/t14_verify.py --selftest` | [REPORT](t14_il2cpp_enums_types/out/REPORT.md) | DONE 存在；结果见 DONE |
| T15 | `t15_deep_semantics` | TAC/PKM 深层语义与 BTA 位域 | `scripts/t15_verify.py --selftest` | [REPORT](t15_deep_semantics/out/REPORT.md) | DONE 存在；结果见 DONE |
| T16-PE | `t16_game_plugin_pe` | game_plugin PE、导出与 RTTI | `scripts/t16_verify.py --selftest` | [REPORT](t16_game_plugin_pe/out/REPORT.md) | DONE 存在；结果见 DONE |
| T16-Deep | `t16_gameassembly_deep_re` | ABI、皮肤钩子与结构体 | `scripts/t16_verify.py --selftest` | [REPORT](t16_gameassembly_deep_re/out/REPORT.md) | DONE 存在；结果见 DONE |
| T17 | `t17_db2700_records` | 2700_fm 记录级解码 | `scripts/t17_verify.py --selftest` | [REPORT](t17_db2700_records/out/REPORT.md) | DONE 存在；结果见 DONE |
| T18 | `t18_unity_typetree_all` | Unity TypeTree 全量对象解码 | `scripts/t18_verify.py --selftest` | [REPORT](t18_unity_typetree_all/out/REPORT.md) | DONE 存在；结果见 DONE |
| T19 | `t19_gameassembly_disasm` | GameAssembly 静态 x64 反汇编 | `scripts/t19_verify.py --selftest` | [REPORT](t19_gameassembly_disasm/out/REPORT.md) | DONE 存在；结果见 DONE |
| T20 | `t20_engine_tail_sweep` | 启动链、音频、editor 与安装覆盖 | `scripts/t20_verify.py --selftest` | [REPORT](t20_engine_tail_sweep/out/REPORT.md) | DONE 存在；结果见 DONE |
| T21 | `t21_plugin_blackbox` | game_plugin.dll 内部静态剖析与属性/训练 ID | `scripts/t21_plugin_internals.py --selftest` | [REPORT](t21_plugin_blackbox/out/REPORT.md) | DONE 存在；32 项自检记录见 DONE |
| T21A | `t21b_attr_space` | 属性 ID、人格字段与属性掩码 | `scripts/t21a_attr_gap.py --selftest` | [REPORT](t21b_attr_space/out/REPORT.md) | 已交付；3 个属性 ID 无法命名 |
| T21B | `t21c_training_growth` | 训练记录、模板课程 ID 与 JSB 对齐 | `scripts/t21b_training_growth.py --selftest` | [REPORT](t21c_training_growth/out/REPORT.md) | 已交付；成长公式未定位 |
| T21C | `t21d_ca_pa` | CA/PA 编辑器定义及原生登记路径 | `scripts/t21c_ca_pa.py --selftest` | [REPORT](t21d_ca_pa/out/REPORT.md) | 已交付；运行期权重与评分公式未定位 |
| T21E | `t21e_repo_final` | 文档、索引、回归与仓库清理 | `scripts/t21d_repo_audit.py --selftest` | [REPORT](t21e_repo_final/out/REPORT.md) | DONE 存在；本轨审计脚本验收 |

总计：**27 条已有 DONE 记录的轨道/子轨道**。主回归入口：`py -V:3.12 -B scripts\run_all_selftests.py`。