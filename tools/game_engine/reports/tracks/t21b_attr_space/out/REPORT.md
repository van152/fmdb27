# T21A 属性 ID 空间与人格字段收尾

## 已证实：属性名→ID

`game_plugin.dll` 中 `0x035E12C0` 现场反汇编经 `m.name_value_pairs()` 得到 57 个名称/值对，其中位置名 6 个、属性 ID `0x0F–0x44` 共 51 个。51 个属性与已知表逐项一致；对应指令地址记录于 `attr_space_full.json` 的 `verification.known_attribute_instruction_sites`。

`0x016F39E0` 现场恢复 44 对，覆盖同一属性空间的子集；`0x01768CA0` 虽在字符串 xref 中引用 37 个属性名，但 `m.name_value_pairs()` 未恢复到名称→窄立即数配对。对 `string_xref.json` 中涉及 foot/weak_foot/Determination 的 177 个函数批量扫描后，没有得到可确认的 gap 属性 ID/name 对。

## A1 未定位 + 已排除路径

空槽仍为 `0x27 / 0x28 / 0x42`。**未定位**这三个槽的可靠名称，故 JSON 保留空槽，不把候选写入 `attributes`。候选线索：`0x008B3610` 引用 `left_foot` (`0x008B3751`) 与 `right_foot` (`0x008B37E2`)，但没有窄立即数 ID；`0x0271B0E0` 对 `Determination` (`0x0272C2A1`) 的配对结果为 `0x0D`，属于另一组解析字段，不能当作 `0x42`。扫描命中 `0x27` 的另一个例子为 `Coaching Tactical` (`0x0272F1A9`)，同样不是玩家属性。以上只支持候选/排除，不支持命名。

`PLAYER_ATTRIBUTE_SNAPSHOT` 家族：`0x030F06E0` 按输入容器动态长度遍历；`0x030F0EC0` 初始化连续字节偏移 `+0x00..+0x2E`（47 字节），并非按 ID 进行 `0x45/0x55` 上界循环；`0x030F17C0` 为动态容器扩容/搬移。未找到可反推 gap 槽名的 switch(id) 反向表。T14 IL2CPP 枚举导出未见对应 player-attribute 枚举；T17 schema 明确不为球员属性字段赋语义，不能据此补名。

⚠推测：`left_foot`/`right_foot` 可能与 `0x27`/`0x28` 有关，`Determination` 可能与 `0x42` 有关；本次二进制证据没有证明对应关系，故不作为结论。

## 已证实：人格属性 tag 与输出偏移

`0x0318CBA0` 的 8 个 tag 比较、名称字符串引用及写回指令均现场复核。tag 按 32-bit 数值的 big-endian 字节显示；偏移是该函数输出结构相对 `rsi` 的单字节写入位置，并非 `0x0F–0x44` 主属性 ID。

| 名称 | tag | ASCII (BE) | 输出偏移 | CMP / 名称 / 写回 RVA |
|---|---:|---|---|---|
| adaptability | 0x50616461 | Pada | `rsi-0x30` | 0x0318CF95 / 0x0318CFC4 / 0x0318D009 |
| ambition | 0x50616D62 | Pamb | `rsi-0x2f` | 0x0318CD06 / 0x0318D3E0 / 0x0318D425 |
| controversy | 0x50637679 | Pcvy | `rsi-0x29` | 0x0318D078 / 0x0318D0A7 / 0x0318D0EC |
| loyalty | 0x506C6F79 | Ploy | `rsi-0x2e` | 0x0318CD97 / 0x0318D450 / 0x0318D495 |
| pressure | 0x50707265 | Ppre | `rsi-0x2d` | 0x0318D0F4 / 0x0318D538 / 0x0318D57D |
| professionalism | 0x5070726F | Ppro | `rsi-0x2c` | 0x0318D100 / 0x0318D12F / 0x0318D174 |
| sportsmanship | 0x5073706F | Pspo | `rsi-0x2b` | 0x0318CEF5 / 0x0318D6BA / 0x0318D6FF |
| temperament | 0x5074656D | Ptem | `rsi-0x2a` | 0x0318CF01 / 0x0318CF30 / 0x0318CF75 |

例如 `controversy`: `cmp edx,50637679h` (`0x0318D078`)，紧随该分支有 `lea rdx,[... "controversy"]` (`0x0318D0A7`)，最终 `mov [rsi-29h],cl` (`0x0318D0EC`)。该实测编码为 `Pcvy`，没有按命名规律臆测。

## 已证实 / 未定位：属性掩码

- `0x005F34B0` 在 `0x005F3580` 注册 `disable_attribute_masking`，地址 `0x058700C8`，别名指针写入 `0x05870108`；调用 `0x009E8C40` 前 `r8d=0x6441744D` 且 `r9d=0`，初始化默认值为 0（disable=false）。
- `0x00E98050` 在 `0x00E98517` 注册 `last_enable_attribute_masking`，地址 `0x0587E748`；`r8d=0x656E616D`、`r9d=0`，默认值为 0。
- `0x00C27D50` 在 `0x00C2958F` 构造 `allow_player_attribute_masking` 名称；后续 `0x00C2960D` 使用 `0x0587E748` 的 last-enable 记录，读取结果进入局部字节。未证实存在独立于该持久化字段的默认全局。
- `0x00C2CD90` 解析 `ATTRIBUTE_MASKING`，在 `0x00C307E4` 将结果写入全局字节 `0x058791C8`。该 RVA 的映像初值为 0。

由此可证：存档/游戏设置 `ATTRIBUTE_MASKING` 是主开关；`disable_attribute_masking` 默认不禁用；`last_enable_attribute_masking` 默认未置位。**未定位**到“何种球探知识级别/球员可见性条件使隐藏属性进入 UI 或球探显示”的完整消费者条件，因此不把“masking 开/关”扩大解释成显示规则。现有排除路径为上述三个注册函数及 `PLAYER_ATTRIBUTE_SNAPSHOT` 三个指定函数；需进一步追踪 `0x058791C8` 全 DLL 读引用与 `SCOUTED_PERSON_TAG` 消费端。

## 验收

常规自检复核已确认的 51 个属性与 8 个人格字段；不把覆盖缺口算作已解。附加 `--require-complete` 会因上述 3 个属性名仍未证实而返回 1。

```
py -V:3.12 -B scripts/t21a_attr_gap.py --build
py -V:3.12 -B scripts/t21a_attr_gap.py --selftest
```
