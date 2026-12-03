# W4-02 — 部分完成，未通过全量验收

- [x] 私有 IDA 副本静态取证；未运行 `editor.exe` / `fm.exe`，L4=0。
- [x] 官方 22/22 `cbd.` v5/v6 结构解码，16,126 条变更；JSON、诊断 XML、二进制重包后明文 `diff == 0`。
- [x] v4 `sicomps/comps.dbc` 1,340 成员复验。
- [x] `dbc_22_closure.json`、`user_fmf_format_l3.json`、`REPORT.md` 和 `out/decoded/`。
- [x] 三个要求的 `--selftest` 实际退出 `0`；两个 W4-01 脚本未改动。
- [ ] 编辑器标准 XML、用户 FMF、`02 01 xml.`、高级规则、完整字段语义及真实 FM24 二进制移植：held。未伪造成功标志或将预览打包标成可加载补丁。
