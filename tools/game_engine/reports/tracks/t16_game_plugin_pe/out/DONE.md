# T16 DONE

- 目标：`fm_Data/Plugins/x86_64/game_plugin.dll`（398,661,632 B）纯离线结构体检
- 结论：PE/导出/导入/字符串全部可读；280/282 导出为 `call WaitForActivation; jmp 真实体` 两段式；219 个真实体集中在 RVA 0x1D02B0–0x1F3730（141 KB）；`.ecode` 300 MB 为明文代码（熵稳定 6.6，非加密）
- 资源：282 导出名全可读（167 接口方法 / 82 布局签名 / 13 单例 / 10 回调注入 / 7 生命周期 / 3 编组胶水）；1,325 条 RTTI；181 个 `.cpp` 源文件名；无 PDB
- 产物：`out/REPORT.md`、`out/pe_survey.json`、`out/game_plugin_exports.json`、`out/exports.txt`、`out/rtti_types.txt`、`out/source_files.txt`、`out/facade_rva1D0000_1F4000.bin`
- 脚本：`scripts/t16_pe_survey.py`、`scripts/t16b_pe_deep.py`、`scripts/t16c_abi_strings.py`、`scripts/t16d_export_abi.py`
- 边界：未加载、未执行、未附加调试器、未做任何脱壳或 DRM 绕过
