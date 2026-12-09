# W6 — FM27 v27.0.1 IL2CPP 数据模型与 Native 数据层桥接汇总

## 结果

已从只读 IL2CPP v39 元数据完整导出全局程序集映像、类型、字段名、方法名及枚举成员，并整合已有 game_plugin 静态桥接证据。

| 数据集 | 数量 |
|---|---:|
| Assembly/Image | 143 |
| 类型 | 20,104 |
| 方法 | 143,695 |
| 字段 | 91,932 |
| 枚举 | 2,143 |
| 枚举成员 | 19,340 |
| game_plugin.dll具名导出 | 284 |
| GameAssembly 托管 native 方法 | 108（其中 Marshal_* 99）|
| 自动生成 marshalling 类型 | 109 |

## 输出

- `il2cpp_schema_all.json`：全量类型索引；每个类型含 assembly、字段/方法索引与名称。
- `il2cpp_enums_all.json`：2,143 个枚举及 19,340 个成员值、编码/raw bytes 和标准枚举验证。
- `bridge_structs_fields.json`：T14 精选的 800 个桥接/领域结构体字段及原始 type tag。
- `gameplugin_abi_contract.json`：T16 具名导出、托管桥接符号和可观察名称对应证据。
- `plugin_attribute_ids.json`：T21 plugin 属性/位置 ID 空间（包括明确未映射的空槽）。
- `training_session_ids.json`、`training_module_map.json`：训练课程 ID 与相关静态模块字符串索引。
- `bridge_contract_summary.json`：ABI 与属性/训练索引的整合入口。

## 证据结论与边界

- Metadata 来源为 FM27 `global-metadata.dat` v39（已知 SHA-256：`a307ba7844c35d9e9ee2c63ac6dd2d4dac74ffb730ea903444fc1f0b0baac8fd`）；数据使用 T14 的 u32 默认值索引及压缩整数/定长整数解码器。
- 元数据能够无损给出 assembly/type/member 名称与全部枚举值；当前解码器没有恢复每个普通字段的 C# 类型签名、字段偏移、完整 method parameter/return signature 或 native 结构体布局。这些不在 JSON 中猜测。T14 结构体表的 `type_tag` 是原始索引，不等价于已解析 C# 类型。
- T16 的 284 项是 plugin PE 具名导出名称；GameAssembly 侧有 108 个托管 native 桥接方法、99 个 `Marshal_*` 方法。可对齐的符号名和 metadata 成员是静态接口证据，不代表已证明每个导出的参数 ABI、calling convention 或 native 实现语义。
- 属性空间直接采用 T21 的静态分析产物；54 个位置/属性槽仅有报告列出的映射。训练 ID 是已从代码静态解析的 62 项，与训练增长公式无关。
- 未启动 FM、Editor，未 attach/动态调试；外部游戏二进制只读。未宣称 L4。

## 复现与自检

```text
py -V:3.12 -B scripts/w6_il2cpp_data_schema_bridge.py --build
py -V:3.12 -B scripts/w6_il2cpp_data_schema_bridge.py --selftest
```

脚本导入 `fm27_config as cfg`，只在 `scratch/w7_datalayer_full/w6_il2cpp_data_schema_bridge/out/` 写产物；源路径由配置中的游戏根目录解析。

## 依赖来源报告

- T14：`fm27game_import/tracks/t14_il2cpp_enums_types/out/REPORT.md`
- T16：`fm27game_import/tracks/t16_gameassembly_deep_re/out/REPORT.md`
- T21：`fm27game_import/tracks/t21_plugin_blackbox/out/REPORT.md`
