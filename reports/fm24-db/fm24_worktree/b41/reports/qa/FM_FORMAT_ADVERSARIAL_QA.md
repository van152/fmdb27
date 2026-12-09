# FM24 AFE / DBC / DBDAT 对抗性 QA（2026-11-15）

审查方式：独立阅读现有报告及本地生成索引，区分直接字节事实、脚本自检和真实游戏/编辑器验收。本文件只登记检查点，不重写原报告或测试数据。

## AFE_FORMAT.md
- [PASS / 适用范围限定] 已观察的 12 个 editor-data AFE 文件外壳为 02 01 afe. 08 00 00，TOC/data_base 按 +9 定位。每项 40B envelope 内含 16B key+16B IV，AES-128-CTR，12 个 JPEG 完整解密校验；对该批样本强。
- [风险] 目录字段“TOC packed size”等不代表所有 .fmf 包家族都相同；有 fmf. 普通包及 AFE 加密包，解析器必须根据 magic/mode 分发。
- [风险] “本地回写器重读得到 byte-exact 明文”只是自家 encoder/decoder round-trip，尚不能证明 FM24 Editor 接受新构造包。
- [需核实证据来源] AFE_FORMAT.md 将某些函数归于 ida/editor.i64；DBDAT_FORMAT.md 称 editor.i64 打开 rc=4、相关函数从 input/editor.exe 临时静态分析得到。两份报告的来源/时间点可能不同，不能未经比对就当作同一可重放 IDA 数据库证据。建议登记哈希、加载方式、VA、函数指令字节和审计时间。
- [风险] AES-CTR 没有加密认证 tag，说明外层未见 MAC；不能因此断言内部成员无校验。

## DBC_FORMAT.md
- [PASS / 观测范围限定] 12/12 cbd. v6/mode0 payload 消费到 EOF；同版本 .3.2 XML 10,309/10,309 比较匹配，中国入欧洲 217/217；.26.2 XML 缺失，仅与 .26.1 的 10,053 个前缀可比，不得误称 .26.2 全字段完全独立核验。
- [风险] 0x20 在该报告仍列为 opaque4“日期纪元未解”，但较晚的 FMEDIT.md 声称验证 2,187 个日期并列出独立解码公式。版本演进造成文档不一致；先对所有日期样本作独立重算再修订 DBC_FORMAT，不能只据自家 round-trip 宣称确证。
- [风险] --reuse-source-frame 的整文件 SHA 一致只表示复用旧 Zstd 帧，不是重新编码、重新压缩的字节一致。报告已解释 canonical 0/12 原字节一致；要防止摘要忽略这个限定。
- [风险] 不同 DBC version/mode（如 v4/mode2、v5/mode0、v6/mode1）不可统一套用 v6/mode0 的 Zstd 从 offset9 规则。
- [风险] 4CC raw/reversed-candidate 的命名不能只靠字符反转；即使 XML id 与 wire 配对双向一一对应，也要核对 record 所处 context。

## DBDAT_FORMAT.md
- [PASS / 结构强] table_21 的 48,413×181B 与 48,413×38B 两版本严格满足全长算式、rdui 单调、DUNI 双u32重复及逐行尾部38B匹配，强支持固定 stride/identity。
- [风险] Ssds 的八个8B槽已放 capc(4)、sage(2)、cond(1)、flags(1)；indx 是槽位序号推断，不是该槽另外一个可存储的 byte 字段。报告中提到“item 索引 byte”容易被误读为每槽还有索引字节，应加注区分运行时 item accessor 和实际序列化槽结构。
- [风险] Scpy=row+0 目前仍是候选字段含义（虽有大量球场容量样本支持），没有定位通用 server row loader；不应升级为已证明静态 schema 映射。
- [风险] Stadium Ssds capc 非零不代表实际建成/在用；大连存档匹配球场的 exis 位仍为 false；iuse bit2 是反相解释，需可控差分实验才能解释游戏内语义。
- [风险] table_10 只定位到 DUNI 原始 byte hit，不能计算通用记录起点；table_3/24 的 team Tsti +26/+25 为候选经验位置而非完整行解析。
- [风险] 目录中的 table_extra_N 尚无证据是“行偏移表”；b17 的核心假说未完成，不得使用作为 people_db 通用读取器。
- [风险] people_db 是 tad. 加直接 Zstd，并不意味着解压后就是同一 table_N 行格式；表加载器尚未静态证实。
- [风险] 注意不同报告的“验证通过”口径：构造字节/自己的 decoder 复读、与 XML 等值、源 EXE 静态代码证据以及官方 FM24 加载成功是四种独立证据等级。

## SAVE_FORMAT.md / b13 回写附录
- [PASS] 1,092 成员目录与 Zstd frame checksum flags 均被检查；仅六个成员内容实际解压，切忌夸称完整 1,092 成员 roundtrip。
- [风险] 外壳无 per-member digest / 未见全档 hash，只能排除被当前解析器看见的校验字段；memory_pools、game_db、summary、tmc. 的内部交叉引用仍是阻塞项。
- [风险] FMRTE 的备份 XML Serializer 不是 FM .fm 序列化路径，不能将 FMRTE 备份行为当作独立存档校验证明。

## 发现严重度与下一次验证
高：b13 缺加载兼容性证据；b17 缺通用变长行边界；people_db 仍未解。
中：AFE/DBDAT IDA 来源描述需统一；DBC 日期编码报告落后；Ssds 运行时与磁盘索引术语混淆。
低：词表规模用户旧说 401，现场 403；master schema 3009 为另一统计口径。
验收标准：保留原始输入 SHA、明确脚本独立性、对完整样本做长度/边界/类型校验；对涉及写回的功能必须游戏或 Editor 加载并具备回滚路径。
