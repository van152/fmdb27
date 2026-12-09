# FMRTE / FM24 洁室交叉审计（2026-11-15）

## 研究与洁室边界
来源：D:\tmp\fmrte\fmrte_legal\decompiled（只读）与 D:\tmp\fm24\reports。只登记字段定义、结构关系、可核查事实和证据路径；不复制第三方反编译代码、特定实现、嵌入二进制资源进入 MIT 源码。版权/反编译的法律适用仍须另行确认，不保证仅凭洁室即可确保 MIT 合规。

## FMRTE 事实
Ajr.cs 具有 OpenProcess、ReadProcessMemory、WriteProcessMemory、VirtualQueryEx、VirtualAllocEx 入口；Ajo.cs 具有 memreader 原生 readBytes/writeBytes/openProcess，确认可实时修改 FM 进程内存。
Abv.cs 汇集版本化偏移，Ahb.cs = Stadium，Ahn.cs = Team，Aea.cs = Club，Agg.cs = Person，业务属性经对象地址+偏移读写。ade.Ad(index) 中的 index 是资源常量索引，不是可直接使用的内存字节偏移。副本 README 表明内嵌资源已删，本轮无法从副本提取有效数值偏移。
Stadium.cs 有 Id、BuildDate、Capacity、SeatingCapacity、Name；Team.cs 有 Id、Club、Reputation、Stadium、Players、Name；Person.cs 有 PersonMemoryAddress、Id、Name；Player/Staff 构造过程有地址调整，进一步提醒不要把 runtime 对象布局当作磁盘人员行布局。

## 同我们格式的交叉验证
- server table_21：48,413×181B、rdui@168、duni@172、Ssds@64 及 8×8B 子项，均已有 FM24 本地字节证据；FMRTE Stadium 只支持字段语义，不能独立确认这些磁盘偏移。
- client table_21：48,413×38B，server 行尾 38B 全表一致，是我们自己的独立验证。
- Club→Team→Stadium：本方 CLUB_STADIUM.md 通过 Team.Tsti→table_21 rdui→stadium DBID 完成 16 个俱乐部和大连存档的样本核验。FMRTE Team.Stadium 支持业务关系存在，却不能验证 table_24 DUNI+26/+25 的经验定位。Club.Csti 与 Team.Tsti 不能混为一个字段。
- b17：b17_varlen.txt 任务存在，但日志为空且未发现 VARLEN_ROWS.md；table_3/table_24 通用变长行边界尚未恢复。
- people_db.dat：只确认 tad. v3569 包装和 Zstd 数据，人员主行结构未解。FMRTE Person 属性可作为候选语义清单，但不能跳过磁盘记录定位。
- SAVE：game_db 内存在已识别的 21,064×181B 连续 stadium 记录区；整份 game_db 的表目录仍未恢复。

## FMRTE 存档路径判断
SaveGamePathStructure.cs 从运行进程内存读取存档路径/文件名；BackupManager.cs 管理存档文件副本；BackupSerializer.cs 的 XmlSerializer 是备份清单元数据，不是 .fm 内部序列化。已证实 FMRTE 存在实时内存修改+备份管理；现有材料未找到直接 .fm 成员解码、重打包证据，不等于已证明 FMRTE 绝无离线编辑功能。
本方 b13 已解析明文 fmf. 容器及 1,092 个目录成员，全部成员启用 Zstd frame checksum；但只完整解压检查了六个关键成员。没有发现全档签名并不代表 game_db、memory_pools、save summary、CMT 的内部关联和完整性约束已经解决。禁止在原始存档上试写。

## 命名对照和词表抽查
master.json：32 个实体、3,009 个独立 schema 字段代码；stadium Snam/Scpy/Sscy/Sbld/Ssds；team Tsti；club Csti；person Pfna/Psna/Pdob。
reports/editor_gen/replicate/codec_tables.json：实查 id_to_code=403、code_to_id=403，双向逆映射错误=0，目标冲突=0。原“401”属于较早口径。词表仅来自三个 XML/DBC stem，14 个根属性未对齐。403 个 XML ID↔wire 代码配对绝不能当作 3,009 个 schema 代码全部覆盖。FMRTE 业务属性名也不是 4CC。
对照表建议保留 runtime_property / schema_field_4cc / xml_id / wire_4cc / type / evidence / confidence；相似命名仅作候选，必须有字段值和对象身份锚点证明。

## 优先级
第一：b17 独立验证 table_extra_3/table_extra_24 是否记录行偏移/长度；证伪时保留反例，转向记录头。
第二：people_db 解出基础头和至少20人身份、姓名的可重复边界验证。
第三：b13 的写回采用副本、独立解析/完整哈希校验和游戏加载验收，之后才可声称兼容。
第四：开源前自动检查第三方反编译代码没有进入源码/发行包。

本次只完成静态审计；没有获得 FMRTE 精确偏移、没有修复 b17/people_db、没有实际 FM24 加载测试。