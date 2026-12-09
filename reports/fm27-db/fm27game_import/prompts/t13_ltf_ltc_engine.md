# Track T13: 官方 `example.zip` (`.ltf`) ↔ `languages.fmf` (`.ltc`) 双向编解码与引擎动态文案变量语法破译

## 严格环境与离线规则
- **STRICT RULE: Pure offline local Python (`py -V:3.12 -B`) ONLY. NEVER run curl, wget, pip install, web search, or ANY network request.**
- 只读：`<steam-lib>\steamapps\common\Football Manager 27`（绝不写入）。
- 所有输出写入 `<fm27game>\tracks\t13_ltf_ltc_engine\out\`，可复用库写入 `<fm27game>\lib\ltc_codec.py`，自检脚本写入 `<fm27game>\scripts\t13_verify.py`。
- 先阅读 `<fm27game>\tracks\t05_media_languages\out\REPORT.md` 和 `languages_fmf_spec.json`，直接复用 T05 已破译的 `.ltc` 和 multi-frame zstd 成果！

## 具体任务
1. **官方本地化模板 `data\game_simulation\templates\user_folder\languages\example.zip` (10.55 MB) 全量解构**：
   - 解压分析内部所有文件（如 `.ltf` 源文件、说明文档、语言配置等），统计词条数、Key/ID 编码方式、性别/单复数/格变体标记。
2. **`.ltf` ↔ `.ltc` 精确 1:1 对照与双向编解码器 (`lib/ltc_codec.py`)**：
   - 将 `example.zip` 中的明文条目与 `languages.fmf` 中对应语言的二进制 `.ltc` 条目进行逐项 1:1 对齐，彻底确认 `.ltc` 全部头部字段、索引哈希/ID 排序、变体/性别位标志、UTF-8/UTF-16 编码、multi-frame zstd 分块规则。
   - 实现 `decode_ltc(raw)` 与 `encode_ltc(entries)`，在 `languages.fmf` 中至少 3 种语言（含 `english` 与 `chinese (simplified)` 等）上验证**解码 → 重新编码 → 逐字节或语义等价闭环**！
3. **FM27 引擎动态文案模板变量语法（Token DSL）全量逆向**：
   - 从 `example.zip` / `languages.fmf` / `media.fmf` 中全量抽取所有 `[%...]`、`{...}`、`<...>` 动态占位符与语法指令（如 `[%person#1-surname]`, `[%club#1-short]`, `{upper}`, 性别条件分支等）。
   - 建立 FM27 文案模板引擎的完整语法规范（全部实体类型、修饰符、条件分支语法与频次统计）。
4. **产物与自检**：
   - `<fm27game>\lib\ltc_codec.py`
   - `<fm27game>\tracks\t13_ltf_ltc_engine\out\example_zip_spec.json`
   - `<fm27game>\tracks\t13_ltf_ltc_engine\out\ltc_roundtrip_spec.json`
   - `<fm27game>\tracks\t13_ltf_ltc_engine\out\template_dsl_grammar.json`
   - `<fm27game>\tracks\t13_ltf_ltc_engine\out\REPORT.md` & `DONE.md`
   - `<fm27game>\scripts\t13_verify.py`（支持 `--selftest`，退出码 `0`）。完成后自行运行确认 `RC=0`。
