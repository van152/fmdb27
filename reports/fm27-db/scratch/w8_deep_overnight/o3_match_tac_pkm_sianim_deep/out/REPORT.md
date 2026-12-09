# O3 专项缺口取证进展（复核更新）

## 本轮实际分析与复现

新增取证脚本 `scripts/w8_o3_gap_forensics.py`，执行：

```text
py -V:3.12 -B scripts/w8_o3_gap_forensics.py
```

产物：`o3_gap_forensics.json`、`jsb_40999_forensics.txt`。原盘点脚本 `scripts/w8_o3_match_tac_pkm_sianim_deep.py` 仍可重跑，selftest/help 通过。所有游戏资源与 DLL 均只读；没有启动游戏/编辑器。

## 1. JSB：复现失败，但没有伪造修复

`simatch/qme_distribution_data.jsb` 原始体长度 622,779，SHA-256 `3ae9bf3742c66142b5de4b2e0dd459ac53b03ca2a9a5f2f57459b633271d596f`。附件 `jsb_40999_forensics.txt` 含错误偏移前 256 至后 256 字节的完整 hex+ASCII 窗口。原始 `raw[40999] == 0x00`，现有 decoder 在 `ev=False`（key/结构位置）报错。

试验性 token trace 显示错误前解析器状态仍有 `pairs` 容器；此前可见 token 被启发式识别为带二进制内容的 `key`/`str_u8`，最后一个 `0x00` 被解析为 bool false 并结束一个 pair，紧随的 `0x00` 在 key 状态失败。该 tokenization 本身出现疑似二进制/乱码 key，说明不仅是“空 key”一个简单缺 tag。将 `0x00` 在 key 状态临时解释为空 key 后，后续又在偏移 57228 的 `0xea` 失败；这不是已验证修复，不能合入 codec。

对 `game_plugin.dll`（本地文件 offset，不是 VA）做了 ASCII 字符串提取：发现 `JsBr` 字样（约 7,710,358），但目前只是字符串命中，未定位可复验的 JSB reader 函数/代码引用。命中 `simatch::MATCH_MANAGER::load_tactics`（0x4F27DC5）、`MATCH::unpack_tactical_changes`（0x4FFAD00）等是 TAC/比赛加载线索，不能直接证明 JSB 语法。当前仍为 227/228 JSB 闭合；没有输出一个把该样本伪装成 228/228 语义解析的修正版。

## 2. pack.cat：一条差异已定位为安装副本差异

直接对当前两个安装源的完整路径集合做集合差分（无重复）：

- `<game-root>\\Football Manager 27 v27.0.1`：5,819 条；文件 29,800,182 B，SHA-256 `c99ed0fcb9e0fd4bf4a8452a9d4eccc6c3b23c646b987d67249e0668c5f91f40`。
- T08 所用 `<steam-lib>\\steamapps\\common\\Football Manager 27`：5,820 条；文件 29,805,693 B，SHA-256 `234c9b20e977a4c9ef4e500b9acf9aad081a447190f82516cd55aff3286d86c4`。
- Steam/T08-only：`male/actions/dribbling/stand_ball_shielding`；v27.0.1-only：无。

因此不是路径解析遗漏，而是两份不同大小/哈希的安装资源确有一条目录差异。T08 5820 与此源匹配。此结论仅对上述两路径的副本成立。

## 3. CAT：新的结构证据与仍未解部分

4 个 v27.0.1 CAT 均是 `CAT\0` + little-endian 38（即 `26 00 00 00`）8 字节头。CAT 主体从 offset 8 起；附录 JSON 给出四个 CAT 的 SHA-256、头部、主体首 256 B/末 128 B、unique-byte 统计。pack.cat 路径区仍是末端连续 NUL 字符串目录：5,819 路径后紧跟 4-byte 数值 419,732（相对目录占用长度为 +4，见 T08 spec）。

其他三个 locomotion CAT 的尾部出现高度规则、重复的 `u32` 样式数值/短记录，但目前没有足够样本或代码锚点证明记录宽度、字段边界、计数含义、指针相对基址或压缩块目录。头后数据看起来高熵；这不足以指定加密/压缩方式。**当前没有破解出 CAT 精确索引结构**，没有将猜测写成 parser。

DLL 中的可复核字符串命中（DLL file offset）：`Compressed Animation Tracks`（80,050,201）、`Animation Meta-Data`（80,051,979）、`No schema file for animation set`（80,052,385），以及读取失败提示 `Couldn't read the animation pack.cat file`（80,049,451 左右）。它们确认运行时有这些子系统/数据对象，但静态字符串不是索引布局代码。

## 4. TAC opaque_tail：跨样本聚类和 DLL 线索

90 个 TAC 全部仍可由既有语法解析并原字节回写。opaque tail 长度分布见 `o3_gap_forensics.json`，共有 21 个不同长度；按 `(长度, 首16字节, 末16字节)` 的粗粒度共有多组重复，每组通常 3 个（部分 6 个）。例如长度 332 的一组首 16 字节 `01100000001508000000000000ea2000`，6 个样本；长度 542 的首部 `01180000001508000000000000300d00`，6 个样本。每组的文件名、完整 tail hash/数据在 `o3_deep_audit.json` 的对应 entries 和本轮聚类摘要里。

这说明尾段存在重复配置族，但仅凭长度/首尾字节不能建立 TLV：尚未证明 `u16/u32` 长度字段或计数边界与整个 tail 闭合，也未获得每条记录的类型码映射。DLL 发现 `simatch::MATCH_MANAGER::load_tactics`（file offset 83,000,773）、`MATCH::unpack_tactical_changes`（83,803,776；0x4FEBE80）、失败文案 `could not read tactic change at end of file`（83,803,988）。后者属于 tactical changes/APM 线索，不足以认定为 `.tac` tail decoder，更不支持职能/心态枚举对照。

## 尚未完成及严格结论

- JSB 未修复；0x00 位于 parser 的 key 状态，但前序启发式 tokenization 已疑似失步。简单“空 key”补丁实验未闭合，不能宣称 228/228。
- CAT 精确索引布局未破解，仅确认公共头、pack 路径尾表和一组可复验二进制统计；不称其为 clip index。
- TAC 有重复 tail 家族，但尚无被证实的字段边界/TLV 语义。DLL 字符串命中不是反汇编交叉引用，不能冒称 L3。
- PKM 按原报告仍只有结构锚点+未知 span 字节 roundtrip，事件/帧语义未闭合。

证据限于离线文件扫描与字节级复核；未做 IDA/反编译精确 VA、未启动进程，无 L4。
