# M7 第4轮：PLAYER / PERSON / ATTRIBUTE 运行期布局与 O1 69B 映射

- Binary: `game_plugin.dll` (read-only)
- SHA-256: `f79b0a3413dd0e3f461b0afbc3ff397003f4a26d7525a30717428de6a8b91196`
- RTTI 精确类：10；构造/虚表 seed：45；一跳函数反汇编：287

## O1 已验证磁盘块

- `player_attributes` SQLite integrity=`ok`；行数=521500；uid distinct=521500.
- people row `body[30:99]` 是 69B：block byte `0..14` 为 15 个位置值，`15..68` 为 54 个 PD 属性；字段逐字节顺序见 JSON `o1_database_evidence.verified_69B_layout.mapping`。
- O1 的 `player_attribute_validation.json` 有 5 个样本的源块与 `editor.exe` native reader 全 69B 比对，read offset=30、caller VA `0x140D50E25`。这证明磁盘→O1 DB/L3 reader，不直接证明 game_plugin.dll 对象字段偏移。

## RTTI/对象分层证据

- `.?AVACTUAL_PERSON@db@@` TD `0x57C31D0`；vftables `0x4E9B788(object_offset=0,slots=2)`；constructors=2
  - slot functions: 0x1965AE0, 0x1964900
- `.?AVACTUAL_PLAYER@db@@` TD `0x57D5C30`；vftables `0x4E2BA18(object_offset=648,slots=1)`；constructors=2
  - slot functions: 0x166A150
- `.?AVACTUAL_PLAYER_AND_NON_PLAYER@db@@` TD `0x57FEB10`；vftables `0x50901E8(object_offset=896,slots=5), 0x5090198(object_offset=936,slots=2)`；constructors=2
  - slot functions: 0x3B55220, 0x3B55150, 0x3B550E0, 0x3B54D00, 0x3B550A0, 0x3B54C70, 0x1964900
- `.?AVBASIC_PERSON@db@@` TD `0x57BECD0`；vftables `0x507D328(object_offset=0,slots=5)`；constructors=3
  - slot functions: 0x3A3BF10, 0x3A38560, 0x3A3ADB0, 0x3A384D0, 0x3A3BDF0
- `.?AVPERSON@db@@` TD `0x57A8E30`；vftables `0x4DC5C58(object_offset=0,slots=3)`；constructors=16
  - slot functions: 0xFD00C0, 0xFA7F60, 0xF91290
- `.?AVPLAYER@db@@` TD `0x57C84A0`；vftables ``；constructors=0
- `.?AVVIRTUAL_PLAYER@db@@` TD `0x57C8470`；vftables `0x5084BF8(object_offset=48,slots=3)`；constructors=2
  - slot functions: 0x3A95E20, 0x3A946B0, 0xF91290

## 可证伪边界

- `ACTUAL_PLAYER` secondary vftable 在 M5 有 `object_offset=648` 的构造 LEA 安装证据；这给出一个子对象/vptr 锚点，不是完整类大小，也不能将 O1 69B 块直接加到 648。
- JSON 中保留构造函数、虚函数与一跳直接 callees 的字节/RVA、内存位移和可能的间接 call `[reg+disp]` 形态；位移是原始机器码观察，不擅自命名为成员。
- **磁盘 69B → game_plugin runtime fields 的逐字段映射：unknown / 本轮未闭合。** O1 的 L3 reader 来自 editor.exe；跨二进制且缺少一条已验证读取链，因此不以恰好相同的偏移作推断。
- 完整对象尺寸、PLAYER 没有 vtable 的含义、所有虚函数语义、PD byte 对象偏移均未被本轮证据证明。

详细拓扑、构造候选、虚表槽、线性反汇编、字段位移、虚调用样式、O1 schema 与五人 L3 字节校验见 `m7_sim_player_runtime_layout.json`。

## 限制

只读查询 M5/O4/O1；目标 DLL read-only。线性反汇编非 CFG/decompiler；call closure 一跳且只含直接调用；字段偏移不等于字段语义。
