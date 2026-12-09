# Track T08: `sianim` 动画引擎二进制格式破译（`.amd` 15.2 MB + `.cat` 93.5 MB）

## 严格环境与离线规则
- **STRICT RULE: Pure offline local Python (`py -V:3.12 -B`) ONLY. NEVER run curl, wget, pip install, web search, or ANY network request.**
- 只读：`<steam-lib>\steamapps\common\Football Manager 27`（绝不写入、不启动游戏）。
- 所有输出写入 `<fm27game>\tracks\t08_sianim_binary\out\`，可复用库写入 `<fm27game>\lib\sianim_codec.py`，自检脚本写入 `<fm27game>\scripts\t08_verify.py`。
- 严禁编造字段语义；全部基于真实二进制字节分析与 `shared\data\sianim` 现有 JSON/schema 对照。

## 分析目标
`<steam-lib>\steamapps\common\Football Manager 27\shared\data\sianim\animations\` 下的全部 8 个二进制动画库（共 108.69 MB）：
- `locomotion.amd` (0.00 MB)
- `locomotion_female.amd` (6.75 MB) / `locomotion_female.cat` (28.34 MB)
- `locomotion_male.amd` (7.88 MB) / `locomotion_male.cat` (33.80 MB)
- `locomotion_official.amd` (0.62 MB) / `locomotion_official.cat` (2.89 MB)
- `pack.cat` (28.42 MB)

参考同目录及上级目录的 JSON 与 schema（T04 已在 `<fm27game>\tracks\t04_assets_sianim\out\sianim_catalog.json` 中建档，请先读取以复用上下文）。

## 具体任务
1. **`.amd` 二进制格式破译**（对比 `locomotion.amd`、`locomotion_official.amd`、`locomotion_female.amd`、`locomotion_male.amd`）：
   - 解析魔数、版本、头部表、字符串/动画名称表、motion-matching / 姿态特征 / 过渡图 / 索引偏移表。
   - 确认 `.amd` 与对应 `.cat` 文件之间的索引/偏移/ID 关联关系。
2. **`.cat` 二进制容器与动作数据破译**（对比 `locomotion_official.cat`、`locomotion_female.cat`、`locomotion_male.cat`、`pack.cat`）：
   - 解析容器头、条目表、压缩方式（如有 zlib/zstd/lz4 或量化四元数/骨骼轨道）、单条动画 clip 的元信息（时长、帧率、骨骼数、轨道类型）。
   - 提取全部 4 个 `.cat` 中的动画条目统计（总数、命名模式、大小分布、与 `.amd` 的覆盖率）。
3. **男足 vs 女足 vs 裁判动画差异分析**：
   - 对比 `locomotion_male`、`locomotion_female`、`locomotion_official` 的条目数、独有动作与骨架映射。
4. **交付物**：
   - `<fm27game>\lib\sianim_codec.py`（纯离线 `.amd` / `.cat` 头部与条目解析器）
   - `<fm27game>\tracks\t08_sianim_binary\out\amd_format_spec.json`
   - `<fm27game>\tracks\t08_sianim_binary\out\cat_format_spec.json`
   - `<fm27game>\tracks\t08_sianim_binary\out\sianim_inventory.json`
   - `<fm27game>\tracks\t08_sianim_binary\out\REPORT.md` & `DONE.md`
   - `<fm27game>\scripts\t08_verify.py`（支持 `--selftest`，独立验证全部 8 个 `.amd`/`.cat` 文件解析无报错，退出码 `0`）。完成后自行运行并确认 `RC=0`。
