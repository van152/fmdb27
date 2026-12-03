## T24F — CA/PA 语义实证 (结论)

- 做了什么：只读磁盘文件 `runtime/db/basic_people.plain` + `people_db.plain`；marker-scan 定位 BASIC_PERSON 行（0x11 + ptype），以 +72 链接 id 建立索引；把 people_db 里球员姓名 ±0x400 B 内的 u32 回查到基本表；并把 people_db 名字旁的 `[id][声望×N][PA]` u16 与基本表 `[+44/+48/+50]` 做逐字节交叉核对。
- 结论：**CONFIRMED**。基本表里 `+48 u16 = current_ability (CA)`，`+50 u16 = potential_ability (PA)`，`+72 u32` 为 people_db 存储的人物链接 id（+76/+80 为相等的较大 dbid，与 schema 声明的 "+80 uid" 在本文件中重合）。
- 证据：504,496 行清洗记录，CA<=PA 97.4%，CA<=200 99.8%，声望(+42/+44/+46) 范围 0–200（排除了声望=CA/PA 的混淆）；PA 分布为 1–200 或 65535(-1/未定)。
- 实人对照（9 条逐字节核对通过）：Mbappé link=260050 CA192/PA197（dob=1998 匹配）、Haaland 社区 link=371228 CA185/PA189、Kane 167/175、Foden 166/180、Salah 160/187、Alisson 172/182、Courtois 170/180、Rodri 180/180、Bellingham 181/188；people_db 旁 u16 与基本表 +44..+50 字节完全一致。
- 置信度：高（跨文件逐字节交叉核对，非猜测）。
- 未解：ptype=2 之外记录的宽度分派（type4=68 已知，其它未解）；dob_compact_year 精确编码；+72/+76/+80 语义在编辑器侧的正式字段名。
