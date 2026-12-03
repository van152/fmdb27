# M4 第3轮：训练成长、浮点、年龄与隐藏人格偏移静态证据

## 样本与证据范围

DLL SHA-256 `f79b0a3413dd0e3f461b0afbc3ff397003f4a26d7525a30717428de6a8b91196`；证据等级 L3（磁盘 PE 静态解码），无 L4/运行时验证。第2轮覆盖 74 张相关虚表、131 个唯一虚函数；没有虚函数被证实为每日/每周成长结算入口。最强计算候选仍是非虚表函数 `0x01407A80`，O5 对其训练语义仍 held。

## 可支持的伪代码（局部，不是完整公式）

```text
if course_context == null: return early
course_id = byte(course_context + 0xB9)
course_obj = course_table[course_id]                 // 8-byte stride in O5
category = u32(course_obj + 0x0C)
case = signed_rel32_switch(category)                  // 3 tables / 192 targets

// one branch only, RVA 0x01407BD8
weight = (byte(course_obj + 0x1AA) == 0) ? 0.25f : 0.35f

// another branch, RVA 0x01407C92
accumulator *= 2.21f
if accumulator > 200000.0f: ...                      // accumulator meaning unknown

// age-gated fragments, not closed into one curve
if DL < 22: normalized = i16(R11 + 0x56A) / 10.0f; flag = indirect_curve(normalized)
             adjusted = max(trunc(normalized + (flag ? +0.5f : -0.5f)), 1)
if DL <= 16: additional branch with threshold on R12D and float adjustments
```

O5 还记录多处对 `0x04DC4878` 的 `200.0f` 比较/加法；仅按代码上下文可确认常量参与某些上界/累加路径，不能把它标成 CA/PA 上限。常量原始字节与精确指令窗口在 JSON。

## 八个隐藏人格字段候选：字符串→handler→相对偏移

O4 的精确字符串 RIP-xref 将下列八个标签都关联到同一 field/tag handler `0x030D4D60`。该 handler 在对应分支对 RSI 相对字节位置执行 load/store：

| 标签 | RSI 相对字节偏移 | 证据 |
|---|---:|---|
| `adaptability` | `-0x30` | `0x030D4D60` handler 的匹配标签分支 |
| `ambition` | `-0x2f` | `0x030D4D60` handler 的匹配标签分支 |
| `loyalty` | `-0x2e` | `0x030D4D60` handler 的匹配标签分支 |
| `pressure` | `-0x2d` | `0x030D4D60` handler 的匹配标签分支 |
| `professionalism` | `-0x2c` | `0x030D4D60` handler 的匹配标签分支 |
| `sportsmanship` | `-0x2b` | `0x030D4D60` handler 的匹配标签分支 |
| `temperament` | `-0x2a` | `0x030D4D60` handler 的匹配标签分支 |
| `controversy` | `-0x29` | `0x030D4D60` handler 的匹配标签分支 |

这是 handler 暂存/记录对象的相对偏移，不足以推定球员主对象绝对偏移。尤其 `determination` 没有该字符串的 O4 精确 RIP 引用，也不在这八个名称中；应视为普通可见精神属性，而非本轮已证实的隐藏人格槽。handler 完整汇编见 `personality_handler_030D4D60.asm`。

## 年龄、CA/PA 与边界

精确指令窗口显示 `DL < 22`（RVA `0x014087D1`）和 `DL <= 16`（RVA `0x01408A71`）的分支使用 `[R11+0x56A] / 10.0`，随后调用间接目标 `0x05273880`，并使用小浮点调整/截断/限幅。DL 的字段身份、间接函数语义、所有分支的输入输出关系尚未闭合，故只确认年龄门控和调整片段，不声称还原年龄曲线。

**未定位** CA/PA 预算、PA ceiling、每周/每日写回，以及 condition/fatigue/sharpness/happiness 的计算方程。既有 O5 明确指出 `0x01407A80` 是大量数值处理候选但训练成长归属 held；字符串邻接/函数名/数值 200 都不能替代对象字段数据流证据。

## 产物

- `training_round3_deep_decode.json`：PE 常量、指令窗口、字符串 xref/handler 偏移、伪代码与未解问题。
- `personality_handler_030D4D60.asm`：隐藏属性名称 handler 全函数汇编。
