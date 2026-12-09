# O9 — FM27 v27.0.1 Unity 6.3 前端逆向与 Modding / Skinning / 汉化补丁工具链设计

## 目标
基于完全无壳且带 361 万行调试符号的 `GameAssembly.dll` + `il2cpp.usym` + `global-metadata.dat`，彻底摸清 FM27 Unity 6.3 前端扩展与 Modding 机制并产出可用工具链：
1. **Skin / UI 皮肤系统深度逆向**：沿 T19 发现的 Lattice `skin.json`（`SkinManifest`: `Name`, `Sheets`）+ `FileSkinAssetLoader` + 热重载链，反汇编 `v27.0.1` `GameAssembly.dll` 中完整的皮肤加载、覆盖优先级、USS/UXML/样式表解析与热更新路径，写出一份可直接照着做皮肤的《FM27 Skinning 权威技术规范》与最小可验证模板生成器。
2. **本地化 `.ltc`/`.ltf` 增量汉化/词条补丁工具**：基于 `ltc_codec.py` 与 `example.ltf` 197,994 词条，构建支持差分补丁、Token DSL 校验、XXH64 尾索引重建与回写验真的 CLI 工具。
3. **UnityFS `.bundle` 资源替换与 Addressables 覆盖链路**：验证 `v27.0.1` 中修改 UI 样式/纹理/字体/音频（FSB5）并无损重打包 `.bundle` 的端到端工具原型（只输出到独立输出目录，不修改游戏目录）。
4. 产出工具脚本、`--selftest` 验收、皮肤规范与 `REPORT.md`。

## 原始材料与已有工具路径
- 主开发仓库：`<fm27-db>`
- 目标目录（只读）：`<game-root>\Football Manager 27 v27.0.1\`
- 已有研究资产：
  - `<fm27-db>\fm27game_import\tracks\t10_unityfs_repack\out\REPORT.md`
  - `<fm27-db>\fm27game_import\tracks\t13_ltf_ltc_engine\out\REPORT.md`
  - `<fm27-db>\fm27game_import\tracks\t19_gameassembly_disasm\out\REPORT.md`
  - `<fm27-db>\fm27game_import\lib\`（`unityfs_codec.py`, `unity_serialized.py`, `unity_typetree.py`, `ltc_codec.py`, `usym_parser.py`, `il2cpp_v39.py`, `x64_static_probe.py`）
  - `<fm27-db>\scratch\w7_datalayer_full\w6_il2cpp_data_schema_bridge\out\`
- Python 环境：`py -V:3.12 -B`

## 独立输出目录
- `<fm27-db>\scratch\w8_deep_overnight\o9_gameassembly_modding_sdk\out\`
