# T20 DONE

- 状态：完成；自检通过后生成。
- 自检命令：`py -V:3.12 -B scripts/t20_verify.py --selftest`
- 输出：`editor_fmf_deep_spec.json`、`boot_and_audio_spec.json`、`install_coverage_audit.json`、`REPORT.md`。
- 安装目录只读；未运行游戏。`game_plugin.dll` 未被打开或解包。
- 文件 inventory 全覆盖；深层载荷 coverage 以逐文件证据状态报告，未宣称 100% 语义解码。
